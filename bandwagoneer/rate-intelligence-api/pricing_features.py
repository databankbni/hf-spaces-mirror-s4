"""Shared feature construction for car-shipping price model."""

from __future__ import annotations

import math
import re
from datetime import datetime
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from pricing_regions import is_rural_urbanicity, region_for_state
from zip_latlon import lookup_us_zip_state, load_zipcodes_dict

# Year-month epoch for the index feature (so values are small ints, not 24K)
_YM_EPOCH = (2018, 1)

CATEGORICAL_FEATURES = [
    "type_clean",
    "origin_urbanicity",
    "destination_urbanicity",
    "origin_state",
    "dest_state",
    "origin_zip2",
    "dest_zip2",
    "origin_region",
    "dest_region",
]
NUMERIC_FEATURES = [
    "total_miles",
    "haversine_miles",
    "abs_dlat",
    "abs_dlon",
    "max_gross_weight",
    "fuel_cost",
    "vehicle_year",
    "month",
    "year_month_idx",
    "n_cars",
    "days_to_book",
    "is_rural_origin",
    "is_rural_dest",
]
ALL_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET_COL = "adj_price"
TARGET_PPM_COL = "adj_ppm"
LOG_TARGET = "log_adj_price"
LOG_TARGET_PPM = "log_adj_ppm"

# Actuals-first sample weights (posted excluded from training labels)
STATUS_WEIGHT_ACTUAL = 1.0
STATUS_WEIGHT_ESTIMATE = 0.3
STATUS_WEIGHT_POSTED = 0.0

# Recency half-life in days for sample weight modifier
RECENCY_HALF_LIFE_DAYS = 90.0


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    if any(v is None or (isinstance(v, float) and math.isnan(v)) for v in (lat1, lon1, lat2, lon2)):
        return float("nan")
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return r * 2 * math.asin(min(1.0, math.sqrt(a)))


def parse_n_additional(v: Any) -> int:
    if pd.isna(v):
        return 0
    s = str(v).strip()
    if not s:
        return 0
    m = re.search(r"-?\d+", s)
    return max(int(m.group(0)), 0) if m else 0


def normalize_status(status: Any) -> str:
    if pd.isna(status):
        return "unknown"
    s = str(status).strip().lower()
    if "actual" in s or "dispatch" in s:
        return "actual"
    if "estimate" in s:
        return "estimate"
    if "posted" in s or "available" in s or "loadboard" in s:
        return "posted"
    return "unknown"


def status_weight(status: Any) -> float:
    norm = normalize_status(status)
    if norm == "actual":
        return STATUS_WEIGHT_ACTUAL
    if norm == "estimate":
        return STATUS_WEIGHT_ESTIMATE
    return STATUS_WEIGHT_POSTED


def recency_weight(move_date: Any, reference_date: Optional[datetime] = None) -> float:
    """Exponential decay: weight 1.0 at reference_date, half at RECENCY_HALF_LIFE_DAYS ago."""
    if reference_date is None:
        reference_date = datetime.utcnow()
    if move_date is None or (isinstance(move_date, float) and math.isnan(move_date)):
        return 0.5
    if not isinstance(move_date, datetime):
        move_date = pd.to_datetime(move_date, errors="coerce")
    if pd.isna(move_date):
        return 0.5
    if hasattr(move_date, "to_pydatetime"):
        move_date = move_date.to_pydatetime()
    delta_days = max((reference_date - move_date).total_seconds() / 86400.0, 0.0)
    return float(0.5 ** (delta_days / RECENCY_HALF_LIFE_DAYS))


def compute_days_to_book(posted: Any, available: Any) -> float:
    """Days between posted/dispatch and available/delivery (NaN if unavailable)."""
    p = pd.to_datetime(posted, errors="coerce")
    a = pd.to_datetime(available, errors="coerce")
    if pd.isna(p) or pd.isna(a):
        return float("nan")
    return float((a - p).total_seconds() / 86400.0)


def _year_month_idx(year: int, month: int) -> int:
    if year is None or month is None or (isinstance(year, float) and math.isnan(year)):
        return -1
    return int((year - _YM_EPOCH[0]) * 12 + (month - _YM_EPOCH[1]))


def _zip5(z: Any) -> str:
    if pd.isna(z):
        return ""
    digits = "".join(ch for ch in str(z) if ch.isdigit())
    return digits[-5:].zfill(5) if digits else ""


def build_training_frame(
    df: pd.DataFrame,
    *,
    target: str = "price",
    reference_date: Optional[datetime] = None,
    include_posted: bool = False,
) -> pd.DataFrame:
    """Return features + target + sample weight, filtered to trainable rows.

    target: 'price' -> log(adj_price), 'ppm' -> log(adj_ppm)
    include_posted: if False (default), drop posted rows from training set.
    """
    out = pd.DataFrame(index=df.index.copy())
    zip_cache = load_zipcodes_dict()

    out["adj_price"] = pd.to_numeric(df.get("adj_price"), errors="coerce")
    out["adj_price"] = out["adj_price"].where(out["adj_price"] > 0, np.nan)
    out["adj_ppm"] = pd.to_numeric(df.get("adj_ppm"), errors="coerce")
    out["adj_ppm"] = out["adj_ppm"].where(out["adj_ppm"] > 0, np.nan)

    out["total_miles"] = pd.to_numeric(df.get("Total miles"), errors="coerce")
    out["max_gross_weight"] = pd.to_numeric(df.get("max_gross_weight"), errors="coerce")
    out["fuel_cost"] = pd.to_numeric(df.get("fuel_cost"), errors="coerce")
    out["vehicle_year"] = pd.to_numeric(df.get("Vehicle year"), errors="coerce")

    o_lat = pd.to_numeric(df.get("origin_lat"), errors="coerce")
    o_lon = pd.to_numeric(df.get("origin_lon"), errors="coerce")
    d_lat = pd.to_numeric(df.get("dest_lat"), errors="coerce")
    d_lon = pd.to_numeric(df.get("dest_lon"), errors="coerce")
    out["abs_dlat"] = (d_lat - o_lat).abs()
    out["abs_dlon"] = (d_lon - o_lon).abs()
    hav = []
    for a, b, c, d in zip(o_lat.tolist(), o_lon.tolist(), d_lat.tolist(), d_lon.tolist()):
        try:
            hav.append(haversine_miles(float(a), float(b), float(c), float(d)))
        except (TypeError, ValueError):
            hav.append(np.nan)
    out["haversine_miles"] = hav

    n_add = df.get("N additional")
    out["n_cars"] = (n_add.map(parse_n_additional) + 1) if n_add is not None else 1

    avail = pd.to_datetime(df.get("Available / Delivery date"), errors="coerce")
    posted = pd.to_datetime(df.get("Posted / Dispatch date"), errors="coerce")
    move = avail.fillna(posted)
    out["_move_date"] = move
    out["month"] = move.dt.month
    out["year_month_idx"] = move.apply(lambda d: _year_month_idx(d.year, d.month) if pd.notna(d) else -1)

    out["days_to_book"] = [
        compute_days_to_book(p, a) for p, a in zip(posted.tolist(), avail.tolist())
    ]

    o_zip = df.get("Origin ZIP").map(_zip5) if "Origin ZIP" in df.columns else pd.Series([""] * len(df), index=df.index)
    d_zip = df.get("Dest ZIP").map(_zip5) if "Dest ZIP" in df.columns else pd.Series([""] * len(df), index=df.index)
    out["origin_state"] = o_zip.map(lambda z: lookup_us_zip_state(z, zip_cache) or "unknown")
    out["dest_state"] = d_zip.map(lambda z: lookup_us_zip_state(z, zip_cache) or "unknown")
    out["origin_zip2"] = o_zip.map(lambda z: z[:2] if z else "unknown")
    out["dest_zip2"] = d_zip.map(lambda z: z[:2] if z else "unknown")
    out["origin_region"] = out["origin_state"].map(region_for_state)
    out["dest_region"] = out["dest_state"].map(region_for_state)

    for c in ["type_clean", "origin_urbanicity", "destination_urbanicity"]:
        s = df.get(c)
        if s is None:
            out[c] = "unknown"
        else:
            v = s.astype("string").str.strip().str.lower().fillna("unknown")
            v = v.where(v != "", "unknown")
            out[c] = v

    out["is_rural_origin"] = out["origin_urbanicity"].map(
        lambda u: 1.0 if is_rural_urbanicity(u) else 0.0
    )
    out["is_rural_dest"] = out["destination_urbanicity"].map(
        lambda u: 1.0 if is_rural_urbanicity(u) else 0.0
    )

    for c in CATEGORICAL_FEATURES:
        out[c] = out[c].astype("string").fillna("unknown").astype("category")

    status_col = df.get("Status") if "Status" in df.columns else None
    out["_status_norm"] = status_col.map(normalize_status) if status_col is not None else "unknown"
    out["status_weight"] = status_col.map(status_weight) if status_col is not None else STATUS_WEIGHT_POSTED
    out["recency_weight"] = move.map(lambda d: recency_weight(d, reference_date))
    out["sample_weight"] = (out["status_weight"] * out["recency_weight"]).clip(lower=0.01, upper=1.0)

    out[LOG_TARGET] = np.log(out["adj_price"])
    out[LOG_TARGET_PPM] = np.log(out["adj_ppm"])

    log_col = LOG_TARGET_PPM if target == "ppm" else LOG_TARGET
    keep = (
        out["adj_price"].between(50, 50000)
        & out["adj_ppm"].between(0.05, 50.0)
        & out["total_miles"].fillna(-1).gt(0)
        & out[log_col].notna()
        & out["haversine_miles"].notna()
        & out["n_cars"].eq(1)
        & out["sample_weight"].gt(0)
    )
    mk = df.get("Vehicle make")
    md = df.get("Vehicle model")
    if mk is not None or md is not None:
        mk_s = (mk if mk is not None else pd.Series("", index=df.index)).astype("string").str.lower()
        md_s = (md if md is not None else pd.Series("", index=df.index)).astype("string").str.lower()
        blocked = mk_s.str.contains("inop|enclosed", na=False) | md_s.str.contains("inop|enclosed", na=False)
        keep &= ~blocked.reindex(out.index, fill_value=False)
    if not include_posted:
        keep &= out["_status_norm"] != "posted"

    out = out.loc[keep].copy()
    out["sample_weight"] = out["sample_weight"].fillna(0.01).clip(lower=0.01, upper=1.0)
    return out


def build_inference_row(
    *,
    origin_zip: str,
    dest_zip: str,
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    total_miles: float,
    type_clean: str,
    max_gross_weight: Optional[float],
    fuel_cost: Optional[float],
    vehicle_year: Optional[int],
    move_date: Optional[datetime] = None,
    origin_urbanicity: Optional[str] = None,
    destination_urbanicity: Optional[str] = None,
) -> pd.DataFrame:
    if move_date is None:
        move_date = datetime.utcnow()
    o_zip = _zip5(origin_zip)
    d_zip = _zip5(dest_zip)
    o_state = lookup_us_zip_state(o_zip) or "unknown"
    d_state = lookup_us_zip_state(d_zip) or "unknown"
    o_urb = (str(origin_urbanicity) if origin_urbanicity not in (None, "", "nan") else "unknown").strip().lower() or "unknown"
    d_urb = (str(destination_urbanicity) if destination_urbanicity not in (None, "", "nan") else "unknown").strip().lower() or "unknown"
    feat: Dict[str, Any] = {
        "total_miles": float(total_miles),
        "haversine_miles": haversine_miles(origin_lat, origin_lon, dest_lat, dest_lon),
        "abs_dlat": abs(dest_lat - origin_lat),
        "abs_dlon": abs(dest_lon - origin_lon),
        "max_gross_weight": float(max_gross_weight) if max_gross_weight is not None else np.nan,
        "fuel_cost": float(fuel_cost) if fuel_cost is not None else np.nan,
        "vehicle_year": float(vehicle_year) if vehicle_year is not None else np.nan,
        "month": move_date.month,
        "year_month_idx": _year_month_idx(move_date.year, move_date.month),
        "n_cars": 1.0,
        "days_to_book": np.nan,
        "is_rural_origin": 1.0 if is_rural_urbanicity(o_urb) else 0.0,
        "is_rural_dest": 1.0 if is_rural_urbanicity(d_urb) else 0.0,
        "type_clean": (type_clean or "unknown").strip().lower() or "unknown",
        "origin_urbanicity": o_urb,
        "destination_urbanicity": d_urb,
        "origin_state": o_state,
        "dest_state": d_state,
        "origin_zip2": o_zip[:2] if o_zip else "unknown",
        "dest_zip2": d_zip[:2] if d_zip else "unknown",
        "origin_region": region_for_state(o_state),
        "dest_region": region_for_state(d_state),
    }
    df = pd.DataFrame([feat])
    for c in CATEGORICAL_FEATURES:
        df[c] = df[c].astype("category")
    return df[ALL_FEATURES]
