from revenuepulse.impact import impacto_expansao, impacto_retencao
from revenuepulse.planos import Politica, plano
from revenuepulse.signals import calcular_sinais, pontuar

SOBE = [40, 44, 48, 52, 57, 61, 66, 70, 75, 80, 84, 90]
CAI = [80, 76, 72, 66, 60, 55, 48, 42, 36, 30, 26, 20]


def test_serie_curta_e_rejeitada():
    try:
        calcular_sinais([1, 2, 3])
        assert False
    except ValueError:
        pass


def test_expansao_domina_quando_uso_sobe():
    ex, rk = pontuar(calcular_sinais(SOBE, 3), Politica())
    assert ex > 60 > rk


def test_risco_domina_quando_uso_cai():
    ex, rk = pontuar(calcular_sinais(CAI, 0), Politica())
    assert rk > 60 > ex


def test_scores_ficam_entre_0_e_100():
    for s in (SOBE, CAI, [0, 0, 0, 0], [100] * 12):
        ex, rk = pontuar(calcular_sinais(s, 9), Politica())
        assert 0 <= ex <= 100 and 0 <= rk <= 100


def test_impacto_expansao_usa_premissa():
    i = impacto_expansao(plano("Pro"), plano("Business"), 10)
    assert round(i["se_agir"]) == round((6500 * 0.9 - 2400) * 12 * 0.55) and i["se_nao_agir"] == 0


def test_impacto_retencao_reduz_a_perda():
    i = impacto_retencao(5000, 80)
    assert i["se_nao_agir"] == -48000 and i["se_agir"] == -24000
