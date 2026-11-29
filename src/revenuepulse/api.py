"""API FastAPI do RevenuePulse com persistência opcional em SQLite e autenticação opcional por API Key."""
from __future__ import annotations

import json
import os
import secrets
import sqlite3
import threading
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query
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
DB_PATH = os.getenv("REVENUEPULSE_DB", str(Path(__file__).resolve().parents[2] / "revenuepulse.db"))


def verificar_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    esperada = os.getenv("REVENUEPULSE_API_KEY")
    if esperada and (not x_api_key or not secrets.compare_digest(x_api_key, esperada)):
        raise HTTPException(401, "API key inválida ou ausente (envie cabeçalho X-API-Key)")


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS contas (
            id TEXT PRIMARY KEY,
            nome TEXT NOT NULL,
            plano TEXT NOT NULL,
            mrr REAL NOT NULL,
            integracoes INTEGER NOT NULL,
            serie_json TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def _carregar_contas() -> None:
    if DB_PATH == ":memory:":
        return
    try:
        with _conn() as conn:
            rows = conn.execute("SELECT id, nome, plano, mrr, integracoes, serie_json FROM contas").fetchall()
        for r_id, nome, plano, mrr, integracoes, serie_json in rows:
            CONTAS[r_id] = {
                "id": r_id,
                "nome": nome,
                "plano": plano,
                "mrr": float(mrr),
                "integracoes": int(integracoes),
                "serie": json.loads(serie_json),
            }
    except sqlite3.Error:
        pass


def _salvar_conta(conta: dict) -> None:
    if DB_PATH == ":memory:":
        return
    with _conn() as conn:
        conn.execute(
            """
            INSERT INTO contas (id, nome, plano, mrr, integracoes, serie_json)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                nome = excluded.nome,
                plano = excluded.plano,
                mrr = excluded.mrr,
                integracoes = excluded.integracoes,
                serie_json = excluded.serie_json
            """,
            (conta["id"], conta["nome"], conta["plano"], conta["mrr"], conta["integracoes"], json.dumps(conta["serie"])),
        )
        conn.commit()


def _substituir_todas(novas: dict[str, dict]) -> None:
    if DB_PATH == ":memory:":
        return
    with _conn() as conn:
        conn.execute("DELETE FROM contas")
        for conta in novas.values():
            conn.execute(
                """
                INSERT INTO contas (id, nome, plano, mrr, integracoes, serie_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (conta["id"], conta["nome"], conta["plano"], conta["mrr"], conta["integracoes"], json.dumps(conta["serie"])),
            )
        conn.commit()


_carregar_contas()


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


@app.post("/contas", status_code=201, dependencies=[Depends(verificar_api_key)])
def criar_conta(c: ContaIn):
    if c.plano.lower() not in PLANOS:
        raise HTTPException(422, f"plano desconhecido; use um de {sorted(p.nome for p in CATALOGO)}")
    with _LOCK:
        CONTAS[c.id] = {**c.model_dump(), "plano": next(p.nome for p in CATALOGO if p.nome.lower() == c.plano.lower()),
                        "serie": CONTAS.get(c.id, {}).get("serie", [])}
        _salvar_conta(CONTAS[c.id])
    return CONTAS[c.id]


@app.post("/eventos", status_code=202, dependencies=[Depends(verificar_api_key)])
def registrar_evento(e: EventoIn):
    with _LOCK:
        if e.conta_id not in CONTAS:
            raise HTTPException(404, "conta não encontrada")
        CONTAS[e.conta_id]["serie"] = (CONTAS[e.conta_id]["serie"] + [e.uso_pct])[-52:]
        _salvar_conta(CONTAS[e.conta_id])
        return {"conta_id": e.conta_id, "eventos": len(CONTAS[e.conta_id]["serie"])}


@app.post("/demo/semear", dependencies=[Depends(verificar_api_key)])
def semear(n: int = Query(18, ge=1, le=18)):
    with _LOCK:
        CONTAS.clear()
        CONTAS.update({c["id"]: c for c in gerar_contas(n)})
        _substituir_todas(CONTAS)
    return {"contas": len(CONTAS), "aviso": "dados simulados"}


@app.get("/contas", dependencies=[Depends(verificar_api_key)])
def listar():
    return [{k: v for k, v in c.items() if k != "serie"} | {"eventos": len(c["serie"])} for c in CONTAS.values()]


@app.get("/contas/{conta_id}/recomendacao", dependencies=[Depends(verificar_api_key)])
def recomendacao(conta_id: str, pol: Politica = Depends(politica)):
    if conta_id not in CONTAS:
        raise HTTPException(404, "conta não encontrada")
    return _recomendar(CONTAS[conta_id], pol)


@app.get("/recomendacoes", dependencies=[Depends(verificar_api_key)])
def recomendacoes(pol: Politica = Depends(politica)):
    out = [_recomendar(c, pol) for c in CONTAS.values() if len(c["serie"]) >= 4]
    return sorted(out, key=lambda r: abs(r["impacto"]["se_agir"] - r["impacto"]["se_nao_agir"]), reverse=True)


@app.get("/", include_in_schema=False)
def painel():
    f = Path(__file__).resolve().parents[2] / "docs" / "index.html"
    if not f.exists():
        raise HTTPException(404, "painel de demonstração não encontrado (docs/index.html)")
    return FileResponse(f)
