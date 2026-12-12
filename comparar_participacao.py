"""Compara participacao dos usuarios com importancia estrutural."""

import csv
from pathlib import Path
from statistics import correlation

from analise.construcao import (
    carregar_interacoes,
    construir_grafos
)
from analise.pagerank import pagerank


def ordenar_ranking(valores):
    """Calcula posicoes no ranking, tratando empates."""

    ordem = sorted(
        range(len(valores)),
        key=lambda i: valores[i]
    )

    ranking = [0.0] * len(valores)

    i = 0

    while i < len(ordem):

        j = i + 1

        while (
            j < len(ordem)
            and valores[ordem[i]] == valores[ordem[j]]
        ):
            j += 1

        posicao_media = (i + 1 + j) / 2

        for k in range(i, j):
            ranking[ordem[k]] = posicao_media

        i = j

    return ranking


def pearson(x, y):
    """Calcula a correlacao linear."""

    if (
        len(x) < 2
        or len(set(x)) < 2
        or len(set(y)) < 2
    ):
        return None

    return correlation(x, y)


def spearman(x, y):
    """Calcula a correlacao entre rankings."""

    return pearson(
        ordenar_ranking(x),
        ordenar_ranking(y)
    )


def formatar(valor):

    if valor is None:
        return "Indefinido"

    return f"{valor:.6f}"


def main():

    dados = carregar_interacoes("dados/interacoes.json")

    usuarios, grafos = construir_grafos(dados, "lista")

    pasta = Path("dados/validacao")
    pasta.mkdir(parents=True, exist_ok=True)

    resultados = []

    for nome, grafo in grafos.items():

        print(f"\n=== {nome.upper()} ===")

        ranking = pagerank(grafo)

        ativos = [
            u for u in range(grafo.getVertexCount())
            if grafo.getVertexInDegree(u)
            or grafo.getVertexOutDegree(u)
        ]

        pesos_saida = [0.0] * grafo.getVertexCount()

        for u, v, peso in grafo.edges():
            pesos_saida[u] += peso

        valores_pagerank = [
            ranking[u] for u in ativos
        ]

        aberturas = [
            grafo.getVertexWeight(u)
            for u in ativos
        ]

        participacao = [
            pesos_saida[u] for u in ativos
        ]

        comparacoes = {
            "aberturas": aberturas,
            "interacoes_ponderadas": participacao
        }

        print(f"Usuarios ativos: {len(ativos)}")

        for metrica, valores in comparacoes.items():

            p = pearson(valores_pagerank, valores)

            s = spearman(valores_pagerank, valores)

            print(f"\nPageRank x {metrica}")
            print(f"Pearson:  {formatar(p)}")
            print(f"Spearman: {formatar(s)}")

            resultados.append([
                nome,
                len(ativos),
                metrica,
                p,
                s
            ])

        ordem = sorted(
            ativos,
            key=lambda u: (-ranking[u], u)
        )

        print("\nTop 10 usuarios por PageRank:")

        print(
            f"{'Usuario':30s} "
            f"{'PageRank':>12s} "
            f"{'Aberturas':>10s} "
            f"{'Peso saida':>12s}"
        )

        for u in ordem[:10]:

            print(
                f"{usuarios.login(u):30s} "
                f"{ranking[u]:12.8f} "
                f"{grafo.getVertexWeight(u):10.0f} "
                f"{pesos_saida[u]:12.0f}"
            )

    caminho = pasta / "correlacao_participacao.csv"

    with caminho.open(
        "w", encoding="utf-8", newline=""
    ) as arquivo:

        writer = csv.writer(arquivo)

        writer.writerow([
            "grafo",
            "usuarios_ativos",
            "metrica",
            "pearson",
            "spearman"
        ])

        writer.writerows(resultados)

    print(f"\nResultados salvos em {caminho}")


if __name__ == "__main__":
    main()
