"""Paper trading — what a signal would actually have made, on live prices.

The point of this module is verification, not simulation for its own sake. A
plan that reads well on a chart is worthless if it loses money, and the only
honest way to know is to record the level the moment it was published and then
mark it against real prices that arrive afterwards.

Three rules keep the numbers truthful, and each exists because the opposite is
the standard way these things flatter themselves:

  1. Entry, stop and targets are frozen at the moment the trade opens. Nothing
     is re-read later, so a level cannot quietly move to where it would have won.
  2. A position is only ever resolved against bars that closed AFTER it opened.
     Marking against the bar you entered on is lookahead, and it turns a losing
     system into a winning one on paper.
  3. When a single bar's range covers both the stop and a target, the stop wins.
     Without tick data there is no way to know which came first, and assuming the
     favourable order is how a backtest lies.

Positions are marked lazily, whenever they are looked at, using the same cached
bars the analysis uses — no scheduler, which suits a Space that sleeps.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import APIRouter, Body, Request
from fastapi.responses import JSONResponse

from db import LOCK, get_conn

_SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_trades (
    id          TEXT PRIMARY KEY,
    user_id     TEXT,
    symbol      TEXT,
    side        TEXT,          -- buy | sell
    entry       REAL,
    stop_loss   REAL,
    tp1         REAL,
    tp2         REAL,
    tp3         REAL,
    size        REAL,          -- units; 1.0 = "one unit of risk"
    risk_pct    REAL,
    status      TEXT,          -- open | won | lost | closed
    opened      REAL,          -- epoch when the trade was published
    opened_bar  REAL,          -- epoch of the newest bar at that moment
    closed      REAL,
    exit_price  REAL,
    exit_reason TEXT,          -- tp1 | tp2 | tp3 | stop | manual
    pnl         REAL,          -- in price units
    pnl_r       REAL,          -- in R: the only comparable unit across instruments
    source      TEXT,
    note        TEXT
);
CREATE INDEX IF NOT EXISTS paper_user_idx ON paper_trades (user_id, opened);
"""


def ensure_schema() -> None:
    with LOCK:
        conn = get_conn()
        conn.executescript(_SCHEMA)
        conn.commit()


def _identity(request: Request) -> str:
    from auth import current_identity

    return current_identity(request)


def _err(msg: str, code: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=code)


def _num(v, default=0.0) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return default if f != f else f


def _bars_after(symbol: str, since: float):
    """Bars that closed after `since`, newest last. Returns [] when the
    instrument has no real data — a paper result must never be marked against
    generated prices."""
    try:
        from engine_core import market

        tf = "H1"
        if market.data_source(symbol, tf).startswith("synthetic"):
            return []
        bars = market.get_bars(symbol, tf)
    except Exception:
        return []
    out = []
    try:
        n = len(bars.close)
        for i in range(n):
            t = float(bars.time[i])
            if t > since:
                out.append((t, float(bars.high[i]), float(bars.low[i]), float(bars.close[i])))
    except Exception:
        return []
    return out


def _settle(row) -> dict[str, Any]:
    """Mark one trade against bars that arrived after it opened, and close it if
    a level was touched. Writes back only when something actually changed."""
    d = {k: row[k] for k in row.keys()}
    if d["status"] != "open":
        return d

    bars = _bars_after(d["symbol"], d["opened_bar"] or d["opened"] or 0)
    if not bars:
        return d

    entry, stop = d["entry"], d["stop_loss"]
    risk = abs(entry - stop)
    if risk <= 0:
        return d
    long_ = d["side"] == "buy"

    # Targets furthest last, so the best one reached in a bar is the one taken.
    targets = [(name, d[name]) for name in ("tp1", "tp2", "tp3") if d[name]]
    targets.sort(key=lambda t: t[1], reverse=not long_)

    exit_price = exit_reason = None
    for _t, hi, lo, _c in bars:
        hit_stop = (lo <= stop) if long_ else (hi >= stop)
        hit = None
        for name, level in targets:
            if (hi >= level) if long_ else (lo <= level):
                hit = (name, level)
        # Stop first when one bar covers both: without ticks the order is
        # unknowable, and guessing in our favour is how a backtest lies.
        if hit_stop:
            exit_price, exit_reason = stop, "stop"
            break
        if hit:
            exit_price, exit_reason = hit[1], hit[0]
            break

    if exit_price is None:
        d["unrealised_r"] = round(
            ((bars[-1][3] - entry) if long_ else (entry - bars[-1][3])) / risk, 3)
        d["last_price"] = bars[-1][3]
        return d

    pnl = (exit_price - entry) if long_ else (entry - exit_price)
    d.update(status="won" if pnl > 0 else "lost", closed=time.time(),
             exit_price=exit_price, exit_reason=exit_reason,
             pnl=round(pnl, 8), pnl_r=round(pnl / risk, 3))
    try:
        with LOCK:
            conn = get_conn()
            conn.execute(
                "UPDATE paper_trades SET status=?, closed=?, exit_price=?, exit_reason=?,"
                " pnl=?, pnl_r=? WHERE id=?",
                (d["status"], d["closed"], d["exit_price"], d["exit_reason"],
                 d["pnl"], d["pnl_r"], d["id"]))
            conn.commit()
    except Exception:
        pass
    return d


def open_trade(user_id: str, *, symbol: str, side: str, entry: float, stop_loss: float,
               tp1: float = 0, tp2: float = 0, tp3: float = 0, risk_pct: float = 0.5,
               source: str = "") -> str | None:
    """Record a paper position. Returns its id, or None if it was not valid."""
    if user_id in ("guest", "") or side not in ("buy", "sell"):
        return None
    if entry <= 0 or stop_loss <= 0 or entry == stop_loss:
        return None

    # The bar the trade opened on is remembered so settlement can refuse to look
    # at it — see rule 2 in the module docstring.
    opened_bar = 0.0
    try:
        from engine_core import market

        bars = market.get_bars(symbol, "H1")
        opened_bar = float(bars.time[-1])
    except Exception:
        opened_bar = time.time()

    tid = uuid.uuid4().hex
    try:
        with LOCK:
            conn = get_conn()
            conn.execute(
                "INSERT INTO paper_trades (id, user_id, symbol, side, entry, stop_loss,"
                " tp1, tp2, tp3, size, risk_pct, status, opened, opened_bar, closed,"
                " exit_price, exit_reason, pnl, pnl_r, source, note)"
                " VALUES (?,?,?,?,?,?,?,?,?,1.0,?,'open',?,?,0,0,'',0,0,?,'')",
                (tid, user_id, symbol, side, entry, stop_loss, tp1, tp2, tp3,
                 risk_pct, time.time(), opened_bar, source[:120]))
            conn.commit()
        return tid
    except Exception:
        return None


def summarise(rows: list[dict]) -> dict[str, Any]:
    """Headline numbers. Reported in R — profit divided by the risk taken —
    because it is the only unit that compares a gold trade to a EURUSD one."""
    closed = [r for r in rows if r.get("status") in ("won", "lost")]
    wins = [r for r in closed if r.get("pnl_r", 0) > 0]
    losses = [r for r in closed if r.get("pnl_r", 0) <= 0]
    total_r = round(sum(r.get("pnl_r", 0) for r in closed), 2)
    gross_win = sum(r["pnl_r"] for r in wins)
    gross_loss = abs(sum(r["pnl_r"] for r in losses))
    return {
        "open": len([r for r in rows if r.get("status") == "open"]),
        "closed": len(closed),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(100.0 * len(wins) / len(closed), 1) if closed else None,
        "total_r": total_r,
        "avg_r": round(total_r / len(closed), 3) if closed else None,
        "best_r": round(max((r["pnl_r"] for r in closed), default=0), 2),
        "worst_r": round(min((r["pnl_r"] for r in closed), default=0), 2),
        # Undefined rather than infinite when nothing has lost yet — a made-up
        # number here would be the most flattering one on the page.
        "profit_factor": round(gross_win / gross_loss, 2) if gross_loss > 0 else None,
        "unrealised_r": round(sum(r.get("unrealised_r", 0) for r in rows
                                  if r.get("status") == "open"), 2),
    }


paper_router = APIRouter(prefix="/api/paper", tags=["paper"])


@paper_router.get("/trades")
def list_trades(request: Request, limit: int = 200):
    uid = _identity(request)
    if uid in ("guest", ""):
        return {"trades": [], "summary": summarise([])}
    rows = get_conn().execute(
        "SELECT * FROM paper_trades WHERE user_id = ? ORDER BY opened DESC LIMIT ?",
        (uid, max(1, min(limit, 500))),
    ).fetchall()
    trades = [_settle(r) for r in rows]
    return {"trades": trades, "summary": summarise(trades)}


@paper_router.post("/trades")
async def create_trade(request: Request, payload: dict = Body(default={})):
    """Open a paper position — same validation as a live one, so the paper record
    and the real trade cannot diverge in what they consider a legal setup."""
    uid = _identity(request)
    if uid in ("guest", ""):
        return _err("Log in to paper trade.", 401)

    b = payload or {}
    symbol = str(b.get("symbol") or "").strip().upper()[:24]
    side = str(b.get("side") or "").strip().lower()
    entry, sl = _num(b.get("entry")), _num(b.get("stop_loss"))
    if not symbol or side not in ("buy", "sell"):
        return _err("An instrument and a side are required.")
    if entry <= 0 or sl <= 0:
        return _err("An entry and a stop are both required.")
    if side == "buy" and sl >= entry:
        return _err("For a buy, the stop must be below the entry.")
    if side == "sell" and sl <= entry:
        return _err("For a sell, the stop must be above the entry.")

    tid = open_trade(uid, symbol=symbol, side=side, entry=entry, stop_loss=sl,
                     tp1=_num(b.get("tp1")), tp2=_num(b.get("tp2")),
                     tp3=_num(b.get("tp3")), risk_pct=_num(b.get("risk_pct"), 0.5),
                     source=str(b.get("source") or "paper"))
    if not tid:
        return _err("That trade could not be recorded.")
    return {"ok": True, "id": tid}


@paper_router.post("/trades/{tid}/close")
def close_trade(tid: str, request: Request):
    """Close at the latest available price."""
    uid = _identity(request)
    row = get_conn().execute(
        "SELECT * FROM paper_trades WHERE id = ? AND user_id = ?", (tid, uid)).fetchone()
    if row is None:
        return _err("No such trade.", 404)
    if row["status"] != "open":
        return _err("That trade is already closed.", 409)

    bars = _bars_after(row["symbol"], 0)
    if not bars:
        return _err("No price data for that instrument right now.", 503)
    price = bars[-1][3]
    risk = abs(row["entry"] - row["stop_loss"]) or 1
    pnl = (price - row["entry"]) if row["side"] == "buy" else (row["entry"] - price)
    with LOCK:
        conn = get_conn()
        conn.execute(
            "UPDATE paper_trades SET status='closed', closed=?, exit_price=?,"
            " exit_reason='manual', pnl=?, pnl_r=? WHERE id=?",
            (time.time(), price, round(pnl, 8), round(pnl / risk, 3), tid))
        conn.commit()
    return {"ok": True, "exit_price": price, "pnl_r": round(pnl / risk, 3)}
