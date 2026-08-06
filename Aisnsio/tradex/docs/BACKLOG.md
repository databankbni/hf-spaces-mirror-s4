# BACKLOG — scored (impact × journey ÷ effort)

| Item | Impact | Journey | Effort | Score | Note |
|---|---|---|---|---|---|
| Hub strategies publish signals to MT5 | 5 | 5 | 2 | 12.5 | Makes a licence worth renewing; bridge already exists |
| Crypto tx-hash verifier | 5 | 4 | 2 | 10.0 | Requested, never built; unblocks revenue |
| "What this does / does not do" page | 3 | 5 | 1 | 15.0 | Cheapest trust win; the sceptic converts here |
| SEO foundation (meta, OG, sitemap) | 4 | 3 | 1 | 12.0 | No organic surface exists at all |
| Privacy + terms pages | 3 | 4 | 1 | 12.0 | Legally needed — phone numbers and payments collected |
| Accessibility pass | 3 | 4 | 2 | 6.0 | Never audited; WCAG AA is the stated floor |
| chart-img plan upgrade or client overlay | 3 | 3 | 2 | 4.5 | TP2/TP3 dropped from every rendered chart |
| Behavioural tests for credits and paywall | 4 | 3 | 3 | 4.0 | Two paywall bugs shipped this month |
| Backtest the AI plan before showing it | 4 | 4 | 4 | 4.0 | Would let the plan state a real historical edge |
| Auto-refresh market data on a schedule | 3 | 3 | 2 | 4.5 | Now expires correctly, but only refills on demand |
| Instagram ingest reliability | 2 | 2 | 3 | 1.3 | Works from residential, variable from the container |

## Debt (Priya's ledger — logged, not hidden)
- `verify.sh` checks syntax and import resolution, not behaviour. No test suite exists.
- `market.js` and `admin.js` are long and hand-rolled; both were edited by loose
  string replacement earlier this month and both broke as a result.
- The MT5 EA's JSON reading is hand-rolled. It is fine for our own flat payload and
  will break on any nesting — that constraint is not enforced anywhere but this note.
- No CI. `verify.sh` only runs when someone remembers to run it.
