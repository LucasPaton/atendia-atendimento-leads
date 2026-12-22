import json

import httpx

from atendimento import config, crm
from atendimento.lead import DadosLead

LEAD = DadosLead(nome="Ana", contato="ana@exemplo.test", interesse="notebook")


def test_sem_token_nao_envia(monkeypatch):
    monkeypatch.setattr(config, "HUBSPOT_TOKEN", "")

    def nao_chamar(request):
        raise AssertionError("não deveria chamar o HubSpot")

    assert crm.enviar_lead(LEAD, httpx.Client(transport=httpx.MockTransport(nao_chamar))) is False


def test_envia_contato_para_hubspot(monkeypatch):
    monkeypatch.setattr(config, "HUBSPOT_TOKEN", "token-teste")
    recebido = {}

    def hubspot(request: httpx.Request) -> httpx.Response:
        recebido["url"] = str(request.url)
        recebido["auth"] = request.headers["authorization"]
        recebido["corpo"] = json.loads(request.content)
        return httpx.Response(201, json={"id": "1"})

    assert crm.enviar_lead(LEAD, httpx.Client(transport=httpx.MockTransport(hubspot)))
    assert recebido["url"] == "https://api.hubapi.com/crm/v3/objects/contacts"
    assert recebido["auth"] == "Bearer token-teste"
    assert recebido["corpo"] == {
        "properties": {"lifecyclestage": "lead", "firstname": "Ana", "email": "ana@exemplo.test"}
    }


def test_telefone_vai_no_campo_phone():
    lead = DadosLead(contato="(11) 98765-4321")
    assert crm.propriedades_hubspot(lead)["phone"] == "(11) 98765-4321"


def test_erro_do_hubspot_nao_derruba_atendimento(monkeypatch):
    monkeypatch.setattr(config, "HUBSPOT_TOKEN", "token-teste")
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401)))
    assert crm.enviar_lead(LEAD, cliente) is False
