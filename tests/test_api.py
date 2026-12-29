"""Testes da API com PostgreSQL + pgvector de verdade (rodam no CI; pulam sem banco)."""

import psycopg
import pytest
from fastapi.testclient import TestClient

from atendimento import config, db
from atendimento.ingestao import ingerir


@pytest.fixture(scope="module")
def api():
    try:
        psycopg.connect(config.DATABASE_URL, connect_timeout=2).close()
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL com pgvector indisponível (defina DATABASE_URL)")
    db.criar_tabelas()
    with db.conectar() as con:
        con.execute("TRUNCATE conversas CASCADE")
    ingerir()
    from atendimento.api import app

    with TestClient(app) as cliente:
        yield cliente


def _conversar(api, *mensagens):
    conversa_id = api.post("/conversas").json()["id"]
    respostas = []
    for texto in mensagens:
        r = api.post(f"/conversas/{conversa_id}/mensagens", json={"texto": texto})
        assert r.status_code == 200, r.text
        respostas.append(r.json())
    return respostas


def test_saude_mostra_base_e_modos(api):
    dados = api.get("/saude").json()
    assert dados["trechos_na_base"] > 40
    assert (dados["modo_resposta"], dados["modo_embedding"]) == ("regras", "local")


def test_pergunta_de_produto_responde_com_fonte(api):
    (r,) = _conversar(api, "Vocês têm SSD NVMe de 1 TB?")
    assert "P026" in r["fontes"]
    assert "R$ 449,00" in r["resposta"]
    assert (r["escalar_humano"], r["origem"]) == (False, "regras")
    assert r["lead"]["interesse"] == "armazenamento"
    assert r["tempo_resposta_ms"] >= 0


def test_pergunta_de_politica(api):
    (r,) = _conversar(api, "Comprei pelo site e me arrependi, posso devolver?")
    assert any(f.startswith("troca-e-devolucao#") for f in r["fontes"])
    assert not r["escalar_humano"]


@pytest.mark.parametrize(
    ("mensagem", "motivo"),
    [
        ("Quero falar com um atendente", "pedido_do_cliente"),
        ("Vou abrir reclamação no Procon", "reclamacao_grave"),
        ("Qual a previsão do tempo para amanhã em Curitiba?", "baixa_confianca"),
    ],
)
def test_escalonamento(api, mensagem, motivo):
    (r,) = _conversar(api, mensagem)
    assert (r["escalar_humano"], r["motivo_escalonamento"]) == (True, motivo)


def test_lead_evolui_ate_quente(api):
    respostas = _conversar(
        api,
        "Procuro um notebook com 16 GB",
        "Meu orçamento é até R$ 4.000 e preciso para amanhã",
        "Quero comprar, meu nome é Ana e meu e-mail é ana@cliente.test",
    )
    temperaturas = [r["lead"]["temperatura"] for r in respostas]
    assert temperaturas[0] == "frio" and temperaturas[-1] == "quente"
    assert not respostas[-1]["escalar_humano"]
    assert "vendedor vai falar com você pelo ana@cliente.test" in respostas[-1]["resposta"]
    final = respostas[-1]["lead"]
    assert (final["nome"], final["contato"], final["orcamento"]) == (
        "Ana",
        "ana@cliente.test",
        4000,
    )
    quentes = api.get("/leads", params={"temperatura": "quente"}).json()
    assert respostas[-1]["conversa_id"] in [lead["conversa_id"] for lead in quentes]


def test_metricas(api):
    m = api.get("/metricas").json()
    assert m["total_conversas"] >= 5
    assert 0 < m["pct_resolvido_sem_humano"] < 100
    assert set(m["leads_por_temperatura"]) == {"quente", "morno", "frio"}
    assert m["temas_mais_perguntados"]


def test_conversa_inexistente_e_validacao(api):
    assert api.post("/conversas/999999/mensagens", json={"texto": "oi"}).status_code == 404
    conversa_id = api.post("/conversas").json()["id"]
    assert api.post(f"/conversas/{conversa_id}/mensagens", json={"texto": ""}).status_code == 422
    assert api.get("/leads", params={"temperatura": "fervendo"}).status_code == 422


def test_pagina_de_chat_usa_nome_configurado(api):
    pagina = api.get("/").text
    assert config.NOME_PRODUTO in pagina and "{{NOME_PRODUTO}}" not in pagina


def test_limite_da_demo_responde_por_regras(api, monkeypatch, llm_configurado):
    from atendimento import api as modulo_api
    from atendimento.limite import Limite

    lim = Limite(cota_diaria=10, pct_visitante=10, pct_teto=100)  # 1 por visitante
    lim.registrar("testclient")  # gasta a única mensagem permitida
    monkeypatch.setattr(modulo_api, "limite", lim)
    resposta = _conversar(api, "Vocês têm SSD NVMe de 1 TB?")[0]
    assert resposta["limite"] == "visitante" and resposta["origem"] == "regras"
