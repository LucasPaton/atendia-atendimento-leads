"""Gera docs/banner.svg (1280x320) e docs/social-preview.svg (1280x640).

O nome vem de atendimento/config.py (NOME_PRODUTO): ao trocar o nome do produto,
rode `python scripts/gerar_banner.py` de novo. O PNG da prévia social sai do SVG com
um navegador headless (comando no fim do README, seção "Identidade visual").
"""

import random
from pathlib import Path
from xml.sax.saxutils import escape

FONTE = "-apple-system, Segoe UI, Inter, Roboto, Arial, sans-serif"

# Tema (o mesmo de atendimento/static/chat.html e .streamlit/config.toml).
FUNDO, TEXTO, SEC, PRIM, DEST = "#0B2321", "#ECFDF5", "#9DC4BA", "#34D399", "#FDBA74"


def balao(x, y, w, h, opacidade, cauda_direita=False):
    """Balão de conversa em contorno; a cauda fica embaixo, à esquerda ou à direita."""
    cx = x + w - 14 if cauda_direita else x + 14
    dx = 8 if cauda_direita else -8
    return (
        f'<g stroke="{PRIM}" stroke-opacity="{opacidade:.2f}" stroke-width="2" fill="none">'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{h / 2:.0f}"/>'
        f'<path d="M{cx - 6} {y + h - 1}L{cx + dx} {y + h + 9}L{cx + 6} {y + h - 2}"/></g>'
    )


def fundo_tematico(largura, altura, x0, livre):
    """Balões espalhados à direita, mais fortes perto da borda (o degradê some com o resto).

    `livre` = (x1, y1, x2, y2), área do motivo onde não entra balão de fundo.
    """
    rnd = random.Random(7)
    partes = []
    for _ in range(int(altura / 320 * 40)):
        x = rnd.uniform(x0, largura - 40)
        y = rnd.uniform(8, altura - 40)
        w = rnd.choice((44, 60, 76, 96))
        if x + w > livre[0] and x < livre[2] and y + 34 > livre[1] and y < livre[3]:
            continue
        op = 0.13 + 0.47 * ((x - x0) / (largura - x0)) * rnd.uniform(0.4, 1)
        partes.append(balao(round(x), round(y), w, 24, op, rnd.random() < 0.5))
    return "".join(partes)


def motivo():
    """240x240: atendente (pontos digitando + faísca), cliente e etiqueta de lead quente."""
    return (
        f'<rect x="8" y="28" width="168" height="72" rx="24" fill="{FUNDO}" stroke="{PRIM}" '
        f'stroke-width="4"/><path d="M36 98L24 124L60 99" fill="{FUNDO}" stroke="{PRIM}" '
        f'stroke-width="4" stroke-linejoin="round"/>'
        f'<circle cx="62" cy="64" r="8" fill="{PRIM}"/><circle cx="92" cy="64" r="8" '
        f'fill="{PRIM}" fill-opacity=".7"/><circle cx="122" cy="64" r="8" fill="{PRIM}" '
        f'fill-opacity=".45"/>'
        f'<path d="M176 12l5 13 13 5-13 5-5 13-5-13-13-5 13-5z" fill="{DEST}"/>'
        f'<rect x="64" y="136" width="168" height="64" rx="22" fill="{PRIM}"/>'
        f'<path d="M204 198L218 222L184 199" fill="{PRIM}"/>'
        f'<rect x="88" y="156" width="96" height="8" rx="4" fill="{FUNDO}" fill-opacity=".75"/>'
        f'<rect x="88" y="174" width="60" height="8" rx="4" fill="{FUNDO}" fill-opacity=".5"/>'
        f'<rect x="0" y="196" width="88" height="28" rx="14" fill="{DEST}"/>'
        f'<text x="44" y="215" font-size="13" font-weight="700" letter-spacing="1" '
        f'fill="{FUNDO}" text-anchor="middle">QUENTE</text>'
    )


def chips(lista, x, y, w, h, fonte, gap):
    saida = []
    for i, c in enumerate(lista):
        cx = x + i * (w + gap)
        saida.append(
            f'<rect x="{cx}" y="{y}" width="{w}" height="{h}" rx="{h // 2}" fill="{FUNDO}" '
            f'stroke="{PRIM}" stroke-opacity=".45"/>'
            f'<text x="{cx + w // 2}" y="{y + h // 2 + fonte // 3 + 1}" font-size="{fonte}" '
            f'fill="{TEXTO}" text-anchor="middle">{escape(c)}</text>'
        )
    return "".join(saida)


def svg(nome, categoria, frase, lista, social=False):
    largura, altura = 1280, 640 if social else 320
    rotulo = escape(f"{nome}: {frase}")
    if social:
        corte, fim, x0, livre = ".55", ".78", 640, (800, 140, 1170, 480)
        meio = frase.rfind(" ", 0, len(frase) // 2 + 6)
        linhas = [frase[:meio], frase[meio + 1 :]]
        texto = (
            f'<text x="80" y="232" font-size="18" letter-spacing="2" fill="{PRIM}" '
            f'font-weight="600">{escape(categoria)}</text>'
            f'<text x="80" y="312" font-size="72" font-weight="700" fill="{TEXTO}">'
            f"{escape(nome)}</text>"
            + "".join(
                f'<text x="80" y="{368 + i * 38}" font-size="28" fill="{SEC}">{escape(t)}</text>'
                for i, t in enumerate(linhas)
            )
            + chips(lista, 80, 444, 180, 48, 18, 16)
        )
        desenho = f'<g transform="translate(820,150) scale(1.4)">{motivo()}</g>'
    else:
        corte, fim, x0, livre = ".52", ".74", 560, (960, 24, 1224, 280)
        texto = (
            f'<text x="64" y="92" font-size="14" letter-spacing="2" fill="{PRIM}" '
            f'font-weight="600">{escape(categoria)}</text>'
            f'<text x="64" y="156" font-size="52" font-weight="700" fill="{TEXTO}">'
            f"{escape(nome)}</text>"
            f'<text x="64" y="200" font-size="21" fill="{SEC}">{escape(frase)}</text>'
            + chips(lista, 64, 236, 136, 36, 15, 14)
        )
        desenho = f'<g transform="translate(976,40)">{motivo()}</g>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" '
        f'viewBox="0 0 {largura} {altura}" role="img" aria-label="{rotulo}" '
        f'font-family="{FONTE}"><title>{rotulo}</title>'
        f'<defs><clipPath id="c"><rect width="{largura}" height="{altura}" rx="16"/></clipPath>'
        f'<linearGradient id="f" x1="0" x2="1"><stop offset="{corte}" stop-color="{FUNDO}"/>'
        f'<stop offset="{fim}" stop-color="{FUNDO}" stop-opacity="0"/></linearGradient></defs>'
        f'<g clip-path="url(#c)"><rect width="{largura}" height="{altura}" fill="{FUNDO}"/>'
        f"{fundo_tematico(largura, altura, x0, livre)}"
        f'<rect width="{largura}" height="{altura}" fill="url(#f)"/></g>'
        f"{texto}{desenho}</svg>\n"
    )


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from atendimento import config

    docs = Path(__file__).resolve().parent.parent / "docs"
    args = (
        config.NOME_PRODUTO,
        "ATENDIMENTO · VENDAS · IA",
        "Chat que responde pela base da loja e qualifica leads",
        ["RAG", "pgvector", "FastAPI"],
    )
    (docs / "banner.svg").write_text(svg(*args), encoding="utf-8", newline="\n")
    (docs / "social-preview.svg").write_text(
        svg(*args, social=True), encoding="utf-8", newline="\n"
    )
    print("docs/banner.svg e docs/social-preview.svg gerados para", config.NOME_PRODUTO)
