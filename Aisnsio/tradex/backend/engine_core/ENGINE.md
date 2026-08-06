# engine_core — the QX / Algory strategy-factory engine

This is the real engine that drives the dashboard. It implements the QX
pipeline end to end and is **capable of launching** on its own (web server or
headless CLI). Nothing in it fabricates metrics: every number the UI shows is
computed from a backtest and a validation pass.

```
SEED ─▶ FORGE ─▶ VALIDATE ─▶ VAULT ─▶ PORTFOLIO ─▶ DEPLOY
seeds   genetic   walk-fwd    survivors  decorrelated  compile
        breeding  DSR · PBO   only       specialists   to MQL5
```

## The pipeline, module by module

| stage | module | what it does |
|-------|--------|--------------|
| data | `market.py` | OHLC provider. Deterministic **regime-switching synthetic** price model (trending / ranging / volatile regimes, intraday seasonality, fat tails) per symbol, or real CSV from `data/`. |
| indicators | `indicators.py` | Vectorised RSI, MACD, ATR, EMA/SMA, stochastic, CCI, momentum, breakout highs/lows, and candlestick patterns. |
| DNA | `strategy.py` | The **genome**: which entry signals must agree, direction, exec style, stop (in ATR), reward:risk, filters, HTF bias, session, management. Plus the signal library and `mutate` / `crossover`. |
| FORGE | `ga.py` | Genetic algorithm. Population → real backtest fitness → tournament select → crossover + mutation + elitism + immigrants, over N generations, under two **tribes** (CONSISTENCY vs RETURN). |
| backtest | `backtest.py` | Event-driven simulator: entries on the next bar, ATR stops, RR targets, spread/slippage/commission costs, session + Friday-close logic → return, DD, win %, Sharpe, profit factor, equity curve, IS/OOS split. |
| VALIDATE | `validation.py` | Walk-forward consistency, **Deflated Sharpe Ratio** (Bailey & López de Prado, deflated for the number of trials + non-normal returns), and a CSCV **Probability of Backtest Overfitting**. Emits a PASS/FAIL stamp. |
| VAULT | `vault.py` | Persistent JSON store (`data/vault.json`) of survivors that passed. Dedup, filtering, summary stats. |
| PORTFOLIO | `portfolio.py` | Builds decorrelated baskets (greedy low-correlation of trade returns), combined equity, and a multi-dimensional diversity grade. |
| orchestration | `campaign.py` | Background-thread campaign runner: state machine (RUNNING/PAUSED/STOPPED/DONE), task list over symbol×TF, live log ring buffer, streamed artefacts, commands. |
| DEPLOY | `mt5export.py` | Compiles a vaulted genome to an MQL5 Expert-Advisor (`data/experts/*.mq5`). The **only** broker-facing step — it emits code, never trades. |
| adapter | `live_engine.py` | `LiveEngine` maps all of the above to the exact dashboard shapes and JSON-sanitises every response. |
| headless | `cli.py`, `selftest.py` | Run / vault / export / clear without a browser; pipeline sanity checks. |

## Launch surfaces

* **Web** — `python backend/main.py` → dashboard + API on `:8777`, engine
  auto-starts a campaign.
* **Headless** — `python -m engine_core.cli run --seconds 60`.
* **Embed** — `from engine_core.live_engine import LiveEngine; e = LiveEngine()`.

## Tuning knobs (persisted to `data/dashboard_settings.json`)

`power` (population size), `max_gen`, `history_depth` (bar count), `risk`,
`spread_mult`, `slippage`, `friday_close`, `active_symbols`, `timeframes`.
Change them in the CONTROL tab or the JSON file.

## Going live with real data / real broker

1. Drop broker history as `data/EURUSD_H1.csv` (`time,open,high,low,close[,volume]`);
   `market.get_bars` picks it up automatically.
2. Run campaigns; inspect the vault + portfolios.
3. `python -m engine_core.cli export --top N` to generate EAs.
4. Compile in MetaEditor, **prove parity in the MT5 Strategy Tester**,
   forward-test on demo, then enable at a chosen heat. The engine manufactures
   bots; it does not place trades.
