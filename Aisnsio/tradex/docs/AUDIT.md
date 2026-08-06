# AUDIT — adoption findings

Only verified findings are listed. Each was reproduced against the live Space or
the code, not inferred. Status is burned down as cycles close them.

## P0 — costs money, loses trust, or is a security hole

| # | Finding | Evidence | Status |
|---|---|---|---|
| P0-1 | Market data never refreshed. `_col` never parsed a single yfinance row (MultiIndex columns yield a one-element Series; the fallback only ran when `row[field]` *raised*, which it never did), so every fetch silently produced nothing. | Deployed cache had EURUSD at 1.14456 while the market was at 1.1535 — 66 pips. Every entry/stop/target was wrong. | **FIXED** 45220f5 |
| P0-2 | Bar timestamps destroyed at write time — the CSV time column was the row index. Nothing could report data age or align a level to a chart. | `newest_bar: "17000"` | **FIXED** 45220f5 |
| P0-3 | `get_ohlcv` was cache-forever: once a file existed it was never refetched. | code read | **FIXED** 45220f5 |
| P0-4 | Strategy Hub gave the source to any active subscriber. One month's credits bought the strategy outright; nothing would ever renew. | UI said "Subscribed. The code is unlocked below." | **FIXED** b99b7ab |
| P0-5 | `.env` with a live `ANTHROPIC_API_KEY` was publicly readable, and remains in git history. | raw URL returned 200 | Removed from repo; **key still needs rotating** — history is public |
| P0-6 | Video ingest broken by a nine-month-old `yt-dlp` pin. Reported as a Meta block; it was our own staleness. | 2025.10.14 fails the same reel that 2026.7.4 downloads | **FIXED** 37f71e4 |
| P0-7 | `curl_cffi>=0.7` resolved to 0.16, which yt-dlp cannot drive — every `--impersonate` target silently unavailable. | `--list-impersonate-targets` all "(unavailable)" | **FIXED** 51dfc4f |

## P1 — degrades the product

| # | Finding | Status |
|---|---|---|
| P1-1 | Anthropic balance empty → every AI feature fails. Build, analysis, prop-firm lookup all return errors the user pays attention to. | **Owner action** — needs a top-up |
| P1-2 | A `neutral` analysis drew no levels, so the panel went blank exactly when the user had just paid. | **FIXED** 45220f5 |
| P1-3 | No test suite and no verify command. Two broken pushes this week (a duplicate declaration took the market page down; a `;` chain pushed after a failed syntax check). | **FIXED this cycle** — `verify.sh` |
| P1-4 | chart-img capped at 3 drawings on the current plan, so TP2/TP3 are dropped from every rendered chart. | Open — needs a plan upgrade or client-side overlay |
| P1-5 | Instagram ingest works from a residential IP but is unreliable from the container; results vary run to run. | Partly fixed; honest messaging in place |

## P2 — worth doing, not urgent

- No sitemap, robots.txt, canonical URLs, Open Graph tags or JSON-LD. The marketing
  surface is invisible to search.
- No privacy page, though accounts, phone numbers and payment data are collected.
- No accessibility pass has ever been run: focus states, contrast and keyboard
  navigation are unverified across the SPA.
- `frontend/js/tabs/` files are large and hand-rolled; `market.js` and `admin.js`
  are the worst offenders.
- Credentials pasted into chat still need rotating: HF write token, Webshare proxy
  password, Instagram session cookies, and the admin password.
