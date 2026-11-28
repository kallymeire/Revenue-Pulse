"""Gerador de contas SIMULADAS (semente fixa) para demonstração e testes."""
from __future__ import annotations

import random

from .planos import CATALOGO

NOMES = ["Atlas", "Borealis", "Cobalto", "Delta", "Eclipse", "Fênix", "Granito", "Helix", "Íris", "Jade",
         "Kronos", "Lumen", "Mosaico", "Nimbus", "Órbita", "Prisma", "Quasar", "Radial"]


def gerar_contas(n: int = 18, semente: int = 11) -> list[dict]:
    r = random.Random(semente)
    contas = []
    for i in range(n):
        pi = min(3, int(r.random() * r.random() * 4 + r.random() * 0.9))
        modo = r.random()
        deriva = 0.03 + r.random() * 0.04 if modo < 0.35 else (-0.04 - r.random() * 0.04 if modo < 0.65 else (r.random() - 0.5) * 0.012)
        base = 40 + r.random() * 35
        v, serie = base, []
        for _ in range(12):
            serie.append(round(max(0.0, min(100.0, v)), 1))
            v += deriva * base + (r.random() - 0.5) * 7
        contas.append({"id": f"c{i + 1:02d}", "nome": NOMES[i % len(NOMES)], "plano": CATALOGO[pi].nome,
                       "mrr": round(CATALOGO[pi].preco * (0.85 + r.random() * 0.3), 2),
                       "integracoes": int(r.random() * 4), "serie": serie})
    return contas
