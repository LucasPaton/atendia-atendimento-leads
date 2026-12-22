"""Qualificação de lead: extrai dados da conversa e calcula nota e temperatura.

Com LLM, a extração usa saída em JSON validada pelo Pydantic; sem LLM (ou se ele
falhar), valem as regras. A nota é sempre calculada por regra explícita.
"""

import json
import logging
import re
from typing import Literal

import httpx
from pydantic import BaseModel

from atendimento import config, llm
from atendimento.texto import contem, normalizar

log = logging.getLogger(__name__)

Nivel = Literal["alta", "media", "baixa"]


class DadosLead(BaseModel):
    nome: str | None = None
    contato: str | None = None
    interesse: str | None = None
    orcamento: float | None = None
    urgencia: Nivel | None = None
    intencao_compra: Nivel | None = None


CATEGORIAS = {
    "notebook": ("notebook", "laptop"),
    "monitor": ("monitor", "tela extra", "ultrawide"),
    "periferico": (
        "teclado",
        "mouse",
        "headset",
        "fone de ouvido",
        "webcam",
        "caixa de som",
        "mousepad",
    ),
    "rede": ("roteador", "wi-fi", "wifi", "mesh", "repetidor", "switch", "internet"),
    "armazenamento": ("ssd", "hd externo", "pendrive", "microsd", "armazenamento"),
    "cabo": ("cabo", "hdmi", "adaptador", "hub usb"),
    "acessorio": (
        "nobreak",
        "carregador",
        "mochila",
        "suporte articulado",
        "suporte para monitor",
        "base refrigerada",
    ),
}
URGENCIA_ALTA = ("urgente", "hoje", "amanha", "o quanto antes", "essa semana", "rapido")
URGENCIA_BAIXA = ("sem pressa", "mes que vem", "pesquisando", "so olhando", "futuramente")
INTENCAO_ALTA = (
    "quero comprar",
    "vou comprar",
    "vou levar",
    "quero levar",
    "fechar",
    "fechado",
    "como faco o pedido",
    "como pago",
    "manda o link",
    "pode separar",
    "reservar",
)
INTENCAO_MEDIA = (
    "quanto custa",
    "preco",
    "valor",
    "parcel",
    "tem em estoque",
    "orcamento",
    "frete",
)
INTENCAO_BAIXA = ("so olhando", "pesquisando", "so curiosidade", "talvez")

RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
RE_TELEFONE = re.compile(r"\(?\b\d{2}\)?\s?9?\d{4}[-\s]?\d{4}\b")
RE_NOME = re.compile(r"(?:meu nome (?:e|é)|me chamo|aqui (?:e|é) (?:o|a))\s+([a-zà-ú]+)", re.I)
RE_DINHEIRO = re.compile(r"r\$\s?(\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{2})?")
RE_MIL = re.compile(r"(\d+(?:,\d)?)\s?mil\b")


def _nivel(texto: str, alta: tuple, baixa: tuple, media: tuple = ()) -> Nivel | None:
    if contem(texto, baixa):
        return "baixa"
    if contem(texto, alta):
        return "alta"
    if contem(texto, media):
        return "media"
    return None


def _orcamento(texto: str) -> float | None:
    if m := RE_MIL.search(texto):
        return float(m.group(1).replace(",", ".")) * 1000
    if m := RE_DINHEIRO.search(texto):
        return float(m.group(1).replace(".", ""))
    if m := re.search(r"(?:ate|orcamento de|tenho)\s+(\d{3,6})\b", texto):
        return float(m.group(1))
    if m := re.search(r"\b(\d{3,6})\s?reais", texto):
        return float(m.group(1))
    return None


def extrair_por_regras(mensagem: str, interesse_padrao: str | None = None) -> DadosLead:
    texto = normalizar(mensagem)
    contato = RE_EMAIL.search(mensagem) or RE_TELEFONE.search(mensagem)
    nome = RE_NOME.search(mensagem)
    categoria = next((c for c, termos in CATEGORIAS.items() if contem(texto, termos)), None)
    return DadosLead(
        nome=nome.group(1).capitalize() if nome else None,
        contato=contato.group(0) if contato else None,
        interesse=categoria or interesse_padrao,
        orcamento=_orcamento(texto),
        urgencia=_nivel(texto, URGENCIA_ALTA, URGENCIA_BAIXA),
        intencao_compra=_nivel(texto, INTENCAO_ALTA, INTENCAO_BAIXA, INTENCAO_MEDIA),
    )


PROMPT_LEAD = (
    "Extraia dados de lead da mensagem de um cliente de loja de informática. Responda só com "
    'um objeto JSON com as chaves "nome", "contato" (telefone ou e-mail, só se o cliente '
    'escreveu), "interesse" (uma de: notebook, monitor, periferico, rede, armazenamento, cabo, '
    'acessorio), "orcamento" (número em reais), "urgencia" e "intencao_compra" (alta, media ou '
    "baixa). Use null para o que não estiver na mensagem. Não deduza nada."
)


def extrair_por_llm(mensagem: str, cliente: httpx.Client | None = None) -> DadosLead:
    dados = DadosLead(**json.loads(llm.conversar(PROMPT_LEAD, mensagem, True, cliente)))
    # O contato só vale se aparecer de verdade no texto do cliente.
    if dados.contato and dados.contato not in mensagem:
        dados.contato = None
    if dados.interesse not in (*CATEGORIAS, None):
        dados.interesse = None
    return dados


def extrair(
    mensagem: str, interesse_padrao: str | None = None, cliente: httpx.Client | None = None
) -> DadosLead:
    if config.llm_configurado():
        try:
            dados = extrair_por_llm(mensagem, cliente)
            dados.interesse = dados.interesse or interesse_padrao
            return dados
        except llm.ERROS_LLM as e:
            log.warning("Extração de lead pelo LLM falhou (%s); usando regras", e)
    return extrair_por_regras(mensagem, interesse_padrao)


def atualizar(anterior: DadosLead, novo: DadosLead) -> DadosLead:
    """O que o cliente já disse fica; informação nova sobrescreve.

    Limitação conhecida: cada mensagem é lida isolada; "na verdade é menos" não é entendido.
    """
    return anterior.model_copy(update=novo.model_dump(exclude_none=True))


# Regra da nota (soma máxima 100). Contato e intenção pesam mais: são o que vira venda.
PONTOS_NIVEL = {"alta": 20, "media": 10, "baixa": 0}


def nota(lead: DadosLead) -> int:
    pontos = 0
    pontos += 20 if lead.interesse else 0
    pontos += 15 if lead.orcamento else 0
    pontos += 20 if lead.contato else 0
    pontos += 5 if lead.nome else 0
    pontos += PONTOS_NIVEL.get(lead.urgencia or "", 0)
    pontos += PONTOS_NIVEL.get(lead.intencao_compra or "", 0)
    return pontos


def temperatura(pontos: int) -> Literal["quente", "morno", "frio"]:
    if pontos >= 70:
        return "quente"
    if pontos >= 40:
        return "morno"
    return "frio"
