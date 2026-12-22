"""Ingestão da base de conhecimento: catálogo e políticas viram trechos com embedding.

Uso: python -m atendimento.ingestao
"""

import csv
import logging
from dataclasses import dataclass, field
from pathlib import Path

from atendimento import config, db
from atendimento.embeddings import gerar_embeddings
from atendimento.texto import normalizar

log = logging.getLogger(__name__)


@dataclass
class Trecho:
    id: str
    tipo: str
    titulo: str
    texto: str
    metadados: dict = field(default_factory=dict)


def preco_br(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def trechos_do_catalogo(caminho: Path) -> list[Trecho]:
    trechos = []
    with caminho.open(encoding="utf-8") as arquivo:
        for linha in csv.DictReader(arquivo):
            preco, estoque = float(linha["preco"]), int(linha["estoque"])
            disponivel = f"{estoque} unidades em estoque" if estoque else "sem estoque no momento"
            texto = (
                f"{linha['nome']}. Categoria: {linha['categoria']}. Preço: {preco_br(preco)}. "
                f"{disponivel.capitalize()}. Garantia do fabricante: "
                f"{linha['garantia_meses']} meses. {linha['especificacoes']}."
            )
            metadados = {
                "categoria": linha["categoria"],
                "preco": preco,
                "estoque": estoque,
                "garantia_meses": int(linha["garantia_meses"]),
            }
            trechos.append(Trecho(linha["id"], "produto", linha["nome"], texto, metadados))
    return trechos


def trechos_de_politica(caminho: Path) -> list[Trecho]:
    """Cada seção '## ' do markdown vira um trecho, com o título do documento junto."""
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    titulo_doc = next((linha[2:].strip() for linha in linhas if linha.startswith("# ")), "")
    secoes: list[tuple[str, list[str]]] = []
    for linha in linhas:
        if linha.startswith("## "):
            secoes.append((linha[3:].strip(), []))
        elif secoes and linha.strip():
            secoes[-1][1].append(linha.strip())
    return [
        Trecho(
            id=f"{caminho.stem}#{i}",
            tipo="politica",
            titulo=f"{titulo_doc}: {secao}",
            texto=" ".join(corpo),
            metadados={"documento": caminho.stem},
        )
        for i, (secao, corpo) in enumerate(secoes, start=1)
    ]


def carregar_trechos(pasta: Path = config.PASTA_DADOS) -> list[Trecho]:
    trechos = trechos_do_catalogo(pasta / "catalogo.csv")
    for caminho in sorted((pasta / "politicas").glob("*.md")):
        trechos += trechos_de_politica(caminho)
    return trechos


def ingerir(pasta: Path = config.PASTA_DADOS) -> int:
    """Recria a tabela de trechos. Idempotente: rodar duas vezes dá o mesmo resultado."""
    db.criar_tabelas()
    trechos = carregar_trechos(pasta)
    vetores = gerar_embeddings([f"{t.titulo}. {t.texto}" for t in trechos])
    with db.conectar() as con, con.transaction():
        con.execute("DELETE FROM trechos")
        for t, vetor in zip(trechos, vetores, strict=True):
            con.execute(
                "INSERT INTO trechos (id, tipo, titulo, texto, metadados, embedding, busca) "
                "VALUES (%s, %s, %s, %s, %s, %s::vector, to_tsvector('portuguese', %s))",
                (
                    t.id,
                    t.tipo,
                    t.titulo,
                    t.texto,
                    db.json(t.metadados),
                    db.vetor_sql(vetor),
                    normalizar(f"{t.titulo} {t.texto}"),
                ),
            )
    return len(trechos)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    total = ingerir()
    modo = "API de embeddings" if config.EMBEDDING_BASE_URL else "embedding local"
    print(f"{total} trechos ingeridos ({modo}).")
