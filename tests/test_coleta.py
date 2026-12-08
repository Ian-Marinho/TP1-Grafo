"""Testes da coleta: cliente, janelas, paginação/retomada e regras de modelagem.

Nenhum teste acessa a rede: a API é simulada.
"""

import gzip
import io
import json
import re
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

from coleta import config
from coleta.cliente import ClienteGraphQL, ErroGitHub, ServidorSobrecarregado
from coleta.coletor import (
    CONSULTA_BUSCA, CONSULTA_CONTAGEM, Coletor, fmt, ler_brutos, montar_busca,
    normalizar_item, planejar_janelas,
)
from coleta.transformar import eh_bot, transformar

UTC = timezone.utc
INI = datetime(2026, 10, 1, tzinfo=UTC)
FIM = datetime(2026, 11, 30, 23, 59, 59, tzinfo=UTC)


def silencioso(_msg):
    pass


# ====================================================================== #
# Cliente
# ====================================================================== #
class RespostaFalsa(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def resposta(dados=None, erros=None):
    corpo = {}
    if dados is not None:
        corpo["data"] = dados
    if erros:
        corpo["errors"] = erros
    return RespostaFalsa(json.dumps(corpo).encode())


def http_erro(codigo, cabecalhos=None):
    return urllib.error.HTTPError("u", codigo, "erro", cabecalhos or {}, None)


class AbridorFalso:
    def __init__(self, roteiro):
        self.roteiro = list(roteiro)
        self.requisicoes = []

    def __call__(self, req, timeout=None):
        self.requisicoes.append(req)
        passo = self.roteiro.pop(0)
        if isinstance(passo, Exception):
            raise passo
        return passo


class ClienteTest(unittest.TestCase):
    def cliente(self, roteiro, **kw):
        self.esperas = []
        self.abridor = AbridorFalso(roteiro)
        return ClienteGraphQL("tok", abrir=self.abridor, dormir=self.esperas.append,
                              agora=lambda: 1_000_000.0, log=silencioso, **kw)

    def test_sucesso_envia_token(self):
        c = self.cliente([resposta({"x": 1})])
        self.assertEqual(c.consultar("q"), {"x": 1})
        self.assertEqual(self.abridor.requisicoes[0].get_header("Authorization"), "bearer tok")
        self.assertEqual(self.esperas, [])

    def test_401_nao_repete(self):
        c = self.cliente([http_erro(401)])
        with self.assertRaises(ErroGitHub):
            c.consultar("q")
        self.assertEqual(len(self.abridor.requisicoes), 1)

    def test_5xx_repete_com_espera(self):
        c = self.cliente([http_erro(502), http_erro(503), resposta({"ok": True})])
        self.assertEqual(c.consultar("q"), {"ok": True})
        self.assertEqual(len(self.esperas), 2)

    def test_5xx_desiste_cedo_quando_pedido(self):
        c = self.cliente([http_erro(502), http_erro(502)])
        with self.assertRaises(ServidorSobrecarregado):
            c.consultar("q", desistir_5xx_apos=2)

    def test_limite_secundario_respeita_retry_after(self):
        c = self.cliente([http_erro(403, {"Retry-After": "42"}), resposta({"ok": 1})])
        c.consultar("q")
        self.assertEqual(self.esperas, [42.0])

    def test_rate_limited_graphql(self):
        c = self.cliente([resposta(erros=[{"type": "RATE_LIMITED", "message": "x"}]),
                          resposta({"ok": 1})])
        self.assertEqual(c.consultar("q"), {"ok": 1})
        self.assertEqual(self.esperas, [60])

    def test_pontos_acabando_espera_ate_reset(self):
        reset = datetime.fromtimestamp(1_000_000 + 600, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        c = self.cliente([resposta({"rateLimit": {"cost": 1, "remaining": 10, "resetAt": reset}})])
        c.consultar("q")
        self.assertEqual(self.esperas, [605.0])

    def test_erro_graphql_sem_dados(self):
        c = self.cliente([resposta(erros=[{"message": "campo inválido"}])])
        with self.assertRaisesRegex(ErroGitHub, "campo inválido"):
            c.consultar("q")

    def test_falha_de_rede_repete(self):
        c = self.cliente([urllib.error.URLError("caiu"), resposta({"ok": 1})])
        self.assertEqual(c.consultar("q"), {"ok": 1})

    def test_desiste_apos_max_tentativas(self):
        c = self.cliente([http_erro(500)] * 3, max_tentativas=3)
        with self.assertRaises(ErroGitHub):
            c.consultar("q")


# ====================================================================== #
# Janelas
# ====================================================================== #
class JanelasTest(unittest.TestCase):
    def test_divide_ate_caber_e_cobre_intervalo_sem_sobreposicao(self):
        inicio = datetime(2026, 8, 1, tzinfo=UTC)
        fim = datetime(2026, 11, 30, 23, 59, 59, tzinfo=UTC)
        # 3.000 itens distribuídos uniformemente (o GitHub registra datas em segundos)
        criados = [(inicio + (fim - inicio) * k / 3000).replace(microsecond=0)
                   for k in range(3000)]

        def contar(a, b):
            return sum(a <= c <= b for c in criados)

        janelas = planejar_janelas(contar, inicio, fim, silencioso)
        self.assertTrue(all(j["total"] <= 1000 for j in janelas))
        self.assertEqual(sum(j["total"] for j in janelas), 3000)
        self.assertEqual(janelas[0]["inicio"], fmt(inicio))
        self.assertEqual(janelas[-1]["fim"], fmt(fim))
        for j1, j2 in zip(janelas, janelas[1:]):
            fim1 = datetime.strptime(j1["fim"], "%Y-%m-%dT%H:%M:%SZ")
            ini2 = datetime.strptime(j2["inicio"], "%Y-%m-%dT%H:%M:%SZ")
            self.assertEqual(ini2 - fim1, timedelta(seconds=1))

    def test_janelas_vazias_sao_omitidas(self):
        a = datetime(2026, 8, 1, tzinfo=UTC)
        self.assertEqual(planejar_janelas(lambda x, y: 0, a, a + timedelta(days=1), silencioso), [])

    def test_texto_da_busca(self):
        q = montar_busca("o", "r", datetime(2026, 8, 1, tzinfo=UTC),
                         datetime(2026, 8, 2, tzinfo=UTC), INI)
        self.assertEqual(q, "repo:o/r created:2026-08-01T00:00:00Z..2026-08-02T00:00:00Z "
                            "updated:>=2026-10-01T00:00:00Z sort:created-asc")


# ====================================================================== #
# Coletor com API simulada
# ====================================================================== #
def ator(login, tipo="User"):
    return None if login is None else {"login": login, "__typename": tipo}


def conexao(nos):
    return {"totalCount": len(nos), "pageInfo": {"hasNextPage": False, "endCursor": None},
            "nodes": nos}


def no_issue(numero, criado, autor, comentarios=(), fechamentos=()):
    return {
        "__typename": "Issue", "id": f"I{numero}", "number": numero, "createdAt": criado,
        "author": ator(autor),
        "comments": conexao([{"id": f"C{numero}-{i}", "createdAt": d, "author": ator(a)}
                             for i, (a, d) in enumerate(comentarios)]),
        "timelineItems": conexao([{"id": f"F{numero}-{i}", "createdAt": d, "actor": ator(a)}
                                  for i, (a, d) in enumerate(fechamentos)]),
    }


def no_pr(numero, criado, autor, comentarios=(), revisoes=(), merge=None):
    return {
        "__typename": "PullRequest", "id": f"P{numero}", "number": numero,
        "createdAt": criado, "author": ator(autor),
        "merged": merge is not None, "mergedAt": merge[1] if merge else None,
        "mergedBy": ator(merge[0]) if merge else None,
        "comments": conexao([{"id": f"C{numero}-{i}", "createdAt": d, "author": ator(a)}
                             for i, (a, d) in enumerate(comentarios)]),
        "reviews": conexao([{"id": f"R{numero}-{i}", "state": s, "submittedAt": d,
                             "author": ator(a)} for i, (a, s, d) in enumerate(revisoes)]),
    }


class APISimulada:
    """Responde às consultas do coletor a partir de uma lista de nós."""

    def __init__(self, nos, tamanho_aninhado=100, falhar_5xx=0):
        self.nos = nos
        self.k = tamanho_aninhado
        self.falhar_5xx = falhar_5xx
        self.requisicoes = 0
        self.paginas_pedidas = []

    def _filtra(self, q):
        a, b = re.search(r"created:(\S+)\.\.(\S+)", q).groups()
        return [n for n in self.nos if a <= n["createdAt"] <= b]

    def _corta(self, con, depois):
        ini = int(depois or 0)
        fatia = con["nodes"][ini:ini + self.k]
        prox = ini + self.k < len(con["nodes"])
        return {"totalCount": len(con["nodes"]), "nodes": [dict(x) for x in fatia],
                "pageInfo": {"hasNextPage": prox, "endCursor": str(ini + self.k) if prox else None}}

    def consultar(self, consulta, variaveis=None, **kw):
        self.requisicoes += 1
        v = variaveis or {}
        if consulta is CONSULTA_CONTAGEM:
            return {"search": {"issueCount": len(self._filtra(v["q"]))}}
        if consulta is CONSULTA_BUSCA:
            if self.falhar_5xx and kw.get("desistir_5xx_apos"):
                self.falhar_5xx -= 1
                raise ServidorSobrecarregado("502")
            self.paginas_pedidas.append(v["n"])
            itens = self._filtra(v["q"])
            ini = int(v["depois"] or 0)
            pagina = itens[ini:ini + v["n"]]
            nos = []
            for n in pagina:
                n = dict(n)
                for campo in ("comments", "timelineItems", "reviews"):
                    if campo in n:
                        n[campo] = self._corta(n[campo], None)
                nos.append(n)
            prox = ini + v["n"] < len(itens)
            return {"search": {"issueCount": len(itens), "nodes": nos, "pageInfo": {
                "hasNextPage": prox, "endCursor": str(ini + v["n"]) if prox else None}}}
        # continuação de conexão aninhada
        no = next(n for n in self.nos if n["id"] == v["id"])
        campo = re.search(r"\{ (comments|timelineItems|reviews)\(", consulta).group(1)
        return {"node": {campo: self._corta(no[campo], v["depois"])}}


class ColetorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self.tmp.name) / "brutos"
        muitos = [(f"u{i}", "2026-10-05T10:00:00Z") for i in range(7)]
        self.nos = [
            no_issue(k, f"2026-09-{k:02d}T12:00:00Z", "ana", comentarios=muitos)
            for k in range(1, 13)
        ] + [no_pr(100, "2026-10-02T00:00:00Z", "bia",
                   revisoes=[("caio", "APPROVED", "2026-10-03T00:00:00Z")] * 5,
                   merge=("caio", "2026-10-04T00:00:00Z"))]

    def tearDown(self):
        self.tmp.cleanup()

    def coletor(self, api, pagina=5):
        return Coletor(api, "o", "r", self.pasta, INI, FIM,
                       datetime(2026, 8, 1, tzinfo=UTC), tamanho_pagina=pagina, log=silencioso)

    def test_coleta_completa_paginas_e_aninhados(self):
        api = APISimulada(self.nos, tamanho_aninhado=3)
        self.coletor(api).executar()
        itens = list(ler_brutos(self.pasta))
        self.assertEqual(len(itens), 13)
        issue1 = next(i for i in itens if i["numero"] == 1)
        self.assertEqual(len(issue1["comentarios"]), 7)  # 3 + 3 + 1, via continuação
        pr = next(i for i in itens if i["tipo"] == "pr")
        self.assertEqual(len(pr["revisoes"]), 5)
        self.assertEqual(pr["merge"]["autor"]["login"], "caio")

    def test_retomada_nao_refaz_janelas_concluidas(self):
        self.coletor(APISimulada(self.nos)).executar()
        api2 = APISimulada(self.nos)
        self.coletor(api2).executar()
        self.assertEqual(api2.requisicoes, 0)

    def test_estado_de_outra_coleta_e_recusado(self):
        self.coletor(APISimulada(self.nos)).executar()
        outro = Coletor(APISimulada(self.nos), "o", "outro", self.pasta, INI, FIM,
                        datetime(2026, 8, 1, tzinfo=UTC), log=silencioso)
        with self.assertRaises(SystemExit):
            outro.executar()

    def test_reduz_pagina_quando_servidor_sobrecarrega(self):
        api = APISimulada(self.nos, falhar_5xx=2)
        self.coletor(api, pagina=20).executar()
        self.assertEqual(api.paginas_pedidas[0], 5)  # 20 -> 10 -> 5
        self.assertEqual(len(list(ler_brutos(self.pasta))), 13)

    def test_arquivos_brutos_sao_gzip_jsonl(self):
        self.coletor(APISimulada(self.nos)).executar()
        estado = json.loads((self.pasta / "estado.json").read_text())
        arq = self.pasta / estado["janelas"][0]["arquivo"]
        with gzip.open(arq, "rt") as f:
            self.assertIn("numero", json.loads(f.readline()))


# ====================================================================== #
# Regras de modelagem
# ====================================================================== #
def item_issue(numero, autor, comentarios=(), fechamentos=(), criado="2026-10-02T00:00:00Z"):
    return normalizar_item(no_issue(numero, criado, autor, comentarios, fechamentos))


def item_pr(numero, autor, comentarios=(), revisoes=(), merge=None,
            criado="2026-10-02T00:00:00Z"):
    return normalizar_item(no_pr(numero, criado, autor, comentarios, revisoes, merge))


D = "2026-10-15T12:00:00Z"  # data dentro do período


class RegrasTest(unittest.TestCase):
    def rodar(self, itens, extras=frozenset()):
        return transformar(itens, INI, FIM, set(extras))

    def arestas(self, r):
        return [(i["tipo"], i["origem"], i["destino"], i["peso"]) for i in r["interacoes"]]

    def test_comentario_aponta_para_autor_do_item(self):
        r = self.rodar([item_issue(1, "ana", comentarios=[("bia", D), ("caio", D)])])
        self.assertEqual(self.arestas(r), [("comentario", "bia", "ana", 2.0),
                                           ("comentario", "caio", "ana", 2.0)])
        self.assertTrue(all(i["rede"] == "discussoes" for i in r["interacoes"]))

    def test_comentario_em_pr_vai_para_discussoes(self):
        r = self.rodar([item_pr(5, "ana", comentarios=[("bia", D)])])
        self.assertEqual(r["interacoes"][0]["rede"], "discussoes")
        self.assertEqual(r["interacoes"][0]["item"], "pr#5")

    def test_fechamento(self):
        r = self.rodar([item_issue(1, "ana", fechamentos=[("bia", D)])])
        self.assertEqual(self.arestas(r), [("fechamento", "bia", "ana", 3.0)])
        self.assertEqual(r["interacoes"][0]["rede"], "issues")

    def test_issue_reaberta_conta_cada_fechamento(self):
        r = self.rodar([item_issue(1, "ana", fechamentos=[("bia", D), ("bia", "2026-11-01T00:00:00Z")])])
        self.assertEqual(len(r["interacoes"]), 2)

    def test_revisao_uma_por_revisor_e_pr(self):
        r = self.rodar([item_pr(5, "ana", revisoes=[
            ("bia", "COMMENTED", "2026-10-10T00:00:00Z"),
            ("bia", "CHANGES_REQUESTED", "2026-10-11T00:00:00Z"),
            ("bia", "APPROVED", "2026-10-12T00:00:00Z"),
            ("caio", "APPROVED", "2026-10-12T00:00:00Z"),
            ("dani", "PENDING", None),
        ])])
        self.assertEqual(self.arestas(r), [("revisao", "bia", "ana", 4.0),
                                           ("revisao", "caio", "ana", 4.0)])
        self.assertEqual(r["descartes"]["revisao_repetida"], 2)

    def test_revisao_de_pr_diferentes_conta_separado(self):
        r = self.rodar([item_pr(5, "ana", revisoes=[("bia", "APPROVED", D)]),
                        item_pr(6, "ana", revisoes=[("bia", "APPROVED", D)])])
        self.assertEqual(len(r["interacoes"]), 2)

    def test_revisao_conta_a_primeira_dentro_do_periodo(self):
        r = self.rodar([item_pr(5, "ana", revisoes=[
            ("bia", "COMMENTED", "2026-09-20T00:00:00Z"),
            ("bia", "APPROVED", "2026-10-20T00:00:00Z")])])
        self.assertEqual(len(r["interacoes"]), 1)
        self.assertEqual(r["interacoes"][0]["data"], "2026-10-20T00:00:00Z")

    def test_merge(self):
        r = self.rodar([item_pr(5, "ana", merge=("bia", D))])
        self.assertEqual(self.arestas(r), [("merge", "bia", "ana", 5.0)])
        self.assertEqual(r["interacoes"][0]["rede"], "revisao")

    def test_merge_do_proprio_pr_descartado(self):
        r = self.rodar([item_pr(5, "ana", merge=("ana", D))])
        self.assertEqual(r["interacoes"], [])
        self.assertEqual(r["descartes"]["auto_interacao"], 1)

    def test_autointeracao_descartada(self):
        r = self.rodar([item_issue(1, "ana", comentarios=[("ana", D)], fechamentos=[("ana", D)])])
        self.assertEqual(r["interacoes"], [])
        self.assertEqual(r["descartes"]["auto_interacao"], 2)

    def test_bots_descartados(self):
        no = no_issue(1, D, "ana", comentarios=[("coderabbitai[bot]", D), ("renovate", D),
                                                 ("ci-helper", D), ("bia", D)])
        no["comments"]["nodes"][1]["author"]["__typename"] = "Bot"
        r = self.rodar([normalizar_item(no)], extras={"CI-Helper"})
        self.assertEqual(self.arestas(r), [("comentario", "bia", "ana", 2.0)])
        self.assertEqual(r["descartes"]["bot"], 3)

    def test_item_aberto_por_bot_descarta_interacoes(self):
        r = self.rodar([item_pr(5, "dependabot[bot]", comentarios=[("ana", D)], merge=("ana", D))])
        self.assertEqual(r["interacoes"], [])
        self.assertEqual(r["aberturas"], {})

    def test_conta_excluida_descartada(self):
        r = self.rodar([item_issue(1, None, comentarios=[("bia", D)]),
                        item_issue(2, "ana", comentarios=[(None, D)])])
        self.assertEqual(r["interacoes"], [])
        self.assertEqual(r["descartes"]["conta_excluida"], 2)

    def test_eventos_fora_do_periodo(self):
        r = self.rodar([item_issue(1, "ana", comentarios=[
            ("bia", "2026-09-30T23:59:59Z"), ("bia", "2026-10-01T00:00:00Z"),
            ("bia", "2026-11-30T23:59:59Z"), ("bia", "2026-12-01T00:00:00Z")])])
        self.assertEqual(len(r["interacoes"]), 2)
        self.assertEqual(r["descartes"]["fora_do_periodo"], 2)

    def test_item_antigo_com_evento_no_periodo_conta(self):
        r = self.rodar([item_issue(1, "ana", comentarios=[("bia", D)],
                                   criado="2026-08-10T00:00:00Z")])
        self.assertEqual(len(r["interacoes"]), 1)
        self.assertEqual(r["aberturas"], {})  # aberta fora do período

    def test_aberturas_viram_contagem_por_usuario(self):
        r = self.rodar([item_issue(1, "ana"), item_issue(2, "ana"), item_pr(3, "ana"),
                        item_pr(4, "bia"), item_issue(5, "caio", criado="2026-09-01T00:00:00Z")])
        self.assertEqual(r["aberturas"], {"ana": {"issues": 2, "prs": 1},
                                          "bia": {"issues": 0, "prs": 1}})

    def test_item_repetido_em_duas_janelas_conta_uma_vez(self):
        it = item_issue(1, "ana", comentarios=[("bia", D)])
        r = self.rodar([it, it])
        self.assertEqual(len(r["interacoes"]), 1)

    def test_eh_bot(self):
        self.assertTrue(eh_bot({"login": "github-actions[bot]", "tipo": "Bot"}))
        self.assertTrue(eh_bot({"login": "x", "tipo": "Bot"}))
        self.assertFalse(eh_bot({"login": "botafogo", "tipo": "User"}))


# ====================================================================== #
# .env
# ====================================================================== #
class EnvTest(unittest.TestCase):
    def test_carregar_env(self):
        import os
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".env"
            p.write_text('# comentário\nTP_TESTE_A=abc\nTP_TESTE_B = "x=y"\n\nlixo\n')
            os.environ.pop("TP_TESTE_A", None)
            os.environ.pop("TP_TESTE_B", None)
            config.carregar_env(p)
            self.assertEqual(os.environ.pop("TP_TESTE_A"), "abc")
            self.assertEqual(os.environ.pop("TP_TESTE_B"), "x=y")


if __name__ == "__main__":
    unittest.main()
