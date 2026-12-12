"""Propagação assíncrona de rótulos em projeção não direcionada ponderada."""
from random import Random
from grafos import AbstractGraph


def label_propagation(grafo: AbstractGraph, seed=42, max_iter=1000):
    if max_iter < 1:
        raise ValueError('max_iter deve ser positivo')
    n = grafo.getVertexCount()
    vizinhos = [{} for _ in range(n)]
    for u, v, peso in grafo.edges():
        if peso < 0:
            raise ValueError('Label Propagation exige pesos não negativos')
        if peso > 0:
            vizinhos[u][v] = vizinhos[u].get(v, 0) + peso
            vizinhos[v][u] = vizinhos[v].get(u, 0) + peso
    rotulos = list(range(n))
    ordem = list(range(n))
    rng = Random(seed)
    for _ in range(max_iter):
        mudou = False
        rng.shuffle(ordem)
        for u in ordem:
            votos = {}
            for v, peso in vizinhos[u].items():
                r = rotulos[v]
                votos[r] = votos.get(r, 0) + peso
            if not votos:
                continue
            maior = max(votos.values())
            melhores = sorted(r for r, voto in votos.items() if voto == maior)
            if rotulos[u] not in melhores:
                rotulos[u] = rng.choice(melhores)
                mudou = True
        if not mudou:
            ids = {r: i for i, r in enumerate(sorted(set(rotulos)))}
            return {u: ids[r] for u, r in enumerate(rotulos)}
    raise RuntimeError('Label Propagation não estabilizou no limite de iterações')
