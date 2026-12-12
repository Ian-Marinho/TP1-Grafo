"""Avalia a modularidade das comunidades encontradas."""

import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev

from analise.construcao import (
    carregar_interacoes,
    construir_grafos
)
from analise.label_propagation import label_propagation


def modularidade(grafo, comunidades):

    graus = defaultdict(float)
    pesos_internos = defaultdict(float)
    graus_comunidades = defaultdict(float)

    peso_total = 0.0

    # Projecao nao direcionada ponderada
    for u, v, peso in grafo.edges():

        if peso < 0:
            raise ValueError("Peso negativo encontrado")

        graus[u] += peso
        graus[v] += peso

        peso_total += peso

        if comunidades[u] == comunidades[v]:
            pesos_internos[comunidades[u]] += peso

    if peso_total == 0:
        return 0.0

    # Soma dos graus ponderados de cada comunidade
    for u in range(grafo.getVertexCount()):

        comunidade = comunidades[u]

        graus_comunidades[comunidade] += graus[u]

    # Calculo da modularidade
    q = 0.0

    for comunidade, grau in graus_comunidades.items():

        interno = pesos_internos[comunidade]

        q += (
            interno / peso_total
            - (grau / (2 * peso_total)) ** 2
        )

    return q


def main():

    dados = carregar_interacoes("dados/interacoes.json")

    usuarios, grafos = construir_grafos(dados, "lista")

    sementes = [0, 1, 2, 3, 4, 5, 10, 20, 42, 100]

    pasta = Path("dados/validacao")
    pasta.mkdir(parents=True, exist_ok=True)

    resultados = []

    for nome, grafo in grafos.items():

        print(f"\n=== {nome.upper()} ===")

        valores = []

        for seed in sementes:

            comunidades = label_propagation(
                grafo, seed=seed
            )

            q = modularidade(grafo, comunidades)

            valores.append(q)

            resultados.append([nome, seed, q])

            print(
                f"Semente: {seed:3d} | "
                f"Modularidade: {q:.8f}"
            )

        print("\nResumo:")
        print(f"Media: {mean(valores):.8f}")
        print(f"Minimo: {min(valores):.8f}")
        print(f"Maximo: {max(valores):.8f}")
        print(f"Desvio padrao: {pstdev(valores):.8f}")

    caminho = pasta / "modularidade.csv"

    with caminho.open(
        "w", encoding="utf-8", newline=""
    ) as arquivo:

        writer = csv.writer(arquivo)

        writer.writerow([
            "grafo",
            "semente",
            "modularidade"
        ])

        writer.writerows(resultados)

    print(f"\nResultados salvos em {caminho}")


if __name__ == "__main__":
    main()
