"""Fluxo de uma mensagem: busca, resposta, qualificação do lead e registro no banco."""

import logging
import time

import httpx

from atendimento import crm, db, lead
from atendimento.busca import buscar
from atendimento.resposta import ajustar_para_lead, responder, resposta_escalada

log = logging.getLogger(__name__)


def criar_conversa(simulada: bool = False) -> dict:
    with db.conectar() as con:
        return con.execute(
            "INSERT INTO conversas (simulada) VALUES (%s) RETURNING id, criada_em", (simulada,)
        ).fetchone()


def processar_mensagem(
    conversa_id: int, texto: str, cliente_llm: httpx.Client | None = None
) -> dict | None:
    inicio = time.perf_counter()
    with db.conectar() as con:
        if not con.execute("SELECT 1 FROM conversas WHERE id = %s", (conversa_id,)).fetchone():
            return None
        con.execute(
            "INSERT INTO mensagens (conversa_id, autor, texto) VALUES (%s, 'cliente', %s)",
            (conversa_id, texto),
        )
        registro = con.execute(
            "SELECT dados, temperatura, enviado_crm FROM leads WHERE conversa_id = %s",
            (conversa_id,),
        ).fetchone()

    try:
        resultados = buscar(texto)
        resposta = responder(texto, resultados, cliente_llm)
    except Exception:  # base fora do ar não pode deixar o cliente sem resposta
        log.exception("Falha na busca; passando para humano")
        resultados, resposta = [], resposta_escalada("erro_busca")

    anterior = lead.DadosLead(**registro["dados"]) if registro else lead.DadosLead()
    # Sem interesse ainda e a resposta foi sobre um produto: a categoria dele vira o interesse.
    principal = resultados[0] if resultados and resposta.fontes else None
    interesse = None
    if not anterior.interesse and principal and principal.tipo == "produto":
        interesse = principal.metadados["categoria"]
    novo = lead.extrair(texto, interesse, cliente_llm)
    dados = lead.atualizar(anterior, novo)
    nota = lead.nota(dados)
    temperatura = lead.temperatura(nota)
    virou_quente = temperatura == "quente" and not (
        registro and registro["temperatura"] == "quente"
    )
    resposta = ajustar_para_lead(resposta, novo, dados, virou_quente)
    enviado_crm = bool(registro and registro["enviado_crm"])
    if temperatura == "quente" and not enviado_crm:
        enviado_crm = crm.enviar_lead(dados)

    tempo_ms = round((time.perf_counter() - inicio) * 1000)
    with db.conectar() as con, con.transaction():
        con.execute(
            "INSERT INTO mensagens (conversa_id, autor, texto, origem, fontes, escalar_humano, "
            "tempo_resposta_ms) VALUES (%s, 'assistente', %s, %s, %s, %s, %s)",
            (
                conversa_id,
                resposta.texto,
                resposta.origem,
                db.json(resposta.fontes),
                resposta.escalar_humano,
                tempo_ms,
            ),
        )
        if resposta.escalar_humano:
            con.execute("UPDATE conversas SET escalada = TRUE WHERE id = %s", (conversa_id,))
        con.execute(
            "INSERT INTO leads (conversa_id, dados, nota, temperatura, enviado_crm) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (conversa_id) DO UPDATE SET "
            "dados = EXCLUDED.dados, nota = EXCLUDED.nota, temperatura = EXCLUDED.temperatura, "
            "enviado_crm = EXCLUDED.enviado_crm, atualizado_em = now()",
            (conversa_id, db.json(dados.model_dump()), nota, temperatura, enviado_crm),
        )

    return {
        "conversa_id": conversa_id,
        "resposta": resposta.texto,
        "origem": resposta.origem,
        "fontes": resposta.fontes,
        "escalar_humano": resposta.escalar_humano,
        "motivo_escalonamento": resposta.motivo_escalonamento,
        "tempo_resposta_ms": tempo_ms,
        "lead": {**dados.model_dump(), "nota": nota, "temperatura": temperatura},
    }


def listar_leads(temperatura: str | None = None, limite: int = 100) -> list[dict]:
    sql = "SELECT conversa_id, dados, nota, temperatura, enviado_crm, atualizado_em FROM leads"
    with db.conectar() as con:
        if temperatura:
            return con.execute(
                f"{sql} WHERE temperatura = %s ORDER BY nota DESC, atualizado_em DESC LIMIT %s",
                (temperatura, limite),
            ).fetchall()
        return con.execute(
            f"{sql} ORDER BY nota DESC, atualizado_em DESC LIMIT %s", (limite,)
        ).fetchall()


SQL_METRICAS = {
    "conversas": """
        SELECT count(*) AS total,
               count(*) FILTER (WHERE simulada) AS simuladas,
               round(100.0 * count(*) FILTER (WHERE NOT escalada) / NULLIF(count(*), 0), 1)
                   AS pct_resolvido_sem_humano
        FROM conversas c WHERE EXISTS (SELECT 1 FROM mensagens m WHERE m.conversa_id = c.id)""",
    "primeira_resposta": """
        SELECT round(avg(tempo_resposta_ms)) AS tempo_medio_primeira_resposta_ms
        FROM (SELECT DISTINCT ON (conversa_id) tempo_resposta_ms FROM mensagens
              WHERE autor = 'assistente' ORDER BY conversa_id, id) primeiras""",
}


def metricas() -> dict:
    with db.conectar() as con:
        conversas = con.execute(SQL_METRICAS["conversas"]).fetchone()
        primeira = con.execute(SQL_METRICAS["primeira_resposta"]).fetchone()
        temperaturas = con.execute(
            "SELECT temperatura, count(*) AS total FROM leads GROUP BY temperatura"
        ).fetchall()
        origens = con.execute(
            "SELECT origem, count(*) AS total FROM mensagens WHERE autor = 'assistente' "
            "GROUP BY origem"
        ).fetchall()
        temas = con.execute(
            "SELECT t.id, t.tipo, t.titulo, count(*) AS total "
            "FROM mensagens m CROSS JOIN LATERAL jsonb_array_elements_text(m.fontes) AS f(id) "
            "JOIN trechos t ON t.id = f.id "
            "GROUP BY t.id, t.tipo, t.titulo ORDER BY total DESC, t.id LIMIT 10"
        ).fetchall()
        recentes = con.execute(
            "SELECT c.id, c.criada_em, c.escalada, c.simulada, l.temperatura, l.nota, "
            "(SELECT texto FROM mensagens m WHERE m.conversa_id = c.id AND autor = 'cliente' "
            " ORDER BY id LIMIT 1) AS primeira_mensagem "
            "FROM conversas c LEFT JOIN leads l ON l.conversa_id = c.id "
            "WHERE EXISTS (SELECT 1 FROM mensagens m WHERE m.conversa_id = c.id) "
            "ORDER BY c.criada_em DESC LIMIT 15"
        ).fetchall()
    return {
        "total_conversas": conversas["total"],
        "conversas_simuladas": conversas["simuladas"],
        "pct_resolvido_sem_humano": float(conversas["pct_resolvido_sem_humano"] or 0),
        "tempo_medio_primeira_resposta_ms": int(primeira["tempo_medio_primeira_resposta_ms"] or 0),
        "leads_por_temperatura": {
            t: next((r["total"] for r in temperaturas if r["temperatura"] == t), 0)
            for t in ("quente", "morno", "frio")
        },
        "respostas_por_origem": {r["origem"] or "sem_origem": r["total"] for r in origens},
        "temas_mais_perguntados": temas,
        "conversas_recentes": recentes,
    }
