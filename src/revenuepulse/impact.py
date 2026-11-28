"""Impacto financeiro estimado (12 meses) de agir contra não agir. Premissas explícitas."""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .planos import Plano


@dataclass(frozen=True)
class Premissas:
    p_sucesso_expansao: float = 0.55  # chance de o cliente aceitar o upgrade
    eficacia_retencao: float = 0.50  # fração do churn esperado que a oferta evita


def impacto_expansao(atual: Plano, destino: Plano, desconto_pct: float, p: Premissas = Premissas()) -> dict:
    preco_final = destino.preco * (1 - desconto_pct / 100)
    ganho_arr = (preco_final - atual.preco) * 12
    return {"se_agir": ganho_arr * p.p_sucesso_expansao, "se_nao_agir": 0.0, "premissas": asdict(p)}


def impacto_retencao(mrr: float, risco: float, p: Premissas = Premissas()) -> dict:
    perda = -mrr * 12 * risco / 100  # churn esperado = risco como probabilidade
    return {"se_agir": perda * (1 - p.eficacia_retencao), "se_nao_agir": perda, "premissas": asdict(p)}
