"""Cliente mínimo da API GraphQL do GitHub, só com a biblioteca padrão.

Trata: limite de pontos por hora, limite secundário (403/429), erros 5xx e de
rede com novas tentativas, token inválido e erros GraphQL.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any, Callable

URL = "https://api.github.com/graphql"


class ErroGitHub(Exception):
    """Erro que não adianta repetir (token inválido, consulta errada...)."""


class ServidorSobrecarregado(Exception):
    """5xx repetido: o chamador pode tentar de novo com páginas menores."""


def _segundos_ate(instante_iso: str, agora: float) -> float:
    alvo = datetime.fromisoformat(instante_iso.replace("Z", "+00:00")).timestamp()
    return max(0.0, alvo - agora)


class ClienteGraphQL:
    def __init__(
        self,
        token: str,
        *,
        abrir: Callable[..., Any] = urllib.request.urlopen,
        dormir: Callable[[float], None] = time.sleep,
        agora: Callable[[], float] = time.time,
        max_tentativas: int = 8,
        reserva_pontos: int = 50,
        log: Callable[[str], None] = print,
    ) -> None:
        self._token = token
        self._abrir = abrir
        self._dormir = dormir
        self._agora = agora
        self._max_tentativas = max_tentativas
        self._reserva = reserva_pontos
        self._log = log
        self.requisicoes = 0

    def _esperar(self, segundos: float, motivo: str) -> None:
        segundos = max(1.0, segundos)
        self._log(f"  aguardando {segundos:.0f}s ({motivo})")
        self._dormir(segundos)

    def consultar(
        self, consulta: str, variaveis: dict | None = None, *, desistir_5xx_apos: int | None = None
    ) -> dict:
        corpo = json.dumps({"query": consulta, "variables": variaveis or {}}).encode()
        falhas_5xx = 0
        for tentativa in range(self._max_tentativas):
            req = urllib.request.Request(
                URL,
                data=corpo,
                headers={
                    "Authorization": f"bearer {self._token}",
                    "Content-Type": "application/json",
                    "User-Agent": "tp-grafos-pucminas",
                },
                method="POST",
            )
            self.requisicoes += 1
            try:
                with self._abrir(req, timeout=90) as resp:
                    resposta = json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    raise ErroGitHub("token inválido ou expirado (HTTP 401)") from e
                if e.code in (403, 429):
                    espera = e.headers.get("Retry-After") if e.headers else None
                    reset = e.headers.get("X-RateLimit-Reset") if e.headers else None
                    if espera:
                        self._esperar(float(espera), f"limite secundário, HTTP {e.code}")
                    elif reset:
                        self._esperar(float(reset) - self._agora() + 5, f"limite, HTTP {e.code}")
                    else:
                        self._esperar(60 * (tentativa + 1), f"HTTP {e.code}")
                    continue
                if e.code >= 500:
                    falhas_5xx += 1
                    if desistir_5xx_apos is not None and falhas_5xx >= desistir_5xx_apos:
                        raise ServidorSobrecarregado(f"HTTP {e.code}") from e
                    self._esperar(2 ** tentativa, f"HTTP {e.code}")
                    continue
                raise ErroGitHub(f"HTTP {e.code}: {e.reason}") from e
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                self._esperar(2 ** tentativa, f"falha de rede: {e}")
                continue

            erros = resposta.get("errors") or []
            if any(err.get("type") == "RATE_LIMITED" for err in erros):
                self._esperar(60, "RATE_LIMITED")
                continue
            if erros and not resposta.get("data"):
                raise ErroGitHub("; ".join(err.get("message", str(err)) for err in erros))
            for err in erros:  # resposta parcial: registra e segue com o que veio
                self._log(f"  aviso da API: {err.get('message', err)}")

            dados = resposta.get("data") or {}
            limite = dados.get("rateLimit")
            if limite and limite["remaining"] < self._reserva:
                self._esperar(
                    _segundos_ate(limite["resetAt"], self._agora()) + 5,
                    f"restam {limite['remaining']} pontos na hora",
                )
            return dados
        raise ErroGitHub(f"desisti após {self._max_tentativas} tentativas")
