
"""Menu interativo para análise dos grafos de colaboração."""

import csv
from collections import Counter
from pathlib import Path

from analise.construcao import (
    carregar_interacoes,
    construir_grafos,
    resumo_grafos,
    exportar,
)
from analise.pagerank import pagerank
from analise.label_propagation import label_propagation


def exibir_menu():
    print("\n================================")
    print("       TP GRAFOS - ANYPS5")
    print("================================")
    print("1. Carregar dados e construir grafos")
    print("2. Exibir estatísticas dos grafos")
    print("3. Executar PageRank")
    print("4. Executar Label Propagation")
    print("5. Consultar resultados")
    print("6. Exportar resultados para o Gephi")
    print("7. Executar análise completa")
    print("0. Sair")


def selecionar_grafo(grafos):
    nomes = list(grafos)

    print("\nSelecione o grafo:")

    for i, nome in enumerate(nomes, 1):
        print(f"{i}. {nome}")

    print("0. Voltar")

    escolha = input("Opção: ").strip()

    if escolha.isdigit():
        indice = int(escolha)

        if 1 <= indice <= len(nomes):
            return nomes[indice - 1]

        if indice == 0:
            return None

    print("Opção inválida.")
    return None


def obter_ativos(grafo):
    return [
        u for u in range(grafo.getVertexCount())
        if grafo.getVertexInDegree(u)
        or grafo.getVertexOutDegree(u)
    ]


def mostrar_ranking(usuarios, grafo, ranking):
    ativos = obter_ativos(grafo)

    ordem = sorted(
        ativos,
        key=lambda u: (-ranking[u], u)
    )

    print("\nTop 10 usuários ativos por PageRank:")

    for i, u in enumerate(ordem[:10], 1):
        print(
            f"{i:2d}. {usuarios.login(u):30s} "
            f"{ranking[u]:.8f}"
        )


def mostrar_comunidades(grafo, comunidades):
    ativos = obter_ativos(grafo)

    tamanhos = Counter(
        comunidades[u] for u in ativos
    )

    isolados = grafo.getVertexCount() - len(ativos)

    print(f"\nComunidades ativas: {len(tamanhos)}")
    print(f"Vértices isolados: {isolados}")

    for comunidade, tamanho in tamanhos.most_common():
        print(
            f"Comunidade {comunidade}: "
            f"{tamanho} usuários ativos"
        )


def exportar_resultados(
    usuarios, grafos, rankings, comunidades
):
    pasta = Path("dados/resultados")
    pasta.mkdir(parents=True, exist_ok=True)

    for caminho in exportar(usuarios, grafos, pasta):
        print(f"Gerado: {caminho}")

    for nome, grafo in grafos.items():

        if nome not in rankings or nome not in comunidades:
            print(f"{nome}: análise incompleta; CSV não atualizado.")
            continue

        ativos = set(obter_ativos(grafo))
        ranking = rankings[nome]
        rotulos = comunidades[nome]

        ordem = sorted(
            ranking,
            key=lambda u: (-ranking[u], u)
        )

        caminho = pasta / f"{nome}.csv"

        with caminho.open(
            "w", encoding="utf-8", newline=""
        ) as arquivo:

            writer = csv.writer(arquivo)

            writer.writerow([
                "Id",
                "Label",
                "pagerank",
                "comunidade",
                "ativo",
                "aberturas"
            ])

            for u in ordem:
                writer.writerow([
                    u,
                    usuarios.login(u),
                    ranking[u],
                    rotulos[u],
                    int(u in ativos),
                    grafo.getVertexWeight(u)
                ])

        print(f"Gerado: {caminho}")

    print(f"\nArquivos exportados para {pasta}")


def main():
    usuarios = None
    grafos = {}
    rankings = {}
    comunidades = {}

    while True:
        exibir_menu()

        opcao = input("\nEscolha uma opção: ").strip()

        if opcao == "0":
            print("Programa encerrado.")
            break

        try:
            if opcao == "1":

                caminho = input(
                    "Arquivo [dados/interacoes.json]: "
                ).strip() or "dados/interacoes.json"

                representacao = input(
                    "Representação [lista/matriz]: "
                ).strip() or "lista"

                if representacao not in ("lista", "matriz"):
                    print("Representação inválida.")
                    continue

                dados = carregar_interacoes(caminho)

                novos_usuarios, novos_grafos = construir_grafos(
                    dados, representacao
                )

                usuarios = novos_usuarios
                grafos = novos_grafos

                rankings.clear()
                comunidades.clear()

                print("\nGrafos carregados com sucesso!")
                print(f"Usuários: {len(usuarios)}")
                print(f"Interações: {len(dados['interacoes'])}")

            elif opcao not in ("2", "3", "4", "5", "6", "7"):
                print("Opção inválida.")

            elif not grafos:
                print("Carregue os dados primeiro pela opção 1.")

            elif opcao == "2":

                print("\n" + resumo_grafos(grafos))

            elif opcao == "3":

                nome = selecionar_grafo(grafos)

                if nome is not None:
                    rankings[nome] = pagerank(grafos[nome])

                    mostrar_ranking(
                        usuarios,
                        grafos[nome],
                        rankings[nome]
                    )

            elif opcao == "4":

                nome = selecionar_grafo(grafos)

                if nome is not None:
                    comunidades[nome] = label_propagation(
                        grafos[nome], seed=42
                    )

                    mostrar_comunidades(
                        grafos[nome],
                        comunidades[nome]
                    )

            elif opcao == "5":

                nome = selecionar_grafo(grafos)

                if nome is not None:

                    if nome in rankings:
                        mostrar_ranking(
                            usuarios,
                            grafos[nome],
                            rankings[nome]
                        )
                    else:
                        print("PageRank ainda não executado.")

                    if nome in comunidades:
                        mostrar_comunidades(
                            grafos[nome],
                            comunidades[nome]
                        )
                    else:
                        print("Label Propagation ainda não executado.")

            elif opcao == "6":

                exportar_resultados(
                    usuarios,
                    grafos,
                    rankings,
                    comunidades
                )

            elif opcao == "7":

                print(resumo_grafos(grafos))

                for nome, grafo in grafos.items():

                    print(f"\n=== {nome} ===")

                    rankings[nome] = pagerank(grafo)

                    comunidades[nome] = label_propagation(
                        grafo, seed=42
                    )

                    mostrar_ranking(
                        usuarios,
                        grafo,
                        rankings[nome]
                    )

                    mostrar_comunidades(
                        grafo,
                        comunidades[nome]
                    )

                exportar_resultados(
                    usuarios,
                    grafos,
                    rankings,
                    comunidades
                )

                print("\nAnálise completa finalizada!")

        except (OSError, ValueError, KeyError, RuntimeError) as erro:
            print(f"\nErro: {erro}")


if __name__ == "__main__":
    main()
