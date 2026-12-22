"""Painel de resultados do atendimento (Streamlit). Lê os dados pela API."""

import os

import httpx
import pandas as pd
import streamlit as st

from atendimento import config

API_URL = os.getenv("API_URL", "http://localhost:8000")
CAMPOS_LEAD = {
    "nome": "nome",
    "contato": "contato",
    "interesse": "interesse",
    "orcamento": "orçamento (R$)",
    "urgencia": "urgência",
    "intencao_compra": "intenção de compra",
}
COR = "#34D399"  # primária do tema (.streamlit/config.toml)

st.set_page_config(page_title=f"{config.NOME_PRODUTO} · painel", layout="wide")
st.title(f"{config.NOME_PRODUTO} · painel de atendimento")
st.caption(f"{config.NOME_LOJA} (loja fictícia)")

try:
    m = httpx.get(f"{API_URL}/metricas", timeout=10).json()
    leads = httpx.get(f"{API_URL}/leads", timeout=10).json()
except httpx.HTTPError as e:
    st.error(f"Não consegui falar com a API em {API_URL}: {e}")
    st.stop()

if m["conversas_simuladas"]:
    st.warning(
        f"**Dados de simulação.** {m['conversas_simuladas']} de {m['total_conversas']} conversas "
        "foram geradas por `python -m atendimento.simular`. Os números mostram como o painel "
        "funciona, não resultados de uma loja real."
    )

c1, c2, c3, c4 = st.columns(4)
c1.metric("Conversas", m["total_conversas"])
c2.metric(
    "Tempo médio da 1ª resposta",
    f"{m['tempo_medio_primeira_resposta_ms'] / 1000:.2f} s".replace(".", ","),
)
c3.metric("Resolvidas sem humano", f"{m['pct_resolvido_sem_humano']:.0f}%")
c4.metric("Leads quentes", m["leads_por_temperatura"]["quente"])

esquerda, direita = st.columns(2)
with esquerda:
    st.subheader("Leads por temperatura")
    st.bar_chart(pd.Series(m["leads_por_temperatura"], name="leads"), color=COR, horizontal=True)
with direita:
    st.subheader("Produtos e temas mais consultados")
    temas = pd.DataFrame(m["temas_mais_perguntados"])
    if not temas.empty:
        st.bar_chart(temas.set_index("titulo")["total"], color=COR, horizontal=True)

st.subheader("Leads mais promissores")
if leads:
    tabela = pd.DataFrame(
        [
            {
                "conversa": lead["conversa_id"],
                **{rotulo: lead["dados"].get(campo) for campo, rotulo in CAMPOS_LEAD.items()},
                "nota": lead["nota"],
                "temperatura": lead["temperatura"],
                "enviado ao CRM": lead["enviado_crm"],
            }
            for lead in leads[:10]
        ]
    )
    st.dataframe(tabela, hide_index=True, use_container_width=True)

st.subheader("Conversas recentes")
recentes = pd.DataFrame(m["conversas_recentes"])
if not recentes.empty:
    recentes["passou para humano"] = recentes.pop("escalada").map({True: "sim", False: "não"})
    st.dataframe(
        recentes[
            ["id", "criada_em", "primeira_mensagem", "temperatura", "nota", "passou para humano"]
        ],
        hide_index=True,
        use_container_width=True,
    )
