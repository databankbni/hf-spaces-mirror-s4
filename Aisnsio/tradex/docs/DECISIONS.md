# Architecture Decision Records

## ADR-000 — Project brief inferred, not given (2026-08-05)
**Context.** The TROIKA brief arrived blank. The repository, the live Space and
the working history in this project supply the answers.

**Decision.** Inferred and recorded in `docs/VISION.md`:
site = TradeX AI trading-strategy platform; ONE metric = paid credit consumption;
brand feel = dark / neon / technical (already implemented in `frontend/css/style.css`
and stated as the owner's default); constraints = FastAPI + Docker on a Hugging Face
Space, vanilla-JS frontend, SQLite, no build step; deploy = `git push origin main`
(the Space rebuilds itself).

**Alternatives.** Stopping to ask. Rejected — the brief instructs otherwise and the
evidence is unambiguous.

**Consequences.** If the owner's real metric differs, `docs/INBOX.md` overrides this
and the roadmap is redrawn.

## ADR-001 — Adopt, don't rewrite (2026-08-05)
**Context.** 120 commits, a live paying-capable product, ~10 backend modules and a
working vanilla-JS SPA. No `STATE.md`, so TROIKA boots in Adoption mode.

**Decision.** Evolve incrementally. No framework migration, no rewrite of the SPA,
no swap of SQLite. The stack is boring and it works.

**Consequences.** Some patterns (hand-rolled DOM builder, no test suite) stay until
they demonstrably cost more than they save. Debt is logged, not silently carried.

## ADR-002 — Execution goes through MT5, not TradingView (2026-08-05)
**Context.** The owner asked to connect TradingView so the AI could place trades,
citing `github.com/atilaahmettaner/tradingview-mcp`. That project is read-only by
its own documentation — no login, no account, no orders. TradingView exposes no
third-party order API at all; its broker integrations are for licensed partners.

**Decision.** Execution is delivered as an MT5 bridge: the platform publishes signed
signals, an Expert Advisor running on the user's own terminal pulls them and places
the order locally.

**Alternatives.** Exchange API keys held server-side — rejected for this stage: it
makes the platform custodian of live trading credentials, which is a security and
liability burden a solo operation should not take on before it has revenue.
Signals-only — rejected as insufficient; the owner asked for execution.

**Consequences.** Credentials never leave the user's machine and the platform never
touches their funds. The cost is that the user must run a terminal, and fills depend
on their broker, not on us.

## ADR-003 — Quant X ships as a path on the same origin, not a subdomain (2026-08-05)
**Context.** The owner supplied a second, standalone product site (8 static pages plus
a Command Deck) and asked for it at `ai.trade-x.co/quant-x`, with login and the ability
to switch between Quant X and Trade X AI.

**Decision.** Serve it from the existing FastAPI app as `frontend/quant-x/`, mounted at
`/quant-x` ahead of the root SPA catch-all. Its sign-in form posts to the auth routes
that already exist (`/api/auth/login`, `/me`, `/logout`); the dashboard is guarded
client-side by `/api/auth/me` and bounces to sign-in when there is no session.

**Why same-origin is the whole point.** Both products then share one session cookie, so
signing in to either signs you in to both. Product switching is a plain link — no second
account, no token hand-off, no CORS, no cookie-domain juggling. A subdomain
(`quant-x.trade-x.co`) would have forced either a shared parent-domain cookie or a
second login, for no gain.

**Alternatives.** A separate Space and Worker route — rejected: two deploys, two builds,
and the session problem above, to serve eight static files. Folding the pages into the
Trade X SPA — rejected: they are a different product with their own design system, and
merging them would blur the brand boundary the owner explicitly asked for.

**Consequences.** No Cloudflare change was needed — the existing Worker proxies every
path, so `ai.trade-x.co/quant-x` worked the moment the Space served it. The mount order
matters: `/quant-x` is registered before `/`, so an unknown Quant X page 404s instead of
silently rendering the Trade X shell. `verify.sh`'s JavaScript check was widened from
`frontend/js` to `frontend`, because the new shell script sat outside the old glob and
would have shipped unchecked.

**Not done.** The Command Deck is still the supplied demo: its numbers are simulated and
it keeps its DEMO MODE strip. It is a real login in front of illustrative data, and must
not be described as live until it is wired to engine output.
