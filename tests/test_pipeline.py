from revenuepulse.pipeline import executar
from revenuepulse.planos import Politica
from revenuepulse.simulador import gerar_contas

SOBE = [40, 44, 48, 52, 57, 61, 66, 70, 75, 80, 84, 90]
CAI = [80, 76, 72, 66, 60, 55, 48, 42, 36, 30, 26, 20]
PLANA = [50, 52, 49, 51, 50, 48, 52, 50, 51, 49, 50, 51]
CONTA = {"id": "x", "nome": "Teste", "plano": "Pro", "mrr": 2400, "integracoes": 3}


def run(serie, pol=Politica(), plano="Pro"):
    return executar({**CONTA, "plano": plano}, serie, pol, usar_langgraph=False)


def test_conta_em_crescimento_recebe_proposta_de_upgrade():
    r = run(SOBE, Politica(desconto_maximo=30))
    assert r["acao"] == "expandir" and r["status"] == "valida" and r["oferta"]["plano_destino"] == "Business"


def test_conta_em_queda_recebe_oferta_de_retencao():
    r = run(CAI, Politica(desconto_maximo=30))
    assert r["acao"] == "reter" and r["status"] == "valida" and r["impacto"]["se_nao_agir"] < 0


def test_conta_estavel_so_e_monitorada():
    r = run(PLANA)
    assert r["acao"] == "monitorar" and r["status"] == "sem_acao" and r["oferta"] is None


def test_regra_barra_desconto_proibido():
    r = run(SOBE, Politica(desconto_maximo=0))
    assert r["status"] == "bloqueada" and "desconto_dentro_do_teto" in r["validacao"]["violadas"]
    assert r["impacto"]["aplicavel"] is False and "BARRADA" in r["explicacao"]


def test_enterprise_nao_tem_upgrade():
    assert run(SOBE, plano="Enterprise")["acao"] != "expandir"


def test_trace_tem_as_etapas_na_ordem():
    et = [t["etapa"] for t in run(SOBE, Politica(desconto_maximo=30))["trace"]]
    assert et == ["sinais", "decisao", "regras", "impacto", "decisao_final"]


def test_simulador_e_deterministico_e_todas_as_contas_rodam():
    a, b = gerar_contas(18, 11), gerar_contas(18, 11)
    assert a == b and len(a) == 18
    for c in a:
        r = executar({k: c[k] for k in ("id", "nome", "plano", "mrr", "integracoes")}, c["serie"], usar_langgraph=False)
        assert r["acao"] in {"expandir", "reter", "monitorar"} and r["status"] in {"valida", "bloqueada", "sem_acao"}
