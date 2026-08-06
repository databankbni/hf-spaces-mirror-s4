"""
Pricing model v2 — stacked ensemble with tiered fallback and lane intelligence.

Tier 1: Lane actuals (>=5 moves) + ML overlay
Tier 2: ML model + pricing index
Tier 3: CarHauler247 API with regional bias correction
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
import requests

from haul_pricing_model import driving_miles_with_source
from lane_intelligence import LaneIntelligence
from market_index import lookup_index_level
from pricing_features import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    build_inference_row,
)
from pricing_regions import CH_ORIGIN_BIAS_MULTIPLIER, distance_band, region_for_state
from vehicle_specs_lookup import VehicleSpecsLookup
from zip_latlon import lookup_us_zip_latlon, lookup_us_zip_state
from paths import (
    CH_CORRECTION,
    PRICE_FLOOR,
    PRICE_MODEL,
    PRICING_INDEX,
    RUCA,
    SAFERCAR,
    VPIC_SPECS,
)

DEFAULT_MODEL_PATH = PRICE_MODEL
DEFAULT_INDEX_PATH = PRICING_INDEX
DEFAULT_SAFERCAR_PATH = SAFERCAR
DEFAULT_VPIC_SPECS_PATH = VPIC_SPECS
CH_CORRECTION_PATH = CH_CORRECTION
CH_API_URL = "https://carhauler247.com/api/public/v1/quote"

CH_VEHICLE_MAP = {
    "sedan": "sedan",
    "suv": "suv",
    "pickup": "pickup",
    "truck": "truck",
    "van": "van",
    "minivan": "minivan",
    "other": "sedan",
}


def _to_codes(df: pd.DataFrame, cat_levels: Dict[str, list]) -> pd.DataFrame:
    out = df.copy()
    for c in CATEGORICAL_FEATURES:
        out[c] = pd.Categorical(out[c], categories=cat_levels[c]).codes.astype(np.int32)
    for c in NUMERIC_FEATURES:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out.fillna(-1.0)


def _zip5(z: Any) -> str:
    s = "".join(ch for ch in str(z) if ch.isdigit())
    return s[-5:].zfill(5) if s else ""


def _ruca_lookup(ruca_csv_path: Path) -> Dict[str, str]:
    if not ruca_csv_path.exists():
        return {}
    ruca = pd.read_csv(ruca_csv_path)
    if not {"ZIPCode", "PrimaryRUCA"}.issubset(ruca.columns):
        return {}
    out: Dict[str, str] = {}
    for _, row in ruca.iterrows():
        z = _zip5(row["ZIPCode"])
        v = row["PrimaryRUCA"]
        if not z or pd.isna(v):
            continue
        try:
            fv = float(v)
            out[z] = str(int(fv)) if fv == int(fv) else str(fv)
        except (TypeError, ValueError):
            continue
    return out


def fetch_carhauler_quote(
    origin_zip: str,
    dest_zip: str,
    vehicle_type: str = "sedan",
    *,
    timeout: float = 8.0,
) -> Optional[Dict[str, Any]]:
    vt = CH_VEHICLE_MAP.get((vehicle_type or "sedan").lower(), "sedan")
    params = {
        "fromZip": int(_zip5(origin_zip)),
        "toZip": int(_zip5(dest_zip)),
        "vehicleType": vt,
        "isOperational": "true",
    }
    try:
        resp = requests.get(CH_API_URL, params=params, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success"):
            return None
        return data.get("quote")
    except (requests.RequestException, ValueError, KeyError):
        return None


class PriceModelV2:
    def __init__(
        self,
        model_path: Path | str = DEFAULT_MODEL_PATH,
        ruca_path: Path | str | None = None,
        index_path: Path | str = DEFAULT_INDEX_PATH,
        safercar_path: Path | str = DEFAULT_SAFERCAR_PATH,
        vpic_specs_path: Path | str = DEFAULT_VPIC_SPECS_PATH,
        intelligence: LaneIntelligence | None = None,
        vehicle_specs: VehicleSpecsLookup | None = None,
    ):
        self.model_path = Path(model_path)
        self.ruca_path = Path(ruca_path) if ruca_path else RUCA
        self.index_path = Path(index_path)
        self.safercar_path = Path(safercar_path)
        self.vpic_specs_path = Path(vpic_specs_path)
        self._bundle: Optional[Dict[str, Any]] = None
        self._ruca_map: Dict[str, str] = {}
        self._pricing_index: Dict[str, Any] = {}
        self._ch_correction: Optional[Dict[str, Any]] = None
        self._floor_model = None
        self._intel = intelligence or LaneIntelligence()
        self._vehicle_specs = vehicle_specs or VehicleSpecsLookup(
            safercar_path=self.safercar_path,
            vpic_csv_path=self.vpic_specs_path,
        )

    def load(self) -> None:
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Trained model not found at {self.model_path}. "
                "Run `python3 train_pricing_model.py` first."
            )
        self._bundle = joblib.load(self.model_path)
        self._ruca_map = _ruca_lookup(self.ruca_path)
        if self.index_path.exists():
            with open(self.index_path) as f:
                self._pricing_index = json.load(f)
        else:
            self._pricing_index = {"cells": {}, "global_median_delta": 1.0}
        self._intel.load()
        self._vehicle_specs.load()
        self._ch_correction = None
        if CH_CORRECTION_PATH.exists():
            try:
                self._ch_correction = joblib.load(CH_CORRECTION_PATH)
            except Exception:
                self._ch_correction = None
        self._floor_model = None
        if PRICE_FLOOR.exists():
            try:
                self._floor_model = joblib.load(PRICE_FLOOR)
            except Exception:
                self._floor_model = None
        elif self._bundle.get("floor_model") is not None:
            self._floor_model = self._bundle.get("floor_model")

    @property
    def metadata(self) -> Dict[str, Any]:
        if self._bundle is None:
            self.load()
        assert self._bundle is not None
        return dict(self._bundle.get("metadata", {}))

    def _resolve_zips(self, oz: str, dz: str) -> Tuple[float, float, float, float]:
        a = lookup_us_zip_latlon(_zip5(oz))
        b = lookup_us_zip_latlon(_zip5(dz))
        if None in a or None in b:
            raise ValueError("Could not resolve one or both ZIPs to lat/lon (zip_latlon cache).")
        return float(a[0]), float(a[1]), float(b[0]), float(b[1])

    def _predict_ml(
        self,
        feat: pd.DataFrame,
        miles: float,
    ) -> Tuple[float, float, float]:
        assert self._bundle is not None
        b = self._bundle
        cat_levels = b["category_levels"]
        target_mode = b.get("target_mode") or b.get("metadata", {}).get("target_mode", "price")

        log_hgb = float(b["hgb"].predict(feat)[0])
        feat_codes = _to_codes(feat, cat_levels)
        log_rf = float(b["rf"].predict(feat_codes)[0])
        log_et = float(b["et"].predict(feat_codes)[0])
        wts = b["stack_weights"]
        log_stack = wts[0] * log_hgb + wts[1] * log_rf + wts[2] * log_et
        log_cal = float(b["isotonic"].predict([log_stack])[0])

        if target_mode == "ppm":
            med = float(np.exp(log_cal) * miles)
            lo = float(np.exp(b["low"].predict(feat)[0]) * miles)
            hi = float(np.exp(b["high"].predict(feat)[0]) * miles)
        else:
            med = float(np.exp(log_cal))
            lo = float(np.exp(b["low"].predict(feat)[0]))
            hi = float(np.exp(b["high"].predict(feat)[0]))

        lo, hi = (min(lo, med), max(hi, med))
        return med, lo, hi

    def _predict_floor(
        self,
        miles: float,
        origin_region: str,
        dest_region: str,
        type_clean: str,
    ) -> float:
        if self._floor_model is None:
            return max(150.0, miles * 0.35)
        feat = pd.DataFrame(
            [{
                "total_miles": float(miles),
                "origin_region": origin_region,
                "dest_region": dest_region,
                "type_clean": (type_clean or "other").lower(),
            }]
        )
        for c in ["origin_region", "dest_region", "type_clean"]:
            feat[c] = feat[c].astype("category")
        try:
            return float(self._floor_model.predict(feat)[0])
        except Exception:
            return max(150.0, miles * 0.35)

    def _apply_market_index(
        self,
        base_price: float,
        origin_region: str,
        dest_region: str,
        miles: float,
        type_clean: str,
        move_date: Optional[datetime] = None,
    ) -> Tuple[float, float, str]:
        level, key = lookup_index_level(
            move_date or datetime.utcnow(),
            origin_region,
            dest_region,
            miles,
            type_clean,
        )
        return base_price * level, level, key

    def _ch_correction_mult(
        self,
        o_region: str,
        d_region: str,
        miles: float,
        type_clean: str,
    ) -> float:
        """Return multiplier for raw CarHauler price; falls back to regional lookup."""
        if self._ch_correction is None:
            return CH_ORIGIN_BIAS_MULTIPLIER.get(o_region, 1.10)
        try:
            bundle = self._ch_correction
            enc = bundle["encoder"]
            model = bundle["model"]
            cat_cols = bundle["cat_cols"]
            vbucket = {
                "sedan": "sedan",
                "suv": "suv",
                "pickup": "pickup",
                "van": "van",
                "minivan": "van",
            }.get((type_clean or "").lower(), "other")
            row_cat = [[distance_band(miles, simple=False), o_region, d_region, vbucket]]
            X_cat = enc.transform(row_cat)
            X = np.hstack([X_cat, [[miles]]])
            return float(np.clip(model.predict(X)[0], 0.5, 3.0))
        except Exception:
            return CH_ORIGIN_BIAS_MULTIPLIER.get(o_region, 1.10)

    def quote_lite(
        self,
        *,
        origin_zip: str,
        dest_zip: str,
        type_clean: str,
        n_cars: int = 1,
    ) -> Dict[str, Any]:
        """Fast price-only quote: haversine distance, no intel/vehicle specs/CarHauler."""
        if self._bundle is None:
            self.load()
        assert self._bundle is not None

        oz, dz = _zip5(origin_zip), _zip5(dest_zip)
        o_lat, o_lon, d_lat, d_lon = self._resolve_zips(oz, dz)

        from math import asin, cos, radians, sin, sqrt

        R = 3958.8
        dlat = radians(d_lat - o_lat)
        dlon = radians(d_lon - o_lon)
        a = sin(dlat / 2) ** 2 + cos(radians(o_lat)) * cos(radians(d_lat)) * sin(dlon / 2) ** 2
        hav_miles = R * 2 * asin(sqrt(max(0.0, a)))
        miles = hav_miles * 1.22

        u_o = self._ruca_map.get(oz) or "unknown"
        u_d = self._ruca_map.get(dz) or "unknown"
        o_state = lookup_us_zip_state(oz) or ""
        d_state = lookup_us_zip_state(dz) or ""
        o_region = region_for_state(o_state)
        d_region = region_for_state(d_state)

        feat = build_inference_row(
            origin_zip=oz,
            dest_zip=dz,
            origin_lat=o_lat,
            origin_lon=o_lon,
            dest_lat=d_lat,
            dest_lon=d_lon,
            total_miles=miles,
            type_clean=type_clean,
            max_gross_weight=None,
            fuel_cost=None,
            vehicle_year=None,
            move_date=None,
            origin_urbanicity=u_o,
            destination_urbanicity=u_d,
        )
        med, lo, hi = self._predict_ml(feat, miles)
        med, index_mult, _ = self._apply_market_index(med, o_region, d_region, miles, type_clean)
        floor_price = self._predict_floor(miles, o_region, d_region, type_clean)
        floor_clamped = med < floor_price
        med = max(med, floor_price)
        lo = max(lo * index_mult, floor_price)
        hi *= index_mult
        ppm = med / miles if miles > 0 else float("nan")

        return {
            "estimated_price_usd": round(med, 2),
            "low_price_usd": round(lo, 2),
            "high_price_usd": round(hi, 2),
            "haversine_miles": round(hav_miles, 1),
            "road_miles_est": round(miles, 1),
            "price_per_mile_usd": round(ppm, 3),
            "inference_tier": "tier2_ml",
            "origin_zip": oz,
            "dest_zip": dz,
        }

    def quote(
        self,
        *,
        origin_zip: str,
        dest_zip: str,
        type_clean: str,
        max_gross_weight: Optional[float] = None,
        vehicle_make: Optional[str] = None,
        vehicle_model: Optional[str] = None,
        vehicle_year: Optional[int] = None,
        fuel_cost_quote: Optional[float] = None,
        move_date: Optional[datetime] = None,
        use_carhauler_fallback: bool = True,
    ) -> Dict[str, Any]:
        if self._bundle is None:
            self.load()
        assert self._bundle is not None

        o_lat, o_lon, d_lat, d_lon = self._resolve_zips(origin_zip, dest_zip)
        miles, miles_source = driving_miles_with_source(o_lat, o_lon, d_lat, d_lon)

        u_o = self._ruca_map.get(_zip5(origin_zip)) or "unknown"
        u_d = self._ruca_map.get(_zip5(dest_zip)) or "unknown"
        o_state = lookup_us_zip_state(_zip5(origin_zip)) or ""
        d_state = lookup_us_zip_state(_zip5(dest_zip)) or ""
        o_region = region_for_state(o_state)
        d_region = region_for_state(d_state)

        feat = build_inference_row(
            origin_zip=origin_zip,
            dest_zip=dest_zip,
            origin_lat=o_lat,
            origin_lon=o_lon,
            dest_lat=d_lat,
            dest_lon=d_lon,
            total_miles=miles,
            type_clean=type_clean,
            max_gross_weight=max_gross_weight,
            fuel_cost=fuel_cost_quote,
            vehicle_year=vehicle_year,
            move_date=move_date,
            origin_urbanicity=u_o,
            destination_urbanicity=u_d,
        )

        med, lo, hi = self._predict_ml(feat, miles)
        med, index_mult, index_key = self._apply_market_index(
            med, o_region, d_region, miles, type_clean, move_date
        )
        floor_price = self._predict_floor(miles, o_region, d_region, type_clean)
        lo = max(lo * index_mult, floor_price)
        hi *= index_mult

        intel = self._intel.analyze(
            origin_zip=origin_zip,
            dest_zip=dest_zip,
            type_clean=type_clean,
            quote_price=med,
            origin_urbanicity=u_o,
            dest_urbanicity=u_d,
            miles=miles,
            price_index_mult=index_mult,
        )

        n_actuals = intel["n_actual_moves"]
        tier = "tier2_ml"
        tier_label = "Model estimate"
        source = "ml_model"

        if n_actuals >= 5:
            tier = "tier1_actuals"
            tier_label = "Lane-backed (actual moves)"
            hist_med = intel["histogram_all"].get("median")
            if hist_med and np.isfinite(hist_med):
                # histogram median is already index-adjusted inside analyze()
                med = float(hist_med)
                spread = max(med * 0.15, 75.0)
                lo, hi = med - spread, med + spread
            source = "lane_actuals"
        elif n_actuals == 0 and use_carhauler_fallback:
            ch = fetch_carhauler_quote(origin_zip, dest_zip, type_clean)
            if ch and ch.get("price"):
                ch_raw = float(ch["price"])
                correction = self._ch_correction_mult(o_region, d_region, miles, type_clean)
                ch_corrected = ch_raw * correction
                ml_price = med

                divergence = abs(ch_corrected - ml_price) / max(ch_corrected, ml_price, 1.0)
                if divergence < 0.35:
                    med = 0.5 * ml_price + 0.5 * ch_corrected
                    tier = "tier3_carhauler"
                else:
                    med = max(ml_price, ch_corrected)
                    tier = "tier3_carhauler_divergent"

                tier_label = "External estimate — less reliable"
                source = "carhauler247"
                spread = max(med * 0.12, 60.0)
                lo, hi = med - spread, med + spread
                intel["carhauler_raw_price"] = ch_raw
                intel["carhauler_correction_mult"] = correction
                if tier == "tier3_carhauler_divergent":
                    intel["carhauler_ml_divergence"] = round(divergence * 100, 1)

        floor_clamped = med < floor_price
        med = max(med, floor_price)
        if miles_source == "haversine_fallback":
            spread_extra = 0.10
            band = max(med * spread_extra, 25.0)
            lo = max(lo - band, floor_price)
            hi = hi + band

        ppm = med / miles if miles > 0 else float("nan")

        vehicle_specs: Optional[Dict[str, Any]] = None
        if vehicle_make and vehicle_model:
            raw_specs = self._vehicle_specs.lookup(vehicle_make, vehicle_model)
            if raw_specs:
                vehicle_specs = {
                    k: raw_specs.get(k)
                    for k in (
                        "gvwr_lbs",
                        "curb_weight_lbs",
                        "weight_percentile_in_type",
                        "weight_class_label",
                        "gvwr_class",
                        "wheelbase_in",
                        "source_note",
                    )
                }

        return {
            "estimated_price_usd": round(med, 2),
            "low_price_usd": round(lo, 2),
            "high_price_usd": round(hi, 2),
            "street_miles_osrm": round(miles, 1),
            "miles_source": miles_source,
            "price_per_mile_usd": round(ppm, 3),
            "origin_lat": o_lat,
            "origin_lon": o_lon,
            "dest_lat": d_lat,
            "dest_lon": d_lon,
            "user_origin_ruca": u_o,
            "user_dest_ruca": u_d,
            "origin_region": o_region,
            "dest_region": d_region,
            "pricing_index_multiplier": round(index_mult, 4),
            "market_index_cell": index_key,
            "floor_price_usd": round(floor_price, 2),
            "floor_clamped": bool(floor_clamped),
            "inference_tier": tier,
            "inference_tier_label": tier_label,
            "price_source": source,
            "intelligence": intel,
            "vehicle_specs": vehicle_specs,
        }
