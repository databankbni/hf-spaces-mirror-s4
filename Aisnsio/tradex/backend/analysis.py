"""AI market analysis — a trade plan grounded in real bars.

Two rules shape this module:

1. It refuses to analyse synthetic data. The engine can generate plausible OHLC
   for any symbol, and running that through a model would produce a confident
   trade plan for prices that never existed. Only symbols backed by real data
   are offered.

2. The model is handed computed levels — ATR, swing highs and lows, moving
   averages, the current range — rather than asked to imagine them. It decides
   direction and structure; the arithmetic is done here, where it is checkable.

Output is a plan with a stop and three targets, sized off ATR so the levels
relate to how the instrument actually moves.
"""

from __future__ import annotations

import os
from typing import Any

from fastapi import APIRouter, Body, Request
from fastapi.responses import JSONResponse

COST_CREDITS = 3

PLAN_TOOL = {
    "name": "emit_trade_plan",
    "description": "Return a structured trade plan for the instrument.",
    "input_schema": {
        "type": "object",
        "properties": {
            "bias": {"type": "string", "enum": ["long", "short", "neutral"],
                     "description": "Directional read. neutral when structure gives no edge."},
            "conviction": {"type": "string", "enum": ["low", "medium", "high"]},
            "entry": {"type": "number", "description": "Entry price"},
            "entry_type": {"type": "string", "enum": ["market", "limit", "stop"]},
            "stop_loss": {"type": "number", "description": "Invalidation price"},
            "tp1": {"type": "number"},
            "tp2": {"type": "number"},
            "tp3": {"type": "number"},
            "rationale": {"type": "array", "items": {"type": "string"},
                          "description": "3-5 short reasons grounded in the levels given"},
            "invalidation": {"type": "string",
                             "description": "What would prove this read wrong"},
            "risk_note": {"type": "string",
                          "description": "The main risk to this specific setup"},
        },
        "required": ["bias", "conviction", "entry", "entry_type", "stop_loss",
                     "tp1", "tp2", "tp3", "rationale", "invalidation", "risk_note"],
    },
}

SYSTEM = (
    "You are a technical analyst writing a trade plan for an experienced trader.\n"
    "You are given REAL recent price data and pre-computed levels for one instrument. "
    "Work only from those numbers — do not invent prices, news or fundamentals you "
    "were not given.\n"
    "Rules:\n"
    "- Every level must sit at a price that makes structural sense: stops beyond a "
    "swing point, targets at prior structure or measured ATR multiples.\n"
    "- The stop must be on the losing side of entry and the targets on the winning "
    "side, ordered TP1 -> TP2 -> TP3 by distance.\n"
    "- Risk:reward to TP1 should be at least 1:1. If the structure cannot support "
    "that, return bias \"neutral\" and say so rather than forcing a trade.\n"
    "- Returning \"neutral\" when there is no edge is a correct answer, not a failure. "
    "Most bars are not a setup.\n"
    "- Ground each rationale line in a level you were actually given.\n"
    "- Return the plan by calling emit_trade_plan. No prose outside the tool call."
)

analysis_router = APIRouter(prefix="/api/analysis", tags=["analysis"])

# Our symbol -> the TradingView symbol its chart widget expects.
TV_SYMBOL = {
    "EURUSD": "FX:EURUSD", "GBPUSD": "FX:GBPUSD", "USDJPY": "FX:USDJPY",
    "USDCHF": "FX:USDCHF", "AUDUSD": "FX:AUDUSD", "NZDUSD": "FX:NZDUSD",
    "USDCAD": "FX:USDCAD", "EURCHF": "FX:EURCHF", "EURAUD": "FX:EURAUD",
    "EURCAD": "FX:EURCAD", "EURNZD": "FX:EURNZD", "GBPCHF": "FX:GBPCHF",
    "GBPCAD": "FX:GBPCAD", "GBPNZD": "FX:GBPNZD", "AUDJPY": "FX:AUDJPY",
    "AUDNZD": "FX:AUDNZD", "AUDCAD": "FX:AUDCAD", "AUDCHF": "FX:AUDCHF",
    "CADJPY": "FX:CADJPY", "CADCHF": "FX:CADCHF", "CHFJPY": "FX:CHFJPY",
    "NZDJPY": "FX:NZDJPY", "NZDCAD": "FX:NZDCAD",
    "XAUUSD": "OANDA:XAUUSD",
    ".US500Cash": "OANDA:SPX500USD", ".US30Cash": "OANDA:US30USD",
    ".USTECHCash": "OANDA:NAS100USD", ".DE40Cash": "OANDA:DE30EUR",
    "BTCUSD": "BINANCE:BTCUSDT", "ETHUSD": "BINANCE:ETHUSDT",
    "SOLUSD": "BINANCE:SOLUSDT", "XRPUSD": "BINANCE:XRPUSDT",
    "DOGEUSD": "BINANCE:DOGEUSDT",
}

TF_LABEL = {"M15": "15 minutes", "M30": "30 minutes", "H1": "1 hour",
            "H2": "2 hours", "H4": "4 hours", "D1": "1 day"}
TV_INTERVAL = {"M15": "15", "M30": "30", "H1": "60", "H2": "120", "H4": "240", "D1": "D"}


def _levels(bars, lookback: int = 200) -> dict[str, Any]:
    """Compute the structure the model reasons over. Doing this here rather than
    asking the model to eyeball a price list keeps the arithmetic verifiable."""
    n = len(bars.close)
    k = min(lookback, n)
    hi, lo, cl = bars.high[-k:], bars.low[-k:], bars.close[-k:]

    trs = []
    for i in range(1, k):
        prev = cl[i - 1]
        trs.append(max(hi[i] - lo[i], abs(hi[i] - prev), abs(lo[i] - prev)))
    atr = sum(trs[-14:]) / max(1, len(trs[-14:])) if trs else 0.0

    def sma(vals, p):
        p = min(p, len(vals))
        return sum(vals[-p:]) / p if p else 0.0

    recent = min(50, k)
    return {
        "last": cl[-1],
        "atr14": atr,
        "sma20": sma(cl, 20), "sma50": sma(cl, 50), "sma200": sma(cl, 200),
        "swing_high": max(hi[-recent:]), "swing_low": min(lo[-recent:]),
        "range_high": max(hi[-k:]), "range_low": min(lo[-k:]),
        "change_20": (cl[-1] - cl[-min(20, k)]) / cl[-min(20, k)] * 100 if cl[-min(20, k)] else 0,
        "bars_used": k,
    }


@analysis_router.get("/symbols")
def symbols():
    """Only instruments with real data. A synthetic series would produce a
    confident plan for prices that never traded."""
    try:
        from engine_core import market
    except Exception as exc:
        return JSONResponse({"error": f"market data unavailable: {exc}"}, status_code=503)

    out = []
    for sym in sorted(TV_SYMBOL):
        if sym not in market.SYMBOL_SPEC:
            continue
        real_tfs = [tf for tf in ("M15", "M30", "H1", "H4")
                    if not market.data_source(sym, tf).startswith("synthetic")]
        if real_tfs:
            out.append({"symbol": sym, "tv": TV_SYMBOL[sym], "timeframes": real_tfs})
    return {"symbols": out,
            "note": "Only instruments with real price data are listed." if out else
                    "No real price data is cached yet — analysis is unavailable."}


@analysis_router.post("/plan")
async def plan(request: Request, payload: dict = Body(default={})):
    """Analyse one instrument and return entry, stop and three targets."""
    from auth import current_identity

    uid = current_identity(request)
    if uid in ("guest", ""):
        return JSONResponse({"error": "Log in to run an analysis."}, status_code=401)

    symbol = (payload.get("symbol") or "").strip()
    tf = (payload.get("timeframe") or "H1").strip().upper()
    if symbol not in TV_SYMBOL:
        return JSONResponse({"error": "Unknown instrument."}, status_code=400)
    if tf not in TF_LABEL:
        return JSONResponse({"error": "Unsupported timeframe."}, status_code=400)

    try:
        from engine_core import market
    except Exception as exc:
        return JSONResponse({"error": f"market data unavailable: {exc}"}, status_code=503)

    src = market.data_source(symbol, tf)
    if src.startswith("synthetic"):
        return JSONResponse(
            {"error": f"No real {tf} data for {symbol} — analysing generated prices would "
                      f"produce a plan for a market that never traded. Pick another "
                      f"timeframe or instrument."}, status_code=409)

    try:
        bars = market.get_bars(symbol, tf, n_bars=400)
    except Exception as exc:
        return JSONResponse({"error": f"could not load bars: {exc}"}, status_code=502)
    if not bars or len(bars.close) < 60:
        return JSONResponse({"error": "Not enough price history to analyse."}, status_code=409)

    if not os.environ.get("ANTHROPIC_API_KEY"):
        return JSONResponse({"error": "Analysis is unavailable — no AI key configured."},
                            status_code=503)

    import builder as bd

    try:
        import credits as credits_mod
        from admin import set_context

        set_context("market_analysis", uid)
        if not bd._local_mode():
            bal = credits_mod.get_balance(uid)
            if bal < COST_CREDITS:
                return JSONResponse({"error": "not enough credits", "needed": COST_CREDITS,
                                     "balance": bal}, status_code=402)
    except Exception:
        pass

    lv = _levels(bars)
    digits = 5 if lv["last"] < 20 else 2
    fmt = lambda v: f"{v:.{digits}f}"
    tail = bars.close[-30:]

    user_msg = (
        f"INSTRUMENT: {symbol}   TIMEFRAME: {TF_LABEL[tf]}\n"
        f"DATA SOURCE: {src} (real market data, {lv['bars_used']} bars)\n\n"
        "COMPUTED LEVELS\n"
        f"- last close: {fmt(lv['last'])}\n"
        f"- ATR(14): {fmt(lv['atr14'])}\n"
        f"- SMA20 / SMA50 / SMA200: {fmt(lv['sma20'])} / {fmt(lv['sma50'])} / {fmt(lv['sma200'])}\n"
        f"- swing high / low (last 50 bars): {fmt(lv['swing_high'])} / {fmt(lv['swing_low'])}\n"
        f"- range high / low (window): {fmt(lv['range_high'])} / {fmt(lv['range_low'])}\n"
        f"- change over last 20 bars: {lv['change_20']:.2f}%\n\n"
        "RECENT CLOSES (oldest to newest)\n"
        + ", ".join(fmt(c) for c in tail) + "\n\n"
        "Produce the trade plan by calling emit_trade_plan."
    )

    try:
        client = bd._get_client()
        resp = client.messages.create(
            model=bd._model(), max_tokens=4000, system=SYSTEM,
            tools=[PLAN_TOOL],
            tool_choice={"type": "tool", "name": PLAN_TOOL["name"]},
            messages=[{"role": "user", "content": user_msg}],
        )
    except Exception as exc:
        return JSONResponse({"error": f"Analysis failed: {str(exc)[:200]}"}, status_code=502)

    data = None
    for block in resp.content or []:
        if getattr(block, "type", "") == "tool_use" and block.name == PLAN_TOOL["name"]:
            data = block.input
            break
    if not isinstance(data, dict):
        return JSONResponse({"error": "The model returned no plan."}, status_code=502)

    try:
        import credits as credits_mod

        if not bd._local_mode():
            credits_mod.charge(uid, COST_CREDITS)
    except Exception:
        pass

    def f(key):
        try:
            return float(data.get(key))
        except (TypeError, ValueError):
            return None

    entry, sl = f("entry"), f("stop_loss")
    tps = [f("tp1"), f("tp2"), f("tp3")]
    bias = data.get("bias", "neutral")

    # Check the geometry the model was told to respect. A plan whose stop sits on
    # the winning side is worse than no plan, so it is reported rather than shown
    # as if it were sound.
    problems = []
    if bias in ("long", "short") and entry and sl:
        if bias == "long" and sl >= entry:
            problems.append("stop is not below entry for a long")
        if bias == "short" and sl <= entry:
            problems.append("stop is not above entry for a short")
        good = [t for t in tps if t]
        if bias == "long" and any(t <= entry for t in good):
            problems.append("a target is not above entry for a long")
        if bias == "short" and any(t >= entry for t in good):
            problems.append("a target is not below entry for a short")

    rr = None
    if entry and sl and tps[0] and abs(entry - sl) > 0:
        rr = round(abs(tps[0] - entry) / abs(entry - sl), 2)

    # The bundled bars carry no timestamps, so the plan cannot claim to be
    # current. Say so on the result rather than letting a customer compare it to
    # a live TradingView chart and assume ours is the correct one.
    stale_note = ("These levels come from cached bars, not a live feed. If they do not "
                  "line up with the live chart, the cache is behind — an admin can "
                  "refresh market data. Always check the current price before acting.")

    return {
        "ok": True, "symbol": symbol, "tv_symbol": TV_SYMBOL[symbol],
        "data_note": stale_note,
        "timeframe": tf, "tv_interval": TV_INTERVAL[tf], "data_source": src,
        "bias": bias, "conviction": data.get("conviction", "low"),
        "entry": entry, "entry_type": data.get("entry_type", "market"),
        "stop_loss": sl, "tp1": tps[0], "tp2": tps[1], "tp3": tps[2],
        "rr_tp1": rr,
        "rationale": [str(r)[:300] for r in (data.get("rationale") or [])][:6],
        "invalidation": str(data.get("invalidation") or "")[:400],
        "risk_note": str(data.get("risk_note") or "")[:400],
        "levels": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in lv.items()},
        "problems": problems,
        "charged": COST_CREDITS,
    }


COACH_TOOL = {
    "name": "emit_payout_plan",
    "description": "Return a concrete plan for reaching the payout.",
    "input_schema": {
        "type": "object",
        "properties": {
            "daily_target": {"type": "number",
                             "description": "Profit to aim for per trading day, USD"},
            "days_needed": {"type": "integer", "description": "Trading days at that rate"},
            "max_single_day": {"type": "number",
                               "description": "Largest single day allowed without breaking "
                                              "the consistency rule at the projected total"},
            "risk_per_trade": {"type": "number",
                               "description": "Suggested risk per trade in USD"},
            "assessment": {"type": "string",
                           "description": "Two sentences on where they actually stand"},
            "steps": {"type": "array", "items": {"type": "string"},
                      "description": "3-5 concrete actions, each with a number in it"},
            "warnings": {"type": "array", "items": {"type": "string"},
                         "description": "What would break the run from here"},
        },
        "required": ["daily_target", "days_needed", "max_single_day", "risk_per_trade",
                     "assessment", "steps", "warnings"],
    },
}

COACH_SYSTEM = (
    "You coach funded traders through prop-firm payout rules.\n"
    "You are given the trader's actual logged days and their firm's rules. Work from "
    "those numbers.\n"
    "The trap you exist to prevent: a large winning day RAISES the total profit needed, "
    "because the best day must stay under the consistency limit. Steady days finish "
    "sooner than one big one.\n"
    "Rules:\n"
    "- Every step must contain a real number derived from their data, not general advice.\n"
    "- The daily target must keep the largest day under the limit at the projected total.\n"
    "- Never suggest raising risk to catch up; that is what fails accounts.\n"
    "- If they are already eligible, say so plainly and stop.\n"
    "- Be honest when the position is difficult. False encouragement costs them money.\n"
    "- Return the plan by calling emit_payout_plan. No prose outside the tool call."
)


def _trade_summary(days: list) -> str:
    """Pairs, direction and trade counts, when the trader has logged them. Given
    to the coach so its advice can reference what they actually trade rather than
    staying generic."""
    trades = longs = shorts = 0
    pairs: dict[str, float] = {}
    for d in days or []:
        if str(d.get("profit", "")) == "":
            continue
        try:
            trades += int(d.get("trades") or 0)
        except (TypeError, ValueError):
            pass
        if d.get("dir") == "long":
            longs += 1
        elif d.get("dir") == "short":
            shorts += 1
        p = str(d.get("pair") or "").strip().upper()
        if p:
            try:
                pairs[p] = pairs.get(p, 0.0) + float(d.get("profit") or 0)
            except (TypeError, ValueError):
                pass
    if not trades and not pairs:
        return ""
    bits = []
    if trades:
        bits.append(f"{trades} trades")
    if longs or shorts:
        bits.append(f"{longs} long days / {shorts} short days")
    if pairs:
        ranked = sorted(pairs.items(), key=lambda kv: kv[1], reverse=True)
        bits.append("by pair: " + ", ".join(f"{k} ${v:,.0f}" for k, v in ranked[:6]))
    return "; ".join(bits)


@analysis_router.post("/payout-plan")
async def payout_plan(request: Request, payload: dict = Body(default={})):
    """Turn the consistency tracker's state into a per-day plan."""
    from auth import current_identity

    uid = current_identity(request)
    if uid in ("guest", ""):
        return JSONResponse({"error": "Log in to run an analysis."}, status_code=401)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return JSONResponse({"error": "Analysis is unavailable — no AI key configured."},
                            status_code=503)

    s = payload.get("settings") or {}
    days = payload.get("days") or []
    if not isinstance(days, list):
        return JSONResponse({"error": "Bad day data."}, status_code=400)

    def n(v, d=0.0):
        try:
            return float(v)
        except (TypeError, ValueError):
            return d

    profits = [n(d.get("profit")) for d in days if str(d.get("profit", "")) != ""]
    total = sum(profits)
    best = max([p for p in profits if p > 0], default=0.0)
    start = n(s.get("start"), 50000)
    thr = n(s.get("thr"), 50) / 100.0
    minbal = n(s.get("minbal"), 0)
    daymin = n(s.get("daymin"), 0)
    tdays = int(n(s.get("tdays"), 5))
    pdays = int(n(s.get("pdays"), 5))
    gap_cons = max(0.0, (best / thr - total)) if best > 0 and thr > 0 else 0.0
    gap_bal = max(0.0, (minbal - start) - total)

    import builder as bd

    try:
        import credits as credits_mod
        from admin import set_context

        set_context("payout_plan", uid)
        if not bd._local_mode():
            bal = credits_mod.get_balance(uid)
            if bal < 2:
                return JSONResponse({"error": "not enough credits", "needed": 2,
                                     "balance": bal}, status_code=402)
    except Exception:
        pass

    traded = _trade_summary(days)
    user_msg = (
        "FIRM RULES\n"
        f"- starting balance: ${start:,.0f}\n"
        f"- consistency limit: best day must stay under {thr*100:.0f}% of total profit\n"
        f"- balance needed for payout: ${minbal:,.0f}\n"
        f"- a day counts as qualifying at ${daymin:,.0f}+\n"
        f"- {tdays} trading days and {pdays} qualifying days required\n\n"
        "THEIR RECORD\n"
        f"- days logged: {len(profits)}  ({sum(1 for p in profits if p >= daymin)} qualifying)\n"
        f"- daily results: {', '.join(f'${p:,.2f}' for p in profits) or 'none yet'}\n"
        f"{('- how they traded: ' + traded + chr(10)) if traded else ''}"
        f"- total profit: ${total:,.2f}\n"
        f"- best single day: ${best:,.2f}"
        + (f"  ({best/total*100:.1f}% of total)" if total > 0 else "") + "\n"
        f"- current balance: ${start + total:,.2f}\n"
        f"- profit still needed: ${max(gap_cons, gap_bal):,.2f} "
        f"(consistency needs ${gap_cons:,.2f}, balance needs ${gap_bal:,.2f})\n\n"
        "Give them the plan by calling emit_payout_plan."
    )

    try:
        client = bd._get_client()
        resp = client.messages.create(
            model=bd._model(), max_tokens=4000, system=COACH_SYSTEM,
            tools=[COACH_TOOL],
            tool_choice={"type": "tool", "name": COACH_TOOL["name"]},
            messages=[{"role": "user", "content": user_msg}],
        )
    except Exception as exc:
        return JSONResponse({"error": f"Analysis failed: {str(exc)[:200]}"}, status_code=502)

    data = None
    for block in resp.content or []:
        if getattr(block, "type", "") == "tool_use" and block.name == COACH_TOOL["name"]:
            data = block.input
            break
    if not isinstance(data, dict):
        return JSONResponse({"error": "The model returned no plan."}, status_code=502)

    try:
        import credits as credits_mod

        if not bd._local_mode():
            credits_mod.charge(uid, 2)
    except Exception:
        pass

    return {"ok": True, "charged": 2,
            "daily_target": n(data.get("daily_target")),
            "days_needed": int(n(data.get("days_needed"), 0)),
            "max_single_day": n(data.get("max_single_day")),
            "risk_per_trade": n(data.get("risk_per_trade")),
            "assessment": str(data.get("assessment") or "")[:600],
            "steps": [str(x)[:300] for x in (data.get("steps") or [])][:6],
            "warnings": [str(x)[:300] for x in (data.get("warnings") or [])][:5]}


# Instruments the TradingView widget can chart. Far wider than what we can
# ANALYSE — charting only needs TradingView to know the symbol, analysis needs
# real bars on our side — so the two lists are deliberately separate.
BROWSE_SYMBOLS = [
    # majors / minors
    "FX:EURUSD", "FX:GBPUSD", "FX:USDJPY", "FX:USDCHF", "FX:USDCAD", "FX:AUDUSD",
    "FX:NZDUSD", "FX:EURJPY", "FX:EURGBP", "FX:EURCHF", "FX:EURAUD", "FX:EURCAD",
    "FX:EURNZD", "FX:GBPJPY", "FX:GBPCHF", "FX:GBPCAD", "FX:GBPAUD", "FX:GBPNZD",
    "FX:AUDJPY", "FX:AUDNZD", "FX:AUDCAD", "FX:AUDCHF", "FX:CADJPY", "FX:CADCHF",
    "FX:CHFJPY", "FX:NZDJPY", "FX:NZDCAD", "FX:NZDCHF",
    # metals & energy
    "OANDA:XAUUSD", "OANDA:XAGUSD", "TVC:USOIL", "TVC:UKOIL", "TVC:NATGAS",
    # indices
    "OANDA:SPX500USD", "OANDA:NAS100USD", "OANDA:US30USD", "OANDA:DE30EUR",
    "OANDA:UK100GBP", "OANDA:JP225USD", "OANDA:AU200AUD", "OANDA:HK33HKD",
    # crypto
    "BINANCE:BTCUSDT", "BINANCE:ETHUSDT", "BINANCE:SOLUSDT", "BINANCE:XRPUSDT",
    "BINANCE:DOGEUSDT", "BINANCE:ADAUSDT", "BINANCE:AVAXUSDT", "BINANCE:LINKUSDT",
    "BINANCE:BNBUSDT", "BINANCE:MATICUSDT", "BINANCE:DOTUSDT", "BINANCE:LTCUSDT",
    # US equities people actually watch
    "NASDAQ:AAPL", "NASDAQ:MSFT", "NASDAQ:NVDA", "NASDAQ:TSLA", "NASDAQ:AMZN",
    "NASDAQ:META", "NASDAQ:GOOGL", "NYSE:SPY", "AMEX:SPY", "AMEX:QQQ",
]


@analysis_router.get("/browse")
def browse():
    """Everything the chart can display, for the search box. Analysable
    instruments are flagged so the difference is visible rather than discovered
    when the analyse button errors."""
    analysable = {v: k for k, v in TV_SYMBOL.items()}
    seen, out = set(), []
    for tv in BROWSE_SYMBOLS + list(TV_SYMBOL.values()):
        if tv in seen:
            continue
        seen.add(tv)
        out.append({"tv": tv, "label": tv.split(":")[-1],
                    "symbol": analysable.get(tv), "analysable": tv in analysable})
    out.sort(key=lambda x: (not x["analysable"], x["label"]))
    return {"instruments": out}


@analysis_router.get("/bars")
def bars(symbol: str = "", timeframe: str = "H1", limit: int = 160):
    """Recent OHLC for our own chart.

    TradingView's embed cannot be drawn on — plotting shapes needs their licensed
    Charting Library — so levels are rendered on a chart we control, from the same
    bars the analysis used."""
    if symbol not in TV_SYMBOL:
        return JSONResponse({"error": "Unknown instrument."}, status_code=400)
    tf = (timeframe or "H1").upper()
    if tf not in TF_LABEL:
        return JSONResponse({"error": "Unsupported timeframe."}, status_code=400)
    try:
        from engine_core import market
    except Exception as exc:
        return JSONResponse({"error": f"market data unavailable: {exc}"}, status_code=503)
    if market.data_source(symbol, tf).startswith("synthetic"):
        return JSONResponse({"error": "No real data for that instrument/timeframe."},
                            status_code=409)
    try:
        b = market.get_bars(symbol, tf, n_bars=max(40, min(limit, 400)))
    except Exception as exc:
        return JSONResponse({"error": f"could not load bars: {exc}"}, status_code=502)
    n = min(max(40, min(limit, 400)), len(b.close))
    # Coerced to plain floats: the series may be numpy or array.array, and the
    # timestamps may be datetimes, none of which survive JSON encoding. The chart
    # plots by index anyway, so times are not sent at all.
    def series(arr):
        return [float(v) for v in arr[-n:]]

    # How old the newest bar is. A chart quietly showing last week's prices
    # beside a live TradingView chart is worse than showing nothing.
    last_t, age_h = None, None
    try:
        import datetime as _dt

        raw = b.time[-1] if getattr(b, "time", None) is not None and len(b.time) else None
        if raw is not None:
            if hasattr(raw, "timestamp"):
                last_t = float(raw.timestamp())
            elif hasattr(raw, "astype"):
                last_t = float(raw.astype("datetime64[s]").astype("int64"))
            else:
                last_t = float(raw)
            if last_t > 1e11:          # milliseconds
                last_t /= 1000.0
            age_h = round((_dt.datetime.now(_dt.timezone.utc).timestamp() - last_t) / 3600.0, 1)
    except Exception:
        pass

    try:
        return {"symbol": symbol, "timeframe": tf, "count": n,
                "last_bar_ts": last_t, "age_hours": age_h,
                "o": series(b.open), "h": series(b.high),
                "l": series(b.low), "c": series(b.close)}
    except Exception as exc:
        return JSONResponse({"error": f"could not serialise bars: {exc}"}, status_code=500)


@analysis_router.get("/data-status")
def data_status(symbol: str = "EURUSD", timeframe: str = "H1"):
    """Where this instrument's bars come from and when they were last written.

    Our chart is drawn from cached CSVs; TradingView streams a live feed. When
    the two disagree this says which of them is stale, rather than leaving the
    customer to guess which chart to believe."""
    if symbol not in TV_SYMBOL:
        return JSONResponse({"error": "Unknown instrument."}, status_code=400)
    tf = (timeframe or "H1").upper()
    try:
        from engine_core import market
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=503)

    import datetime
    import os.path

    src = market.data_source(symbol, tf)
    path = market._native_path(symbol, tf)
    info = {"symbol": symbol, "timeframe": tf, "source": src, "cached_file": path}
    try:
        if os.path.exists(path):
            mt = os.path.getmtime(path)
            info["file_written"] = datetime.datetime.fromtimestamp(
                mt, datetime.timezone.utc).isoformat(timespec="minutes")
            info["file_age_hours"] = round(
                (datetime.datetime.now(datetime.timezone.utc).timestamp() - mt) / 3600, 1)
            info["rows"] = sum(1 for _ in open(path)) - 1
        else:
            info["file_written"] = None
    except Exception as exc:
        info["stat_error"] = str(exc)
    # The file's mtime is just when Docker copied it, so read the newest row's
    # own timestamp — that is the only honest measure of how current the data is.
    try:
        if os.path.exists(path):
            with open(path) as fh:
                last_line = ""
                for last_line in fh:
                    pass
            info["last_row"] = last_line.strip()[:120]
            stamp = last_line.split(",")[0].strip()
            info["newest_bar"] = stamp
            # Caches now carry the bar's real epoch. Report it as a date and an
            # age — a bare "17000" was a row index and told nobody anything.
            try:
                epoch = float(stamp)
            except ValueError:
                epoch = 0.0
            if epoch > 1e8:
                dt = datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc)
                info["newest_bar"] = dt.strftime("%Y-%m-%dT%H:%M+00:00")
                age = (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds()
                info["data_age_hours"] = round(age / 3600, 1)
                info["data_age_days"] = round(age / 86400, 2)
            elif stamp.replace(".", "", 1).isdigit():
                info["newest_bar"] = f"row {stamp} (no timestamp — cache predates timestamped bars)"
            for fmtstr in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d",
                           "%Y-%m-%dT%H:%M:%S"):
                try:
                    dt = datetime.datetime.strptime(stamp[:19], fmtstr).replace(
                        tzinfo=datetime.timezone.utc)
                    info["data_age_days"] = round(
                        (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds()
                        / 86400, 1)
                    break
                except ValueError:
                    continue
    except Exception as exc:
        info["row_error"] = str(exc)
    try:
        b = market.get_bars(symbol, tf, n_bars=5)
        info["last_close"] = float(b.close[-1])
    except Exception as exc:
        info["bars_error"] = str(exc)
    return info


@analysis_router.post("/refresh")
async def refresh_data(request: Request, payload: dict = Body(default={})):
    """Re-download OHLC so the analysis works on current prices.

    The bundled CSVs are a dated snapshot with no timestamps, so nothing can tell
    how old they are — they simply stop matching the market. This pulls fresh
    bars through the residential proxy, which is also what makes the download
    reachable from this server at all.
    """
    from admin import is_admin

    if not is_admin(request):
        return JSONResponse({"error": "admin only"}, status_code=403)

    syms = payload.get("symbols") or []
    tfs = tuple(payload.get("timeframes") or ("H1", "M15"))
    if not isinstance(syms, list):
        return JSONResponse({"error": "symbols must be a list"}, status_code=400)

    # yfinance uses requests, which honours these; without the proxy the fetch
    # is refused from a datacenter IP exactly as YouTube refuses it.
    proxy = os.environ.get("YTDLP_PROXY", "").strip()
    saved = {}
    if proxy:
        for key in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
            saved[key] = os.environ.get(key)
            os.environ[key] = proxy

    results, errors = {}, {}
    try:
        from engine_core import datafeed

        targets = syms or [s for s in TV_SYMBOL if s in _refreshable()]
        for sym in targets[:40]:
            for tf in tfs:
                try:
                    results[f"{sym}_{tf}"] = datafeed.refresh(sym, tf)
                except Exception as exc:
                    errors[f"{sym}_{tf}"] = str(exc)[:160]
    except Exception as exc:
        return JSONResponse({"error": f"refresh unavailable: {exc}"}, status_code=503)
    finally:
        for key, val in saved.items():
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val

    ok = [k for k, v in results.items() if v]
    return {"ok": True, "refreshed": ok, "failed": [k for k, v in results.items() if not v],
            "errors": errors, "used_proxy": bool(proxy),
            "note": "Instruments that failed keep their previous bars."}


def _refreshable() -> set:
    try:
        from engine_core import datafeed

        return set(getattr(datafeed, "_YF_TICKER", {}) or {})
    except Exception:
        return set()


CHARTIMG_URL = "https://api.chart-img.com/v2/tradingview/advanced-chart"


# chart-img is case-sensitive in a way its own error messages hide: minutes and
# hours must be lowercase ("15m", "4h") while day and above must be uppercase
# ("1D", "1W"). Send "1d" and it answers 422 blaming the *symbol*, which sends
# you looking in the wrong place. Anything unrecognised falls back to 1h rather
# than failing the render.
_CHARTIMG_INTERVALS = {"1m", "3m", "5m", "15m", "30m", "45m",
                       "1h", "2h", "3h", "4h", "1D", "1W", "1M"}


def _chartimg_interval(raw) -> str:
    v = str(raw or "").strip()
    if not v:
        return "1h"
    if v in _CHARTIMG_INTERVALS:
        return v
    # Accept any casing, plus TradingView's own bar codes ("15", "240", "D").
    lower, upper = v.lower(), v.upper()
    if lower in _CHARTIMG_INTERVALS:
        return lower
    if upper in _CHARTIMG_INTERVALS:
        return upper
    return {"15": "15m", "30": "30m", "45": "45m", "60": "1h", "120": "2h",
            "180": "3h", "240": "4h", "D": "1D", "W": "1W", "M": "1M",
            "D1": "1D", "W1": "1W", "H1": "1h", "H2": "2h", "H4": "4h",
            "M15": "15m", "M30": "30m", "M1": "1m", "M5": "5m"}.get(upper, "1h")


def _img_dim(env_key: str, default: int) -> int:
    try:
        return max(1, min(int(os.environ.get(env_key) or default), 2000))
    except (TypeError, ValueError):
        return default


@analysis_router.post("/chart-image")
async def chart_image(request: Request, payload: dict = Body(default={})):
    """Render the real TradingView chart as an image with the levels drawn on it.

    A browser cannot screenshot the TradingView widget — it is a cross-origin
    iframe and the canvas is deliberately tainted — so the render happens
    server-side through chart-img, which draws on genuine TradingView charts.
    Returns the PNG as a data URL so the page can show it directly.

    Needs CHARTIMG_API_KEY. Without it this reports so and the built-in candle
    chart remains the fallback.
    """
    from auth import current_identity

    if current_identity(request) in ("guest", ""):
        return JSONResponse({"error": "Log in first."}, status_code=401)

    key = os.environ.get("CHARTIMG_API_KEY", "").strip()
    if not key:
        return JSONResponse(
            {"error": "TradingView chart images need a CHARTIMG_API_KEY on the Space. "
                      "Until it is set, the built-in candle chart is used instead.",
             "needs_key": True}, status_code=503)

    tv = (payload.get("tv_symbol") or "").strip()
    interval = _chartimg_interval(payload.get("interval"))
    if not tv:
        return JSONResponse({"error": "Missing instrument."}, status_code=400)

    # Entry, stop and targets as horizontal lines in TradingView's own styling.
    lines = []
    for field, label, colour in (("entry", "ENTRY", "rgb(61,225,196)"),
                                 ("stop_loss", "SL", "rgb(244,63,94)"),
                                 ("tp1", "TP1", "rgb(34,197,94)"),
                                 ("tp2", "TP2", "rgb(34,197,94)"),
                                 ("tp3", "TP3", "rgb(34,197,94)")):
        try:
            v = float(payload.get(field))
        except (TypeError, ValueError):
            continue
        # chart-img v2 shape: {name, input:{...}, override:{...}}. A flat
        # {type, price} is rejected with "drawings[n].input must be an object".
        lines.append({
            "name": "Horizontal Line",
            "input": {"price": v, "text": f"{label} {v:g}"},
            "override": {
                "linecolor": colour,
                "linewidth": 2 if field == "entry" else 1,
                "linestyle": 0 if field == "entry" else 2,   # 0 solid, 2 dashed
                "showLabel": True,
                "textcolor": colour,
                "horzLabelsAlign": "right",
                "vertLabelsAlign": "bottom",
                "fontsize": 12,
            },
        })

    # Measured against the live account: this plan renders at most 3 drawings and
    # rejects the whole request at 4 rather than truncating. Entry and stop are
    # never dropped — a chart missing its invalidation level is worse than one
    # missing a target — so targets are trimmed from the furthest back, and the
    # caller is told which were left off.
    max_draw = _img_dim("CHARTIMG_MAX_DRAWINGS", 3)
    omitted = []
    if len(lines) > max_draw:
        keep = [l for l in lines if l["input"]["text"].startswith(("ENTRY", "SL"))]
        targets = [l for l in lines if l not in keep]
        room = max(0, max_draw - len(keep))
        omitted = [l["input"]["text"].split()[0] for l in targets[room:]]
        lines = (keep + targets[:room])[:max_draw]

    body = {"symbol": tv, "interval": interval}
    if lines:
        body["drawings"] = lines
    if os.environ.get("CHARTIMG_RICH") == "1":
        body["theme"] = "dark"
        body["width"] = _img_dim("CHARTIMG_MAX_W", 800)
        body["height"] = _img_dim("CHARTIMG_MAX_H", 600)

    import json as _j
    import urllib.error
    import urllib.request

    req = urllib.request.Request(
        CHARTIMG_URL, data=_j.dumps(body).encode(),
        headers={"x-api-key": key, "Content-Type": "application/json",
                 "Accept": "image/png"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            raw = r.read()
            ctype = (r.headers.get("Content-Type") or "").lower()
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")[:200]
        except Exception:
            pass
        hint = ""
        if "Parameter Limit" in detail:
            hint = (" Your chart-img plan limits how many request parameters are "
                    "allowed. Leave CHARTIMG_RICH unset to send the minimum.")
        elif "Resolution" in detail:
            hint = (" Your chart-img plan caps the image size — set CHARTIMG_MAX_W and "
                    "CHARTIMG_MAX_H to the size your plan allows.")
        elif e.code in (401, 403) and "Resolution" not in detail:
            hint = " Check CHARTIMG_API_KEY and that the plan is active."
        return JSONResponse({"error": f"chart-img returned HTTP {e.code}. {detail}{hint}"},
                            status_code=502)
    except Exception as e:
        return JSONResponse({"error": f"chart-img unreachable: {e}"}, status_code=502)

    if "image" not in ctype:
        return JSONResponse(
            {"error": "chart-img did not return an image: "
                      + raw[:180].decode("utf-8", "replace")}, status_code=502)

    import base64

    import datetime

    return {"ok": True, "image": "data:image/png;base64,"
            + base64.b64encode(raw).decode(), "drawn": len(lines),
            "symbol": tv, "interval": interval, "omitted": omitted,
            "rendered_at": datetime.datetime.now(datetime.timezone.utc)
                           .isoformat(timespec="seconds")}
