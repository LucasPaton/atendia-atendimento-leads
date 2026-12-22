import pytest

from atendimento.busca import Resultado
from atendimento.lead import DadosLead
from atendimento.resposta import ajustar_para_lead, motivo_para_escalar, responder
from tests.conftest import cliente_fora_do_ar, cliente_llm

SSD = Resultado(
    id="P026",
    tipo="produto",
    titulo="SSD NVMe 1 TB",
    texto="SSD NVMe 1 TB. Preço: R$ 449,00. 12 unidades em estoque.",
    metadados={"categoria": "armazenamento", "preco": 449.0, "estoque": 12, "garantia_meses": 60},
    similaridade=0.6,
)
SEM_ESTOQUE = Resultado(
    id="P040",
    tipo="produto",
    titulo="Base refrigerada para notebook",
    texto="Base refrigerada. Preço: R$ 119,00. Sem estoque no momento.",
    metadados={"categoria": "acessorio", "preco": 119.0, "estoque": 0, "garantia_meses": 6},
    similaridade=0.5,
)
POLITICA = Resultado(
    id="troca-e-devolucao#1",
    tipo="politica",
    titulo="Troca e devolução: Direito de arrependimento em compras online",
    texto="Em compras pelo site o cliente pode desistir em até 7 dias. Não é preciso justificar.",
    metadados={"documento": "troca-e-devolucao"},
    similaridade=0.5,
)


@pytest.mark.parametrize(
    ("mensagem", "similaridade", "motivo"),
    [
        ("Quero falar com um atendente", 0.9, "pedido_do_cliente"),
        ("Fui cobrado duas vezes, vou no Procon", 0.9, "reclamacao_grave"),
        ("Qual a previsão do tempo?", 0.05, "baixa_confianca"),
        ("Tem SSD de 1 TB?", 0.6, None),
    ],
)
def test_guardrails(mensagem, similaridade, motivo):
    assert motivo_para_escalar(mensagem, similaridade) == motivo


def test_escalonamento_avisa_que_humano_assume():
    r = responder("Quero falar com um atendente", [SSD])
    assert r.escalar_humano and r.fontes == []
    assert "atendente humano" in r.texto


def test_regras_respondem_produto_com_dados_do_catalogo():
    r = responder("Tem SSD de 1 TB?", [SSD, SEM_ESTOQUE, POLITICA])
    assert (r.origem, r.escalar_humano, r.fontes) == ("regras", False, ["P026", "P040"])
    assert "R$ 449,00" in r.texto and "12 em estoque" in r.texto
    assert "sem estoque no momento" in r.texto


def test_regras_respondem_politica_com_trecho():
    r = responder("Posso devolver?", [POLITICA, SSD])
    assert r.fontes == ["troca-e-devolucao#1"]
    assert "7 dias" in r.texto


def test_llm_resposta_valida(llm_configurado):
    texto = "Temos sim! O SSD NVMe 1 TB custa R$ 449,00 e há 12 unidades em estoque."
    r = responder("Tem SSD de 1 TB?", [SSD], cliente=cliente_llm(texto))
    assert (r.origem, r.texto, r.fontes) == ("llm", texto, ["P026"])


@pytest.mark.parametrize(
    "cliente",
    [
        cliente_llm("Custa só R$ 99,90 hoje!"),  # preço que não está no contexto
        cliente_llm("   "),
        cliente_fora_do_ar(),
    ],
)
def test_llm_com_problema_cai_para_regras(llm_configurado, cliente):
    r = responder("Tem SSD de 1 TB?", [SSD], cliente=cliente)
    assert r.origem == "regras"
    assert "R$ 449,00" in r.texto


def test_dados_do_cliente_nao_escalam_por_baixa_confianca():
    escalada = responder("me chamo Ana, ana@cliente.test", [])
    novo = DadosLead(nome="Ana", contato="ana@cliente.test")
    r = ajustar_para_lead(escalada, novo, novo.model_copy(update={"interesse": "monitor"}), False)
    assert not r.escalar_humano
    assert (
        r.texto == "Obrigado, Ana! Anotei suas informações. Quer que eu sugira opções de monitor?"
    )


def test_lead_que_fica_quente_recebe_aviso_de_vendedor():
    lead = DadosLead(nome="Ana", contato="ana@cliente.test")
    r = ajustar_para_lead(responder("Tem SSD de 1 TB?", [SSD]), DadosLead(), lead, True)
    assert r.texto.endswith(
        "Um vendedor vai falar com você pelo ana@cliente.test para fechar o pedido."
    )


def test_pedido_de_humano_continua_escalando_mesmo_com_dados():
    r = responder("Quero falar com um atendente, meu nome é Ana", [SSD])
    r = ajustar_para_lead(r, DadosLead(nome="Ana"), DadosLead(nome="Ana"), True)
    assert r.escalar_humano and "vendedor" not in r.texto
