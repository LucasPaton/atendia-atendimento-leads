import pytest

from atendimento import lead
from atendimento.lead import DadosLead
from tests.conftest import cliente_fora_do_ar, cliente_llm


@pytest.mark.parametrize(
    ("mensagem", "esperado"),
    [
        (
            "Meu nome é Ana, quero comprar um notebook hoje",
            {"nome": "Ana", "interesse": "notebook", "urgencia": "alta", "intencao_compra": "alta"},
        ),
        ("Tenho até R$ 3.500,00 para um monitor", {"orcamento": 3500, "interesse": "monitor"}),
        ("uns 5 mil para montar o escritório", {"orcamento": 5000}),
        ("me chama no (11) 98765-4321", {"contato": "(11) 98765-4321"}),
        ("meu e-mail é cliente@exemplo.test", {"contato": "cliente@exemplo.test"}),
        (
            "Estou só olhando os roteadores, sem pressa",
            {"interesse": "rede", "urgencia": "baixa", "intencao_compra": "baixa"},
        ),
        ("Quanto custa o SSD?", {"interesse": "armazenamento", "intencao_compra": "media"}),
    ],
)
def test_extracao_por_regras(mensagem, esperado):
    dados = lead.extrair_por_regras(mensagem).model_dump()
    assert {chave: dados[chave] for chave in esperado} == esperado


def test_interesse_padrao_vem_da_busca():
    assert lead.extrair_por_regras("tem com desconto?", "monitor").interesse == "monitor"


def test_atualizar_mantem_o_que_ja_foi_dito():
    anterior = DadosLead(nome="Ana", interesse="notebook")
    novo = DadosLead(interesse="monitor", orcamento=1500)
    assert lead.atualizar(anterior, novo) == DadosLead(
        nome="Ana", interesse="monitor", orcamento=1500
    )


@pytest.mark.parametrize(
    ("dados", "nota", "temperatura"),
    [
        (DadosLead(), 0, "frio"),
        (DadosLead(interesse="notebook", intencao_compra="media"), 30, "frio"),
        (DadosLead(interesse="notebook", orcamento=4000, intencao_compra="media"), 45, "morno"),
        (
            DadosLead(
                interesse="notebook",
                orcamento=4000,
                contato="a@b.test",
                urgencia="media",
                intencao_compra="media",
            ),
            75,
            "quente",
        ),
        (
            DadosLead(
                nome="Ana",
                interesse="notebook",
                orcamento=4000,
                contato="a@b.test",
                urgencia="alta",
                intencao_compra="alta",
            ),
            100,
            "quente",
        ),
    ],
)
def test_nota_e_temperatura(dados, nota, temperatura):
    assert lead.nota(dados) == nota
    assert lead.temperatura(lead.nota(dados)) == temperatura


def test_limites_da_temperatura():
    assert [lead.temperatura(n) for n in (39, 40, 69, 70)] == ["frio", "morno", "morno", "quente"]


def test_extracao_por_llm_valida(llm_configurado):
    resposta = {
        "nome": "Bia",
        "contato": "bia@exemplo.test",
        "interesse": "monitor",
        "orcamento": 1200,
        "urgencia": "alta",
        "intencao_compra": "alta",
    }
    dados = lead.extrair(
        "Sou a Bia, bia@exemplo.test, preciso de monitor hoje até 1200",
        cliente=cliente_llm(resposta),
    )
    assert dados.model_dump() == resposta


def test_llm_nao_pode_inventar_contato(llm_configurado):
    resposta = {"contato": "inventado@exemplo.test", "interesse": "categoria-que-nao-existe"}
    dados = lead.extrair("quero um mouse", cliente=cliente_llm(resposta))
    assert dados.contato is None
    assert dados.interesse is None


@pytest.mark.parametrize(
    "cliente",
    [cliente_llm("não é json"), cliente_llm({"urgencia": "altissima"}), cliente_fora_do_ar()],
)
def test_llm_invalido_ou_fora_do_ar_cai_para_regras(llm_configurado, cliente):
    dados = lead.extrair("quero comprar um notebook hoje", cliente=cliente)
    assert (dados.interesse, dados.urgencia) == ("notebook", "alta")


def test_telefone_nao_vira_interesse_em_fone():
    assert lead.extrair_por_regras("meu telefone é (11) 98765-4321").interesse is None
