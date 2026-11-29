"""Impacto financeiro estimado (12 meses) de agir contra não agir. Premissas explícitas."""
from __future__ import annotations

import os
from dataclasses import asdict, dataclass

from .planos import Plano


def _env_float(nome: str, padrao: float, minimo: float = 0.0, maximo: float = 1.0) -> float:
    bruto = os.getenv(nome)
    if bruto is None or not bruto.strip():
        return padrao
    try:
        val = float(bruto.strip().replace(",", "."))
    except ValueError:
        return padrao
    return max(minimo, min(maximo, val))


@dataclass(frozen=True)
class Premissas:
    p_sucesso_expansao: float = 0.55  # chance de o cliente aceitar o upgrade
    eficacia_retencao: float = 0.50   # fração do churn esperado que a oferta evita

    def __post_init__(self) -> None:
        p_exp = _env_float("REVENUEPULSE_P_EXPANSAO", self.p_sucesso_expansao)
        ef_ret = _env_float("REVENUEPULSE_EFICACIA_RETENCAO", self.eficacia_retencao)
        object.__setattr__(self, "p_sucesso_expansao", p_exp)
        object.__setattr__(self, "eficacia_retencao", ef_ret)


def calibrar_premissas_por_historico(
    upgrades_aceitos: int,
    upgrades_oferecidos: int,
    contas_retidas: int,
    contas_em_risco: int,
    padrao: Premissas | None = None,
) -> Premissas:
    """Calibra premissas com base em dados históricos reais (com suavização segura)."""
    base = padrao or Premissas()
    p_exp = (upgrades_aceitos / upgrades_oferecidos) if upgrades_oferecidos > 0 else base.p_sucesso_expansao
    ef_ret = (contas_retidas / contas_em_risco) if contas_em_risco > 0 else base.eficacia_retencao
    return Premissas(
        p_sucesso_expansao=round(max(0.05, min(0.95, p_exp)), 4),
        eficacia_retencao=round(max(0.05, min(0.95, ef_ret)), 4),
    )


def impacto_expansao(atual: Plano, destino: Plano, desconto_pct: float, p: Premissas = Premissas()) -> dict:
    preco_final = destino.preco * (1 - desconto_pct / 100)
    ganho_arr = (preco_final - atual.preco) * 12
    return {
        "se_agir": round(ganho_arr * p.p_sucesso_expansao, 2),
        "se_nao_agir": 0.0,
        "premissas": asdict(p),
    }


def impacto_retencao(mrr: float, risco: float, p: Premissas = Premissas()) -> dict:
    perda = -mrr * 12 * risco / 100  # churn esperado = risco como probabilidade
    return {
        "se_agir": round(perda * (1 - p.eficacia_retencao), 2),
        "se_nao_agir": round(perda, 2),
        "premissas": asdict(p),
    }
