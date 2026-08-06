"""
Haul weighted-comparable pricing — concise criteria
====================================================
- Status: actual (1.0) > estimate (0.55) > posted (0.28); unknown → posted.
- Geography: haversine lane score = 0.5·d(user O, row O) + 0.5·d(user D, row D); w_geo = exp(-d / 180 mi).
- Trip miles: OSRM driving miles user O→D; w_miles = exp(-|row Total miles − trip| / 120 mi).
- type_clean: exact / near / other (see type_match_weight in weighted_pricing_model).
- max_gross_weight: exp(-|Δ|/500) if user provides weight; else neutral 1.0.
- RUCA: both origin+dest codes match row → 1.0; one → 0.88; neither → 0.75 (if user RUCA known from ZIP).
- vehicle make/model (optional): 0.5 + 0.5·ratio vs row vehicle_*_std; blank → 1.0.
- fuel_cost (optional): exp(-|row fuel − quote fuel|/0.35); else 1.0.
- Target: weighted median of adj_price (else Price / (1 + N additional)).

ZIPs only resolve user lat/lon + user RUCA; comps use lat/lon + urbanicity from data.
"""

from __future__ import annotations

import math
import os
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd
import requests

from paths import LANE_MILES_CACHE
from weighted_pricing_model import haversine_miles, type_match_weight, weight_similarity, weighted_median
from zip_latlon import lookup_us_zip_latlon

STATUS_WEIGHT = {"actual": 1.0, "estimate": 0.55, "posted": 0.28}
H_LANE_MI = 180.0
H_MILES_MI = 120.0
H_WT_LB = 500.0
H_FUEL = 0.35
LANE_ORIG_FRAC = 0.5

DEFAULT_OSRM_URL = (
    "https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=false"
)
OSRM_URL = os.environ.get("OSRM_URL", DEFAULT_OSRM_URL)

# Haversine × road factor by distance band (emergency fallback only)
HAVERSINE_FACTORS = (
    (50, 1.25),
    (100, 1.23),
    (300, 1.20),
    (600, 1.20),
    (1000, 1.19),
    (float("inf"), 1.17),
)


def haversine_road_factor(hav_miles: float) -> float:
    for limit, factor in HAVERSINE_FACTORS:
        if hav_miles < limit:
            return factor
    return 1.17


def _cache_key(lat1: float, lon1: float, lat2: float, lon2: float) -> str:
    return f"{lat1:.4f},{lon1:.4f}|{lat2:.4f},{lon2:.4f}"


def _load_lane_cache() -> pd.DataFrame:
    if LANE_MILES_CACHE.exists():
        return pd.read_parquet(LANE_MILES_CACHE)
    return pd.DataFrame(columns=["cache_key", "miles", "source"])


def _write_lane_cache(key: str, miles: float, source: str) -> None:
    try:
        cache = _load_lane_cache()
        row = pd.DataFrame([{"cache_key": key, "miles": miles, "source": source}])
        cache = pd.concat([cache, row], ignore_index=True)
        cache = cache.drop_duplicates(subset=["cache_key"], keep="last")
        LANE_MILES_CACHE.parent.mkdir(parents=True, exist_ok=True)
        cache.to_parquet(LANE_MILES_CACHE, index=False)
    except OSError:
        pass  # cache is optional; never block inference


def _osrm_call(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    url = OSRM_URL.format(lat1=lat1, lon1=lon1, lat2=lat2, lon2=lon2)
    with requests.Session() as s:
        s.trust_env = False
        r = s.get(url, timeout=25)
    r.raise_for_status()
    data = r.json()
    if data.get("code") != "Ok" or not data.get("routes"):
        raise ValueError("OSRM could not route between these points.")
    return float(data["routes"][0]["distance"] / 1609.34)


def driving_miles_with_source(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    *,
    allow_haversine_fallback: bool = True,
) -> Tuple[float, str]:
    """
    Return (miles, source) where source is osrm | cache | haversine_fallback.
    """
    key = _cache_key(lat1, lon1, lat2, lon2)
    cache = _load_lane_cache()
    if not cache.empty:
        hit = cache[cache["cache_key"] == key]
        if not hit.empty:
            return float(hit.iloc[-1]["miles"]), str(hit.iloc[-1].get("source", "cache"))

    try:
        miles = _osrm_call(lat1, lon1, lat2, lon2)
        _write_lane_cache(key, miles, "osrm")
        return miles, "osrm"
    except (requests.RequestException, ValueError, KeyError):
        if not allow_haversine_fallback:
            raise
        hav = haversine_miles(lat1, lon1, lat2, lon2)
        miles = hav * haversine_road_factor(hav)
        _write_lane_cache(key, miles, "haversine_fallback")
        return miles, "haversine_fallback"


def driving_miles_osrm(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return road miles only (uses cache + optional haversine fallback)."""
    miles, _ = driving_miles_with_source(lat1, lon1, lat2, lon2, allow_haversine_fallback=True)
    return miles


def haversine_vec(lat0: float, lon0: float, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    r = 3958.8
    p0 = math.radians(lat0)
    l0 = math.radians(lon0)
    p = np.radians(lat)
    l = np.radians(lon)
    dphi = p - p0
    dl = l - l0
    a = np.sin(dphi / 2) ** 2 + np.cos(p0) * np.cos(p) * np.sin(dl / 2) ** 2
    c = 2 * np.arctan2(np.sqrt(np.clip(a, 0, 1)), np.sqrt(np.clip(1 - a, 1e-12, 1)))
    return r * c


REQUIRED_HISTORY_COLS = [
    "Total miles",
    "type_clean",
    "max_gross_weight",
    "origin_urbanicity",
    "destination_urbanicity",
    "origin_lat",
    "origin_lon",
    "dest_lat",
    "dest_lon",
    "fuel_cost",
    "vehicle_make_std",
    "vehicle_model_std",
    "Status",
]


def _zip5(z: Any) -> str:
    s = "".join(ch for ch in str(z) if ch.isdigit())
    return s[-5:].zfill(5) if s else ""


def _norm_status(s: Any) -> str:
    if pd.isna(s):
        return "posted"
    t = str(s).strip().lower()
    if "actual" in t or "dispatch" in t:
        return "actual"
    if "estimate" in t:
        return "estimate"
    if "posted" in t or "available" in t or "loadboard" in t:
        return "posted"
    return "posted"


def status_weight(status: Any) -> float:
    return STATUS_WEIGHT.get(_norm_status(status), STATUS_WEIGHT["posted"])


def parse_n_additional(v: Any) -> int:
    if pd.isna(v):
        return 0
    s = str(v).strip()
    if not s:
        return 0
    m = re.search(r"-?\d+", s)
    return max(int(m.group(0)), 0) if m else 0


def target_price_row(row: pd.Series) -> float:
    if "adj_price" in row.index and pd.notna(row.get("adj_price")):
        return float(row["adj_price"])
    cars = 1 + parse_n_additional(row.get("N additional"))
    p = float(pd.to_numeric(row.get("Price"), errors="coerce") or 0)
    return p / cars if cars > 0 else float("nan")


def vehicle_text_weight(
    user_make: str,
    user_model: str,
    row_make: Any,
    row_model: Any,
) -> float:
    um = (user_make or "").strip().upper()
    umd = (user_model or "").strip().upper()
    if not um and not umd:
        return 1.0
    u = re.sub(r"\s+", " ", f"{um} {umd}").strip()
    rm = str(row_make or "").strip().upper()
    rmd = str(row_model or "").strip().upper()
    r = re.sub(r"\s+", " ", f"{rm} {rmd}").strip()
    if not r:
        return 0.7
    return 0.5 + 0.5 * SequenceMatcher(None, u, r).ratio()


class HaulPricingModel:
    def __init__(self, pricing_path: Path | str, ruca_path: Optional[Path | str] = None):
        self.path = Path(pricing_path)
        self.ruca_path = Path(ruca_path) if ruca_path else Path(__file__).resolve().parent / "RUCA-codes-2020-zipcode.csv"
        self.df: Optional[pd.DataFrame] = None
        self._ruca_map: Dict[str, str] = {}

    def load(self) -> None:
        self.df = pd.read_excel(self.path)
        miss = [c for c in REQUIRED_HISTORY_COLS if c not in self.df.columns]
        if miss:
            raise ValueError(f"pricing_dataset missing columns: {miss}")
        self.df = self.df.copy()
        for c in ["origin_lat", "origin_lon", "dest_lat", "dest_lon", "max_gross_weight", "fuel_cost", "Total miles"]:
            self.df[c] = pd.to_numeric(self.df[c], errors="coerce")
        self.df["_y"] = self.df.apply(target_price_row, axis=1)
        self.df = self.df[np.isfinite(self.df["_y"])].reset_index(drop=True)

        self._ruca_map = {}
        if self.ruca_path.exists():
            ruca = pd.read_csv(self.ruca_path)
            if {"ZIPCode", "PrimaryRUCA"}.issubset(ruca.columns):
                for _, row in ruca.iterrows():
                    z = _zip5(row["ZIPCode"])
                    if not z:
                        continue
                    v = row["PrimaryRUCA"]
                    if pd.notna(v):
                        try:
                            fv = float(v)
                            self._ruca_map[z] = str(int(fv)) if fv == int(fv) else str(fv)
                        except (TypeError, ValueError):
                            pass

    def resolve_zips_to_latlon(self, origin_zip: str, dest_zip: str) -> Tuple[float, float, float, float]:
        o1, o2 = lookup_us_zip_latlon(_zip5(origin_zip))
        d1, d2 = lookup_us_zip_latlon(_zip5(dest_zip))
        if None in (o1, o2, d1, d2):
            raise ValueError("Could not resolve one or both ZIPs to lat/lon (build zip_latlon cache first).")
        return float(o1), float(o2), float(d1), float(d2)

    def quote(
        self,
        *,
        origin_zip: str,
        dest_zip: str,
        type_clean: str,
        max_gross_weight: Optional[float] = None,
        vehicle_make: str = "",
        vehicle_model: str = "",
        fuel_cost_quote: Optional[float] = None,
    ) -> Dict[str, Any]:
        if self.df is None or len(self.df) == 0:
            self.load()

        assert self.df is not None
        o_lat, o_lon, d_lat, d_lon = self.resolve_zips_to_latlon(origin_zip, dest_zip)
        trip_miles = driving_miles_osrm(o_lat, o_lon, d_lat, d_lon)

        u_o_ruca = self._ruca_map.get(_zip5(origin_zip), "")
        u_d_ruca = self._ruca_map.get(_zip5(dest_zip), "")

        tc = (type_clean or "").strip().lower()
        n = len(self.df)

        o_lat_c = self.df["origin_lat"].to_numpy(dtype=float)
        o_lon_c = self.df["origin_lon"].to_numpy(dtype=float)
        d_lat_c = self.df["dest_lat"].to_numpy(dtype=float)
        d_lon_c = self.df["dest_lon"].to_numpy(dtype=float)
        valid = np.isfinite(o_lat_c) & np.isfinite(o_lon_c) & np.isfinite(d_lat_c) & np.isfinite(d_lon_c)
        if not valid.any():
            raise ValueError("No historical rows with valid coordinates.")

        d_o = haversine_vec(o_lat, o_lon, o_lat_c, o_lon_c)
        d_dd = haversine_vec(d_lat, d_lon, d_lat_c, d_lon_c)
        d_lane = np.where(valid, LANE_ORIG_FRAC * d_o + (1 - LANE_ORIG_FRAC) * d_dd, np.nan)
        w_geo = np.exp(-np.nan_to_num(d_lane, nan=1e9) / H_LANE_MI)

        tm = self.df["Total miles"].to_numpy(dtype=float)
        w_miles = np.exp(-np.abs(tm - trip_miles) / H_MILES_MI)

        w_type = np.array([type_match_weight(tc, str(x)) for x in self.df["type_clean"]])

        w_wt = np.ones(n)
        if max_gross_weight is not None and math.isfinite(float(max_gross_weight)):
            uwt = float(max_gross_weight)
            mg = self.df["max_gross_weight"].to_numpy(dtype=float)
            for i in range(n):
                w_wt[i] = weight_similarity(uwt, mg[i], H_WT_LB)

        w_stat = np.array([status_weight(s) for s in self.df["Status"]])

        ro = self.df["origin_urbanicity"].astype(str).str.strip().to_numpy()
        rd = self.df["destination_urbanicity"].astype(str).str.strip().to_numpy()
        if u_o_ruca and u_d_ruca:
            mo = ro == u_o_ruca
            md = rd == u_d_ruca
            w_ruca = np.where(mo & md, 1.0, np.where(mo | md, 0.88, 0.75))
        else:
            w_ruca = np.ones(n)

        w_txt = np.array(
            [
                vehicle_text_weight(vehicle_make, vehicle_model, self.df.iloc[i]["vehicle_make_std"], self.df.iloc[i]["vehicle_model_std"])
                for i in range(n)
            ]
        )

        fc_row = self.df["fuel_cost"].to_numpy(dtype=float)
        w_fuel = np.ones(n)
        if fuel_cost_quote is not None and math.isfinite(float(fuel_cost_quote)):
            fq = float(fuel_cost_quote)
            for i in range(n):
                if np.isfinite(fc_row[i]):
                    w_fuel[i] = math.exp(-abs(fc_row[i] - fq) / H_FUEL)

        w = w_geo * w_miles * w_type * w_wt * w_stat * w_ruca * w_txt * w_fuel
        w = np.where(valid, w, 0.0)
        y = self.df["_y"].to_numpy(dtype=float)

        mask = (w > 1e-12) & np.isfinite(y)
        vals = y[mask].tolist()
        wts = w[mask].tolist()
        if not vals:
            raise ValueError("No comps with positive weight.")

        pred = weighted_median(vals, wts)
        miles = round(float(trip_miles), 1)
        ppm = float(pred) / miles if miles > 0 else float("nan")
        return {
            "estimated_price_usd": round(float(pred), 2),
            "street_miles_osrm": miles,
            "price_per_mile_usd": round(ppm, 3),
            "trip_driving_miles_osrm": miles,
            "origin_lat": o_lat,
            "origin_lon": o_lon,
            "dest_lat": d_lat,
            "dest_lon": d_lon,
            "user_origin_ruca": u_o_ruca or None,
            "user_dest_ruca": u_d_ruca or None,
            "n_rows_positive_weight": int(mask.sum()),
        }
