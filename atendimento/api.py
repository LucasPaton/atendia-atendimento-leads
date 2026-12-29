"""API HTTP do atendimento.

Limitação conhecida: sem autenticação. O uso do LLM é limitado por visitante
(atendimento/limite.py).
"""

import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from atendimento import config, conversa, db, ingestao
from atendimento.limite import do_ambiente


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    db.criar_tabelas()
    with db.conectar() as con:
        vazio = con.execute("SELECT count(*) AS total FROM trechos").fetchone()["total"] == 0
    if vazio:  # banco novo (ex.: primeiro deploy): carrega catálogo e políticas sozinho
        ingestao.ingerir()
    yield


app = FastAPI(
    title=config.NOME_PRODUTO,
    description=f"Atendimento e qualificação de leads da {config.NOME_LOJA} (loja fictícia).",
    lifespan=ciclo_de_vida,
)
ESTATICOS = Path(__file__).parent / "static"
PAGINA_CHAT = (ESTATICOS / "chat.html").read_text(encoding="utf-8")
MASCOTE = (ESTATICOS / "suindara.svg").read_text(encoding="utf-8")
# Mesma coruja de olhos fechados, para quando o limite da demonstração acaba.
OLHOS_ABERTOS = r'<circle cx="(?:96|100|91|144|148|139)" cy="(?:97|98|92|104)"[^>]*/>'
OLHOS_FECHADOS = (
    '<path d="M82 99q14 10 28 0M130 99q14 10 28 0" stroke="#14171A" '
    'stroke-width="4" fill="none" stroke-linecap="round"/>'
)
MASCOTE_DORMINDO = re.sub(OLHOS_ABERTOS, "", MASCOTE).replace("</svg>", OLHOS_FECHADOS + "</svg>")
limite = do_ambiente()


class NovaMensagem(BaseModel):
    texto: str = Field(min_length=1, max_length=500)  # demo pública: perguntas curtas


@app.get("/", response_class=HTMLResponse)
def chat():
    return (
        PAGINA_CHAT.replace("{{NOME_PRODUTO}}", config.NOME_PRODUTO)
        .replace("{{NOME_LOJA}}", config.NOME_LOJA)
        .replace("{{MASCOTE}}", MASCOTE)
        .replace("{{MASCOTE_DORMINDO}}", MASCOTE_DORMINDO)
    )


@app.get("/saude")
def saude():
    with db.conectar() as con:
        trechos = con.execute("SELECT count(*) AS total FROM trechos").fetchone()["total"]
    return {
        "status": "ok",
        "produto": config.NOME_PRODUTO,
        "trechos_na_base": trechos,
        "modo_resposta": "llm" if config.llm_configurado() else "regras",
        "modo_embedding": "api" if config.EMBEDDING_BASE_URL else "local",
        "crm": "hubspot" if config.HUBSPOT_TOKEN else "desligado",
    }


@app.post("/conversas", status_code=201)
def criar_conversa():
    return conversa.criar_conversa()


@app.post("/conversas/{conversa_id}/mensagens")
def enviar_mensagem(conversa_id: int, mensagem: NovaMensagem, request: Request):
    estourou = limite.registrar(_visitante(request)) if config.llm_configurado() else None
    # Passou do limite: responde por regras, sem gastar a cota.
    marca = config.LLM_LIBERADO.set(estourou is None)
    try:
        resultado = conversa.processar_mensagem(conversa_id, mensagem.texto.strip())
    finally:
        config.LLM_LIBERADO.reset(marca)
    if resultado is None:
        raise HTTPException(404, "Conversa não encontrada")
    return resultado | {"limite": estourou}


def _visitante(request: Request) -> str:
    # Atrás do proxy do Render o IP real vem no X-Forwarded-For.
    encaminhado = request.headers.get("x-forwarded-for", "")
    return encaminhado.split(",")[0].strip() or (request.client.host if request.client else "?")


@app.get("/leads")
def listar_leads(temperatura: Literal["quente", "morno", "frio"] | None = None):
    return conversa.listar_leads(temperatura)


@app.get("/metricas")
def metricas(limite_recentes: int = Query(15, ge=1, le=100)):
    dados = conversa.metricas()
    dados["conversas_recentes"] = dados["conversas_recentes"][:limite_recentes]
    return dados
