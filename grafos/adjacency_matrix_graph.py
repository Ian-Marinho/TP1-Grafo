"""Representação por matriz de adjacência."""

from __future__ import annotations

from .abstract_graph import AbstractGraph


class AdjacencyMatrixGraph(AbstractGraph):
    """Matriz n x n em que a célula [u][v] guarda o peso da aresta (u, v).

    ``None`` indica ausência de aresta, de modo que a própria matriz armazena
    existência e peso. Graus são obtidos varrendo linha (saída) ou coluna
    (entrada): O(n). Espaço: O(n²).
    """

    def __init__(self, numVertices: int) -> None:
        super().__init__(numVertices)
        self._matrix: list[list[float | None]] = [
            [None] * numVertices for _ in range(numVertices)
        ]

    def _has_edge(self, u: int, v: int) -> bool:
        return self._matrix[u][v] is not None

    def _insert_edge(self, u: int, v: int, w: float) -> None:
        self._matrix[u][v] = w

    def _delete_edge(self, u: int, v: int) -> None:
        self._matrix[u][v] = None

    def _get_edge_weight(self, u: int, v: int) -> float:
        return self._matrix[u][v]  # type: ignore[return-value]

    def _set_edge_weight(self, u: int, v: int, w: float) -> None:
        self._matrix[u][v] = w

    def _successors(self, u: int) -> list[int]:
        row = self._matrix[u]
        return [v for v in range(self._num_vertices) if row[v] is not None]

    def _predecessors(self, u: int) -> list[int]:
        return [w for w in range(self._num_vertices) if self._matrix[w][u] is not None]

    def getVertexInDegree(self, u: int) -> int:
        self._validate_vertex(u)
        return len(self._predecessors(u))

    def getVertexOutDegree(self, u: int) -> int:
        self._validate_vertex(u)
        return len(self._successors(u))
