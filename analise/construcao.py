"""Monta os grafos das redes com a biblioteca da Etapa 1.

* Um único mapeamento login -> índice para todos os grafos (ordem alfabética),
  formado pelos usuários que aparecem em alguma interação válida.
* Uma aresta por par ordenado; o peso é a soma dos pesos das interações.
* Peso do vértice: issues + PRs abertos pelo usuário no período.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from grafos import AbstractGraph, AdjacencyListGraph, AdjacencyMatrixGraph

REDES = ("discussoes", "issues", "revisao")
CONSOLIDADO = "consolidado"
REPRESENTACOES = {"lista": AdjacencyListGraph, "matriz": AdjacencyMatrixGraph}


class Usuarios:
    """Correspondência entre login do GitHub e índice inteiro do vértice."""

    def __init__(self, logins):
        self.logins: list[str] = sorted(set(logins))
        self._indice = {login: i for i, login in enumerate(self.logins)}

    def __len__(self) -> int:
        return len(self.logins)

    def indice(self, login: str) -> int:
        return self._indice[login]

    def login(self, indice: int) -> str:
        return self.logins[indice]


def carregar_interacoes(caminho: str | Path) -> dict:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def _acumular(g: AbstractGraph, u: int, v: int, peso: float) -> None:
    if g.hasEdge(u, v):
        g.setEdgeWeight(u, v, g.getEdgeWeight(u, v) + peso)
    else:
        g.addEdge(u, v)
        g.setEdgeWeight(u, v, peso)


def construir_grafos(dados: dict, representacao: str = "lista"
                     ) -> tuple[Usuarios, dict[str, AbstractGraph]]:
    classe = REPRESENTACOES[representacao]
    interacoes = dados["interacoes"]
    usuarios = Usuarios([i["origem"] for i in interacoes] + [i["destino"] for i in interacoes])
    if len(usuarios) == 0:
        raise ValueError("nenhuma interação válida: não há vértices para montar os grafos")

    grafos: dict[str, AbstractGraph] = {
        nome: classe(len(usuarios)) for nome in (*REDES, CONSOLIDADO)
    }
    aberturas = dados.get("aberturas", {})
    for g in grafos.values():
        for v, login in enumerate(usuarios.logins):
            g.setVertexLabel(v, login)
            a = aberturas.get(login, {})
            g.setVertexWeight(v, float(a.get("issues", 0) + a.get("prs", 0)))

    for it in interacoes:
        u, v = usuarios.indice(it["origem"]), usuarios.indice(it["destino"])
        _acumular(grafos[it["rede"]], u, v, it["peso"])
        _acumular(grafos[CONSOLIDADO], u, v, it["peso"])
    return usuarios, grafos


def vertices_ativos(g: AbstractGraph) -> int:
    return sum(
        1 for v in range(g.getVertexCount())
        if g.getVertexInDegree(v) or g.getVertexOutDegree(v)
    )


def resumo_grafos(grafos: dict[str, AbstractGraph]) -> str:
    linhas = [f"{'grafo':<12} {'vértices':>9} {'ativos':>7} {'arestas':>8} "
              f"{'peso total':>11} {'conexo':>7}"]
    for nome, g in grafos.items():
        peso = sum(w for _, _, w in g.edges())
        linhas.append(
            f"{nome:<12} {g.getVertexCount():>9} {vertices_ativos(g):>7} "
            f"{g.getEdgeCount():>8} {peso:>11.0f} {('sim' if g.isConnected() else 'não'):>7}"
        )
    return "\n".join(linhas)


def exportar(usuarios: Usuarios, grafos: dict[str, AbstractGraph], pasta: str | Path) -> list[Path]:
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    gerados = []
    for nome, g in grafos.items():
        caminho = pasta / f"{nome}.gexf"
        g.exportToGEPHI(str(caminho))
        gerados.append(caminho)
    mapa = pasta / "usuarios.csv"
    with mapa.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["indice", "login", "aberturas"])
        g = grafos[CONSOLIDADO]
        for i, login in enumerate(usuarios.logins):
            w.writerow([i, login, int(g.getVertexWeight(i))])
    gerados.append(mapa)
    return gerados
