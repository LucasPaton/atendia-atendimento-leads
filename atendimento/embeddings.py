"""Embeddings: API no padrão OpenAI quando configurada, senão um embedding local.

O embedding local é um "hashing trick" de palavras e trigramas de caracteres:
determinístico, grátis e permite rodar o projeto inteiro (e o CI) sem chave.
Limitação conhecida: não entende sinônimos ("laptop" x "notebook") como um modelo de verdade.
"""

import hashlib
import math

import httpx

from atendimento import config
from atendimento.texto import palavras


def _indice_e_sinal(token: str, dim: int) -> tuple[int, float]:
    h = int.from_bytes(hashlib.blake2b(token.encode(), digest_size=8).digest(), "little")
    return h % dim, 1.0 if h >> 63 else -1.0


def embedding_local(texto: str, dim: int = config.EMBEDDING_DIM) -> list[float]:
    vetor = [0.0] * dim
    for palavra in palavras(texto):
        tokens = [(palavra, 1.0)]
        if len(palavra) > 3:  # trigramas aproximam variações: "notebooks" ~ "notebook"
            marcada = f"<{palavra}>"
            tokens += [(marcada[i : i + 3], 0.3) for i in range(len(marcada) - 2)]
        for token, peso in tokens:
            i, sinal = _indice_e_sinal(token, dim)
            vetor[i] += sinal * peso
    norma = math.sqrt(sum(v * v for v in vetor)) or 1.0
    return [v / norma for v in vetor]


def gerar_embeddings(textos: list[str], cliente: httpx.Client | None = None) -> list[list[float]]:
    if not (config.EMBEDDING_BASE_URL and config.EMBEDDING_MODEL):
        return [embedding_local(t) for t in textos]
    cabecalhos = {"Authorization": f"Bearer {config.EMBEDDING_API_KEY}"}
    cliente = cliente or httpx.Client(timeout=60)
    resposta = cliente.post(
        f"{config.EMBEDDING_BASE_URL.rstrip('/')}/embeddings",
        json={"model": config.EMBEDDING_MODEL, "input": textos},
        headers=cabecalhos if config.EMBEDDING_API_KEY else {},
    )
    resposta.raise_for_status()
    dados = sorted(resposta.json()["data"], key=lambda d: d["index"])
    vetores = [d["embedding"] for d in dados]
    if any(len(v) != config.EMBEDDING_DIM for v in vetores):
        raise ValueError(
            f"o modelo devolveu dimensão diferente de EMBEDDING_DIM={config.EMBEDDING_DIM}"
        )
    return vetores
