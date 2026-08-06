# TradeX Desktop

The full TradeX app, running **on your own machine** — so it connects your
**MetaTrader 5** broker, pulls *your* pairs' real data, breeds & backtests
strategies on them, runs Monte Carlo, and exports the winners as `.mq5` Expert
Advisors straight into your MT5. YouTube/Instagram links also work here (you're
on a residential IP, so no proxy needed).

In desktop mode there's **no login and no credits** — it's your machine, your
Anthropic key, unlimited.

## Requirements
- **Python 3.11+** ([python.org](https://www.python.org/downloads/) — on Windows, tick "Add Python to PATH")
- **MetaTrader 5** installed and logged into a **live or prop** account (not the MetaQuotes demo) — only needed for the BROKER tab
- An **Anthropic API key** ([console.anthropic.com](https://console.anthropic.com/))

## Run it

**Windows:** double-click **`run.bat`**.
**macOS / Linux:** `./run.sh` in a terminal.

First run creates a `.env` file — open it, paste your key after
`ANTHROPIC_API_KEY=`, then launch again. Your browser opens at
**http://localhost:7860**.

## Connect your broker (BROKER tab)
1. Open MetaTrader 5 and log into your account.
2. In TradeX, open the **BROKER** tab → **Connect**.
3. Pick your symbols + timeframes → **Pull my broker data** (writes real candles the engine trains on).
4. Run a campaign (CONTROL/CAMPAIGN), then **Export winning EA to MT5** — the `.mq5` lands in your MT5 `Experts` folder. Compile it in MetaEditor and test it in MT5's Strategy Tester.

## Notes & honesty
- **MT5 is Windows-only.** On macOS/Linux the BROKER tab shows "unavailable"; everything else works.
- The engine **manufactures and backtests** strategies — it does **not** place live trades. Prove any EA in MT5's Strategy Tester and forward-test on demo before risking capital. Backtests are not a promise of live results. Not financial advice.
- Want a single `.exe`? Advanced: install `pyinstaller` on Windows and bundle
  `backend/main.py` with `--add-data` for `frontend/` and `backend/engine_core/data/`.
  The `run.bat` path above is the supported, no-build way to run it.
