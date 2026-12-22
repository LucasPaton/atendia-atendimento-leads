"""Busca híbrida: similaridade de vetor (pgvector) + busca textual do Postgres.

As duas listas são combinadas por Reciprocal Rank Fusion (RRF): cada trecho soma
1/(60 + posição) de cada lista em que aparece. Quem aparece bem nas duas sobe.
"""

from dataclasses import dataclass

from atendimento import db
from atendimento.embeddings import gerar_embeddings
from atendimento.texto import palavras

SQL_BUSCA = """
WITH por_vetor AS (
    SELECT id, row_number() OVER (ORDER BY embedding <=> %(v)s::vector) AS pos
    FROM trechos ORDER BY embedding <=> %(v)s::vector LIMIT 20
), por_texto AS (
    SELECT id, row_number() OVER (ORDER BY ts_rank_cd(busca, q) DESC) AS pos
    FROM trechos, to_tsquery('portuguese', %(q)s) AS q
    WHERE busca @@ q ORDER BY ts_rank_cd(busca, q) DESC LIMIT 20
)
SELECT t.id, t.tipo, t.titulo, t.texto, t.metadados,
       1 - (t.embedding <=> %(v)s::vector) AS similaridade,
       COALESCE(1.0 / (60 + v.pos), 0) + COALESCE(1.0 / (60 + x.pos), 0) AS pontuacao
FROM trechos t
LEFT JOIN por_vetor v USING (id)
LEFT JOIN por_texto x USING (id)
WHERE v.id IS NOT NULL OR x.id IS NOT NULL
ORDER BY pontuacao DESC, similaridade DESC
LIMIT %(k)s
"""


@dataclass
class Resultado:
    id: str
    tipo: str
    titulo: str
    texto: str
    metadados: dict
    similaridade: float


def buscar(pergunta: str, k: int = 4) -> list[Resultado]:
    vetor = gerar_embeddings([pergunta])[0]
    # Só letras e números entram na consulta textual, unidos por OU.
    consulta_texto = " | ".join(dict.fromkeys(palavras(pergunta)))
    with db.conectar() as con:
        linhas = con.execute(
            SQL_BUSCA, {"v": db.vetor_sql(vetor), "q": consulta_texto, "k": k}
        ).fetchall()
    return [
        Resultado(
            id=linha["id"],
            tipo=linha["tipo"],
            titulo=linha["titulo"],
            texto=linha["texto"],
            metadados=linha["metadados"],
            similaridade=float(linha["similaridade"]),
        )
        for linha in linhas
    ]
