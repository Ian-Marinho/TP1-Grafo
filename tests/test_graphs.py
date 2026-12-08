"""Testes unitários da biblioteca (unittest da biblioteca padrão).

Os mesmos testes rodam para as duas representações via ``GraphContract``;
``EquivalenceTest`` aplica sequências aleatórias às duas e compara o estado.

Executar a partir da raiz do projeto:  python -m unittest -v
"""

import os
import random
import tempfile
import unittest
import xml.etree.ElementTree as ET

from grafos import (
    DEFAULT_EDGE_WEIGHT,
    DEFAULT_VERTEX_WEIGHT,
    AbstractGraph,
    AdjacencyListGraph,
    AdjacencyMatrixGraph,
    EdgeNotFoundError,
    GraphError,
    InvalidVertexError,
    InvalidWeightError,
    SelfLoopError,
)

GEXF_NS = {"g": "http://gexf.net/1.3"}


class GraphContract:
    """Testes de comportamento comuns; a subclasse define ``graph_class``."""

    graph_class: type[AbstractGraph]

    def make(self, n: int = 5) -> AbstractGraph:
        return self.graph_class(n)

    # --- construção --------------------------------------------------- #
    def test_novo_grafo_sem_arestas(self):
        g = self.make(4)
        self.assertEqual(g.getVertexCount(), 4)
        self.assertEqual(g.getEdgeCount(), 0)
        self.assertTrue(g.isEmptyGraph())

    def test_construtor_invalido(self):
        for bad in (0, -3):
            with self.assertRaises(ValueError):
                self.graph_class(bad)
        for bad in (2.5, "3", True, None):
            with self.assertRaises(TypeError):
                self.graph_class(bad)

    def test_abstract_nao_instancia(self):
        with self.assertRaises(TypeError):
            AbstractGraph(3)  # type: ignore[abstract]

    # --- inserção e remoção ------------------------------------------- #
    def test_add_edge(self):
        g = self.make()
        g.addEdge(0, 1)
        self.assertTrue(g.hasEdge(0, 1))
        self.assertFalse(g.hasEdge(1, 0))  # direcionado
        self.assertEqual(g.getEdgeCount(), 1)
        self.assertFalse(g.isEmptyGraph())

    def test_add_edge_idempotente(self):
        g = self.make()
        g.addEdge(0, 1)
        g.setEdgeWeight(0, 1, 7.5)
        g.addEdge(0, 1)
        self.assertEqual(g.getEdgeCount(), 1)
        self.assertEqual(g.getEdgeWeight(0, 1), 7.5)  # peso preservado
        self.assertEqual(g.getVertexOutDegree(0), 1)

    def test_laco_proibido(self):
        g = self.make()
        with self.assertRaises(SelfLoopError):
            g.addEdge(2, 2)
        self.assertEqual(g.getEdgeCount(), 0)

    def test_remove_edge(self):
        g = self.make()
        g.addEdge(0, 1)
        g.addEdge(1, 0)
        g.removeEdge(0, 1)
        self.assertFalse(g.hasEdge(0, 1))
        self.assertTrue(g.hasEdge(1, 0))
        self.assertEqual(g.getEdgeCount(), 1)
        self.assertEqual(g.getVertexInDegree(1), 0)

    def test_remove_edge_inexistente(self):
        g = self.make()
        with self.assertRaises(EdgeNotFoundError):
            g.removeEdge(0, 1)
        self.assertEqual(g.getEdgeCount(), 0)

    def test_readicionar_apos_remover_usa_peso_padrao(self):
        g = self.make()
        g.addEdge(0, 1)
        g.setEdgeWeight(0, 1, 9.0)
        g.removeEdge(0, 1)
        g.addEdge(0, 1)
        self.assertEqual(g.getEdgeWeight(0, 1), DEFAULT_EDGE_WEIGHT)

    # --- índices inválidos -------------------------------------------- #
    def test_indices_invalidos(self):
        g = self.make(3)
        calls = [
            lambda: g.hasEdge(0, 3),
            lambda: g.addEdge(-1, 0),
            lambda: g.removeEdge(0, 5),
            lambda: g.isSuccessor(3, 0),
            lambda: g.isPredecessor(0, 3),
            lambda: g.isDivergent(0, 1, 0, 9),
            lambda: g.isConvergent(9, 1, 0, 1),
            lambda: g.isIncident(0, 1, 3),
            lambda: g.getVertexInDegree(3),
            lambda: g.getVertexOutDegree(-1),
            lambda: g.setVertexWeight(3, 1.0),
            lambda: g.getVertexWeight(3),
            lambda: g.setEdgeWeight(0, 3, 1.0),
            lambda: g.getEdgeWeight(3, 0),
            lambda: g.hasEdge(0.0, 1),
            lambda: g.hasEdge(True, 1),
        ]
        for call in calls:
            with self.assertRaises(InvalidVertexError):
                call()

    def test_excecoes_sao_graph_error(self):
        g = self.make(2)
        for call in (lambda: g.hasEdge(0, 9), lambda: g.addEdge(1, 1),
                     lambda: g.getEdgeWeight(0, 1), lambda: g.setVertexWeight(0, "x")):
            with self.assertRaises(GraphError):
                call()

    # --- relações ----------------------------------------------------- #
    def test_sucessor_predecessor(self):
        g = self.make()
        g.addEdge(1, 3)
        self.assertTrue(g.isSuccessor(1, 3))
        self.assertTrue(g.isPredecessor(1, 3))
        self.assertFalse(g.isSuccessor(3, 1))
        self.assertFalse(g.isPredecessor(3, 1))

    def test_divergente(self):
        g = self.make()
        g.addEdge(0, 1)
        g.addEdge(0, 2)
        g.addEdge(3, 2)
        self.assertTrue(g.isDivergent(0, 1, 0, 2))
        self.assertFalse(g.isDivergent(0, 1, 3, 2))  # origens diferentes
        self.assertFalse(g.isDivergent(0, 1, 0, 1))  # mesma aresta
        self.assertFalse(g.isDivergent(0, 1, 0, 4))  # (0,4) não existe

    def test_convergente(self):
        g = self.make()
        g.addEdge(0, 2)
        g.addEdge(1, 2)
        g.addEdge(1, 3)
        self.assertTrue(g.isConvergent(0, 2, 1, 2))
        self.assertFalse(g.isConvergent(0, 2, 1, 3))  # destinos diferentes
        self.assertFalse(g.isConvergent(0, 2, 0, 2))  # mesma aresta
        self.assertFalse(g.isConvergent(0, 2, 4, 2))  # (4,2) não existe

    def test_incidente(self):
        g = self.make()
        g.addEdge(0, 1)
        self.assertTrue(g.isIncident(0, 1, 0))
        self.assertTrue(g.isIncident(0, 1, 1))
        self.assertFalse(g.isIncident(0, 1, 2))
        self.assertFalse(g.isIncident(1, 0, 1))  # aresta inexistente

    # --- graus -------------------------------------------------------- #
    def test_graus(self):
        g = self.make()
        for u, v in [(0, 1), (0, 2), (0, 3), (1, 2), (3, 2)]:
            g.addEdge(u, v)
        self.assertEqual(g.getVertexOutDegree(0), 3)
        self.assertEqual(g.getVertexInDegree(0), 0)
        self.assertEqual(g.getVertexInDegree(2), 3)
        self.assertEqual(g.getVertexOutDegree(2), 0)
        self.assertEqual(g.getVertexInDegree(4), 0)
        total_in = sum(g.getVertexInDegree(v) for v in range(5))
        total_out = sum(g.getVertexOutDegree(v) for v in range(5))
        self.assertEqual(total_in, g.getEdgeCount())
        self.assertEqual(total_out, g.getEdgeCount())

    # --- pesos -------------------------------------------------------- #
    def test_peso_vertice(self):
        g = self.make()
        self.assertEqual(g.getVertexWeight(0), DEFAULT_VERTEX_WEIGHT)
        g.setVertexWeight(0, 3)
        self.assertEqual(g.getVertexWeight(0), 3.0)
        self.assertIsInstance(g.getVertexWeight(0), float)
        g.setVertexWeight(0, -1.25)
        self.assertEqual(g.getVertexWeight(0), -1.25)

    def test_peso_aresta(self):
        g = self.make()
        g.addEdge(0, 1)
        self.assertEqual(g.getEdgeWeight(0, 1), DEFAULT_EDGE_WEIGHT)
        g.setEdgeWeight(0, 1, 4.5)
        self.assertEqual(g.getEdgeWeight(0, 1), 4.5)
        g.setEdgeWeight(0, 1, 0.0)  # zero é peso válido e não remove a aresta
        self.assertTrue(g.hasEdge(0, 1))
        self.assertEqual(g.getEdgeWeight(0, 1), 0.0)

    def test_peso_aresta_inexistente(self):
        g = self.make()
        with self.assertRaises(EdgeNotFoundError):
            g.getEdgeWeight(0, 1)
        with self.assertRaises(EdgeNotFoundError):
            g.setEdgeWeight(0, 1, 2.0)
        self.assertFalse(g.hasEdge(0, 1))

    def test_peso_invalido(self):
        g = self.make()
        g.addEdge(0, 1)
        for bad in ("2", None, True, float("nan"), float("inf")):
            with self.assertRaises(InvalidWeightError):
                g.setEdgeWeight(0, 1, bad)
            with self.assertRaises(InvalidWeightError):
                g.setVertexWeight(0, bad)

    # --- propriedades globais ----------------------------------------- #
    def test_conexo_fraco(self):
        g = self.make(4)
        self.assertFalse(g.isConnected())
        g.addEdge(0, 1)
        g.addEdge(2, 1)  # 2 só alcança 1; conexão fraca ignora direção
        self.assertFalse(g.isConnected())
        g.addEdge(3, 2)
        self.assertTrue(g.isConnected())
        g.removeEdge(2, 1)
        self.assertFalse(g.isConnected())

    def test_um_vertice(self):
        g = self.make(1)
        self.assertTrue(g.isConnected())
        self.assertTrue(g.isEmptyGraph())
        self.assertTrue(g.isCompleteGraph())

    def test_completo(self):
        n = 4
        g = self.make(n)
        self.assertFalse(g.isCompleteGraph())
        for u in range(n):
            for v in range(n):
                if u != v:
                    g.addEdge(u, v)
        self.assertTrue(g.isCompleteGraph())
        self.assertEqual(g.getEdgeCount(), n * (n - 1))
        g.removeEdge(2, 1)  # falta apenas um sentido
        self.assertFalse(g.isCompleteGraph())

    def test_torneio_nao_e_completo(self):
        g = self.make(3)
        g.addEdge(0, 1)
        g.addEdge(1, 2)
        g.addEdge(0, 2)
        self.assertFalse(g.isCompleteGraph())

    # --- exportação --------------------------------------------------- #
    def test_export_gexf(self):
        g = self.make(3)
        g.addEdge(0, 1)
        g.addEdge(2, 0)
        g.setEdgeWeight(2, 0, 5.5)
        g.setVertexWeight(1, 2.0)
        g.setVertexLabel(0, "alice & <bob>")
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "g.gexf")
            g.exportToGEPHI(path)
            root = ET.parse(path).getroot()
        graph = root.find("g:graph", GEXF_NS)
        self.assertEqual(graph.get("defaultedgetype"), "directed")
        nodes = graph.findall("g:nodes/g:node", GEXF_NS)
        self.assertEqual(len(nodes), 3)
        self.assertEqual(nodes[0].get("label"), "alice & <bob>")
        weight_v1 = nodes[1].find("g:attvalues/g:attvalue", GEXF_NS).get("value")
        self.assertEqual(float(weight_v1), 2.0)
        edges = {(e.get("source"), e.get("target")): float(e.get("weight"))
                 for e in graph.findall("g:edges/g:edge", GEXF_NS)}
        self.assertEqual(edges, {("0", "1"): 1.0, ("2", "0"): 5.5})

    def test_extras_sucessores_predecessores(self):
        g = self.make()
        g.addEdge(0, 3)
        g.addEdge(0, 1)
        g.addEdge(2, 1)
        self.assertEqual(g.getSuccessors(0), [1, 3])
        self.assertEqual(g.getPredecessors(1), [0, 2])
        self.assertEqual(list(g.edges()), [(0, 1, 1.0), (0, 3, 1.0), (2, 1, 1.0)])


class AdjacencyMatrixGraphTest(GraphContract, unittest.TestCase):
    graph_class = AdjacencyMatrixGraph


class AdjacencyListGraphTest(GraphContract, unittest.TestCase):
    graph_class = AdjacencyListGraph


def snapshot(g: AbstractGraph) -> dict:
    n = g.getVertexCount()
    return {
        "edges": list(g.edges()),
        "count": g.getEdgeCount(),
        "in": [g.getVertexInDegree(v) for v in range(n)],
        "out": [g.getVertexOutDegree(v) for v in range(n)],
        "vw": [g.getVertexWeight(v) for v in range(n)],
        "connected": g.isConnected(),
        "empty": g.isEmptyGraph(),
        "complete": g.isCompleteGraph(),
    }


class EquivalenceTest(unittest.TestCase):
    """Operações aleatórias idênticas devem levar as duas classes ao mesmo estado."""

    def test_sequencias_aleatorias(self):
        rng = random.Random(2026)
        for trial in range(30):
            n = rng.randint(1, 8)
            m, l = AdjacencyMatrixGraph(n), AdjacencyListGraph(n)
            for _ in range(200):
                op = rng.choice(["add", "add", "remove", "ew", "vw", "query"])
                u, v = rng.randrange(n), rng.randrange(n)
                w = round(rng.uniform(0, 10), 2)
                x, y = rng.randrange(n), rng.randrange(n)
                results = []
                for g in (m, l):
                    try:
                        if op == "add":
                            g.addEdge(u, v)
                            results.append(None)
                        elif op == "remove":
                            g.removeEdge(u, v)
                            results.append(None)
                        elif op == "ew":
                            g.setEdgeWeight(u, v, w)
                            results.append(None)
                        elif op == "vw":
                            g.setVertexWeight(u, float(v))
                            results.append(None)
                        else:
                            results.append((g.isDivergent(u, v, u, x),
                                            g.isConvergent(u, v, x, v),
                                            g.isIncident(u, v, y)))
                    except GraphError as exc:
                        results.append(type(exc))
                self.assertEqual(results[0], results[1], f"trial {trial}, op {op}")
            self.assertEqual(snapshot(m), snapshot(l), f"trial {trial}")


if __name__ == "__main__":
    unittest.main()
