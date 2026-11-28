"""Regras comerciais verificadas pelo Z3 Solver.

Cada regra é uma restrição nomeada. A oferta só é "válida" se TODAS forem satisfeitas.
Além de validar, o solver (Optimize) calcula o MAIOR desconto seguro para a oferta.
`validar_python` é uma referência analítica independente, usada nos testes para
conferir o Z3 e como alternativa se o z3-solver não estiver instalado.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from .planos import Politica


@dataclass
class Validacao:
    sat: bool
    regras: list[dict] = field(default_factory=list)  # [{"regra": str, "ok": bool}]
    violadas: list[str] = field(default_factory=list)
    desconto_maximo_seguro: float | None = None
    solver: str = "z3"


def _q(x: float):
    from z3 import RealVal

    return RealVal(repr(float(x)))


def _numericas(d, preco, custo: float, pol: Politica) -> dict:
    from z3 import And

    return {
        "desconto_dentro_do_teto": And(d >= 0, d <= _q(pol.desconto_maximo)),
        "margem_minima": preco - _q(custo) >= (_q(pol.margem_minima) / 100) * preco,
    }


def _validar_z3(lista: float, custo: float, desconto: float, pol: Politica, fatos: dict[str, bool]) -> Validacao:
    from z3 import Optimize, Real, Solver, sat

    d, preco = Real("d"), Real("preco")
    base = [d == _q(desconto), preco == _q(lista) * (100 - d) / 100]
    regras: list[dict] = [{"regra": n, "ok": bool(ok)} for n, ok in fatos.items()]
    for nome, expr in _numericas(d, preco, custo, pol).items():
        s = Solver()
        s.add(*base)
        s.add(expr)
        regras.append({"regra": nome, "ok": s.check() == sat})
    ok = all(r["ok"] for r in regras)
    seguro = None
    if all(fatos.values()):
        o = Optimize()
        o.add(preco == _q(lista) * (100 - d) / 100)
        o.add(*_numericas(d, preco, custo, pol).values())
        o.maximize(d)
        if o.check() == sat:
            seguro = float(Fraction(str(o.model().eval(d, model_completion=True).as_fraction())))
    return Validacao(ok, regras, [r["regra"] for r in regras if not r["ok"]], seguro, "z3")


def validar_python(lista: float, custo: float, desconto: float, pol: Politica, fatos: dict[str, bool]) -> Validacao:
    """Referência analítica (sem solver). Mesmas regras, mesma resposta."""
    preco = lista * (1 - desconto / 100)
    regras = [{"regra": n, "ok": bool(ok)} for n, ok in fatos.items()]
    regras.append({"regra": "desconto_dentro_do_teto", "ok": 0 <= desconto <= pol.desconto_maximo})
    regras.append({"regra": "margem_minima", "ok": preco - custo >= pol.margem_minima / 100 * preco - 1e-9})
    seguro = None
    if all(fatos.values()):
        folga = 1 - custo / ((1 - pol.margem_minima / 100) * lista) if pol.margem_minima < 100 else -1
        teto_margem = 100 * folga
        if teto_margem >= 0:
            seguro = min(pol.desconto_maximo, teto_margem)
    return Validacao(all(r["ok"] for r in regras), regras, [r["regra"] for r in regras if not r["ok"]], seguro, "python-referencia")


def validar(*, lista: float, custo: float, desconto: float, politica: Politica, fatos: dict[str, bool], usar_z3: bool = True) -> Validacao:
    if usar_z3:
        try:
            return _validar_z3(lista, custo, desconto, politica, fatos)
        except ImportError:
            pass
    return validar_python(lista, custo, desconto, politica, fatos)
