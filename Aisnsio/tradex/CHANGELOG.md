# Changelog

## 2026-08-05
- **MT5 bridge** — queue an AI trade plan and place it on your own MetaTrader 5
  terminal. TradeX never holds your broker login; the Expert Advisor runs on your
  machine. Refuses any trade without a stop, or with the stop on the wrong side.
- **Verify command** (`./verify.sh`) — the check this repo never had.
- Market data now actually refreshes. Prices were nine months of nothing: the
  fetch silently parsed zero rows, timestamps were discarded, and the cache never
  expired. EURUSD was 66 pips from the market; every level was wrong.
- A "neutral" analysis now draws its levels instead of a blank panel.
- Instagram ingest fixed — a nine-month-old yt-dlp pin, not a Meta block.
- Strategy Hub: a subscription no longer reveals the source. Buying it does.
- TradingView chart image now renders immediately, and daily/weekly charts work.
- Builds survive a busy AI provider — transient overloads are retried instead of
  losing minutes of work, and provider errors now say what happened in a sentence.
- `scripts/smoke.py` — walks every page as a real user and proves the product works.
- **Live Trades** — every signal marked against real prices that arrived after it
  was published, in R. Paper results kept separate from what MT5 actually did.
- Exports no longer ship truncated. Incomplete MQL5/NinjaScript is detected,
  completed in a second pass, and if it still cannot compile the build fails and
  is not charged.
- Bars carry real timestamps everywhere and the caches expire, so results settle.
