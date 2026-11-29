"""Orquestração da decisão: sinais -> decidir -> validar (Z3) -> impacto -> explicar.

Com LangGraph instalado, as etapas viram nós de um grafo com aresta condicional
(sem proposta, pula a validação). Sem LangGraph, as mesmas funções rodam em sequência.
Por padrão, a explicação usa template; se REVENUEPULSE_LLM_PROVIDER estiver configurado
(ex.: "ollama" ou "openai"), um passo opcional refina apenas o texto da explicação,
enquanto todas as regras e decisões permanecem no Z3 e nas funções determinísticas.
"""
from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.request
from dataclasses import asdict
from functools import lru_cache
from typing import Any, TypedDict

from .impact import Premissas, impacto_expansao, impacto_retencao
from .planos import Politica, plano as buscar_plano, proximo
from .rules import validar
from .signals import calcular_sinais, pontuar

LIMIAR_ACAO = 60.0


class Estado(TypedDict, total=False):
    conta: dict
    serie: list
    politica: Politica
    sinais: dict
    expansao: float
    risco: float
    acao: str
    oferta: dict | None
    validacao: dict
    status: str
    impacto: dict
    explicacao: str
    fonte_explicacao: str
    trace: list
    motor: str


def _passo(e: dict, etapa: str, detalhe: str) -> list:
    return list(e.get("trace", [])) + [{"etapa": etapa, "detalhe": detalhe}]


def n_sinais(e: dict) -> dict:
    sig = calcular_sinais(e["serie"], e["conta"].get("integracoes", 0))
    ex, rk = pontuar(sig, e["politica"])
    det = f"tendência {sig.tendencia * 100:.0f}% · uso {sig.uso:.0f}% · expansão {ex:.0f} × risco {rk:.0f}"
    return {"sinais": asdict(sig), "expansao": round(ex, 1), "risco": round(rk, 1), "trace": _passo(e, "sinais", det)}


def n_decidir(e: dict) -> dict:
    ex, rk = e["expansao"], e["risco"]
    atual = buscar_plano(e["conta"]["plano"])
    dest = proximo(atual)
    if ex >= LIMIAR_ACAO and ex >= rk and dest:
        acao, desc, alvo = "expandir", max(0, math.floor((ex - 50) / 4)), dest
    elif rk >= LIMIAR_ACAO:
        acao, desc, alvo = "reter", min(100, math.floor(rk / 6)), atual
    else:
        return {"acao": "monitorar", "oferta": None, "status": "sem_acao",
                "trace": _passo(e, "decisao", "sem sinal forte de expansão ou de churn: apenas monitorar")}
    final = alvo.preco * (1 - desc / 100)
    oferta = {"plano_destino": alvo.nome, "preco_lista": alvo.preco, "desconto_pct": desc,
              "preco_final": round(final, 2), "margem_pct": round((final - alvo.custo) / final * 100, 1)}
    return {"acao": acao, "oferta": oferta, "trace": _passo(e, "decisao", f"{acao}: {alvo.nome} com {desc}% de desconto")}


def n_validar(e: dict) -> dict:
    o, pol, sig = e["oferta"], e["politica"], e["sinais"]
    atual, dest = buscar_plano(e["conta"]["plano"]), buscar_plano(o["plano_destino"])
    if e["acao"] == "expandir":
        fatos = {"elegibilidade_de_uso": sig["uso"] >= pol.limiar_uso, "plano_destino_maior": dest.rank > atual.rank}
    else:
        fatos = {"risco_minimo": e["risco"] >= LIMIAR_ACAO}
    v = validar(lista=o["preco_lista"], custo=dest.custo, desconto=o["desconto_pct"], politica=pol, fatos=fatos)
    status = "valida" if v.sat else "bloqueada"
    det = f"{sum(r['ok'] for r in v.regras)}/{len(v.regras)} restrições ok ({v.solver})"
    return {"validacao": asdict(v), "status": status, "trace": _passo(e, "regras", det)}


def n_impacto(e: dict) -> dict:
    prem = Premissas()
    if e["acao"] == "expandir":
        imp = impacto_expansao(buscar_plano(e["conta"]["plano"]), buscar_plano(e["oferta"]["plano_destino"]), e["oferta"]["desconto_pct"], prem)
    elif e["acao"] == "reter":
        imp = impacto_retencao(e["conta"]["mrr"], e["risco"], prem)
    else:
        imp = {"se_agir": 0.0, "se_nao_agir": 0.0, "premissas": asdict(prem)}
    imp["aplicavel"] = e.get("status") == "valida"
    return {"impacto": imp, "trace": _passo(e, "impacto", f"agir {imp['se_agir']:.0f} × não agir {imp['se_nao_agir']:.0f}")}


def _redigir_com_llm(texto_base: str, contexto: dict[str, Any]) -> str | None:
    provedor = os.getenv("REVENUEPULSE_LLM_PROVIDER", "").strip().lower()
    if not provedor:
        return None
    prompt = (
        "Reescreva em português claro e objetivo a explicação executiva a seguir, "
        "sem alterar números, decisões ou regras:\n"
        f"Base: {texto_base}\n"
        f"Contexto: {json.dumps(contexto, ensure_ascii=False)}"
    )
    try:
        if provedor == "ollama":
            url = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
            modelo = os.getenv("REVENUEPULSE_LLM_MODEL", "llama3.2")
            payload = {"model": modelo, "prompt": prompt, "stream": False}
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                         headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            out = (data.get("response") or "").strip()
            return out or None
        if provedor == "openai":
            api_key = os.getenv("OPENAI_API_KEY", "").strip()
            if not api_key:
                return None
            url = os.getenv("OPENAI_CHAT_URL", "https://api.openai.com/v1/chat/completions")
            modelo = os.getenv("REVENUEPULSE_LLM_MODEL", "gpt-4o-mini")
            payload = {
                "model": modelo,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": "Você redige explicações concisas para RevOps sem alterar fatos ou números."},
                    {"role": "user", "content": prompt},
                ],
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices") or []
            if choices:
                out = ((choices[0].get("message") or {}).get("content") or "").strip()
                return out or None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError):
        return None
    return None


def n_explicar(e: dict) -> dict:
    sig, o, v = e["sinais"], e.get("oferta"), e.get("validacao")
    if e["acao"] == "monitorar":
        txt = "Sem sinal forte de expansão ou de churn. O motor só observa."
    elif e["status"] == "bloqueada":
        violadas = v.get("violadas", []) if isinstance(v, dict) else []
        txt = "Recomendação BARRADA pelas regras: " + ", ".join(str(r).replace("_", " ") for r in violadas) + "."
        if isinstance(v, dict) and v.get("desconto_maximo_seguro") is not None:
            txt += f" O maior desconto seguro é {v['desconto_maximo_seguro']:.1f}%."
    elif e["acao"] == "expandir":
        txt = (f"Uso {'subiu' if sig['tendencia'] >= 0 else 'caiu'} {abs(sig['tendencia']) * 100:.0f}% e está em {sig['uso']:.0f}% da cota: "
               f"janela de upgrade para {o['plano_destino']}, com {o['desconto_pct']}% de desconto e margem de {o['margem_pct']:.0f}%.")
    else:
        txt = (f"Engajamento em queda ({sig['tendencia'] * 100:.0f}%): churn silencioso. "
               f"Oferta de retenção de {o['desconto_pct']}% mantém margem de {o['margem_pct']:.0f}%.")

    fonte = "template"
    if e.get("usar_llm", True) and os.getenv("REVENUEPULSE_LLM_PROVIDER"):
        resumo = {
            "acao": e.get("acao"),
            "status": e.get("status"),
            "oferta": o,
            "impacto": e.get("impacto"),
        }
        texto_llm = _redigir_com_llm(txt, resumo)
        if texto_llm:
            txt = texto_llm
            fonte = f"llm:{os.getenv('REVENUEPULSE_LLM_PROVIDER').strip().lower()}"

    return {"explicacao": txt, "fonte_explicacao": fonte,
            "trace": _passo(e, "decisao_final", f"{e['status']} ({fonte})")}


def _rota(e: dict) -> str:
    return "no_validar" if e["acao"] != "monitorar" else "no_impacto"


@lru_cache(maxsize=1)
def construir_grafo():
    from langgraph.graph import END, START, StateGraph

    g = StateGraph(Estado)
    for nome, fn in (("no_sinais", n_sinais), ("no_decidir", n_decidir), ("no_validar", n_validar),
                     ("no_impacto", n_impacto), ("no_explicar", n_explicar)):
        g.add_node(nome, fn)  # nomes diferentes das chaves do estado (exigência do LangGraph)
    g.add_edge(START, "no_sinais")
    g.add_edge("no_sinais", "no_decidir")
    g.add_conditional_edges("no_decidir", _rota, {"no_validar": "no_validar", "no_impacto": "no_impacto"})
    g.add_edge("no_validar", "no_impacto")
    g.add_edge("no_impacto", "no_explicar")
    g.add_edge("no_explicar", END)
    return g.compile()


def executar(conta: dict, serie: list, politica: Politica = Politica(), usar_langgraph: bool = True,
             usar_llm: bool = True) -> dict[str, Any]:
    estado: dict = {"conta": conta, "serie": list(serie), "politica": politica, "usar_llm": usar_llm, "trace": []}
    saida = None
    if usar_langgraph:
        try:
            grafo = construir_grafo()
        except ImportError:
            grafo = None
        if grafo is not None:
            saida = dict(grafo.invoke(estado))
            saida["motor"] = "langgraph"
    if saida is None:
        saida = dict(estado)
        saida.update(n_sinais(saida))
        saida.update(n_decidir(saida))
        if saida["acao"] != "monitorar":
            saida.update(n_validar(saida))
        saida.update(n_impacto(saida))
        saida.update(n_explicar(saida))
        saida["motor"] = "sequencial"
    chaves = ("sinais", "expansao", "risco", "acao", "status", "oferta", "validacao", "impacto",
              "explicacao", "fonte_explicacao", "trace", "motor")
    r = {k: saida.get(k) for k in chaves}
    r["conta_id"] = conta.get("id")
    r["politica"] = asdict(politica)
    return r
