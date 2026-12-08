"""API comum para grafos simples e direcionados.

Tudo o que não depende da representação interna (validação, pesos e rótulos de
vértices, contagem de arestas, consultas derivadas, conectividade, exportação)
fica aqui. As classes concretas implementam apenas o armazenamento das arestas.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections import deque
from typing import Iterator
from xml.sax.saxutils import quoteattr

from .exceptions import (
    EdgeNotFoundError,
    InvalidVertexError,
    InvalidWeightError,
    SelfLoopError,
)

DEFAULT_VERTEX_WEIGHT = 0.0
"""Peso inicial de todo vértice."""

DEFAULT_EDGE_WEIGHT = 1.0
"""Peso atribuído a uma aresta no momento em que ela é inserida."""


class AbstractGraph(ABC):
    """Grafo simples e direcionado com vértices 0..numVertices-1.

    Regras (seção 2.4 do enunciado):
      * não há laços nem arestas múltiplas; ``addEdge`` é idempotente;
      * índices inválidos lançam ``InvalidVertexError``;
      * consultar/alterar o peso de aresta inexistente lança ``EdgeNotFoundError``.
    """

    def __init__(self, numVertices: int) -> None:
        if isinstance(numVertices, bool) or not isinstance(numVertices, int):
            raise TypeError("numVertices deve ser um inteiro")
        if numVertices < 1:
            raise ValueError("numVertices deve ser >= 1")
        self._num_vertices = numVertices
        self._edge_count = 0
        self._vertex_weights = [DEFAULT_VERTEX_WEIGHT] * numVertices
        self._vertex_labels: list[str | None] = [None] * numVertices

    # ------------------------------------------------------------------ #
    # Validação (auxiliares compartilhados)
    # ------------------------------------------------------------------ #
    def _validate_vertex(self, v: int) -> None:
        if isinstance(v, bool) or not isinstance(v, int):
            raise InvalidVertexError(f"índice de vértice deve ser inteiro: {v!r}")
        if not 0 <= v < self._num_vertices:
            raise InvalidVertexError(
                f"vértice {v} fora do intervalo [0, {self._num_vertices - 1}]"
            )

    def _validate_pair(self, u: int, v: int) -> None:
        self._validate_vertex(u)
        self._validate_vertex(v)

    def _require_edge(self, u: int, v: int) -> None:
        if not self.hasEdge(u, v):
            raise EdgeNotFoundError(f"aresta ({u}, {v}) não existe")

    @staticmethod
    def _validate_weight(w: float) -> float:
        if isinstance(w, bool) or not isinstance(w, (int, float)):
            raise InvalidWeightError(f"peso deve ser número real: {w!r}")
        w = float(w)
        if not math.isfinite(w):
            raise InvalidWeightError(f"peso deve ser finito: {w!r}")
        return w

    # ------------------------------------------------------------------ #
    # Operações dependentes da representação
    # ------------------------------------------------------------------ #
    @abstractmethod
    def _has_edge(self, u: int, v: int) -> bool: ...

    @abstractmethod
    def _insert_edge(self, u: int, v: int, w: float) -> None:
        """Insere (u, v) com peso w. Chamado apenas se a aresta não existe."""

    @abstractmethod
    def _delete_edge(self, u: int, v: int) -> None:
        """Remove (u, v). Chamado apenas se a aresta existe."""

    @abstractmethod
    def _get_edge_weight(self, u: int, v: int) -> float: ...

    @abstractmethod
    def _set_edge_weight(self, u: int, v: int, w: float) -> None: ...

    @abstractmethod
    def _successors(self, u: int) -> list[int]: ...

    @abstractmethod
    def _predecessors(self, u: int) -> list[int]: ...

    @abstractmethod
    def getVertexInDegree(self, u: int) -> int: ...

    @abstractmethod
    def getVertexOutDegree(self, u: int) -> int: ...

    # ------------------------------------------------------------------ #
    # API pública
    # ------------------------------------------------------------------ #
    def getVertexCount(self) -> int:
        return self._num_vertices

    def getEdgeCount(self) -> int:
        return self._edge_count

    def hasEdge(self, u: int, v: int) -> bool:
        self._validate_pair(u, v)
        return self._has_edge(u, v)

    def addEdge(self, u: int, v: int) -> None:
        self._validate_pair(u, v)
        if u == v:
            raise SelfLoopError(f"laço ({u}, {u}) não é permitido em grafo simples")
        if self._has_edge(u, v):
            return  # idempotente: mantém a aresta e o peso atuais
        self._insert_edge(u, v, DEFAULT_EDGE_WEIGHT)
        self._edge_count += 1

    def removeEdge(self, u: int, v: int) -> None:
        self._validate_pair(u, v)
        self._require_edge(u, v)
        self._delete_edge(u, v)
        self._edge_count -= 1

    def isSuccessor(self, u: int, v: int) -> bool:
        """True se v é sucessor de u, isto é, se existe (u, v)."""
        return self.hasEdge(u, v)

    def isPredecessor(self, u: int, v: int) -> bool:
        """True se u é predecessor de v, isto é, se existe (u, v)."""
        return self.hasEdge(u, v)

    def isDivergent(self, u1: int, v1: int, u2: int, v2: int) -> bool:
        """True se (u1,v1) e (u2,v2) são arestas existentes e distintas com mesma origem."""
        self._validate_pair(u1, v1)
        self._validate_pair(u2, v2)
        return (
            u1 == u2
            and v1 != v2
            and self._has_edge(u1, v1)
            and self._has_edge(u2, v2)
        )

    def isConvergent(self, u1: int, v1: int, u2: int, v2: int) -> bool:
        """True se (u1,v1) e (u2,v2) são arestas existentes e distintas com mesmo destino."""
        self._validate_pair(u1, v1)
        self._validate_pair(u2, v2)
        return (
            v1 == v2
            and u1 != u2
            and self._has_edge(u1, v1)
            and self._has_edge(u2, v2)
        )

    def isIncident(self, u: int, v: int, x: int) -> bool:
        """True se a aresta (u, v) existe e x é uma de suas extremidades."""
        self._validate_pair(u, v)
        self._validate_vertex(x)
        return self._has_edge(u, v) and x in (u, v)

    def setVertexWeight(self, v: int, w: float) -> None:
        self._validate_vertex(v)
        self._vertex_weights[v] = self._validate_weight(w)

    def getVertexWeight(self, v: int) -> float:
        self._validate_vertex(v)
        return self._vertex_weights[v]

    def setEdgeWeight(self, u: int, v: int, w: float) -> None:
        self._validate_pair(u, v)
        self._require_edge(u, v)
        self._set_edge_weight(u, v, self._validate_weight(w))

    def getEdgeWeight(self, u: int, v: int) -> float:
        self._validate_pair(u, v)
        self._require_edge(u, v)
        return self._get_edge_weight(u, v)

    def isConnected(self) -> bool:
        """Conectividade fraca: BFS ignorando a orientação das arestas."""
        visited = [False] * self._num_vertices
        visited[0] = True
        queue = deque([0])
        reached = 1
        while queue:
            u = queue.popleft()
            for w in (*self._successors(u), *self._predecessors(u)):
                if not visited[w]:
                    visited[w] = True
                    reached += 1
                    queue.append(w)
        return reached == self._num_vertices

    def isEmptyGraph(self) -> bool:
        return self._edge_count == 0

    def isCompleteGraph(self) -> bool:
        """Completo direcionado: (u, v) e (v, u) para todo par de vértices distintos."""
        n = self._num_vertices
        return self._edge_count == n * (n - 1)

    # ------------------------------------------------------------------ #
    # Extras (úteis na Etapa 2; não substituem a API obrigatória)
    # ------------------------------------------------------------------ #
    def getSuccessors(self, u: int) -> list[int]:
        self._validate_vertex(u)
        return sorted(self._successors(u))

    def getPredecessors(self, u: int) -> list[int]:
        self._validate_vertex(u)
        return sorted(self._predecessors(u))

    def edges(self) -> Iterator[tuple[int, int, float]]:
        """Itera sobre (u, v, peso) em ordem de origem e destino."""
        for u in range(self._num_vertices):
            for v in sorted(self._successors(u)):
                yield u, v, self._get_edge_weight(u, v)

    def setVertexLabel(self, v: int, label: str) -> None:
        """Rótulo usado na exportação (na Etapa 2, o login do usuário)."""
        self._validate_vertex(v)
        self._vertex_labels[v] = str(label)

    def getVertexLabel(self, v: int) -> str:
        self._validate_vertex(v)
        label = self._vertex_labels[v]
        return label if label is not None else str(v)

    # ------------------------------------------------------------------ #
    # Exportação
    # ------------------------------------------------------------------ #
    def exportToGEPHI(self, path: str) -> None:
        """Gera um arquivo GEXF 1.3 (dirigido) com pesos de vértices e arestas."""
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<gexf xmlns="http://gexf.net/1.3" version="1.3">',
            '  <graph mode="static" defaultedgetype="directed">',
            '    <attributes class="node">',
            '      <attribute id="0" title="weight" type="double"/>',
            "    </attributes>",
            "    <nodes>",
        ]
        for v in range(self._num_vertices):
            lines.append(
                f'      <node id="{v}" label={quoteattr(self.getVertexLabel(v))}>'
                f'<attvalues><attvalue for="0" value="{self._vertex_weights[v]!r}"/>'
                "</attvalues></node>"
            )
        lines += ["    </nodes>", "    <edges>"]
        for i, (u, v, w) in enumerate(self.edges()):
            lines.append(
                f'      <edge id="{i}" source="{u}" target="{v}" weight="{w!r}"/>'
            )
        lines += ["    </edges>", "  </graph>", "</gexf>", ""]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}(vertices={self._num_vertices}, "
            f"arestas={self._edge_count})"
        )
