
"""Avalia a estabilidade das comunidades com diferentes sementes."""

import csv
from collections import Counter
from pathlib import Path

from analise.construcao import carregar_interacoes, construir_grafos
from analise.label_propagation import label_propagation


def main():

    dados = carregar_interacoes("dados/interacoes.json")
    usuarios, grafos = construir_grafos(dados, "lista")

    sementes = [0, 1, 2, 3, 4, 5, 10, 20, 42, 100]

    pasta = Path("dados/validacao")
    pasta.mkdir(parents=True, exist_ok=True)

    resultados = []

    for nome, grafo in grafos.items():

        print(f"\n=== {nome.upper()} ===")

        ativos = [
            u for u in range(grafo.getVertexCount())
            if grafo.getVertexInDegree(u)
            or grafo.getVertexOutDegree(u)
        ]

        for seed in sementes:

            comunidades = label_propagation(
                grafo, seed=seed
            )

            tamanhos = Counter(
                comunidades[u] for u in ativos
            )

            quantidade = len(tamanhos)
            maior = max(tamanhos.values(), default=0)

            percentual = (
                100 * maior / len(ativos)
                if ativos else 0
            )

            print(
                f"Semente: {seed:3d} | "
                f"Comunidades: {quantidade:3d} | "
                f"Maior: {maior:4d} | "
                f"Concentracao: {percentual:.2f}%"
            )

            resultados.append([
                nome,
                seed,
                len(ativos),
                quantidade,
                maior,
                percentual
            ])

    caminho = pasta / "estabilidade_comunidades.csv"

    with caminho.open(
        "w", encoding="utf-8", newline=""
    ) as arquivo:

        writer = csv.writer(arquivo)

        writer.writerow([
            "grafo",
            "semente",
            "vertices_ativos",
            "quantidade_comunidades",
            "maior_comunidade",
            "percentual_maior_comunidade"
        ])

        writer.writerows(resultados)

    print(f"\nResultados salvos em {caminho}")


if __name__ == "__main__":
    main()
