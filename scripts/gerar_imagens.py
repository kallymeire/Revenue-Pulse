#!/usr/bin/env python3
"""Gera docs/dashboard.png e docs/demo.gif a partir do painel REAL (docs/index.html).

Requisitos (uma vez):  pip install playwright pillow  &&  python -m playwright install chromium
Uso:                   python scripts/gerar_imagens.py
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
PAGINA = (RAIZ / "docs" / "index.html").as_uri()
W, H = 1440, 900


def quadro(pg, largura=960):
    im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    return im.resize((largura, int(im.height * largura / im.width)), Image.LANCZOS)


def nos(pg):
    return pg.evaluate("A.map((a,i)=>({i,n:a.n,x:a.x,y:a.y,st:a.st,mrr:a.mrr}))")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": W, "height": H}, color_scheme="dark", device_scale_factor=2)
        pg = ctx.new_page()
        pg.goto(PAGINA)
        pg.wait_for_timeout(5000)  # contas assentam em suas posições
        n = nos(pg)
        alvo = next((x for x in n if x["st"] == "expandir"), next((x for x in n if x["st"] != "monitorar"), n[0]))
        pg.mouse.click(alvo["x"], alvo["y"])
        pg.mouse.move(alvo["x"] - 120, alvo["y"] + 40, steps=12)
        pg.wait_for_timeout(1200)
        pg.screenshot(path=str(RAIZ / "docs" / "dashboard.png"))
        print("OK docs/dashboard.png")

        ctx2 = b.new_context(viewport={"width": W, "height": H}, color_scheme="dark")
        g = ctx2.new_page()
        g.goto(PAGINA)
        g.wait_for_timeout(5000)
        frames = []

        def snap(k=1):
            for _ in range(k):
                frames.append(quadro(g))

        n = nos(g)
        snap(3)
        xs = sorted(n, key=lambda a: a["x"])  # varre o campo da esquerda para a direita
        for a in xs[:: max(1, len(xs) // 8)]:
            g.mouse.move(a["x"] + 15, a["y"] + 10, steps=8)
            g.wait_for_timeout(120)
            snap()
        for idx in (alvo["i"], next(x["i"] for x in n if x["st"] == "reter") if any(x["st"] == "reter" for x in n) else alvo["i"]):
            t = n[idx]
            g.mouse.click(t["x"], t["y"])
            g.wait_for_timeout(900)
            snap(2)
            for tab in (1, 2, 3):
                g.click(f'[data-t="{tab}"]')
                g.wait_for_timeout(600)
                snap(2)
            g.click('[data-t="0"]')
        for consulta in ("expansão", "risco"):
            g.fill("#in", consulta)
            g.wait_for_timeout(900)
            snap(3)
        g.fill("#in", "")
        g.wait_for_timeout(500)
        snap(2)
        paleta = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT) for f in frames]
        paleta[0].save(RAIZ / "docs" / "demo.gif", save_all=True, append_images=paleta[1:], duration=420, loop=0, optimize=True, disposal=2)
        print(f"OK docs/demo.gif ({len(frames)} quadros)")
        b.close()


if __name__ == "__main__":
    main()
