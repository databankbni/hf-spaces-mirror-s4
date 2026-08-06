"""
Credits / billing module for the trading-strategy SaaS.

Meters and sells "credits". Each AI strategy build costs credits (the Builder
backend calls `charge`). Users view their balance and buy more. Real payments go
through Stripe (see billing.py), but the module degrades gracefully to a working
in-app mock when no STRIPE_SECRET_KEY is set — so the whole flow is testable with
zero setup.

Persistence: the shared SQLite database owned by db.py. This module owns the
`credits`, `ledger` and `subscriptions` tables (schema created in db.py). All
balance mutations run under the shared write LOCK so charge/grant are atomic even
under concurrent requests.

Identity: resolved per-request by auth.current_identity(request). If auth is not
wired yet, we fall back to a single "guest" identity so the flow still works.

Wiring (done by the orchestrator, not here):
    from credits import credits_router
    app.include_router(credits_router)

Importable helpers for the Builder module (signatures are a stable contract):
    from credits import charge, get_balance, grant, InsufficientCredits
"""
from __future__ import annotations

import inspect
import os
import time
from typing import Optional

from fastapi import APIRouter, Request, Body, HTTPException

from db import get_conn, LOCK
import billing

# --------------------------------------------------------------------------- #
# Products
# --------------------------------------------------------------------------- #
# Packs are the one-time products we sell. price_usd is the charge amount in USD.
# Fallback only — live prices are derived from the markup rule (see admin.py).
PACKS = [
    {"id": "pack_50",   "credits": 50,   "price_usd": 89,   "label": "Top-up — 50 credits"},
    {"id": "pack_100",  "credits": 100,  "price_usd": 169,  "label": "Starter — 100 credits"},
    {"id": "pack_300",  "credits": 300,  "price_usd": 459,  "label": "Standard — 300 credits"},
    {"id": "pack_1000", "credits": 1000, "price_usd": 1359, "label": "Pro — 1,000 credits"},
    {"id": "pack_3000", "credits": 3000, "price_usd": 3399, "label": "Elite — 3,000 credits"},
    {"id": "pack_10000", "credits": 10000, "price_usd": 9589, "label": "Master — 10,000 credits"},
]
_PACKS_BY_ID = {p["id"]: p for p in PACKS}


def _pack(pack_id):
    return {p["id"]: p for p in live_packs()}.get(pack_id)

# Monthly subscription plans. Each grants a monthly credit allotment.
# Fallback only — live prices are derived from the markup rule (see admin.py).
PLANS = [
    {"id": "monthly_pro",    "price_usd": 99,  "credits_per_month": 55,  "label": "Pro — 55 credits/month"},
    {"id": "monthly_elite",  "price_usd": 299, "credits_per_month": 210, "label": "Elite — 210 credits/month"},
    {"id": "monthly_master", "price_usd": 799, "credits_per_month": 650, "label": "Master — 650 credits/month"},
]
_PLANS_BY_ID = {p["id"]: p for p in PLANS}


def _plan(plan_id):
    return {p["id"]: p for p in live_plans()}.get(plan_id)


# --------------------------------------------------------------------------- #
# Exceptions
# --------------------------------------------------------------------------- #
class InsufficientCredits(Exception):
    """Raised when an operation needs more credits than the identity has."""


# --------------------------------------------------------------------------- #
# Persistence helpers (SQLite, guarded by the shared write LOCK)
# --------------------------------------------------------------------------- #
def _ledger(conn, identity: str, delta: int, reason: str, balance: int) -> None:
    """Append an immutable ledger row. Caller already holds LOCK and commits."""
    conn.execute(
        "INSERT INTO ledger(user_id, delta, reason, balance, ts) VALUES(?,?,?,?,?)",
        (identity, int(delta), reason, int(balance), time.time()),
    )


def _upsert_balance(conn, identity: str, balance: int) -> None:
    conn.execute(
        "INSERT INTO credits(user_id, balance) VALUES(?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET balance = excluded.balance",
        (identity, int(balance)),
    )


# --------------------------------------------------------------------------- #
# Core helpers (importable, thread-safe) — STABLE CONTRACT
# --------------------------------------------------------------------------- #
def get_balance(identity: str) -> int:
    """Return the credit balance for `identity`. Missing row => 0 (no seeding)."""
    conn = get_conn()
    row = conn.execute(
        "SELECT balance FROM credits WHERE user_id = ?", (identity,)
    ).fetchone()
    return int(row["balance"]) if row else 0


def grant(identity: str, n: int) -> int:
    """Add `n` credits to `identity`; write a ledger row; return the new balance."""
    n = int(n)
    with LOCK:
        conn = get_conn()
        row = conn.execute(
            "SELECT balance FROM credits WHERE user_id = ?", (identity,)
        ).fetchone()
        current = int(row["balance"]) if row else 0
        new_bal = current + n
        _upsert_balance(conn, identity, new_bal)
        _ledger(conn, identity, n, "grant", new_bal)
        conn.commit()
        return new_bal


def charge(identity: str, n: int) -> bool:
    """
    Deduct `n` credits from `identity` iff the balance covers it. Atomic under
    LOCK. Returns True on success, False if funds are insufficient. Never goes
    negative. A non-positive charge is a no-op that succeeds.
    """
    n = int(n)
    if n <= 0:
        return True
    with LOCK:
        conn = get_conn()
        row = conn.execute(
            "SELECT balance FROM credits WHERE user_id = ?", (identity,)
        ).fetchone()
        current = int(row["balance"]) if row else 0
        if current < n:
            return False
        new_bal = current - n
        _upsert_balance(conn, identity, new_bal)
        _ledger(conn, identity, -n, "charge", new_bal)
        conn.commit()
        return True


def set_subscription(identity: str, plan: str, status: str) -> None:
    """Upsert the identity's subscription state (used by billing on Stripe events)."""
    with LOCK:
        conn = get_conn()
        conn.execute(
            "INSERT INTO subscriptions(user_id, plan, status, updated) VALUES(?,?,?,?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "plan = excluded.plan, status = excluded.status, updated = excluded.updated",
            (identity, plan, status, time.time()),
        )
        conn.commit()


# --------------------------------------------------------------------------- #
# Request identity (from auth; fall back to a single guest)
# --------------------------------------------------------------------------- #
try:
    from auth import current_identity as _current_identity  # type: ignore
except Exception:  # auth.py not wired yet — degrade to a single guest identity
    _current_identity = None  # type: ignore


async def _identity(request: Request) -> str:
    """Resolve the caller identity via auth.current_identity, tolerating sync or
    async implementations. Any failure resolves to 'guest' so routes never 500 on
    identity resolution."""
    if _current_identity is None:
        return "guest"
    try:
        val = _current_identity(request)
        if inspect.isawaitable(val):
            val = await val
        return str(val) if val else "guest"
    except Exception:
        return "guest"


# --------------------------------------------------------------------------- #
# Router
# --------------------------------------------------------------------------- #
credits_router = APIRouter(prefix="/api/credits", tags=["credits"])


@credits_router.get("/balance")
async def api_balance(request: Request):
    identity = await _identity(request)
    return {"identity": identity, "balance": get_balance(identity)}


def live_packs():
    """Admin-published prices win; otherwise the markup rule sets them, so the
    storefront can never quietly sell credits below what they cost us."""
    try:
        from admin import get_setting, derived_pricing
        saved = get_setting("packs")
        if saved:
            return saved
        return [{"id": p["id"], "credits": p["credits"],
                 "price_usd": p["price_usd"], "label": p["label"]}
                for p in derived_pricing()["packs"]]
    except Exception:
        return PACKS


def live_plans():
    try:
        from admin import get_setting, derived_pricing
        saved = get_setting("plans")
        if saved:
            return saved
        return [{"id": p["id"], "credits_per_month": p["credits_per_month"],
                 "price_usd": p["price_usd"], "label": p["label"]}
                for p in derived_pricing()["plans"]]
    except Exception:
        return PLANS


@credits_router.get("/packs")
def api_packs():
    return live_packs()


@credits_router.get("/plans")
def api_plans():
    return live_plans()


@credits_router.post("/checkout")
async def api_checkout(request: Request, payload: dict = Body(default={})):
    """Buy a one-time credit pack. Real Stripe Checkout when configured, else an
    in-app mock grant so the flow works end-to-end with zero setup."""
    pack_id = (payload or {}).get("pack")
    if pack_id not in _PACKS_BY_ID:
        raise HTTPException(status_code=400, detail=f"unknown pack: {pack_id!r}")
    identity = await _identity(request)
    try:
        return billing.create_checkout(identity, pack_id)
    except HTTPException:
        raise
    except Exception as exc:
        # Clean message only — never leak a stack trace to the client.
        raise HTTPException(status_code=502, detail=f"checkout error: {exc}")


@credits_router.post("/subscribe")
async def api_subscribe(request: Request, payload: dict = Body(default={})):
    """Start a monthly subscription. Real recurring Stripe Checkout when
    configured, else an in-app mock that grants the month and marks the sub
    active. Renewal top-ups are handled by the Stripe webhook (invoice.paid)."""
    plan_id = (payload or {}).get("plan")
    if plan_id not in _PLANS_BY_ID:
        raise HTTPException(status_code=400, detail=f"unknown plan: {plan_id!r}")
    identity = await _identity(request)
    try:
        return billing.create_subscription(identity, plan_id)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"subscribe error: {exc}")


@credits_router.post("/webhook")
async def api_webhook(request: Request):
    """Stripe webhook seam. Only grants when a webhook secret is configured AND
    the signature verifies — delegated to billing.handle_webhook."""
    return await billing.handle_webhook(request)
