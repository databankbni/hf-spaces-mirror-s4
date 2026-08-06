# 300 FEATURES — scored backlog

Generated 2026-08-05. Score = impact x journey / effort (see docs/BACKLOG.md).
Impact = does it move paid credit consumption. Journey = does it close or deepen
the core journey. Effort = 1 trivial, 5 a project.

**This list is not the constraint.** Nothing here matters more than the items in
docs/ROADMAP.md 'Now'. A backlog is a menu, not a plan — work it top-down by
score, one vertical slice at a time, and re-score after every ten cycles.

Total: **300 items** across 20 areas.

## Top 25 by score

| # | Feature | Area | I | J | E | Score |
|---|---|---|---|---|---|---|
| 1 | Real Stripe keys wired and tested end to end | Revenue & billing | 5 | 5 | 1 | **25.0** |
| 2 | Risk disclosure on every page that shows a trade level | Trust, legal & compliance | 5 | 5 | 1 | **25.0** |
| 3 | Privacy policy page (phone numbers and payments are collected) | Trust, legal & compliance | 4 | 5 | 1 | **20.0** |
| 4 | Terms of service | Trust, legal & compliance | 4 | 5 | 1 | **20.0** |
| 5 | 'What this does and does not do' page | Trust, legal & compliance | 4 | 5 | 1 | **20.0** |
| 6 | Past-performance disclaimer on every backtest and paper result | Trust, legal & compliance | 5 | 4 | 1 | **20.0** |
| 7 | 特定商取引法 (tokushoho) page for the JP market | Trust, legal & compliance | 4 | 4 | 1 | **16.0** |
| 8 | Sample strategy preloaded so an empty account is not empty | Onboarding & activation | 4 | 4 | 1 | **16.0** |
| 9 | Risk-per-trade sizing baked into every export | Strategy builder | 5 | 5 | 2 | **12.5** |
| 10 | Equity curve on the Live Trades page | Results & analytics | 5 | 5 | 2 | **12.5** |
| 11 | Seed the library — it is empty and nothing can be bought | Strategy hub & marketplace | 5 | 5 | 2 | **12.5** |
| 12 | Annual plans at a discount | Revenue & billing | 4 | 3 | 1 | **12.0** |
| 13 | Usage alerts at 80% and 100% of a plan's credits | Revenue & billing | 4 | 3 | 1 | **12.0** |
| 14 | Security page: how credentials are handled, why we hold no broker login | Trust, legal & compliance | 4 | 3 | 1 | **12.0** |
| 15 | Warn when a strategy has fewer than N trades to judge it on | Strategy builder | 4 | 3 | 1 | **12.0** |
| 16 | Titles, meta and Open Graph on every page | Growth, SEO & content | 4 | 3 | 1 | **12.0** |
| 17 | Alert when a plan invalidates | Market analysis | 5 | 4 | 2 | **10.0** |
| 18 | Bridge health monitor: warn when a terminal stops calling in | Execution & bridge | 5 | 4 | 2 | **10.0** |
| 19 | Kill switch — halt all bridges instantly | Execution & bridge | 5 | 4 | 2 | **10.0** |
| 20 | Symbol mapping UI per broker (suffixes, contract names) | Execution & bridge | 5 | 4 | 2 | **10.0** |
| 21 | Drawdown chart and max drawdown | Results & analytics | 5 | 4 | 2 | **10.0** |
| 22 | Real MT5 account P&L alongside the paper record | Results & analytics | 5 | 4 | 2 | **10.0** |
| 23 | Daily loss-limit countdown widget | Prop-firm & journal | 5 | 4 | 2 | **10.0** |
| 24 | Free preview: stats and equity curve without the source | Strategy hub & marketplace | 5 | 4 | 2 | **10.0** |
| 25 | Alert when a bridge disconnects | Notifications & retention | 5 | 4 | 2 | **10.0** |

## Revenue & billing

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Real Stripe keys wired and tested end to end | 5 | 5 | 1 | 25.0 |
| Annual plans at a discount | 4 | 3 | 1 | 12.0 |
| Usage alerts at 80% and 100% of a plan's credits | 4 | 3 | 1 | 12.0 |
| Failed-payment dunning: retry, email, grace period | 4 | 4 | 2 | 8.0 |
| Free-trial credits with an expiry | 4 | 4 | 2 | 8.0 |
| Crypto tx-hash verifier (submit hash+address, auto-grant on confirm) | 5 | 4 | 3 | 6.67 |
| PayPal checkout | 4 | 3 | 2 | 6.0 |
| Invoices/receipts emailed after every purchase | 4 | 3 | 2 | 6.0 |
| Auto top-up when the balance falls below a threshold | 4 | 3 | 2 | 6.0 |
| Per-user spend cap to prevent bill shock | 3 | 3 | 2 | 4.5 |
| Referral credits — both sides get credits | 4 | 3 | 3 | 4.0 |
| Proration when upgrading a plan mid-month | 3 | 3 | 3 | 3.0 |
| Coupon / promo codes | 3 | 2 | 2 | 3.0 |
| Refund flow an admin can run without SQL | 3 | 2 | 2 | 3.0 |
| VAT / Japanese consumption tax handling | 4 | 2 | 3 | 2.67 |
| Revenue dashboard: MRR, churn, ARPU, LTV | 4 | 2 | 3 | 2.67 |
| Cohort retention by signup month | 3 | 2 | 3 | 2.0 |
| Dispute/chargeback log | 2 | 2 | 2 | 2.0 |
| Gift a credit pack to another user | 2 | 2 | 2 | 2.0 |
| Team/seat billing for prop desks | 3 | 2 | 4 | 1.5 |

## Trust, legal & compliance

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Risk disclosure on every page that shows a trade level | 5 | 5 | 1 | 25.0 |
| Privacy policy page (phone numbers and payments are collected) | 4 | 5 | 1 | 20.0 |
| Terms of service | 4 | 5 | 1 | 20.0 |
| 'What this does and does not do' page | 4 | 5 | 1 | 20.0 |
| Past-performance disclaimer on every backtest and paper result | 5 | 4 | 1 | 20.0 |
| 特定商取引法 (tokushoho) page for the JP market | 4 | 4 | 1 | 16.0 |
| Security page: how credentials are handled, why we hold no broker login | 4 | 3 | 1 | 12.0 |
| Account deletion that actually deletes | 4 | 4 | 2 | 8.0 |
| Cookie/consent handling, honest and non-nagging | 3 | 3 | 2 | 4.5 |
| Data export — give a user everything you hold on them | 3 | 3 | 2 | 4.5 |
| Terms acceptance recorded with version and timestamp | 3 | 3 | 2 | 4.5 |
| Audit log of admin actions | 3 | 2 | 2 | 3.0 |
| Status page with real uptime | 3 | 2 | 2 | 3.0 |
| Age and jurisdiction gate where required | 3 | 2 | 3 | 2.0 |
| Incident/postmortem log | 2 | 1 | 2 | 1.0 |

## Onboarding & activation

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Sample strategy preloaded so an empty account is not empty | 4 | 4 | 1 | 16.0 |
| Welcome email with the one next step | 3 | 3 | 1 | 9.0 |
| Guided first-run: build a strategy in under 3 minutes | 5 | 5 | 3 | 8.33 |
| Password reset (there is currently no flow) | 4 | 4 | 2 | 8.0 |
| Progress checklist: build, backtest, connect, trade | 4 | 4 | 2 | 8.0 |
| 'Why did this fail?' explainer on every error state | 4 | 4 | 2 | 8.0 |
| Tooltips on every jargon term (R, drawdown, consistency) | 3 | 4 | 2 | 6.0 |
| Re-engagement email when an account goes cold with credits unspent | 4 | 3 | 2 | 6.0 |
| Mobile-first pass over every page | 4 | 4 | 3 | 5.33 |
| Japanese UI translation (most customers are JP) | 5 | 4 | 4 | 5.0 |
| Email verification | 3 | 3 | 2 | 4.5 |
| Session restore — return to where you left off | 3 | 3 | 2 | 4.5 |
| Language toggle with per-user persistence | 4 | 3 | 3 | 4.0 |
| Interactive product tour, skippable and never repeated | 3 | 3 | 3 | 3.0 |
| Keyboard shortcuts for power users | 2 | 2 | 2 | 2.0 |

## Strategy builder

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Risk-per-trade sizing baked into every export | 5 | 5 | 2 | 12.5 |
| Warn when a strategy has fewer than N trades to judge it on | 4 | 3 | 1 | 12.0 |
| Show equity curve, drawdown, win rate with the code | 5 | 5 | 3 | 8.33 |
| Strategy templates library to start from | 4 | 4 | 2 | 8.0 |
| Partial-close and break-even rules as options | 4 | 4 | 2 | 8.0 |
| Trailing stop options | 4 | 4 | 2 | 8.0 |
| Prop-firm preset: sizing that respects the firm's rules | 5 | 4 | 3 | 6.67 |
| Strategy health check: does it actually fire on recent data | 5 | 4 | 3 | 6.67 |
| Cost model — spread, commission, slippage — in every backtest | 5 | 4 | 3 | 6.67 |
| Backtest the generated strategy before showing it | 5 | 5 | 4 | 6.25 |
| Session filters (London, NY, Tokyo) as a first-class option | 4 | 3 | 2 | 6.0 |
| Explain-this-line annotations on the generated code | 4 | 4 | 3 | 5.33 |
| One-click compile check against a real Pine/MQL5 linter | 5 | 4 | 4 | 5.0 |
| Side-by-side diff between two versions | 3 | 3 | 2 | 4.5 |
| Monte Carlo on the generated strategy | 4 | 3 | 3 | 4.0 |
| Convert an existing script between platforms | 4 | 3 | 3 | 4.0 |
| Import an existing Pine/MQL5 file and improve it | 4 | 3 | 3 | 4.0 |
| Walk-forward validation with an overfitting warning | 5 | 3 | 4 | 3.75 |
| Parameter optimisation with an overfit guard | 4 | 3 | 4 | 3.0 |
| Multi-timeframe strategy support | 3 | 3 | 3 | 3.0 |
| News-event blackout windows | 3 | 3 | 3 | 3.0 |
| Batch build several ideas at once | 3 | 2 | 2 | 3.0 |
| Build from a PDF or book chapter | 3 | 2 | 3 | 2.0 |
| Portfolio strategies — several instruments in one script | 3 | 2 | 4 | 1.5 |
| Build from a screenshot of a chart | 3 | 2 | 4 | 1.5 |

## Market analysis

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Alert when a plan invalidates | 5 | 4 | 2 | 10.0 |
| More instruments — full FX, indices, commodities, crypto majors | 4 | 4 | 2 | 8.0 |
| Save an analysis and revisit it later | 4 | 4 | 2 | 8.0 |
| Alert when price reaches a plan's entry | 5 | 4 | 3 | 6.67 |
| Compare the plan against what actually happened | 5 | 4 | 3 | 6.67 |
| Live tick price alongside the cached bars | 4 | 4 | 3 | 5.33 |
| Support/resistance auto-detection shown on the chart | 4 | 4 | 3 | 5.33 |
| Analysis accuracy scoreboard over time | 5 | 3 | 3 | 5.0 |
| Session high/low and daily pivots | 3 | 3 | 2 | 4.5 |
| Multi-timeframe confluence view | 4 | 3 | 3 | 4.0 |
| Economic calendar with high-impact events | 4 | 3 | 3 | 4.0 |
| Correlation matrix across open positions | 3 | 3 | 3 | 3.0 |
| Order-block and liquidity mapping for SMC traders | 3 | 3 | 3 | 3.0 |
| Volatility regime detection | 3 | 2 | 3 | 2.0 |
| COT positioning data | 2 | 2 | 3 | 1.33 |

## Execution & bridge

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Bridge health monitor: warn when a terminal stops calling in | 5 | 4 | 2 | 10.0 |
| Kill switch — halt all bridges instantly | 5 | 4 | 2 | 10.0 |
| Symbol mapping UI per broker (suffixes, contract names) | 5 | 4 | 2 | 10.0 |
| Max concurrent positions cap | 4 | 4 | 2 | 8.0 |
| Dry-run mode: bridge logs what it would place | 4 | 4 | 2 | 8.0 |
| Per-account daily loss cap enforced by the bridge | 5 | 4 | 3 | 6.67 |
| Close a live position from the dashboard | 4 | 4 | 3 | 5.33 |
| Scheduled trading windows per bridge | 3 | 3 | 2 | 4.5 |
| Modify stop/target on a live position | 4 | 3 | 3 | 4.0 |
| Bridge for TradingView webhook alerts | 4 | 3 | 3 | 4.0 |
| Order fill quality report — slippage vs the plan | 4 | 3 | 3 | 4.0 |
| Binance/Bybit spot and futures bridge | 4 | 3 | 4 | 3.0 |
| Trade copier across several terminals | 3 | 2 | 3 | 2.0 |
| cTrader bridge client | 3 | 2 | 4 | 1.5 |
| Interactive Brokers bridge | 3 | 2 | 5 | 1.2 |

## Results & analytics

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Equity curve on the Live Trades page | 5 | 5 | 2 | 12.5 |
| Drawdown chart and max drawdown | 5 | 4 | 2 | 10.0 |
| Real MT5 account P&L alongside the paper record | 5 | 4 | 2 | 10.0 |
| Export results to CSV | 3 | 3 | 1 | 9.0 |
| Streak analysis — longest win and loss runs | 3 | 3 | 1 | 9.0 |
| Expectancy and Sharpe on the paper record | 4 | 3 | 2 | 6.0 |
| R-multiple distribution histogram | 4 | 3 | 2 | 6.0 |
| Risk-of-ruin calculator from the real record | 4 | 3 | 2 | 6.0 |
| Tag trades and filter results by tag | 3 | 3 | 2 | 4.5 |
| Monthly performance report emailed | 3 | 3 | 2 | 4.5 |
| Time-of-day heatmap | 3 | 3 | 2 | 4.5 |
| Performance by instrument, session, day of week | 4 | 3 | 3 | 4.0 |
| Compare two strategies head to head | 4 | 3 | 3 | 4.0 |
| Benchmark against buy-and-hold | 3 | 2 | 2 | 3.0 |
| Public shareable results page, opt-in | 3 | 2 | 3 | 2.0 |

## Prop-firm & journal

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Daily loss-limit countdown widget | 5 | 4 | 2 | 10.0 |
| Auto-import trades from MT5 into the journal | 5 | 5 | 3 | 8.33 |
| Payout projection with a target date | 4 | 4 | 2 | 8.0 |
| Consistency simulator: what does tomorrow need to look like | 4 | 4 | 2 | 8.0 |
| Support several funded accounts at once | 5 | 4 | 3 | 6.67 |
| Rule-breach detector with an immediate warning | 5 | 4 | 3 | 6.67 |
| Trailing drawdown tracker | 5 | 4 | 3 | 6.67 |
| Screenshot attachment per trade | 3 | 4 | 2 | 6.0 |
| Import a broker statement (CSV/HTML) | 4 | 4 | 3 | 5.33 |
| Emotional/behavioural tagging | 3 | 3 | 2 | 4.5 |
| Compare this month against last | 3 | 3 | 2 | 4.5 |
| Multi-firm rule library kept current | 4 | 3 | 3 | 4.0 |
| Weekly review prompt with AI coaching | 4 | 3 | 3 | 4.0 |
| Multi-currency account support | 3 | 3 | 3 | 3.0 |
| Calendar export to iCal | 2 | 2 | 2 | 2.0 |

## Strategy hub & marketplace

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Seed the library — it is empty and nothing can be bought | 5 | 5 | 2 | 12.5 |
| Free preview: stats and equity curve without the source | 5 | 4 | 2 | 10.0 |
| Verified performance badge backed by the paper record | 5 | 4 | 3 | 6.67 |
| Search the library | 4 | 3 | 2 | 6.0 |
| Category and tag browsing | 3 | 3 | 2 | 4.5 |
| Version history and changelog per strategy | 3 | 3 | 2 | 4.5 |
| Notify licensees when a strategy updates | 3 | 3 | 2 | 4.5 |
| Reviews and ratings from actual licensees | 4 | 3 | 3 | 4.0 |
| Trial a strategy for 7 days | 4 | 3 | 3 | 4.0 |
| Leaderboard of live-verified strategies | 4 | 3 | 3 | 4.0 |
| Bundle several strategies at a price | 3 | 2 | 2 | 3.0 |
| Automatic TradingView access grant via the API | 4 | 3 | 4 | 3.0 |
| Refund window if a strategy underperforms | 3 | 2 | 3 | 2.0 |
| Creator payout ledger | 3 | 2 | 3 | 2.0 |
| Let users publish and earn a revenue share | 4 | 2 | 5 | 1.6 |

## Admin & operations

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Wire the licence-revoke endpoint into the admin UI | 3 | 2 | 1 | 6.0 |
| Scheduled market-data refresh instead of manual | 4 | 3 | 2 | 6.0 |
| Error tracking with alerts | 4 | 3 | 2 | 6.0 |
| Per-user rate limiting | 4 | 3 | 2 | 6.0 |
| Admin 2FA | 4 | 3 | 2 | 6.0 |
| Abuse detection on the build endpoint | 3 | 3 | 2 | 4.5 |
| Session management: see and revoke logins | 3 | 3 | 2 | 4.5 |
| Automated database backups off-box | 4 | 2 | 2 | 4.0 |
| Restore-from-backup drill, documented and tested | 4 | 2 | 2 | 4.0 |
| Bulk credit grant for a promotion | 2 | 2 | 1 | 4.0 |
| Cost-per-user report against credits spent | 4 | 2 | 2 | 4.0 |
| Kill-switch for AI spend when a budget is hit | 4 | 2 | 2 | 4.0 |
| Impersonate a user to reproduce a bug | 3 | 2 | 2 | 3.0 |
| Broadcast a notice to all users | 3 | 2 | 2 | 3.0 |
| Feature flags per user or cohort | 3 | 2 | 2 | 3.0 |
| Slow-query and endpoint latency log | 3 | 2 | 2 | 3.0 |
| Support inbox in the admin | 3 | 2 | 3 | 2.0 |
| Content moderation for user-published strategies | 3 | 2 | 3 | 2.0 |
| Model routing rules by task and cost | 3 | 2 | 3 | 2.0 |
| Cache AI responses for identical requests | 3 | 2 | 3 | 2.0 |

## Growth, SEO & content

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Titles, meta and Open Graph on every page | 4 | 3 | 1 | 12.0 |
| JP-language landing page and copy | 5 | 4 | 3 | 6.67 |
| Sitemap and robots.txt | 3 | 2 | 1 | 6.0 |
| Canonical URLs | 3 | 2 | 1 | 6.0 |
| Email capture with a genuine lead magnet | 4 | 3 | 2 | 6.0 |
| Blog with real strategy teardowns | 4 | 3 | 3 | 4.0 |
| Public docs site | 4 | 3 | 3 | 4.0 |
| Public changelog | 2 | 2 | 1 | 4.0 |
| Case studies from real users, with permission | 4 | 3 | 3 | 4.0 |
| JSON-LD structured data | 3 | 2 | 2 | 3.0 |
| Newsletter | 3 | 2 | 2 | 3.0 |
| Comparison pages vs alternatives | 3 | 2 | 2 | 3.0 |
| Video walkthroughs | 3 | 3 | 4 | 2.25 |
| Roadmap page with voting | 2 | 2 | 2 | 2.0 |
| Twitter/X auto-post of verified results | 3 | 2 | 3 | 2.0 |
| Discord or community space, actually staffed | 3 | 2 | 3 | 2.0 |
| Webinar or live build session | 3 | 2 | 3 | 2.0 |
| ~300-item guided how-to section (requested) | 3 | 3 | 5 | 1.8 |
| Affiliate programme | 3 | 2 | 4 | 1.5 |
| Press kit | 1 | 1 | 1 | 1.0 |

## Platform, reliability & quality

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Custom domain live via the Cloudflare Worker | 3 | 3 | 1 | 9.0 |
| Graceful degradation when the AI provider is down | 4 | 4 | 2 | 8.0 |
| CI running verify + smoke on every push | 4 | 3 | 2 | 6.0 |
| Resume a build after a disconnect | 4 | 4 | 3 | 5.33 |
| Accessibility audit to WCAG AA | 4 | 4 | 3 | 5.33 |
| Per-user concurrency limit on builds | 3 | 3 | 2 | 4.5 |
| Uptime monitoring with alerting | 4 | 2 | 2 | 4.0 |
| Behavioural test suite (verify.sh only checks shape) | 4 | 3 | 4 | 3.0 |
| Move long builds to a job queue | 4 | 3 | 4 | 3.0 |
| CDN for static assets | 3 | 2 | 2 | 3.0 |
| Image optimisation and lazy loading | 3 | 2 | 2 | 3.0 |
| Screen-reader pass on every interactive control | 3 | 3 | 3 | 3.0 |
| Structured logging with request ids | 3 | 2 | 2 | 3.0 |
| Staging environment separate from production | 4 | 2 | 3 | 2.67 |
| Blue/green or at least a tested rollback | 4 | 2 | 3 | 2.67 |
| Performance budget enforced at verify | 3 | 2 | 3 | 2.0 |
| Dark/light theme toggle | 2 | 2 | 2 | 2.0 |
| Load test before any launch push | 3 | 2 | 3 | 2.0 |
| Postgres instead of SQLite once concurrency demands it | 3 | 2 | 4 | 1.5 |
| Offline/PWA shell | 2 | 2 | 3 | 1.33 |

## Notifications & retention

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Alert when a bridge disconnects | 5 | 4 | 2 | 10.0 |
| Email on build completion | 4 | 4 | 2 | 8.0 |
| Alert when a paper trade closes | 4 | 4 | 2 | 8.0 |
| Weekly performance digest | 4 | 3 | 2 | 6.0 |
| Notification preferences per channel | 3 | 3 | 2 | 4.5 |
| In-app notification centre | 3 | 3 | 2 | 4.5 |
| Telegram bot for alerts (currently claimed, not built) | 4 | 3 | 3 | 4.0 |
| LINE integration for the JP market | 4 | 3 | 3 | 4.0 |
| Daily briefing email: positions, results, what to watch | 4 | 3 | 3 | 4.0 |
| Push/browser notifications | 3 | 3 | 3 | 3.0 |
| Discord webhook alerts | 3 | 2 | 2 | 3.0 |
| NPS or satisfaction prompt at the right moment | 3 | 2 | 2 | 3.0 |
| Win-back campaign for cancelled subscribers | 4 | 2 | 3 | 2.67 |
| Quiet hours | 2 | 2 | 2 | 2.0 |
| Streak and milestone celebrations | 2 | 2 | 2 | 2.0 |

## Data & research

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Data quality monitor — gaps, spikes, stale feeds | 4 | 3 | 2 | 6.0 |
| Per-instrument data coverage page users can check | 3 | 3 | 2 | 4.5 |
| Swap/rollover costs in backtests | 3 | 3 | 2 | 4.5 |
| Second data vendor as a fallback when Yahoo fails | 4 | 3 | 3 | 4.0 |
| Broker-specific spread profiles in backtests | 4 | 3 | 3 | 4.0 |
| Holiday and half-session calendar | 3 | 2 | 2 | 3.0 |
| Tick-level data for accurate intrabar fills | 4 | 3 | 5 | 2.4 |
| Crypto perp funding-rate data | 3 | 2 | 3 | 2.0 |
| Earnings calendar for equity strategies | 3 | 2 | 3 | 2.0 |
| Custom CSV upload for a user's own data | 3 | 2 | 3 | 2.0 |
| Futures continuous contracts with roll handling | 3 | 2 | 4 | 1.5 |
| Historical depth extension beyond Yahoo's cap | 3 | 2 | 4 | 1.5 |
| Sentiment feed from social sources | 2 | 2 | 4 | 1.0 |
| Fundamental data for the equity side | 2 | 2 | 4 | 1.0 |
| Options flow / gamma exposure feed | 2 | 2 | 5 | 0.8 |

## AI capability

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Explain a backtest result in plain English | 4 | 4 | 2 | 8.0 |
| Cost estimate shown before every AI action, everywhere | 4 | 4 | 2 | 8.0 |
| Let a user pick reasoning effort explicitly with a price shown | 4 | 3 | 2 | 6.0 |
| Natural-language edit: 'make the stop wider' | 4 | 4 | 3 | 5.33 |
| AI suggests improvements from the live results | 5 | 4 | 4 | 5.0 |
| Summarise a trading video into a spec without building | 3 | 3 | 2 | 4.5 |
| Cheaper model auto-selected for simple builds | 4 | 2 | 2 | 4.0 |
| AI critique pass: a second model reviews the first's code | 4 | 3 | 3 | 4.0 |
| Detect and warn about lookahead bias in a generated strategy | 5 | 3 | 4 | 3.75 |
| Detect curve-fitting from parameter sensitivity | 5 | 3 | 4 | 3.75 |
| Stream the code as it generates, not just progress | 3 | 3 | 3 | 3.0 |
| Chat with your own results | 3 | 3 | 3 | 3.0 |
| Fallback to a second provider when the first is down | 4 | 3 | 4 | 3.0 |
| Multi-source build: combine several videos into one strategy | 3 | 2 | 3 | 2.0 |
| Fine-tuned prompt library per platform, versioned | 3 | 2 | 3 | 2.0 |

## Community & social

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Share a trade plan as an image | 3 | 3 | 2 | 4.5 |
| Strategy of the month, chosen on live results | 3 | 2 | 2 | 3.0 |
| Public profile with verified live results | 3 | 2 | 3 | 2.0 |
| Community-voted feature requests | 2 | 2 | 2 | 2.0 |
| Referral leaderboard | 2 | 2 | 2 | 2.0 |
| Follow another trader's published signals | 3 | 2 | 4 | 1.5 |
| Team workspaces for prop desks | 3 | 2 | 4 | 1.5 |
| Trading competition with a verified leaderboard | 3 | 2 | 4 | 1.5 |
| Comment threads on published strategies | 2 | 2 | 3 | 1.33 |
| Mentor/student account linking | 2 | 2 | 3 | 1.33 |

## Mobile

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Responsive pass on Live Trades and the journal | 4 | 4 | 2 | 8.0 |
| Quick-log a trade from a phone | 4 | 4 | 2 | 8.0 |
| Responsive pass on the builder | 4 | 4 | 3 | 5.33 |
| Mobile-friendly charts | 4 | 4 | 3 | 5.33 |
| Bottom-nav layout on small screens | 3 | 3 | 2 | 4.5 |
| Add-to-home-screen PWA | 3 | 3 | 3 | 3.0 |
| Push notifications on mobile | 3 | 3 | 4 | 2.25 |
| Native share sheet integration | 2 | 2 | 2 | 2.0 |
| Biometric unlock | 2 | 2 | 3 | 1.33 |
| Offline read of past results | 2 | 2 | 3 | 1.33 |

## Education

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Explain R-multiples with a worked example | 4 | 4 | 1 | 16.0 |
| Position sizing calculator | 4 | 4 | 1 | 16.0 |
| Glossary of every term used in the product | 3 | 4 | 2 | 6.0 |
| Why your backtest lies — an honest explainer | 4 | 3 | 2 | 6.0 |
| Prop-firm rules explained per firm | 4 | 3 | 2 | 6.0 |
| Risk-of-ruin explainer | 3 | 3 | 2 | 4.5 |
| Pine v6 quick reference | 3 | 2 | 2 | 3.0 |
| MQL5 quick reference | 3 | 2 | 2 | 3.0 |
| NinjaScript quick reference | 3 | 2 | 2 | 3.0 |
| A course: idea to validated strategy | 3 | 2 | 4 | 1.5 |

## Risk management

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Max daily trades limit | 4 | 3 | 1 | 12.0 |
| Pre-trade risk check shown before every send | 5 | 4 | 2 | 10.0 |
| Account drawdown alert at configurable levels | 5 | 4 | 2 | 10.0 |
| Position size calculator wired to the live balance | 5 | 4 | 2 | 10.0 |
| Cool-off lock after N consecutive losses | 4 | 4 | 2 | 8.0 |
| Portfolio-level risk cap across all bridges | 5 | 4 | 3 | 6.67 |
| Leverage and margin warning per instrument | 4 | 3 | 2 | 6.0 |
| Risk report: what would a 3-loss streak cost you | 4 | 3 | 2 | 6.0 |
| Weekend-gap exposure warning | 3 | 3 | 2 | 4.5 |
| Correlation-aware exposure warning | 4 | 3 | 3 | 4.0 |

## Search & navigation

| Feature | I | J | E | Score |
|---|---|---|---|---|
| Recently viewed | 2 | 3 | 1 | 6.0 |
| Favourites/pins | 2 | 3 | 1 | 6.0 |
| Breadcrumbs on deep pages | 2 | 3 | 1 | 6.0 |
| Global search across strategies, builds and trades | 3 | 3 | 3 | 3.0 |
| Command palette (Cmd-K) | 3 | 2 | 3 | 2.0 |
