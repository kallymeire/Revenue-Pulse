<div align="center">

# 📈 REVENUE·PULSE

**Motor que detecta a hora certa de expandir receita e o risco silencioso de churn em contas B2B, e só recomenda ofertas que passam por regras verificadas pelo solver Z3.**

[![CI](https://github.com/kallymeire/Revenue-Pulse/actions/workflows/ci.yml/badge.svg)](https://github.com/kallymeire/Revenue-Pulse/actions)
![Python](https://img.shields.io/badge/python-3.11-8b5cf6)
![Licença](https://img.shields.io/badge/licença-MIT-22d3ee)
![Z3](https://img.shields.io/badge/regras-Z3_Solver-3ef2b0)
![LangGraph](https://img.shields.io/badge/agentes-LangGraph-fb7185)

[**▶ Ver o painel ao vivo**](https://kallymeire.github.io/Revenue-Pulse/) · [Por que existe](#-por-que-isto-existe) · [Como funciona](#️-como-funciona) · [Começar](#-começar-em-1-minuto) · [API](#-api) · [Roadmap](#-roadmap)

<a href="https://kallymeire.github.io/Revenue-Pulse/">
  <img src="docs/demo.gif" alt="Painel RevenuePulse: campo neural de contas, cards de KPI, busca que conecta contas, validação das regras e trace da decisão" width="900">
</a>

</div>

---

## 💡 Por que isto existe

Em contrato recorrente, o dinheiro não está só em fechar cliente novo. Está em perceber **quando uma conta está crescendo** (janela de upsell) e **quando ela começa a esfriar** (churn silencioso), e agir antes do cancelamento.

O problema é que sugestão automática sem trava queima margem: desconto proibido, plano incoerente, oferta abaixo do custo. Por isso toda recomendação do RevenuePulse passa por um **solver (Z3)** antes de sair, e fica registrada com o **trace completo** da decisão.

- **Sinal de expansão:** uso encostando no teto da cota, crescimento constante, mais integrações.
- **Sinal de churn:** uso em queda, engajamento mudando de padrão, queda recente.
- **Trava financeira:** margem mínima, desconto máximo e elegibilidade verificados formalmente.
- **Impacto:** quanto vale agir contra não agir, com as premissas à vista.

## 🖥️ O painel

Um campo neural em HTML puro (sem build, sem framework). Contas são formas no espaço: **triângulo** para expandir, **losango** para reter, **círculo** para monitorar e **anel tracejado** para recomendação barrada pelas regras.

| | |
|---|---|
| **Campo neural** | O mouse é uma sonda: contas próximas são puxadas e conectadas por linhas com pulsos de luz. Eixos: risco de churn × expansão. Tamanho = MRR. |
| **Busca que conecta** | Digite `expansão`, `risco`, `bloqueada` ou `enterprise risco`: feixes ligam o hub às contas que batem e as outras apagam. |
| **KPIs que filtram** | Cards com anel e contagem animada. Clique para acender no campo as contas daquele indicador. |
| **Card da conta** | Abas **Sinais** (radar de 5 dimensões), **Regras** (SAT/UNSAT com barras de valor contra limite), **Impacto** (slider de probabilidade recalcula o valor de agir) e **Trace** (linha do tempo clicável). |
| **Command Deck** | Mostradores giratórios de margem, desconto e limiar de uso, mais presets. Ao girar, as formas mudam e recomendações passam a ser bloqueadas ao vivo. |

> O painel (`docs/index.html`) usa **dados simulados** e reproduz as regras em JavaScript. Ele ainda não consome a API. A validação com o Z3 acontece na API.

## ⚙️ Como funciona

```mermaid
flowchart LR
    E[eventos de uso<br/>POST /eventos] --> S[sinais<br/>tendência · queda · uso]
    S --> D{decidir<br/>expandir · reter · monitorar}
    D -->|há oferta| V[regras com Z3<br/>SAT / UNSAT + desconto máximo seguro]
    D -->|monitorar| I
    V --> I[impacto 12 meses<br/>agir × não agir]
    I --> X[explicação + trace]
```

As etapas são nós de um grafo **LangGraph**, com aresta condicional (sem oferta, pula a validação). Sem o LangGraph instalado, as mesmas funções rodam em sequência, e a resposta informa o motor usado (`"motor"`).

### Regras verificadas pelo Z3

Cada oferta é checada contra restrições nomeadas: `desconto_dentro_do_teto`, `margem_minima`, `elegibilidade_de_uso` e `plano_destino_maior` (expansão) ou `risco_minimo` (retenção). Se alguma falha, a oferta fica `bloqueada` e o Z3 (`Optimize`) calcula o **maior desconto seguro** que ainda respeita teto e margem. Uma implementação analítica independente confere o solver nos testes.

## 🚀 Começar em 1 minuto

```bash
git clone https://github.com/kallymeire/Revenue-Pulse.git
cd Revenue-Pulse

# painel (sem dependências)
python -m http.server 8080 -d docs      # abra http://localhost:8080

# API completa com Docker
docker compose up --build

# ou local
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
PYTHONPATH=src uvicorn revenuepulse.api:app --reload   # PowerShell: $env:PYTHONPATH="src"
python -m pytest -q
```

Depois: `POST /demo/semear` carrega 18 contas simuladas, `GET /recomendacoes` devolve as decisões e `http://localhost:8000/docs` abre a documentação interativa.

## 🔌 API

| Método | Rota | O que faz |
|---|---|---|
| GET | `/health` | status |
| POST | `/contas` | cria ou atualiza uma conta (plano, MRR, integrações) |
| POST | `/eventos` | registra um ponto de uso (% da cota) |
| POST | `/demo/semear` | carrega contas simuladas |
| GET | `/contas` | lista contas |
| GET | `/contas/{id}/recomendacao` | decisão, validação, impacto e trace de uma conta |
| GET | `/recomendacoes` | decisões de todas as contas, ordenadas por impacto |

A política vai por query: `margem_minima`, `desconto_maximo`, `limiar_uso`.

## 🗂️ Estrutura

```
Revenue-Pulse/
├── src/revenuepulse/
│   ├── planos.py  signals.py  rules.py      # catálogo, sinais, regras com Z3
│   ├── impact.py  pipeline.py               # impacto e grafo LangGraph
│   ├── simulador.py  api.py                 # dados simulados e FastAPI
├── tests/                                   # sinais, regras, pipeline e API
├── docs/                                    # painel publicado no GitHub Pages
│   ├── index.html  demo.gif  dashboard.png
├── scripts/gerar_imagens.py                 # recria as imagens a partir do painel real
├── .github/workflows/ci.yml                 # testes a cada push
├── Dockerfile  docker-compose.yml
└── requirements.txt
```

## 🧭 Roadmap

- [x] API, regras com Z3, grafo LangGraph, simulador, testes e CI
- [x] Painel interativo com campo neural, busca que conecta e validação das regras
- [x] Persistência (SQLite/Postgres)
- [ ] Painel consumindo a API
- [ ] Calibrar scores e premissas com dados reais
- [ ] Nó de LLM opcional, só para redigir a explicação (as regras continuam no solver)
- [x] Autenticação

## ⚠️ Limitações

- **Os dados são simulados** (gerador com semente fixa). Não há integração com um produto real.
- Os **scores** são heurísticas determinísticas, não um modelo treinado nem validado com dados reais de churn.
- O **impacto financeiro** usa premissas explícitas e arbitrárias (`p_sucesso_expansao = 0,55`, `eficacia_retencao = 0,5`), devolvidas em cada resposta.
- **Planos, preços e custos** são valores de exemplo.
- A **explicação** é montada por template. Nenhum nó chama LLM.
- O armazenamento é **em memória**: reiniciar a API apaga as contas. Sem autenticação.
- O **painel** reproduz as regras em JavaScript e não chama a API.

## 👩‍💻 Autora

**Kallymeire Coelho** · [GitHub](https://github.com/kallymeire)

## 📄 Licença

MIT. Veja [LICENSE](LICENSE).
