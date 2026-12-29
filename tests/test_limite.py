from fastapi.testclient import TestClient

from atendimento.api import MASCOTE_DORMINDO, app
from atendimento.limite import Limite


def test_limite_por_visitante_e_teto_geral():
    lim = Limite(cota_diaria=100, pct_visitante=5, pct_teto=10)
    assert [lim.registrar("a") for _ in range(6)] == [None] * 5 + ["visitante"]
    assert [lim.registrar(str(i)) for i in range(6)] == [None] * 5 + ["geral"]


def test_mensagem_longa_demais_e_recusada():
    # Sem "with": o ciclo de vida (banco) não roda; a validação acontece antes.
    resposta = TestClient(app).post("/conversas/1/mensagens", json={"texto": "x" * 501})
    assert resposta.status_code == 422


def test_coruja_dormindo_tem_olhos_fechados():
    assert 'fill="#F6C445"' not in MASCOTE_DORMINDO and "M82 99q14 10 28 0" in MASCOTE_DORMINDO
