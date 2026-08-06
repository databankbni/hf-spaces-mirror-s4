"""
pine_kb.py — Pine Script v6 knowledge base + linter.

Two jobs, both aimed at ONE goal: the AI Builder should stop emitting Pine that
fails to compile.

  1. PINE_V6_KB — an authoritative, curated rule set (distilled from TradingView's
     official v5->v6 migration guide plus every compile error we've actually hit).
     It is injected into the system prompt on EVERY Pine generation so the model
     builds with the real rules in front of it, not from stale memory.

  2. lint_pine(code) — a conservative post-processor that auto-fixes the handful of
     mechanical mistakes the model still slips in (wrong version tag, removed params,
     bad commission constant) and FLAGS the structural ones it can't safely rewrite,
     so the builder can surface or self-correct them before the user ever sees them.

Grow this file as new error classes appear — it is the single source of truth.
"""
from __future__ import annotations
import re

# --------------------------------------------------------------------------- #
# The knowledge base (injected into codegen).  High-signal, error-focused.
# --------------------------------------------------------------------------- #
PINE_V6_KB = r"""
=== PINE SCRIPT v6 — HARD RULES (follow EXACTLY or the script will not compile) ===

VERSION
- First line MUST be `//@version=6`. Never v4/v5 syntax.

DECLARATION
- A strategy MUST call `strategy(...)` (not `indicator(...)`) as its first statement,
  with `overlay=true` when it plots on price.
- Commission constants are ONLY: `strategy.commission.percent`,
  `strategy.commission.cash_per_order`, `strategy.commission.cash_per_contract`.
  `strategy.commission.per_order` DOES NOT EXIST — never write it.

CRITICAL — ta.* AND FUNCTIONS WITH HISTORY MUST BE CALLED EVERY BAR (top level)
- Never call `ta.*` (ta.rsi, ta.ema, ta.sma, ta.atr, ta.crossover, ta.valuewhen,
  ta.highest, ta.barssince, request.security, etc.) INSIDE an `if`, a ternary `?:`,
  a `for`/`while`, or a function argument that may be skipped. Doing so triggers
  "The function should be called on each calculation for consistency" (CW10003) or
  inconsistent results.
- ALWAYS assign every indicator to a variable at the top level on every bar, THEN
  use that variable inside conditions:
      WRONG:  if close > open and ta.rsi(close,14) > 50
      RIGHT:  rsi = ta.rsi(close, 14)
              if close > open and rsi > 50

STRATEGY ORDER FUNCTIONS
- The `when=` parameter is REMOVED from strategy.entry/close/exit/order. Gate with `if`:
      WRONG:  strategy.entry("L", strategy.long, when = longCond)
      RIGHT:  if longCond
                  strategy.entry("L", strategy.long)

TYPE SYSTEM (v6 is strict)
- int/float are NOT implicitly cast to bool. Wrap: `bool(x)` in a condition, e.g.
  `bool(barsSince) ? a : b`.
- `bool` values CANNOT be `na`. Initialise flags to `true`/`false`, never `na`.
  Test with `if not flag`, not `if flag == na`.
- `na()`, `nz()`, `fixnan()` no longer accept bool arguments — don't call them on bools.
- A `switch`/`ternary` that returns a unique type (plot.style_*, color, line style…)
  MUST include a default `=> ...` branch.
- Const int division can be fractional: `5/2` is `2.5`. Use `int(5/2)` for integer.
- A `var`/reassigned variable becomes `series`; it cannot be used where a `simple`
  or `input` int is required (e.g. some length args). Use an `input.int(...)` or a
  plain const for lengths.

PLOT / STYLE
- `transp=` is REMOVED. Use `color.new(col, 80)` for transparency.
- `linewidth` must be >= 1. `offset` must be a `simple` value, not `series`.
- Do not pass the same named parameter twice.

MISC
- `timeframe.period` always has a multiplier: compare to `"1D"`, `"60"`, `"1W"` — never `"D"`.
- `request.security(sym, tf, expr)` — call at top level; `dynamic_requests` is true by
  default in v6 (no need to set it).
- The `[]` history operator cannot be applied to literals/constants, and for UDT
  fields reference the object first: `(obj[10]).field`, not `obj.field[10]`.
- Balance every `(`/`)` and `[`/`]`; a truncated line gives "Mismatched input"/"Missing
  closing parenthesis".

=== VALIDATED v6 SKELETON (shape every strategy like this) ===
//@version=6
strategy("Name", overlay=true, initial_capital=10000,
     default_qty_type=strategy.percent_of_equity, default_qty_value=10,
     commission_type=strategy.commission.percent, commission_value=0.04)

// 1) inputs
rsiLen   = input.int(14, "RSI Length", minval=1)
emaLen   = input.int(200, "Trend EMA", minval=1)

// 2) indicators — ALWAYS top level, every bar
rsi   = ta.rsi(close, rsiLen)
emaTr = ta.ema(close, emaLen)

// 3) conditions — use the variables, never call ta.* here
longCond  = rsi < 30 and close > emaTr
exitCond  = rsi > 70

// 4) orders — gate with if, no when=
if longCond
    strategy.entry("Long", strategy.long)
if exitCond
    strategy.close("Long")
"""


def pine_kb_prompt() -> str:
    """The block appended to the Pine codegen system prompt on every build."""
    return PINE_V6_KB


# --------------------------------------------------------------------------- #
# Linter — conservative auto-fixes + flags for what it can't safely rewrite.
# --------------------------------------------------------------------------- #

# (regex, replacement, human note) — only SURE-THING mechanical fixes.
_AUTO_FIXES = [
    (re.compile(r"//@version\s*=\s*[1-5]\b"), "//@version=6",
     "forced //@version=6"),
    (re.compile(r"strategy\.commission\.per_order\b"), "strategy.commission.cash_per_order",
     "strategy.commission.per_order -> cash_per_order"),
    # drop the removed transp= param (with or without a leading comma)
    (re.compile(r"\s*,\s*transp\s*=\s*\d+"), "",
     "removed deprecated transp= parameter"),
    (re.compile(r"\btransp\s*=\s*\d+\s*,?"), "",
     "removed deprecated transp= parameter"),
]


def _balanced(code: str) -> list[str]:
    warns = []
    for op, cl, name in (("(", ")", "parenthesis"), ("[", "]", "bracket")):
        # ignore delimiters inside strings/comments crudely: strip them first
        stripped = re.sub(r'"[^"]*"|//[^\n]*', "", code)
        if stripped.count(op) != stripped.count(cl):
            warns.append(f"unbalanced {name}: {stripped.count(op)} '{op}' vs {stripped.count(cl)} '{cl}'")
    return warns


def lint_pine(code: str) -> tuple[str, list[str], list[str]]:
    """Return (fixed_code, fixes_applied, warnings).

    fixes_applied: mechanical corrections we made automatically.
    warnings: structural problems the model should be asked to fix (we don't guess)."""
    if not code:
        return code, [], []
    fixes: list[str] = []
    for rx, repl, note in _AUTO_FIXES:
        if rx.search(code):
            code = rx.sub(repl, code)
            if note not in fixes:
                fixes.append(note)

    # ensure a version line exists
    if not re.search(r"//@version\s*=\s*6", code):
        code = "//@version=6\n" + code
        fixes.append("added missing //@version=6")

    warns: list[str] = []
    warns += _balanced(code)
    if re.search(r"strategy\.(entry|close|exit|order)\s*\([^)]*\bwhen\s*=", code):
        warns.append("strategy.* uses removed when= — gate the call with `if` instead")
    # ta.* called inside an if-condition on the same line (common CW10003 cause)
    for m in re.finditer(r"^\s*if\b[^\n]*\bta\.\w+\s*\(", code, re.MULTILINE):
        warns.append("ta.* called inside an `if` condition — assign it to a variable at top level (CW10003)")
        break
    if re.search(r'timeframe\.period\s*==\s*"[A-Za-z]"', code):
        warns.append('timeframe.period compared to a code without a multiplier (use "1D" not "D")')

    return code, fixes, warns
