"""Sinais de uso e scores de expansão e de risco (determinísticos)."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .planos import Politica


def limitar(v: float, a: float = 0.0, b: float = 100.0) -> float:
    return max(a, min(b, v))


@dataclass(frozen=True)
class Sinais:
    uso: float  # último ponto da série (% da cota)
    tendencia: float  # variação relativa entre o primeiro e o último ponto
    queda_recente: float  # último ponto menos o de 3 semanas antes (negativo = caiu)
    estabilidade: float  # 0..100, maior = menos oscilação
    integracoes: int


def calcular_sinais(serie: list[float], integracoes: int = 0) -> Sinais:
    if len(serie) < 4:
        raise ValueError("série insuficiente: mínimo de 4 pontos")
    s = [limitar(float(x)) for x in serie[-12:]]
    uso = s[-1]
    base = s[0] if s[0] > 0 else 1.0
    desvio = math.sqrt(sum((x - uso) ** 2 for x in s) / len(s))
    return Sinais(uso, (s[-1] - s[0]) / base, s[-1] - s[-4], limitar(100 - desvio * 3), int(integracoes))


def pontuar(sig: Sinais, pol: Politica) -> tuple[float, float]:
    """Devolve (score de expansão, score de risco), ambos de 0 a 100."""
    uso_pts = 30.0 if sig.uso >= pol.limiar_uso else sig.uso / pol.limiar_uso * 18.0
    expansao = max(0.0, sig.tendencia) * 100 + uso_pts + min(sig.integracoes, 3) * 5
    risco = max(0.0, -sig.tendencia) * 110 + max(0.0, -sig.queda_recente) * 1.4 + (22.0 if sig.uso < 35 else 0.0)
    return limitar(expansao), limitar(risco)
