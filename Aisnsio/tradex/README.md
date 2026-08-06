---
title: TradeX
emoji: 🧬
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
short_description: AI strategy builder + genetic engine, one dashboard
---

# Algory · Blue Command Deck

A full recreation of the Algory strategy-breeding dashboard in an electric
**blue / cyan neon** theme, with a Python (FastAPI) backend driven by a
**real strategy-factory engine** (`backend/engine_core/`). The dashboard is
no longer wired to mock data — it runs on a live genetic algorithm that
breeds, backtests, validates and vaults trading strategies.

> Full engine details: see **`backend/engine_core/ENGINE.md`**.

All 10 tabs: **DECK · CAMPAIGN · CONTROL · VAULT · PORTFOLIOS · MAP ·
INSIGHTS · DIAG · GUIDE · FX FULL**, live run controls in the header, a
WebSocket engine feed, animated neural core, canvas charts, and a live trade
tape — no frontend build step, no external JS libraries.

## Run it

```bash
pip install -r requirements.txt
python backend/main.py                 # or:
uvicorn backend.main:app --port 8777 --reload
```

Then open **http://localhost:8777**.

## Architecture

```
frontend/            static UI (vanilla JS, one file per tab)
  index.html
  css/style.css      the blue neon theme (edit palette vars at the top)
  js/
    api.js           fetch client + DOM helpers
    charts.js        canvas line / area / neural-core renderers
    app.js           nav, run controls, live-feed socket, footer
    tabs/*.js        one module per tab

backend/
  main.py            FastAPI routes + WebSocket feed  (never changes)
  engine.py          >>> THE SEAM <<<  swap MockEngine -> your engine
  mockdata.py        fabricated-but-consistent data (delete when live)
```

## The engine  (the important part)

The dashboard talks to an `EngineAdapter` (see `backend/engine.py`). It now
ships wired to **`LiveEngine`** (`backend/engine_core/live_engine.py`) — a
real implementation of the QX/Algory pipeline:

```
SEED ─▶ FORGE ─▶ VALIDATE ─▶ VAULT ─▶ PORTFOLIO ─▶ DEPLOY
       (GA)     (WF·DSR·PBO)         (decorrelate)  (→ MQL5)
```

On boot it auto-launches a background **campaign** that walks every
active-symbol × timeframe, breeds a population of strategy genomes with a
genetic algorithm, backtests each on real OHLC data, pushes the winners
through walk-forward + Deflated-Sharpe + Probability-of-Backtest-Overfitting
checks, and writes only the passers to a persistent vault. Everything the UI
shows — returns, drawdowns, Sharpe, robustness, the neural map, portfolios —
is **computed**, not fabricated.

Run it headless (no browser):

```bash
cd backend
python -m engine_core.cli run --seconds 45     # breed, then print the vault
python -m engine_core.cli export --top 5        # compile top strategies to .mq5
python -m engine_core.selftest                  # sanity-check the pipeline
```

Force the old demo data with `ALGORY_ENGINE=mock python backend/main.py`.
Feed real prices by dropping `SYMBOL_TF.csv` files into
`backend/engine_core/data/` (see `market.py`). Full architecture is in
**`backend/engine_core/ENGINE.md`**.

### Endpoints (all under `/api`)

| route | feeds |
|-------|-------|
| `GET /run-state` | header, footer, DIAG |
| `POST /command/{LAUNCH\|STOP\|PAUSE\|SKIP\|REPEAT\|QUEUE}` | run controls |
| `GET /deck` | DECK tab |
| `GET /campaign` | CAMPAIGN tab |
| `GET /control` · `POST /control` | CONTROL tab (read / save config) |
| `GET /vault` | VAULT table |
| `GET /portfolios` · `GET /portfolios/{id}` | PORTFOLIOS tab |
| `GET /map` | neural MAP |
| `GET /insights` | INSIGHTS tab |
| `GET /diag` | DIAG tab |
| `GET /trade-tape` | live tape |
| `WS  /ws/feed` | streaming engine log + state heartbeat |

## Re-theming

All colours are CSS variables at the top of `frontend/css/style.css`
(`--blue`, `--cyan`, `--violet`, …). Change those to re-skin the whole app.
