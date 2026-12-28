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


# Cores da mascote (coruja-das-torres: dourada, rosto branco em coração, olhos escuros).
OURO, OURO_ESC, ROSTO, OLHO, BICO = "#D9A15C", "#B8793A", "#FFF8EE", "#1B1410", "#F2C9A0"


def mascote():
    """240x240: a Suindara, coruja-das-torres de fone atrás do balcão."""
    pintas = "".join(
        f'<circle cx="{x}" cy="{y}" r="2.5" fill="{OURO_ESC}"/>'
        for x, y in ((106, 168), (134, 168), (120, 180), (100, 186), (140, 186))
    )
    return (
        # corpo, asas e barriga
        f'<ellipse cx="120" cy="160" rx="62" ry="62" fill="{OURO}"/>'
        f'<path d="M62 140C46 170 56 200 84 210L90 150Z" fill="{OURO_ESC}"/>'
        f'<path d="M178 140C194 170 184 200 156 210L150 150Z" fill="{OURO_ESC}"/>'
        f'<ellipse cx="120" cy="182" rx="36" ry="32" fill="{ROSTO}"/>{pintas}'
        # cabeça e rosto em coração
        f'<ellipse cx="120" cy="92" rx="70" ry="60" fill="{OURO}"/>'
        f'<path d="M120 56C106 34 58 36 56 82C54 118 94 142 120 160C146 142 186 118 184 82'
        f'C182 36 134 34 120 56Z" fill="{ROSTO}" stroke="{OURO_ESC}" stroke-width="5"/>'
        # olhos, bochechas e bico
        f'<ellipse cx="97" cy="92" rx="11" ry="13" fill="{OLHO}"/>'
        f'<ellipse cx="143" cy="92" rx="11" ry="13" fill="{OLHO}"/>'
        f'<circle cx="101" cy="87" r="3.5" fill="#fff"/>'
        f'<circle cx="147" cy="87" r="3.5" fill="#fff"/>'
        f'<ellipse cx="82" cy="116" rx="9" ry="5" fill="#F4A59A" fill-opacity=".55"/>'
        f'<ellipse cx="158" cy="116" rx="9" ry="5" fill="#F4A59A" fill-opacity=".55"/>'
        f'<path d="M120 104L112 116Q120 127 128 116Z" fill="{BICO}" stroke="{OURO_ESC}" '
        f'stroke-width="2" stroke-linejoin="round"/>'
        # fone de atendimento
        f'<path d="M50 96C44 14 196 14 190 96" fill="none" stroke="{PRIM}" stroke-width="8" '
        f'stroke-linecap="round"/>'
        f'<rect x="38" y="80" width="22" height="34" rx="10" fill="{PRIM}"/>'
        f'<rect x="180" y="80" width="22" height="34" rx="10" fill="{PRIM}"/>'
        f'<path d="M50 112Q60 142 92 140" fill="none" stroke="{PRIM}" stroke-width="5" '
        f'stroke-linecap="round"/><circle cx="96" cy="140" r="6" fill="{PRIM}"/>'
        # balcão e patinhas
        f'<rect x="0" y="200" width="240" height="40" rx="10" fill="#17403C"/>'
        f'<rect x="0" y="200" width="240" height="6" rx="3" fill="{PRIM}"/>'
        f'<path d="M98 200q4-10 8 0q4-10 8 0M126 200q4-10 8 0q4-10 8 0" fill="{BICO}" '
        f'stroke="{OURO_ESC}" stroke-width="2"/>'
    )


def avatar():
    """SVG avulso da mascote, usado no chat e no painel."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" role="img" '
        f'aria-label="Suindara, a coruja de balcão"><title>Suindara</title>{mascote()}</svg>\n'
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
        corte, fim, x0, livre = ".55", ".78", 640, (790, 120, 1280, 520)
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
        desenho = f'<g transform="translate(820,150) scale(1.4)">{mascote()}</g>'
    else:
        corte, fim, x0, livre = ".52", ".74", 560, (940, 0, 1280, 320)
        texto = (
            f'<text x="64" y="92" font-size="14" letter-spacing="2" fill="{PRIM}" '
            f'font-weight="600">{escape(categoria)}</text>'
            f'<text x="64" y="156" font-size="52" font-weight="700" fill="{TEXTO}">'
            f"{escape(nome)}</text>"
            f'<text x="64" y="200" font-size="21" fill="{SEC}">{escape(frase)}</text>'
            + chips(lista, 64, 236, 136, 36, 15, 14)
        )
        desenho = f'<g transform="translate(976,40)">{mascote()}</g>'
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
        "A coruja de balcão que atende pela base da loja e qualifica leads",
        ["RAG", "pgvector", "FastAPI"],
    )
    (docs / "banner.svg").write_text(svg(*args), encoding="utf-8", newline="\n")
    (docs / "social-preview.svg").write_text(
        svg(*args, social=True), encoding="utf-8", newline="\n"
    )
    raiz = docs.parent
    (raiz / "atendimento" / "static" / "suindara.svg").write_text(
        avatar(), encoding="utf-8", newline="\n"
    )
    print("docs/banner.svg e docs/social-preview.svg gerados para", config.NOME_PRODUTO)
