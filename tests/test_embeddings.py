import math

import httpx

from atendimento import config
from atendimento.embeddings import embedding_local, gerar_embeddings


def _cos(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def test_embedding_local_deterministico_e_normalizado():
    v = embedding_local("SSD NVMe de 1 TB")
    assert v == embedding_local("SSD NVMe de 1 TB")
    assert len(v) == config.EMBEDDING_DIM
    assert math.isclose(math.sqrt(sum(x * x for x in v)), 1.0)


def test_textos_parecidos_ficam_mais_proximos():
    pergunta = embedding_local("Vocês têm notebooks com 16 GB?")
    assert _cos(pergunta, embedding_local("Notebook 15,6 polegadas 16 GB")) > _cos(
        pergunta, embedding_local("Política de privacidade e LGPD")
    )


def test_embedding_por_api(monkeypatch):
    monkeypatch.setattr(config, "EMBEDDING_BASE_URL", "http://ollama.teste/v1")
    monkeypatch.setattr(config, "EMBEDDING_MODEL", "nomic-embed-text")
    monkeypatch.setattr(config, "EMBEDDING_DIM", 3)

    def api(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/embeddings"
        dados = [{"index": 1, "embedding": [0, 1, 0]}, {"index": 0, "embedding": [1, 0, 0]}]
        return httpx.Response(200, json={"data": dados})

    vetores = gerar_embeddings(["a", "b"], httpx.Client(transport=httpx.MockTransport(api)))
    assert vetores == [[1, 0, 0], [0, 1, 0]]
