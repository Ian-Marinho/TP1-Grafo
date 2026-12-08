"""Testes da construção dos grafos a partir das interações."""

import csv
import tempfile
import unittest
from pathlib import Path

from analise.construcao import construir_grafos, exportar, vertices_ativos
from grafos import AdjacencyListGraph, AdjacencyMatrixGraph


def inter(rede, origem, destino, peso):
    tipo = {"discussoes": "comentario", "issues": "fechamento", "revisao": "revisao"}[rede]
    return {"id": f"{origem}{destino}{peso}", "tipo": tipo, "rede": rede,
            "origem": origem, "destino": destino, "peso": peso}


DADOS = {
    "interacoes": [
        inter("discussoes", "bia", "ana", 2.0),
        inter("discussoes", "bia", "ana", 2.0),
        inter("discussoes", "caio", "ana", 2.0),
        inter("issues", "bia", "ana", 3.0),
        inter("revisao", "ana", "bia", 4.0),
        inter("revisao", "ana", "bia", 5.0),
        inter("revisao", "dani", "caio", 4.0),
    ],
    "aberturas": {"ana": {"issues": 3, "prs": 1}, "bia": {"issues": 0, "prs": 2},
                  "eva": {"issues": 9, "prs": 0}},
}


class ConstrucaoTest(unittest.TestCase):
    def setUp(self):
        self.usuarios, self.g = construir_grafos(DADOS)
        self.i = self.usuarios.indice

    def test_indice_global_e_ordenado(self):
        # eva só abriu issues, sem interação: não vira vértice
        self.assertEqual(self.usuarios.logins, ["ana", "bia", "caio", "dani"])
        for g in self.g.values():
            self.assertEqual(g.getVertexCount(), 4)
            self.assertEqual(g.getVertexLabel(self.i("caio")), "caio")

    def test_pesos_acumulados_por_par(self):
        d = self.g["discussoes"]
        self.assertEqual(d.getEdgeWeight(self.i("bia"), self.i("ana")), 4.0)
        self.assertEqual(d.getEdgeCount(), 2)
        r = self.g["revisao"]
        self.assertEqual(r.getEdgeWeight(self.i("ana"), self.i("bia")), 9.0)

    def test_redes_separadas(self):
        self.assertFalse(self.g["issues"].hasEdge(self.i("ana"), self.i("bia")))
        self.assertEqual(self.g["issues"].getEdgeCount(), 1)

    def test_consolidado_soma_as_redes(self):
        c = self.g["consolidado"]
        self.assertEqual(c.getEdgeWeight(self.i("bia"), self.i("ana")), 4.0 + 3.0)
        self.assertEqual(c.getEdgeCount(), 4)
        total = sum(w for _, _, w in c.edges())
        partes = sum(w for n in ("discussoes", "issues", "revisao") for _, _, w in self.g[n].edges())
        self.assertEqual(total, partes)

    def test_peso_do_vertice_e_aberturas(self):
        c = self.g["consolidado"]
        self.assertEqual(c.getVertexWeight(self.i("ana")), 4.0)
        self.assertEqual(c.getVertexWeight(self.i("dani")), 0.0)

    def test_vertices_isolados_nas_redes_especificas(self):
        self.assertEqual(vertices_ativos(self.g["issues"]), 2)
        self.assertFalse(self.g["issues"].isConnected())

    def test_representacoes_equivalentes(self):
        _, gm = construir_grafos(DADOS, "matriz")
        self.assertIsInstance(gm["consolidado"], AdjacencyMatrixGraph)
        self.assertIsInstance(self.g["consolidado"], AdjacencyListGraph)
        for nome in gm:
            self.assertEqual(list(gm[nome].edges()), list(self.g[nome].edges()))

    def test_sem_interacoes(self):
        with self.assertRaises(ValueError):
            construir_grafos({"interacoes": [], "aberturas": {}})

    def test_exportar(self):
        with tempfile.TemporaryDirectory() as d:
            arquivos = exportar(self.usuarios, self.g, d)
            nomes = sorted(p.name for p in arquivos)
            self.assertEqual(nomes, ["consolidado.gexf", "discussoes.gexf", "issues.gexf",
                                     "revisao.gexf", "usuarios.csv"])
            with open(Path(d) / "usuarios.csv", encoding="utf-8") as f:
                linhas = list(csv.DictReader(f))
            self.assertEqual(linhas[0], {"indice": "0", "login": "ana", "aberturas": "4"})


if __name__ == "__main__":
    unittest.main()
