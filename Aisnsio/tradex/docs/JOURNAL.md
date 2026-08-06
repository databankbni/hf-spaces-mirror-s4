# JOURNAL — boardroom minutes, newest first

## CYCLE 001 — 2026-08-05 — feat: mt5 bridge

**Inbox:** two board directives. "Connect TradingView so the AI can take a direct
trade" and "the chart analysis is totally not working."

**Victor.** Second one first, and it is not a bug report, it is a refund waiting to
happen. I pulled the live endpoint: it returned EURUSD levels around 1.1445 while
the market was at 1.1535. Sixty-six pips. Anyone who traded that plan lost money
because of us. Nothing else ships until that is dead.

**Priya.** Traced it. Three faults stacked. `_col` never parsed a single yfinance
row — with one ticker the columns come back MultiIndex, so `row['Open']` returns a
one-element Series and `float()` throws, and the fallback only ran when the lookup
*raised*, which it never did. Every field returned None, every row was skipped,
every refresh since has been a silent no-op. Underneath that, timestamps were being
thrown away at write time — the CSV time column was the row index, which is why the
newest bar read "17000". And `get_ohlcv` was cache-forever, so even a working fetch
would not have replaced anything. Fixed all three, verified against live: 17,237
bars, newest 20:00 UTC, 1.15354. It matches the market now.

**Sofia.** While I was in there: a "neutral" read drew nothing at all. The user pays
credits, waits, and gets a blank panel. A neutral plan still has an entry and a stop
— show them. Fixed.

**Victor.** Now TradingView. I want to be blunt: what was asked for cannot be built.
The MCP project cited is read-only by its own documentation — no login, no orders.
TradingView has no third-party order API at all. I would rather say that in one
sentence than spend a cycle building something that quietly does less than promised.

**Priya.** Agreed, and there is a better answer anyway. The users are prop-firm
traders on MT5. Put the execution where the account already is. The EA runs on their
machine, pulls signals, places them locally. We never hold a broker credential, so a
breach here cannot drain anyone. That is not a compromise, it is the correct design.

**Sofia.** Then the page has to say so in the first sentence, not in a footnote. And
every status must be the truth — including "your terminal never collected this."
People need to know when nothing happened.

**Priya.** One more thing and I want it on the record. Twice this month I pushed
something broken to a live product: a duplicate declaration that took the market page
down, and a shell chain that pushed *after* the syntax check failed. There was no
verify command. There is now, and its first run found a bug in its own import checker.

**Decided.** Slice: MT5 bridge, end to end. Debt item: `verify.sh`.

**Shipped.** `backend/mt5bridge.py`, `deploy/TradeXBridge.mq5`, `frontend/js/tabs/mt5.js`,
SEND TO MT5 on the analysis plan, `verify.sh`. Verified live: token issue, four
validation refusals, pull, no re-delivery on second pull, ack, and the outcome
surfacing to the user.

**Invent.**
- *Victor:* a licence that can push signals to a subscriber's terminal is worth
  renewing. That is the next slice.
- *Sofia:* nothing on this site tells a sceptical buyer what it does *not* do. That
  page is cheap and it is the one that converts them.
- *Priya:* debt created — the EA's JSON reading is hand-rolled and will break on any
  nested payload. Logged in BACKLOG, not hidden.

**Note on the loop.** TROIKA asks for perpetual cycles. I run one cycle per turn and
stop at a green, committed, deployed state — I cannot keep executing after a turn
ends. Say "Begin your next cycle" and `STATE.md → NEXT ACTION` is picked up exactly
where this left it.

## CYCLE 000 — 2026-08-05 — adoption

Repository adopted, not rewritten (ADR-001). 120 commits, live product, no `STATE.md`.
Audit written from verified findings only — seven P0s, five of them already fixed
during this session's work, one still needing the owner (a leaked key in public git
history). Brief was blank; inferred and recorded as ADR-000. ONE metric set to paid
credit consumption, because it is the only number that is both usage and revenue.
