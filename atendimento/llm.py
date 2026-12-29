"""Chamada a um LLM compatível com a API de chat da OpenAI (Ollama, Groq, OpenAI...)."""

import httpx

from atendimento import config

# Erros que fazem o atendimento cair para o plano B por regras.
ERROS_LLM = (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError)


def conversar(
    sistema: str, usuario: str, json_saida: bool = False, cliente: httpx.Client | None = None
) -> str:
    corpo = {
        "model": config.LLM_MODEL,
        "temperature": 0,
        "max_tokens": 800,  # demo pública: respostas curtas
        "messages": [
            {"role": "system", "content": sistema},
            {"role": "user", "content": usuario},
        ],
    }
    if "gpt-oss" in config.LLM_MODEL:  # raciocina antes de responder: raciocínio curto
        corpo["reasoning_effort"] = "low"
    if json_saida:
        corpo["response_format"] = {"type": "json_object"}
    cabecalhos = {"Authorization": f"Bearer {config.LLM_API_KEY}"} if config.LLM_API_KEY else {}
    cliente = cliente or httpx.Client(timeout=config.LLM_TIMEOUT)
    resposta = cliente.post(
        f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions", json=corpo, headers=cabecalhos
    )
    resposta.raise_for_status()
    conteudo = resposta.json()["choices"][0]["message"]["content"]
    if not isinstance(conteudo, str) or not conteudo.strip():
        raise ValueError("LLM devolveu conteúdo vazio")
    return conteudo.strip()
