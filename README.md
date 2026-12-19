# A Gazeta do Câmbio — API de Cotações e Câmbio

API de cotações que fiz em **Python + FastAPI**, com front de demonstração em
identidade de **jornal financeiro / mesa de câmbio** (papel jornal, serifada,
verde-dinheiro, manchete de gazeta).

> ⚠️ **Dados demonstrativos:** as cotações são um **mock local determinístico**
> (semente fixa por moeda+dia), geradas na própria máquina. **Não são valores
> reais de mercado.** Toda resposta da API carrega
> `fonte: "mock-local-demonstrativo"` e um `aviso`, e o front mostra uma faixa
> vermelha de "edição demonstrativa". Pra ligar numa API real depois, basta trocar
> a geração em `app/cambio.py` mantendo os contratos.

## Como rodar

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows (no Linux: source .venv/bin/activate)
pip install -r requirements.txt
uvicorn app.main:app --port 4102
# abre http://localhost:4102  (Swagger em /docs)
python -m pytest -q           # 84 testes
```

## Funcionalidades

- **Quadro de cotações**: 11 moedas contra o real (USD, EUR, GBP, CHF, CAD, AUD,
  JPY, CNY, ARS, MXN, BTC), com compra/venda (spread de 0,8%), variação do dia e
  de 30 dias, mínima/máxima.
- **Conversor** entre quaisquer duas moedas (cross rate via BRL), com formatação
  pt-BR.
- **Histórico** de 2 a 365 dias por moeda, com gráfico no front.
- **Ranking** de valorização por período (7/30/90 dias) e **resumo do pregão**.
- Série histórica estável entre chamadas e reinícios (determinística, sem banco).

## API

| Rota | O que faz |
|---|---|
| `GET /api/moedas` | Lista de moedas |
| `GET /api/cotacoes` | Quadro geral contra o BRL |
| `GET /api/cotacao/{codigo}` | Cotação de uma moeda |
| `GET /api/converter?de=USD&para=BRL&valor=100` | Conversão |
| `GET /api/historico/{codigo}?dias=90` | Série histórica |
| `GET /api/ranking?dias=30` | Ranking de variação |
| `GET /api/resumo` | Resumo do dia |
| `GET /api/health` | Saúde do serviço |

Moeda desconhecida → 404; parâmetros inválidos → 422 (validação do
FastAPI/Pydantic).

## Estrutura

```
app/cambio.py   núcleo: moedas, série mock, conversão, ranking (testável sem HTTP)
app/main.py     rotas FastAPI
app/static/     front (HTML/CSS/JS puro, gráfico em canvas)
tests/          84 testes pytest (núcleo + API)
```

## Decisão de persistência: nenhuma necessária

Uso público, sem conta. **Não há `localStorage` nem banco**: a série histórica é
determinística (semente por moeda+dia), então qualquer instância regenera os
mesmos valores sem guardar nada. Banco/Blob só adicionaria custo e estado pra
sincronizar, sem ganhar nada. Se um dia ligar numa API de câmbio real, com
cache/histórico próprio, aí sim entra persistência no servidor.

## Limitações honestas

- As cotações **não são reais** — é demonstração de desenho de API, não fonte pra
  decisão financeira.
- Sem cache/autenticação/limite de requisições (demonstração local).
- Um dia de "pregão" por dia corrido, sem calendário de feriados/fins de semana.

## Deploy na Vercel (serverless)

A Vercel detecta o preset **FastAPI** pelo `requirements.txt` e usa `app/main.py`
(o `app` ASGI) como Vercel Function — sem uvicorn e sem código específico de
plataforma. O `vercel.json` fixa o framework, limita a função a 30s e exclui
`tests/` do bundle. Os arquivos de `app/static/` (montados via `StaticFiles`) são
promovidos pra CDN no build. Como o mock é determinístico e sem estado,
serverless não muda nenhum comportamento. Deploy: `vercel --prod` na raiz.
