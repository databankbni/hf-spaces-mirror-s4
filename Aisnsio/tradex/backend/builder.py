"""
Builder backend — AI trading-strategy generator, wired as a FastAPI router.

Python port of the Strategy Forge TypeScript pipeline (lib/*.ts):
  text|link  ->  StrategySpec (Claude, forced tool call)  ->  platform code.

Exposes `builder_router` (an APIRouter). The orchestrator mounts it in main.py.

Env:
  ANTHROPIC_API_KEY  — Claude key. If unset, mock mode is forced.
  BUILDER_MOCK=1     — force mock mode (canned sample, no API calls, no charge).
  CLAUDE_MODEL       — model id, default "claude-opus-5".
  YTDLP_PROXY        — optional residential proxy for yt-dlp (datacenter IP blocks).
  YTDLP_PATH/FFMPEG_PATH/MAX_FRAMES — media tool overrides.

`anthropic` is imported lazily inside functions so this module imports even when
the SDK isn't installed (mock mode still works).
"""
from __future__ import annotations

import base64
import glob
import json
import os
import re
import subprocess
import tempfile
import time

from fastapi import APIRouter, Body, Header, Request
from fastapi.responses import JSONResponse, StreamingResponse

# Identity now comes from the auth session cookie (not the old X-User header).
try:
    from auth import current_identity as _auth_current_identity  # type: ignore
except Exception:
    _auth_current_identity = None  # type: ignore


def _req_identity(request) -> str:
    if _auth_current_identity is None:
        return "guest"
    try:
        val = _auth_current_identity(request)
        return str(val) if val else "guest"
    except Exception:
        return "guest"

# --- Credits (built by a teammate; guarded so we import even if absent) -------
try:
    from credits import charge, get_balance, InsufficientCredits  # type: ignore
except Exception:  # pragma: no cover - credits module may not exist yet
    charge = None  # type: ignore
    get_balance = None  # type: ignore

    class InsufficientCredits(Exception):  # type: ignore
        """Fallback so except clauses below are always valid."""


CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5")


def _model() -> str:
    """The model this request is building with: the customer's pick if they chose
    one, else the admin default, else the env default."""
    try:
        from admin import request_model
        return request_model()
    except Exception:
        return CLAUDE_MODEL


_ctx_interval = {"v": 0.0}


def _set_interval(v: float) -> None:
    """Customer-chosen seconds between screenshots for this build."""
    _ctx_interval["v"] = float(v or 0)


# YouTube blocks this server's IP, so it needs the proxy. Instagram does not
# block it — but it does bind a session to the IP that created it, so routing a
# Japanese login through a Romanian exit is what makes it refuse access. Proxy
# per platform rather than globally.
PROXY_PLATFORMS = {p.strip().lower() for p in
                   os.environ.get("YTDLP_PROXY_PLATFORMS", "youtube,web").split(",")
                   if p.strip()}


def _proxy_for(platform: str) -> str:
    if not YTDLP_PROXY:
        return ""
    return YTDLP_PROXY if (platform or "").lower() in PROXY_PLATFORMS else ""


def _dl_timeout(via_proxy: bool | None = None) -> int:
    """Seconds allowed for the whole download. Generous when a proxy is carrying
    the bytes, short when a bare datacenter IP is only going to be refused."""
    default = 420 if (via_proxy if via_proxy is not None else bool(YTDLP_PROXY)) else 90
    raw = os.environ.get("DOWNLOAD_TIMEOUT_SEC", "").strip()
    if not raw:
        return default
    try:
        return max(30, int(raw))
    except (TypeError, ValueError):
        return default


def _video_height() -> int:
    """Resolution ceiling for the download. Chart text stays legible at 720p, and
    every step above it is bandwidth the vision model never benefits from — which
    matters most when downloads run through a per-gigabyte proxy."""
    try:
        from admin import ai_settings
        return max(240, min(int(ai_settings().get("video_height") or 720), 1080))
    except Exception:
        return 720


def _frame_limits() -> tuple[float, int]:
    """Sampling interval and hard frame cap. Frame count is the dominant cost of
    a link build, so it is an admin lever rather than a constant."""
    try:
        from admin import ai_settings
        a = ai_settings()
        iv = _ctx_interval["v"] or float(a.get("frame_interval_sec") or 5)
        return iv, int(a.get("max_frames") or 24)
    except Exception:
        return 5.0, 48

builder_router = APIRouter()


# ---------------------------------------------------------------------------
# Prompts & schema (ported from lib/prompts.ts)
# ---------------------------------------------------------------------------
VISION_SYSTEM = (
    "You are a professional trading analyst reviewing screenshots taken from a "
    "trading strategy video.\n"
    "For the given frame, describe ONLY what is concretely visible and relevant to "
    "reconstructing a trading strategy:\n"
    "- Chart type & timeframe if shown (e.g. \"15m candlestick chart\")\n"
    "- Indicators visible (moving averages, RSI, MACD, VWAP, Bollinger Bands, "
    "supply/demand zones, order blocks, Fibonacci, etc.) with any visible settings\n"
    "- Drawn levels, trendlines, entry/exit arrows, stop-loss/take-profit markers\n"
    "- Any on-screen text, annotations, or numbers relevant to rules\n"
    "Be concise (2-4 sentences). If the frame is a talking-head, slide, or unrelated, "
    "say so briefly. Never invent indicators that are not visible."
)

STRATEGY_SYSTEM = (
    "You are a quantitative trading engineer. You are given (1) the transcript of a "
    "trading strategy video and (2) analyst notes describing screenshots from that "
    "video.\n"
    "Your job is to reconstruct the strategy as a precise, unambiguous specification "
    "that a programmer could implement without watching the video.\n\n"
    "Rules:\n"
    "- Base every rule on evidence from the transcript or screenshots. Where the source "
    "is vague, make a reasonable, clearly-flagged assumption and add it to "
    "\"assumptions\".\n"
    "- Prefer concrete, codable conditions (\"EMA(9) crosses above EMA(21)\") over vague "
    "language (\"when momentum looks strong\").\n"
    "- Include exact indicator parameters when stated; otherwise pick sensible defaults "
    "and flag them.\n"
    "- Set \"confidence\" between 0 and 1 reflecting how completely the source defined "
    "the rules.\n"
    "- A strategy is only usable if it says when to get IN and when to get OUT. "
    "\"entryLong\" must never be empty. If the source only ever discusses buying, "
    "derive the mirror-image short rules and flag that in \"assumptions\"; if the "
    "strategy is genuinely long-only, say so in \"assumptions\" and still give a "
    "complete exit. \"exit\", \"stopLoss\" and \"takeProfit\" must all be filled in "
    "with concrete, codable rules — never \"discretionary\", \"use judgement\" or "
    "\"as discussed\". Where the source is silent, choose a conventional default "
    "(for example a swing-low stop and a 2R target) and record it as an assumption.\n"
    "- Output MUST be returned by calling the provided tool. Do not write prose outside "
    "the tool call."
)

STRATEGY_TOOL = {
    "name": "emit_strategy_spec",
    "description": "Return the reconstructed trading strategy as a structured specification.",
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Short strategy name"},
            "summary": {"type": "string", "description": "2-3 sentence plain-English summary"},
            "marketType": {"type": "string", "description": "Forex, Futures, Crypto, Stocks, etc."},
            "timeframe": {"type": "string", "description": "Primary timeframe, e.g. 5m, 15m, 1H"},
            "session": {"type": "string", "description": "Trading session/time filter if any"},
            "indicators": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                        "params": {"type": "string"},
                        "role": {"type": "string"},
                    },
                    "required": ["name", "params", "role"],
                },
            },
            "entryLong": {"type": "array", "items": {"type": "string"}, "description": "Ordered long-entry conditions (ALL must be true)"},
            "entryShort": {"type": "array", "items": {"type": "string"}, "description": "Ordered short-entry conditions (ALL must be true)"},
            "exit": {"type": "array", "items": {"type": "string"}, "description": "Exit conditions besides SL/TP"},
            "stopLoss": {"type": "string", "description": "Stop-loss rule"},
            "takeProfit": {"type": "string", "description": "Take-profit rule"},
            "riskManagement": {"type": "string", "description": "Position sizing / risk per trade"},
            "filters": {"type": "array", "items": {"type": "string"}, "description": "Additional filters (trend, session, volatility)"},
            "confidence": {"type": "number"},
            "assumptions": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "name", "summary", "marketType", "timeframe", "indicators",
            "entryLong", "entryShort", "exit", "stopLoss", "takeProfit",
            "riskManagement", "filters", "confidence", "assumptions",
        ],
    },
}

TARGET_GUIDE = {
    "pine": {
        "language": "pinescript",
        "ext": ".pine",
        "guide": (
            "Write a complete, compilable TradingView **Pine Script v6 strategy** "
            "(`//@version=6` + `strategy(...)`). Use v6 syntax and conventions.\n"
            "- Declare all indicators with ta.* functions and configurable inputs via input.*().\n"
            "- Implement long & short entries with strategy.entry, and exits with strategy.exit "
            "(stop/limit) plus any rule-based exits.\n"
            "- Use strategy.percent_of_equity or a risk input for sizing.\n"
            "- Add plots for key indicators.\n"
            "- MANDATORY BUY/SELL SIGNALS: plot a distinct marker on every entry and "
            "every exit so the user can see the trade on the chart — "
            "`plotshape(longEntry, title=\"BUY\", style=shape.labelup, location=location.belowbar, "
            "color=color.new(color.green,0), text=\"BUY\", textcolor=color.white)` and the "
            "mirror `shape.labeldown` above the bar for SELL, plus markers for exits. "
            "Also emit `alertcondition(longEntry, title=\"BUY\", message=\"BUY signal\")` and "
            "the SELL equivalent so the user can wire TradingView alerts. A strategy with "
            "no visible buy/sell markers is incomplete — never omit them.\n"
            "- LEVELS MUST BE LIVE, NOT FROZEN: every line the strategy draws — entry, "
            "stop, target, support/resistance, channels — must be a recalculated series "
            "that tracks the chart as it scrolls and as new bars print. Use `plot(...)` "
            "of a series, or `line.new(...)` with `xloc.bar_index` kept up to date via "
            "`line.set_xy1`/`line.set_xy2` and `extend.right`, so the level follows price. "
            "Never anchor a level with a hardcoded `hline` at a fixed number or a drawing "
            "pinned to one bar — it will sit still while the chart moves under it.\n"
            "- Include a header comment with the strategy name, source URL, and a DISCLAIMER that "
            "it is auto-generated and must be backtested.\n"
            "\nCRITICAL — these MUST hold or the script will not compile; double-check them:\n"
            "1. Call EVERY `ta.*` function (ta.valuewhen, ta.crossover, ta.crossunder, ta.barssince, "
            "ta.highest, ta.lowest, ta.sma, ta.ema, ta.rsi, ta.atr, etc.) UNCONDITIONALLY at the "
            "top level of the script, assigning the result to a variable. NEVER call a ta.* function "
            "inside an `if`/`for`/`while` block, a ternary `?:`, or a function body — Pine requires "
            "them evaluated on every bar (warning CW10003). Compute them once at top level, then use "
            "the stored VARIABLE inside your conditions.\n"
            "2. Commission constants are ONLY: `strategy.commission.percent`, "
            "`strategy.commission.cash_per_order`, or `strategy.commission.cash_per_contract`. "
            "There is NO `strategy.commission.per_order`.\n"
            "3. Use only REAL v6 built-in identifiers — do not invent namespaced constants. When "
            "unsure of an exact name, use the plainest documented form.\n"
            "4. Every variable is declared before use; series vs simple types are consistent; "
            "`strategy.entry`/`strategy.exit`/`strategy.close` use string IDs."
        ),
    },
    "ninjatrader": {
        "language": "csharp",
        "ext": ".cs",
        "guide": (
            "Write a complete **NinjaTrader 8 NinjaScript strategy** in C# "
            "(namespace NinjaTrader.NinjaScript.Strategies).\n"
            "- Override OnStateChange (State.SetDefaults / State.Configure) and OnBarUpdate.\n"
            "- Declare indicators (EMA, RSI, etc.) as fields, initialize in State.DataLoaded.\n"
            "- Use EnterLong/EnterShort, SetStopLoss/SetProfitTarget (CalculationMode.Ticks or Price).\n"
            "- MANDATORY BUY/SELL SIGNALS: on every entry and exit call Draw.ArrowUp / "
            "Draw.ArrowDown (or Draw.Text) so the trade is visible on the chart, and "
            "Print() a line naming the signal, direction, price and time. A strategy the "
            "user cannot see firing is incomplete.\n"
            "- Guard with CurrentBar < BarsRequiredToTrade.\n"
            "- LEVELS MUST BE LIVE, NOT FROZEN: draw stops, targets and any "
            "support/resistance with Draw.Line/Draw.Ray using bars-ago anchors and "
            "recompute them in OnBarUpdate so they travel with the chart. Never pin a "
            "level to one absolute price or a single fixed bar.\n"
            "- Expose parameters with [NinjaScriptProperty] and [Range]/[Display] attributes.\n"
            "- Include a header comment with strategy name, source URL, and an auto-generated DISCLAIMER."
        ),
    },
    "mt5": {
        "language": "mql5",
        "ext": ".mq5",
        "guide": (
            "Write a complete **MetaTrader 5 Expert Advisor** in MQL5.\n"
            "- #property directives, input parameters for all settings.\n"
            "- Create indicator handles in OnInit (iMA, iRSI, etc.), release in OnDeinit.\n"
            "- In OnTick: copy indicator buffers, evaluate entry/exit, use CTrade (from <Trade/Trade.mqh>) for orders.\n"
            "- Implement stop-loss/take-profit in points, and a risk-based lot size helper.\n"
            "- Guard against multiple positions per symbol and check trade allowed.\n"
            "- MANDATORY BUY/SELL SIGNALS: on every entry and exit draw an arrow with "
            "ObjectCreate(OBJ_ARROW_BUY / OBJ_ARROW_SELL) at the signal bar and Print() a "
            "line naming the signal, direction, price and time, so the user can see and "
            "audit each trade. A strategy the user cannot see firing is incomplete.\n"
            "- LEVELS MUST BE LIVE, NOT FROZEN: draw stops, targets and any "
            "support/resistance as OBJ_TREND / OBJ_HLINE objects whose coordinates you "
            "update on each new bar (ObjectMove / OBJ_TREND with ray_right) so they follow "
            "the chart. Never create an object once at a fixed price and leave it.\n"
            "- Include a header comment block with strategy name, source URL, and an auto-generated DISCLAIMER."
        ),
    },
}

PLATFORM_NAME = {
    "pine": "TradingView (Pine Script v6)",
    "ninjatrader": "NinjaTrader 8 (NinjaScript / C#)",
    "mt5": "MetaTrader 5 (MQL5, compiled in MetaEditor)",
}


def _pine_kb(target: str) -> str:
    """The Pine v6 knowledge base, injected into every Pine prompt (empty otherwise)."""
    if target != "pine":
        return ""
    try:
        from pine_kb import pine_kb_prompt
        return "\n" + pine_kb_prompt() + "\n"
    except Exception:
        return ""


SIGNAL_CONTRACT = (
    "\n\nNON-NEGOTIABLE SIGNAL CONTRACT — apply this to every strategy you write:\n"
    "1. The signal must EXECUTE, not just decorate. Every buy and sell condition has to "
    "place and manage a real order through the platform's order API "
    "(strategy.entry/strategy.exit, EnterLong/EnterShort with SetStopLoss/SetProfitTarget, "
    "or CTrade). Drawing an arrow without an order is a picture, not a strategy.\n"
    "2. The same condition must ALSO be exposed for automation — a TradingView "
    "alertcondition with a message payload, or a Print/log line naming the signal, "
    "direction, price and time — so the user can route it to alerts, a webhook or a "
    "broker bridge.\n"
    "3. And it must be VISIBLE on the chart: a labelled BUY/SELL marker at entry and a "
    "marker at exit.\n"
    "All three are required together. One condition drives the order, the alert and the "
    "marker — never compute them separately, or they will disagree with each other.\n"
    "4. Exits are as mandatory as entries: stop loss, target, and any rule-based exit must "
    "be coded, not left to the trader.\n"
    "5. FILTERS MUST NOT SILENTLY BLOCK EVERY TRADE. This is the most common way a "
    "generated strategy appears broken: it compiles, runs, and never fires, with nothing "
    "on screen explaining why. Therefore:\n"
    "   a. Any filter that can gate out all trades — liquidity or volume minimums, "
    "relative-volume, ATR or price floors, session windows, cross-sectional ranking "
    "proxies — MUST have its own on/off input, and MUST default to OFF unless the "
    "strategy is meaningless without it.\n"
    "   b. NEVER let missing data silently produce a zero position size. If a sizing input "
    "depends on volume, average volume, or any feed a symbol may not provide, guard it: "
    "when the data is unavailable, fall back to a usable default size rather than "
    "nz(...) -> 0, which yields qty 0 and no trades on every symbol without that feed.\n"
    "   c. Include a STATUS TABLE on the chart (Pine: table.new in the top-right, updated "
    "on the last bar; MQL5/NinjaScript: a comment block or Print on each bar) listing every "
    "gate and whether it currently passes, plus the computed position size. The user must be "
    "able to see at a glance which condition is stopping the trade.\n"
    "   d. If the strategy only works on a specific timeframe or session, detect that and "
    "say so on the chart — for example a visible warning when the chart timeframe cannot "
    "contain the opening range the strategy needs.\n"
)


def _codegen_system(target: str) -> str:
    kb = _pine_kb(target)
    return (
        "You are an expert algorithmic-trading developer. Convert the given strategy "
        "specification into production-quality, COMPILABLE code for the requested platform.\n"
        f"{TARGET_GUIDE[target]['guide']}\n"
        f"{SIGNAL_CONTRACT}\n"
        f"{kb}"
        "Follow the spec's rules faithfully. Where the spec is ambiguous, choose a safe, "
        "conventional implementation and note it in a comment.\n"
        "Return ONLY the code inside a single fenced code block. No explanation before or after."
    )


def _tp_block(tp_levels: int) -> str:
    """Instructions for scaled take-profits. One level is a single full exit;
    more than one means the position is closed in parts, which needs explicit
    per-level sizing or the platform will close everything at TP1."""
    n = max(1, min(int(tp_levels or 1), 5))
    if n == 1:
        return ("TAKE-PROFIT: exactly one take-profit level, closing the whole position, "
                "plus a stop loss. Expose both as inputs.\n")
    share = round(100.0 / n)
    return (
        f"TAKE-PROFIT: {n} SEPARATE take-profit levels, TP1..TP{n}.\n"
        f"- Expose every level as its own input (distance in price/points/ATR multiples, "
        f"and the percentage of the position it closes). Default to roughly {share}% of "
        f"the position per level so they sum to 100%.\n"
        "- Each level must close only ITS share and leave the rest of the position open — "
        "use the platform's partial-close mechanism (Pine: strategy.exit with qty_percent "
        "per level; MQL5: CTrade.PositionClosePartial with a computed lot; NinjaScript: "
        "per-entry quantities with ExitLongLimit/ExitShortLimit). A single exit call that "
        "closes everything at TP1 is wrong.\n"
        "- After TP1 is hit, move the stop to break-even, then trail it to the last filled "
        "TP as later levels fill.\n"
        "- Plot every TP level and the stop as live lines, and mark each partial fill.\n"
    )


def _codegen_user(spec: dict, source_url: str, target: str, tp_levels: int = 1) -> str:
    return (
        f"SOURCE URL: {source_url}\n"
        f"TARGET PLATFORM: {target}\n\n"
        f"{_tp_block(tp_levels)}\n"
        "STRATEGY SPECIFICATION (JSON):\n"
        f"{json.dumps(spec, indent=2)}\n\n"
        f"Produce the {TARGET_GUIDE[target]['language']} code now."
    )


# What a working strategy must contain per platform: something that opens a
# position, something that closes it, and something that renders the signal.
_SIGNAL_MARKERS = {
    "pine": {
        "entry":  ["strategy.entry"],
        "exit":   ["strategy.exit", "strategy.close"],
        "visual": ["plotshape", "plotchar", "label.new"],
        "alert":  ["alertcondition", "alert("],
    },
    "mt5": {
        "entry":  ["Buy(", "Sell(", "PositionOpen", "OrderSend"],
        "exit":   ["PositionClose", "SL", "StopLoss"],
        "visual": ["ObjectCreate", "Print("],
        "alert":  ["Print(", "Alert("],
    },
    "ninjatrader": {
        "entry":  ["EnterLong", "EnterShort"],
        "exit":   ["ExitLong", "ExitShort", "SetStopLoss", "SetProfitTarget"],
        "visual": ["Draw.", "Print("],
        "alert":  ["Print(", "Alert("],
    },
}


def _missing_signals(code: str, target: str) -> list[str]:
    """Which parts of the signal contract this code does not satisfy."""
    marks = _SIGNAL_MARKERS.get(target)
    if not marks or not code:
        return []
    missing = []
    for part, needles in marks.items():
        if not any(n in code for n in needles):
            missing.append(part)
    return missing


# A status readout is what turns "it does nothing" into "the RVOL filter is off".
_STATUS_MARKERS = {
    "pine": ["table.new", "table.cell"],
    "mt5": ["Comment(", "Print("],
    "ninjatrader": ["Draw.TextFixed", "Print("],
}


def _has_status_readout(code: str, target: str) -> bool:
    return any(n in (code or "") for n in _STATUS_MARKERS.get(target, []))


def _repair_signals(code: str, target: str, spec: dict, client, tp_levels: int = 1) -> tuple[str, list[str]]:
    """A prompt asking for buy/sell signals is not a guarantee of them. Check the
    generated code and, if the trading parts are absent, make one targeted pass to
    add them — this is the difference between a strategy that fires and a script
    that only draws."""
    missing = _missing_signals(code, target)
    if not missing:
        if not _has_status_readout(code, target):
            return code, ["No on-chart status readout — if this never trades, you cannot "
                          "see which filter is blocking it. Use REVISE WITH AI and ask for "
                          "a status table showing each filter and the position size."]
        return code, []
    human = {"entry": "orders that OPEN a position",
             "exit": "orders that CLOSE it, with stop loss and take profit",
             "visual": "visible BUY/SELL markers on the chart",
             "alert": "an alert or log line for each signal"}
    want = "; ".join(human[m] for m in missing)
    try:
        resp = client.messages.create(
            model=_model(),
            max_tokens=16000,
            system=(
                f"You are an expert {TARGET_GUIDE[target]['language']} developer for "
                f"{PLATFORM_NAME[target]}. The script you are given does not actually "
                f"trade. Add what is missing, change nothing else, keep it compilable.\n"
                f"{SIGNAL_CONTRACT}\n"
                f"{_tp_block(tp_levels)}"
                "Return ONLY the complete corrected code in one fenced code block."
            ),
            messages=[{"role": "user", "content":
                       f"MISSING: {want}\n\nCODE:\n```\n{code}\n```"}],
        )
        fixed = _extract_code_block(_text_from(resp))
        if fixed and not _missing_signals(fixed, target):
            return fixed, [f"Added missing trading logic: {want}."]
        if fixed:
            still = _missing_signals(fixed, target)
            return fixed, [f"Signal repair ran; still unverified: {', '.join(still)}."]
    except Exception:
        pass
    return code, [f"WARNING — this script may not fire trades: missing {want}."]


def _fix_system(target: str) -> str:
    return (
        f"You are an expert {TARGET_GUIDE[target]['language']} developer fixing a strategy "
        f"for {PLATFORM_NAME[target]}.\n"
        "The user will paste their code and the EXACT error their platform's compiler "
        "reported. Correct only what is needed to make it compile and run, preserving the "
        "trading logic and overall structure. If the error is vague or truncated, fix the "
        "most likely cause and leave everything else intact.\n"
        f"{TARGET_GUIDE[target]['guide']}\n"
        f"{SIGNAL_CONTRACT}\n"
        f"{_pine_kb(target)}"
        "Return ONLY the corrected, complete code in a single fenced code block — no "
        "explanation before or after."
    )


def _fix_user(target: str, code: str, error_text: str) -> str:
    return (
        f"PLATFORM: {PLATFORM_NAME[target]}\n\n"
        "=== COMPILER / PLATFORM ERROR ===\n"
        f"{error_text[:4000]}\n\n"
        "=== CURRENT CODE ===\n"
        "```\n"
        f"{code[:24000]}\n"
        "```\n\n"
        f"Return the full corrected {TARGET_GUIDE[target]['language']} code."
    )


def _revise_system(target: str) -> str:
    return (
        f"You are an expert {TARGET_GUIDE[target]['language']} developer refining a trading "
        f"strategy for {PLATFORM_NAME[target]}.\n"
        "The user will paste their current strategy code and describe a change they want — "
        "e.g. add a filter, change a parameter, add a trailing stop, expose a value as an input, "
        "adjust the exits, add a session/time filter. Apply EXACTLY that change, keep everything "
        "else intact and working, and keep the result compilable.\n"
        f"{TARGET_GUIDE[target]['guide']}\n"
        f"{SIGNAL_CONTRACT}\n"
        f"{_pine_kb(target)}"
        "Return ONLY the full updated code in a single fenced code block — no explanation."
    )


def _revise_user(target: str, code: str, request_text: str) -> str:
    return (
        f"PLATFORM: {PLATFORM_NAME[target]}\n\n"
        "=== REQUESTED CHANGE ===\n"
        f"{request_text[:4000]}\n\n"
        "=== CURRENT CODE ===\n"
        "```\n"
        f"{code[:24000]}\n"
        "```\n\n"
        f"Return the full updated {TARGET_GUIDE[target]['language']} code with the change applied."
    )


def _target_meta(target: str, strategy_name: str) -> dict:
    safe = re.sub(r"[^A-Za-z0-9]+", "_", strategy_name or "")
    safe = safe.strip("_") or "Strategy"
    return {"language": TARGET_GUIDE[target]["language"], "filename": f"{safe}{TARGET_GUIDE[target]['ext']}"}


# ---------------------------------------------------------------------------
# Claude client (lazy) + helpers
# ---------------------------------------------------------------------------
_client = None


def _remember(user: str, spec, codes, mode: str, source: str, targets: list,
              model: str = "", complexity: str = "", credits: int = 0) -> str | None:
    """Save a finished build to the user's history. Best-effort — the customer
    already has their code, so a history failure must not surface as an error."""
    try:
        from history import save_build
        code_map = {}
        for c in (codes or []):
            if isinstance(c, dict) and c.get("target"):
                code_map[c["target"]] = c.get("code") or ""
        return save_build(user, spec=spec or {}, code=code_map, mode=mode,
                          source=source, targets=targets, model=model,
                          complexity=complexity, credits=credits)
    except Exception:
        return None


def _tag(action: str, user: str, model: str = "", complexity: str = "") -> None:
    """Label the calls this request is about to make, and pin the model it runs
    on. Best-effort — a missing admin module must not stop a build."""
    try:
        from admin import (set_context, set_request_model, resolve_model,
                           set_request_effort, resolve_complexity, COMPLEXITY_TIERS)
        set_context(action, user or "guest")
        set_request_model(resolve_model(model))
        set_request_effort(COMPLEXITY_TIERS[resolve_complexity(complexity)]["effort"])
    except Exception:
        pass


def _price(action: str, targets: int, frame_interval: float = 0, model: str = "",
           complexity: str = "") -> int:
    """What to charge for this exact request — the same number the UI quoted, so
    a customer is never billed more than the figure they agreed to."""
    try:
        from admin import quote_credits, frames_for
        frames = frames_for(frame_interval) if action == "build_link" else None
        return quote_credits(action, max(1, targets), frames, model, complexity)
    except Exception:
        return 10 if action == "build_link" else 5


def _get_client():
    global _client
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set. Set it, or run with BUILDER_MOCK=1 for sample data."
        )
    if _client is None:
        from anthropic import Anthropic  # lazy import

        _client = _Tracked(Anthropic(api_key=key))
    return _client


class _Tracked:
    """Transparent wrapper that logs every completed call's token usage.

    Wrapping the client once means accounting can never be forgotten at a new
    call site — which is exactly how cost tracking rots. Everything except
    messages.create passes straight through."""

    def __init__(self, inner):
        self._inner = inner
        self.messages = _TrackedMessages(inner.messages)

    def __getattr__(self, name):
        return getattr(self._inner, name)


# Retry budget for a busy provider. Three attempts over ~35s: long enough to
# ride out an overload spike, short enough that a customer is not left staring
# at a progress bar for a minute of pure waiting.
_LLM_RETRIES = 3
_LLM_BACKOFF = (5, 12, 20)

_TRANSIENT_MARKERS = (
    "overloaded", "rate_limit", "rate limit", "429", "529", "503", "502",
    "timeout", "timed out", "connection reset", "temporarily unavailable",
)


def _is_transient(exc: Exception) -> bool:
    """Whether retrying this could plausibly succeed. Matches on the message
    rather than the exception class because the SDK surfaces provider status
    codes through several different types."""
    status = getattr(exc, "status_code", None)
    if status in (408, 429, 500, 502, 503, 529):
        return True
    text = f"{exc.__class__.__name__}: {exc}".lower()
    return any(m in text for m in _TRANSIENT_MARKERS)


def humanise_model_error(exc) -> str:
    """A sentence the customer can act on, instead of a raw provider payload.

    "Error code: 529 - {'type': 'error', ...}" tells a trader nothing and reads
    like the product is broken, when the honest answer is usually "busy, try
    again" or "the account needs topping up"."""
    text = f"{exc}"
    low = text.lower()
    if "overloaded" in low or "529" in low:
        return ("The AI provider is overloaded right now. Nothing was charged — "
                "try again in a minute.")
    if "rate_limit" in low or "rate limit" in low or "429" in low:
        return ("Too many requests are in flight. Nothing was charged — wait a "
                "moment and try again.")
    if "credit balance" in low or "insufficient" in low or "quota" in low:
        return ("The platform's AI account needs topping up — this is on us, not "
                "you, and you were not charged. Please let support know.")
    if "authentication" in low or "api key" in low or "401" in low:
        return ("The platform's AI credentials are not working. You were not "
                "charged. Please let support know.")
    if "timeout" in low or "timed out" in low:
        return ("The model took too long to answer. Nothing was charged — try "
                "again, or pick a lighter model.")
    return "The build could not be completed: " + text[:180]


class _TrackedMessages:
    def __init__(self, inner):
        self._inner = inner

    def create(self, *args, **kwargs):
        # Apply the request's complexity tier once, here, so every call site
        # inherits it and none can drift. An explicit output_config wins.
        if "output_config" not in kwargs:
            try:
                from admin import request_effort, supports_effort
                # Sending effort to a model that does not accept it is a hard 400
                # that kills the build, so only set it where it is supported.
                if supports_effort(kwargs.get("model") or ""):
                    kwargs["output_config"] = {"effort": request_effort()}
            except Exception:
                pass
        # Overload and rate-limit are transient and common: the provider is busy,
        # not wrong. A build is minutes of work the customer is waiting on, so
        # losing it to a 529 that would have succeeded 20 seconds later is the
        # single cheapest failure to eliminate. Retried here, once, at the only
        # place every call site funnels through.
        resp = None
        last = None
        for attempt in range(_LLM_RETRIES + 1):
            try:
                resp = self._inner.create(*args, **kwargs)
                break
            except Exception as exc:
                last = exc
                if attempt >= _LLM_RETRIES or not _is_transient(exc):
                    raise
                time.sleep(_LLM_BACKOFF[min(attempt, len(_LLM_BACKOFF) - 1)])
        if resp is None:                       # unreachable; belt and braces
            raise last if last else RuntimeError("the model call produced no response")

        try:
            from admin import record_usage
            record_usage(kwargs.get("model") or "", getattr(resp, "usage", None))
        except Exception:
            pass          # accounting must never break a build the customer paid for
        return resp

    def __getattr__(self, name):
        return getattr(self._inner, name)


def _text_from(resp) -> str:
    parts = [b.text for b in resp.content if getattr(b, "type", None) == "text"]
    return "\n".join(parts)


def _tool_input(resp, tool_name: str) -> dict:
    for b in resp.content:
        if getattr(b, "type", None) == "tool_use" and b.name == tool_name:
            return b.input  # already a JSON-safe dict
    raise RuntimeError("Model did not return a strategy spec.")


def _extract_code_block(text: str) -> str:
    # Cleanly-closed fence: take its contents.
    m = re.search(r"```[a-zA-Z0-9_+-]*[ \t]*\n([\s\S]*?)```", text)
    if m:
        return m.group(1).strip()
    # Fallback: strip a leading fence line and any trailing fence even if the
    # model left it unbalanced or added a trailing space after the language tag.
    t = text.strip()
    t = re.sub(r"^```[a-zA-Z0-9_+-]*[ \t]*\r?\n?", "", t)
    t = re.sub(r"\r?\n?```[ \t]*$", "", t)
    return t.strip()


def _json_safe(obj):
    """Coerce any nested SDK objects to plain JSON types."""
    return json.loads(json.dumps(obj, default=str))


# ---------------------------------------------------------------------------
# Analysis (ported from lib/claude.ts)
# ---------------------------------------------------------------------------
def analyze_frames(frames: list) -> list:
    """Annotate each frame dict with a vision note. Runs the vision calls
    concurrently (bounded) so dense every-5s sampling stays fast."""
    if not frames:
        return frames
    c = _get_client()

    def _one(f):
        try:
            resp = c.messages.create(
                model=_model(),
                max_tokens=2000,
                system=VISION_SYSTEM,
                messages=[{
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {"type": "base64",
                                                      "media_type": f["mediaType"],
                                                      "data": f["dataBase64"]}},
                        {"type": "text",
                         "text": f"This is frame #{f['index']} at ~{f['timestampSec']}s. Describe it."},
                    ],
                }],
            )
            f["note"] = _text_from(resp).strip()
        except Exception as e:  # keep going; a failed frame shouldn't kill the run
            f["note"] = f"(vision failed: {e})"
        return f

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(_one, frames))
    return frames


def extract_strategy(ingest: dict) -> dict:
    """Reconstruct a StrategySpec from transcript + frame notes via a forced tool call."""
    c = _get_client()
    frame_notes = "\n".join(
        f"- [{f.get('timestampSec')}s] {f.get('note') or '(no note)'}" for f in ingest["frames"]
    )
    transcript = ingest.get("transcript") or ""
    user_text = (
        f"SOURCE: {ingest['sourceUrl']}\n"
        f"TITLE: {ingest.get('title') or '(unknown)'}\n\n"
        f"=== TRANSCRIPT ({ingest.get('transcriptSource')}) ===\n"
        f"{transcript[:24000] if transcript else '(no transcript available)'}\n\n"
        "=== SCREENSHOT ANALYST NOTES ===\n"
        f"{frame_notes or '(no screenshots)'}\n\n"
        "Reconstruct the trading strategy by calling emit_strategy_spec."
    )
    resp = c.messages.create(
        model=_model(),
        max_tokens=16000,
        system=STRATEGY_SYSTEM,
        tools=[STRATEGY_TOOL],
        tool_choice={"type": "tool", "name": STRATEGY_TOOL["name"]},
        messages=[{"role": "user", "content": user_text}],
    )
    return _tool_input(resp, STRATEGY_TOOL["name"])


def extract_strategy_from_text(description: str) -> dict:
    """Build a StrategySpec directly from a plain-English description."""
    c = _get_client()
    user_text = (
        "A trader described this strategy in plain English. Reconstruct it as a precise, "
        "codable specification by calling emit_strategy_spec. Where the description is silent "
        "(indicator params, sessions, sizing), choose sensible, conventional defaults and list "
        'each one in "assumptions".\n\n'
        "=== STRATEGY DESCRIPTION ===\n"
        f"{description[:12000]}"
    )
    resp = c.messages.create(
        model=_model(),
        max_tokens=16000,
        system=STRATEGY_SYSTEM,
        tools=[STRATEGY_TOOL],
        tool_choice={"type": "tool", "name": STRATEGY_TOOL["name"]},
        messages=[{"role": "user", "content": user_text}],
    )
    return _tool_input(resp, STRATEGY_TOOL["name"])


def _finalize_pine(code: str, client) -> tuple[str, list[str]]:
    """Lint generated Pine against the v6 KB: auto-fix mechanical mistakes, and if
    structural problems remain, ask the model to correct just those once. This is the
    net that stops broken Pine reaching the user. Returns (code, notes)."""
    try:
        from pine_kb import lint_pine, PINE_V6_KB
    except Exception:
        return code, []
    code, fixes, warns = lint_pine(code)
    notes: list[str] = []
    if fixes:
        notes.append("Auto-fixed: " + "; ".join(fixes))
    if warns and client is not None:
        try:
            resp = client.messages.create(
                model=_model(), max_tokens=16000,
                system=("You are a Pine Script v6 expert. Fix ONLY the listed compile problems, "
                        "preserving all trading logic. Return ONLY the full corrected code in one "
                        "fenced block.\n" + PINE_V6_KB),
                messages=[{"role": "user", "content":
                    "PROBLEMS TO FIX:\n- " + "\n- ".join(warns) +
                    "\n\nCODE:\n```pine\n" + code[:24000] + "\n```"}],
            )
            fixed = _extract_code_block(_text_from(resp))
            if fixed and len(fixed) > 40:
                code, _f2, _w2 = lint_pine(fixed)
                notes.append("AI-corrected " + str(len(warns)) + " issue(s) before returning")
        except Exception:
            pass
    return code, notes


# Structural faults that mean the file cannot compile, whatever else is right.
# These are checked because the failure mode in practice is not a subtle syntax
# error — it is a file that stops mid-statement because generation ran out of
# room, and then gets handed to a customer as a finished strategy.
_BLOCK_LANGS = {"mt5", "ninjatrader"}


def code_defects(code: str, target: str) -> list[str]:
    """Reasons this file will not compile. Empty means structurally sound."""
    if not code or not code.strip():
        return ["the file is empty"]
    bad = []
    if code.count("{") != code.count("}") and target in _BLOCK_LANGS:
        bad.append(f"unbalanced braces ({code.count('{')} open, {code.count('}')} closed) "
                   "— the file is cut off")
    if code.count("(") != code.count(")"):
        bad.append("unbalanced parentheses — the file is cut off")

    # A file that ends mid-statement is the signature of a truncated generation.
    tail = code.rstrip()
    last = tail.splitlines()[-1].strip() if tail.splitlines() else ""
    if last.endswith(("=", "+", "-", ",", "&&", "||", "(")) or last.endswith("=="):
        bad.append(f"ends mid-statement ({last[-40:]!r}) — the file is cut off")

    if target == "mt5":
        for handler in ("OnInit", "OnTick"):
            if handler not in code:
                bad.append(f"no {handler}() — an EA without it does nothing")
        # Creating indicator handles and never reading them is the exact shape a
        # truncated MQL5 file takes: setup present, logic missing.
        handles = len(re.findall(r"\bi(?:MA|RSI|ATR|MACD|Stochastic|CCI|Bands)\s*\(", code))
        if handles and "CopyBuffer" not in code:
            bad.append(f"{handles} indicator handle(s) created but never read with "
                       "CopyBuffer — the trading logic is missing")
        if not re.search(r"\.(Buy|Sell|PositionOpen|BuyLimit|SellLimit|BuyStop|SellStop)\s*\(",
                         code) and "OrderSend" not in code:
            bad.append("no order is ever placed")
    elif target == "ninjatrader":
        for needle, why in (("OnStateChange", "no OnStateChange() — NinjaTrader cannot configure it"),
                            ("OnBarUpdate", "no OnBarUpdate() — the strategy never evaluates")):
            if needle not in code:
                bad.append(why)
    elif target == "pine":
        if not re.search(r"^//@version=", code, re.M):
            bad.append("no //@version tag")
        if not re.search(r"^(strategy|indicator)\s*\(", code, re.M):
            bad.append("no strategy() or indicator() declaration")
    return bad


def _generate_one(c, spec, source_url, target, tp_levels, max_tokens):
    """One code-generation call. Returns (code, hit_cap)."""
    resp = c.messages.create(
        model=_model(),
        max_tokens=max_tokens,
        system=_codegen_system(target),
        messages=[{"role": "user", "content": _codegen_user(spec, source_url, target, tp_levels)}],
    )
    return _extract_code_block(_text_from(resp)), getattr(resp, "stop_reason", "") == "max_tokens"


def _continue_code(c, target: str, partial: str) -> str:
    """Ask for the rest of a file that ran out of room, and splice it on.

    Continuing beats regenerating: the customer has already waited minutes, and a
    fresh attempt is just as likely to hit the same ceiling."""
    tail = "\n".join(partial.splitlines()[-40:])
    resp = c.messages.create(
        model=_model(),
        max_tokens=16000,
        system=("You continue truncated source files. Output ONLY the remaining code, "
                "starting exactly where the excerpt stops — no preamble, no repetition "
                "of what is already there, no code fence, no explanation."),
        messages=[{"role": "user", "content":
                   f"This {TARGET_GUIDE[target]['language']} file was cut off. Here are "
                   f"its last lines:\n\n{tail}\n\nContinue from exactly that point and "
                   f"finish the file, closing every open block."}],
    )
    rest = _text_from(resp) or ""
    # The model sometimes fences its answer even when told not to.
    fenced = _extract_code_block(rest)
    if fenced and len(fenced) > len(rest) * 0.5:
        rest = fenced
    if not rest.strip():
        return partial
    joiner = "" if partial.endswith("\n") else "\n"
    return partial + joiner + rest.lstrip("\n")


def generate_code(spec: dict, source_url: str, target: str, tp_levels: int = 1) -> dict:
    c = _get_client()
    code, hit_cap = _generate_one(c, spec, source_url, target, tp_levels, 16000)

    # Truncation used to ship silently: MQL5 that stopped after creating its
    # indicator handles, NinjaScript that ended on "entryPriceStored =". Both
    # were charged for and both were useless.
    trunc_notes: list[str] = []
    for _ in range(2):
        if not (hit_cap or code_defects(code, target)):
            break
        before = len(code)
        code = _continue_code(c, target, code)
        hit_cap = False
        if len(code) <= before:
            break
        trunc_notes = ["The file ran past the model's output limit and was completed "
                       "in a second pass — compile it before trusting it."]
    
    meta = _target_meta(target, spec.get("name", "Strategy"))
    assumptions = spec.get("assumptions") or []
    notes = (["Generated under these assumptions:"] + list(assumptions)) if assumptions else []
    code, sig_notes = _repair_signals(code, target, spec, c, tp_levels)
    notes = sig_notes + notes + trunc_notes
    if target == "pine":
        code, kb_notes = _finalize_pine(code, c)
        notes = kb_notes + notes

    # Last gate. Better to fail the build — and not charge — than to hand over a
    # file that cannot compile and call it a strategy.
    defects = code_defects(code, target)
    if defects:
        raise RuntimeError(
            f"The generated {TARGET_GUIDE[target]['language']} came out incomplete: "
            + "; ".join(defects)
            + ". You have not been charged — try again, or build one platform at a time."
        )
    return {
        "target": target,
        "language": meta["language"],
        "filename": meta["filename"],
        "code": code,
        "notes": notes,
    }


def fix_code(target: str, code: str, error_text: str) -> dict:
    c = _get_client()
    resp = c.messages.create(
        model=_model(),
        max_tokens=16000,
        system=_fix_system(target),
        messages=[{"role": "user", "content": _fix_user(target, code, error_text)}],
    )
    return {
        "code": _extract_code_block(_text_from(resp)),
        "notes": ["Fixed against the pasted error — re-compile on the platform to confirm."],
    }


def revise_code(target: str, code: str, request_text: str) -> dict:
    c = _get_client()
    resp = c.messages.create(
        model=_model(),
        max_tokens=16000,
        system=_revise_system(target),
        messages=[{"role": "user", "content": _revise_user(target, code, request_text)}],
    )
    return {
        "code": _extract_code_block(_text_from(resp)),
        "notes": ["Applied your revision — re-compile on the platform to confirm."],
    }


_GOAL_GUIDE = {
    "winrate": "MAXIMIZE WIN RATE — favor higher-probability entries, add confirmation/filters, and exits that lock gains; accept a lower average R if it lifts win %.",
    "profit": "MAXIMIZE NET PROFIT / RETURN — let winners run (wider targets or trailing), keep enough trade frequency; accept a lower win rate for bigger winners.",
    "drawdown": "MINIMIZE MAX DRAWDOWN — add trend/volatility/regime filters, reduce risk per trade, tighten stops, sit out adverse conditions; accept fewer trades / lower return.",
    "risk": "MAXIMIZE RISK-ADJUSTED RETURN (Sharpe / profit factor) — smoother equity: balance win rate and R, filter choppy conditions, size by volatility.",
    "balance": "GROW THE ACCOUNT BALANCE STEADILY — compound sensibly, control drawdown, keep positive expectancy at a reasonable frequency.",
}


def improve_code(target: str, code: str, results: str, goal: str, results_image: dict | None = None) -> dict:
    """AI improves a strategy toward a chosen objective, given its backtest results.

    results may be pasted text and/or a screenshot (results_image = {media_type, data})
    of the Strategy Tester — the model reads the metrics off the image via vision."""
    c = _get_client()
    g = _GOAL_GUIDE.get((goal or "").lower(), _GOAL_GUIDE["risk"])
    system = (
        f"You are an expert {TARGET_GUIDE[target]['language']} developer and quant improving a trading "
        f"strategy for {PLATFORM_NAME[target]}. You are given the current code and its REAL backtest "
        f"results. Diagnose what is limiting performance for the user's goal, then modify the code to "
        f"improve it. GOAL: {g}\n"
        f"{TARGET_GUIDE[target]['guide']}\n"
        f"{SIGNAL_CONTRACT}\n"
        f"{_pine_kb(target)}"
        "Output a SINGLE short line starting with 'CHANGE:' (one sentence on what you changed and why), "
        "then the full improved code in ONE fenced code block."
    )
    content = []
    if results_image and results_image.get("data"):
        content.append({"type": "image", "source": {
            "type": "base64",
            "media_type": results_image.get("media_type", "image/png"),
            "data": results_image["data"],
        }})
        content.append({"type": "text", "text":
            "The backtest results are in the screenshot above — read the key metrics "
            "(net profit, win rate, max drawdown, profit factor, number of trades) from it."})
    content.append({"type": "text", "text": (
        f"PLATFORM: {PLATFORM_NAME[target]}\n\n"
        f"=== BACKTEST RESULTS (text) ===\n{(results or '(see screenshot)')[:4000]}\n\n"
        f"=== CURRENT CODE ===\n```\n{code[:24000]}\n```\n\n"
        "Improve it for the goal; return the CHANGE: line then the full code."
    )})
    resp = c.messages.create(model=_model(), max_tokens=16000, system=system,
                             messages=[{"role": "user", "content": content}])
    text = _text_from(resp)
    note = ""
    for line in text.splitlines():
        if line.strip().upper().startswith("CHANGE:"):
            note = line.strip()[7:].strip()
            break
    return {"code": _extract_code_block(text),
            "notes": [note or "Improved toward your goal — re-backtest to confirm."]}


def _search_youtube_api(query: str, limit: int) -> dict | None:
    """Search via the YouTube Data API.

    yt-dlp searching does not work from a datacenter IP — YouTube blocks it and
    the request simply hangs until it times out. The official API is served to
    datacenter IPs happily, so when a key is configured it is the primary path
    and yt-dlp is only the fallback. Returns None when no key is set."""
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        return None
    import json as _j
    import urllib.parse
    import urllib.request

    params = urllib.parse.urlencode({
        "part": "snippet", "q": query, "type": "video",
        "maxResults": max(1, min(limit, 25)), "key": key,
    })
    url = "https://www.googleapis.com/youtube/v3/search?" + params
    try:
        with urllib.request.urlopen(url, timeout=20) as r:
            data = _j.loads(r.read().decode("utf-8", "replace"))
    except Exception as exc:
        return {"ok": False, "error": f"YouTube API error: {exc}"}

    if "error" in data:
        return {"ok": False,
                "error": "YouTube API rejected the request: "
                         + str(data["error"].get("message", "unknown"))}

    results = []
    for it in data.get("items", []):
        vid = (it.get("id") or {}).get("videoId")
        sn = it.get("snippet") or {}
        if not vid:
            continue
        results.append({
            "id": vid,
            "title": sn.get("title", ""),
            "url": f"https://www.youtube.com/watch?v={vid}",
            "channel": sn.get("channelTitle", ""),
            "thumbnail": ((sn.get("thumbnails") or {}).get("medium") or {}).get("url", ""),
            "published": sn.get("publishedAt", ""),
        })
    return {"ok": True, "results": results, "source": "youtube-api"}


def search_videos(query: str, platform: str = "youtube", limit: int = 8) -> dict:
    """Search for strategy videos. Prefers the YouTube Data API, falls back to a
    flat yt-dlp search (which only works from a residential IP)."""
    limit = max(1, min(int(limit or 8), 20))
    if (platform or "youtube").lower() == "instagram":
        return {"ok": True, "results": [],
                "note": "Instagram has no public search API. Paste a reel URL "
                        "directly into the Builder instead."}

    api = _search_youtube_api(query, limit)
    if api is not None and api.get("ok"):
        return api
    api_err = api.get("error") if api else None

    args = [YTDLP]
    if YTDLP_PROXY:
        args += ["--proxy", YTDLP_PROXY]
    cookie_path = None
    if YTDLP_COOKIES:
        fd, cookie_path = tempfile.mkstemp(suffix=".txt")
        with os.fdopen(fd, "w") as cf:
            cf.write(YTDLP_COOKIES)
        args += ["--cookies", cookie_path]
    args += ["--force-ipv4", "--dump-json", "--flat-playlist", "--no-warnings",
             "--extractor-args", "youtube:player_client=android,ios,web",
             f"ytsearch{limit}:{query}"]
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=25)
    except FileNotFoundError:
        return {"ok": False, "error": "yt-dlp is not installed."}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": (
            api_err or
            "YouTube blocks search from this server's IP, so the fallback search "
            "hangs. Set a YOUTUBE_API_KEY on the Space to enable search (free, "
            "10,000 queries/day), or set YTDLP_PROXY to a residential proxy. "
            "In the meantime you can paste a video URL straight into the Builder."
        ), "needs_key": True}
    finally:
        if cookie_path:
            try:
                os.remove(cookie_path)
            except Exception:
                pass
    out = p.stdout or ""
    if not out.strip():
        err = (p.stderr or "")[-500:]
        blocked = bool(re.search(r"Sign in to confirm|not a bot|UNEXPECTED_EOF|HTTP Error 403", err))
        return {"ok": False,
                "error": "No results — YouTube is blocking this server's IP." if blocked
                         else ("Search failed: " + err[-200:] if err else "No results."),
                "hint": "Search needs a residential IP — use the desktop app, or set YTDLP_PROXY / YTDLP_COOKIES."}
    results = []
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            j = json.loads(line)
        except Exception:
            continue
        vid = j.get("id") or ""
        url = j.get("url") or ""
        if not url.startswith("http"):
            url = f"https://www.youtube.com/watch?v={vid}" if vid else ""
        thumb = j.get("thumbnail")
        if not thumb and isinstance(j.get("thumbnails"), list) and j["thumbnails"]:
            thumb = j["thumbnails"][0].get("url")
        results.append({
            "id": vid,
            "title": j.get("title") or "(untitled)",
            "url": url,
            "channel": j.get("channel") or j.get("uploader") or "",
            "duration": j.get("duration"),
            "thumbnail": thumb,
        })
    return {"ok": True, "results": results}


def combine_specs(specs: list, targets: list, name: str = "") -> dict:
    """Synthesize ONE improved strategy from several specs, then code it per target."""
    c = _get_client()
    specs_json = json.dumps(specs, default=str)[:20000]
    system = (
        "You are a senior quantitative strategist. You will be given several trading-strategy "
        "specifications. Synthesize ONE coherent, non-contradictory strategy that combines their "
        "best, COMPLEMENTARY ideas — signal confluence, sensible filters, one unified risk model. "
        "Avoid contradictory rules; prefer confirmations over stacking conflicting signals. Emit "
        "the merged strategy by calling emit_strategy_spec."
    )
    user_text = (
        f"Combine these {len(specs)} strategies into one improved strategy"
        + (f' named "{name}"' if name else "")
        + ":\n\n" + specs_json + "\n\nEmit the single merged strategy via emit_strategy_spec."
    )
    resp = c.messages.create(
        model=_model(), max_tokens=8000, system=system,
        tools=[STRATEGY_TOOL], tool_choice={"type": "tool", "name": STRATEGY_TOOL["name"]},
        messages=[{"role": "user", "content": user_text}],
    )
    spec = _tool_input(resp, STRATEGY_TOOL["name"])
    codes = [generate_code(spec, "Combined strategy", t) for t in targets]
    return {"spec": spec, "codes": codes}


# ---------------------------------------------------------------------------
# Media ingestion (ported from lib/media.ts): yt-dlp + ffmpeg + captions
# ---------------------------------------------------------------------------
YTDLP = os.environ.get("YTDLP_PATH", "yt-dlp")
FFMPEG = os.environ.get("FFMPEG_PATH", "ffmpeg")
try:
    MAX_FRAMES = int(os.environ.get("MAX_FRAMES", "48"))  # hard cap (bounds vision cost/time)
except ValueError:
    MAX_FRAMES = 48
try:
    FRAME_INTERVAL_SEC = float(os.environ.get("FRAME_INTERVAL_SEC", "5"))  # 1 screenshot / 5s
except ValueError:
    FRAME_INTERVAL_SEC = 5.0
YTDLP_PROXY = os.environ.get("YTDLP_PROXY", "")
# Optional Netscape-format cookies.txt CONTENTS (from a logged-in YouTube browser
# session) to get past "Sign in to confirm you're not a bot" on datacenter IPs.
YTDLP_COOKIES = os.environ.get("YTDLP_COOKIES", "")
# Cookie files are domain-scoped, so a YouTube export carries no Instagram
# session and vice versa. Both can be supplied and are merged into one file,
# which is what yt-dlp expects.
YTDLP_COOKIES_INSTAGRAM = os.environ.get("YTDLP_COOKIES_INSTAGRAM", "")


def _cookie_blob() -> str:
    """All configured cookie jars, concatenated. Netscape format is line-based,
    so joining two exports is valid as long as only one header survives."""
    parts = [c.strip() for c in (YTDLP_COOKIES, YTDLP_COOKIES_INSTAGRAM) if c.strip()]
    if not parts:
        return ""
    out = ["# Netscape HTTP Cookie File"]
    for blob in parts:
        for line in blob.splitlines():
            if line.startswith("# Netscape") or not line.strip():
                continue
            out.append(line)
    return "\n".join(out) + "\n"


def _detect_platform(url: str) -> str:
    u = url.lower()
    if "youtube.com" in u or "youtu.be" in u:
        return "youtube"
    if "instagr" in u:
        return "instagram"
    return "web"


def _supports_video(platform: str) -> bool:
    return platform in ("youtube", "instagram")


def _run(cmd: list, cwd: str | None = None, timeout: int | None = None):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def _clean_subtitles(raw: str) -> str:
    out, seen = [], set()
    for line in raw.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith("WEBVTT"):
            continue
        if re.fullmatch(r"\d+", line):  # SRT index
            continue
        if "-->" in line:  # timestamps
            continue
        if re.match(r"^(Kind|Language):", line, re.IGNORECASE):
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()  # inline timing/<c> tags
        if not line or line in seen:  # auto-captions repeat heavily
            continue
        seen.add(line)
        out.append(line)
    return re.sub(r"\s+", " ", " ".join(out)).strip()


def _first_file(workdir: str, exts: list) -> str | None:
    entries = sorted(os.listdir(workdir)) if os.path.isdir(workdir) else []
    for ext in exts:
        for e in entries:
            if e.lower().endswith(ext):
                return os.path.join(workdir, e)
    return None


def _fetch_readable_text(url: str) -> str:
    """Minimal readable-text fetch for non-video (web article) links."""
    try:
        import urllib.request

        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 StrategyForge/0.1"})
        with urllib.request.urlopen(req, timeout=20) as r:
            html = r.read().decode("utf-8", errors="ignore")
        text = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.IGNORECASE)
        text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"&[a-z]+;", " ", text, flags=re.IGNORECASE)
        return re.sub(r"\s+", " ", text).strip()[:12000]
    except Exception:
        return ""


def _extract_frames(video_path: str, workdir: str, duration_sec, max_frames: int) -> list:
    frames_dir = os.path.join(workdir, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    out_pattern = os.path.join(frames_dir, "frame-%03d.jpg")
    _iv, _ = _frame_limits()
    interval = _iv if _iv and _iv > 0 else 5.0
    even = False
    if duration_sec and duration_sec > 0:
        want = int(duration_sec / interval) + 1
        if want <= max_frames:
            fps, count = 1.0 / interval, want            # one screenshot every `interval` seconds
        else:
            count = max_frames                            # too long for the cap — spread evenly
            fps, even = max(count / duration_sec, 0.01), True
        args = [FFMPEG, "-y", "-i", video_path, "-vf", f"fps={fps},scale=1024:-1", "-frames:v", str(count), out_pattern]
    else:
        fps, count = 1.0 / interval, max_frames
        args = [FFMPEG, "-y", "-i", video_path, "-vf", f"fps={fps},scale=1024:-1", "-frames:v", str(count), out_pattern]
    try:
        _run(args, cwd=workdir, timeout=180)
    except Exception:
        pass  # partial frames are still usable

    files = sorted(glob.glob(os.path.join(frames_dir, "*.jpg")))
    frames = []
    # timestamp: evenly-spread cap -> duration/len; else -> exact interval
    step = (duration_sec / max(len(files), 1)) if (even and duration_sec) else interval
    for i, fp in enumerate(files):
        with open(fp, "rb") as fh:
            data = base64.b64encode(fh.read()).decode("ascii")
        frames.append(
            {
                "index": i,
                "timestampSec": round(step * i),
                "mediaType": "image/jpeg",
                "dataBase64": data,
            }
        )
    return frames


_YT_ID_RE = re.compile(
    r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|shorts/|embed/|live/))([A-Za-z0-9_-]{11})")


YTDLP_ONLINE_BASE = os.environ.get("YTDLP_ONLINE_BASE", "https://ytdlp.online/open/v1")


# Cloudflare in front of ytdlp.online answers 403 "error code 1010" — banned by
# browser signature — to urllib's default Python-urllib/3.x User-Agent. Present
# as an ordinary browser and the request is served.
_YTO_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://ytdlp.online/",
}


# Once YouTube has refused this server, it will keep refusing for as long as the
# network setup is unchanged. Remembering that lets the next build skip straight
# to the API instead of spending ~90s re-proving it.
_DIRECT_BLOCKED_UNTIL = {"until": 0.0, "config": ""}
_DIRECT_BLOCK_TTL = 1800


def _net_config() -> str:
    """Fingerprint of what could change the outcome. Add a proxy or cookies and
    the block is forgotten immediately rather than waiting out the TTL."""
    return f"{bool(YTDLP_PROXY)}|{bool(YTDLP_COOKIES)}|{bool(os.environ.get('YTDLP_ONLINE_API_KEY'))}"


def _direct_is_blocked() -> bool:
    st = _DIRECT_BLOCKED_UNTIL
    return st["config"] == _net_config() and time.time() < st["until"]


def _mark_direct_blocked() -> None:
    _DIRECT_BLOCKED_UNTIL.update(until=time.time() + _DIRECT_BLOCK_TTL, config=_net_config())


_YTO_ERRORS: list[str] = []


def _yto_note(msg: str) -> None:
    """Keep the last few API failures so a build can explain itself instead of
    silently degrading. Truncated — an HTML error page must not become the note."""
    msg = (msg or "").strip().replace("\n", " ")[:220]
    if msg and msg not in _YTO_ERRORS:
        _YTO_ERRORS.append(msg)
        del _YTO_ERRORS[:-4]


# Their pool gets rate-limited by YouTube, so the same request fails and then
# succeeds minutes apart. Retrying inside one build converts most of that
# intermittency into a result instead of a fallback.
_YTO_ATTEMPTS = 3
_YTO_BACKOFF = (2, 6)


def _yto_retryable(code: int, body: str) -> bool:
    """429 and 5xx are their pool being throttled or busy — worth another go.
    A 404 whose body names YouTube's own 429 is the same thing wearing a
    different status, which is exactly what we saw on the ORB video."""
    if code in (429, 500, 502, 503, 504):
        return True
    return code == 404 and ("429" in body or "Too Many Requests" in body)


def _yto_get(path: str, params: dict, timeout: int = 45):
    """GET against the ytdlp.online API. Returns parsed JSON, raw bytes, or None."""
    import json as _j
    import urllib.error
    import urllib.parse
    import urllib.request

    key = os.environ.get("YTDLP_ONLINE_API_KEY", "").strip()
    if not key:
        return None
    q = urllib.parse.urlencode({**params, "apikey": key})

    last = None
    for attempt in range(_YTO_ATTEMPTS):
        req = urllib.request.Request(f"{YTDLP_ONLINE_BASE}{path}?{q}",
                                     headers={**_YTO_HEADERS,
                                              "Authorization": f"Bearer {key}",
                                              "X-API-Key": key})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                ctype = (r.headers.get("Content-Type") or "").lower()
            if "json" in ctype:
                return _j.loads(raw.decode("utf-8", "replace"))
            return raw
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            last = f"{path}: HTTP {e.code} {body}"
            if attempt < _YTO_ATTEMPTS - 1 and _yto_retryable(e.code, body):
                time.sleep(_YTO_BACKOFF[min(attempt, len(_YTO_BACKOFF) - 1)])
                continue
            break
        except Exception as e:
            last = f"{path}: {e.__class__.__name__}: {e}"
            if attempt < _YTO_ATTEMPTS - 1:
                time.sleep(_YTO_BACKOFF[min(attempt, len(_YTO_BACKOFF) - 1)])
                continue
            break
    if last:
        _yto_note(last + f" (after {_YTO_ATTEMPTS} attempts)")
    return None


def _yto_dig(obj, *names):
    """Pull the first matching key out of a response, at the top level or one
    level down. Their docs describe the fields but not the exact envelope, so
    this tolerates {x: ...}, {data: {x: ...}} and {result: {x: ...}} alike."""
    if not isinstance(obj, dict):
        return None
    for n in names:
        if obj.get(n) not in (None, ""):
            return obj[n]
    for wrapper in ("data", "result", "info", "video"):
        inner = obj.get(wrapper)
        if isinstance(inner, dict):
            for n in names:
                if inner.get(n) not in (None, ""):
                    return inner[n]
    return None


def _yto_extract_subs(obj, depth: int = 0) -> str:
    """Pull caption text out of whatever the API hands back.

    The response came back as {status, data}, and data can be the caption body,
    a URL to it, a list of tracks, or another wrapper. Rather than guess at one
    shape, walk the structure and take the first thing that is either fetchable
    or long enough to be a transcript."""
    if depth > 4 or obj is None:
        return ""

    if isinstance(obj, (bytes, bytearray)):
        obj = obj.decode("utf-8", "replace")

    if isinstance(obj, str):
        t = obj.strip()
        if not t:
            return ""
        if t.startswith("http://") or t.startswith("https://"):
            import urllib.request
            try:
                req = urllib.request.Request(t, headers=_YTO_HEADERS)
                with urllib.request.urlopen(req, timeout=45) as r:
                    return _vtt_to_text(r.read().decode("utf-8", "replace"))
            except Exception as e:
                _yto_note(f"subtitle url fetch: {e.__class__.__name__}: {e}")
                return ""
        if "-->" in t or t.startswith("WEBVTT"):
            return _vtt_to_text(t)
        # Plain prose is only a transcript if there is enough of it; a status
        # string like "ok" must not be mistaken for one.
        return t if len(t) > 200 else ""

    if isinstance(obj, list):
        for item in obj:
            got = _yto_extract_subs(item, depth + 1)
            if got:
                return got
        return ""

    if isinstance(obj, dict):
        # Try the likely carriers first, then anything else.
        for k in ("content", "text", "body", "subtitle", "subtitles", "vtt", "srt",
                  "url", "download_url", "file", "data", "result"):
            if k in obj:
                got = _yto_extract_subs(obj[k], depth + 1)
                if got:
                    return got
        for k, v in obj.items():
            if k in ("status", "code", "message", "error"):
                continue
            got = _yto_extract_subs(v, depth + 1)
            if got:
                return got
    return ""


def _vtt_to_text(raw: str) -> str:
    """Strip VTT/SRT timing and markup down to spoken words."""
    out = []
    for line in (raw or "").splitlines():
        t = line.strip()
        if not t or t.startswith(("WEBVTT", "NOTE", "Kind:", "Language:")):
            continue
        if "-->" in t or t.isdigit():
            continue
        t = re.sub(r"<[^>]+>", "", t)
        if t and (not out or out[-1] != t):     # captions repeat lines constantly
            out.append(t)
    return " ".join(out)


def _ytdlp_online_ingest(url: str) -> dict | None:
    """Ingest through the ytdlp.online API when this server cannot reach YouTube.

    Their infrastructure does the fetching, so the datacenter-IP block does not
    apply. Subtitles alone already beat the description fallback; the video is
    also pulled when possible so chart screenshots still work.

    Coded against their published endpoints — the envelope shape is read
    defensively because the docs describe fields, not the exact JSON wrapper."""
    if not os.environ.get("YTDLP_ONLINE_API_KEY", "").strip():
        return None

    info = _yto_get("/video/info", {"url": url}) or {}
    if isinstance(info, dict) and not _yto_dig(info, "title"):
        _yto_note("/video/info returned keys: " + ",".join(sorted(info.keys()))[:150])
    elif isinstance(info, (bytes, bytearray)):
        _yto_note("/video/info returned non-JSON: " + info[:120].decode("utf-8", "replace"))
    title = _yto_dig(info, "title") or "Video"
    try:
        duration = int(float(_yto_dig(info, "duration", "duration_sec", "durationSec") or 0))
    except (TypeError, ValueError):
        duration = 0

    transcript, source = "", "none"
    subs = _yto_get("/video/subtitles", {"url": url, "format": "vtt", "lang": "en"})
    transcript = _yto_extract_subs(subs)
    if transcript:
        source = "captions"
    elif isinstance(subs, dict):
        # Describe the shape, not just the top keys — the top keys already told
        # us "data,status" and that was not enough to find the body.
        def shape(o, d=0):
            if d > 2:
                return "…"
            if isinstance(o, dict):
                return "{" + ",".join(f"{k}:{shape(v, d+1)}" for k, v in list(o.items())[:6]) + "}"
            if isinstance(o, list):
                return f"[{len(o)}x{shape(o[0], d+1) if o else ''}]"
            if isinstance(o, str):
                return f"str({len(o)})"
            return type(o).__name__
        _yto_note("/video/subtitles shape: " + shape(subs)[:220])
    elif subs is None:
        _yto_note("/video/subtitles returned nothing")

    frames, warnings = [], []
    video_path = _yto_download_video(url)
    if video_path:
        try:
            _, cap = _frame_limits()
            frames = _extract_frames(video_path, os.path.dirname(video_path), duration, cap)
        except Exception:
            warnings.append("Downloaded the video but could not capture screenshots.")
        finally:
            try:
                import shutil
                shutil.rmtree(os.path.dirname(video_path), ignore_errors=True)
            except Exception:
                pass
    else:
        warnings.append("Could not fetch the video file, so no chart screenshots were read.")
        _yto_note("download produced no file")

    # Neither words nor pictures means there is nothing to reconstruct from.
    if not transcript and not frames:
        return None
    if _YTO_ERRORS:
        warnings.append("ytdlp.online reported: " + " | ".join(_YTO_ERRORS))

    return {
        "platform": _detect_platform(url),
        "sourceUrl": url,
        "title": title,
        "durationSec": duration,
        "transcript": transcript,
        "transcriptSource": source,
        "frames": frames,
        "warnings": warnings,
        "note": ("Fetched through the ytdlp.online API because this server cannot reach "
                 "the source directly."
                 + (" No screenshots were available." if not frames else "")
                 + ((" Direct download reported: " + " | ".join(_YTO_ERRORS)) if _YTO_ERRORS else "")),
    }


def _yto_download_video(url: str) -> str | None:
    """Submit a download job, poll it, and save the file locally. Returns the
    path, or None if the job fails or takes too long to be worth waiting for."""
    import json as _j
    import urllib.error
    import urllib.request

    key = os.environ.get("YTDLP_ONLINE_API_KEY", "").strip()
    if not key:
        return None
    try:
        req = urllib.request.Request(
            f"{YTDLP_ONLINE_BASE}/download",
            data=_j.dumps({"url": url, "format": "mp4", "apikey": key}).encode(),
            headers={**_YTO_HEADERS, "Content-Type": "application/json",
                     "Authorization": f"Bearer {key}", "X-API-Key": key},
            method="POST")
        with urllib.request.urlopen(req, timeout=45) as r:
            job = _j.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")[:200]
        except Exception:
            pass
        _yto_note(f"/download: HTTP {e.code} {body}")
        return None
    except Exception as e:
        _yto_note(f"/download: {e.__class__.__name__}: {e}")
        return None

    task_id = _yto_dig(job, "task_id", "taskId", "id")
    if not task_id:
        return None

    deadline = time.time() + 90           # a build the user is watching cannot wait forever
    dl_url = None
    while time.time() < deadline:
        st = _yto_get(f"/download/{task_id}", {}) or {}
        status = str(_yto_dig(st, "status") or "").lower()
        if status == "completed":
            dl_url = _yto_dig(st, "download_url", "downloadUrl", "url")
            break
        if status == "failed":
            return None
        time.sleep(3)
    if not dl_url:
        return None

    if dl_url.startswith("/"):
        dl_url = YTDLP_ONLINE_BASE.rsplit("/open/v1", 1)[0] + dl_url
    sep = "&" if "?" in dl_url else "?"
    try:
        workdir = tempfile.mkdtemp(prefix="tx_yto_")
        path = os.path.join(workdir, "media.mp4")
        dreq = urllib.request.Request(dl_url + f"{sep}apikey={key}", headers=_YTO_HEADERS)
        with urllib.request.urlopen(dreq, timeout=180) as r, open(path, "wb") as fh:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                fh.write(chunk)
        return path if os.path.getsize(path) > 0 else None
    except Exception:
        return None


def _youtube_metadata_fallback(url: str) -> dict | None:
    """Title, description and tags via the YouTube Data API.

    Used when the video itself cannot be downloaded from this server. There is no
    transcript and no chart screenshots, so the strategy is reconstructed from the
    author's own description alone — good enough when the description spells the
    rules out, thin when it does not. The caller is told which happened."""
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    m = _YT_ID_RE.search(url or "")
    if not key or not m:
        return None
    import json as _j
    import urllib.parse
    import urllib.request

    try:
        q = urllib.parse.urlencode({"part": "snippet,contentDetails",
                                    "id": m.group(1), "key": key})
        with urllib.request.urlopen(
                "https://www.googleapis.com/youtube/v3/videos?" + q, timeout=20) as r:
            data = _j.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None

    items = data.get("items") or []
    if not items:
        return None
    sn = items[0].get("snippet") or {}
    desc = (sn.get("description") or "").strip()
    title = sn.get("title") or "Video"
    tags = ", ".join(sn.get("tags") or [])

    # A description with nothing in it cannot produce a strategy; better to fail
    # loudly than to bill for a guess.
    if len(desc) < 120:
        return None

    text = (f"TITLE: {title}\n"
            f"CHANNEL: {sn.get('channelTitle', '')}\n"
            + (f"TAGS: {tags}\n" if tags else "")
            + f"\nVIDEO DESCRIPTION:\n{desc}")
    note = ("The video could not be downloaded from this server, so the strategy was "
            "reconstructed from its title and description only — no transcript and no "
            "chart screenshots. Set YTDLP_PROXY (a residential proxy) or YTDLP_COOKIES "
            "to get the full video analysis.")
    return {
        "platform": "youtube",
        "sourceUrl": url,
        "title": title,
        "durationSec": 0,
        "transcript": text,
        "transcriptSource": "youtube-description",
        "frames": [],
        "warnings": [note],
        "degraded": True,
        "note": note,
    }


def ingest_video(url: str) -> dict:
    """Download video + captions with yt-dlp, sample frames with ffmpeg. Raises on failure."""
    platform = _detect_platform(url)
    warnings: list[str] = []
    workdir = tempfile.mkdtemp(prefix="sf-")

    try:
        if not _supports_video(platform):
            text = _fetch_readable_text(url)
            return {
                "platform": platform,
                "sourceUrl": url,
                "title": None,
                "durationSec": None,
                "transcript": text,
                "transcriptSource": "captions" if text else "none",
                "frames": [],
                "warnings": [
                    "Link is not a supported video source; analyzed page text only (no screenshots)."
                ],
            }

        # Known-blocked and an API key available: go straight there. Re-proving
        # the block costs the customer ~90 seconds of progress bar for nothing.
        if _direct_is_blocked() and os.environ.get("YTDLP_ONLINE_API_KEY", "").strip():
            _yto_note("skipped direct download — this server is blocked by YouTube "
                      "and no working proxy or cookies are set")
            api = _ytdlp_online_ingest(url)
            if api:
                return api
            fb = _youtube_metadata_fallback(url)
            if fb:
                return fb

        out_tpl = os.path.join(workdir, "media.%(ext)s")
        _vh = _video_height()
        _proxy = _proxy_for(platform)
        args = [YTDLP]
        if _proxy:
            args += ["--proxy", _proxy]
        _cookies = _cookie_blob()
        if _cookies:
            cookie_file = os.path.join(workdir, "cookies.txt")
            with open(cookie_file, "w") as _cf:
                _cf.write(_cookies)
            args += ["--cookies", cookie_file]
        # Deliberately NOT impersonating here. It looked like the fix — Instagram
        # fingerprints TLS — but measured from this container the plain handshake
        # succeeds and every curl_cffi variant times out at 60s. The version bump
        # was the actual fix. The flag stays available (see requirements.txt) for
        # when that changes; it is just not worth using while plain works.
        args += [
            "--force-ipv4",
            "--extractor-args", "youtube:player_client=android,ios,web",
            # Short: on a blocked IP these retries never succeed, they only make
            # the customer wait minutes before the fallback starts. A proxied
            # connection is legitimately slower, so give it more room — 15s was
            # cutting off proxy handshakes that would have completed.
            "--retries", "2",
            "--extractor-retries", "2",
            "--socket-timeout", "40" if (_proxy or platform == "instagram") else "15",
            "--no-playlist",
            "--write-auto-subs",
            "--write-subs",
            "--sub-langs", "en.*,en",
            "--sub-format", "vtt",
            "--write-info-json",
            # Height-capped FIRST. The old chain put bare "mp4" ahead of the cap,
            # so YouTube happily served 1080p or better — wasted download time, and
            # real money once a metered residential proxy is in the path.
            "-f", (f"bv*[height<={_vh}][ext=mp4]+ba[ext=m4a]/"
                   f"b[height<={_vh}][ext=mp4]/b[height<={_vh}]/b"),
            "-o", out_tpl,
            url,
        ]
        try:
            # A blocked IP fails in seconds, so 90s was ample when there was no
            # proxy. A residential proxy actually transfers the video and is
            # several times slower than a direct link — 90s cut off downloads
            # that were succeeding.
            code, _out, err = _run(args, cwd=workdir,
                                   timeout=_dl_timeout(bool(_proxy)))
        except FileNotFoundError:
            raise RuntimeError(
                "yt-dlp is not installed or not on PATH. Install yt-dlp to ingest video links."
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(
                f"yt-dlp timed out after {_dl_timeout(bool(_proxy))}s while downloading the video. "
                "Long videos over a proxy can exceed this — lower the download "
                "resolution in ADMIN → AI ENGINE, or raise DOWNLOAD_TIMEOUT_SEC.")

        if code != 0:
            tail = " ".join((err or "").split("\n")[-4:])
            looks_blocked = bool(
                re.search(r"UNEXPECTED_EOF|Sign in to confirm|not a bot|HTTP Error 403", err or "", re.IGNORECASE)
            )
            hint = (
                " This looks like YouTube blocking this server's IP. Set a residential proxy via the "
                "YTDLP_PROXY secret, or run ingestion from a residential IP."
                if (looks_blocked and not YTDLP_PROXY)
                else ""
            )
            _yto_note("direct yt-dlp failed"
                      f" [proxy:{'used' if _proxy else 'bypassed'}"
                      f" cookies:{'yt' if YTDLP_COOKIES else '-'}"
                      f"{'+ig' if YTDLP_COOKIES_INSTAGRAM else ''}]: {tail[:220]}")
            if looks_blocked:
                _mark_direct_blocked()
            # Downloading is blocked, but a real transcript still beats the
            # description, so try the API before giving up on words entirely.
            api = _ytdlp_online_ingest(url)
            if api:
                return api
            fb = _youtube_metadata_fallback(url)
            if fb:
                if os.environ.get("YTDLP_ONLINE_API_KEY", "").strip():
                    why = (" | ".join(_YTO_ERRORS)
                           or "the API returned no transcript and no video")
                    fb["note"] += f" The ytdlp.online API was tried and did not help: {why}"
                    fb["warnings"] = [fb["note"]]
                return fb
            plat = _detect_platform(url)
            if plat == "instagram":
                no_session = bool(re.search(r"csrf token|login_required|rate.?limit",
                                            err or "", re.IGNORECASE))
                # "Empty media response" reads like a block but is usually a
                # stale extractor: a reel that failed on yt-dlp 2025.10.14
                # downloads on 2026.7.4 with no cookies at all. So when that is
                # what came back, the first thing to suspect is our own version.
                stale = "empty media response" in (err or "").lower()
                if stale:
                    extra = (" Instagram changed how its pages are read and the version of "
                             "the downloader on this server is too old to follow it. This "
                             "is fixed by updating the server, not by logging in.")
                elif no_session and not YTDLP_COOKIES_INSTAGRAM:
                    extra = (" Instagram rejected the request for having no logged-in "
                             "session. Cookie files are per-domain, so a YouTube export "
                             "does not carry one — YTDLP_COOKIES_INSTAGRAM holds the "
                             "Instagram jar.")
                else:
                    extra = (" Public reels normally work. Private, story and "
                             "age-restricted posts need a logged-in session — set "
                             "YTDLP_COOKIES_INSTAGRAM to cookies exported from a browser "
                             "signed in to Instagram.")
                if _YTO_ERRORS:
                    extra += " ytdlp.online reported: " + " | ".join(_YTO_ERRORS)
                raise RuntimeError(f"Could not fetch this Instagram post.{extra} Details: {tail}")
            raise RuntimeError(
                f"yt-dlp failed (code {code}). Common for Instagram/private/age-gated content, or "
                f"datacenter-IP blocking.{hint} Details: {tail}"
            )

        title = None
        duration_sec = None
        info_path = _first_file(workdir, [".info.json"])
        if info_path:
            try:
                with open(info_path, "r", encoding="utf-8") as fh:
                    info = json.load(fh)
                title = info.get("title")
                duration_sec = info.get("duration")
            except Exception:
                pass

        transcript = ""
        transcript_source = "none"
        sub_path = _first_file(workdir, [".vtt", ".srt"])
        if sub_path:
            with open(sub_path, "r", encoding="utf-8", errors="ignore") as fh:
                transcript = _clean_subtitles(fh.read())
            transcript_source = "captions"
        else:
            warnings.append(
                "No captions available for this video. Strategy will be inferred from screenshots "
                "only. (Add a Whisper ASR step for spoken-word coverage.)"
            )

        video_path = _first_file(workdir, [".mp4", ".mkv", ".webm"])
        frames = []
        if video_path:
            _, _cap = _frame_limits()
            frames = _extract_frames(video_path, workdir, duration_sec, _cap)
        else:
            warnings.append("Video file not found after download; no screenshots captured.")

        return {
            "platform": platform,
            "sourceUrl": url,
            "title": title,
            "durationSec": duration_sec,
            "transcript": transcript,
            "transcriptSource": transcript_source,
            "frames": frames,
            "warnings": warnings,
        }
    finally:
        try:
            import shutil

            shutil.rmtree(workdir, ignore_errors=True)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Mock data (ported from lib/mock.ts)
# ---------------------------------------------------------------------------
MOCK_SPEC = {
    "name": "EMA Crossover RSI Momentum",
    "summary": (
        "A 15-minute trend-following scalp that enters on a 9/21 EMA crossover confirmed by RSI "
        "momentum, filtered by the higher-timeframe (1H 200 EMA) trend, targeting 2R with a 1% "
        "risk model."
    ),
    "marketType": "Forex",
    "timeframe": "15m",
    "session": "London & New York",
    "indicators": [
        {"name": "EMA Fast", "params": "length 9, close", "role": "Fast trend / crossover trigger"},
        {"name": "EMA Slow", "params": "length 21, close", "role": "Slow trend / crossover baseline"},
        {"name": "RSI", "params": "length 14", "role": "Momentum confirmation (>50 long, <50 short)"},
        {"name": "HTF EMA", "params": "length 200 on 1H", "role": "Higher-timeframe trend filter"},
    ],
    "entryLong": [
        "EMA(9) crosses above EMA(21)",
        "RSI(14) > 50",
        "Price above the 1H 200 EMA (higher-timeframe uptrend)",
        "Within London or New York session",
    ],
    "entryShort": [
        "EMA(9) crosses below EMA(21)",
        "RSI(14) < 50",
        "Price below the 1H 200 EMA (higher-timeframe downtrend)",
        "Within London or New York session",
    ],
    "exit": ["Opposite EMA crossover closes the position"],
    "stopLoss": "Just beyond the most recent swing low (long) / swing high (short), ~1.0x ATR fallback.",
    "takeProfit": "2x the stop distance (2R).",
    "riskManagement": "Risk 1% of account equity per trade; position size derived from stop distance.",
    "filters": [
        "Trade only with the 1H 200 EMA trend",
        "London/New York sessions only",
        "Avoid major scheduled news",
    ],
    "confidence": 0.82,
    "assumptions": [
        "ATR(14) used as a fallback stop when swing points are unavailable in code.",
        "Session times assumed 07:00-16:00 and 12:00-21:00 UTC; adjust to your broker.",
        "News avoidance is manual/simplified — no economic-calendar feed is wired in.",
    ],
}

_MOCK_PINE = """//@version=6
// ============================================================
// EMA Crossover RSI Momentum  (AUTO-GENERATED by Strategy Forge)
// Source: {SRC}
// DISCLAIMER: Auto-generated from a video. Backtest & validate
// before any live use. Not financial advice.
// ============================================================
strategy("EMA Crossover RSI Momentum", overlay=true, initial_capital=10000,
     default_qty_type=strategy.percent_of_equity, default_qty_value=10,
     commission_type=strategy.commission.percent, commission_value=0.02)

// ---- Inputs ----
emaFastLen = input.int(9,  "EMA Fast")
emaSlowLen = input.int(21, "EMA Slow")
rsiLen     = input.int(14, "RSI Length")
htfEmaLen  = input.int(200,"HTF EMA (1H)")
atrLen     = input.int(14, "ATR Length")
rr         = input.float(2.0,"Reward:Risk")
riskPerc   = input.float(1.0,"Risk % per trade")
useSession = input.bool(true,"Restrict to sessions")
sess       = input.session("0700-1600","Session (exchange tz)")

// ---- Indicators ----
emaFast = ta.ema(close, emaFastLen)
emaSlow = ta.ema(close, emaSlowLen)
rsi     = ta.rsi(close, rsiLen)
htfEma  = request.security(syminfo.tickerid, "60", ta.ema(close, htfEmaLen))
atr     = ta.atr(atrLen)

inSession = not useSession or not na(time(timeframe.period, sess))
longTrend  = close > htfEma
shortTrend = close < htfEma

crossUp   = ta.crossover(emaFast, emaSlow)
crossDown = ta.crossunder(emaFast, emaSlow)

longCond  = crossUp   and rsi > 50 and longTrend  and inSession
shortCond = crossDown and rsi < 50 and shortTrend and inSession

// ---- Orders with 2R risk model ----
if longCond
    stop = close - atr
    strategy.entry("Long", strategy.long)
    strategy.exit("L-exit", "Long", stop=stop, limit=close + atr*rr)
if shortCond
    stop = close + atr
    strategy.entry("Short", strategy.short)
    strategy.exit("S-exit", "Short", stop=stop, limit=close - atr*rr)

// Rule-based opposite-cross exit
if strategy.position_size > 0 and crossDown
    strategy.close("Long")
if strategy.position_size < 0 and crossUp
    strategy.close("Short")

// ---- Plots ----
plot(emaFast, "EMA Fast", color.new(color.aqua, 0))
plot(emaSlow, "EMA Slow", color.new(color.orange, 0))
plot(htfEma,  "HTF 200 EMA", color.new(color.gray, 0))
plotshape(longCond,  title="Long",  style=shape.triangleup,   location=location.belowbar, color=color.green, size=size.small)
plotshape(shortCond, title="Short", style=shape.triangledown, location=location.abovebar, color=color.red,   size=size.small)
"""

_MOCK_NINJA = """#region Using declarations
using System;
using NinjaTrader.Cbi;
using NinjaTrader.Data;
using NinjaTrader.NinjaScript;
using NinjaTrader.NinjaScript.Indicators;
#endregion

// ============================================================
// EMA Crossover RSI Momentum  (AUTO-GENERATED by Strategy Forge)
// Source: {SRC}
// DISCLAIMER: Auto-generated from a video. Backtest & validate
// before any live use. Not financial advice.
// ============================================================
namespace NinjaTrader.NinjaScript.Strategies
{
    public class EmaCrossoverRsiMomentum : Strategy
    {
        private EMA emaFast;
        private EMA emaSlow;
        private RSI rsiInd;
        private EMA htfEma;
        private ATR atrInd;

        [NinjaScriptProperty] public int EmaFastLen { get; set; } = 9;
        [NinjaScriptProperty] public int EmaSlowLen { get; set; } = 21;
        [NinjaScriptProperty] public int RsiLen     { get; set; } = 14;
        [NinjaScriptProperty] public int HtfEmaLen  { get; set; } = 200;
        [NinjaScriptProperty] public int AtrLen     { get; set; } = 14;
        [NinjaScriptProperty] public double RewardRisk { get; set; } = 2.0;

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Name = "EmaCrossoverRsiMomentum";
                Calculate = Calculate.OnBarClose;
                EntriesPerDirection = 1;
                IsInstantiatedOnEachOptimizationIteration = true;
            }
            else if (State == State.Configure)
            {
                // 60-minute series for the higher-timeframe trend filter
                AddDataSeries(BarsPeriodType.Minute, 60);
            }
            else if (State == State.DataLoaded)
            {
                emaFast = EMA(BarsArray[0], EmaFastLen);
                emaSlow = EMA(BarsArray[0], EmaSlowLen);
                rsiInd  = RSI(BarsArray[0], RsiLen, 1);
                atrInd  = ATR(BarsArray[0], AtrLen);
                htfEma  = EMA(BarsArray[1], HtfEmaLen);
            }
        }

        protected override void OnBarUpdate()
        {
            if (BarsInProgress != 0) return;
            if (CurrentBars[0] < Math.Max(EmaSlowLen, AtrLen) || CurrentBars[1] < HtfEmaLen) return;

            bool crossUp   = CrossAbove(emaFast, emaSlow, 1);
            bool crossDown = CrossBelow(emaFast, emaSlow, 1);
            bool longTrend  = Closes[0][0] > htfEma[0];
            bool shortTrend = Closes[0][0] < htfEma[0];

            double atr = atrInd[0];

            if (Position.MarketPosition == MarketPosition.Flat)
            {
                if (crossUp && rsiInd[0] > 50 && longTrend)
                {
                    SetStopLoss(CalculationMode.Ticks, atr / TickSize);
                    SetProfitTarget(CalculationMode.Ticks, (atr * RewardRisk) / TickSize);
                    EnterLong("Long");
                }
                else if (crossDown && rsiInd[0] < 50 && shortTrend)
                {
                    SetStopLoss(CalculationMode.Ticks, atr / TickSize);
                    SetProfitTarget(CalculationMode.Ticks, (atr * RewardRisk) / TickSize);
                    EnterShort("Short");
                }
            }
            else if (Position.MarketPosition == MarketPosition.Long && crossDown)
                ExitLong();
            else if (Position.MarketPosition == MarketPosition.Short && crossUp)
                ExitShort();
        }
    }
}
"""

_MOCK_MT5 = """//+------------------------------------------------------------------+
//| EMA Crossover RSI Momentum  (AUTO-GENERATED by Strategy Forge)    |
//| Source: {SRC}                                                     |
//| DISCLAIMER: Auto-generated from a video. Backtest & validate      |
//| before any live use. Not financial advice.                       |
//+------------------------------------------------------------------+
#property strict
#include <Trade/Trade.mqh>
CTrade trade;

input int    EmaFastLen  = 9;
input int    EmaSlowLen  = 21;
input int    RsiLen      = 14;
input int    HtfEmaLen   = 200;
input int    AtrLen      = 14;
input double RewardRisk  = 2.0;
input double RiskPercent = 1.0;
input ENUM_TIMEFRAMES HtfTimeframe = PERIOD_H1;

int hEmaFast, hEmaSlow, hRsi, hAtr, hHtfEma;

int OnInit()
{
   hEmaFast = iMA(_Symbol, _Period, EmaFastLen, 0, MODE_EMA, PRICE_CLOSE);
   hEmaSlow = iMA(_Symbol, _Period, EmaSlowLen, 0, MODE_EMA, PRICE_CLOSE);
   hRsi     = iRSI(_Symbol, _Period, RsiLen, PRICE_CLOSE);
   hAtr     = iATR(_Symbol, _Period, AtrLen);
   hHtfEma  = iMA(_Symbol, HtfTimeframe, HtfEmaLen, 0, MODE_EMA, PRICE_CLOSE);
   if(hEmaFast==INVALID_HANDLE||hEmaSlow==INVALID_HANDLE||hRsi==INVALID_HANDLE||
      hAtr==INVALID_HANDLE||hHtfEma==INVALID_HANDLE) return(INIT_FAILED);
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason)
{
   IndicatorRelease(hEmaFast); IndicatorRelease(hEmaSlow); IndicatorRelease(hRsi);
   IndicatorRelease(hAtr); IndicatorRelease(hHtfEma);
}

double Buf(int handle, int shift)
{
   double b[]; if(CopyBuffer(handle, 0, shift, 1, b) < 1) return(0.0); return(b[0]);
}

double LotForRisk(double stopPoints)
{
   double riskMoney = AccountInfoDouble(ACCOUNT_BALANCE) * RiskPercent / 100.0;
   double tickVal   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickSize  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickVal<=0||tickSize<=0||stopPoints<=0) return(SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN));
   double valuePerPoint = tickVal / tickSize;
   double lots = riskMoney / (stopPoints * _Point * valuePerPoint / _Point);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   lots = MathFloor(lots/step)*step;
   double minL = SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MIN);
   double maxL = SymbolInfoDouble(_Symbol,SYMBOL_VOLUME_MAX);
   return(MathMax(minL, MathMin(maxL, lots)));
}

void OnTick()
{
   static datetime lastBar = 0;
   datetime t = iTime(_Symbol, _Period, 0);
   if(t == lastBar) return;          // act once per completed bar
   lastBar = t;
   if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED)) return;

   double fastNow=Buf(hEmaFast,1), fastPrev=Buf(hEmaFast,2);
   double slowNow=Buf(hEmaSlow,1), slowPrev=Buf(hEmaSlow,2);
   double rsi=Buf(hRsi,1), atr=Buf(hAtr,1), htf=Buf(hHtfEma,1);
   double price=iClose(_Symbol,_Period,1);

   bool crossUp   = fastPrev<=slowPrev && fastNow>slowNow;
   bool crossDown = fastPrev>=slowPrev && fastNow<slowNow;
   bool haversn   = PositionSelect(_Symbol);

   double stopPts = atr / _Point;
   if(!haversn)
   {
      if(crossUp && rsi>50 && price>htf)
      {
         double sl = price - atr, tp = price + atr*RewardRisk;
         trade.Buy(LotForRisk(stopPts), _Symbol, 0.0, sl, tp, "EMA-RSI Long");
      }
      else if(crossDown && rsi<50 && price<htf)
      {
         double sl = price + atr, tp = price - atr*RewardRisk;
         trade.Sell(LotForRisk(stopPts), _Symbol, 0.0, sl, tp, "EMA-RSI Short");
      }
   }
   else
   {
      long type = PositionGetInteger(POSITION_TYPE);
      if(type==POSITION_TYPE_BUY  && crossDown) trade.PositionClose(_Symbol);
      if(type==POSITION_TYPE_SELL && crossUp)   trade.PositionClose(_Symbol);
   }
}
"""

_MOCK_CODE = {"pine": _MOCK_PINE, "ninjatrader": _MOCK_NINJA, "mt5": _MOCK_MT5}


def _mock_code(target: str, source_url: str) -> dict:
    meta = _target_meta(target, MOCK_SPEC["name"])
    return {
        "target": target,
        "language": meta["language"],
        "filename": meta["filename"],
        "code": _MOCK_CODE[target].replace("{SRC}", source_url),
        "notes": ["Generated under these assumptions:"] + list(MOCK_SPEC["assumptions"]),
    }


# ---------------------------------------------------------------------------
# Credit metering
# ---------------------------------------------------------------------------
def _mock_mode() -> bool:
    return os.environ.get("BUILDER_MOCK") == "1" or not os.environ.get("ANTHROPIC_API_KEY")


def _local_mode() -> bool:  # desktop app: no credits gate (checked at RUNTIME,
    return os.environ.get("LOCAL_MODE") == "1"  # so .env loaded after import still works)


def _ensure_credits(user: str, cost: int):
    """Pre-check balance WITHOUT charging. 402 JSONResponse if short, else None.
    We bill only after the work succeeds (see _charge_now), so a failed
    ingest/generation never costs the user credits."""
    if _local_mode() or get_balance is None:
        return None  # local desktop app, or credits not wired — do the work free
    if get_balance(user) < cost:
        return JSONResponse({"error": "Insufficient credits", "need": cost}, status_code=402)
    return None


def _charge_now(user: str, cost: int) -> None:
    """Deduct credits after successful work. Best-effort; never blocks a result."""
    if _local_mode() or charge is None or cost <= 0:
        return
    try:
        charge(user, cost)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@builder_router.get("/api/builder/health")
async def health():
    return {"mock": _mock_mode(), "model": _model()}


@builder_router.post("/api/builder/generate")
def generate(request: Request, payload: dict = Body(...)):
    try:
        x_user = _req_identity(request)
        mode = (payload.get("mode") or "text").strip()
        targets = [t for t in (payload.get("targets") or []) if t in TARGET_GUIDE]
        if not targets:
            return JSONResponse(
                {"error": "No valid targets. Choose from: pine, ninjatrader, mt5."},
                status_code=400,
            )
        if mode not in ("text", "link"):
            return JSONResponse({"error": "mode must be 'text' or 'link'."}, status_code=400)

        # A dropped stream sends the client back here with the same key. If that
        # build already finished, hand back the result instead of doing — and
        # charging for — the whole thing again.
        _key = str(payload.get("build_key") or "")[:64]
        cached = _cache_get(x_user, _key)
        if cached is not None:
            return {**cached, "recovered": True}

        mock = _mock_mode()
        _action = "build_link" if mode == "link" else "build_text"
        _chosen = (payload.get("model") or "").strip()
        _iv = float(payload.get("frame_interval") or 0)
        _cx = (payload.get("complexity") or "").strip()
        _tp = max(1, min(int(payload.get("tp_levels") or 1), 5))
        _tag(_action, x_user, _chosen, _cx)
        cost = _price(_action, len(targets), _iv, _chosen, _cx)
        _set_interval(_iv)

        if not mock:
            blocked = _ensure_credits(x_user, cost)
            if blocked is not None:
                return blocked
        else:
            cost = 0  # never charge in mock mode

        if mode == "link":
            url = (payload.get("url") or "").strip()
            if not url:
                return JSONResponse({"error": "url is required for link mode."}, status_code=400)
            if mock:
                spec = _json_safe(MOCK_SPEC)
                codes = [_mock_code(t, url) for t in targets]
                return {"ok": True, "spec": spec, "codes": codes, "cost": cost}
            ingest = ingest_video(url)  # may raise with a clear message
            analyze_frames(ingest["frames"])
            spec = extract_strategy(ingest)
            if ingest.get("note"):
                spec.setdefault("assumptions", []).insert(0, ingest["note"])
            source_url = url
        else:
            description = (payload.get("description") or "").strip()
            if not description:
                return JSONResponse(
                    {"error": "description is required for text mode."}, status_code=400
                )
            if mock:
                spec = _json_safe(MOCK_SPEC)
                codes = [_mock_code(t, "text-mode input") for t in targets]
                return {"ok": True, "spec": spec, "codes": codes, "cost": cost}
            spec = extract_strategy_from_text(description)
            source_url = "text-mode input"

        codes = [generate_code(spec, source_url, t, _tp) for t in targets]
        _charge_now(x_user, cost)  # bill only now that generation succeeded
        result = {
            "ok": True,
            "spec": _json_safe(spec),
            "buildId": _remember(x_user, spec, codes, mode,
                                 (payload.get("url") or payload.get("description") or ""),
                                 targets, _model(), _chosen, cost),
            "codes": [_json_safe(c) for c in codes],
            "cost": cost,
        }
        _cache_put(x_user, _key, result)
        return result
    except Exception as e:
        # Charging happens only after generation succeeds, so an exception here
        # means the customer still has their credits — the message says so.
        return JSONResponse({"error": humanise_model_error(e)}, status_code=500)


# Completed builds, keyed by the client's build_key, so a dropped stream can be
# recovered without running — or charging — the work a second time.
_BUILD_CACHE: dict = {}
_BUILD_CACHE_TTL = 900


def _cache_put(user: str, key: str, result: dict) -> None:
    if not key:
        return
    now = time.time()
    for k, (ts, _u, _r) in list(_BUILD_CACHE.items()):
        if now - ts > _BUILD_CACHE_TTL:
            _BUILD_CACHE.pop(k, None)
    _BUILD_CACHE[key] = (now, user, result)


def _cache_get(user: str, key: str):
    """Only the user who paid for a build may recover it."""
    if not key:
        return None
    hit = _BUILD_CACHE.get(key)
    if not hit:
        return None
    ts, owner, result = hit
    if time.time() - ts > _BUILD_CACHE_TTL or owner != user:
        return None
    return result


_SSE_HEARTBEAT_SEC = 12


def _with_heartbeat(source):
    """Keep the SSE connection alive across long silences.

    A build spends minutes inside a single model call, emitting nothing. Proxies
    — HF's edge included — close a connection that has gone quiet, which the
    browser then reports as "network error" after the work is already done and
    paid for. Producing the events on a worker thread lets the response keep
    sending comment frames while that call is in flight; comments are ignored by
    EventSource, so nothing downstream has to change."""
    import queue
    import threading

    q: "queue.Queue" = queue.Queue(maxsize=64)
    DONE = object()

    def produce():
        try:
            for chunk in source:
                q.put(chunk)
        except Exception as exc:                # never strand the reader
            try:
                q.put(_sse({"type": "error", "message": str(exc) or exc.__class__.__name__}))
            except Exception:
                pass
        finally:
            q.put(DONE)

    threading.Thread(target=produce, daemon=True).start()

    while True:
        try:
            item = q.get(timeout=_SSE_HEARTBEAT_SEC)
        except queue.Empty:
            yield ": keepalive\n\n"
            continue
        if item is DONE:
            return
        yield item


def _sse(obj) -> str:
    return "data: " + json.dumps(obj) + "\n\n"


_LABEL = {"pine": "Pine", "ninjatrader": "NinjaScript", "mt5": "MQL5"}


@builder_router.post("/api/builder/generate_stream")
def generate_stream(request: Request, payload: dict = Body(...)):
    """Same as /generate but streams real per-stage progress + the captured
    screenshots over Server-Sent Events, so the UI shows a live log."""
    x_user = _req_identity(request)
    mode = (payload.get("mode") or "text").strip()
    targets = [t for t in (payload.get("targets") or []) if t in TARGET_GUIDE]
    mock = _mock_mode()
    _action = "build_link" if mode == "link" else "build_text"
    _chosen = (payload.get("model") or "").strip()
    _iv = float(payload.get("frame_interval") or 0)
    _cx = (payload.get("complexity") or "").strip()
    _tp = max(1, min(int(payload.get("tp_levels") or 1), 5))
    _tag(_action, x_user, _chosen, _cx)
    cost = _price(_action, len(targets), _iv, _chosen, _cx)
    _set_interval(_iv)

    def gen():
        try:
            if mode not in ("text", "link"):
                yield _sse({"type": "error", "message": "mode must be 'text' or 'link'."}); return
            if not targets:
                yield _sse({"type": "error", "message": "No valid targets."}); return
            if not mock and not _local_mode() and get_balance is not None and get_balance(x_user) < cost:
                yield _sse({"type": "error", "code": 402, "message": "Insufficient credits", "need": cost}); return
            realcost = 0 if (mock or _local_mode()) else cost

            yield _sse({"type": "status", "message": "Starting…", "pct": 3})

            if mode == "link":
                url = (payload.get("url") or "").strip()
                if not url:
                    yield _sse({"type": "error", "message": "url is required for link mode."}); return
                source_url = url
                if mock:
                    spec = _json_safe(MOCK_SPEC)
                    yield _sse({"type": "status", "message": "Loading sample…", "pct": 45})
                else:
                    yield _sse({"type": "status", "message": "Downloading video & captions…", "pct": 8})
                    ingest = ingest_video(url)
                    n = len(ingest.get("frames", []))
                    if ingest.get("note"):
                        yield _sse({"type": "status", "message": ingest["note"]})
                    yield _sse({"type": "ingest", "title": ingest.get("title"),
                                "durationSec": ingest.get("durationSec"), "frameCount": n,
                                "transcriptSource": ingest.get("transcriptSource")})
                    yield _sse({"type": "status", "pct": 22, "message": (
                        f"Reading {n} chart screenshots…" if n
                        else "No screenshots available — working from the text alone…")})
                    analyze_frames(ingest["frames"])
                    _fr = ingest["frames"]
                    for f in _fr:  # one event per frame — small SSE lines, screenshots pop in live
                        yield _sse({"type": "frame", "total": len(_fr), "frame": {
                            "index": f["index"], "timestampSec": f["timestampSec"],
                            "mediaType": f["mediaType"], "dataBase64": f["dataBase64"],
                            "note": f.get("note", "")}})
                    yield _sse({"type": "status", "pct": 55, "message": (
                        "Reconstructing the strategy from the charts…" if n
                        else "Reconstructing the strategy from the description…")})
                    spec = _json_safe(extract_strategy(ingest))
            else:
                description = (payload.get("description") or "").strip()
                if not description:
                    yield _sse({"type": "error", "message": "description is required for text mode."}); return
                source_url = "text-mode input"
                if mock:
                    spec = _json_safe(MOCK_SPEC)
                else:
                    yield _sse({"type": "status", "message": "Reconstructing your strategy…", "pct": 45})
                    spec = _json_safe(extract_strategy_from_text(description))

            yield _sse({"type": "spec", "spec": spec})
            codes = []
            for i, t in enumerate(targets):
                yield _sse({"type": "status", "message": f"Writing {_LABEL.get(t, t)} code…",
                            "pct": 62 + int(i / max(len(targets), 1) * 32)})
                c = _mock_code(t, source_url) if mock else _json_safe(generate_code(spec, source_url, t, _tp))
                codes.append(c)
                yield _sse({"type": "code", "code": c})
            if not mock:
                _charge_now(x_user, realcost)
            _bid = _remember(x_user, spec, codes, mode,
                             (payload.get("url") or payload.get("description") or ""),
                             targets, _model(), _chosen, realcost)
            _cache_put(x_user, str(payload.get("build_key") or "")[:64],
                       {"ok": True, "spec": spec, "codes": codes,
                        "cost": realcost, "buildId": _bid})
            yield _sse({"type": "done", "spec": spec, "codes": codes,
                        "cost": realcost, "buildId": _bid})
        except Exception as e:
            # str(KeyError) is just the key name, which reads as gibberish to a
            # customer ("Build failed: 'sourceUrl'"). Name the fault type when the
            # message alone carries no meaning.
            _msg = str(e) or e.__class__.__name__
            if isinstance(e, (KeyError, IndexError, AttributeError, TypeError)):
                _msg = f"Internal error while building ({e.__class__.__name__}: {_msg}). " \
                       "Nothing was charged for this build."
            yield _sse({"type": "error", "message": _msg})

    return StreamingResponse(_with_heartbeat(gen()), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@builder_router.post("/api/builder/fix")
def fix(request: Request, payload: dict = Body(...)):
    try:
        x_user = _req_identity(request)
        target = payload.get("target")
        code = payload.get("code") or ""
        error_text = payload.get("error") or ""
        if target not in TARGET_GUIDE:
            return JSONResponse(
                {"error": "Invalid target. Choose from: pine, ninjatrader, mt5."},
                status_code=400,
            )
        if not code.strip():
            return JSONResponse({"error": "code is required."}, status_code=400)

        mock = _mock_mode()
        cost = 3
        _tag("fix", x_user)
        if not mock:
            blocked = _ensure_credits(x_user, cost)
            if blocked is not None:
                return blocked
        else:
            cost = 0

        if mock:
            return {
                "ok": True,
                "code": code,
                "notes": ["MOCK: returned code unchanged. Set ANTHROPIC_API_KEY for a real fix."],
                "cost": cost,
            }

        res = fix_code(target, code, error_text)
        _charge_now(x_user, cost)  # bill only on a successful fix
        return {"ok": True, "code": res["code"], "notes": res["notes"], "cost": cost}
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@builder_router.post("/api/builder/revise")
def revise(request: Request, payload: dict = Body(...)):
    """Ask the AI to add to / modify the strategy in plain English."""
    try:
        x_user = _req_identity(request)
        target = payload.get("target")
        code = payload.get("code") or ""
        request_text = payload.get("request") or payload.get("instruction") or ""
        if target not in TARGET_GUIDE:
            return JSONResponse(
                {"error": "Invalid target. Choose from: pine, ninjatrader, mt5."},
                status_code=400,
            )
        if not code.strip():
            return JSONResponse({"error": "code is required."}, status_code=400)
        if not request_text.strip():
            return JSONResponse({"error": "Describe the change you want first."}, status_code=400)

        mock = _mock_mode()
        cost = 4
        _tag("revise", x_user)
        if not mock:
            blocked = _ensure_credits(x_user, cost)
            if blocked is not None:
                return blocked
        else:
            cost = 0

        if mock:
            return {
                "ok": True,
                "code": code,
                "notes": ["MOCK: returned code unchanged. Set ANTHROPIC_API_KEY for a real revision."],
                "cost": cost,
            }

        res = revise_code(target, code, request_text)
        _charge_now(x_user, cost)  # bill only on a successful revision
        return {"ok": True, "code": res["code"], "notes": res["notes"], "cost": cost}
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@builder_router.post("/api/builder/improve")
def improve(request: Request, payload: dict = Body(...)):
    """AI improves the strategy toward a chosen goal, given its backtest results."""
    try:
        x_user = _req_identity(request)
        target = payload.get("target")
        code = payload.get("code") or ""
        results = payload.get("results") or ""
        goal = payload.get("goal") or "risk"
        if target not in TARGET_GUIDE:
            return JSONResponse({"error": "Invalid target."}, status_code=400)
        if not code.strip():
            return JSONResponse({"error": "code is required."}, status_code=400)

        # optional Strategy Tester screenshot (data URL or raw base64) → vision
        results_image = None
        img = payload.get("results_image") or ""
        if img:
            media_type = "image/png"
            data = img
            if img.startswith("data:"):
                try:
                    head, data = img.split(",", 1)
                    media_type = head.split(":", 1)[1].split(";", 1)[0] or "image/png"
                except Exception:
                    data = ""
            if data:
                if len(data) > 12 * 1024 * 1024:
                    return JSONResponse({"error": "Screenshot too large (max ~9 MB)."}, status_code=400)
                results_image = {"media_type": media_type, "data": data}

        if not results.strip() and not results_image:
            return JSONResponse({"error": "Provide backtest results — paste text or upload a screenshot/file."}, status_code=400)

        mock = _mock_mode()
        cost = 5
        _tag("improve", x_user)
        if not mock:
            blocked = _ensure_credits(x_user, cost)
            if blocked is not None:
                return blocked
        else:
            cost = 0

        if mock:
            return {"ok": True, "code": code,
                    "notes": ["MOCK: unchanged. Set ANTHROPIC_API_KEY to improve."], "cost": cost}

        try:
            res = improve_code(target, code, results, goal, results_image)
        except Exception as e:
            if "image" in str(e).lower():
                return JSONResponse(
                    {"error": "Couldn't read that screenshot — upload a clear PNG/JPG of the Strategy Tester, "
                              "or paste the numbers as text."}, status_code=200)
            raise
        _charge_now(x_user, cost)
        return {"ok": True, "code": res["code"], "notes": res["notes"], "cost": cost}
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


@builder_router.post("/api/builder/search")
def search(request: Request, payload: dict = Body(...)):
    """Search YouTube/Instagram for strategy videos (free — no credits)."""
    try:
        query = (payload.get("query") or "").strip()
        if not query:
            return JSONResponse({"error": "Enter a search query."}, status_code=400)
        return search_videos(query, payload.get("platform") or "youtube", payload.get("limit") or 8)
    except Exception as e:
        return JSONResponse({"ok": False, "error": str(e)}, status_code=200)


@builder_router.post("/api/builder/combine")
def combine(request: Request, payload: dict = Body(...)):
    """Merge >=2 built strategy specs into one improved strategy + code it."""
    try:
        x_user = _req_identity(request)
        specs = payload.get("specs") or []
        targets = [t for t in (payload.get("targets") or []) if t in TARGET_GUIDE]
        if not isinstance(specs, list) or len(specs) < 2:
            return JSONResponse({"error": "Build at least 2 strategies to combine."}, status_code=400)
        if not targets:
            return JSONResponse({"error": "Pick at least one platform."}, status_code=400)

        mock = _mock_mode()
        cost = 8
        _tag("combine", x_user)
        if not mock:
            blocked = _ensure_credits(x_user, cost)
            if blocked is not None:
                return blocked
        else:
            cost = 0

        if mock:
            return {"ok": True, "spec": _json_safe(MOCK_SPEC),
                    "codes": [_mock_code(t, "combined") for t in targets], "cost": cost}

        res = combine_specs(specs, targets, payload.get("name") or "")
        _charge_now(x_user, cost)
        return {"ok": True, "spec": _json_safe(res["spec"]),
                "codes": [_json_safe(c) for c in res["codes"]], "cost": cost}
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)
