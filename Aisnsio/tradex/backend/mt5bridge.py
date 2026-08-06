"""MT5 bridge — the platform publishes signals, the user's terminal places them.

Why this shape (see docs/DECISIONS.md ADR-002): TradingView has no third-party
order API, so "trade from the chart" is not buildable by anyone. Execution instead
runs where the user's account already lives — MetaTrader 5.

The direction of trust matters and is deliberate:

  * The platform never holds broker credentials, never connects to a broker, and
    never moves anyone's money. It publishes a signal and records what came back.
  * The Expert Advisor running on the user's own terminal pulls signals over
    HTTPS with a bridge token, applies the user's own risk limits, and places the
    order locally. If the user closes the terminal, nothing trades.

That means a compromise of this server cannot drain an account — the worst it can
do is publish a bad signal, which the EA's own limits are there to contain.

Wire-up (main.py):

    from mt5bridge import mt5bridge_router, ensure_schema as _ensure_bridge_schema
    _ensure_bridge_schema()
    app.include_router(mt5bridge_router)
"""

from __future__ import annotations

import hashlib
import secrets
import time
import uuid
from typing import Any

from fastapi import APIRouter, Body, Header, Request
from fastapi.responses import JSONResponse

from db import LOCK, get_conn

# Terminals that can run a bridge client. NinjaTrader matters beyond its own
# users: it connects to Tradovate and Rithmic as brokers, so a NinjaTrader bridge
# is how a futures trader on either of those actually receives a trade. We do not
# hold a Tradovate or Rithmic credential to do it, which is the point.
PLATFORMS = {
    "mt5": "MetaTrader 5",
    "ninjatrader": "NinjaTrader (incl. Tradovate and Rithmic connections)",
}


def _platform(v, default="mt5") -> str:
    v = str(v or "").strip().lower()
    return v if v in PLATFORMS else default


# A signal the EA has not collected within this window is stale and will not be
# handed out. A trade plan built on bars from an hour ago is not the same trade.
SIGNAL_TTL_SEC = 15 * 60

MAX_PENDING_PER_USER = 20

_SCHEMA = """
CREATE TABLE IF NOT EXISTS mt5_tokens (
    id          TEXT PRIMARY KEY,
    user_id     TEXT,
    token_hash  TEXT,          -- sha256 of the raw token; the raw is shown once
    hint        TEXT,          -- last 4 chars, so the owner can tell tokens apart
    label       TEXT,
    created     REAL,
    last_seen   REAL,
    account     TEXT,          -- MT5 login the EA reported, for the user's own check
    platform    TEXT,          -- mt5 | ninjatrader
    revoked     INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS mt5tok_user_idx ON mt5_tokens (user_id);
CREATE INDEX IF NOT EXISTS mt5tok_hash_idx ON mt5_tokens (token_hash);

CREATE TABLE IF NOT EXISTS mt5_signals (
    id          TEXT PRIMARY KEY,
    user_id     TEXT,
    symbol      TEXT,
    side        TEXT,          -- buy | sell
    order_type  TEXT,          -- market | limit | stop
    entry       REAL,
    stop_loss   REAL,
    tp1         REAL,
    tp2         REAL,
    tp3         REAL,
    risk_pct    REAL,
    status      TEXT,          -- pending | delivered | placed | rejected | expired | cancelled
    platform    TEXT,          -- which terminal this is for: mt5 | ninjatrader
    source      TEXT,          -- where the plan came from, e.g. 'analysis EURUSD H1'
    created     REAL,
    delivered   REAL,
    acked       REAL,
    tickets     TEXT,          -- comma-separated MT5 tickets the EA opened
    note        TEXT           -- the EA's error, when it could not place
);
CREATE INDEX IF NOT EXISTS mt5sig_user_idx ON mt5_signals (user_id, created);

-- What the terminal reports back about the real account. One row per token:
-- the latest snapshot replaces the previous one, because a stale equity figure
-- is worse than none.
CREATE TABLE IF NOT EXISTS mt5_account (
    token_id    TEXT PRIMARY KEY,
    user_id     TEXT,
    login       TEXT,
    broker      TEXT,
    currency    TEXT,
    balance     REAL,
    equity      REAL,
    margin_free REAL,
    open_count  INTEGER,
    open_pnl    REAL,
    reported    REAL
);

-- Closed deals the EA placed, keyed by MT5's own ticket so a repeated report
-- updates rather than duplicates. This is the real money answer, as opposed to
-- the paper one.
CREATE TABLE IF NOT EXISTS mt5_deals (
    ticket      TEXT PRIMARY KEY,
    user_id     TEXT,
    symbol      TEXT,
    side        TEXT,
    volume      REAL,
    open_price  REAL,
    close_price REAL,
    profit      REAL,          -- net, in account currency
    opened      REAL,
    closed      REAL,
    comment     TEXT
);
CREATE INDEX IF NOT EXISTS mt5deal_user_idx ON mt5_deals (user_id, closed);
"""


def ensure_schema() -> None:
    with LOCK:
        conn = get_conn()
        conn.executescript(_SCHEMA)
        # Added once the bridge grew past MT5. Existing rows default to mt5,
        # which is what they were.
        for table, col in (("mt5_tokens", "platform"), ("mt5_signals", "platform")):
            try:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN platform TEXT")
                conn.execute(f"UPDATE {table} SET platform = 'mt5' WHERE platform IS NULL")
            except Exception:
                pass
        conn.commit()


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _identity(request: Request) -> str:
    from auth import current_identity

    return current_identity(request)


def _err(msg: str, code: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=code)


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _num(v, default=0.0) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return default if f != f else f          # NaN is not a price


def _user_for_token(raw: str):
    """Resolve a bridge token to its row, or None. Constant work regardless of
    whether the token exists — the lookup is by hash, so a wrong token cannot be
    distinguished by timing."""
    if not raw or len(raw) < 20:
        return None
    return get_conn().execute(
        "SELECT * FROM mt5_tokens WHERE token_hash = ? AND revoked = 0",
        (_hash(raw),),
    ).fetchone()


def _col(r, name, default=None):
    """Row value by name without assuming the column exists — platform is a
    later addition and older rows predate it."""
    try:
        v = r[name]
    except (IndexError, KeyError):
        return default
    return default if v is None else v


def _signal_out(r) -> dict[str, Any]:
    return {
        "id": r["id"], "symbol": r["symbol"], "side": r["side"],
        "platform": _col(r, "platform", "mt5"),
        "order_type": r["order_type"], "entry": r["entry"],
        "stop_loss": r["stop_loss"], "tp1": r["tp1"], "tp2": r["tp2"],
        "tp3": r["tp3"], "risk_pct": r["risk_pct"], "status": r["status"],
        "source": r["source"] or "", "created": r["created"],
        "delivered": r["delivered"], "acked": r["acked"],
        "tickets": r["tickets"] or "", "note": r["note"] or "",
    }


mt5bridge_router = APIRouter(prefix="/api/mt5bridge", tags=["mt5bridge"])


# --------------------------------------------------------------------------- #
# Tokens — the user pairs a terminal
# --------------------------------------------------------------------------- #
@mt5bridge_router.get("/ea")
def download_ea():
    """Serve the Expert Advisor source. Served from the repo copy rather than a
    duplicate so the file traders install is always the one that ships."""
    import pathlib

    from fastapi.responses import FileResponse

    path = pathlib.Path(__file__).resolve().parent.parent / "deploy" / "TradeXBridge.mq5"
    if not path.exists():
        return _err("The Expert Advisor file is missing from this deployment.", 404)
    return FileResponse(str(path), media_type="text/plain",
                        filename="TradeXBridge.mq5")


@mt5bridge_router.get("/client")
def download_client(platform: str = "mt5"):
    """The bridge client for a platform, served from the repo copy so what a
    trader installs is always what shipped."""
    import pathlib

    from fastapi.responses import FileResponse

    plat = _platform(platform)
    name = {"mt5": "TradeXBridge.mq5", "ninjatrader": "TradeXBridgeNT.cs"}[plat]
    path = pathlib.Path(__file__).resolve().parent.parent / "deploy" / name
    if not path.exists():
        return _err(f"{name} is missing from this deployment.", 404)
    return FileResponse(str(path), media_type="text/plain", filename=name)


@mt5bridge_router.post("/tokens")
async def create_token(request: Request, payload: dict = Body(default={})):
    """Issue a bridge token. The raw value is returned exactly once — only its
    hash is stored, so a database copy does not yield working tokens."""
    uid = _identity(request)
    if uid in ("guest", ""):
        return _err("Log in to connect a terminal.", 401)

    label = str((payload or {}).get("label") or "My terminal").strip()[:60]
    plat = _platform((payload or {}).get("platform"))
    raw = "txb_" + secrets.token_urlsafe(32)
    now = time.time()
    with LOCK:
        conn = get_conn()
        conn.execute(
            "INSERT INTO mt5_tokens (id, user_id, token_hash, hint, label, created,"
            " last_seen, account, platform, revoked) VALUES (?,?,?,?,?,?,?,?,?,0)",
            (uuid.uuid4().hex, uid, _hash(raw), raw[-4:], label, now, 0, "", plat),
        )
        conn.commit()
    return {"ok": True, "token": raw, "platform": plat,
            "note": "Copy this now — it is not shown again. Paste it into the EA's "
                    "BridgeToken input."}


@mt5bridge_router.get("/tokens")
def list_tokens(request: Request):
    uid = _identity(request)
    if uid in ("guest", ""):
        return {"tokens": []}
    rows = get_conn().execute(
        "SELECT * FROM mt5_tokens WHERE user_id = ? AND revoked = 0 ORDER BY created DESC",
        (uid,),
    ).fetchall()
    return {"tokens": [{
        "id": r["id"], "label": r["label"], "hint": r["hint"],
        "created": r["created"], "last_seen": r["last_seen"],
        "account": r["account"] or "",
        "platform": _col(r, "platform", "mt5"),
        "platform_label": PLATFORMS.get(_col(r, "platform", "mt5"), "MetaTrader 5"),
        # A terminal that has never called in is the single most common setup
        # failure, so it is stated rather than left to be inferred.
        "connected": bool(r["last_seen"] and (time.time() - r["last_seen"]) < 300),
    } for r in rows]}


@mt5bridge_router.delete("/tokens/{tid}")
def revoke_token(tid: str, request: Request):
    uid = _identity(request)
    if uid in ("guest", ""):
        return _err("Log in first.", 401)
    with LOCK:
        conn = get_conn()
        conn.execute("UPDATE mt5_tokens SET revoked = 1 WHERE id = ? AND user_id = ?",
                     (tid, uid))
        conn.commit()
    return {"ok": True}


# --------------------------------------------------------------------------- #
# Signals — the user queues a plan, the EA collects it
# --------------------------------------------------------------------------- #
@mt5bridge_router.post("/signals")
async def queue_signal(request: Request, payload: dict = Body(default={})):
    """Queue a trade for this user's terminal. Validated here so a malformed plan
    never reaches a live account."""
    uid = _identity(request)
    if uid in ("guest", ""):
        return _err("Log in to send a trade.", 401)

    b = payload or {}
    symbol = str(b.get("symbol") or "").strip().upper()[:24]
    side = str(b.get("side") or "").strip().lower()
    order_type = str(b.get("order_type") or "market").strip().lower()
    if not symbol:
        return _err("Which instrument?")
    if side not in ("buy", "sell"):
        return _err("side must be buy or sell")
    if order_type not in ("market", "limit", "stop"):
        return _err("order_type must be market, limit or stop")

    entry = _num(b.get("entry"))
    sl = _num(b.get("stop_loss"))
    tp1, tp2, tp3 = _num(b.get("tp1")), _num(b.get("tp2")), _num(b.get("tp3"))
    if entry <= 0 or sl <= 0:
        return _err("An entry and a stop are both required — a trade without a stop "
                    "is not something this platform will send to a live account.")

    # Direction sanity. A stop on the wrong side turns a losing trade into an
    # unbounded one, so it is refused here rather than trusted to the EA.
    if side == "buy" and sl >= entry:
        return _err("For a buy, the stop must be below the entry.")
    if side == "sell" and sl <= entry:
        return _err("For a sell, the stop must be above the entry.")
    for name, tp in (("tp1", tp1), ("tp2", tp2), ("tp3", tp3)):
        if tp <= 0:
            continue
        if side == "buy" and tp <= entry:
            return _err(f"For a buy, {name} must be above the entry.")
        if side == "sell" and tp >= entry:
            return _err(f"For a sell, {name} must be below the entry.")

    risk = _num(b.get("risk_pct"), 0.5)
    if not (0.01 <= risk <= 5.0):
        return _err("risk_pct must be between 0.01 and 5 — this is the share of the "
                    "account risked if the stop is hit.")

    pending = get_conn().execute(
        "SELECT COUNT(*) c FROM mt5_signals WHERE user_id = ? AND status = 'pending'",
        (uid,),
    ).fetchone()["c"]
    if pending >= MAX_PENDING_PER_USER:
        return _err("Too many trades are already waiting for your terminal. Start it, "
                    "or cancel some first.", 409)

    sid = uuid.uuid4().hex
    with LOCK:
        conn = get_conn()
        conn.execute(
            "INSERT INTO mt5_signals (id, user_id, symbol, side, order_type, entry,"
            " stop_loss, tp1, tp2, tp3, risk_pct, status, platform, source, created,"
            " delivered, acked, tickets, note)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,'pending',?,?,?,0,0,'','')",
            (sid, uid, symbol, side, order_type, entry, sl, tp1, tp2, tp3, risk,
             _platform(b.get("platform")), str(b.get("source") or "")[:120], time.time()),
        )
        conn.commit()
    # Mirror it on paper. The trader gets a verifiable record of what the signal
    # made on real prices whether or not their terminal was running — which is
    # the only way to judge the strategy separately from the plumbing.
    paper_id = None
    try:
        import paper

        paper_id = paper.open_trade(
            uid, symbol=symbol, side=side, entry=entry, stop_loss=sl,
            tp1=tp1, tp2=tp2, tp3=tp3, risk_pct=risk,
            source=str(b.get("source") or "mt5 bridge"))
    except Exception:
        pass          # a paper record must never block a real trade

    row = get_conn().execute("SELECT * FROM mt5_signals WHERE id = ?", (sid,)).fetchone()
    return {"ok": True, "signal": _signal_out(row), "paper_id": paper_id,
            "ttl_sec": SIGNAL_TTL_SEC}


@mt5bridge_router.get("/signals")
def list_signals(request: Request, limit: int = 50):
    uid = _identity(request)
    if uid in ("guest", ""):
        return {"signals": []}
    _expire_stale()
    rows = get_conn().execute(
        "SELECT * FROM mt5_signals WHERE user_id = ? ORDER BY created DESC LIMIT ?",
        (uid, max(1, min(limit, 200))),
    ).fetchall()
    return {"signals": [_signal_out(r) for r in rows], "ttl_sec": SIGNAL_TTL_SEC}


@mt5bridge_router.delete("/signals/{sid}")
def cancel_signal(sid: str, request: Request):
    """Cancel a trade that has not been collected yet. Once the EA has it, this
    can no longer recall it — say so rather than implying the trade was stopped."""
    uid = _identity(request)
    if uid in ("guest", ""):
        return _err("Log in first.", 401)
    row = get_conn().execute(
        "SELECT status FROM mt5_signals WHERE id = ? AND user_id = ?", (sid, uid)
    ).fetchone()
    if row is None:
        return _err("No such trade.", 404)
    if row["status"] != "pending":
        return _err("Your terminal already collected this one — close it in MT5.", 409)
    with LOCK:
        conn = get_conn()
        conn.execute("UPDATE mt5_signals SET status = 'cancelled' WHERE id = ?", (sid,))
        conn.commit()
    return {"ok": True}


def _expire_stale() -> None:
    """Drop pending signals past their TTL. A plan is tied to the bars it was
    built from; delivering it an hour later would place a trade nobody chose."""
    cutoff = time.time() - SIGNAL_TTL_SEC
    try:
        with LOCK:
            conn = get_conn()
            conn.execute(
                "UPDATE mt5_signals SET status = 'expired',"
                " note = 'not collected in time — the terminal was not running'"
                " WHERE status = 'pending' AND created < ?", (cutoff,))
            conn.commit()
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# The EA side — token-authenticated, never session-authenticated
# --------------------------------------------------------------------------- #
@mt5bridge_router.get("/pull")
def pull(request: Request, x_bridge_token: str = Header(default="")):
    """The EA collects its user's pending trades and marks them delivered.

    Deliberately not idempotent-by-default: a signal is handed out once. If the
    EA crashes between collecting and placing, the trade is not silently retried
    onto a live account minutes later — the user re-sends it."""
    tok = _user_for_token(x_bridge_token)
    if tok is None:
        return _err("Unknown or revoked bridge token.", 401)

    _expire_stale()
    now = time.time()
    with LOCK:
        conn = get_conn()
        conn.execute("UPDATE mt5_tokens SET last_seen = ? WHERE id = ?", (now, tok["id"]))
        # Only this terminal's trades. Handing an MT5 signal to a NinjaTrader
        # client would place it on the wrong account with the wrong symbol.
        plat = _col(tok, "platform", "mt5")
        rows = conn.execute(
            "SELECT * FROM mt5_signals WHERE user_id = ? AND status = 'pending'"
            " AND COALESCE(platform,'mt5') = ? ORDER BY created",
            (tok["user_id"], plat)).fetchall()
        for r in rows:
            conn.execute(
                "UPDATE mt5_signals SET status = 'delivered', delivered = ? WHERE id = ?",
                (now, r["id"]))
        conn.commit()
    return {"ok": True, "server_time": now,
            "signals": [_signal_out(r) for r in rows]}


@mt5bridge_router.post("/report")
async def report(request: Request, payload: dict = Body(default={}),
                 x_bridge_token: str = Header(default="")):
    """The terminal reports the real account: equity, open exposure, closed deals.

    This is what makes "how much did it actually make" answerable in money rather
    than in R. Deals are keyed by MT5's own ticket, so the EA can re-send the same
    history harmlessly — it has no way of knowing what we already have, and making
    it stateful would just move the bug to the client."""
    tok = _user_for_token(x_bridge_token)
    if tok is None:
        return _err("Unknown or revoked bridge token.", 401)

    b = payload or {}
    uid = tok["user_id"]
    now = time.time()
    acct = b.get("account") or {}

    stored = 0
    with LOCK:
        conn = get_conn()
        conn.execute(
            "INSERT INTO mt5_account (token_id, user_id, login, broker, currency,"
            " balance, equity, margin_free, open_count, open_pnl, reported)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(token_id) DO UPDATE SET login=excluded.login,"
            " broker=excluded.broker, currency=excluded.currency,"
            " balance=excluded.balance, equity=excluded.equity,"
            " margin_free=excluded.margin_free, open_count=excluded.open_count,"
            " open_pnl=excluded.open_pnl, reported=excluded.reported",
            (tok["id"], uid, str(acct.get("login") or "")[:40],
             str(acct.get("broker") or "")[:80], str(acct.get("currency") or "")[:8],
             _num(acct.get("balance")), _num(acct.get("equity")),
             _num(acct.get("margin_free")), int(_num(acct.get("open_count"))),
             _num(acct.get("open_pnl")), now))

        for d in (b.get("deals") or [])[:200]:
            ticket = str(d.get("ticket") or "").strip()[:32]
            if not ticket:
                continue
            conn.execute(
                "INSERT INTO mt5_deals (ticket, user_id, symbol, side, volume,"
                " open_price, close_price, profit, opened, closed, comment)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)"
                " ON CONFLICT(ticket) DO UPDATE SET profit=excluded.profit,"
                " close_price=excluded.close_price, closed=excluded.closed",
                (ticket, uid, str(d.get("symbol") or "")[:24],
                 str(d.get("side") or "")[:8], _num(d.get("volume")),
                 _num(d.get("open_price")), _num(d.get("close_price")),
                 _num(d.get("profit")), _num(d.get("opened")), _num(d.get("closed")),
                 str(d.get("comment") or "")[:80]))
            stored += 1

        conn.execute("UPDATE mt5_tokens SET last_seen = ?, account = ? WHERE id = ?",
                     (now, str(acct.get("login") or "")[:40], tok["id"]))
        conn.commit()
    return {"ok": True, "deals_recorded": stored}


@mt5bridge_router.get("/account")
def account(request: Request):
    """The real account, as the terminal last reported it."""
    uid = _identity(request)
    if uid in ("guest", ""):
        return {"accounts": [], "deals": [], "realised": {}}

    accs = get_conn().execute(
        "SELECT a.*, t.label FROM mt5_account a LEFT JOIN mt5_tokens t"
        " ON t.id = a.token_id WHERE a.user_id = ? AND COALESCE(t.revoked,0) = 0",
        (uid,)).fetchall()
    deals = get_conn().execute(
        "SELECT * FROM mt5_deals WHERE user_id = ? ORDER BY closed DESC LIMIT 200",
        (uid,)).fetchall()

    wins = [d for d in deals if (d["profit"] or 0) > 0]
    losses = [d for d in deals if (d["profit"] or 0) < 0]
    gross_win = sum(d["profit"] for d in wins)
    gross_loss = abs(sum(d["profit"] for d in losses))
    return {
        "accounts": [{
            "label": a["label"] or "terminal", "login": a["login"],
            "broker": a["broker"], "currency": a["currency"],
            "balance": a["balance"], "equity": a["equity"],
            "margin_free": a["margin_free"], "open_count": a["open_count"],
            "open_pnl": a["open_pnl"], "reported": a["reported"],
            # Anything older than a few minutes is a snapshot, not a live figure,
            # and must not be presented as the current state of the account.
            "live": bool(a["reported"] and (time.time() - a["reported"]) < 300),
        } for a in accs],
        "deals": [{
            "ticket": d["ticket"], "symbol": d["symbol"], "side": d["side"],
            "volume": d["volume"], "open_price": d["open_price"],
            "close_price": d["close_price"], "profit": d["profit"],
            "closed": d["closed"], "comment": d["comment"],
        } for d in deals],
        "realised": {
            "trades": len(deals),
            "wins": len(wins), "losses": len(losses),
            "win_rate": round(100.0 * len(wins) / len(deals), 1) if deals else None,
            "net": round(sum(d["profit"] or 0 for d in deals), 2),
            "profit_factor": round(gross_win / gross_loss, 2) if gross_loss > 0 else None,
        },
    }


@mt5bridge_router.post("/ack")
async def ack(request: Request, payload: dict = Body(default={}),
              x_bridge_token: str = Header(default="")):
    """The EA reports what happened: the tickets it opened, or why it could not.

    Recording the failure matters as much as the fill — 'sent to MT5' with no
    outcome is exactly the kind of half-truth that costs someone money."""
    tok = _user_for_token(x_bridge_token)
    if tok is None:
        return _err("Unknown or revoked bridge token.", 401)

    b = payload or {}
    sid = str(b.get("id") or "").strip()
    placed = bool(b.get("placed"))
    tickets = ",".join(str(t)[:24] for t in (b.get("tickets") or []))[:200]
    note = str(b.get("note") or "")[:300]
    account = str(b.get("account") or "").strip()[:40]

    row = get_conn().execute(
        "SELECT id FROM mt5_signals WHERE id = ? AND user_id = ?",
        (sid, tok["user_id"]),
    ).fetchone()
    if row is None:
        return _err("No such trade for this terminal.", 404)

    with LOCK:
        conn = get_conn()
        conn.execute(
            "UPDATE mt5_signals SET status = ?, acked = ?, tickets = ?, note = ?"
            " WHERE id = ?",
            ("placed" if placed else "rejected", time.time(), tickets, note, sid))
        if account:
            conn.execute("UPDATE mt5_tokens SET account = ? WHERE id = ?",
                         (account, tok["id"]))
        conn.commit()
    return {"ok": True}
