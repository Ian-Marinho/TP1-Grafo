"""Representação por listas de adjacência (dicionários)."""

from __future__ import annotations

from .abstract_graph import AbstractGraph


class AdjacencyListGraph(AbstractGraph):
    """Cada vértice u tem um dicionário ``{v: peso}`` de sucessores.

    Um segundo conjunto de dicionários guarda os predecessores, para que grau
    de entrada e conectividade fraca não precisem varrer o grafo inteiro.
    Graus e consulta de aresta: O(1). Espaço: O(n + m).
    """

    def __init__(self, numVertices: int) -> None:
        super().__init__(numVertices)
        self._out: list[dict[int, float]] = [{} for _ in range(numVertices)]
        self._in: list[dict[int, None]] = [{} for _ in range(numVertices)]

    def _has_edge(self, u: int, v: int) -> bool:
        return v in self._out[u]

    def _insert_edge(self, u: int, v: int, w: float) -> None:
        self._out[u][v] = w
        self._in[v][u] = None

    def _delete_edge(self, u: int, v: int) -> None:
        del self._out[u][v]
        del self._in[v][u]

    def _get_edge_weight(self, u: int, v: int) -> float:
        return self._out[u][v]

    def _set_edge_weight(self, u: int, v: int, w: float) -> None:
        self._out[u][v] = w

    def _successors(self, u: int) -> list[int]:
        return list(self._out[u])

    def _predecessors(self, u: int) -> list[int]:
        return list(self._in[u])

    def getVertexInDegree(self, u: int) -> int:
        self._validate_vertex(u)
        return len(self._in[u])

    def getVertexOutDegree(self, u: int) -> int:
        self._validate_vertex(u)
        return len(self._out[u])
