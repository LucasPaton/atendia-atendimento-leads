"""Envio opcional de lead quente ao HubSpot (API de contatos v3, disponível no plano grátis).

Sem HUBSPOT_TOKEN nada é enviado: o lead fica só no banco.
"""

import logging

import httpx

from atendimento import config
from atendimento.lead import DadosLead

log = logging.getLogger(__name__)

URL_CONTATOS = "https://api.hubapi.com/crm/v3/objects/contacts"


def propriedades_hubspot(lead: DadosLead) -> dict:
    props = {"lifecyclestage": "lead"}
    if lead.nome:
        props["firstname"] = lead.nome
    if lead.contato:
        props["email" if "@" in lead.contato else "phone"] = lead.contato
    return props


def enviar_lead(lead: DadosLead, cliente: httpx.Client | None = None) -> bool:
    """Devolve True se o HubSpot aceitou. Falha no CRM nunca derruba o atendimento."""
    if not config.HUBSPOT_TOKEN or not lead.contato:
        return False
    cliente = cliente or httpx.Client(timeout=10)
    try:
        resposta = cliente.post(
            URL_CONTATOS,
            json={"properties": propriedades_hubspot(lead)},
            headers={"Authorization": f"Bearer {config.HUBSPOT_TOKEN}"},
        )
        resposta.raise_for_status()
        return True
    except httpx.HTTPError as e:
        log.warning("Não foi possível enviar o lead ao HubSpot (%s)", e)
        return False
