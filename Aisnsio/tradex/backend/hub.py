"""Strategy Hub — admin-published strategies customers licence with credits.

The other half of the product: instead of every customer paying to reconstruct a
strategy, the admin publishes ones that already work and customers pay for them.

Two different things are sold, and the difference is the whole business model:

  SUBSCRIBE — a monthly credit charge for the right to *use* the strategy. The
              customer gets TradingView access to the published script. They
              never see the source, on any endpoint, at any point. A subscriber
              who could read the code would copy it once and cancel, and the
              recurring revenue would be gone.

  PURCHASE  — a one-off credit charge to *own* the source outright. Only this
              returns the code, and once bought it stays available.

The two are independent: someone can subscribe, buy, or do both.

Wire-up (main.py):

    from hub import hub_router, ensure_schema as _ensure_hub_schema
    _ensure_hub_schema()
    app.include_router(hub_router)

Billing model: licences renew lazily. Nothing runs on a timer — the next time a
licence is looked at, if it is past due we try to take the month's credits. That
keeps a sleeping Space correct without a scheduler, and it means a customer is
never charged for a month they did not come back for.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from admin import get_setting, is_admin, set_setting
from db import LOCK, get_conn

PERIOD_DAYS = 30
_PERIOD = PERIOD_DAYS * 86400

_SCHEMA = """
CREATE TABLE IF NOT EXISTS strategies (
    id             TEXT PRIMARY KEY,
    name           TEXT,
    summary        TEXT,
    description    TEXT,
    platform       TEXT,
    code           TEXT,
    price_credits  INTEGER,
    tv_script_url  TEXT,
    tags           TEXT,
    published      INTEGER,
    created        REAL,
    updated        REAL
);

CREATE TABLE IF NOT EXISTS licenses (
    id           TEXT PRIMARY KEY,
    user_id      TEXT,
    strategy_id  TEXT,
    started      REAL,
    renews_at    REAL,
    status       TEXT,          -- active | expired | cancelled
    auto_renew   INTEGER,
    tv_username  TEXT,
    tv_access    TEXT,          -- none | pending | granted | revoked
    created      REAL
);
CREATE INDEX IF NOT EXISTS lic_user_idx ON licenses (user_id);
CREATE INDEX IF NOT EXISTS lic_strategy_idx ON licenses (strategy_id);

-- A purchase is permanent: it is what grants sight of the source, so it is
-- recorded separately from the monthly licence and never expires.
CREATE TABLE IF NOT EXISTS purchases (
    id           TEXT PRIMARY KEY,
    user_id      TEXT,
    strategy_id  TEXT,
    price        INTEGER,
    created      REAL
);
CREATE INDEX IF NOT EXISTS buy_user_idx ON purchases (user_id);
CREATE UNIQUE INDEX IF NOT EXISTS buy_once_idx ON purchases (user_id, strategy_id);
"""


def ensure_schema() -> None:
    with LOCK:
        conn = get_conn()
        conn.executescript(_SCHEMA)
        # Added after the table shipped; existing strategies keep their data and
        # get no purchase price until the admin sets one.
        try:
            conn.execute("ALTER TABLE strategies ADD COLUMN purchase_credits INTEGER")
        except Exception:
            pass
        conn.commit()


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _identity(request: Request) -> str:
    from auth import current_identity

    return current_identity(request)


def _deny(msg: str = "admin only", code: int = 403) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=code)


def _col(r, name, default=None):
    """Row values by name without assuming the column exists — purchase_credits
    is a later addition and old rows predate it."""
    try:
        v = r[name]
    except (IndexError, KeyError):
        return default
    return default if v is None else v


def _purchase_price(r) -> int:
    """0 means not for sale outright — subscription only."""
    try:
        return max(0, int(_col(r, "purchase_credits", 0) or 0))
    except (TypeError, ValueError):
        return 0


def _row_to_strategy(r, *, include_code: bool = False) -> dict[str, Any]:
    """include_code is for OWNERSHIP only (a purchase, or the admin). A monthly
    licence must never set it — see the module docstring."""
    d = {
        "id": r["id"], "name": r["name"], "summary": r["summary"],
        "description": r["description"], "platform": r["platform"],
        "price_credits": r["price_credits"], "tags": r["tags"] or "",
        "purchase_credits": _purchase_price(r),
        "published": bool(r["published"]), "updated": r["updated"],
        "has_tradingview": bool(r["tv_script_url"]),
    }
    if include_code:
        d["code"] = r["code"] or ""
        d["tv_script_url"] = r["tv_script_url"] or ""
    return d


def _has_purchased(user_id: str, strategy_id: str) -> bool:
    if user_id in ("guest", ""):
        return False
    return get_conn().execute(
        "SELECT 1 FROM purchases WHERE user_id = ? AND strategy_id = ?",
        (user_id, strategy_id),
    ).fetchone() is not None


def _active_license(user_id: str, strategy_id: str):
    return get_conn().execute(
        "SELECT * FROM licenses WHERE user_id = ? AND strategy_id = ?"
        " ORDER BY created DESC LIMIT 1",
        (user_id, strategy_id),
    ).fetchone()


def _settle(lic) -> dict[str, Any]:
    """Bring one licence up to date: renew it if it is due and the customer can
    pay, otherwise expire it. Returns the licence as the customer should see it."""
    if lic is None:
        return {}
    status = lic["status"]
    renews = lic["renews_at"] or 0
    now = time.time()

    if status == "active" and renews and renews <= now:
        if not lic["auto_renew"]:
            status = "expired"
        else:
            import credits as credits_mod

            row = get_conn().execute(
                "SELECT price_credits FROM strategies WHERE id = ?", (lic["strategy_id"],)
            ).fetchone()
            price = int(row["price_credits"]) if row else 0
            if price <= 0 or credits_mod.charge(lic["user_id"], price):
                # Renew from now rather than from the missed date, so a customer
                # who returns after a gap gets a full month for their credits.
                renews = now + _PERIOD
            else:
                status = "expired"
        with LOCK:
            conn = get_conn()
            conn.execute("UPDATE licenses SET status = ?, renews_at = ? WHERE id = ?",
                         (status, renews, lic["id"]))
            conn.commit()

    return {
        "id": lic["id"], "strategy_id": lic["strategy_id"], "status": status,
        "renews_at": renews, "auto_renew": bool(lic["auto_renew"]),
        "tv_username": lic["tv_username"] or "", "tv_access": lic["tv_access"] or "none",
        "started": lic["started"],
    }


def has_access(user_id: str, strategy_id: str) -> bool:
    lic = _active_license(user_id, strategy_id)
    return bool(lic) and _settle(lic).get("status") == "active"


# --------------------------------------------------------------------------- #
# Platform access fee — a monthly credit charge for using TradeX at all
# --------------------------------------------------------------------------- #
def platform_fee() -> dict[str, Any]:
    cfg = get_setting("platform_fee") or {}
    return {"enabled": bool(cfg.get("enabled")),
            "credits": int(cfg.get("credits") or 0),
            "grace_days": int(cfg.get("grace_days") or 7)}


def settle_platform_fee(user_id: str) -> dict[str, Any]:
    """Charge the monthly platform fee if it is due. Off by default; when on, a
    customer inside the grace period is never locked out for being a day late."""
    cfg = platform_fee()
    if not cfg["enabled"] or cfg["credits"] <= 0 or user_id in ("guest", "local", ""):
        return {"enabled": cfg["enabled"], "due": False, "paid_until": None}

    key = "platform_fee_paid_until"
    state = get_setting(key) or {}
    now = time.time()
    until = float(state.get(user_id) or 0)

    if until > now:
        return {"enabled": True, "due": False, "paid_until": until, "credits": cfg["credits"]}

    import credits as credits_mod

    if credits_mod.charge(user_id, cfg["credits"]):
        until = now + _PERIOD
        state[user_id] = until
        set_setting(key, state)
        return {"enabled": True, "due": False, "paid_until": until,
                "credits": cfg["credits"], "just_charged": True}

    grace_ends = until + cfg["grace_days"] * 86400 if until else now + cfg["grace_days"] * 86400
    return {"enabled": True, "due": True, "paid_until": until,
            "credits": cfg["credits"], "in_grace": now < grace_ends,
            "grace_ends": grace_ends}


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
hub_router = APIRouter(prefix="/api/hub", tags=["hub"])


@hub_router.get("/strategies")
def list_strategies(request: Request):
    """The public library. Code is never included here — only to licence holders."""
    uid = _identity(request)
    admin = is_admin(request)
    sql = "SELECT * FROM strategies"
    if not admin:
        sql += " WHERE published = 1"
    sql += " ORDER BY updated DESC"
    rows = get_conn().execute(sql).fetchall()

    mine = {}
    owned = set()
    if uid not in ("guest", ""):
        for lic in get_conn().execute(
            "SELECT * FROM licenses WHERE user_id = ?", (uid,)
        ).fetchall():
            mine[lic["strategy_id"]] = _settle(lic)
        owned = {p["strategy_id"] for p in get_conn().execute(
            "SELECT strategy_id FROM purchases WHERE user_id = ?", (uid,)).fetchall()}

    return {
        "strategies": [{**_row_to_strategy(r), "license": mine.get(r["id"]),
                        "owned": admin or r["id"] in owned} for r in rows],
        "period_days": PERIOD_DAYS,
        "is_admin": admin,
    }


@hub_router.get("/strategies/{sid}")
def get_strategy(sid: str, request: Request):
    """Full detail. The code is returned only to an admin or an active licensee —
    this endpoint is the paywall, so it must not leak on the unlicensed path."""
    uid = _identity(request)
    admin = is_admin(request)
    r = get_conn().execute("SELECT * FROM strategies WHERE id = ?", (sid,)).fetchone()
    if r is None or (not r["published"] and not admin):
        return _deny("no such strategy", 404)

    lic = _active_license(uid, sid) if uid not in ("guest", "") else None
    settled = _settle(lic) if lic else None
    licensed = admin or (settled or {}).get("status") == "active"

    # Ownership, not subscription, is what unlocks the source. A subscriber gets
    # TradingView access to run the strategy; the code is a separate purchase.
    owned = admin or _has_purchased(uid, sid)
    buy_price = _purchase_price(r)

    out = {**_row_to_strategy(r, include_code=owned), "license": settled,
           "licensed": licensed, "owned": owned, "period_days": PERIOD_DAYS,
           "for_sale": buy_price > 0 or admin}
    if not owned:
        out["code_locked_reason"] = (
            "The source is not included with a subscription. Purchase this "
            f"strategy for {buy_price} credits to own the code."
            if buy_price > 0 else
            "The source for this strategy is not sold — a subscription gives you "
            "TradingView access to run it.")
    if not licensed:
        out["locked_reason"] = ("Subscribe for TradingView access to this strategy."
                                if uid not in ("guest", "") else "Log in to subscribe.")
    return out


@hub_router.post("/strategies/{sid}/subscribe")
async def subscribe(sid: str, request: Request):
    """Take the first month's credits and open a licence."""
    uid = _identity(request)
    if uid in ("guest", ""):
        return _deny("log in to subscribe", 401)
    r = get_conn().execute(
        "SELECT * FROM strategies WHERE id = ? AND published = 1", (sid,)
    ).fetchone()
    if r is None:
        return _deny("no such strategy", 404)

    existing = _active_license(uid, sid)
    if existing and _settle(existing).get("status") == "active":
        return {"ok": True, "already": True, "license": _settle(existing)}

    price = int(r["price_credits"] or 0)
    import credits as credits_mod

    if price > 0 and not credits_mod.charge(uid, price):
        return JSONResponse(
            {"error": "not enough credits", "needed": price,
             "balance": credits_mod.get_balance(uid)}, status_code=402)

    body = {}
    try:
        body = await request.json()
    except Exception:
        pass
    tv = str((body or {}).get("tv_username") or "").strip()[:60]

    now = time.time()
    lic_id = uuid.uuid4().hex
    with LOCK:
        conn = get_conn()
        conn.execute(
            "INSERT INTO licenses (id, user_id, strategy_id, started, renews_at, status,"
            " auto_renew, tv_username, tv_access, created) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (lic_id, uid, sid, now, now + _PERIOD, "active", 1, tv,
             "pending" if (tv and r["tv_script_url"]) else "none", now),
        )
        conn.commit()
    return {"ok": True, "license": _settle(_active_license(uid, sid)),
            "charged": price, "balance": credits_mod.get_balance(uid)}


@hub_router.post("/strategies/{sid}/purchase")
def purchase(sid: str, request: Request):
    """Buy the source outright. This is the only path that unlocks the code."""
    uid = _identity(request)
    if uid in ("guest", ""):
        return _deny("log in to purchase", 401)
    r = get_conn().execute(
        "SELECT * FROM strategies WHERE id = ? AND published = 1", (sid,)
    ).fetchone()
    if r is None:
        return _deny("no such strategy", 404)

    if _has_purchased(uid, sid):
        return {"ok": True, "already": True, "owned": True,
                "strategy": _row_to_strategy(r, include_code=True)}

    price = _purchase_price(r)
    if price <= 0:
        return _deny("the source for this strategy is not for sale", 409)

    import credits as credits_mod

    if not credits_mod.charge(uid, price):
        return JSONResponse(
            {"error": "not enough credits", "needed": price,
             "balance": credits_mod.get_balance(uid)}, status_code=402)

    try:
        with LOCK:
            conn = get_conn()
            conn.execute(
                "INSERT INTO purchases (id, user_id, strategy_id, price, created)"
                " VALUES (?,?,?,?,?)",
                (uuid.uuid4().hex, uid, sid, price, time.time()))
            conn.commit()
    except Exception:
        # The charge already went through, so a failed insert must be refunded
        # rather than leaving the customer paid-up with nothing to show.
        try:
            credits_mod.grant(uid, price)
        except Exception:
            pass
        return JSONResponse({"error": "the purchase could not be recorded — "
                                      "your credits were not taken"}, status_code=500)

    return {"ok": True, "owned": True, "charged": price,
            "balance": credits_mod.get_balance(uid),
            "strategy": _row_to_strategy(r, include_code=True)}


@hub_router.post("/strategies/{sid}/cancel")
def cancel(sid: str, request: Request):
    """Stop auto-renew. The licence stays usable until the paid month runs out —
    cancelling should never destroy time already bought."""
    uid = _identity(request)
    lic = _active_license(uid, sid)
    if lic is None:
        return _deny("no licence", 404)
    with LOCK:
        conn = get_conn()
        conn.execute("UPDATE licenses SET auto_renew = 0 WHERE id = ?", (lic["id"],))
        conn.commit()
    return {"ok": True, "license": _settle(_active_license(uid, sid))}


@hub_router.post("/strategies/{sid}/tradingview")
async def set_tradingview(sid: str, request: Request):
    """Customer supplies their TradingView username to be granted chart access."""
    uid = _identity(request)
    lic = _active_license(uid, sid)
    if lic is None or _settle(lic).get("status") != "active":
        return _deny("an active licence is required", 402)
    body = await request.json()
    tv = str((body or {}).get("tv_username") or "").strip()[:60]
    if not tv:
        return _deny("tv_username is required", 400)
    with LOCK:
        conn = get_conn()
        conn.execute("UPDATE licenses SET tv_username = ?, tv_access = ? WHERE id = ?",
                     (tv, "pending", lic["id"]))
        conn.commit()
    return {"ok": True, "license": _settle(_active_license(uid, sid))}


@hub_router.get("/my")
def my_licenses(request: Request):
    uid = _identity(request)
    if uid in ("guest", ""):
        return {"licenses": [], "platform_fee": platform_fee()}
    rows = get_conn().execute(
        "SELECT l.*, s.name, s.platform, s.price_credits FROM licenses l"
        " LEFT JOIN strategies s ON s.id = l.strategy_id WHERE l.user_id = ?"
        " ORDER BY l.created DESC", (uid,)
    ).fetchall()
    out = []
    for r in rows:
        out.append({**_settle(r), "name": r["name"], "platform": r["platform"],
                    "price_credits": r["price_credits"]})
    return {"licenses": out, "platform_fee": settle_platform_fee(uid),
            "period_days": PERIOD_DAYS}


# --------------------------------------------------------------------------- #
# Admin management
# --------------------------------------------------------------------------- #
@hub_router.post("/admin/strategies")
async def upsert_strategy(request: Request):
    """Create or update a strategy. Publishing is explicit — a half-written entry
    stays invisible until published is set."""
    if not is_admin(request):
        return _deny()
    b = await request.json()
    sid = str(b.get("id") or "").strip() or uuid.uuid4().hex
    now = time.time()
    try:
        price = max(0, int(b.get("price_credits") or 0))
    except (TypeError, ValueError):
        return _deny("price_credits must be a whole number", 400)
    # 0 = subscription only, the source is not sold at any price.
    try:
        buy_price = max(0, int(b.get("purchase_credits") or 0))
    except (TypeError, ValueError):
        return _deny("purchase_credits must be a whole number", 400)
    name = str(b.get("name") or "").strip()[:120]
    if not name:
        return _deny("name is required", 400)

    fields = (
        name,
        str(b.get("summary") or "").strip()[:240],
        str(b.get("description") or "")[:20000],
        str(b.get("platform") or "pine").strip()[:40],
        str(b.get("code") or "")[:200000],
        price,
        buy_price,
        str(b.get("tv_script_url") or "").strip()[:400],
        str(b.get("tags") or "").strip()[:200],
        1 if b.get("published") else 0,
        now,
    )
    with LOCK:
        conn = get_conn()
        exists = conn.execute("SELECT id FROM strategies WHERE id = ?", (sid,)).fetchone()
        if exists:
            conn.execute(
                "UPDATE strategies SET name=?, summary=?, description=?, platform=?,"
                " code=?, price_credits=?, purchase_credits=?, tv_script_url=?, tags=?,"
                " published=?, updated=? WHERE id=?", fields + (sid,))
        else:
            conn.execute(
                "INSERT INTO strategies (name, summary, description, platform, code,"
                " price_credits, purchase_credits, tv_script_url, tags, published,"
                " updated, id, created) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                fields + (sid, now))
        conn.commit()
    r = get_conn().execute("SELECT * FROM strategies WHERE id = ?", (sid,)).fetchone()
    return {"ok": True, "strategy": _row_to_strategy(r, include_code=True)}


@hub_router.delete("/admin/strategies/{sid}")
def delete_strategy(sid: str, request: Request):
    if not is_admin(request):
        return _deny()
    with LOCK:
        conn = get_conn()
        conn.execute("DELETE FROM strategies WHERE id = ?", (sid,))
        conn.execute("DELETE FROM licenses WHERE strategy_id = ?", (sid,))
        conn.commit()
    return {"ok": True}


@hub_router.get("/admin/licenses")
def admin_licenses(request: Request, pending_only: int = 0):
    """Every licence, with the TradingView grant queue surfaced first — that is
    the one step that still needs a human."""
    if not is_admin(request):
        return _deny()
    sql = ("SELECT l.*, s.name, s.tv_script_url, u.email FROM licenses l"
           " LEFT JOIN strategies s ON s.id = l.strategy_id"
           " LEFT JOIN users u ON u.id = l.user_id")
    if pending_only:
        sql += " WHERE l.tv_access = 'pending'"
    sql += " ORDER BY l.created DESC LIMIT 300"
    rows = get_conn().execute(sql).fetchall()
    return {"licenses": [{
        "id": r["id"], "user_id": r["user_id"], "email": r["email"],
        "strategy_id": r["strategy_id"], "strategy": r["name"],
        "status": r["status"], "renews_at": r["renews_at"],
        "auto_renew": bool(r["auto_renew"]), "tv_username": r["tv_username"] or "",
        "tv_access": r["tv_access"] or "none", "tv_script_url": r["tv_script_url"] or "",
        "started": r["started"],
    } for r in rows]}


@hub_router.post("/admin/licenses/{lid}/tradingview")
async def grant_tradingview(lid: str, request: Request):
    """Mark TradingView access granted or revoked after doing it in TradingView.

    TradingView has no public API for adding a user to an invite-only script, so
    this records the decision rather than performing it — the admin adds the
    username in TradingView, then marks it here."""
    if not is_admin(request):
        return _deny()
    b = await request.json()
    state = str((b or {}).get("state") or "").strip().lower()
    if state not in ("granted", "revoked", "pending", "none"):
        return _deny("state must be granted, revoked, pending or none", 400)
    with LOCK:
        conn = get_conn()
        conn.execute("UPDATE licenses SET tv_access = ? WHERE id = ?", (state, lid))
        conn.commit()
    return {"ok": True, "tv_access": state}


@hub_router.post("/admin/licenses/{lid}/revoke")
def revoke_license(lid: str, request: Request):
    if not is_admin(request):
        return _deny()
    with LOCK:
        conn = get_conn()
        conn.execute("UPDATE licenses SET status = 'cancelled', auto_renew = 0 WHERE id = ?", (lid,))
        conn.commit()
    return {"ok": True}


@hub_router.get("/admin/platform-fee")
def get_platform_fee(request: Request):
    if not is_admin(request):
        return _deny()
    return platform_fee()


@hub_router.post("/admin/platform-fee")
async def save_platform_fee(request: Request):
    """A monthly credit charge for platform access, separate from strategy licences."""
    if not is_admin(request):
        return _deny()
    b = await request.json()
    try:
        set_setting("platform_fee", {
            "enabled": bool(b.get("enabled")),
            "credits": max(0, int(b.get("credits") or 0)),
            "grace_days": max(0, int(b.get("grace_days") or 7)),
        })
    except (TypeError, ValueError):
        return _deny("credits and grace_days must be whole numbers", 400)
    return {"ok": True, **platform_fee()}
