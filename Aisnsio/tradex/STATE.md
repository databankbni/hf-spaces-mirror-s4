# STATE — the resurrection document

Rewritten every cycle. If you have no memory, read this file and `docs/JOURNAL.md`.

## What this is
TradeX — an AI trading-strategy platform. FastAPI + Docker on a Hugging Face Space.
Live: https://aisnsio-tradex.hf.space · Space: `Aisnsio/tradex` (public repo)

## How to run and deploy
```
./verify.sh                          # code parses — MUST be green before any commit
python3 scripts/smoke.py             # the product actually works, against the live site
python3 scripts/smoke.py --deep \
    --admin-pass '...'               # + a real build (spends credits) + the admin plane
git push origin main                 # this IS the deploy — the Space rebuilds (~2-4 min)
```
Last full sweep: **56 checks, 55 passed, 0 failed, 1 warning** (empty library).
Wait for `RUNNING` before testing:
```
~/.hfcli/bin/python -c "from huggingface_hub import HfApi; \
  print(HfApi().space_info('Aisnsio/tradex').runtime.stage)"
```
**Rollback:** `git revert <sha> && git push origin main`. There is no build artifact
to roll back — the Space always serves `main`.

## Layout
- `backend/` — `main.py` wires every router. `builder.py` (strategy generation +
  video ingest), `analysis.py` (AI market analysis), `hub.py` (strategy library),
  `mt5bridge.py` (execution), `admin.py` (control plane, pricing, netcheck),
  `auth.py`, `credits.py`, `history.py`, `propfirm.py`, `db.py` (SQLite, `/data`).
- `backend/engine_core/` — market data. `datasource.py` fetches and caches OHLCV.
- `frontend/` — vanilla-JS SPA, no build step. Tabs registered in `js/app.js`,
  loaded by `<script>` in `index.html`. Add both when adding a tab.
- `deploy/` — `TradeXBridge.mq5` (the EA), Cloudflare Worker, domain notes.

## Current focus
Cycles 001-003: MT5 bridge, the Quant X retheme with a real dashboard, and a
functional sweep of the whole product.

Verified working end to end against the live site: signup and login, credits,
the builder (9.4-12.7 KB of Pine v6 with entries, exits, TP/SL and alerts, ~160s,
4 credits), AI market analysis on fresh bars, build history, the MT5 bridge
including its refusals, the paywall, and all ten admin endpoints.

## Blocked on the owner
1. **The strategy library is empty.** The Hub works — subscribe, purchase, licence,
   TradingView queue, paywall all verified — but there is nothing published, so a
   customer has nothing to buy. This is product content and it is the owner's to
   write: ADMIN -> STRATEGY HUB -> PUBLISH A STRATEGY. Set CREDITS/MONTH and
   CREDITS TO BUY THE CODE (0 = source not for sale).
2. **Rotate the leaked credentials.** `ANTHROPIC_API_KEY` is in public git history;
   also the HF write token, Webshare proxy password, Instagram cookies, admin password.
3. Deploy the Cloudflare Worker if the custom domain is still wanted.

*(Anthropic balance was topped up — every AI feature now passes.)*

## Security — needs the owner NOW
A live Roboforex ECN account number and password were pasted into a chat session
on 2026-08-05. **Change that broker password**, and note it was the same string as
the admin password, so change that too and stop reusing it.

The bridge is designed so this is never needed: the EA logs into MetaTrader on the
trader's own machine and the server only ever publishes signals. TradeX must never
hold broker credentials — if a feature seems to need them, the design is wrong.

## NEXT ACTION
Hub strategies publish signals to a subscriber's MT5 terminal.

Blocked in practice until the library has at least one published strategy (above),
so if that is still empty, do the trust surface instead: a privacy page, terms, and
an honest "what this does and does not do" page. Both are scored in BACKLOG.

Concretely: add `signal_source` to a hub strategy so the admin can attach an
instrument and timeframe to it; on a schedule or on demand, run the existing
`analysis.plan` for that instrument and fan the resulting plan out to every active
licensee via `mt5bridge.queue_signal`. The validation and delivery path already
exists and is tested — this is wiring, not new machinery.

Why this next: a subscription currently buys TradingView access that a human still
has to grant by hand. A licence that puts trades on the subscriber's terminal is
worth renewing, which is the ONE metric.

Do not start this before `./verify.sh` is green.
