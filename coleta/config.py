"""Parâmetros da coleta e leitura do arquivo .env."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

OWNER = "boykopovar"
REPO = "AnyPS5"

# Período de análise, em UTC: 01/10/2026 00:00:00 até 30/11/2026 23:59:59.
INICIO_PERIODO = datetime(2026, 10, 1, tzinfo=timezone.utc)
FIM_PERIODO = datetime(2026, 11, 30, 23, 59, 59, tzinfo=timezone.utc)

# Itens criados antes desta data não existem (o repositório foi criado em 03/08/2026).
INICIO_REPOSITORIO = datetime(2026, 8, 1, tzinfo=timezone.utc)

PASTA_DADOS = Path("dados")
PASTA_BRUTOS = PASTA_DADOS / "brutos"
ARQUIVO_INTERACOES = PASTA_DADOS / "interacoes.json"

# Contas automatizadas que a API registra como usuário comum (type "User").
# Preencha se a análise revelar outras; bots com type "Bot" ou login
# terminado em "[bot]" já são descartados automaticamente.
BOTS_EXTRAS: set[str] = set()

# Pesos do enunciado (seção 3.3).
PESOS = {
    "comentario": 2.0,
    "fechamento": 3.0,
    "revisao": 4.0,
    "merge": 5.0,
}

# Rede a que cada tipo de interação pertence.
REDES = {
    "comentario": "discussoes",
    "fechamento": "issues",
    "revisao": "revisao",
    "merge": "revisao",
}


def carregar_env(caminho: str | Path = ".env") -> None:
    """Lê linhas CHAVE=valor do .env para os.environ, sem sobrescrever o que já existe."""
    caminho = Path(caminho)
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        chave = chave.strip()
        valor = valor.strip().strip('"').strip("'")
        if chave and chave not in os.environ:
            os.environ[chave] = valor


def obter_token() -> str:
    carregar_env()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        raise SystemExit(
            "GITHUB_TOKEN não encontrado. Crie um arquivo .env na raiz do projeto "
            "com a linha GITHUB_TOKEN=seu_token (veja o README)."
        )
    return token
