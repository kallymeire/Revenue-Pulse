"""API FastAPI do RevenuePulse. Armazenamento em memória (demonstração)."""
from __future__ import annotations

import threading
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .pipeline import executar
from .planos import CATALOGO, Politica
from .simulador import gerar_contas

app = FastAPI(title="RevenuePulse", version="0.1.0",
              description="Detecção de expansão de receita e risco de churn, com regras verificadas por Z3.")
_LOCK = threading.Lock()
CONTAS: dict[str, dict] = {}
PLANOS = {p.nome.lower() for p in CATALOGO}


class ContaIn(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    nome: str = Field(min_length=1, max_length=80)
    plano: str
    mrr: float = Field(gt=0)
    integracoes: int = Field(default=0, ge=0, le=50)


class EventoIn(BaseModel):
    conta_id: str
    uso_pct: float = Field(ge=0, le=100)


def politica(margem_minima: float = Query(45, ge=0, le=95), desconto_maximo: float = Query(12, ge=0, le=50),
             limiar_uso: float = Query(80, ge=0, le=100)) -> Politica:
    return Politica(margem_minima, desconto_maximo, limiar_uso)


def _recomendar(conta: dict, pol: Politica) -> dict:
    if len(conta["serie"]) < 4:
        raise HTTPException(422, "série insuficiente: envie ao menos 4 eventos de uso")
    return executar({k: conta[k] for k in ("id", "nome", "plano", "mrr", "integracoes")}, conta["serie"], pol)


@app.get("/health")
def health():
    return {"status": "ok", "contas": len(CONTAS)}


@app.post("/contas", status_code=201)
def criar_conta(c: ContaIn):
    if c.plano.lower() not in PLANOS:
        raise HTTPException(422, f"plano desconhecido; use um de {sorted(p.nome for p in CATALOGO)}")
    with _LOCK:
        CONTAS[c.id] = {**c.model_dump(), "plano": next(p.nome for p in CATALOGO if p.nome.lower() == c.plano.lower()),
                        "serie": CONTAS.get(c.id, {}).get("serie", [])}
    return CONTAS[c.id]


@app.post("/eventos", status_code=202)
def registrar_evento(e: EventoIn):
    with _LOCK:
        if e.conta_id not in CONTAS:
            raise HTTPException(404, "conta não encontrada")
        CONTAS[e.conta_id]["serie"] = (CONTAS[e.conta_id]["serie"] + [e.uso_pct])[-52:]
        return {"conta_id": e.conta_id, "eventos": len(CONTAS[e.conta_id]["serie"])}


@app.post("/demo/semear")
def semear(n: int = Query(18, ge=1, le=18)):
    with _LOCK:
        CONTAS.clear()
        CONTAS.update({c["id"]: c for c in gerar_contas(n)})
    return {"contas": len(CONTAS), "aviso": "dados simulados"}


@app.get("/contas")
def listar():
    return [{k: v for k, v in c.items() if k != "serie"} | {"eventos": len(c["serie"])} for c in CONTAS.values()]


@app.get("/contas/{conta_id}/recomendacao")
def recomendacao(conta_id: str, pol: Politica = Depends(politica)):
    if conta_id not in CONTAS:
        raise HTTPException(404, "conta não encontrada")
    return _recomendar(CONTAS[conta_id], pol)


@app.get("/recomendacoes")
def recomendacoes(pol: Politica = Depends(politica)):
    out = [_recomendar(c, pol) for c in CONTAS.values() if len(c["serie"]) >= 4]
    return sorted(out, key=lambda r: abs(r["impacto"]["se_agir"] - r["impacto"]["se_nao_agir"]), reverse=True)


@app.get("/", include_in_schema=False)
def painel():
    f = Path(__file__).resolve().parents[2] / "docs" / "index.html"
    if not f.exists():
        raise HTTPException(404, "painel de demonstração não encontrado (docs/index.html)")
    return FileResponse(f)
