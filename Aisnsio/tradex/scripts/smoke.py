#!/usr/bin/env python3
"""Functional smoke test against a running TradeX.

`verify.sh` proves the code parses. This proves the product actually works: it
walks every page's endpoints as a real signed-up user, checks the answers are
usable rather than merely 200, and prints one line per check.

    python3 scripts/smoke.py                        # against the live Space
    python3 scripts/smoke.py --base http://localhost:7860
    python3 scripts/smoke.py --admin-pass '...'     # also walk the admin plane

Exit code is the number of failures, so it can gate a deploy.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

BASE = "https://aisnsio-tradex.hf.space"

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"
results: list[tuple[str, str, str]] = []


def call(method: str, path: str, token: str = "", body=None, timeout: int = 120):
    """Returns (status, parsed_or_text). Never raises for an HTTP error status —
    a 402 is an answer, not a crash."""
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        raw, status = e.read(), e.code
    except Exception as e:
        return 0, f"{e.__class__.__name__}: {e}"
    try:
        return status, json.loads(raw.decode())
    except Exception:
        return status, raw.decode("utf-8", "replace")


def check(name: str, ok: bool, detail: str = "", soft: bool = False):
    state = PASS if ok else (WARN if soft else FAIL)
    results.append((state, name, detail))
    print(f"  {state:4}  {name:34} {detail[:96]}")
    return ok


def section(title: str):
    print(f"\n=== {title} ===")


def main() -> int:
    global BASE
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--admin-user", default="")
    ap.add_argument("--admin-pass", default="")
    ap.add_argument("--deep", action="store_true",
                    help="also run a real strategy build — spends credits, ~3 min")
    args = ap.parse_args()
    BASE = args.base.rstrip("/")
    print(f"TradeX smoke test — {BASE}")

    # ---------------- shell ----------------
    section("shell — does the site load at all")
    st, body = call("GET", "/")
    check("index.html", st == 200 and "<" in str(body), f"HTTP {st}")
    for asset in ("/css/style.css", "/js/app.js", "/js/api.js",
                  "/js/tabs/dashboard.js", "/js/tabs/mt5.js", "/js/tabs/market.js"):
        st, _ = call("GET", asset)
        check(asset, st == 200, f"HTTP {st}")
    st, cfg = call("GET", "/api/config")
    check("/api/config", st == 200 and isinstance(cfg, dict), f"HTTP {st}")
    pages = (cfg or {}).get("pages") if isinstance(cfg, dict) else None
    if isinstance(pages, dict):
        for want in ("DASHBOARD", "MT5 BRIDGE"):
            check(f"page registered: {want}", want in pages,
                  "missing from the admin page catalog" if want not in pages else "")

    # ---------------- signup ----------------
    section("account — can someone actually sign up and get in")
    email = f"smoke{int(time.time())}@example.com"
    st, out = call("POST", "/api/auth/signup", body={
        "email": email, "password": "SmokeTest123!",
        "first_name": "Smoke", "last_name": "Test"})
    token = (out or {}).get("token", "") if isinstance(out, dict) else ""
    if not check("signup", st == 200 and bool(token),
                 f"HTTP {st} {str(out)[:70]}"):
        print("\nCannot continue without an account.")
        return 1

    st, me = call("GET", "/api/auth/me", token)
    check("auth/me", st == 200 and (me or {}).get("user", {}).get("email") == email,
          f"HTTP {st}")
    st, out = call("POST", "/api/auth/login",
                   body={"identifier": email, "password": "SmokeTest123!"})
    check("login", st == 200 and bool((out or {}).get("token")), f"HTTP {st}")
    st, out = call("POST", "/api/auth/login",
                   body={"identifier": email, "password": "wrong"})
    check("login rejects a bad password", st == 401, f"HTTP {st}")

    st, bal = call("GET", "/api/credits/balance", token)
    balance = (bal or {}).get("balance") if isinstance(bal, dict) else None
    check("credits/balance", st == 200 and balance is not None,
          f"HTTP {st} balance={balance}")

    # ---------------- every page's data ----------------
    section("pages — does each one have something to render")
    # These two answer with a bare list; the rest answer with an object. Assert
    # the shape each one actually has rather than the one that would be tidier.
    page_checks = [
        ("credits/packs",     "/api/credits/packs",        lambda d: len(d) > 0),
        ("credits/plans",     "/api/credits/plans",        lambda d: len(d) > 0),
        ("history",           "/api/history?limit=5",      lambda d: "builds" in d),
        ("hub/strategies",    "/api/hub/strategies",       lambda d: "strategies" in d),
        ("hub/my",            "/api/hub/my",               lambda d: "licenses" in d),
        ("analysis/symbols",  "/api/analysis/symbols",     lambda d: len(d.get("symbols", [])) > 0),
        ("analysis/browse",   "/api/analysis/browse",      lambda d: len(d.get("instruments", [])) > 0),
        ("analysis/status",   "/api/analysis/data-status", lambda d: "last_close" in d),
        ("mt5/tokens",        "/api/mt5bridge/tokens",     lambda d: "tokens" in d),
        ("mt5/signals",       "/api/mt5bridge/signals",    lambda d: "signals" in d),
    ]
    for name, path, ok_fn in page_checks:
        st, d = call("GET", path, token)
        good = st == 200 and isinstance(d, (dict, list))
        if good:
            try:
                good = bool(ok_fn(d))
            except Exception:
                good = False
        check(name, good, f"HTTP {st} {str(d)[:70] if not good else ''}")

    st, ea = call("GET", "/api/mt5bridge/ea", token)
    check("mt5 EA downloads", st == 200 and "TradeXBridge" in str(ea),
          f"HTTP {st}, {len(str(ea))} bytes")

    # ---------------- market data freshness ----------------
    section("market data — is it current enough to trade against")
    st, ds = call("GET", "/api/analysis/data-status", token)
    if isinstance(ds, dict):
        age = ds.get("data_age_hours")
        check("bars carry a real timestamp", isinstance(age, (int, float)),
              f"newest_bar={ds.get('newest_bar')}")
        if isinstance(age, (int, float)):
            check("bars are fresh (< 48h)", age < 48, f"{age}h old", soft=True)

    # ---------------- the MT5 bridge, end to end ----------------
    section("mt5 bridge — the execution path")
    st, out = call("POST", "/api/mt5bridge/tokens", token, {"label": "smoke"})
    bridge_tok = (out or {}).get("token", "")
    check("bridge token issued", st == 200 and bridge_tok.startswith("txb_"), f"HTTP {st}")

    bad_cases = [
        ("no stop",           {"symbol": "EURUSD", "side": "buy", "entry": 1.15, "stop_loss": 0}),
        ("stop wrong side",   {"symbol": "EURUSD", "side": "buy", "entry": 1.15, "stop_loss": 1.16}),
        ("target wrong side", {"symbol": "EURUSD", "side": "buy", "entry": 1.15,
                               "stop_loss": 1.14, "tp1": 1.13}),
        ("absurd risk",       {"symbol": "EURUSD", "side": "buy", "entry": 1.15,
                               "stop_loss": 1.14, "risk_pct": 99}),
    ]
    for label, b in bad_cases:
        st, d = call("POST", "/api/mt5bridge/signals", token, b)
        check(f"refuses: {label}", st == 400, f"HTTP {st}")

    st, d = call("POST", "/api/mt5bridge/signals", token, {
        "symbol": "EURUSD", "side": "buy", "entry": 1.1535, "stop_loss": 1.1519,
        "tp1": 1.1550, "risk_pct": 0.5, "source": "smoke"})
    sig_id = ((d or {}).get("signal") or {}).get("id", "")
    check("accepts a valid trade", st == 200 and bool(sig_id), f"HTTP {st}")

    if bridge_tok and sig_id:
        req = urllib.request.Request(BASE + "/api/mt5bridge/pull")
        req.add_header("X-Bridge-Token", bridge_tok)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                pulled = json.loads(r.read().decode())
        except Exception as e:
            pulled = {"signals": [], "err": str(e)}
        check("EA pulls the signal", len(pulled.get("signals", [])) == 1,
              f"got {len(pulled.get('signals', []))}")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                again = json.loads(r.read().decode())
        except Exception:
            again = {"signals": [None]}
        check("not re-delivered on second pull", len(again.get("signals", [])) == 0,
              "a repeat would double-place a live trade")

    st, d = call("GET", "/api/mt5bridge/pull", "bogus_token_value_that_is_long_enough")
    check("bridge rejects a bad token", st == 401, f"HTTP {st}")

    # ---------------- paywall ----------------
    section("paywall — subscription must not leak source")
    st, hub = call("GET", "/api/hub/strategies", token)
    strategies = (hub or {}).get("strategies", []) if isinstance(hub, dict) else []
    if strategies:
        sid = strategies[0]["id"]
        st, d = call("GET", f"/api/hub/strategies/{sid}", token)
        leaked = isinstance(d, dict) and bool(d.get("code"))
        check("unlicensed detail hides code", not leaked,
              "code present without a purchase" if leaked else "")
    else:
        check("hub has published strategies", False,
              "library is empty — nothing for a customer to buy", soft=True)

    # ---------------- AI features ----------------
    section("AI — the core of the product")
    st, d = call("POST", "/api/analysis/plan", token,
                 {"symbol": "EURUSD", "timeframe": "H1"}, timeout=240)
    if st == 200 and isinstance(d, dict) and d.get("bias"):
        check("AI market analysis", True,
              f"{d.get('bias')} entry={d.get('entry')} sl={d.get('stop_loss')}")
    else:
        msg = (d or {}).get("error", "") if isinstance(d, dict) else str(d)
        credit_issue = any(w in str(msg).lower() for w in
                           ("credit", "balance", "quota", "api key", "insufficient"))
        check("AI market analysis", False,
              f"HTTP {st} {str(msg)[:80]}", soft=credit_issue)

    # ---------------- the core product ----------------
    if args.deep:
        section("builder — the thing customers actually pay for")
        t0 = time.time()
        st, b = call("POST", "/api/builder/generate", token, {
            "mode": "text",
            "description": "Buy when the 50 EMA crosses above the 200 EMA and RSI(14) "
                           "is below 70. Sell on the opposite cross. Stop below the "
                           "recent swing low, take profits at 1R and 2R.",
            "targets": ["pine"], "model": "claude-sonnet-5",
            "complexity": "standard", "tp_levels": 2}, timeout=900)
        took = time.time() - t0
        # The payload key is `codes` (a list), not `code`. Getting this wrong
        # makes a working build look like it returned nothing.
        codes = (b or {}).get("codes") or [] if isinstance(b, dict) else []
        src = ""
        if codes:
            c = codes[0]
            src = (c.get("code") if isinstance(c, dict) else str(c)) or ""
        if check("build returns code", st == 200 and len(src) > 500,
                 f"HTTP {st} {len(src)}b in {took:.0f}s "
                 f"{str((b or {}).get('error',''))[:60]}"):
            for marker, label in (("//@version=6", "pine v6"),
                                  ("strategy.entry", "entry orders"),
                                  ("strategy.exit", "exit with TP/SL"),
                                  ("alert", "alerts")):
                check(f"build emits {label}", marker in src)
        st, hist = call("GET", "/api/history?limit=5", token)
        check("build saved to history",
              st == 200 and len((hist or {}).get("builds", [])) > 0)

    # ---------------- admin ----------------
    if args.admin_pass:
        section("admin — the control plane")
        st, out = call("POST", "/api/auth/login", body={
            "identifier": args.admin_user or "admin@trade-x.co",
            "password": args.admin_pass})
        atok = (out or {}).get("token", "")
        if check("admin login", st == 200 and bool(atok), f"HTTP {st}"):
            for name, path in [("overview", "/api/admin/overview"),
                               ("economics", "/api/admin/economics"),
                               ("pricing", "/api/admin/pricing"),
                               ("users", "/api/admin/users"),
                               ("ledger", "/api/admin/ledger"),
                               ("payments", "/api/admin/payments"),
                               ("site", "/api/admin/site"),
                               ("system", "/api/admin/system"),
                               ("hub licences", "/api/hub/admin/licenses")]:
                st, d = call("GET", path, atok)
                check(f"admin/{name}", st == 200, f"HTTP {st}")
            st, d = call("GET", "/api/admin/overview", token)
            check("admin is closed to normal users", st in (401, 403), f"HTTP {st}")

    # ---------------- summary ----------------
    fails = [r for r in results if r[0] == FAIL]
    warns = [r for r in results if r[0] == WARN]
    print(f"\n{len(results)} checks · {len(results)-len(fails)-len(warns)} passed · "
          f"{len(warns)} warnings · {len(fails)} failed")
    for _, name, detail in fails:
        print(f"  FAILED: {name} — {detail[:100]}")
    for _, name, detail in warns:
        print(f"  warning: {name} — {detail[:100]}")
    return len(fails)


if __name__ == "__main__":
    sys.exit(main())
