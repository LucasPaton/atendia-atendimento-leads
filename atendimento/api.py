"""API HTTP do atendimento.

Limitação conhecida: sem autenticação nem limite de requisições; é uma demonstração.
"""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from atendimento import config, conversa, db


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    db.criar_tabelas()
    yield


app = FastAPI(
    title=config.NOME_PRODUTO,
    description=f"Atendimento e qualificação de leads da {config.NOME_LOJA} (loja fictícia).",
    lifespan=ciclo_de_vida,
)
ESTATICOS = Path(__file__).parent / "static"
PAGINA_CHAT = (ESTATICOS / "chat.html").read_text(encoding="utf-8")
MASCOTE = (ESTATICOS / "suindara.svg").read_text(encoding="utf-8")


class NovaMensagem(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


@app.get("/", response_class=HTMLResponse)
def chat():
    return (
        PAGINA_CHAT.replace("{{NOME_PRODUTO}}", config.NOME_PRODUTO)
        .replace("{{NOME_LOJA}}", config.NOME_LOJA)
        .replace("{{MASCOTE}}", MASCOTE)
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
def enviar_mensagem(conversa_id: int, mensagem: NovaMensagem):
    resultado = conversa.processar_mensagem(conversa_id, mensagem.texto.strip())
    if resultado is None:
        raise HTTPException(404, "Conversa não encontrada")
    return resultado


@app.get("/leads")
def listar_leads(temperatura: Literal["quente", "morno", "frio"] | None = None):
    return conversa.listar_leads(temperatura)


@app.get("/metricas")
def metricas(limite_recentes: int = Query(15, ge=1, le=100)):
    dados = conversa.metricas()
    dados["conversas_recentes"] = dados["conversas_recentes"][:limite_recentes]
    return dados
