"""Captura de tela do chat e do painel (usada no CI para o README).

Uso: python scripts/captura_telas.py docs
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

PASTA = Path(sys.argv[1] if len(sys.argv) > 1 else "docs")
MENSAGENS = [
    "Procuro um notebook com 16 GB para trabalho",
    "Meu orçamento é até R$ 4.000 e preciso para amanhã",
    "Quero comprar, me chamo Ana e meu e-mail é ana@cliente.test",
]

with sync_playwright() as p:
    navegador = p.chromium.launch()
    pagina = navegador.new_page(viewport={"width": 1200, "height": 720})
    pagina.goto("http://localhost:8000/")
    for i, texto in enumerate(MENSAGENS, start=1):
        pagina.fill("#texto", texto)
        pagina.click("button[type=submit]")
        pagina.wait_for_function(
            f"document.querySelectorAll('.msg.assistente').length >= {i}", timeout=30_000
        )
    pagina.screenshot(path=PASTA / "chat.png")

    painel = navegador.new_page(viewport={"width": 1400, "height": 1000})
    painel.goto("http://localhost:8501/")
    painel.get_by_text("Conversas recentes").wait_for(timeout=60_000)
    painel.wait_for_timeout(4000)  # gráficos do Streamlit terminam de desenhar
    painel.screenshot(path=PASTA / "painel.png", full_page=True)
    navegador.close()
