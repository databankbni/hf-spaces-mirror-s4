"""Lane-level market intelligence for broker-facing rate output."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from pricing_features import normalize_status
from pricing_regions import distance_band, is_rural_urbanicity, region_for_state
from zip_latlon import load_zipcodes_dict, lookup_us_zip_state

from paths import (
    CLEAN_ACTUALS,
    DATA_DIR,
    MARKET_INDEX,
    POSTED_LIQUIDITY,
    PRICING_MASTER,
    PROJECT_ROOT,
    ZIP_METRO_EXTENDED,
    ZIP_TO_METRO,
)

BASE = Path(__file__).resolve().parent


def _find_data(*candidates: Path) -> Path:
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


ROOT = PROJECT_ROOT
DEFAULT_ACTUALS = _find_data(CLEAN_ACTUALS)
DEFAULT_POSTED = _find_data(POSTED_LIQUIDITY)
DEFAULT_ZIP_METRO = _find_data(ZIP_METRO_EXTENDED, ZIP_TO_METRO)
DEFAULT_MARKET_INDEX = _find_data(MARKET_INDEX)
DEFAULT_MASTER = _find_data(PRICING_MASTER, DATA_DIR / "pricing_dataset.xlsx")

HISTOGRAM_BINS = 12
CONFIDENCE_HIGH = 20
CONFIDENCE_MEDIUM = 5


def _zip5(z: Any) -> str:
    if z is None or (isinstance(z, float) and np.isnan(z)):
        return ""
    digits = "".join(ch for ch in str(z) if ch.isdigit())
    return digits[-5:].zfill(5) if digits else ""


def _price_values(frame: pd.DataFrame, column: str) -> np.ndarray:
    """Extract a float price array; safe when frame is empty or column missing."""
    if frame.empty or column not in frame.columns:
        return np.array([], dtype=float)
    return pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float, na_value=np.nan)


class LaneIntelligence:
    def __init__(
        self,
        actuals_path: Path | str = DEFAULT_ACTUALS,
        posted_path: Path | str = DEFAULT_POSTED,
        zip_metro_path: Path | str = DEFAULT_ZIP_METRO,
        market_index_path: Path | str = DEFAULT_MARKET_INDEX,
        master_path: Path | str | None = DEFAULT_MASTER,
    ):
        self.actuals_path = Path(actuals_path)
        self.posted_path = Path(posted_path)
        self.zip_metro_path = Path(zip_metro_path)
        self.market_index_path = Path(market_index_path)
        self.master_path = Path(master_path) if master_path else None
        self._actuals: Optional[pd.DataFrame] = None
        self._posted: Optional[pd.DataFrame] = None
        self._zip_metro: Optional[pd.DataFrame] = None
        self._market_index: Optional[pd.DataFrame] = None
        self._zip_metro_dict: Dict[str, int] = {}
        self._actuals_by_pair: Dict[tuple, pd.DataFrame] = {}
        self._posted_by_pair: Dict[tuple, int] = {}

    def load(self) -> None:
        if self.actuals_path.exists():
            self._actuals = pd.read_parquet(self.actuals_path)
        elif self.master_path and self.master_path.exists():
            df = pd.read_excel(self.master_path)
            df = df[df["Status"].map(normalize_status) == "actual"].copy()
            df["per_car_price"] = pd.to_numeric(df.get("adj_price", df.get("Price")), errors="coerce")
            df["per_car_ppm"] = pd.to_numeric(df.get("adj_ppm", df.get("PPM")), errors="coerce")
            df["total_miles"] = pd.to_numeric(df.get("Total miles"), errors="coerce")
            df["origin_zip"] = df.get("Origin ZIP").map(_zip5)
            df["dest_zip"] = df.get("Dest ZIP").map(_zip5)
            df["Vehicle type"] = df.get("Vehicle type")
            self._actuals = df
        else:
            self._actuals = pd.DataFrame()

        if self.posted_path.exists():
            self._posted = pd.read_parquet(self.posted_path)
        else:
            self._posted = pd.DataFrame()

        if self.zip_metro_path.exists():
            zm = pd.read_csv(self.zip_metro_path, dtype={"zip": str})
            zm["zip"] = zm["zip"].map(_zip5)
            self._zip_metro = zm
        else:
            self._zip_metro = pd.DataFrame(columns=["zip", "metro_id"])

        if self.market_index_path.exists():
            self._market_index = pd.read_csv(self.market_index_path)
        else:
            self._market_index = pd.DataFrame()

        # O(1) dict for ZIP -> metro_id
        zm = self._zip_metro if self._zip_metro is not None else pd.DataFrame()
        self._zip_metro_dict = {
            row["zip"]: int(row["metro_id"])
            for _, row in zm.iterrows()
            if pd.notna(row.get("metro_id"))
        }

        # Pre-compute metro columns in actuals and posted once at load
        if not self._actuals.empty and "origin_metro" not in self._actuals.columns:
            self._actuals = self._actuals.copy()
            self._actuals["origin_metro"] = self._actuals["origin_zip"].map(self._zip_metro_dict)
            self._actuals["dest_metro"] = self._actuals["dest_zip"].map(self._zip_metro_dict)

        if not self._posted.empty and "origin_metro" not in self._posted.columns:
            self._posted = self._posted.copy()
            self._posted["origin_metro"] = self._posted["origin_zip"].map(self._zip_metro_dict)
            self._posted["dest_metro"] = self._posted["dest_zip"].map(self._zip_metro_dict)

        # Pre-build groupby dicts for O(1) lane lookups
        self._actuals_by_pair = {}
        if not self._actuals.empty:
            for k, grp in self._actuals.groupby(["origin_metro", "dest_metro"]):
                om, dm = k
                if pd.notna(om) and pd.notna(dm):
                    self._actuals_by_pair[(int(om), int(dm))] = grp.reset_index(drop=True)

        self._posted_by_pair = {}
        if not self._posted.empty:
            for k, grp in self._posted.groupby(["origin_metro", "dest_metro"]):
                om, dm = k
                if pd.notna(om) and pd.notna(dm):
                    self._posted_by_pair[(int(om), int(dm))] = len(grp)

        # Pre-compute origin/dest region and distance_band on actuals for expand path
        if not self._actuals.empty and (
            "origin_region" not in self._actuals.columns
            or "dest_region" not in self._actuals.columns
            or "distance_band" not in self._actuals.columns
        ):
            zip_data = load_zipcodes_dict()
            if "origin_region" not in self._actuals.columns:
                self._actuals["origin_region"] = self._actuals["origin_zip"].map(
                    lambda z: region_for_state(lookup_us_zip_state(z, zip_data=zip_data) or "")
                )
            if "dest_region" not in self._actuals.columns:
                self._actuals["dest_region"] = self._actuals["dest_zip"].map(
                    lambda z: region_for_state(lookup_us_zip_state(z, zip_data=zip_data) or "")
                )
            if "distance_band" not in self._actuals.columns:
                self._actuals["distance_band"] = self._actuals["total_miles"].map(
                    lambda m: distance_band(float(m) if pd.notna(m) else 0, simple=True)
                )

    def _metro_id(self, zip_code: str) -> Optional[int]:
        return self._zip_metro_dict.get(_zip5(zip_code))

    def _type_bucket(self, vehicle_type: str) -> str:
        t = (vehicle_type or "").strip().lower()
        if "suv" in t or "sport utility" in t:
            return "suv"
        if "sedan" in t or "coupe" in t:
            return "sedan"
        return "other"

    def _lane_actuals(
        self,
        origin_zip: str,
        dest_zip: str,
        *,
        expand: bool = True,
    ) -> pd.DataFrame:
        if self._actuals is None:
            self.load()
        assert self._actuals is not None
        if self._actuals.empty:
            return self._actuals

        o_m = self._metro_id(origin_zip)
        d_m = self._metro_id(dest_zip)

        if o_m is not None and d_m is not None:
            lane = self._actuals_by_pair.get((o_m, d_m), self._actuals.iloc[:0])
            if len(lane) >= CONFIDENCE_MEDIUM or not expand:
                return lane
            # Expand to same origin region + distance band
            o_state = lookup_us_zip_state(_zip5(origin_zip)) or ""
            o_reg = region_for_state(o_state)
            miles_hint = (
                float(lane["total_miles"].median())
                if not lane.empty and "total_miles" in lane.columns
                else 500.0
            )
            band = distance_band(miles_hint, simple=True)
            d_state = lookup_us_zip_state(_zip5(dest_zip)) or ""
            d_reg = region_for_state(d_state)
            expanded = self._actuals[
                (self._actuals["origin_region"] == o_reg)
                & (self._actuals["dest_region"] == d_reg)
                & (self._actuals["distance_band"] == band)
            ]
            if len(expanded) > len(lane):
                return expanded
            return lane

        o = _zip5(origin_zip)
        d = _zip5(dest_zip)
        return self._actuals[
            (self._actuals["origin_zip"] == o) & (self._actuals["dest_zip"] == d)
        ]

    def confidence_tier(self, n_actuals: int) -> str:
        if n_actuals >= CONFIDENCE_HIGH:
            return "High"
        if n_actuals >= CONFIDENCE_MEDIUM:
            return "Medium"
        return "Low"

    @staticmethod
    def lane_depth(n_actuals: int) -> str:
        if n_actuals >= CONFIDENCE_HIGH:
            return "active"
        if n_actuals >= CONFIDENCE_MEDIUM:
            return "moderate"
        if n_actuals >= 1:
            return "thin"
        return "no_data"

    def histogram(
        self,
        prices: np.ndarray,
        quote_price: float,
        n_bins: int = HISTOGRAM_BINS,
    ) -> Dict[str, Any]:
        prices = prices[np.isfinite(prices) & (prices > 0)]
        if len(prices) == 0:
            return {"bins": [], "counts": [], "median": None, "n": 0}
        lo, hi = float(np.percentile(prices, 2)), float(np.percentile(prices, 98))
        if hi <= lo:
            hi = lo + max(quote_price * 0.2, 50)
        edges = np.linspace(lo, hi, n_bins + 1)
        counts, bins = np.histogram(prices, bins=edges)
        return {
            "bins": [float(b) for b in bins],
            "counts": [int(c) for c in counts],
            "median": float(np.median(prices)),
            "n": int(len(prices)),
        }

    def percentile(self, prices: np.ndarray, quote_price: float) -> Optional[float]:
        prices = prices[np.isfinite(prices) & (prices > 0)]
        if len(prices) == 0:
            return None
        return float(100.0 * np.mean(prices <= quote_price))

    def posted_volume(self, origin_zip: str, dest_zip: str) -> int:
        if self._posted is None:
            self.load()
        assert self._posted is not None
        if self._posted.empty:
            return 0
        o_m = self._metro_id(origin_zip)
        d_m = self._metro_id(dest_zip)
        if o_m is not None and d_m is not None:
            return self._posted_by_pair.get((o_m, d_m), 0)
        o, d = _zip5(origin_zip), _zip5(dest_zip)
        return int(
            len(
                self._posted[
                    (self._posted["origin_zip"] == o) & (self._posted["dest_zip"] == d)
                ]
            )
        )

    def lane_trend(self, miles: float, origin_region: str) -> Dict[str, Any]:
        if self._market_index is None:
            self.load()
        assert self._market_index is not None
        if self._market_index.empty:
            return {"direction": "unknown", "change_pct": None}

        band = distance_band(miles, simple=False)
        sub = self._market_index[self._market_index["distance_band"] == band].copy()
        if sub.empty:
            return {"direction": "unknown", "change_pct": None}

        sub = sub.sort_values("week_key")
        if len(sub) < 2:
            return {"direction": "flat", "change_pct": 0.0}

        recent = sub.tail(4)["market_index_ppm"].astype(float)
        prior = sub.iloc[max(0, len(sub) - 8) : max(0, len(sub) - 4)]["market_index_ppm"].astype(float)
        if len(prior) == 0:
            return {"direction": "flat", "change_pct": 0.0}
        r_med = float(recent.median())
        p_med = float(prior.median())
        if p_med <= 0:
            return {"direction": "flat", "change_pct": 0.0}
        change = (r_med - p_med) / p_med
        if change > 0.03:
            direction = "up"
        elif change < -0.03:
            direction = "down"
        else:
            direction = "flat"
        return {"direction": direction, "change_pct": round(change * 100, 1), "origin_region": origin_region}

    def supply_context(self, origin_urbanicity: str, dest_urbanicity: str) -> str:
        rural_o = is_rural_urbanicity(origin_urbanicity)
        rural_d = is_rural_urbanicity(dest_urbanicity)
        if rural_o and rural_d:
            return "Rural origin and destination — limited carrier availability"
        if rural_o:
            return "Rural origin — limited carrier availability, higher floor"
        if rural_d:
            return "Rural destination — may reduce carrier interest"
        return "Urban corridor — stronger carrier supply"

    def days_to_book_median(self, origin_zip: str, dest_zip: str) -> Optional[float]:
        lane = self._lane_actuals(origin_zip, dest_zip, expand=False)
        if lane.empty or "transit_days" not in lane.columns:
            return None
        vals = pd.to_numeric(lane["transit_days"], errors="coerce").dropna()
        if vals.empty:
            return None
        return float(vals.median())

    def analyze(
        self,
        *,
        origin_zip: str,
        dest_zip: str,
        type_clean: str,
        quote_price: float,
        origin_urbanicity: str = "unknown",
        dest_urbanicity: str = "unknown",
        miles: float = 0.0,
        price_index_mult: float = 1.0,
    ) -> Dict[str, Any]:
        if self._actuals is None:
            self.load()

        lane = self._lane_actuals(origin_zip, dest_zip)
        price_col = "per_car_price" if "per_car_price" in lane.columns else "price"
        all_prices = _price_values(lane, price_col)

        type_col = "Vehicle type" if "Vehicle type" in lane.columns else "type_clean"
        if type_col in lane.columns:
            buckets = lane[type_col].astype(str).map(self._type_bucket)
            sedan_prices = _price_values(lane.loc[buckets == "sedan"], price_col)
            suv_prices = _price_values(lane.loc[buckets == "suv"], price_col)
        else:
            tc = (type_clean or "").lower()
            sedan_prices = all_prices if tc == "sedan" else np.array([])
            suv_prices = all_prices if tc == "suv" else np.array([])

        idx = float(price_index_mult) if np.isfinite(price_index_mult) and price_index_mult > 0 else 1.0
        adj_all = all_prices * idx
        adj_sedan = sedan_prices * idx
        adj_suv = suv_prices * idx

        n_actuals = int(len(lane))
        tier = self.confidence_tier(n_actuals)
        depth = self.lane_depth(n_actuals)
        o_state = lookup_us_zip_state(_zip5(origin_zip)) or ""
        o_region = region_for_state(o_state)

        adjusted_pct: Optional[float] = None
        if n_actuals >= CONFIDENCE_MEDIUM:
            adjusted_pct = self.percentile(adj_all, quote_price)

        return {
            "confidence_tier": tier,
            "n_actual_moves": n_actuals,
            "lane_depth": depth,
            "adjusted_percentile": adjusted_pct,
            "price_index_mult_applied": round(idx, 4),
            "histogram_all": self.histogram(adj_all, quote_price),
            "histogram_sedan": self.histogram(adj_sedan, quote_price),
            "histogram_suv": self.histogram(adj_suv, quote_price),
            "posted_load_count": self.posted_volume(origin_zip, dest_zip),
            "lane_trend": self.lane_trend(miles, o_region),
            "supply_context": self.supply_context(origin_urbanicity, dest_urbanicity),
            "median_days_to_book": self.days_to_book_median(origin_zip, dest_zip),
            "origin_region": o_region,
            "dest_region": region_for_state(lookup_us_zip_state(_zip5(dest_zip)) or ""),
        }
