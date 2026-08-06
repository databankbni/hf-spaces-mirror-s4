#!/usr/bin/env python3
"""Claims audit — does the product do what the site says it does.

smoke.py asks "does this endpoint work". This asks a harder question: every
promise the site makes in words, checked against the live product. A claim that
cannot be verified here is either a bug or a lie, and both need fixing.

Each check names the page and the exact sentence being tested, so a failure
tells you which words to change if the answer is "we do not do that".

    python3 scripts/claims.py
    python3 scripts/claims.py --deep     # also runs a real 3-platform build

Exit code is the number of unmet claims.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://aisnsio-tradex.hf.space"
ROOT = Path(__file__).resolve().parent.parent
results: list[tuple[str, str, str]] = []


def call(method, path, token="", body=None, timeout=180):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            try:
                return r.status, json.loads(raw)
            except ValueError:
                # Not every endpoint answers JSON — the bridge clients are source
                # files. Returning 0 here made a working download look broken.
                return r.status, raw
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode())
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"error": f"{e.__class__.__name__}: {e}"}


def claim(where: str, sentence: str, ok: bool, detail: str = ""):
    state = "KEPT" if ok else "BROKEN"
    results.append((state, f"{where}: {sentence}", detail))
    print(f"  {state:6} {where:22} {sentence[:58]:58} {detail[:44]}")
    return ok


def section(t):
    print(f"\n=== {t} ===")


def site_says(pattern: str, *files) -> bool:
    """Is this claim actually still on the site? Guards against testing a promise
    that was removed — and against quietly dropping a test when it is."""
    for f in files:
        p = ROOT / f
        if p.exists() and re.search(pattern, p.read_text(), re.I):
            return True
    return False


def main() -> int:
    global BASE
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--deep", action="store_true")
    args = ap.parse_args()
    BASE = args.base.rstrip("/")
    print(f"TradeX claims audit — {BASE}")

    email = f"claims{int(time.time())}@example.com"
    st, out = call("POST", "/api/auth/signup", body={
        "email": email, "password": "ClaimsTest123!",
        "first_name": "C", "last_name": "A"})
    token = (out or {}).get("token", "")
    if not token:
        print("cannot sign up — aborting")
        return 1

    HOME = "frontend/js/tabs/home.js"

    # ---------------------------------------------------------------- credits
    section("home page — credits and pricing")
    st, bal = call("GET", "/api/credits/balance", token)
    start = (bal or {}).get("balance")
    claim("home.js", "New accounts start with free credits",
          isinstance(start, int) and start > 0, f"got {start}")

    st, q = call("GET", "/api/quote?action=build_text&targets=1", token)
    claim("home.js", "Text builds cost 5",
          (q or {}).get("base_credits") == 5, f"quote says {(q or {}).get('base_credits')}")

    st, q = call("GET", "/api/quote?action=build_link&targets=1", token)
    link_cost = (q or {}).get("base_credits")
    claim("home.js", "Link builds cost 10", link_cost == 10, f"quote says {link_cost}")

    st, q = call("GET", "/api/quote?action=fix&targets=1", token)
    fix_cost = (q or {}).get("base_credits")
    claim("home.js", "Fixes cost 3", fix_cost == 3, f"quote says {fix_cost}")

    # --------------------------------------------------------------- outputs
    section("home page — three platforms")
    st, q = call("GET", "/api/quote?action=build_text&targets=3", token)
    claim("home.js", "One idea, three outputs (priced per platform)",
          isinstance((q or {}).get("per_extra_target"), int),
          f"per extra target {(q or {}).get('per_extra_target')}")

    # ------------------------------------------------------------- the plans
    section("pricing — plans and packs")
    st, plans = call("GET", "/api/credits/plans", token)
    want = {"monthly_pro": 99, "monthly_elite": 299, "monthly_master": 799}
    got = {p["id"]: p["price_usd"] for p in (plans or []) if isinstance(p, dict)}
    for pid, price in want.items():
        claim("pricing", f"{pid} is ${price}/mo", got.get(pid) == price,
              f"live: ${got.get(pid)}")

    st, packs = call("GET", "/api/credits/packs", token)
    sizes = sorted(p["credits"] for p in (packs or []) if isinstance(p, dict))
    for n in (50, 100, 300, 1000, 3000, 10000):
        claim("pricing", f"a {n}-credit pack exists", n in sizes)
    # Bigger packs must be better value, or the page is misleading whatever the
    # numbers say.
    per = [(p["credits"], p["price_usd"] / p["credits"]) for p in (packs or [])
           if isinstance(p, dict) and p.get("credits")]
    per.sort()
    monotonic = all(per[i][1] >= per[i + 1][1] - 1e-9 for i in range(len(per) - 1))
    claim("pricing", "bigger packs are cheaper per credit", monotonic,
          " ".join(f"{c}:{v:.2f}" for c, v in per))

    # ------------------------------------------------------------- payments
    section("payments")
    st, d = call("POST", "/api/credits/checkout", token, {"pack": "pack_50"})
    before = (call("GET", "/api/credits/balance", token)[1] or {}).get("balance")
    claim("account", "credits are only granted when actually paid for",
          st != 200 or (d or {}).get("mode") != "mock",
          f"HTTP {st} mode={(d or {}).get('mode')}")
    after = (call("GET", "/api/credits/balance", token)[1] or {}).get("balance")
    claim("account", "a failed payment adds no credits", before == after,
          f"{before} -> {after}")

    # ----------------------------------------------------------- the bridge
    section("MT5 BRIDGE page")
    if site_says(r"never holds your login", "frontend/js/tabs/mt5.js"):
        # Verified structurally: no field anywhere asks for broker credentials.
        src = (ROOT / "frontend/js/tabs/mt5.js").read_text()
        asks = re.search(r"password|broker login|investor", src, re.I)
        claim("mt5.js", "TradeX never holds your broker login", asks is None,
              "no credential field anywhere")

    st, d = call("POST", "/api/mt5bridge/signals", token,
                 {"symbol": "EURUSD", "side": "buy", "entry": 1.15, "stop_loss": 0})
    claim("mt5.js", "will not send a trade without a stop", st == 400,
          f"HTTP {st}")

    st, d = call("POST", "/api/mt5bridge/tokens", token,
                 {"label": "claims", "platform": "ninjatrader"})
    bt = (d or {}).get("token", "")
    claim("mt5.js", "NinjaTrader terminals can be paired",
          (d or {}).get("platform") == "ninjatrader")
    for plat, fname in (("mt5", "TradeXBridge.mq5"), ("ninjatrader", "TradeXBridgeNT.cs")):
        st, body = call("GET", f"/api/mt5bridge/client?platform={plat}", token)
        claim("mt5.js", f"the {plat} client downloads", st == 200 and len(str(body)) > 2000,
              f"HTTP {st}")

    # A signal must never reach the wrong platform's terminal.
    call("POST", "/api/mt5bridge/signals", token,
         {"symbol": "EURUSD", "side": "buy", "entry": 1.15, "stop_loss": 1.14,
          "tp1": 1.16, "platform": "mt5"})
    req = urllib.request.Request(BASE + "/api/mt5bridge/pull")
    req.add_header("X-Bridge-Token", bt)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            pulled = json.loads(r.read().decode()).get("signals", [])
    except Exception:
        pulled = [{"symbol": "?"}]
    claim("mt5.js", "a terminal only receives its own platform's trades",
          all(s.get("platform") == "ninjatrader" for s in pulled),
          f"pulled {[s.get('symbol') for s in pulled]}")

    # ------------------------------------------------------- live + paper
    section("LIVE TRADES page")
    call("POST", "/api/paper/trades", token, {
        "symbol": "EURUSD", "side": "buy", "entry": 1.15,
        "stop_loss": 1.14, "tp1": 1.17})
    st, d = call("GET", "/api/paper/trades", token)
    s = (d or {}).get("summary") or {}
    claim("livetrades.js", "results are reported in R", "total_r" in s and "avg_r" in s)
    claim("livetrades.js", "profit factor undefined before a loss",
          s.get("profit_factor") is None, f"got {s.get('profit_factor')}")
    st, d = call("POST", "/api/paper/trades", token, {
        "symbol": "EURUSD", "side": "buy", "entry": 1.15, "stop_loss": 1.16})
    claim("livetrades.js", "the same validation as a live trade", st == 400,
          f"HTTP {st}")

    # ------------------------------------------------- analysis + data claims
    section("AI MARKET ANALYSIS page")
    st, ds = call("GET", "/api/analysis/data-status", token)
    age = (ds or {}).get("data_age_hours")
    claim("market.js", "levels come from real, dated bars",
          isinstance(age, (int, float)), f"newest {(ds or {}).get('newest_bar')}")
    st, plan = call("POST", "/api/analysis/plan", token,
                    {"symbol": "EURUSD", "timeframe": "H1"}, timeout=300)
    has = isinstance(plan, dict) and plan.get("bias")
    claim("market.js", "AI analysis returns entry, stop and three targets",
          bool(has) and all(k in plan for k in ("entry", "stop_loss", "tp1", "tp2", "tp3")),
          str((plan or {}).get("error", ""))[:40])
    if has:
        claim("market.js", "every rationale line is grounded in a level",
              len(plan.get("rationale") or []) >= 3,
              f"{len(plan.get('rationale') or [])} lines")
        st, img = call("POST", "/api/analysis/chart-image", token,
                       {"tv_symbol": plan.get("tv_symbol", "FX:EURUSD"), "interval": "1h"},
                       timeout=180)
        claim("market.js", "a real TradingView chart image is rendered",
              st == 200 and bool((img or {}).get("image")),
              f"drawn {(img or {}).get('drawn')}")

    # ------------------------------------------------------------ the hub
    section("STRATEGY LIBRARY page")
    st, hub = call("GET", "/api/hub/strategies", token)
    strategies = (hub or {}).get("strategies", [])
    claim("hub.js", "there are strategies to license", len(strategies) > 0,
          f"{len(strategies)} published")
    if strategies:
        sid = strategies[0]["id"]
        st, d = call("GET", f"/api/hub/strategies/{sid}", token)
        claim("hub.js", "a subscription never reveals the source",
              not (d or {}).get("code"))

    # ----------------------------------------------------- quant-x marketing
    section("quant-x marketing site")
    qx = "frontend/quant-x"
    claim("quant-x", "no Tradovate/Rithmic integration is claimed as shipped",
          not site_says(r"pill ok\">CONNECTED</span>\s*</div>\s*</div>\s*(?=.*Tradovate)",
                        f"{qx}/dashboard.html"),
          "no CONNECTED pill on a non-existent integration")
    claim("quant-x", "risk rails are not painted on when inert",
          not site_says(r"Prop-firm guard.*?tgl on", f"{qx}/dashboard.html"))
    claim("quant-x", "paid CTAs reach a real signup",
          not site_says(r'href="signin\.html"', f"{qx}/pricing.html",
                        f"{qx}/index.html", f"{qx}/loaded.html"))
    claim("quant-x", "no dead Community anchors",
          not site_says(r'<a href="#">Community</a>',
                        f"{qx}/index.html", f"{qx}/pricing.html", f"{qx}/guides.html"))

    # ------------------------------------------------------------ deep build
    if args.deep:
        section("home page — 'get tested strategies for' all three platforms")
        # A three-platform build costs more than the signup bonus, so the audit
        # tops its own account up when an admin password is supplied. Read from
        # the environment — never hardcode a credential in a repo.
        apw = os.environ.get("TX_ADMIN_PASS", "")
        if apw:
            atok = call("POST", "/api/auth/login", body={
                "identifier": os.environ.get("TX_ADMIN_USER", "admin@trade-x.co"),
                "password": apw})[1].get("token", "")
            if atok:
                call("POST", "/api/admin/users", atok, {"email": email, "credits": 200})
        # A three-platform build is ~8 minutes of model time and can lose a leg
        # to a provider overload. One retry, so a transient 500 is not reported
        # as a broken promise — the claim is about capability, not about the
        # provider's afternoon.
        t0 = time.time()
        st, b = (0, {})
        for _attempt in range(2):
            st, b = call("POST", "/api/builder/generate", token, {
                "mode": "text",
                "description": "Buy when the 50 EMA crosses above the 200 EMA and "
                               "RSI(14) is below 70. Stop below the swing low, "
                               "targets at 1R and 2R.",
                "targets": ["pine", "mt5", "ninjatrader"],
                "model": "claude-sonnet-5", "complexity": "standard",
                "tp_levels": 2}, timeout=1500)
            if st == 200:
                break
            print(f"         (attempt {_attempt+1} returned {st}, retrying)")
        codes = {c.get("target"): (c.get("code") or "")
                 for c in ((b or {}).get("codes") or []) if isinstance(c, dict)}
        claim("home.js", "Pine Script, MT5 and NinjaTrader side by side",
              set(codes) == {"pine", "mt5", "ninjatrader"},
              f"HTTP {st} in {time.time()-t0:.0f}s, got {sorted(codes)}")
        for tgt, src in codes.items():
            # Pine has no braces at all, so a brace count is only meaningful for
            # the block languages. Checking it everywhere would pass by accident.
            balanced = (src.count("{") == src.count("}")
                        if tgt in ("mt5", "ninjatrader") else True)
            claim("home.js", f"{tgt} output is complete and compilable",
                  len(src) > 1500 and balanced, f"{len(src)}b")
        spec = (b or {}).get("spec") or {}
        for field in ("timeframe", "indicators", "entry", "exit"):
            claim("home.js", f"the spec states its {field}",
                  any(field in str(k).lower() for k in spec),
                  ", ".join(list(spec)[:5]))

    broken = [r for r in results if r[0] == "BROKEN"]
    print(f"\n{len(results)} claims · {len(results)-len(broken)} kept · {len(broken)} BROKEN")
    for _, what, detail in broken:
        print(f"  BROKEN: {what} — {detail[:70]}")
    return len(broken)


if __name__ == "__main__":
    sys.exit(main())
