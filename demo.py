"""Demonstração da Etapa 1: todas as operações da API nas duas representações.

Uso:  python demo.py            (gera os .gexf em ./saida)
"""

import os

from grafos import AdjacencyListGraph, AdjacencyMatrixGraph, GraphError

OUT_DIR = "saida"


def titulo(texto: str) -> None:
    print(f"\n--- {texto} ---")


def demonstrar(cls) -> None:
    print("=" * 64)
    print(f" {cls.__name__}")
    print("=" * 64)

    titulo("Criação")
    g = cls(5)
    print(g, "| vazio?", g.isEmptyGraph(), "| conexo?", g.isConnected())

    titulo("Inserção de arestas")
    for u, v in [(0, 1), (0, 2), (1, 2), (3, 2), (2, 4), (0, 1)]:
        g.addEdge(u, v)
        print(f"addEdge({u}, {v}) -> arestas = {g.getEdgeCount()}")
    print("(0, 1) foi inserida duas vezes: addEdge é idempotente")
    try:
        g.addEdge(3, 3)
    except GraphError as e:
        print("addEdge(3, 3) ->", type(e).__name__, "-", e)

    titulo("Sucessores e predecessores")
    print("isSuccessor(0, 1)   =", g.isSuccessor(0, 1))
    print("isSuccessor(1, 0)   =", g.isSuccessor(1, 0))
    print("isPredecessor(3, 2) =", g.isPredecessor(3, 2))
    print("isPredecessor(2, 3) =", g.isPredecessor(2, 3))

    titulo("Divergência, convergência e incidência")
    print("isDivergent(0,1, 0,2)  =", g.isDivergent(0, 1, 0, 2))
    print("isDivergent(0,1, 1,2)  =", g.isDivergent(0, 1, 1, 2))
    print("isConvergent(1,2, 3,2) =", g.isConvergent(1, 2, 3, 2))
    print("isConvergent(0,1, 0,2) =", g.isConvergent(0, 1, 0, 2))
    print("isIncident(2,4, 4)     =", g.isIncident(2, 4, 4))
    print("isIncident(2,4, 0)     =", g.isIncident(2, 4, 0))

    titulo("Graus")
    for v in range(g.getVertexCount()):
        print(f"v{v}: entrada = {g.getVertexInDegree(v)}, saída = {g.getVertexOutDegree(v)}")

    titulo("Pesos")
    print("peso inicial do vértice 0 =", g.getVertexWeight(0))
    g.setVertexWeight(0, 2.5)
    print("setVertexWeight(0, 2.5) -> ", g.getVertexWeight(0))
    print("peso inicial da aresta (0, 1) =", g.getEdgeWeight(0, 1))
    g.setEdgeWeight(0, 1, 4.0)
    print("setEdgeWeight(0, 1, 4.0) ->", g.getEdgeWeight(0, 1))
    try:
        g.getEdgeWeight(4, 0)
    except GraphError as e:
        print("getEdgeWeight(4, 0) ->", type(e).__name__, "-", e)
    try:
        g.getVertexInDegree(9)
    except GraphError as e:
        print("getVertexInDegree(9) ->", type(e).__name__, "-", e)

    titulo("Remoção e conectividade fraca")
    print("conexo?", g.isConnected())
    g.removeEdge(2, 4)
    print("removeEdge(2, 4) -> arestas =", g.getEdgeCount(), "| conexo?", g.isConnected())
    try:
        g.removeEdge(2, 4)
    except GraphError as e:
        print("removeEdge(2, 4) de novo ->", type(e).__name__, "-", e)

    titulo("Grafo vazio e completo")
    k = cls(3)
    print("novo grafo com 3 vértices: vazio?", k.isEmptyGraph(), "| completo?", k.isCompleteGraph())
    for u in range(3):
        for v in range(3):
            if u != v:
                k.addEdge(u, v)
    print("após inserir as 6 arestas: vazio?", k.isEmptyGraph(), "| completo?", k.isCompleteGraph())
    k.removeEdge(1, 0)
    print("após remover (1, 0): completo?", k.isCompleteGraph())

    titulo("Exportação para o Gephi")
    os.makedirs(OUT_DIR, exist_ok=True)
    for v, nome in enumerate(["ana", "bruno", "carla", "davi", "eva"]):
        g.setVertexLabel(v, nome)
    path = os.path.join(OUT_DIR, f"demo_{cls.__name__}.gexf")
    g.exportToGEPHI(path)
    print("arquivo gerado:", path)
    print()


def main() -> None:
    for cls in (AdjacencyMatrixGraph, AdjacencyListGraph):
        demonstrar(cls)


if __name__ == "__main__":
    main()
