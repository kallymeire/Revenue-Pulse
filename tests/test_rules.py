import pytest

from revenuepulse.planos import Politica
from revenuepulse.rules import validar, validar_python

POL = Politica(margem_minima=45, desconto_maximo=12, limiar_uso=80)
OK = {"elegibilidade_de_uso": True, "plano_destino_maior": True}


def test_oferta_dentro_das_regras():
    v = validar_python(6500, 2300, 8, POL, OK)
    assert v.sat and v.violadas == []


def test_desconto_acima_do_teto_e_barrado():
    v = validar_python(6500, 2300, 15, POL, OK)
    assert not v.sat and "desconto_dentro_do_teto" in v.violadas


def test_margem_baixa_e_barrada():
    v = validar_python(6500, 2300, 12, Politica(margem_minima=60, desconto_maximo=12), OK)
    assert not v.sat and "margem_minima" in v.violadas


def test_fato_falso_barra_e_nao_ha_desconto_seguro():
    v = validar_python(6500, 2300, 5, POL, {**OK, "elegibilidade_de_uso": False})
    assert not v.sat and v.desconto_maximo_seguro is None


def test_desconto_seguro_e_o_menor_entre_teto_e_margem():
    assert validar_python(6500, 2300, 5, POL, OK).desconto_maximo_seguro == 12
    v = validar_python(6500, 2300, 5, Politica(margem_minima=60, desconto_maximo=12), OK)
    assert abs(v.desconto_maximo_seguro - 11.538) < 0.01


def test_z3_concorda_com_a_referencia():
    pytest.importorskip("z3")
    for desc in (0, 5, 12, 15):
        for pol in (POL, Politica(margem_minima=60, desconto_maximo=12), Politica(margem_minima=30, desconto_maximo=40)):
            for fatos in (OK, {**OK, "plano_destino_maior": False}):
                a = validar(lista=6500, custo=2300, desconto=desc, politica=pol, fatos=fatos)
                b = validar_python(6500, 2300, desc, pol, fatos)
                assert a.solver == "z3" and a.sat == b.sat and sorted(a.violadas) == sorted(b.violadas)
                assert (a.desconto_maximo_seguro is None) == (b.desconto_maximo_seguro is None)
                if b.desconto_maximo_seguro is not None:
                    assert abs(a.desconto_maximo_seguro - b.desconto_maximo_seguro) < 1e-6
