<div align="center">

# 📈 RevenuePulse

**Motor de detecção de expansão de receita e risco de churn em contratos B2B recorrentes, com regras comerciais verificadas por solver.**

![CI](https://github.com/kallymeire/RevenuePulse/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.11-8b5cf6)
![Licença](https://img.shields.io/badge/licença-MIT-22d3ee)

</div>

## Ideia

Em contrato recorrente, o dinheiro não está só em fechar cliente novo. Está em perceber **quando uma conta está crescendo** (janela de upsell) e **quando ela começa a esfriar** (churn silencioso), e agir antes. O RevenuePulse transforma sinais de uso em recomendações comerciais e **nunca sugere uma condição que viole as regras de margem, desconto e elegibilidade**, porque cada oferta passa por um solver (Z3) antes de sair.

## Como funciona

```mermaid
flowchart LR
    E[eventos de uso<br/>POST /eventos] --> S[sinais<br/>tendência · queda · uso]
    S --> D{decidir<br/>expandir · reter · monitorar}
    D -->|há oferta| V[regras com Z3<br/>SAT / UNSAT + desconto máximo seguro]
    D -->|monitorar| I
    V --> I[impacto 12 meses<br/>agir × não agir]
    I --> X[explicação + trace]
```

As etapas são nós de um grafo **LangGraph** (com aresta condicional: sem oferta, pula a validação). Sem o LangGraph instalado, as mesmas funções rodam em sequência, e a resposta informa qual motor foi usado (`"motor"`).

### Regras (Z3)

Cada oferta é checada contra restrições nomeadas: `desconto_dentro_do_teto`, `margem_minima`, `elegibilidade_de_uso` e `plano_destino_maior` (expansão) ou `risco_minimo` (retenção). Se alguma falha, a oferta fica `bloqueada` e o Z3 (`Optimize`) calcula o **maior desconto seguro** que ainda respeita teto e margem. Uma implementação analítica independente (`validar_python`) confere o solver nos testes.

## Começar

```bash
git clone https://github.com/kallymeire/RevenuePulse.git
cd RevenuePulse

# Docker
docker compose up --build

# ou local
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=src uvicorn revenuepulse.api:app --reload   # Windows PowerShell: $env:PYTHONPATH="src"
python -m pytest -q
```

Depois: `POST /demo/semear` carrega 18 contas simuladas, `GET /recomendacoes` devolve as decisões, e `http://localhost:8000/docs` abre a documentação interativa. A raiz (`/`) serve o painel de demonstração.

| Método | Rota | O que faz |
|---|---|---|
| GET | `/health` | status |
| POST | `/contas` | cria ou atualiza uma conta (plano, MRR, integrações) |
| POST | `/eventos` | registra um ponto de uso (% da cota) |
| POST | `/demo/semear` | carrega contas simuladas |
| GET | `/contas` | lista contas |
| GET | `/contas/{id}/recomendacao` | decisão, validação, impacto e trace de uma conta |
| GET | `/recomendacoes` | decisões de todas as contas, ordenadas por impacto |

A política é passada por query: `margem_minima`, `desconto_maximo`, `limiar_uso`.

## Painel de demonstração

`docs/demo.html` é um painel interativo independente, com **dados simulados** e as regras reproduzidas em JavaScript. Ele ainda **não consome a API**.

## ⚠️ Limitações

- **Os dados são simulados** (gerador com semente fixa). Não há integração com um produto real.
- Os **scores** são heurísticas determinísticas, não um modelo treinado nem validado com dados reais de churn.
- O **impacto financeiro** usa premissas explícitas e arbitrárias (`p_sucesso_expansao = 0,55`, `eficacia_retencao = 0,5`), devolvidas em cada resposta.
- Os **planos, preços e custos** são valores de exemplo.
- A **explicação** é montada por template. Nenhum nó chama LLM.
- O armazenamento é **em memória**: reiniciar a API apaga as contas.
- Sem autenticação.

## Roadmap

- [x] API, regras com Z3, grafo LangGraph, simulador, testes e CI
- [ ] Persistência (SQLite/Postgres)
- [ ] Painel consumindo a API (Streamlit ou o painel atual)
- [ ] Calibrar scores e premissas com dados reais
- [ ] Nó de LLM opcional, só para redigir a explicação (as regras continuam no solver)
- [ ] Autenticação

## Autora

**Kallymeire Coelho** · [GitHub](https://github.com/kallymeire)

## Licença

MIT. Veja [LICENSE](LICENSE).
