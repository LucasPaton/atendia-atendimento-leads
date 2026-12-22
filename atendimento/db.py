"""Acesso ao PostgreSQL com pgvector. Todas as consultas são parametrizadas."""

import time

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from atendimento import config

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS trechos (
    id         TEXT PRIMARY KEY,
    tipo       TEXT NOT NULL CHECK (tipo IN ('produto', 'politica')),
    titulo     TEXT NOT NULL,
    texto      TEXT NOT NULL,
    metadados  JSONB NOT NULL DEFAULT '{{}}',
    embedding  vector({config.EMBEDDING_DIM}) NOT NULL,
    busca      tsvector NOT NULL
);
CREATE INDEX IF NOT EXISTS trechos_busca_idx ON trechos USING gin (busca);

CREATE TABLE IF NOT EXISTS conversas (
    id         SERIAL PRIMARY KEY,
    simulada   BOOLEAN NOT NULL DEFAULT FALSE,
    escalada   BOOLEAN NOT NULL DEFAULT FALSE,
    criada_em  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS mensagens (
    id                 SERIAL PRIMARY KEY,
    conversa_id        INTEGER NOT NULL REFERENCES conversas(id) ON DELETE CASCADE,
    autor              TEXT NOT NULL CHECK (autor IN ('cliente', 'assistente')),
    texto              TEXT NOT NULL,
    origem             TEXT CHECK (origem IN ('llm', 'regras')),
    fontes             JSONB NOT NULL DEFAULT '[]',
    escalar_humano     BOOLEAN NOT NULL DEFAULT FALSE,
    tempo_resposta_ms  INTEGER,
    criada_em          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS leads (
    conversa_id    INTEGER PRIMARY KEY REFERENCES conversas(id) ON DELETE CASCADE,
    dados          JSONB NOT NULL,
    nota           INTEGER NOT NULL,
    temperatura    TEXT NOT NULL CHECK (temperatura IN ('quente', 'morno', 'frio')),
    enviado_crm    BOOLEAN NOT NULL DEFAULT FALSE,
    atualizado_em  TIMESTAMPTZ NOT NULL DEFAULT now()
);
"""


def conectar():
    return psycopg.connect(config.DATABASE_URL, row_factory=dict_row, autocommit=True)


def criar_tabelas(tentativas: int = 30) -> None:
    """Cria as tabelas; tenta de novo enquanto o banco ainda está subindo."""
    for i in range(tentativas):
        try:
            with conectar() as con:
                con.execute(SCHEMA)
            return
        except psycopg.OperationalError:
            if i == tentativas - 1:
                raise
            time.sleep(1)


def vetor_sql(vetor: list[float]) -> str:
    """Formato texto aceito pelo pgvector: '[0.1,0.2,...]'."""
    return "[" + ",".join(f"{v:.6f}" for v in vetor) + "]"


def json(valor) -> Jsonb:
    return Jsonb(valor)
