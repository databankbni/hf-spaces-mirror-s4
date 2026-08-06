"""
Weighted comparable-pricing model (distance + vehicle type + gross weight).

Use with enriched `pricing_dataset` columns:
- origin_lat, origin_lon, dest_lat, dest_lon
- type_clean
- max_gross_weight (Safercar MAX_GROSS_WEIGHT, lbs)
- adj_price (or PPM) as target

Method (deterministic, no chat decisions)
------------------------------------------
1) Retrieve candidate historical rows (optionally top-K by rough filter).
2) For each candidate i, compute:
   - d_o = great-circle distance (miles) user origin -> row origin
   - d_d = great-circle distance user dest   -> row dest
   - d_lane = w_o * d_o + w_d * d_d  (default w_o = w_d = 0.5)
   - w_dist = exp(-d_lane / h_lane)  (h_lane ~ 100–300 mi typical)
   - w_type = 1.0 if type_clean matches user; else use a fixed table, e.g. same class 0.6, else 0.2
   - w_weight = exp(-|max_gross_weight_user - max_gross_weight_i| / h_w) if both present;
     if either weight missing, use 1.0 (no penalty).
   - w_i = w_dist * w_type * w_weight (optional: × RUCA match, recency, etc.)
3) Predict:
   - weighted median of historical adj_price (or mix of p25/p50/p75) with weights w_i.

Hyperparameters h_lane, h_w, and w_o/w_d are fixed constants in code or config, not LLM-tuned in-session.
"""

from __future__ import annotations

import math
from typing import Any, List, Optional, Tuple

# Earth radius in miles
_R_MI = 3958.8


def haversine_miles(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
) -> float:
    """Great-circle distance in miles."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    c = 2 * math.asin(min(1.0, math.sqrt(a)))
    return _R_MI * c


def lane_distance_miles(
    u_o_lat: float,
    u_o_lon: float,
    u_d_lat: float,
    u_d_lon: float,
    r_o_lat: float,
    r_o_lon: float,
    r_d_lat: float,
    r_d_lon: float,
    w_o: float = 0.5,
    w_d: float = 0.5,
) -> float:
    d_o = haversine_miles(u_o_lat, u_o_lon, r_o_lat, r_o_lon)
    d_d = haversine_miles(u_d_lat, u_d_lon, r_d_lat, r_d_lon)
    return w_o * d_o + w_d * d_d


def kernel_distance(d_lane: float, h_lane: float) -> float:
    return math.exp(-d_lane / h_lane) if h_lane > 0 else 0.0


def type_match_weight(user_type: str, row_type: str, same: float = 1.0, near: float = 0.6, diff: float = 0.2) -> float:
    a = (user_type or "").strip().lower()
    b = (row_type or "").strip().lower()
    if not a or not b:
        return near
    if a == b:
        return same
    # simple family adjacency: truck vs pickup treated as "near" if you expand this table
    near_pairs = {("suv", "pickup"), ("van", "minivan")}
    if a > b:
        a, b = b, a
    if (a, b) in near_pairs or (b, a) in near_pairs:
        return near
    return diff


def weight_similarity(
    w_user: Any,
    w_row: Any,
    h_w: float = 500.0,
) -> float:
    """
    Similarity in gross weight (lbs). Missing on either side -> 1.0 (neutral).
    """
    try:
        u = float(w_user) if w_user is not None and not (isinstance(w_user, float) and math.isnan(w_user)) else None
    except (TypeError, ValueError):
        u = None
    try:
        r = float(w_row) if w_row is not None and not (isinstance(w_row, float) and math.isnan(w_row)) else None
    except (TypeError, ValueError):
        r = None
    if u is None or r is None:
        return 1.0
    if h_w <= 0:
        return 1.0
    return math.exp(-abs(u - r) / h_w)


def row_weight(
    d_lane: float,
    h_lane: float,
    user_type: str,
    row_type: str,
    w_user: Any,
    w_row: Any,
    h_w: float = 500.0,
) -> float:
    return (
        kernel_distance(d_lane, h_lane)
        * type_match_weight(user_type, row_type)
        * weight_similarity(w_user, w_row, h_w)
    )


def weighted_median(values: List[float], weights: List[float]) -> float:
    """Deterministic weighted median."""
    pairs = sorted(zip(values, weights), key=lambda p: p[0])
    vals = [p[0] for p in pairs]
    wts = [max(0.0, p[1]) for p in pairs]
    s = sum(wts)
    if s <= 0 or not vals:
        return float("nan")
    wts = [w / s for w in wts]
    acc = 0.0
    for v, w in zip(vals, wts):
        acc += w
        if acc >= 0.5:
            return v
    return vals[-1]
