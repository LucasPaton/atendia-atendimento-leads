import json

import httpx
import pytest

from atendimento import config


@pytest.fixture
def llm_configurado(monkeypatch):
    monkeypatch.setattr(config, "LLM_BASE_URL", "http://llm.teste/v1")
    monkeypatch.setattr(config, "LLM_MODEL", "modelo-teste")
    monkeypatch.setattr(config, "LLM_API_KEY", "chave-teste")


def cliente_llm(conteudo) -> httpx.Client:
    """Cliente HTTP com transporte simulado que responde como a API de chat da OpenAI."""

    def responder(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        assert request.headers["authorization"] == "Bearer chave-teste"
        texto = conteudo if isinstance(conteudo, str) else json.dumps(conteudo)
        return httpx.Response(200, json={"choices": [{"message": {"content": texto}}]})

    return httpx.Client(transport=httpx.MockTransport(responder))


def cliente_fora_do_ar() -> httpx.Client:
    def falhar(request):
        raise httpx.ConnectError("sem conexão")

    return httpx.Client(transport=httpx.MockTransport(falhar))
