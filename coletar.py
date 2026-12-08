"""Coleta os dados do GitHub e gera dados/interacoes.json.

Uso (na raiz do projeto, com o token no .env):
    python coletar.py                  coleta (retomando se interrompida) e transforma
    python coletar.py --so-transformar refaz só a transformação, sem acessar a API
    python coletar.py --pagina 10      páginas menores, se a API der muitos erros 502
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from coleta import config
from coleta.cliente import ClienteGraphQL
from coleta.coletor import Coletor, ler_brutos
from coleta.transformar import resumo, transformar


def verificar() -> None:
    """Confere token e consultas antes da coleta longa."""
    cliente = ClienteGraphQL(config.obter_token())
    coletor = Coletor(
        cliente, config.OWNER, config.REPO, Path("."),
        config.INICIO_PERIODO, config.FIM_PERIODO, config.INICIO_REPOSITORIO,
        tamanho_pagina=1,
    )
    total = coletor.contar(config.INICIO_REPOSITORIO, config.FIM_PERIODO)
    print(f"Token OK. Itens (issues + PRs) a examinar: {total}")
    item = next(coletor.itens_da_janela(config.INICIO_PERIODO, config.FIM_PERIODO), None)
    if item is None:
        print("Nenhum item no período: confira OWNER, REPO e as datas em coleta/config.py")
        return
    print(f"Consulta completa OK. Exemplo: {item['tipo']} #{item['numero']} com "
          f"{len(item['comentarios'])} comentários")
    print(f"Estimativa: cerca de {total // 25 + 1} páginas de busca, além das "
          "continuações de itens com mais de 100 comentários ou revisões.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--so-transformar", action="store_true",
                   help="não acessa a API; só reprocessa os dados brutos já salvos")
    p.add_argument("--pagina", type=int, default=25,
                   help="itens por página de busca (padrão 25)")
    p.add_argument("--brutos", type=Path, default=config.PASTA_BRUTOS,
                   help=f"pasta dos dados brutos (padrão {config.PASTA_BRUTOS})")
    p.add_argument("--saida", type=Path, default=config.ARQUIVO_INTERACOES,
                   help=f"arquivo de interações (padrão {config.ARQUIVO_INTERACOES})")
    p.add_argument("--verificar", action="store_true",
                   help="só testa token e consultas (2 requisições) e mostra a estimativa")
    args = p.parse_args()

    if args.verificar:
        verificar()
        return

    if not args.so_transformar:
        cliente = ClienteGraphQL(config.obter_token())
        Coletor(
            cliente, config.OWNER, config.REPO, args.brutos,
            config.INICIO_PERIODO, config.FIM_PERIODO, config.INICIO_REPOSITORIO,
            tamanho_pagina=args.pagina,
        ).executar()

    print("\nTransformando dados brutos em interações...")
    resultado = transformar(ler_brutos(args.brutos), config.INICIO_PERIODO, config.FIM_PERIODO)
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(resultado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(resumo(resultado))
    print(f"\nArquivo gerado: {args.saida}")


if __name__ == "__main__":
    main()
