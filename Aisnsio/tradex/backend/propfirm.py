"""Look up a prop firm's payout rules and turn them into tracker settings.

The customer types a firm name or pastes their rules page; the model reads the
live page and returns the numbers the consistency tracker needs.

Accuracy caveat drives the whole design: prop firms change these rules often and
the difference between a 40% and 50% consistency limit decides whether someone
gets paid. So this searches the web rather than answering from training data,
returns the sources it used and a confidence level, and never applies anything
silently — the customer confirms each value before it touches their dashboard.
"""

from __future__ import annotations

import json
import os
from typing import Any

from fastapi import APIRouter, Body, Request
from fastapi.responses import JSONResponse

RULES_TOOL = {
    "name": "emit_payout_rules",
    "description": "Return the prop firm's payout and consistency rules.",
    "input_schema": {
        "type": "object",
        "properties": {
            "firm": {"type": "string", "description": "Firm name as it brands itself"},
            "plan": {"type": "string",
                     "description": "Account/plan this applies to, e.g. '50K Evaluation'"},
            "start_balance": {"type": "number", "description": "Starting account balance in USD"},
            "consistency_pct": {
                "type": "number",
                "description": "Max share of total profit one day may be, as a percent "
                               "(50 means the best day must stay under 50%). Use 100 if "
                               "the firm has no consistency rule."},
            "min_balance_payout": {
                "type": "number",
                "description": "Account balance required before a payout can be requested, USD"},
            "min_qualifying_day": {
                "type": "number",
                "description": "Profit a day needs to count as a qualifying/active day, USD"},
            "trading_days_required": {"type": "integer",
                                      "description": "Minimum trading days before payout"},
            "qualifying_days_required": {
                "type": "integer",
                "description": "Minimum days meeting min_qualifying_day"},
            "first_payout_cap": {"type": "number",
                                 "description": "Cap on the first payout in USD, 0 if none"},
            "confidence": {"type": "number",
                           "description": "0-1, how well the sources actually stated these"},
            "sources": {"type": "array", "items": {"type": "string"},
                        "description": "URLs actually used"},
            "notes": {"type": "array", "items": {"type": "string"},
                      "description": "Caveats, and any figure that had to be assumed"},
            "unverified": {"type": "array", "items": {"type": "string"},
                           "description": "Field names the sources did not state"},
        },
        "required": ["firm", "start_balance", "consistency_pct", "min_balance_payout",
                     "min_qualifying_day", "trading_days_required",
                     "qualifying_days_required", "confidence", "sources", "notes",
                     "unverified"],
    },
}

SYSTEM = (
    "You research proprietary trading firm payout rules.\n"
    "Search the web and read the firm's own documentation before answering. These "
    "rules change frequently, so a figure recalled from memory is worse than useless "
    "— a trader who follows a stale consistency limit loses their payout.\n"
    "Rules:\n"
    "- Prefer the firm's own site, FAQ or rulebook over blogs and affiliate pages.\n"
    "- If the firm publishes several account sizes, use the one the user names; "
    "otherwise use the most common evaluation account and say so in notes.\n"
    "- Never invent a number. Anything the sources do not state goes in "
    "\"unverified\" with a conventional default used in its place, flagged in notes.\n"
    "- consistency_pct is 100 when the firm has no consistency rule at all.\n"
    "- Set confidence honestly: high only when the firm's own page stated the figures.\n"
    "- Return the answer by calling emit_payout_rules. No prose outside the tool call."
)

propfirm_router = APIRouter(prefix="/api/propfirm", tags=["propfirm"])

COST_CREDITS = 2


@propfirm_router.post("/rules")
async def lookup_rules(request: Request, payload: dict = Body(default={})):
    """Research a firm's rules and return them as tracker settings."""
    query = (payload.get("query") or "").strip()
    if not query:
        return JSONResponse({"error": "Enter a prop firm name or a link to its rules."},
                            status_code=400)
    if len(query) > 400:
        return JSONResponse({"error": "That is too long — a firm name or one URL."},
                            status_code=400)

    from auth import current_identity

    uid = current_identity(request)
    if uid in ("guest", ""):
        return JSONResponse({"error": "Log in to look up firm rules."}, status_code=401)

    if not os.environ.get("ANTHROPIC_API_KEY"):
        return JSONResponse(
            {"error": "Rule lookup is unavailable — the server has no AI key configured."},
            status_code=503)

    import builder as bd

    # Bill only on success, and never charge twice for a lookup that fails.
    try:
        import credits as credits_mod
        from admin import set_context

        set_context("propfirm_rules", uid)
        if not bd._local_mode():
            bal = credits_mod.get_balance(uid)
            if bal < COST_CREDITS:
                return JSONResponse({"error": "not enough credits", "needed": COST_CREDITS,
                                     "balance": bal}, status_code=402)
    except Exception:
        pass

    user_msg = (
        f"Find the current payout and consistency rules for: {query}\n\n"
        "Search for the firm's own rules or FAQ page, read it, then call "
        "emit_payout_rules with what it actually says."
    )

    try:
        client = bd._get_client()
        resp = client.messages.create(
            model=bd._model(),
            max_tokens=8000,
            system=SYSTEM,
            tools=[
                {"type": "web_search_20260209", "name": "web_search", "max_uses": 6},
                {"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 6},
                RULES_TOOL,
            ],
            messages=[{"role": "user", "content": user_msg}],
        )
    except Exception as exc:
        msg = str(exc)
        if "web_search" in msg or "web_fetch" in msg:
            # Some deployments do not expose the server tools; answering from
            # memory would be the dangerous path, so say so instead.
            return JSONResponse(
                {"error": "Web search is not available on this API plan, and firm rules "
                          "change too often to answer without it. Enter the rules manually."},
                status_code=503)
        return JSONResponse({"error": f"Lookup failed: {msg[:200]}"}, status_code=502)

    data = None
    for block in resp.content or []:
        if getattr(block, "type", "") == "tool_use" and block.name == RULES_TOOL["name"]:
            data = block.input
            break
    if not isinstance(data, dict):
        return JSONResponse(
            {"error": "Could not find published rules for that firm. Check the name, "
                      "paste a direct link to its payout rules, or enter them manually."},
            status_code=404)

    try:
        import credits as credits_mod

        if not bd._local_mode():
            credits_mod.charge(uid, COST_CREDITS)
    except Exception:
        pass

    def f(key, default=0.0):
        try:
            return float(data.get(key, default))
        except (TypeError, ValueError):
            return default

    # Map to exactly the fields the tracker holds, so the client applies values
    # rather than interpreting a free-form answer.
    settings = {
        "start": f("start_balance", 50000),
        "thr": max(1.0, min(f("consistency_pct", 50), 100.0)),
        "minbal": f("min_balance_payout", 0) or (f("start_balance", 50000) * 1.05),
        "daymin": f("min_qualifying_day", 0),
        "tdays": int(f("trading_days_required", 0)) or 1,
        "pdays": int(f("qualifying_days_required", 0)) or 1,
    }
    return {
        "ok": True,
        "firm": data.get("firm") or query,
        "plan": data.get("plan") or "",
        "settings": settings,
        "first_payout_cap": f("first_payout_cap", 0),
        "confidence": max(0.0, min(f("confidence", 0), 1.0)),
        "sources": [str(s)[:300] for s in (data.get("sources") or [])][:8],
        "notes": [str(n)[:300] for n in (data.get("notes") or [])][:8],
        "unverified": [str(n)[:60] for n in (data.get("unverified") or [])][:8],
        "charged": COST_CREDITS,
    }
