"""Catálogo de planos e política comercial (valores de exemplo, não reais)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Plano:
    nome: str
    rank: int
    preco: float  # preço de lista mensal
    custo: float  # custo mensal de servir


@dataclass(frozen=True)
class Politica:
    margem_minima: float = 45.0  # % mínima de margem após desconto
    desconto_maximo: float = 12.0  # % máxima de desconto permitida
    limiar_uso: float = 80.0  # % de uso da cota que indica "batendo no teto"


CATALOGO = (
    Plano("Starter", 0, 900.0, 300.0),
    Plano("Pro", 1, 2400.0, 800.0),
    Plano("Business", 2, 6500.0, 2300.0),
    Plano("Enterprise", 3, 16000.0, 6200.0),
)


def plano(nome: str) -> Plano:
    for p in CATALOGO:
        if p.nome.lower() == nome.lower():
            return p
    raise KeyError(f"plano desconhecido: {nome}")


def proximo(p: Plano) -> Plano | None:
    return next((q for q in CATALOGO if q.rank == p.rank + 1), None)
