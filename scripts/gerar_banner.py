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


# Paletas da mascote. a = preta e dourada; b = branca com partes pretas (coruja-das-torres).
PALETAS = {
    "a": {
        "corpo": "#2B2420",
        "asa": "#171310",
        "borda": "#E3B04B",
        "rosto": "#F2C462",
        "aro": "#C8902E",
        "mancha": "#E6AE45",
        "barriga": "#F7DA8E",
        "marca": "#C8902E",
        "olho": "#1A1411",
        "bico": "#2B2420",
        "pe": "#E3B04B",
    },
    "b": {
        "corpo": "#ECE8E2",
        "asa": "#2A2523",
        "borda": "#2A2523",
        "rosto": "#FFFFFF",
        "aro": "#2A2523",
        "mancha": "#F1EDE7",
        "barriga": "#FFFFFF",
        "marca": "#2A2523",
        "olho": "#1A1411",
        "bico": "#E8B04E",
        "pe": "#2A2523",
    },
}
PALETA_PADRAO = "b"


def mascote(paleta=PALETA_PADRAO):
    """240x240: a Suindara, coruja de fone atrás do balcão, em estilo flat."""
    c = PALETAS[paleta]
    marcas = "".join(
        f'<path d="M{x - 5} {y}q5 5 10 0" fill="none" stroke="{c["marca"]}" '
        'stroke-width="2.5" stroke-linecap="round"/>'
        for x, y in ((108, 172), (132, 172), (120, 184), (104, 192), (136, 192))
    )
    olhos = "".join(
        f'<circle cx="{x}" cy="96" r="22" fill="{c["mancha"]}"/>'
        f'<circle cx="{x}" cy="97" r="15" fill="{c["olho"]}"/>'
        f'<circle cx="{x + 5}" cy="91" r="5.5" fill="#fff"/>'
        f'<circle cx="{x - 5}" cy="103" r="2.5" fill="#fff" fill-opacity=".8"/>'
        for x in (96, 144)
    )
    return (
        # corpo e asas
        f'<ellipse cx="120" cy="172" rx="58" ry="54" fill="{c["corpo"]}" stroke="{c["borda"]}" '
        'stroke-width="3"/>'
        f'<path d="M76 150C64 168 66 196 86 212C96 194 98 170 92 152Z" fill="{c["asa"]}"/>'
        f'<path d="M164 150C176 168 174 196 154 212C144 194 142 170 148 152Z" '
        f'fill="{c["asa"]}"/>'
        f'<ellipse cx="120" cy="184" rx="34" ry="30" fill="{c["barriga"]}"/>{marcas}'
        # cabeça e rosto em coração
        f'<path d="M120 28C170 28 196 58 196 98C196 138 164 158 120 158C76 158 44 138 44 98'
        f'C44 58 70 28 120 28Z" fill="{c["corpo"]}" stroke="{c["borda"]}" stroke-width="3"/>'
        f'<path d="M120 62C110 46 68 44 64 86C61 116 92 140 120 152C148 140 179 116 176 86'
        f'C172 44 130 46 120 62Z" fill="{c["rosto"]}" stroke="{c["aro"]}" stroke-width="5" '
        'stroke-linejoin="round"/>'
        # olhos, bochechas e bico
        f"{olhos}"
        '<ellipse cx="78" cy="122" rx="8" ry="4.5" fill="#F4A59A" fill-opacity=".6"/>'
        '<ellipse cx="162" cy="122" rx="8" ry="4.5" fill="#F4A59A" fill-opacity=".6"/>'
        f'<path d="M114 116Q120 113 126 116L121.5 128Q120 130 118.5 128Z" fill="{c["bico"]}"/>'
        # fone de atendimento
        f'<path d="M44 92C44 2 196 2 196 92" fill="none" stroke="{PRIM}" stroke-width="7" '
        'stroke-linecap="round"/>'
        f'<rect x="32" y="80" width="22" height="36" rx="11" fill="{PRIM}"/>'
        f'<rect x="186" y="80" width="22" height="36" rx="11" fill="{PRIM}"/>'
        f'<path d="M43 114Q50 142 88 140" fill="none" stroke="{PRIM}" stroke-width="5" '
        f'stroke-linecap="round"/><circle cx="92" cy="140" r="6" fill="{PRIM}"/>'
        # balcão e patinhas
        '<rect x="0" y="204" width="240" height="36" rx="10" fill="#17403C"/>'
        f'<rect x="0" y="204" width="240" height="6" rx="3" fill="{PRIM}"/>'
        f'<path d="M98 205q4-9 8 0q4-9 8 0M126 205q4-9 8 0q4-9 8 0" fill="{c["pe"]}"/>'
    )


def avatar(paleta=PALETA_PADRAO):
    """SVG avulso da mascote, usado no chat e no painel."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" role="img" '
        'aria-label="Suindara, a coruja de balcão"><title>Suindara</title>'
        f"{mascote(paleta)}</svg>\n"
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


def svg(nome, categoria, frase, lista, social=False, paleta=PALETA_PADRAO):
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
        desenho = f'<g transform="translate(820,150) scale(1.4)">{mascote(paleta)}</g>'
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
        desenho = f'<g transform="translate(976,40)">{mascote(paleta)}</g>'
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
    if "--opcoes" in sys.argv:  # prévias para escolher a paleta, sem tocar nos arquivos oficiais
        for p in PALETAS:
            (docs / f"mascote-opcao-{p}.svg").write_text(avatar(p), encoding="utf-8", newline="\n")
            (docs / f"banner-opcao-{p}.svg").write_text(
                svg(*args, paleta=p), encoding="utf-8", newline="\n"
            )
        sys.exit(print("prévias geradas em docs/: mascote-opcao-*.svg e banner-opcao-*.svg"))
    (docs / "banner.svg").write_text(svg(*args), encoding="utf-8", newline="\n")
    (docs / "social-preview.svg").write_text(
        svg(*args, social=True), encoding="utf-8", newline="\n"
    )
    raiz = docs.parent
    (raiz / "atendimento" / "static" / "suindara.svg").write_text(
        avatar(), encoding="utf-8", newline="\n"
    )
    print("docs/banner.svg e docs/social-preview.svg gerados para", config.NOME_PRODUTO)
