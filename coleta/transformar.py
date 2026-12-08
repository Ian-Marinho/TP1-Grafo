"""Aplica as regras de modelagem aos itens brutos e produz a lista de interações.

Regras (documentadas no README, seção "Regras de modelagem"):
  comentario  u comenta em issue/PR aberto por v            -> (u, v), peso 2
  fechamento  u fecha issue aberta por v                    -> (u, v), peso 3
  revisao     u revisa PR aberto por v (1 vez por PR)       -> (u, v), peso 4
  merge       u faz merge de PR aberto por v                -> (u, v), peso 5
Descartes: evento fora do período, bot, conta excluída, interação consigo mesmo,
evento repetido. Aberturas de issues/PRs no período viram peso de vértice.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from typing import Iterable

from .config import BOTS_EXTRAS, PESOS, REDES


def _data(texto: str | None) -> datetime | None:
    if not texto:
        return None
    return datetime.fromisoformat(texto.replace("Z", "+00:00"))


def eh_bot(ator: dict, extras: set[str] = BOTS_EXTRAS) -> bool:
    login = ator["login"].lower()
    return (
        ator.get("tipo") == "Bot"
        or login.endswith("[bot]")
        or login in {e.lower() for e in extras}
    )


class Transformador:
    def __init__(self, inicio: datetime, fim: datetime, bots_extras: set[str] = BOTS_EXTRAS):
        self.inicio, self.fim = inicio, fim
        self.bots_extras = bots_extras
        self.interacoes: list[dict] = []
        self.descartes: Counter = Counter()
        self.aberturas: dict[str, Counter] = defaultdict(Counter)
        self._ids_vistos: set[str] = set()
        self._itens_vistos: set[tuple[str, int]] = set()

    def _no_periodo(self, texto: str | None) -> bool:
        d = _data(texto)
        return d is not None and self.inicio <= d <= self.fim

    def _motivo_invalido(self, ator: dict | None) -> str | None:
        if ator is None:
            return "conta_excluida"
        if eh_bot(ator, self.bots_extras):
            return "bot"
        return None

    def _registrar(self, tipo: str, ator: dict | None, alvo: dict | None,
                   item: dict, data: str, id_evento: str) -> None:
        if not self._no_periodo(data):
            self.descartes["fora_do_periodo"] += 1
            return
        if id_evento in self._ids_vistos:
            self.descartes["repetido"] += 1
            return
        self._ids_vistos.add(id_evento)
        motivo = self._motivo_invalido(ator) or self._motivo_invalido(alvo)
        if motivo:
            self.descartes[motivo] += 1
            return
        if ator["login"] == alvo["login"]:
            self.descartes["auto_interacao"] += 1
            return
        self.interacoes.append({
            "id": id_evento,
            "tipo": tipo,
            "rede": REDES[tipo],
            "origem": ator["login"],
            "destino": alvo["login"],
            "peso": PESOS[tipo],
            "item": f"{item['tipo']}#{item['numero']}",
            "data": data,
        })

    def processar(self, item: dict) -> None:
        chave = (item["tipo"], item["numero"])
        if chave in self._itens_vistos:  # mesmo item em duas janelas
            return
        self._itens_vistos.add(chave)
        autor = item["autor"]

        if self._no_periodo(item["criado_em"]) and self._motivo_invalido(autor) is None:
            self.aberturas[autor["login"]][item["tipo"]] += 1

        for c in item["comentarios"]:
            self._registrar("comentario", c["autor"], autor, item, c["data"], c["id"])

        if item["tipo"] == "issue":
            for f in item.get("fechamentos", []):
                self._registrar("fechamento", f["autor"], autor, item, f["data"], f["id"])
            return

        # Revisões: uma por par (revisor, PR), a primeira enviada dentro do período.
        # PENDING não foi enviada (sem data) e é ignorada.
        primeira: dict[str, dict] = {}
        for r in sorted(item.get("revisoes", []), key=lambda r: r["data"] or ""):
            if r["estado"] == "PENDING" or not r["data"]:
                continue
            if not self._no_periodo(r["data"]):
                self.descartes["fora_do_periodo"] += 1
                continue
            login = r["autor"]["login"] if r["autor"] else None
            if login is not None and login in primeira:
                self.descartes["revisao_repetida"] += 1
                continue
            if login is not None:
                primeira[login] = r
            self._registrar("revisao", r["autor"], autor, item, r["data"], r["id"])

        m = item.get("merge")
        if m:
            self._registrar("merge", m["autor"], autor, item, m["data"],
                            f"merge:{item['numero']}")

    def resultado(self) -> dict:
        return {
            "periodo": {"inicio": self.inicio.isoformat(), "fim": self.fim.isoformat()},
            "pesos": PESOS,
            "interacoes": self.interacoes,
            "aberturas": {
                login: {"issues": c["issue"], "prs": c["pr"]}
                for login, c in sorted(self.aberturas.items())
            },
            "descartes": dict(sorted(self.descartes.items())),
        }


def transformar(itens: Iterable[dict], inicio: datetime, fim: datetime,
                bots_extras: set[str] = BOTS_EXTRAS) -> dict:
    t = Transformador(inicio, fim, bots_extras)
    for item in itens:
        t.processar(item)
    return t.resultado()


def resumo(resultado: dict) -> str:
    por_tipo = Counter(i["tipo"] for i in resultado["interacoes"])
    usuarios = {i["origem"] for i in resultado["interacoes"]} | {
        i["destino"] for i in resultado["interacoes"]}
    pares = Counter((i["rede"], i["origem"], i["destino"]) for i in resultado["interacoes"])
    pares_por_rede = Counter(rede for rede, _, _ in pares)
    linhas = [
        f"Interações válidas: {len(resultado['interacoes'])}",
        *(f"  {t}: {n}" for t, n in sorted(por_tipo.items())),
        f"Usuários distintos em interações: {len(usuarios)}",
        "Arestas (pares ordenados distintos) por rede:",
        *(f"  {r}: {n}" for r, n in sorted(pares_por_rede.items())),
        f"Usuários que abriram issues/PRs no período: {len(resultado['aberturas'])}",
        "Descartes:",
        *(f"  {m}: {n}" for m, n in resultado["descartes"].items()),
    ]
    return "\n".join(linhas)
