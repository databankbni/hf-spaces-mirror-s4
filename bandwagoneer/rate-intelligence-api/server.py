#!/usr/bin/env python3
"""
FastAPI serving wrapper for PriceModelV2 — production API (port 7860).

CRM calls POST /api/quote with X-API-Key. GET /health for load-balancer checks.
Master key manages child keys via /admin/* routes.
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api_auth import AuthContext, get_key_store, require_master_auth, require_quote_auth
from pricing_model_v2 import PriceModelV2

# transport_type codes observed in CRM leads — 2 = enclosed (confirm with CRM team)
ENCLOSED_TRANSPORT_TYPES = {2}
OSRM_HOST_NOTE = (
    "Oracle uses major-roads OSRM; HF backup uses public full-street OSRM. "
    "Short urban hauls (<50 mi) may differ in mileage and price between hosts."
)

app = FastAPI(title="Rate Intelligence API", version="2.0", docs_url=None, redoc_url=None, openapi_url=None)
_model: Optional[PriceModelV2] = None
_model_ready: bool = False
_model_error: str = ""


@app.on_event("startup")
def _startup() -> None:
    global _model_ready, _model_error
    try:
        get_model()
        _model_ready = True
    except Exception as exc:
        _model_error = str(exc)


class QuoteRequest(BaseModel):
    origin_zip: str = Field(..., min_length=5, max_length=10)
    dest_zip: str = Field(..., min_length=5, max_length=10)
    type_clean: str = "sedan"
    vehicle_make: Optional[str] = None
    vehicle_model: Optional[str] = None
    vehicle_year: Optional[int] = None
    vehicle_inop: bool = False
    transport_type: Optional[int] = None
    fuel_cost_quote: Optional[float] = None
    move_date: Optional[str] = None


class CreateKeyRequest(BaseModel):
    label: str = Field(..., min_length=1, max_length=120)


def get_model() -> PriceModelV2:
    global _model
    if _model is None:
        _model = PriceModelV2()
        _model.load()
    return _model


def _unsupported_transport(body: QuoteRequest) -> bool:
    if body.vehicle_inop:
        return True
    if body.transport_type is not None and body.transport_type in ENCLOSED_TRANSPORT_TYPES:
        return True
    mk = (body.vehicle_make or "").lower()
    md = (body.vehicle_model or "").lower()
    blocked = any(x in mk or x in md for x in ("inop", "enclosed", "non-op", "non op"))
    return blocked


@app.get("/health")
def health() -> dict[str, Any]:
    if not _model_ready:
        return {"status": "error", "model_error": _model_error or "model not loaded yet"}
    osrm = os.environ.get("OSRM_URL", "public_fallback")
    host = (
        "oracle"
        if any(x in osrm for x in ("127.0.0.1", "localhost", "172.17.0.1", "osrm-server"))
        else "hf_backup"
    )
    return {
        "status": "ok",
        "host_role": host,
        "osrm_mode": "local_major_roads" if host == "oracle" else "public_full_streets",
        "osrm_divergence_note": OSRM_HOST_NOTE,
    }


@app.post("/api/quote")
def api_quote(
    body: QuoteRequest,
    auth: AuthContext = Depends(require_quote_auth),
) -> dict[str, Any]:
    if _unsupported_transport(body):
        raise HTTPException(
            status_code=422,
            detail={
                "error": "unsupported_transport",
                "message": "Inoperable and enclosed transports are not supported by this model.",
            },
        )

    move_dt: Optional[datetime] = None
    if body.move_date:
        try:
            move_dt = datetime.fromisoformat(body.move_date.replace("Z", "+00:00"))
        except ValueError:
            move_dt = None

    try:
        model = get_model()
        result = model.quote(
            origin_zip=body.origin_zip,
            dest_zip=body.dest_zip,
            type_clean=body.type_clean,
            vehicle_make=body.vehicle_make,
            vehicle_model=body.vehicle_model,
            vehicle_year=body.vehicle_year,
            fuel_cost_quote=body.fuel_cost_quote,
            move_date=move_dt,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    result["inference_tier"] = result.get("tier", "ml")
    get_key_store().increment_quote_count(auth)

    if auth.role == "child":
        price = result.get("estimated_price_usd")
        if price is None:
            raise HTTPException(status_code=500, detail="Price estimate unavailable")
        return {"estimated_price_usd": price}

    return result


@app.post("/admin/keys")
def admin_create_key(
    body: CreateKeyRequest,
    _auth: AuthContext = Depends(require_master_auth),
) -> dict[str, Any]:
    return get_key_store().create_child_key(body.label)


@app.get("/admin/keys")
def admin_list_keys(
    _auth: AuthContext = Depends(require_master_auth),
) -> dict[str, Any]:
    return {"keys": get_key_store().list_keys(include_revoked=False)}


@app.delete("/admin/keys/{key_id}")
def admin_revoke_key(
    key_id: str,
    _auth: AuthContext = Depends(require_master_auth),
) -> dict[str, Any]:
    return get_key_store().revoke_key(key_id)


@app.get("/admin/usage")
def admin_usage(
    _auth: AuthContext = Depends(require_master_auth),
) -> dict[str, Any]:
    return get_key_store().usage_summary()


@app.get("/docs", include_in_schema=False)
def swagger_docs(_auth: AuthContext = Depends(require_master_auth)):
    return get_swagger_ui_html(openapi_url="/openapi.json", title="Rate Intelligence API")


@app.get("/redoc", include_in_schema=False)
def redoc_docs(_auth: AuthContext = Depends(require_master_auth)):
    return get_redoc_html(openapi_url="/openapi.json", title="Rate Intelligence API")


@app.get("/openapi.json", include_in_schema=False)
def openapi_schema(_auth: AuthContext = Depends(require_master_auth)):
    return JSONResponse(app.openapi())


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "rate-intelligence-api", "docs": "/docs", "health": "/health"}
