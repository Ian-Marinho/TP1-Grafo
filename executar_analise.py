"""Executa os dois algoritmos nas quatro redes e exporta resultados."""
import argparse
import csv
from collections import Counter
from pathlib import Path
from analise.construcao import carregar_interacoes, construir_grafos, resumo_grafos
from analise.pagerank import pagerank
from analise.label_propagation import label_propagation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dados', default='dados/interacoes.json')
    parser.add_argument('--saida', default='dados/resultados')
    parser.add_argument('--representacao', choices=['lista', 'matriz'], default='lista')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    usuarios, grafos = construir_grafos(carregar_interacoes(args.dados), args.representacao)
    pasta = Path(args.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    print(resumo_grafos(grafos))
    for nome, grafo in grafos.items():
        ranking = pagerank(grafo)
        comunidades = label_propagation(grafo, seed=args.seed)
        ordem = sorted(ranking, key=lambda u: (-ranking[u], u))
        ativos = {u for u in ordem if grafo.getVertexInDegree(u) or grafo.getVertexOutDegree(u)}
        tamanhos = Counter(comunidades[u] for u in ativos)
        print(f'\n=== {nome} ===')
        print(f'Comunidades com vértices ativos: {len(tamanhos)}; isolados: {len(ordem)-len(ativos)}')
        print('Top 10 ativos por PageRank:')
        for u in [v for v in ordem if v in ativos][:10]:
            print(f'{usuarios.login(u):30s} {ranking[u]:.8f} comunidade={comunidades[u]}')
        with (pasta / f'{nome}.csv').open('w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Id', 'Label', 'pagerank', 'comunidade', 'ativo', 'aberturas'])
            for u in ordem:
                writer.writerow([u, usuarios.login(u), ranking[u], comunidades[u], int(u in ativos), grafo.getVertexWeight(u)])
        grafo.exportToGEPHI(str(pasta / f'{nome}.gexf'))
    print(f'\nResultados em {pasta}')


if __name__ == '__main__':
    main()
