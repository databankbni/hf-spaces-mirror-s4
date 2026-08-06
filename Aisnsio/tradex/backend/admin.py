"""Admin control plane for TradeX.

One place to run the whole product: users and their credits, what every AI call
actually costs us in tokens versus what we charged for it, the credit/pack/plan
prices, which pages ship, and which model the builder runs on.

Wire-up (main.py):

    from admin import admin_router, ensure_schema
    ensure_schema()
    app.include_router(admin_router)

Who counts as an admin: any email listed in the ADMIN_EMAILS space variable
(comma-separated), or the desktop owner when LOCAL_MODE=1. With ADMIN_EMAILS
unset nobody is an admin and every route here answers 403 — that is the safe
default for a public Space.
"""

from __future__ import annotations

import contextvars
import os
import uuid
import time
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from db import LOCK, get_conn

# --------------------------------------------------------------------------- #
# Token pricing
# --------------------------------------------------------------------------- #
# USD per MILLION tokens, current Anthropic list prices. Keep this table honest —
# every margin number in the dashboard is derived from it. A model missing here
# falls back to _DEFAULT_PRICE so an unknown id shows a conservative estimate
# rather than a free-looking $0.00.
MODEL_PRICES: dict[str, dict[str, float]] = {
    "claude-fable-5":    {"in": 10.0, "out": 50.0},
    "claude-opus-5":     {"in": 5.0,  "out": 25.0},
    "claude-opus-4-8":   {"in": 5.0,  "out": 25.0},
    "claude-opus-4-7":   {"in": 5.0,  "out": 25.0},
    "claude-opus-4-6":   {"in": 5.0,  "out": 25.0},
    "claude-sonnet-5":   {"in": 3.0,  "out": 15.0},
    "claude-sonnet-4-6": {"in": 3.0,  "out": 15.0},
    "claude-haiku-4-5":  {"in": 1.0,  "out": 5.0},
}

# What each model is for, in the customer's terms. Sonnet 5 carries introductory
# pricing until 2026-08-31; the table above deliberately holds its list price so
# margins do not break the day the discount ends.
MODEL_INFO: dict[str, dict[str, str]] = {
    "claude-fable-5": {
        "label": "Fable 5 — most capable",
        "note": "The strongest model available. For intricate multi-condition systems "
                "where getting the logic exactly right matters more than the price.",
        "tier": "premium"},
    "claude-opus-5": {
        "label": "Opus 5 — recommended",
        "note": "The default. Excellent at trading logic and clean, compilable code.",
        "tier": "standard"},
    "claude-opus-4-8": {
        "label": "Opus 4.8 — previous generation",
        "note": "The prior Opus. Same price as Opus 5; useful if you preferred its output.",
        "tier": "standard"},
    "claude-sonnet-5": {
        "label": "Sonnet 5 — fast & economical",
        "note": "Close to Opus quality on most strategies at roughly half the credits. "
                "The value pick for straightforward ideas.",
        "tier": "value"},
    "claude-sonnet-4-6": {
        "label": "Sonnet 4.6 — previous generation",
        "note": "The prior Sonnet, at the same price as Sonnet 5.",
        "tier": "value"},
    "claude-haiku-4-5": {
        "label": "Haiku 4.5 — cheapest & fastest",
        "note": "Lowest cost and quickest turnaround. Best for simple rule-based "
                "strategies; may struggle with complex multi-condition logic.",
        "tier": "budget"},
}


def model_info(model: str) -> dict[str, str]:
    return MODEL_INFO.get(model, {"label": model, "note": "", "tier": "standard"})


# Not every model takes output_config.effort — Haiku 4.5 rejects it outright with
# "This model does not support the effort parameter", which fails the whole build.
EFFORT_MODELS = {
    "claude-fable-5", "claude-opus-5", "claude-opus-4-8",
    "claude-opus-4-7", "claude-opus-4-6",
    "claude-sonnet-5", "claude-sonnet-4-6",
}


def supports_effort(model: str) -> bool:
    return model in EFFORT_MODELS
_DEFAULT_PRICE = {"in": 5.0, "out": 25.0}


def model_prices() -> dict[str, dict[str, float]]:
    """List prices with any admin overrides applied. Anthropic changes prices and
    the dashboard must be able to follow without a redeploy."""
    out = {m: dict(p) for m, p in MODEL_PRICES.items()}
    for m, p in (get_setting("model_prices") or {}).items():
        try:
            out.setdefault(m, {}).update({"in": float(p["in"]), "out": float(p["out"])})
        except (TypeError, ValueError, KeyError):
            continue
    return out

# Cached reads cost ~10% of base input; cache writes ~25% more than base input.
_CACHE_READ_MULT = 0.10
_CACHE_WRITE_MULT = 1.25


def price_for(model: str) -> dict[str, float]:
    return model_prices().get(model, _DEFAULT_PRICE)


def usd_for(model: str, tin: int, tout: int, cache_read: int = 0, cache_write: int = 0) -> float:
    """USD cost of one API call. Cached tokens are billed at their own rates, so
    a call that reads a big cached prefix is far cheaper than its raw token count
    suggests — counting them at full price would overstate our cost."""
    p = price_for(model)
    return (
        tin * p["in"]
        + tout * p["out"]
        + cache_read * p["in"] * _CACHE_READ_MULT
        + cache_write * p["in"] * _CACHE_WRITE_MULT
    ) / 1_000_000.0


# --------------------------------------------------------------------------- #
# Schema
# --------------------------------------------------------------------------- #
_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key    TEXT PRIMARY KEY,
    value  TEXT
);

CREATE TABLE IF NOT EXISTS usage (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ts           REAL,
    user_id      TEXT,
    action       TEXT,
    model        TEXT,
    in_tokens    INTEGER,
    out_tokens   INTEGER,
    cache_read   INTEGER,
    cache_write  INTEGER,
    cost_usd     REAL,
    job_id       TEXT
);
CREATE INDEX IF NOT EXISTS usage_ts_idx ON usage (ts);
CREATE INDEX IF NOT EXISTS usage_user_idx ON usage (user_id);

CREATE TABLE IF NOT EXISTS admins (
    email  TEXT PRIMARY KEY,
    added  REAL
);
"""


def ensure_schema() -> None:
    with LOCK:
        conn = get_conn()
        conn.executescript(_SCHEMA)
        conn.commit()


# --------------------------------------------------------------------------- #
# Settings KV
# --------------------------------------------------------------------------- #
import json as _json


def get_setting(key: str, default: Any = None) -> Any:
    row = get_conn().execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    if row is None:
        return default
    try:
        return _json.loads(row["value"])
    except Exception:
        return default


def set_setting(key: str, value: Any) -> None:
    with LOCK:
        conn = get_conn()
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, _json.dumps(value)),
        )
        conn.commit()


# --------------------------------------------------------------------------- #
# Editable product config (defaults live here; overrides live in settings)
# --------------------------------------------------------------------------- #
DEFAULT_ACTION_COSTS = {
    "build_text": 5,
    "build_link": 10,
    "fix": 3,
    "revise": 4,
    "improve": 5,
    "combine": 8,
}

# Which pages ship to customers. HOME is always on.
PAGE_CATALOG = ["DASHBOARD", "BUILDER", "OPTIMIZER", "DISCOVER", "KNOWLEDGE",
                "STRATEGIES", "HISTORY", "CONSISTENCY", "AI MARKET ANALYSIS",
                "LIVE TRADES", "MT5 BRIDGE", "ACCOUNT"]
DEFAULT_PAGES = {p: True for p in PAGE_CATALOG}


# --------------------------------------------------------------------------- #
# Payments
# --------------------------------------------------------------------------- #
# Stripe and PayPal go live when their keys are set. Crypto is direct-to-wallet:
# the customer sends to an address you own and submits the transaction hash, and
# an admin confirms it — no processor, no custody, works in every market.
DEFAULT_PAYMENTS = {
    "stripe_enabled": True,
    "paypal_enabled": False,
    "crypto_enabled": False,
    "paypal_email": "",
    "crypto_wallets": [],          # [{chain, symbol, address, note}]
    "crypto_note": "Send the exact amount, then paste your transaction hash. "
                   "Credits are added once the payment is confirmed.",
}


def payments() -> dict[str, Any]:
    saved = get_setting("payments") or {}
    cfg = {**DEFAULT_PAYMENTS, **saved}
    cfg["stripe_live"] = bool(os.environ.get("STRIPE_SECRET_KEY"))
    cfg["paypal_live"] = bool(os.environ.get("PAYPAL_CLIENT_ID"))
    return cfg


def public_payment_methods() -> list[dict[str, Any]]:
    """What the checkout screen should offer, safe for customer eyes."""
    cfg = payments()
    out = []
    if cfg.get("stripe_enabled"):
        out.append({"id": "stripe", "label": "Card", "live": cfg["stripe_live"]})
    if cfg.get("paypal_enabled") and cfg.get("paypal_email"):
        out.append({"id": "paypal", "label": "PayPal", "live": cfg["paypal_live"]})
    if cfg.get("crypto_enabled") and cfg.get("crypto_wallets"):
        out.append({"id": "crypto", "label": "Crypto",
                    "wallets": cfg["crypto_wallets"], "note": cfg.get("crypto_note")})
    return out


# --------------------------------------------------------------------------- #
# Cost model — what one creation actually costs us
# --------------------------------------------------------------------------- #
# Every customer-facing job is several API calls. These are the stages, with the
# tokens each one moves, so the dashboard can itemise a build instead of quoting
# one opaque number. Editable: as prompts change, the admin retunes these, or
# clicks "calibrate" to replace them with measured averages from real traffic.
#
# calls: how many times the stage runs (per_target=true multiplies by platform count)
DEFAULT_COST_MODEL: dict[str, list[dict[str, Any]]] = {
    "build_text": [
        {"stage": "Read the description → strategy spec", "calls": 1,
         "in_tokens": 2000, "out_tokens": 3000, "per_target": False},
        {"stage": "Generate platform code", "calls": 1,
         "in_tokens": 3000, "out_tokens": 6000, "per_target": True},
        {"stage": "Lint & repair the generated code", "calls": 1,
         "in_tokens": 6000, "out_tokens": 4000, "per_target": True},
    ],
    "build_link": [
        {"stage": "Read chart screenshots (vision, per frame)", "calls": 24,
         "in_tokens": 1600, "out_tokens": 300, "per_target": False, "per_frame": True},
        {"stage": "Transcript + screenshots → strategy spec", "calls": 1,
         "in_tokens": 26000, "out_tokens": 3000, "per_target": False},
        {"stage": "Generate platform code", "calls": 1,
         "in_tokens": 3000, "out_tokens": 6000, "per_target": True},
        {"stage": "Lint & repair the generated code", "calls": 1,
         "in_tokens": 6000, "out_tokens": 4000, "per_target": True},
    ],
    "fix": [
        {"stage": "Diagnose the compile error and rewrite", "calls": 1,
         "in_tokens": 6000, "out_tokens": 6000, "per_target": False},
    ],
    "revise": [
        {"stage": "Apply the requested change", "calls": 1,
         "in_tokens": 6000, "out_tokens": 6000, "per_target": False},
    ],
    "improve": [
        {"stage": "Read results (or screenshot) and rewrite for the goal", "calls": 1,
         "in_tokens": 8000, "out_tokens": 7000, "per_target": False},
    ],
    "combine": [
        {"stage": "Merge several specs into one strategy", "calls": 1,
         "in_tokens": 10000, "out_tokens": 4000, "per_target": False},
    ],
}

# Third-party services a build depends on — currently the video-ingest API. Cost
# arrives in two shapes and both matter: a per-download fee, and a subscription
# that only becomes a per-build number once you divide it by expected volume.
DEFAULT_SERVICE_COSTS = {
    "video_ingest": {
        "label": "Video ingest API (ytdlp.online)",
        "applies_to": "build_link",
        "per_job_usd": 0.0,
        "monthly_usd": 0.0,
        "expected_jobs_per_month": 100,
    },
}


def service_costs() -> dict[str, Any]:
    saved = get_setting("service_costs") or {}
    out = {k: dict(v) for k, v in DEFAULT_SERVICE_COSTS.items()}
    for k, v in saved.items():
        if k in out and isinstance(v, dict):
            out[k].update(v)
    return out


def service_cost_for(action: str) -> list[dict[str, Any]]:
    """Per-job cost of every external service this action uses. A monthly fee is
    amortised over expected volume — carrying it as zero would understate what a
    build costs and quietly eat the margin."""
    rows = []
    for cfg in service_costs().values():
        if cfg.get("applies_to") != action:
            continue
        try:
            per = float(cfg.get("per_job_usd") or 0)
            monthly = float(cfg.get("monthly_usd") or 0)
            jobs = max(1, int(cfg.get("expected_jobs_per_month") or 1))
        except (TypeError, ValueError):
            continue
        usd = per + monthly / jobs
        if usd > 0:
            rows.append({"stage": cfg.get("label", "External service"), "calls": 1,
                         "in_tokens": 0, "out_tokens": 0, "in_usd": 0.0,
                         "out_usd": 0.0, "usd": round(usd, 6),
                         "per_target": False, "external": True})
    return rows


# What a credit sells for = what it costs us x this. The user's rule: 20x.
DEFAULT_MARKUP = 20.0
# A build's cost depends on how many platforms were requested; price against the
# typical case rather than the cheapest, so the common job is never underwater.
DEFAULT_TARGETS_ASSUMED = 1


def cost_model() -> dict[str, list[dict[str, Any]]]:
    saved = get_setting("cost_model") or {}
    return {**DEFAULT_COST_MODEL, **{k: v for k, v in saved.items() if k in DEFAULT_COST_MODEL}}


def markup() -> float:
    try:
        return float(get_setting("markup") or DEFAULT_MARKUP)
    except (TypeError, ValueError):
        return DEFAULT_MARKUP


def targets_assumed() -> int:
    try:
        return max(1, int(get_setting("targets_assumed") or DEFAULT_TARGETS_ASSUMED))
    except (TypeError, ValueError):
        return DEFAULT_TARGETS_ASSUMED


def estimate_action(action: str, model: str = "", targets: int = 0,
                    frames: int | None = None, complexity: str = "") -> dict[str, Any]:
    """Itemise what one job of this type costs us, stage by stage.

    frames overrides the per-screenshot vision stage, so a customer who samples
    a video more finely is quoted the cost they actually cause."""
    model = model or active_model()
    targets = targets or targets_assumed()
    p = price_for(model)
    stages = []
    total = 0.0
    for s in cost_model().get(action, []):
        calls = max(0, int(s.get("calls", 1) or 0))
        if s.get("per_target"):
            calls *= targets
        elif frames is not None and s.get("per_frame"):
            # Only the vision stage scales with screenshot count. Matching on the
            # stage's wording once caught the spec stage too, which mentions
            # screenshots but runs exactly once.
            calls = max(1, int(frames))
        tin = max(0, int(s.get("in_tokens", 0) or 0))
        tout = max(0, int(s.get("out_tokens", 0) or 0))
        if complexity:
            # Effort shows up almost entirely in output tokens.
            tout = int(tout * COMPLEXITY_TIERS[resolve_complexity(complexity)]["out_multiplier"])
        usd = calls * (tin * p["in"] + tout * p["out"]) / 1_000_000.0
        total += usd
        stages.append({
            "stage": s.get("stage", "?"), "calls": calls,
            "in_tokens": tin, "out_tokens": tout,
            "in_usd": round(calls * tin * p["in"] / 1_000_000.0, 6),
            "out_usd": round(calls * tout * p["out"] / 1_000_000.0, 6),
            "usd": round(usd, 6), "per_target": bool(s.get("per_target")),
        })
    for ext in service_cost_for(action):
        stages.append(ext)
        total += ext["usd"]
    return {"action": action, "model": model, "targets": targets,
            "stages": stages, "cost_usd": round(total, 6)}


def measured_action_cost(action: str, days: int = 30) -> float | None:
    """Average real cost per job from the usage log — the reality check on the
    estimate above. None until enough traffic exists to mean anything."""
    row = get_conn().execute(
        "SELECT COALESCE(SUM(cost_usd),0) usd, COUNT(DISTINCT job_id) jobs"
        " FROM usage WHERE action = ? AND ts >= ? AND job_id IS NOT NULL",
        (action, time.time() - days * 86400),
    ).fetchone()
    jobs = row["jobs"] or 0
    return round(float(row["usd"]) / jobs, 6) if jobs else None


def derived_pricing() -> dict[str, Any]:
    """The whole pricing chain, derived from token prices upward.

    token prices -> cost of each creation -> credit price (cost x markup)
    -> pack and plan prices. Change a token price and everything downstream moves.
    """
    model = active_model()
    costs = action_costs()
    m = markup()

    per_action = []
    for action in DEFAULT_COST_MODEL:
        est = estimate_action(action, model)
        credits = costs.get(action, 0)
        per_action.append({
            **est,
            "credits_charged": credits,
            "measured_cost_usd": measured_action_cost(action),
            # What one credit must sell for if THIS action is to hit the markup.
            "required_credit_usd": round(est["cost_usd"] * m / credits, 6) if credits else None,
        })

    # Price the credit off the action that costs the most per credit charged —
    # anything cheaper then clears the markup comfortably, and no job runs at a loss.
    needs = [a["required_credit_usd"] for a in per_action if a["required_credit_usd"]]
    credit_usd = max(needs) if needs else 0.05
    binding = next((a["action"] for a in per_action
                    if a["required_credit_usd"] == credit_usd), None)

    return {
        "model": model,
        "model_price": price_for(model),
        "markup": m,
        "targets_assumed": targets_assumed(),
        "actions": per_action,
        "credit_price_usd": round(credit_usd, 6),
        "binding_action": binding,
        "packs": _derive_packs(credit_usd),
        "plans": _derive_plans(credit_usd),
    }


# Pack sizes and their volume discounts. Bigger commitment, better rate.
DEFAULT_PACK_SHAPE = [
    # Small-order premium: without it, rounding made two 50s cheaper than one 100.
    {"id": "pack_50",   "credits": 50,   "discount": -0.05, "label": "Top-up"},
    {"id": "pack_100",  "credits": 100,  "discount": 0.05, "label": "Starter"},
    {"id": "pack_300",  "credits": 300,  "discount": 0.12, "label": "Standard"},
    {"id": "pack_1000", "credits": 1000, "discount": 0.22, "label": "Pro"},
    {"id": "pack_3000", "credits": 3000, "discount": 0.35, "label": "Elite"},
    {"id": "pack_10000", "credits": 10000, "discount": 0.45, "label": "Master"},
]
# Monthly tiers are anchored to a PRICE the market will accept, and the credit
# allowance is derived from it — the reverse of the packs, where the credits are
# fixed and the price falls out. The discount still grows with commitment, so the
# per-credit rate improves as you move up.
DEFAULT_PLAN_SHAPE = [
    {"id": "monthly_pro",    "price_usd": 99,  "discount": 0.00, "label": "Pro"},
    {"id": "monthly_elite",  "price_usd": 299, "discount": 0.20, "label": "Elite"},
    {"id": "monthly_master", "price_usd": 799, "discount": 0.30, "label": "Master"},
]


def _round_price(usd: float) -> float:
    """Round to a price that looks like a price, not a calculation."""
    if usd < 10:
        return round(usd) - 0.01 if round(usd) >= 1 else round(usd, 2)
    if usd < 100:
        return float(int(round(usd / 5.0)) * 5 - 1)
    return float(int(round(usd / 10.0)) * 10 - 1)


def _derive_packs(credit_usd: float) -> list[dict[str, Any]]:
    """Bigger packs must always beat smaller ones per credit, or a customer can
    game the ladder by buying several small packs."""
    shape = get_setting("pack_shape") or DEFAULT_PACK_SHAPE
    out = []
    for s in shape:
        credits = int(s.get("credits", 0) or 0)
        disc = float(s.get("discount", 0) or 0)
        raw = credits * credit_usd * (1 - disc)
        price = _round_price(raw)
        out.append({
            "id": s.get("id"), "credits": credits, "price_usd": price,
            "label": f"{s.get('label', s.get('id'))} — {credits:,} credits",
            "discount": disc, "raw_usd": round(raw, 2),
            "effective_credit_usd": round(price / credits, 6) if credits else None,
        })
    return out


def _derive_plans(credit_usd: float) -> list[dict[str, Any]]:
    """A plan can be anchored either way: give it price_usd and the credits are
    computed, or credits_per_month and the price is. Derived credits are rounded
    DOWN to a clean step so the plan never quietly sells below its own rate."""
    shape = get_setting("plan_shape") or DEFAULT_PLAN_SHAPE
    out = []
    for s in shape:
        disc = float(s.get("discount", 0) or 0)
        rate = credit_usd * (1 - disc) or credit_usd or 0.05
        if s.get("price_usd"):
            price = float(s["price_usd"])
            credits = int(price / rate // 5 * 5) if rate > 0 else 0
            credits = max(5, credits)
        else:
            credits = int(s.get("credits_per_month", 0) or 0)
            price = _round_price(credits * rate)
        out.append({
            "id": s.get("id"), "credits_per_month": credits, "price_usd": price,
            "label": f"{s.get('label', s.get('id'))} — {credits:,} credits/month",
            "discount": disc,
            "effective_credit_usd": round(price / credits, 6) if credits else None,
        })
    return out


# Extra credits per additional platform. Code generation runs once per platform,
# so a 3-platform build costs us ~3x the codegen — a flat price would lose money
# on exactly the orders we most want.
DEFAULT_PER_TARGET_COSTS = {"build_text": 4, "build_link": 4}


def per_target_costs() -> dict[str, int]:
    saved = get_setting("per_target_costs") or {}
    return {**DEFAULT_PER_TARGET_COSTS, **{k: int(v) for k, v in saved.items()
                                           if k in DEFAULT_PER_TARGET_COSTS}}


# How long a video we assume when quoting before we have actually fetched it.
DEFAULT_ASSUMED_VIDEO_SEC = 600


def assumed_video_sec() -> int:
    try:
        return max(30, int(get_setting("assumed_video_sec") or DEFAULT_ASSUMED_VIDEO_SEC))
    except (TypeError, ValueError):
        return DEFAULT_ASSUMED_VIDEO_SEC


def frames_for(interval_sec: float, duration_sec: float | None = None) -> int:
    """How many screenshots a video yields at this sampling rate, respecting the
    admin's hard cap. Used both to quote and to charge, so the two agree."""
    cfg = ai_settings()
    cap = max(1, int(cfg.get("max_frames") or 24))
    iv = max(1.0, float(interval_sec or cfg.get("frame_interval_sec") or 5))
    dur = float(duration_sec if duration_sec else assumed_video_sec())
    return max(1, min(cap, int(dur // iv) or 1))


def quote_credits(action: str, targets: int = 1, frames: int | None = None,
                  model: str | None = None, complexity: str | None = None) -> int:
    """What this exact job will be charged.

    The first platform is included in the base price; each extra one adds its own
    generation pass. For a video build the screenshot count is the customer's
    choice, so the price is derived from the same cost model the dashboard uses
    rather than a flat fee — sample twice as often and you pay for it.
    """
    base = int(action_costs().get(action, 0))
    extra = int(per_target_costs().get(action, 0))
    price = base + max(0, int(targets) - 1) * extra

    chosen = resolve_model(model)
    default_frames = frames_for(ai_settings().get("frame_interval_sec") or 5)
    want_frames = frames if (action == "build_link" and frames is not None) else None
    base_frames = default_frames if action == "build_link" else None

    tier = resolve_complexity(complexity) if supports_effort(chosen) else DEFAULT_COMPLEXITY
    if want_frames is None and chosen == active_model() and tier == DEFAULT_COMPLEXITY:
        return price          # nothing non-standard was asked for

    # Re-cost the job as configured, compare against the standard configuration,
    # and move the price by the difference. Sampling twice as often, or picking a
    # pricier model, costs the customer what it costs us — times the markup.
    est = estimate_action(action, model=chosen, targets=targets, frames=want_frames,
                          complexity=tier)
    est_std = estimate_action(action, model=active_model(), targets=targets,
                              frames=base_frames, complexity=DEFAULT_COMPLEXITY)
    cpc = credit_price_usd() or 0.05
    delta_credits = (est["cost_usd"] - est_std["cost_usd"]) * markup() / cpc
    import math

    return max(1, int(math.ceil(price + delta_credits)))


def action_costs() -> dict[str, int]:
    saved = get_setting("action_costs") or {}
    return {**DEFAULT_ACTION_COSTS, **saved}


def cost_of(action: str) -> int:
    return int(action_costs().get(action, 0))


def page_flags() -> dict[str, bool]:
    saved = get_setting("pages") or {}
    return {**DEFAULT_PAGES, **{k: bool(v) for k, v in saved.items() if k in DEFAULT_PAGES}}


def active_model() -> str:
    """Model override set from the dashboard, else the env default."""
    return get_setting("model") or os.environ.get("CLAUDE_MODEL") or "claude-opus-5"


# --------------------------------------------------------------------------- #
# Usage recording
# --------------------------------------------------------------------------- #
# Set per request so a recorded call knows which feature and user it belongs to.
_ctx_action: contextvars.ContextVar[str] = contextvars.ContextVar("tx_action", default="other")
_ctx_user: contextvars.ContextVar[str] = contextvars.ContextVar("tx_user", default="guest")
# One customer-facing job spans several API calls; a shared id lets us total the
# real cost of a whole build rather than of one call inside it.
_ctx_job: contextvars.ContextVar[str] = contextvars.ContextVar("tx_job", default="")


def set_context(action: str, user: str) -> None:
    _ctx_action.set(action or "other")
    _ctx_user.set(user or "guest")
    _ctx_job.set(uuid.uuid4().hex)


def record_usage(model: str, usage: Any) -> None:
    """Log one API call's token usage. Never raises — accounting must not be able
    to break a build the customer already paid for."""
    try:
        tin = int(getattr(usage, "input_tokens", 0) or 0)
        tout = int(getattr(usage, "output_tokens", 0) or 0)
        cr = int(getattr(usage, "cache_read_input_tokens", 0) or 0)
        cw = int(getattr(usage, "cache_creation_input_tokens", 0) or 0)
        cost = usd_for(model, tin, tout, cr, cw)
        with LOCK:
            conn = get_conn()
            conn.execute(
                "INSERT INTO usage (ts, user_id, action, model, in_tokens, out_tokens,"
                " cache_read, cache_write, cost_usd, job_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (time.time(), _ctx_user.get(), _ctx_action.get(), model,
                 tin, tout, cr, cw, cost, _ctx_job.get() or None),
            )
            conn.commit()
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# Admin gate
# --------------------------------------------------------------------------- #
def _admin_emails() -> set[str]:
    raw = os.environ.get("ADMIN_EMAILS", "")
    env = {e.strip().lower() for e in raw.split(",") if e.strip()}
    rows = get_conn().execute("SELECT email FROM admins").fetchall()
    return env | {r["email"].lower() for r in rows}


def is_admin(request: Request) -> bool:
    # The desktop app runs on the owner's own machine — they are the admin.
    if os.environ.get("LOCAL_MODE") == "1":
        return True
    from auth import current_identity  # imported lazily to avoid a cycle

    uid = current_identity(request)
    if uid in ("guest", ""):
        return False
    row = get_conn().execute("SELECT email FROM users WHERE id = ?", (uid,)).fetchone()
    if not row or not row["email"]:
        return False
    return row["email"].lower() in _admin_emails()


def _deny() -> JSONResponse:
    return JSONResponse({"error": "admin only"}, status_code=403)


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
admin_router = APIRouter(prefix="/api/admin", tags=["admin"])


def _day_bounds(days: int) -> float:
    return time.time() - days * 86400


@admin_router.get("/overview")
def overview(request: Request, days: int = 30):
    """Headline numbers: what we earned, what we spent on tokens, what's left."""
    if not is_admin(request):
        return _deny()
    conn = get_conn()
    since = _day_bounds(days)

    users = conn.execute("SELECT COUNT(*) c FROM users").fetchone()["c"]
    new_users = conn.execute("SELECT COUNT(*) c FROM users WHERE created >= ?", (since,)).fetchone()["c"]
    outstanding = conn.execute("SELECT COALESCE(SUM(balance),0) b FROM credits").fetchone()["b"]

    spend = conn.execute(
        "SELECT COALESCE(SUM(cost_usd),0) usd, COALESCE(SUM(in_tokens),0) tin,"
        " COALESCE(SUM(out_tokens),0) tout, COUNT(*) calls FROM usage WHERE ts >= ?",
        (since,),
    ).fetchone()

    # Credits actually consumed (ledger debits) are the revenue-recognised side.
    burned = conn.execute(
        "SELECT COALESCE(-SUM(delta),0) n FROM ledger WHERE delta < 0 AND ts >= ?", (since,)
    ).fetchone()["n"]
    granted = conn.execute(
        "SELECT COALESCE(SUM(delta),0) n FROM ledger WHERE delta > 0 AND ts >= ?", (since,)
    ).fetchone()["n"]

    cpc = credit_price_usd()
    revenue = burned * cpc
    cost = float(spend["usd"] or 0.0)
    return {
        "days": days,
        "users": users,
        "new_users": new_users,
        "credits_outstanding": outstanding,
        "credits_burned": burned,
        "credits_granted": granted,
        "credit_price_usd": cpc,
        "revenue_usd": round(revenue, 4),
        "token_cost_usd": round(cost, 4),
        "margin_usd": round(revenue - cost, 4),
        "margin_pct": round((revenue - cost) / revenue * 100, 1) if revenue > 0 else None,
        "calls": spend["calls"],
        "in_tokens": spend["tin"],
        "out_tokens": spend["tout"],
        "model": active_model(),
        "liability_usd": round(outstanding * cpc, 2),
    }


def credit_price_usd() -> float:
    """USD a single credit sells for.

    An admin override wins. Otherwise the price is derived from what a creation
    actually costs times the markup, so it can never silently drift below cost
    the way a hand-written default does."""
    override = get_setting("credit_price_usd")
    if override:
        return float(override)
    try:
        return _derived_credit_price()
    except Exception:
        return 0.05


def _derived_credit_price() -> float:
    """The credit price the markup rule implies, set by whichever action needs
    the most — so no job runs at a loss."""
    costs = action_costs()
    m = markup()
    needs = []
    for action in DEFAULT_COST_MODEL:
        credits = costs.get(action, 0)
        if not credits:
            continue
        est = estimate_action(action, complexity=DEFAULT_COMPLEXITY)
        needs.append(est["cost_usd"] * m / credits)
    return max(needs) if needs else 0.05


@admin_router.get("/economics")
def economics(request: Request, days: int = 30):
    """Per-action unit economics: what each feature costs us versus what we charge.
    This is the number that decides whether the pricing works."""
    if not is_admin(request):
        return _deny()
    conn = get_conn()
    since = _day_bounds(days)
    rows = conn.execute(
        "SELECT action, COUNT(*) calls, COALESCE(SUM(cost_usd),0) usd,"
        " COALESCE(SUM(in_tokens),0) tin, COALESCE(SUM(out_tokens),0) tout"
        " FROM usage WHERE ts >= ? GROUP BY action ORDER BY usd DESC",
        (since,),
    ).fetchall()

    costs = action_costs()
    cpc = credit_price_usd()
    out = []
    for r in rows:
        action = r["action"]
        calls = r["calls"] or 0
        usd = float(r["usd"] or 0.0)
        # One customer-facing job can span several API calls, so bill-per-job is
        # tracked separately in the ledger; here we report cost per API call and
        # compare it against the credit price of the matching action.
        charged = costs.get(action)
        charge_usd = charged * cpc if charged is not None else None
        out.append({
            "action": action,
            "calls": calls,
            "cost_usd": round(usd, 4),
            "cost_per_call_usd": round(usd / calls, 4) if calls else 0.0,
            "credits_charged": charged,
            "charge_usd": round(charge_usd, 4) if charge_usd is not None else None,
            "margin_per_call_usd": round(charge_usd - usd / calls, 4)
                if (charge_usd is not None and calls) else None,
            "in_tokens": r["tin"],
            "out_tokens": r["tout"],
        })
    return {"days": days, "credit_price_usd": cpc, "model": active_model(), "actions": out}


@admin_router.get("/prices")
def prices(request: Request):
    """The token price table every cost number is derived from."""
    if not is_admin(request):
        return _deny()
    cur = active_model()
    return {
        "active_model": cur,
        "active_price": price_for(cur),
        "models": [{"model": m, **p} for m, p in MODEL_PRICES.items()],
        "cache_read_multiplier": _CACHE_READ_MULT,
        "cache_write_multiplier": _CACHE_WRITE_MULT,
    }


@admin_router.get("/usage")
def usage_series(request: Request, days: int = 14):
    """Daily token spend, for the chart."""
    if not is_admin(request):
        return _deny()
    rows = get_conn().execute(
        "SELECT CAST(ts/86400 AS INTEGER) d, COALESCE(SUM(cost_usd),0) usd,"
        " COUNT(*) calls, COALESCE(SUM(out_tokens),0) tout"
        " FROM usage WHERE ts >= ? GROUP BY d ORDER BY d",
        (_day_bounds(days),),
    ).fetchall()
    return {"days": days, "series": [
        {"day": int(r["d"]) * 86400, "cost_usd": round(float(r["usd"]), 4),
         "calls": r["calls"], "out_tokens": r["tout"]}
        for r in rows
    ]}


@admin_router.get("/users")
def list_users(request: Request, q: str = "", limit: int = 100):
    if not is_admin(request):
        return _deny()
    conn = get_conn()
    sql = (
        "SELECT u.id, u.email, u.created, COALESCE(c.balance,0) balance,"
        " s.plan, s.status FROM users u"
        " LEFT JOIN credits c ON c.user_id = u.id"
        " LEFT JOIN subscriptions s ON s.user_id = u.id"
    )
    args: tuple = ()
    if q:
        sql += " WHERE u.email LIKE ?"
        args = (f"%{q}%",)
    sql += " ORDER BY u.created DESC LIMIT ?"
    args = args + (max(1, min(limit, 500)),)
    rows = conn.execute(sql, args).fetchall()
    admins = _admin_emails()
    spend = {
        r["user_id"]: float(r["usd"] or 0)
        for r in conn.execute(
            "SELECT user_id, SUM(cost_usd) usd FROM usage GROUP BY user_id"
        ).fetchall()
    }
    return {"users": [{
        "id": r["id"], "email": r["email"], "created": r["created"],
        "balance": r["balance"], "plan": r["plan"], "status": r["status"],
        "is_admin": bool(r["email"] and r["email"].lower() in admins),
        "token_cost_usd": round(spend.get(r["id"], 0.0), 4),
    } for r in rows]}


@admin_router.post("/users/{user_id}/credits")
async def adjust_credits(user_id: str, request: Request):
    """Grant (positive) or claw back (negative) credits, with a ledger reason."""
    if not is_admin(request):
        return _deny()
    body = await request.json()
    try:
        delta = int(body.get("delta", 0))
    except (TypeError, ValueError):
        return JSONResponse({"error": "delta must be an integer"}, status_code=400)
    if delta == 0:
        return JSONResponse({"error": "delta must be non-zero"}, status_code=400)
    reason = str(body.get("reason") or "admin adjustment")[:120]

    import credits as credits_mod

    if delta > 0:
        balance = credits_mod.grant(user_id, delta)
    else:
        # charge() refuses to go negative; clamp so a claw-back can't underflow.
        have = credits_mod.get_balance(user_id)
        take = min(-delta, have)
        if take <= 0:
            return {"ok": True, "balance": have, "note": "nothing to deduct"}
        credits_mod.charge(user_id, take)
        balance = credits_mod.get_balance(user_id)
    with LOCK:
        conn = get_conn()
        conn.execute(
            "UPDATE ledger SET reason = ? WHERE id = (SELECT MAX(id) FROM ledger WHERE user_id = ?)",
            (f"admin: {reason}", user_id),
        )
        conn.commit()
    return {"ok": True, "balance": balance}


@admin_router.post("/users/{user_id}/admin")
async def set_admin(user_id: str, request: Request):
    """Promote or demote a user. Stored by email so it survives a user re-create."""
    if not is_admin(request):
        return _deny()
    body = await request.json()
    make = bool(body.get("admin"))
    row = get_conn().execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row or not row["email"]:
        return JSONResponse({"error": "no such user"}, status_code=404)
    email = row["email"].lower()
    env_admins = {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}
    if not make and email in env_admins:
        return JSONResponse(
            {"error": "this admin comes from the ADMIN_EMAILS space variable — "
                      "remove it there instead"}, status_code=400)
    with LOCK:
        conn = get_conn()
        if make:
            conn.execute("INSERT OR IGNORE INTO admins (email, added) VALUES (?, ?)",
                         (email, time.time()))
        else:
            conn.execute("DELETE FROM admins WHERE email = ?", (email,))
        conn.commit()
    return {"ok": True, "email": email, "is_admin": make}


@admin_router.delete("/users/{user_id}")
def delete_user(user_id: str, request: Request):
    """Remove a user and everything attached to them."""
    if not is_admin(request):
        return _deny()
    with LOCK:
        conn = get_conn()
        for sql in (
            "DELETE FROM sessions WHERE user_id = ?",
            "DELETE FROM credits WHERE user_id = ?",
            "DELETE FROM ledger WHERE user_id = ?",
            "DELETE FROM subscriptions WHERE user_id = ?",
            "DELETE FROM users WHERE id = ?",
        ):
            conn.execute(sql, (user_id,))
        conn.commit()
    return {"ok": True}


@admin_router.get("/ledger")
def ledger(request: Request, limit: int = 100, user_id: str = ""):
    if not is_admin(request):
        return _deny()
    sql = ("SELECT l.id, l.user_id, u.email, l.delta, l.reason, l.balance, l.ts"
           " FROM ledger l LEFT JOIN users u ON u.id = l.user_id")
    args: tuple = ()
    if user_id:
        sql += " WHERE l.user_id = ?"
        args = (user_id,)
    sql += " ORDER BY l.id DESC LIMIT ?"
    args = args + (max(1, min(limit, 500)),)
    rows = get_conn().execute(sql, args).fetchall()
    return {"entries": [dict(r) for r in rows]}


@admin_router.get("/config")
def admin_config(request: Request):
    """Everything editable from the dashboard, in one payload."""
    if not is_admin(request):
        return _deny()
    from credits import PACKS, PLANS

    return {
        "action_costs": action_costs(),
        "default_action_costs": DEFAULT_ACTION_COSTS,
        "pages": page_flags(),
        "page_catalog": PAGE_CATALOG,
        "model": active_model(),
        "model_choices": sorted(MODEL_PRICES.keys()),
        "credit_price_usd": credit_price_usd(),
        "packs": get_setting("packs") or PACKS,
        "plans": get_setting("plans") or PLANS,
    }


@admin_router.post("/config")
async def save_config(request: Request):
    """Persist any subset of the editable config."""
    if not is_admin(request):
        return _deny()
    body = await request.json()

    if "action_costs" in body:
        costs = {}
        for k, v in (body["action_costs"] or {}).items():
            if k in DEFAULT_ACTION_COSTS:
                try:
                    costs[k] = max(0, int(v))
                except (TypeError, ValueError):
                    return JSONResponse({"error": f"{k} must be a whole number"}, status_code=400)
        set_setting("action_costs", costs)

    if "pages" in body:
        set_setting("pages", {k: bool(v) for k, v in (body["pages"] or {}).items()
                              if k in DEFAULT_PAGES})

    if "model" in body:
        m = str(body["model"] or "").strip()
        if m and m not in MODEL_PRICES:
            return JSONResponse(
                {"error": f"unknown model '{m}' — add it to MODEL_PRICES first so its "
                          f"cost is tracked"}, status_code=400)
        set_setting("model", m or None)

    if "credit_price_usd" in body:
        try:
            set_setting("credit_price_usd", max(0.0, float(body["credit_price_usd"])))
        except (TypeError, ValueError):
            return JSONResponse({"error": "credit_price_usd must be a number"}, status_code=400)

    if "packs" in body:
        set_setting("packs", body["packs"])
    if "plans" in body:
        set_setting("plans", body["plans"])

    return {"ok": True, **admin_config(request)}


@admin_router.get("/pricing")
def pricing(request: Request):
    """The full chain: token prices → per-stage cost of each creation → credit
    price at the configured markup → pack and plan prices."""
    if not is_admin(request):
        return _deny()
    d = derived_pricing()
    from credits import PACKS, PLANS

    return {
        **d,
        "model_prices": [{"model": m, **p} for m, p in sorted(model_prices().items())],
        "cost_model": cost_model(),
        "service_costs": service_costs(),
        "action_costs": action_costs(),
        "live_credit_price_usd": credit_price_usd(),
        "live_packs": get_setting("packs") or PACKS,
        "live_plans": get_setting("plans") or PLANS,
        "pack_shape": get_setting("pack_shape") or DEFAULT_PACK_SHAPE,
        "plan_shape": get_setting("plan_shape") or DEFAULT_PLAN_SHAPE,
    }


@admin_router.post("/pricing")
async def save_pricing(request: Request):
    """Edit any input to the pricing chain: token prices, the per-stage cost
    model, the markup, credits charged per action, pack/plan shape."""
    if not is_admin(request):
        return _deny()
    body = await request.json()

    if "model_prices" in body:
        clean = {}
        for m, p in (body["model_prices"] or {}).items():
            try:
                clean[m] = {"in": max(0.0, float(p["in"])), "out": max(0.0, float(p["out"]))}
            except (TypeError, ValueError, KeyError):
                return JSONResponse({"error": f"bad price for {m}"}, status_code=400)
        set_setting("model_prices", clean)

    if "cost_model" in body:
        clean = {}
        for action, stages in (body["cost_model"] or {}).items():
            if action not in DEFAULT_COST_MODEL:
                continue
            rows = []
            for s in stages or []:
                try:
                    rows.append({
                        "stage": str(s.get("stage") or "")[:120],
                        "calls": max(0, int(s.get("calls", 1))),
                        "in_tokens": max(0, int(s.get("in_tokens", 0))),
                        "out_tokens": max(0, int(s.get("out_tokens", 0))),
                        "per_target": bool(s.get("per_target")),
                        "per_frame": bool(s.get("per_frame")),
                    })
                except (TypeError, ValueError):
                    return JSONResponse({"error": f"bad stage in {action}"}, status_code=400)
            clean[action] = rows
        set_setting("cost_model", clean)

    if "service_costs" in body:
        clean = service_costs()
        for k, v in (body["service_costs"] or {}).items():
            if k not in clean or not isinstance(v, dict):
                continue
            for f, cast in (("per_job_usd", float), ("monthly_usd", float),
                            ("expected_jobs_per_month", int)):
                if f in v:
                    try:
                        clean[k][f] = max(0, cast(v[f]))
                    except (TypeError, ValueError):
                        return JSONResponse({"error": f"{f} must be a number"}, status_code=400)
        set_setting("service_costs", clean)

    if "markup" in body:
        try:
            set_setting("markup", max(1.0, float(body["markup"])))
        except (TypeError, ValueError):
            return JSONResponse({"error": "markup must be a number >= 1"}, status_code=400)

    if "targets_assumed" in body:
        try:
            set_setting("targets_assumed", max(1, int(body["targets_assumed"])))
        except (TypeError, ValueError):
            return JSONResponse({"error": "targets_assumed must be a whole number"}, status_code=400)

    if "action_costs" in body:
        costs = {}
        for k, v in (body["action_costs"] or {}).items():
            if k in DEFAULT_ACTION_COSTS:
                try:
                    costs[k] = max(0, int(v))
                except (TypeError, ValueError):
                    return JSONResponse({"error": f"{k} must be a whole number"}, status_code=400)
        set_setting("action_costs", costs)

    if "pack_shape" in body:
        set_setting("pack_shape", body["pack_shape"])
    if "plan_shape" in body:
        set_setting("plan_shape", body["plan_shape"])

    return {"ok": True, **derived_pricing()}


@admin_router.post("/pricing/apply")
def apply_pricing(request: Request):
    """Publish the derived prices: the credit price, packs, and plans customers
    actually see become the numbers the markup rule produces."""
    if not is_admin(request):
        return _deny()
    d = derived_pricing()
    set_setting("credit_price_usd", d["credit_price_usd"])
    set_setting("packs", [{"id": p["id"], "credits": p["credits"],
                           "price_usd": p["price_usd"], "label": p["label"]}
                          for p in d["packs"]])
    set_setting("plans", [{"id": p["id"], "credits_per_month": p["credits_per_month"],
                           "price_usd": p["price_usd"], "label": p["label"]}
                          for p in d["plans"]])
    return {"ok": True, "applied": True, **d}


@admin_router.post("/pricing/calibrate")
def calibrate(request: Request, days: int = 30):
    """Replace the estimated cost model with what real traffic actually used.
    Only rewrites actions that have enough completed jobs to be meaningful."""
    if not is_admin(request):
        return _deny()
    conn = get_conn()
    since = time.time() - days * 86400
    model = cost_model()
    updated, skipped = [], []
    for action in DEFAULT_COST_MODEL:
        row = conn.execute(
            "SELECT COUNT(DISTINCT job_id) jobs, COALESCE(SUM(in_tokens),0) tin,"
            " COALESCE(SUM(out_tokens),0) tout, COUNT(*) calls"
            " FROM usage WHERE action = ? AND ts >= ? AND job_id IS NOT NULL",
            (action, since),
        ).fetchone()
        jobs = row["jobs"] or 0
        if jobs < 3:                      # too little signal to trust
            skipped.append({"action": action, "jobs": jobs})
            continue
        model[action] = [{
            "stage": f"Measured average over {jobs} job(s)",
            "calls": max(1, round((row["calls"] or 0) / jobs)),
            "in_tokens": round((row["tin"] or 0) / max(1, row["calls"] or 1)),
            "out_tokens": round((row["tout"] or 0) / max(1, row["calls"] or 1)),
            "per_target": False,
        }]
        updated.append({"action": action, "jobs": jobs})
    set_setting("cost_model", model)
    return {"ok": True, "updated": updated, "skipped": skipped, **derived_pricing()}


@admin_router.get("/system")
def system(request: Request):
    """Operational health — the things that silently break a deploy."""
    if not is_admin(request):
        return _deny()
    conn = get_conn()
    import db as db_mod

    try:
        db_bytes = db_mod.DB_PATH.stat().st_size
    except Exception:
        db_bytes = 0

    return {
        "model": active_model(),
        "has_anthropic_key": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "local_mode": os.environ.get("LOCAL_MODE") == "1",
        "stripe_live": bool(os.environ.get("STRIPE_SECRET_KEY")),
        "auto_campaign": os.environ.get("AUTO_CAMPAIGN") == "1",
        "admin_emails_set": bool(os.environ.get("ADMIN_EMAILS")),
        "youtube_search_key": bool(os.environ.get("YOUTUBE_API_KEY")),
        "chartimg_key": bool(os.environ.get("CHARTIMG_API_KEY")),
        "ytdlp_proxy": bool(os.environ.get("YTDLP_PROXY")),
        "ytdlp_online_key": bool(os.environ.get("YTDLP_ONLINE_API_KEY")),
        "ytdlp_cookies": bool(os.environ.get("YTDLP_COOKIES")),
        "ytdlp_cookies_instagram": bool(os.environ.get("YTDLP_COOKIES_INSTAGRAM")),
        "db_path": str(db_mod.DB_PATH),
        "db_bytes": db_bytes,
        "db_persistent": str(db_mod.DB_PATH).startswith("/data"),
        "counts": {
            "users": conn.execute("SELECT COUNT(*) c FROM users").fetchone()["c"],
            "sessions": conn.execute("SELECT COUNT(*) c FROM sessions").fetchone()["c"],
            "ledger": conn.execute("SELECT COUNT(*) c FROM ledger").fetchone()["c"],
            "usage": conn.execute("SELECT COUNT(*) c FROM usage").fetchone()["c"],
        },
    }


# --------------------------------------------------------------------------- #
# Public quote endpoint (no admin gate — the builder shows this before you spend)
# --------------------------------------------------------------------------- #
quote_router = APIRouter(prefix="/api", tags=["quote"])


@quote_router.get("/quote")
def quote(action: str = "build_text", targets: int = 1, frame_interval: float = 0,
          model: str = "", complexity: str = ""):
    """What a job will cost the customer in credits, before they run it.

    Deliberately exposes credits only — our token cost and margin are not
    customer-facing. For a video build the caller may pass frame_interval
    (seconds between screenshots) and the price moves with it."""
    if action not in DEFAULT_ACTION_COSTS:
        return JSONResponse({"error": "unknown action"}, status_code=400)
    n = max(1, min(int(targets or 1), 8))
    cfg = ai_settings()
    chosen = resolve_model(model)
    out = {
        "action": action,
        "targets": n,
        "base_credits": int(action_costs().get(action, 0)),
        "per_extra_target": int(per_target_costs().get(action, 0)),
        "model": chosen,
        "models": [{"id": m, "default": m == active_model(),
                    **model_info(m), "supports_depth": supports_effort(m),
                    "credits": quote_credits(action, n,
                                             frames_for(float(frame_interval or cfg.get("frame_interval_sec") or 5))
                                             if action == "build_link" else None,
                                             m, complexity)}
                   for m in customer_models()],
        "complexity": resolve_complexity(complexity) if supports_effort(chosen)
                      else DEFAULT_COMPLEXITY,
        "supports_depth": supports_effort(chosen),
        "complexities": [{"id": k, "label": v["label"], "note": v["note"],
                          "default": k == DEFAULT_COMPLEXITY}
                         for k, v in COMPLEXITY_TIERS.items()],
    }
    if action == "build_link":
        iv = float(frame_interval or cfg.get("frame_interval_sec") or 5)
        frames = frames_for(iv)
        out.update({
            "frame_interval": iv,
            "frames": frames,
            "max_frames": int(cfg.get("max_frames") or 24),
            "default_interval": float(cfg.get("frame_interval_sec") or 5),
            "assumed_video_sec": assumed_video_sec(),
            "credits": quote_credits(action, n, frames, chosen, complexity),
            "estimate": True,   # the real frame count depends on the video's length
        })
    else:
        out["credits"] = quote_credits(action, n, None, chosen, complexity)
    return out


@admin_router.get("/payments")
def get_payments(request: Request):
    if not is_admin(request):
        return _deny()
    return payments()


@admin_router.post("/payments")
async def save_payments(request: Request):
    """Set which methods are offered and where crypto payments should be sent."""
    if not is_admin(request):
        return _deny()
    body = await request.json()
    cfg = {k: v for k, v in payments().items()
           if k not in ("stripe_live", "paypal_live")}
    for key in ("stripe_enabled", "paypal_enabled", "crypto_enabled"):
        if key in body:
            cfg[key] = bool(body[key])
    if "paypal_email" in body:
        cfg["paypal_email"] = str(body["paypal_email"] or "").strip()[:200]
    if "crypto_note" in body:
        cfg["crypto_note"] = str(body["crypto_note"] or "").strip()[:400]
    if "crypto_wallets" in body:
        wallets = []
        for w in body["crypto_wallets"] or []:
            addr = str(w.get("address") or "").strip()
            if not addr:
                continue            # an empty address would show customers nowhere to pay
            wallets.append({
                "chain": str(w.get("chain") or "").strip()[:40],
                "symbol": str(w.get("symbol") or "").strip()[:12].upper(),
                "address": addr[:120],
                "note": str(w.get("note") or "").strip()[:120],
            })
        cfg["crypto_wallets"] = wallets
    set_setting("payments", cfg)
    return {"ok": True, **payments()}


@quote_router.get("/payment-methods")
def payment_methods():
    """Checkout options for the customer — no keys, no secrets."""
    return {"methods": public_payment_methods()}


# --------------------------------------------------------------------------- #
# Site control — branding, copy, announcements, access policy
# --------------------------------------------------------------------------- #
DEFAULT_SITE = {
    "brand_name": "TRADEX",
    "tagline": "AI STRATEGY BUILDER",
    "hero_title": "Turn any trading idea into working code",
    "hero_body": "Describe a strategy or drop a video link. TradeX reconstructs it "
                 "and writes the Pine Script, MQL5 or NinjaScript for you.",
    "announcement": {"enabled": False, "text": "", "level": "info"},
    "maintenance": {"enabled": False,
                    "message": "TradeX is down for scheduled maintenance. Back shortly."},
    "signup_enabled": True,
    "signup_credits": 25,
    "support_email": "",
    "footer_note": "",
}


def site() -> dict[str, Any]:
    saved = get_setting("site") or {}
    cfg = {**DEFAULT_SITE, **saved}
    # Nested dicts must merge too, or a partial save wipes the other keys.
    for key in ("announcement", "maintenance"):
        cfg[key] = {**DEFAULT_SITE[key], **(saved.get(key) or {})}
    return cfg


def public_site() -> dict[str, Any]:
    """The subset safe to hand every visitor."""
    c = site()
    return {
        "brand_name": c["brand_name"], "tagline": c["tagline"],
        "hero_title": c["hero_title"], "hero_body": c["hero_body"],
        "announcement": c["announcement"], "maintenance": c["maintenance"],
        "signup_enabled": c["signup_enabled"], "support_email": c["support_email"],
        "footer_note": c["footer_note"],
    }


@admin_router.get("/site")
def get_site(request: Request):
    if not is_admin(request):
        return _deny()
    return site()


@admin_router.post("/site")
async def save_site(request: Request):
    """Edit branding, landing copy, the announcement bar, maintenance mode and
    signup policy. Maintenance never locks out admins — that would strand you
    outside your own dashboard."""
    if not is_admin(request):
        return _deny()
    b = await request.json()
    cfg = site()
    for key in ("brand_name", "tagline", "hero_title", "support_email", "footer_note"):
        if key in b:
            cfg[key] = str(b[key] or "").strip()[:200]
    if "hero_body" in b:
        cfg["hero_body"] = str(b["hero_body"] or "").strip()[:1200]
    if "signup_enabled" in b:
        cfg["signup_enabled"] = bool(b["signup_enabled"])
    if "signup_credits" in b:
        try:
            cfg["signup_credits"] = max(0, int(b["signup_credits"]))
        except (TypeError, ValueError):
            return JSONResponse({"error": "signup_credits must be a whole number"},
                                status_code=400)
    if "announcement" in b:
        a = b["announcement"] or {}
        cfg["announcement"] = {
            "enabled": bool(a.get("enabled")),
            "text": str(a.get("text") or "").strip()[:400],
            "level": a.get("level") if a.get("level") in ("info", "warn", "good") else "info",
        }
    if "maintenance" in b:
        m = b["maintenance"] or {}
        cfg["maintenance"] = {
            "enabled": bool(m.get("enabled")),
            "message": str(m.get("message") or "").strip()[:400] or DEFAULT_SITE["maintenance"]["message"],
        }
    set_setting("site", cfg)
    return {"ok": True, **cfg}


# --------------------------------------------------------------------------- #
# AI settings — the knobs that move both quality and cost
# --------------------------------------------------------------------------- #
DEFAULT_AI = {
    "effort": "high",          # low | medium | high | xhigh | max
    "frame_interval_sec": 5,   # how often a video is sampled
    "max_frames": 24,          # hard cap on vision calls per build
    "video_height": 720,       # download resolution ceiling (proxy bandwidth)
}


def ai_settings() -> dict[str, Any]:
    return {**DEFAULT_AI, **(get_setting("ai") or {})}


# How thoroughly the model works a strategy. Higher effort means more reasoning
# and longer code, which is more output tokens — so it costs more and is priced
# that way rather than given away.
COMPLEXITY_TIERS = {
    "quick":    {"effort": "low",    "out_multiplier": 0.6,
                 "label": "Quick", "note": "Fast and cheap. Simple rule-based ideas."},
    "standard": {"effort": "high",   "out_multiplier": 1.0,
                 "label": "Standard", "note": "The default. Suits most strategies."},
    "deep":     {"effort": "xhigh",  "out_multiplier": 1.7,
                 "label": "Deep", "note": "Multi-condition logic, sessions, risk rules."},
    "maximum":  {"effort": "max",    "out_multiplier": 2.6,
                 "label": "Maximum", "note": "Hardest problems. Slowest and priciest."},
}
DEFAULT_COMPLEXITY = "standard"


def resolve_complexity(name: str | None) -> str:
    return name if name in COMPLEXITY_TIERS else DEFAULT_COMPLEXITY


_ctx_effort: contextvars.ContextVar[str] = contextvars.ContextVar("tx_effort", default="")


def set_request_effort(effort: str) -> None:
    _ctx_effort.set(effort or "")


def request_effort() -> str:
    return _ctx_effort.get() or ai_settings().get("effort") or "high"


# Models a customer is allowed to pick, cheapest first. The admin curates this —
# exposing every model would let someone select one whose price we do not track.
# Cheapest first, so the dropdown reads as a ladder the customer climbs.
DEFAULT_CUSTOMER_MODELS = [
    "claude-haiku-4-5",
    "claude-sonnet-5",
    "claude-opus-5",
    "claude-fable-5",
]


def customer_models() -> list[str]:
    saved = get_setting("customer_models")
    models = [m for m in (saved or DEFAULT_CUSTOMER_MODELS) if m in model_prices()]
    return models or [active_model()]


def resolve_model(requested: str | None) -> str:
    """A customer may only choose from the curated list; anything else falls back
    to the admin default rather than erroring — a bad value should not lose a build."""
    if requested and requested in customer_models():
        return requested
    return active_model()


# The model the current request is building with, so the builder picks it up
# without threading an argument through every internal call.
_ctx_model: contextvars.ContextVar[str] = contextvars.ContextVar("tx_model", default="")


def set_request_model(model: str) -> None:
    _ctx_model.set(model or "")


def request_model() -> str:
    return _ctx_model.get() or active_model()


@admin_router.get("/ai")
def get_ai(request: Request):
    if not is_admin(request):
        return _deny()
    return {**ai_settings(), "model": active_model(),
            "model_choices": sorted(model_prices().keys()),
            "customer_models": customer_models(),
            "assumed_video_sec": assumed_video_sec()}


@admin_router.post("/ai")
async def save_ai(request: Request):
    """Model, reasoning effort and how hard we sample a video. Frame count is the
    single biggest driver of what a link build costs — 24 frames is roughly half
    the cost of 48 with little accuracy lost."""
    if not is_admin(request):
        return _deny()
    b = await request.json()
    cfg = ai_settings()
    if "effort" in b:
        if b["effort"] not in ("low", "medium", "high", "xhigh", "max"):
            return JSONResponse({"error": "effort must be low, medium, high, xhigh or max"},
                                status_code=400)
        cfg["effort"] = b["effort"]
    for key, lo, hi in (("frame_interval_sec", 1, 60), ("max_frames", 1, 96),
                        ("video_height", 240, 1080)):
        if key in b:
            try:
                cfg[key] = max(lo, min(hi, int(b[key])))
            except (TypeError, ValueError):
                return JSONResponse({"error": f"{key} must be a whole number"}, status_code=400)
    if "customer_models" in b:
        picks = [m for m in (b["customer_models"] or []) if m in model_prices()]
        set_setting("customer_models", picks or None)
    if "assumed_video_sec" in b:
        try:
            set_setting("assumed_video_sec", max(30, int(b["assumed_video_sec"])))
        except (TypeError, ValueError):
            return JSONResponse({"error": "assumed_video_sec must be a whole number"},
                                status_code=400)
    set_setting("ai", cfg)
    if "model" in b:
        m = str(b["model"] or "").strip()
        if m and m not in model_prices():
            return JSONResponse({"error": f"unknown model '{m}'"}, status_code=400)
        set_setting("model", m or None)
    return {"ok": True, **ai_settings(), "model": active_model()}


@admin_router.get("/netcheck")
def netcheck(request: Request, url: str = "https://www.youtube.com/watch?v=F3dCfO6ME7M",
             timeout_s: int = 30):
    """Where does this container's traffic actually go?

    Everything about video ingest depends on the answer and it cannot be seen
    from outside: whether the proxy is reachable from here, what egress IP each
    route presents, and what yt-dlp really reports. Secrets are never echoed —
    only whether they are set and the host they point at."""
    if not is_admin(request):
        return _deny()

    import subprocess
    import urllib.parse
    import urllib.request

    proxy = os.environ.get("YTDLP_PROXY", "").strip()
    out: dict[str, Any] = {
        "proxy_configured": bool(proxy),
        "cookies_configured": bool(os.environ.get("YTDLP_COOKIES")),
        "ytdlp_online_key": bool(os.environ.get("YTDLP_ONLINE_API_KEY")),
    }
    if proxy:
        p = urllib.parse.urlparse(proxy)
        out["proxy_host"] = f"{p.hostname}:{p.port}"      # host only, never the password
        out["proxy_has_auth"] = bool(p.username)

    def egress(via_proxy: bool):
        try:
            if via_proxy and proxy:
                op = urllib.request.build_opener(
                    urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
            else:
                op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with op.open("https://ipv4.icanhazip.com/", timeout=20) as r:
                return r.read().decode().strip()
        except Exception as e:
            return f"{e.__class__.__name__}: {e}"

    out["egress_direct"] = egress(False)
    out["egress_via_proxy"] = egress(True) if proxy else "no proxy set"
    # If these two match, the proxy is not carrying the traffic.
    out["proxy_in_use"] = (bool(proxy) and out["egress_via_proxy"] != out["egress_direct"]
                           and "." in str(out["egress_via_proxy"]))

    # The bundled yt-dlp ships curl_cffi and uses it for TLS impersonation, which
    # behaves differently through a proxy than plain urllib does. Rather than
    # guess which combination survives, run them and report which one works.
    #
    # The variants have to match the platform. The player_client flags only mean
    # anything to YouTube, so running five of them against an Instagram link
    # produced five identical failures and told us nothing. What matters off
    # YouTube is the route: ingest sends Instagram direct and YouTube through the
    # proxy, so that is what gets compared.
    from builder import YTDLP, _detect_platform, _proxy_for

    plat = _detect_platform(url)
    out["platform"] = plat
    route_proxy = _proxy_for(plat)
    out["ingest_route"] = ("proxy" if route_proxy else "direct") + f" (for {plat})"

    if plat == "youtube":
        variants = [
            ("current", ["--extractor-args", "youtube:player_client=android,ios,web"], proxy),
            ("mobile-only", ["--extractor-args", "youtube:player_client=android,ios"], proxy),
            ("android-only", ["--extractor-args", "youtube:player_client=android"], proxy),
            ("default-client", [], proxy),
            ("no-ipv4-force", ["--extractor-args", "youtube:player_client=android,ios"], proxy),
        ]
    else:
        # Cookies are the variable that has never been tested honestly here: the
        # last time Instagram cookies were tried, the bundled yt-dlp was months
        # stale and failed even from a clean residential IP, so the result said
        # nothing about the cookies. Written to a temp file per run, never logged.
        import tempfile

        from builder import _cookie_blob

        cookie_args: list[str] = []
        blob = _cookie_blob()
        if blob:
            cf = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False)
            cf.write(blob)
            cf.close()
            cookie_args = ["--cookies", cf.name]
        out["cookies_available"] = bool(cookie_args)

        variants = [
            ("as-ingest-runs-it", [], route_proxy),
            ("direct", [], ""),
            ("via-proxy", [], proxy),
            ("direct+cookies", cookie_args, ""),
            ("impersonate", ["--impersonate", "chrome"], ""),
            ("impersonate+cookies", ["--impersonate", "chrome"] + cookie_args, ""),
            ("impersonate+proxy+cookies", ["--impersonate", "chrome"] + cookie_args, proxy),
        ]

    results = {}
    try:
        for name, extra, use_proxy in variants:
            # Adjustable: a residential proxy is legitimately slow, and a 30s
            # cap cannot tell "blocked" apart from "needed longer".
            sock = max(5, min(int(timeout_s or 30), 180))
            args = [YTDLP, "--simulate", "--no-warnings", "--retries", "1",
                    "--socket-timeout", str(sock), "--print", "%(title)s"]
            if "no-ipv4-force" not in name:
                args.append("--force-ipv4")
            if use_proxy:
                args += ["--proxy", use_proxy]
            args += extra + [url]
            try:
                r = subprocess.run(args, capture_output=True, text=True,
                                   timeout=sock * 2 + 30)
                ok = r.returncode == 0 and bool((r.stdout or "").strip())
                results[name] = {
                    "ok": ok,
                    "title": (r.stdout or "").strip()[:80],
                    "err": "" if ok else (r.stderr or "").strip()[:400],
                }
            except Exception as e:
                results[name] = {"ok": False, "err": f"{e.__class__.__name__}: {e}"}
    except Exception as e:
        out["ytdlp_error"] = f"{e.__class__.__name__}: {e}"
    out["variants"] = results
    out["working_variants"] = [k for k, v in results.items() if v.get("ok")]
    return out


@admin_router.get("/backup")
def backup(request: Request):
    """Download a consistent snapshot of the database.

    Uses SQLite's own backup API rather than copying the file: a plain copy taken
    while a write is in flight produces a corrupt database that only reveals
    itself when you try to restore it."""
    if not is_admin(request):
        return _deny()

    import sqlite3
    import tempfile
    from fastapi.responses import FileResponse

    import db as db_mod

    tmp = tempfile.NamedTemporaryFile(prefix="tradex-backup-", suffix=".db", delete=False)
    tmp.close()
    try:
        with LOCK:
            dest = sqlite3.connect(tmp.name)
            try:
                db_mod.get_conn().backup(dest)
            finally:
                dest.close()
    except Exception as exc:
        return JSONResponse({"error": f"backup failed: {exc}"}, status_code=500)

    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    return FileResponse(tmp.name, media_type="application/octet-stream",
                        filename=f"tradex-backup-{stamp}.db")


@admin_router.post("/restore")
async def restore(request: Request):
    """Replace the database from an uploaded backup.

    Destructive, so it is checked before anything is swapped: the upload must be
    a real SQLite file containing the tables we expect. Restoring a truncated or
    unrelated file would destroy every account with no way back."""
    if not is_admin(request):
        return _deny()

    import shutil
    import sqlite3
    import tempfile

    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        return JSONResponse({"error": "attach the backup as 'file'"}, status_code=400)

    data = await upload.read()
    if len(data) < 512 or not data.startswith(b"SQLite format 3\x00"):
        return JSONResponse({"error": "that is not a SQLite database"}, status_code=400)

    tmp = tempfile.NamedTemporaryFile(prefix="tradex-restore-", suffix=".db", delete=False)
    tmp.write(data)
    tmp.close()

    required = {"users", "credits", "ledger"}
    try:
        probe = sqlite3.connect(tmp.name)
        names = {r[0] for r in probe.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        counts = {t: probe.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in sorted(required & names)}
        probe.close()
    except Exception as exc:
        os.unlink(tmp.name)
        return JSONResponse({"error": f"unreadable database: {exc}"}, status_code=400)

    missing = required - names
    if missing:
        os.unlink(tmp.name)
        return JSONResponse(
            {"error": f"backup is missing required tables: {', '.join(sorted(missing))}"},
            status_code=400)

    import db as db_mod

    with LOCK:
        try:
            db_mod.get_conn().close()
        except Exception:
            pass
        db_mod._conn = None                      # force a fresh connection after the swap
        # Keep the outgoing database — a restore from the wrong file is
        # recoverable only if the previous one still exists.
        try:
            shutil.copy2(db_mod.DB_PATH, str(db_mod.DB_PATH) + ".pre-restore")
        except Exception:
            pass
        for suffix in ("-wal", "-shm"):          # stale companions corrupt a swapped-in DB
            try:
                os.unlink(str(db_mod.DB_PATH) + suffix)
            except Exception:
                pass
        shutil.move(tmp.name, db_mod.DB_PATH)

    ensure_schema()
    return {"ok": True, "restored": counts,
            "note": "The previous database was kept alongside it as .pre-restore."}
