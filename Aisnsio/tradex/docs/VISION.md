# VISION — TradeX

## What it is
An AI trading-strategy platform. Traders describe a strategy, or paste a YouTube
link, and get working Pine / MQL5 / NinjaScript code. Alongside that: a strategy
library they can subscribe to or buy, AI market analysis with entry/stop/targets,
and a prop-firm consistency tracker.

Live: https://aisnsio-tradex.hf.space (FastAPI + Docker on a Hugging Face Space)
Owner: 株式会社フリーボーン (ai-sns.io) — solo founder, Fukuoka.

## The ONE metric
**Paid credit consumption** — credits spent on builds, analyses and hub licences.
Everything else (signups, page views, sessions) is upstream of it and only matters
insofar as it converts into credits actually burned by people who paid for them.

Chosen because it is the only number that is simultaneously usage AND revenue:
credits are pre-purchased, so consumption proves the product delivered something
worth returning for. Signups without consumption is the failure mode this product
is most prone to.

## Visitor archetypes
1. **The retail trader with a screenshot** — saw a strategy in a YouTube video,
   cannot code, wants it as a Pine script tonight. Arrives on mobile. Their errand
   ends when they can paste working code into TradingView.
2. **The funded-account trader** — on a prop firm evaluation, needs to not blow it.
   Their errand is the consistency tracker and payout maths, and they return daily.
3. **The sceptical buyer** — has been sold AI slop before. Wants to see the code
   quality and the real numbers before spending. Their errand ends when they either
   trust it or leave; nothing converts them except honesty.

## Non-negotiables specific to this product
- Never present generated or stale prices as live market data. A trade plan drawn
  from prices the market has left is worse than no plan — it loses the user money.
- Never promise execution the platform cannot perform.
- Credits are money. A build that fails to fetch its source is never charged.
