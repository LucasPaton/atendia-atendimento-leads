"""Avaliação do RAG: acerto de recuperação no top-3 e escalonamento correto.

Uso: python -m atendimento.avaliar [--minimo 0.8]  (rodar na raiz do projeto)
Precisa da base ingerida (python -m atendimento.ingestao).
"""

import argparse
import sys
from pathlib import Path

import yaml

from atendimento import config
from atendimento.busca import buscar
from atendimento.resposta import motivo_para_escalar


def fonte_bate(esperada: str, encontrada: str) -> bool:
    """'P026' bate com 'P026'; 'garantia' bate com qualquer trecho 'garantia#n'."""
    return encontrada == esperada or ("#" not in esperada and encontrada.startswith(f"{esperada}#"))


def avaliar(perguntas: list[dict]) -> dict:
    linhas, acertos_busca, com_fonte, acertos_escalar = [], 0, 0, 0
    for item in perguntas:
        resultados = buscar(item["pergunta"], k=3)
        ids = [r.id for r in resultados]
        melhor = max((r.similaridade for r in resultados), default=0.0)
        escalou = motivo_para_escalar(item["pergunta"], melhor) is not None
        acertou_busca = None
        if item.get("fonte"):
            com_fonte += 1
            acertou_busca = any(fonte_bate(item["fonte"], i) for i in ids)
            acertos_busca += acertou_busca
        acertos_escalar += escalou == item["escalar"]
        linhas.append(
            {
                **item,
                "top3": ids,
                "similaridade": melhor,
                "escalou": escalou,
                "acertou_busca": acertou_busca,
            }
        )
    return {
        "linhas": linhas,
        "acerto_top3": acertos_busca / com_fonte if com_fonte else 0.0,
        "acerto_escalonamento": acertos_escalar / len(perguntas),
        "perguntas_com_fonte": com_fonte,
        "total": len(perguntas),
    }


def relatorio(r: dict) -> str:
    modo = "embedding por API" if config.EMBEDDING_BASE_URL else "embedding local (sem LLM)"
    saida = [
        f"Modo: {modo}, limiar de similaridade {config.LIMIAR_SIMILARIDADE}",
        f"Acerto de recuperação top-3: {r['acerto_top3']:.0%} "
        f"({r['perguntas_com_fonte']} perguntas)",
        f"Escalonamento correto: {r['acerto_escalonamento']:.0%} ({r['total']} perguntas)",
        "",
        "| Pergunta | Esperado | Top-3 | Sim. | Escalou | OK |",
        "|---|---|---|---|---|---|",
    ]
    for li in r["linhas"]:
        ok = (li["acertou_busca"] is not False) and li["escalou"] == li["escalar"]
        saida.append(
            f"| {li['pergunta']} | {li.get('fonte') or 'humano'} | {', '.join(li['top3'])} "
            f"| {li['similaridade']:.2f} | {'sim' if li['escalou'] else 'não'} "
            f"| {'ok' if ok else 'falhou'} |"
        )
    return "\n".join(saida)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--arquivo", type=Path, default=Path("avaliacao/perguntas.yaml"))
    parser.add_argument("--minimo", type=float, default=0.0, help="falha abaixo deste acerto")
    args = parser.parse_args()
    resultado = avaliar(yaml.safe_load(args.arquivo.read_text(encoding="utf-8")))
    print(relatorio(resultado))
    if min(resultado["acerto_top3"], resultado["acerto_escalonamento"]) < args.minimo:
        sys.exit(f"Abaixo do mínimo de {args.minimo:.0%}")
