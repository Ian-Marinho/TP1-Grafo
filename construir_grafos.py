"""Monta os quatro grafos a partir de dados/interacoes.json e exporta para o Gephi.

Uso:
    python construir_grafos.py                     lista de adjacência (padrão)
    python construir_grafos.py --representacao matriz
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from analise.construcao import (
    REPRESENTACOES, carregar_interacoes, construir_grafos, exportar, resumo_grafos,
)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--entrada", type=Path, default=Path("dados/interacoes.json"))
    p.add_argument("--saida", type=Path, default=Path("dados/grafos"))
    p.add_argument("--representacao", choices=sorted(REPRESENTACOES), default="lista",
                   help="a matriz ocupa memória proporcional a n² vértices")
    args = p.parse_args()

    t0 = time.perf_counter()
    dados = carregar_interacoes(args.entrada)
    usuarios, grafos = construir_grafos(dados, args.representacao)
    print(f"{len(dados['interacoes'])} interações, {len(usuarios)} usuários "
          f"({args.representacao}, {time.perf_counter() - t0:.1f}s)\n")
    print(resumo_grafos(grafos))
    print()
    for caminho in exportar(usuarios, grafos, args.saida):
        print("gerado:", caminho)


if __name__ == "__main__":
    main()
