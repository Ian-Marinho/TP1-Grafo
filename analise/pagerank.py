"""PageRank ponderado para grafos direcionados."""
from grafos import AbstractGraph


def pagerank(grafo: AbstractGraph, d=0.85, max_iter=1000, tolerancia=1e-10):
    if not 0 < d < 1 or max_iter < 1 or tolerancia <= 0:
        raise ValueError('Parâmetros inválidos')
    n = grafo.getVertexCount()
    saidas = [[] for _ in range(n)]
    totais = [0.0] * n
    for u, v, peso in grafo.edges():
        if peso < 0:
            raise ValueError('PageRank exige pesos não negativos')
        if peso > 0:
            saidas[u].append((v, peso))
            totais[u] += peso
    ranking = [1 / n] * n
    for _ in range(max_iter):
        massa = sum(ranking[u] for u in range(n) if totais[u] == 0)
        novo = [(1 - d) / n + d * massa / n] * n
        for u in range(n):
            for v, peso in saidas[u]:
                novo[v] += d * ranking[u] * peso / totais[u]
        erro = sum(abs(a - b) for a, b in zip(novo, ranking))
        ranking = novo
        if erro < tolerancia:
            return dict(enumerate(ranking))
    raise RuntimeError('PageRank não convergiu no limite de iterações')
