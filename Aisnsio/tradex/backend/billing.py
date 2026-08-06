"""
Stripe billing for the credits module.

Everything here is env-gated and Stripe is imported lazily, so the module loads
and the whole product runs without any Stripe setup (mock mode). Turn on real
payments by setting environment variables:

    STRIPE_SECRET_KEY      -> enables real Checkout Sessions (one-time + recurring)
    STRIPE_WEBHOOK_SECRET  -> enables webhook signature verification + fulfilment
    APP_URL                -> base URL for success/cancel redirects (default "/")

Fulfilment model:
    * One-time packs are granted on `checkout.session.completed`.
    * Subscriptions grant the first month on `checkout.session.completed`, then
      grant again on each renewal `invoice.paid` (billing_reason=subscription_cycle).
    * `customer.subscription.deleted` marks the subscription canceled.

Security: credits are NEVER granted on unverified input. Without
STRIPE_WEBHOOK_SECRET the webhook acknowledges and does nothing. With it, we
verify the signature via stripe.Webhook.construct_event before acting, and we
dedupe by Stripe event id (processed_events table) so a replayed webhook can't
double-grant.
"""
from __future__ import annotations

import os
import time

from fastapi import HTTPException

from db import get_conn, LOCK


# --------------------------------------------------------------------------- #
# Env / stripe helpers
# --------------------------------------------------------------------------- #
def _stripe_key() -> str | None:
    key = os.environ.get("STRIPE_SECRET_KEY")
    return key.strip() if key else None


def _app_url() -> str:
    """Base URL for redirects with any trailing slash stripped. APP_URL='/' => ''
    so we produce a clean relative '/?...' redirect."""
    return (os.environ.get("APP_URL") or "/").rstrip("/")


def _load_stripe():
    """Lazily import stripe, raising a clean error if it's missing but expected."""
    try:
        import stripe  # noqa: WPS433 (intentional lazy import)
    except ImportError as exc:  # pragma: no cover - only when key set w/o package
        raise RuntimeError(
            "Stripe is configured (a Stripe secret is set) but the 'stripe' "
            "package is not installed."
        ) from exc
    return stripe


# --------------------------------------------------------------------------- #
# Idempotency (dedupe replayed webhook events)
# --------------------------------------------------------------------------- #
def _ensure_events_table() -> None:
    with LOCK:
        conn = get_conn()
        conn.execute(
            "CREATE TABLE IF NOT EXISTS processed_events "
            "(id TEXT PRIMARY KEY, ts REAL)"
        )
        conn.commit()


def _already_processed(event_id: str) -> bool:
    conn = get_conn()
    row = conn.execute(
        "SELECT 1 FROM processed_events WHERE id = ?", (event_id,)
    ).fetchone()
    return row is not None


def _mark_processed(event_id: str) -> None:
    with LOCK:
        conn = get_conn()
        conn.execute(
            "INSERT OR IGNORE INTO processed_events(id, ts) VALUES(?, ?)",
            (event_id, time.time()),
        )
        conn.commit()


# --------------------------------------------------------------------------- #
# Checkout: one-time credit pack
# --------------------------------------------------------------------------- #
def _mock_allowed() -> bool:
    """Whether a no-payment grant may happen.

    Mock checkout exists so the flow can be developed with zero setup. On a
    public deployment it is an open door: with no Stripe key set, anyone could
    POST /api/credits/checkout in a loop and mint unlimited credits, and credits
    are the product. So it is confined to LOCAL_MODE, or an explicit opt-in that
    nobody sets by accident.
    """
    return (os.environ.get("LOCAL_MODE") == "1"
            or os.environ.get("ALLOW_MOCK_PAYMENTS") == "1")


def _not_configured() -> HTTPException:
    return HTTPException(
        status_code=503,
        detail="Card payments are not switched on yet. Nothing was charged and no "
               "credits were added. Please contact support, or use another payment "
               "method if one is offered.")


def create_checkout(identity: str, pack: str) -> dict:
    """Create a one-time Stripe Checkout Session for a credit pack. Mock-grants
    immediately when Stripe isn't configured."""
    from credits import _PACKS_BY_ID, grant

    p = _PACKS_BY_ID.get(pack)
    if not p:
        raise ValueError(f"unknown pack: {pack!r}")

    key = _stripe_key()
    if not key:
        if not _mock_allowed():
            raise _not_configured()
        new_bal = grant(identity, p["credits"])
        return {"url": "/?credits=ok", "mode": "mock", "balance": new_bal}

    stripe = _load_stripe()
    stripe.api_key = key
    base = _app_url()
    session = stripe.checkout.Session.create(
        mode="payment",
        line_items=[{
            "quantity": 1,
            "price_data": {
                "currency": "usd",
                "unit_amount": int(p["price_usd"]) * 100,  # cents
                "product_data": {"name": p["label"]},
            },
        }],
        success_url=f"{base}/?credits=ok",
        cancel_url=f"{base}/?credits=cancel",
        metadata={"kind": "pack", "pack": p["id"], "identity": identity},
    )
    return {"url": session.url, "mode": "stripe"}


# --------------------------------------------------------------------------- #
# Checkout: monthly subscription
# --------------------------------------------------------------------------- #
def create_subscription(identity: str, plan: str) -> dict:
    """Create a recurring Stripe Checkout Session for a monthly plan. Mock-grants
    the month's credits and marks the subscription active when Stripe isn't
    configured."""
    from credits import _PLANS_BY_ID, grant, set_subscription

    pl = _PLANS_BY_ID.get(plan)
    if not pl:
        raise ValueError(f"unknown plan: {plan!r}")

    key = _stripe_key()
    if not key:
        if not _mock_allowed():
            raise _not_configured()
        new_bal = grant(identity, pl["credits_per_month"])
        set_subscription(identity, pl["id"], "active")
        return {"url": "/?sub=ok", "mode": "mock", "plan": pl["id"], "balance": new_bal}

    stripe = _load_stripe()
    stripe.api_key = key
    base = _app_url()
    meta = {"kind": "sub", "plan": pl["id"], "identity": identity}
    session = stripe.checkout.Session.create(
        mode="subscription",
        line_items=[{
            "quantity": 1,
            "price_data": {
                "currency": "usd",
                "unit_amount": int(pl["price_usd"]) * 100,
                "recurring": {"interval": "month"},
                "product_data": {"name": pl["label"]},
            },
        }],
        success_url=f"{base}/?sub=ok",
        cancel_url=f"{base}/?sub=cancel",
        metadata=meta,
        # Stamp the same metadata on the subscription so renewal invoices carry it.
        subscription_data={"metadata": meta},
    )
    return {"url": session.url, "mode": "stripe"}


# --------------------------------------------------------------------------- #
# Webhook fulfilment
# --------------------------------------------------------------------------- #
def _grant_from_metadata(md: dict) -> dict:
    """Grant credits for a completed checkout (one-time pack or first month of a
    subscription), keyed off the session metadata."""
    from credits import _PACKS_BY_ID, _PLANS_BY_ID, grant, set_subscription

    identity = md.get("identity")
    if not identity:
        return {"ok": True, "note": "no identity in metadata"}

    kind = md.get("kind")
    if kind == "pack":
        p = _PACKS_BY_ID.get(md.get("pack"))
        if p:
            bal = grant(identity, p["credits"])
            return {"ok": True, "granted": p["credits"], "identity": identity, "balance": bal}
    elif kind == "sub":
        pl = _PLANS_BY_ID.get(md.get("plan"))
        if pl:
            bal = grant(identity, pl["credits_per_month"])
            set_subscription(identity, pl["id"], "active")
            return {"ok": True, "granted": pl["credits_per_month"], "identity": identity, "balance": bal}
    return {"ok": True, "note": "no matching product"}


def _invoice_metadata(invoice: dict) -> dict:
    """Best-effort extraction of our metadata from an invoice object. Stripe puts
    subscription metadata in different places across API versions, so we probe a
    few known locations."""
    md = invoice.get("metadata") or {}
    if md.get("identity"):
        return md
    details = invoice.get("subscription_details") or {}
    md = details.get("metadata") or {}
    if md.get("identity"):
        return md
    for line in (invoice.get("lines") or {}).get("data", []) or []:
        lmd = line.get("metadata") or {}
        if lmd.get("identity"):
            return lmd
    return {}


def _grant_renewal(invoice: dict) -> dict:
    """Grant a plan's monthly credits again on a renewal invoice. The very first
    invoice of a subscription is skipped because checkout.session.completed
    already granted the first month."""
    from credits import _PLANS_BY_ID, grant, set_subscription

    if invoice.get("billing_reason") == "subscription_create":
        return {"ok": True, "skipped": "initial invoice already fulfilled"}

    md = _invoice_metadata(invoice)
    identity = md.get("identity")
    pl = _PLANS_BY_ID.get(md.get("plan"))
    if identity and pl:
        bal = grant(identity, pl["credits_per_month"])
        set_subscription(identity, pl["id"], "active")
        return {"ok": True, "renewed": pl["credits_per_month"], "identity": identity, "balance": bal}
    return {"ok": True, "note": "no matching subscription metadata"}


async def handle_webhook(request) -> dict:
    """Verify and process a Stripe webhook. Never grants on unverified input."""
    from fastapi import HTTPException

    secret = os.environ.get("STRIPE_WEBHOOK_SECRET")
    if not secret:
        # Not wired for webhooks (e.g. mock mode). Acknowledge without acting.
        return {"ok": True, "skipped": True}

    stripe = _load_stripe()
    key = _stripe_key()
    if key:
        stripe.api_key = key

    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig_header, secret.strip())
    except Exception as exc:  # bad signature / malformed payload — reject, do NOT grant
        raise HTTPException(status_code=400, detail=f"invalid webhook: {exc}")

    event_id = event.get("id")
    _ensure_events_table()
    if event_id and _already_processed(event_id):
        return {"ok": True, "duplicate": True}

    etype = event.get("type")
    obj = (event.get("data") or {}).get("object") or {}
    result: dict = {"ok": True, "type": etype}

    if etype == "checkout.session.completed":
        result = _grant_from_metadata(obj.get("metadata") or {})
    elif etype == "invoice.paid":
        result = _grant_renewal(obj)
    elif etype == "customer.subscription.deleted":
        md = obj.get("metadata") or {}
        identity = md.get("identity")
        if identity:
            from credits import set_subscription
            set_subscription(identity, md.get("plan") or "", "canceled")
            result = {"ok": True, "canceled": identity}

    if event_id:
        _mark_processed(event_id)
    return result
