"""Configuração por variáveis de ambiente. Tudo que é opcional tem padrão que roda sem chave."""

import os
from contextvars import ContextVar
from pathlib import Path

# Nome do produto e da loja num lugar só: API, chat, painel e títulos leem daqui.
NOME_PRODUTO = os.getenv("NOME_PRODUTO", "Suindara")
NOME_LOJA = os.getenv("NOME_LOJA", "Pixel Norte Informática")

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://atendimento:atendimento@localhost:5432/atendimento"
)
PASTA_DADOS = Path(os.getenv("PASTA_DADOS", Path(__file__).resolve().parent.parent / "dados"))

# LLM no padrão da API de chat da OpenAI (Ollama, Groq, OpenAI...). Vazio = só regras.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "15"))

# Embeddings no padrão /v1/embeddings. Vazio = embedding local determinístico.
EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL", "")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "")
EMBEDDING_API_KEY = os.getenv("EMBEDDING_API_KEY", "")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "768"))  # nomic-embed-text usa 768

# Abaixo deste valor de similaridade do melhor trecho, a conversa vai para um humano.
# Calibrado com `python -m atendimento.avaliar` para o embedding local; recalibre ao trocar.
LIMIAR_SIMILARIDADE = float(os.getenv("LIMIAR_SIMILARIDADE", "0.2"))

HUBSPOT_TOKEN = os.getenv("HUBSPOT_TOKEN", "")


# Desligado por requisição quando o visitante passa do limite da demonstração.
LLM_LIBERADO: ContextVar[bool] = ContextVar("LLM_LIBERADO", default=True)


def llm_configurado() -> bool:
    return bool(LLM_BASE_URL and LLM_MODEL) and LLM_LIBERADO.get()
