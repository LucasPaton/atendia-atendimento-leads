"""Guardrails e geração da resposta: LLM quando configurado, modelo de texto como plano B."""

import logging
import re
from dataclasses import dataclass, field

import httpx

from atendimento import config, llm
from atendimento.busca import Resultado
from atendimento.ingestao import preco_br
from atendimento.lead import DadosLead
from atendimento.texto import contem, normalizar

log = logging.getLogger(__name__)

PEDIDO_HUMANO = (
    "atendente",
    "falar com humano",
    "falar com um humano",
    "pessoa de verdade",
    "falar com alguem",
    "falar com uma pessoa",
    "falar com o gerente",
    "falar com um vendedor",
    "falar com o vendedor",
)
RECLAMACAO_GRAVE = (
    "procon",
    "reclame aqui",
    "advogado",
    "processar",
    "processo judicial",
    "justica",
    "fraude",
    "golpe",
    "cobranca indevida",
    "cobrado duas vezes",
    "cobraram duas vezes",
    "pegou fogo",
    "explodiu",
    "choque eletrico",
    "nunca chegou",
)

AVISO_HUMANO = "Vou passar sua conversa para um atendente humano, que vai assumir a partir daqui."
ROTULOS_MOTIVO = {
    "pedido_do_cliente": "Entendi que você quer falar com uma pessoa.",
    "reclamacao_grave": "Sinto muito pelo transtorno, isso precisa ser resolvido com prioridade.",
    "baixa_confianca": "Não encontrei essa informação com segurança na nossa base.",
    "erro_busca": "Tive um problema para consultar nossa base agora.",
}


@dataclass
class Resposta:
    texto: str
    fontes: list[str] = field(default_factory=list)
    escalar_humano: bool = False
    motivo_escalonamento: str | None = None
    origem: str = "regras"


def motivo_para_escalar(mensagem: str, melhor_similaridade: float) -> str | None:
    """Guardrails, em ordem: pedido explícito, reclamação grave, base sem resposta."""
    texto = normalizar(mensagem)
    if contem(texto, PEDIDO_HUMANO):
        return "pedido_do_cliente"
    if contem(texto, RECLAMACAO_GRAVE):
        return "reclamacao_grave"
    if melhor_similaridade < config.LIMIAR_SIMILARIDADE:
        return "baixa_confianca"
    return None


def resposta_escalada(motivo: str) -> Resposta:
    return Resposta(
        texto=f"{ROTULOS_MOTIVO[motivo]} {AVISO_HUMANO}",
        escalar_humano=True,
        motivo_escalonamento=motivo,
    )


def _linha_produto(r: Resultado) -> str:
    m = r.metadados
    estoque = f"{m['estoque']} em estoque" if m["estoque"] else "sem estoque no momento"
    return f"{r.titulo}: {preco_br(m['preco'])}, {estoque}, garantia de {m['garantia_meses']} meses"


def resposta_por_regras(resultados: list[Resultado]) -> Resposta:
    """Plano B extrativo: monta a resposta só com dados dos trechos, sem inventar nada."""
    principal = resultados[0]
    if principal.tipo == "produto":
        produtos = [r for r in resultados[:3] if r.tipo == "produto"]
        linhas = "\n".join(f"- {_linha_produto(r)}" for r in produtos)
        texto = (
            f"Encontrei estas opções no catálogo:\n{linhas}\n"
            "Pagando no Pix você tem 5% de desconto. Quer que eu detalhe algum deles?"
        )
        return Resposta(texto=texto, fontes=[r.id for r in produtos])
    frases = re.split(r"(?<=[.!?])\s+", principal.texto)
    texto = f"Sobre {principal.titulo.lower()}: {' '.join(frases[:3])}"
    return Resposta(texto=texto, fontes=[principal.id])


PROMPT_RESPOSTA = (
    "Você é a {nome}, a coruja de balcão que atende os clientes da {loja}, uma loja de "
    "informática e eletrônicos. Seja acolhedora, atenta e objetiva. Se o cliente perguntar quem "
    "você é, apresente-se como {nome}, a atendente virtual da loja. Responda em "
    "português do Brasil, em no máximo 4 frases, usando SOMENTE as informações do CONTEXTO. "
    "Nunca invente preço, estoque, prazo, desconto ou condição que não esteja no contexto. "
    "Se a resposta não estiver no contexto, diga que um atendente vai confirmar."
)


def _precos(texto: str) -> set[str]:
    return set(re.findall(r"R\$\s?([\d.]+,\d{2})", texto))


def resposta_por_llm(
    mensagem: str, resultados: list[Resultado], cliente: httpx.Client | None = None
) -> Resposta:
    contexto = "\n".join(f"[{r.id}] {r.titulo}. {r.texto}" for r in resultados)
    texto = llm.conversar(
        PROMPT_RESPOSTA.format(nome=config.NOME_PRODUTO, loja=config.NOME_LOJA),
        f"CONTEXTO:\n{contexto}\n\nPERGUNTA DO CLIENTE: {mensagem}",
        cliente=cliente,
    )
    # Guardrail de alucinação: todo preço citado precisa existir no contexto.
    inventados = _precos(texto) - _precos(contexto)
    if inventados:
        raise ValueError(f"LLM citou preço fora do contexto: {inventados}")
    return Resposta(texto=texto, fontes=[r.id for r in resultados], origem="llm")


def responder(
    mensagem: str, resultados: list[Resultado], cliente: httpx.Client | None = None
) -> Resposta:
    melhor = max((r.similaridade for r in resultados), default=0.0)
    if motivo := motivo_para_escalar(mensagem, melhor):
        return resposta_escalada(motivo)
    if config.llm_configurado():
        try:
            return resposta_por_llm(mensagem, resultados, cliente)
        except llm.ERROS_LLM as e:
            log.warning("LLM indisponível ou resposta inválida (%s); usando regras", e)
    return resposta_por_regras(resultados)


ROTULOS_CATEGORIA = {
    "notebook": "notebook",
    "monitor": "monitor",
    "periferico": "periféricos",
    "rede": "rede e Wi-Fi",
    "armazenamento": "armazenamento",
    "cabo": "cabos e adaptadores",
    "acessorio": "acessórios",
}


def ajustar_para_lead(
    resposta: Resposta, novo: DadosLead, lead: DadosLead, virou_quente: bool
) -> Resposta:
    """Mensagens com dados do cliente ("me chamo Ana, meu e-mail é...") não são perguntas
    para a base: em vez de escalar por baixa confiança, o atendimento agradece. Quando o
    lead fica quente, avisa que um vendedor vai continuar."""
    informou = novo.nome or novo.contato or novo.orcamento or novo.intencao_compra == "alta"
    if resposta.motivo_escalonamento == "baixa_confianca" and informou:
        nome = f", {lead.nome}" if lead.nome else ""
        texto = f"Obrigado{nome}! Anotei suas informações."
        if not virou_quente:
            categoria = ROTULOS_CATEGORIA.get(lead.interesse or "")
            texto += (
                f" Quer que eu sugira opções de {categoria}?"
                if categoria
                else (" Qual produto você procura?")
            )
        resposta = Resposta(texto=texto)
    if virou_quente and not resposta.escalar_humano:
        canal = f" pelo {lead.contato}" if lead.contato else ""
        resposta.texto += f" Um vendedor vai falar com você{canal} para fechar o pedido."
    return resposta
