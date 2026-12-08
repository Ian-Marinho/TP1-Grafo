"""Coleta issues e pull requests com comentários, fechamentos, revisões e merges.

Estratégia
----------
* Busca itens com ``updated:>=INICIO`` (todo item com evento no período foi
  atualizado depois do início) e ``created:<=FIM``. Itens que só tiveram
  atividade fora do período são descartados depois, na transformação.
* A busca do GitHub devolve no máximo 1.000 resultados por consulta. Por isso
  o intervalo de criação é dividido em janelas que caibam nesse limite.
* Cada janela concluída é gravada em ``dados/brutos/`` (JSON Lines compactado)
  e marcada em ``estado.json``. Rodar de novo retoma de onde parou.
* Conexões aninhadas com mais de 100 itens (comentários, revisões,
  fechamentos) são completadas com consultas adicionais.
"""

from __future__ import annotations

import gzip
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterator

from .cliente import ClienteGraphQL, ServidorSobrecarregado

LIMITE_BUSCA = 1000
FMT = "%Y-%m-%dT%H:%M:%SZ"

_ATOR = "fragment Ator on Actor { login __typename }"
_COMENTARIOS = "totalCount pageInfo { hasNextPage endCursor } nodes { id createdAt author { ...Ator } }"
_FECHAMENTOS = (
    "totalCount pageInfo { hasNextPage endCursor } "
    "nodes { ... on ClosedEvent { id createdAt actor { ...Ator } } }"
)
_REVISOES = (
    "totalCount pageInfo { hasNextPage endCursor } "
    "nodes { id state submittedAt author { ...Ator } }"
)

CONSULTA_CONTAGEM = """
query($q: String!) {
  rateLimit { cost remaining resetAt }
  search(query: $q, type: ISSUE, first: 1) { issueCount }
}"""

CONSULTA_BUSCA = f"""
query($q: String!, $n: Int!, $depois: String) {{
  rateLimit {{ cost remaining resetAt }}
  search(query: $q, type: ISSUE, first: $n, after: $depois) {{
    issueCount
    pageInfo {{ hasNextPage endCursor }}
    nodes {{
      __typename
      ... on Issue {{
        id number createdAt author {{ ...Ator }}
        comments(first: 100) {{ {_COMENTARIOS} }}
        timelineItems(first: 100, itemTypes: [CLOSED_EVENT]) {{ {_FECHAMENTOS} }}
      }}
      ... on PullRequest {{
        id number createdAt author {{ ...Ator }}
        merged mergedAt mergedBy {{ ...Ator }}
        comments(first: 100) {{ {_COMENTARIOS} }}
        reviews(first: 100) {{ {_REVISOES} }}
      }}
    }}
  }}
}}
{_ATOR}"""

# Consultas para continuar uma conexão aninhada a partir de um cursor.
_CONTINUAR = {
    "comments": ("Issue", "PullRequest", "comments(first: 100, after: $depois)", _COMENTARIOS),
    "timelineItems": (
        "Issue", None,
        "timelineItems(first: 100, after: $depois, itemTypes: [CLOSED_EVENT])", _FECHAMENTOS,
    ),
    "reviews": ("PullRequest", None, "reviews(first: 100, after: $depois)", _REVISOES),
}


def _consulta_continuacao(campo: str) -> str:
    tipo1, tipo2, chamada, selecao = _CONTINUAR[campo]
    partes = [f"... on {t} {{ {chamada} {{ {selecao} }} }}" for t in (tipo1, tipo2) if t]
    return (
        "query($id: ID!, $depois: String) { rateLimit { cost remaining resetAt } "
        f"node(id: $id) {{ {' '.join(partes)} }} }} {_ATOR}"
    )


def fmt(d: datetime) -> str:
    return d.astimezone(timezone.utc).strftime(FMT)


def montar_busca(owner: str, repo: str, criado_de: datetime, criado_ate: datetime,
                 atualizado_desde: datetime) -> str:
    return (
        f"repo:{owner}/{repo} created:{fmt(criado_de)}..{fmt(criado_ate)} "
        f"updated:>={fmt(atualizado_desde)} sort:created-asc"
    )


# ---------------------------------------------------------------------- #
# Janelas
# ---------------------------------------------------------------------- #
def planejar_janelas(
    contar: Callable[[datetime, datetime], int], inicio: datetime, fim: datetime,
    log: Callable[[str], None] = print,
) -> list[dict]:
    """Divide [inicio, fim] (inclusivo, em segundos) em janelas com até 1.000 itens."""
    janelas: list[dict] = []
    pendentes = [(inicio, fim)]
    while pendentes:
        a, b = pendentes.pop(0)
        total = contar(a, b)
        if total > LIMITE_BUSCA and (b - a) > timedelta(minutes=1):
            meio = a + (b - a) / 2
            meio = meio.replace(microsecond=0)
            pendentes[:0] = [(a, meio), (meio + timedelta(seconds=1), b)]
            continue
        if total > LIMITE_BUSCA:
            log(f"  atenção: janela {fmt(a)} tem {total} itens; só 1.000 serão lidos")
        if total:
            janelas.append({"inicio": fmt(a), "fim": fmt(b), "total": total, "concluida": False})
    return janelas


# ---------------------------------------------------------------------- #
# Normalização
# ---------------------------------------------------------------------- #
def _ator(a: dict | None) -> dict | None:
    return None if a is None else {"login": a["login"], "tipo": a["__typename"]}


def normalizar_item(no: dict) -> dict:
    """Reduz o nó da API ao que a modelagem usa (formato dos arquivos brutos)."""
    item = {
        "tipo": "pr" if no["__typename"] == "PullRequest" else "issue",
        "numero": no["number"],
        "criado_em": no["createdAt"],
        "autor": _ator(no.get("author")),
        "comentarios": [
            {"id": c["id"], "data": c["createdAt"], "autor": _ator(c.get("author"))}
            for c in no["comments"]["nodes"]
        ],
    }
    if item["tipo"] == "issue":
        item["fechamentos"] = [
            {"id": f["id"], "data": f["createdAt"], "autor": _ator(f.get("actor"))}
            for f in no["timelineItems"]["nodes"] if f
        ]
    else:
        item["revisoes"] = [
            {"id": r["id"], "estado": r["state"], "data": r["submittedAt"],
             "autor": _ator(r.get("author"))}
            for r in no["reviews"]["nodes"]
        ]
        item["merge"] = (
            {"data": no["mergedAt"], "autor": _ator(no.get("mergedBy"))}
            if no.get("merged") else None
        )
    return item


# ---------------------------------------------------------------------- #
# Coletor
# ---------------------------------------------------------------------- #
class Coletor:
    def __init__(self, cliente: ClienteGraphQL, owner: str, repo: str, pasta: Path,
                 inicio_periodo: datetime, fim_periodo: datetime, inicio_repo: datetime,
                 tamanho_pagina: int = 25, log: Callable[[str], None] = print) -> None:
        self.cliente = cliente
        self.owner, self.repo = owner, repo
        self.pasta = Path(pasta)
        self.inicio_periodo, self.fim_periodo = inicio_periodo, fim_periodo
        self.inicio_repo = inicio_repo
        self.tamanho_pagina = tamanho_pagina
        self.log = log
        self.arquivo_estado = self.pasta / "estado.json"

    # -- estado -------------------------------------------------------- #
    def _parametros(self) -> dict:
        return {
            "repositorio": f"{self.owner}/{self.repo}",
            "inicio_periodo": fmt(self.inicio_periodo),
            "fim_periodo": fmt(self.fim_periodo),
        }

    def _carregar_estado(self) -> dict | None:
        if not self.arquivo_estado.exists():
            return None
        estado = json.loads(self.arquivo_estado.read_text(encoding="utf-8"))
        if estado["parametros"] != self._parametros():
            raise SystemExit(
                f"{self.arquivo_estado} é de outra coleta ({estado['parametros']}). "
                "Apague a pasta ou use outra com --saida."
            )
        return estado

    def _salvar_estado(self, estado: dict) -> None:
        tmp = self.arquivo_estado.with_suffix(".tmp")
        tmp.write_text(json.dumps(estado, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.arquivo_estado)

    # -- consultas ----------------------------------------------------- #
    def _busca(self, a: datetime, b: datetime) -> str:
        return montar_busca(self.owner, self.repo, a, b, self.inicio_periodo)

    def contar(self, a: datetime, b: datetime) -> int:
        dados = self.cliente.consultar(CONSULTA_CONTAGEM, {"q": self._busca(a, b)})
        return dados["search"]["issueCount"]

    def _completar(self, no: dict, campo: str) -> None:
        conexao = no[campo]
        consulta = _consulta_continuacao(campo)
        while conexao["pageInfo"]["hasNextPage"]:
            dados = self.cliente.consultar(
                consulta, {"id": no["id"], "depois": conexao["pageInfo"]["endCursor"]}
            )
            pagina = dados["node"][campo]
            conexao["nodes"].extend(pagina["nodes"])
            conexao["pageInfo"] = pagina["pageInfo"]

    def itens_da_janela(self, a: datetime, b: datetime) -> Iterator[dict]:
        cursor = None
        n = self.tamanho_pagina
        while True:
            try:
                dados = self.cliente.consultar(
                    CONSULTA_BUSCA, {"q": self._busca(a, b), "n": n, "depois": cursor},
                    desistir_5xx_apos=2 if n > 5 else None,
                )
            except ServidorSobrecarregado:
                n = max(5, n // 2)
                self.log(f"  servidor sobrecarregado; página reduzida para {n} itens")
                continue
            busca = dados["search"]
            for no in busca["nodes"]:
                if not no or no.get("__typename") not in ("Issue", "PullRequest"):
                    continue
                campos = ["comments"] + (
                    ["timelineItems"] if no["__typename"] == "Issue" else ["reviews"]
                )
                for campo in campos:
                    self._completar(no, campo)
                yield normalizar_item(no)
            if not busca["pageInfo"]["hasNextPage"]:
                return
            cursor = busca["pageInfo"]["endCursor"]

    # -- execução ------------------------------------------------------ #
    def executar(self) -> dict:
        self.pasta.mkdir(parents=True, exist_ok=True)
        estado = self._carregar_estado()
        if estado is None:
            self.log("Planejando janelas de busca...")
            janelas = planejar_janelas(
                self.contar, self.inicio_repo, self.fim_periodo, self.log
            )
            estado = {"parametros": self._parametros(), "janelas": janelas}
            self._salvar_estado(estado)
            total = sum(j["total"] for j in janelas)
            self.log(f"{len(janelas)} janelas, {total} itens a coletar")

        pendentes = [j for j in estado["janelas"] if not j["concluida"]]
        for i, janela in enumerate(pendentes, 1):
            a = datetime.strptime(janela["inicio"], FMT).replace(tzinfo=timezone.utc)
            b = datetime.strptime(janela["fim"], FMT).replace(tzinfo=timezone.utc)
            self.log(f"[{i}/{len(pendentes)}] {janela['inicio']} .. {janela['fim']} "
                     f"({janela['total']} itens)")
            nome = f"janela_{janela['inicio']}.jsonl.gz".replace(":", "-")
            caminho = self.pasta / nome
            tmp = caminho.with_suffix(".tmp")
            contagem = 0
            with gzip.open(tmp, "wt", encoding="utf-8") as f:
                for item in self.itens_da_janela(a, b):
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
                    contagem += 1
            tmp.replace(caminho)
            janela.update(concluida=True, arquivo=nome, coletados=contagem,
                          coletada_em=fmt(datetime.now(timezone.utc)))
            self._salvar_estado(estado)
        self.log(f"Coleta concluída ({self.cliente.requisicoes} requisições nesta execução).")
        return estado


def ler_brutos(pasta: Path) -> Iterator[dict]:
    """Itera sobre todos os itens das janelas concluídas."""
    pasta = Path(pasta)
    estado = json.loads((pasta / "estado.json").read_text(encoding="utf-8"))
    for janela in estado["janelas"]:
        if not janela.get("concluida"):
            continue
        with gzip.open(pasta / janela["arquivo"], "rt", encoding="utf-8") as f:
            for linha in f:
                if linha.strip():
                    yield json.loads(linha)
