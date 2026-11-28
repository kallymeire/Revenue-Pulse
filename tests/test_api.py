import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from revenuepulse.api import CONTAS, app  # noqa: E402

c = TestClient(app)


def setup_function():
    CONTAS.clear()


def test_health():
    assert c.get("/health").json()["status"] == "ok"


def test_fluxo_completo_conta_eventos_recomendacao():
    assert c.post("/contas", json={"id": "a1", "nome": "Atlas", "plano": "pro", "mrr": 2400, "integracoes": 3}).status_code == 201
    for v in [40, 44, 48, 52, 57, 61, 66, 70, 75, 80, 84, 90]:
        assert c.post("/eventos", json={"conta_id": "a1", "uso_pct": v}).status_code == 202
    r = c.get("/contas/a1/recomendacao", params={"desconto_maximo": 30}).json()
    assert r["acao"] == "expandir" and r["status"] == "valida"


def test_validacoes_de_entrada():
    assert c.post("/contas", json={"id": "x", "nome": "X", "plano": "Ouro", "mrr": 10}).status_code == 422
    assert c.post("/eventos", json={"conta_id": "nao-existe", "uso_pct": 10}).status_code == 404
    c.post("/contas", json={"id": "b", "nome": "B", "plano": "Pro", "mrr": 100})
    assert c.get("/contas/b/recomendacao").status_code == 422


def test_semear_e_listar_recomendacoes():
    assert c.post("/demo/semear").json()["contas"] == 18
    rs = c.get("/recomendacoes").json()
    assert len(rs) == 18 and all("trace" in r for r in rs)
