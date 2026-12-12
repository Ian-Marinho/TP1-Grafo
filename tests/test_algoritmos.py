import unittest
from grafos import AdjacencyListGraph, AdjacencyMatrixGraph
from analise.pagerank import pagerank
from analise.label_propagation import label_propagation


class TestAlgoritmos(unittest.TestCase):
    def test_pagerank_ciclo(self):
        for classe in (AdjacencyListGraph, AdjacencyMatrixGraph):
            g = classe(3)
            for u in range(3):
                g.addEdge(u, (u + 1) % 3)
            for valor in pagerank(g).values():
                self.assertAlmostEqual(valor, 1 / 3)

    def test_pagerank_pesos(self):
        for classe in (AdjacencyListGraph, AdjacencyMatrixGraph):
            g = classe(3)
            g.addEdge(0, 1)
            g.addEdge(0, 2)
            g.setEdgeWeight(0, 1, 9)
            r = pagerank(g)
            self.assertAlmostEqual(sum(r.values()), 1)
            self.assertGreater(r[1], r[2])
            self.assertGreater(r[2], r[0])

    def test_comunidades(self):
        for classe in (AdjacencyListGraph, AdjacencyMatrixGraph):
            g = classe(5)
            g.addEdge(0, 1)
            g.addEdge(2, 3)
            r = label_propagation(g)
            self.assertEqual(r[0], r[1])
            self.assertEqual(r[2], r[3])
            self.assertEqual(len(set(r.values())), 3)

    def test_sem_arestas(self):
        g = AdjacencyListGraph(4)
        self.assertEqual(pagerank(g), dict.fromkeys(range(4), 0.25))
        self.assertEqual(len(set(label_propagation(g).values())), 4)

    def test_pesos_negativos(self):
        g = AdjacencyListGraph(2)
        g.addEdge(0, 1)
        g.setEdgeWeight(0, 1, -1)
        for algoritmo in (pagerank, label_propagation):
            with self.assertRaises(ValueError):
                algoritmo(g)

    def test_equivalencia(self):
        a, b = AdjacencyListGraph(4), AdjacencyMatrixGraph(4)
        for g in (a, b):
            for u, v, w in [(0, 1, 2), (1, 0, 3), (1, 2, 1), (2, 3, 4)]:
                g.addEdge(u, v)
                g.setEdgeWeight(u, v, w)
        self.assertEqual(pagerank(a), pagerank(b))
        self.assertEqual(label_propagation(a), label_propagation(b))


if __name__ == '__main__':
    unittest.main()
