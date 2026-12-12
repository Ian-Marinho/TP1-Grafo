"""Gera os graficos para o relatorio cientifico."""

import csv
from pathlib import Path
import matplotlib.pyplot as plt

VALIDACAO = Path("dados/validacao")
RESULTADOS = Path("dados/resultados")
SAIDA = Path("dados/figuras")

GRAFOS = ["discussoes", "issues", "revisao", "consolidado"]
NOMES = ["Discussões", "Issues", "Revisão", "Consolidado"]


def carregar_csv(caminho):
    with caminho.open(encoding="utf-8") as arquivo:
        return list(csv.DictReader(arquivo))


def salvar(nome):
    plt.tight_layout()
    caminho = SAIDA / f"{nome}.png"
    plt.savefig(caminho, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"Gerado: {caminho}")


def grafico_pagerank():

    dados = carregar_csv(
        RESULTADOS / "consolidado.csv"
    )

    ativos = [
        linha for linha in dados
        if linha["ativo"] == "1"
    ]

    top = sorted(
        ativos,
        key=lambda x: float(x["pagerank"]),
        reverse=True
    )[:10]

    top.reverse()

    usuarios = [x["Label"] for x in top]
    valores = [float(x["pagerank"]) for x in top]

    plt.figure(figsize=(10, 6))
    plt.barh(usuarios, valores)
    plt.xlabel("PageRank")
    plt.ylabel("Usuários")
    plt.title("Top 10 usuários — Grafo consolidado")
    plt.grid(axis="x", alpha=0.2)

    salvar("01_pagerank")


def grafico_comunidades():

    dados = carregar_csv(
        VALIDACAO / "estabilidade_comunidades.csv"
    )

    plt.figure(figsize=(10, 6))

    for grafo, nome in zip(GRAFOS, NOMES):

        linhas = [
            x for x in dados if x["grafo"] == grafo
        ]

        sementes = [x["semente"] for x in linhas]

        valores = [
            float(x["percentual_maior_comunidade"])
            for x in linhas
        ]

        plt.plot(
            sementes, valores,
            marker="o", label=nome
        )

    plt.xlabel("Semente aleatória")
    plt.ylabel("Usuários na maior comunidade (%)")
    plt.title("Concentração das comunidades")
    plt.ylim(0, 105)
    plt.legend()
    plt.grid(alpha=0.2)

    salvar("02_estabilidade_comunidades")


def grafico_modularidade():

    dados = carregar_csv(
        VALIDACAO / "modularidade.csv"
    )

    valores = [
        [
            float(x["modularidade"])
            for x in dados if x["grafo"] == grafo
        ]
        for grafo in GRAFOS
    ]

    plt.figure(figsize=(10, 6))
    plt.boxplot(valores)
    plt.xticks(range(1, 5), NOMES)
    plt.axhline(0, linestyle="--", alpha=0.5)
    plt.ylabel("Modularidade")
    plt.title("Modularidade em dez execuções por grafo")
    plt.grid(axis="y", alpha=0.2)

    salvar("03_modularidade")


def grafico_correlacao(metrica):

    dados = carregar_csv(
        VALIDACAO / "correlacao_participacao.csv"
    )

    aberturas = []
    interacoes = []

    for grafo in GRAFOS:

        for linha in dados:

            if linha["grafo"] != grafo:
                continue

            if linha["metrica"] == "aberturas":
                aberturas.append(
                    float(linha[metrica])
                )

            elif linha["metrica"] == "interacoes_ponderadas":
                interacoes.append(
                    float(linha[metrica])
                )

    x = list(range(len(GRAFOS)))
    largura = 0.35

    plt.figure(figsize=(10, 6))

    plt.bar(
        [i - largura / 2 for i in x],
        aberturas,
        largura,
        label="Aberturas"
    )

    plt.bar(
        [i + largura / 2 for i in x],
        interacoes,
        largura,
        label="Interações ponderadas"
    )

    plt.xticks(x, NOMES)
    plt.ylim(-1, 1)
    plt.axhline(0, linestyle="--", alpha=0.5)
    plt.ylabel("Coeficiente de correlação")
    plt.title(f"PageRank × Participação — {metrica.title()}")
    plt.legend()
    plt.grid(axis="y", alpha=0.2)

    numero = "04" if metrica == "pearson" else "05"

    salvar(f"{numero}_correlacao_{metrica}")


def main():

    SAIDA.mkdir(parents=True, exist_ok=True)

    grafico_pagerank()
    grafico_comunidades()
    grafico_modularidade()
    grafico_correlacao("pearson")
    grafico_correlacao("spearman")

    print("\nTodos os gráficos foram gerados!")


if __name__ == "__main__":
    main()
