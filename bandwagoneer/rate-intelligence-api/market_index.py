#!/usr/bin/env python3
"""
Temporal market index: append-only observations + weekly index history.

Training: deflate log-PPM by M(move_date, cell).
Serving: reflate base PPM by M(today, cell).

Usage:
  python market_index.py --append path/to/enriched.xlsx [--source refresh|new_route]
  python market_index.py --rebuild-index
  python market_index.py --lookup --origin-region Midwest --dest-region Southeast --miles 500 --type-clean sedan
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from paths import MARKET_INDEX_HISTORY, OBSERVATIONS
from pricing_features import normalize_status
from pricing_regions import distance_band, index_cell_key, region_for_state
from zip_latlon import load_zipcodes_dict, lookup_us_zip_state

BASE_PERIOD_LEVEL = 1.0
EWMA_SPAN = 5
MAX_PERIOD_CHANGE = 0.15

OBS_COLUMNS = [
    "obs_id",
    "capture_route",
    "origin_zip",
    "dest_zip",
    "origin_region",
    "dest_region",
    "distance_band",
    "type_clean",
    "miles",
    "per_car_ppm",
    "per_car_price",
    "status",
    "move_date",
    "capture_date",
    "source",
]


def _zip5(z: Any) -> str:
    if pd.isna(z):
        return ""
    digits = "".join(ch for ch in str(z) if ch.isdigit())
    return digits[-5:].zfill(5) if digits else ""


def week_period(dt: Any) -> str:
    ts = pd.to_datetime(dt, errors="coerce")
    if pd.isna(ts):
        return "unknown"
    iso = ts.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def obs_id_for_row(row: pd.Series) -> str:
    route = row.get("capture_route") or row.get("Capture route") or ""
    parts = [
        str(route),
        str(row.get("Posted / Dispatch date", ""))[:10],
        str(row.get("Status", "")),
        str(row.get("source", "")),
    ]
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def row_to_observation(row: pd.Series, *, source: str, zip_cache: dict) -> Optional[dict]:
    o_zip = _zip5(row.get("Origin ZIP") or row.get("Search origin ZIP"))
    d_zip = _zip5(row.get("Dest ZIP") or row.get("Search dest ZIP"))
    if not o_zip or not d_zip:
        return None

    miles = pd.to_numeric(row.get("Total miles"), errors="coerce")
    if pd.isna(miles) or float(miles) <= 0:
        return None

    ppm = pd.to_numeric(row.get("adj_ppm") if "adj_ppm" in row.index else row.get("PPM"), errors="coerce")
    price = pd.to_numeric(row.get("adj_price") if "adj_price" in row.index else row.get("Price"), errors="coerce")
    if pd.isna(ppm) or float(ppm) <= 0:
        if pd.notna(price) and float(miles) > 0:
            ppm = float(price) / float(miles)
        else:
            return None

    o_state = lookup_us_zip_state(o_zip, zip_cache) or ""
    d_state = lookup_us_zip_state(d_zip, zip_cache) or ""
    o_reg = region_for_state(o_state)
    d_reg = region_for_state(d_state)

    tc = str(row.get("type_clean") or row.get("Vehicle type") or "other").strip().lower()
    if tc not in {"sedan", "suv", "pickup", "truck", "van", "minivan"}:
        tc = "other"

    avail = pd.to_datetime(row.get("Available / Delivery date"), errors="coerce")
    posted = pd.to_datetime(row.get("Posted / Dispatch date"), errors="coerce")
    move = avail if pd.notna(avail) else posted

    status = normalize_status(row.get("Status"))
    if status == "posted":
        return None

    obs = {
        "obs_id": obs_id_for_row(pd.Series({**row.to_dict(), "source": source})),
        "capture_route": str(row.get("Capture route", f"{o_zip}_{d_zip}")),
        "origin_zip": o_zip,
        "dest_zip": d_zip,
        "origin_region": o_reg,
        "dest_region": d_reg,
        "distance_band": distance_band(float(miles), simple=True),
        "type_clean": tc,
        "miles": float(miles),
        "per_car_ppm": float(ppm),
        "per_car_price": float(price) if pd.notna(price) else float(ppm) * float(miles),
        "status": status,
        "move_date": move.isoformat() if pd.notna(move) else None,
        "capture_date": datetime.utcnow().isoformat(),
        "source": source,
    }
    return obs


def load_observations(path: Path = OBSERVATIONS) -> pd.DataFrame:
    if path.exists():
        return pd.read_parquet(path)
    return pd.DataFrame(columns=OBS_COLUMNS)


def append_observations_from_excel(
    excel_paths: list[Path],
    *,
    source: str = "refresh",
    store_path: Path = OBSERVATIONS,
) -> dict[str, Any]:
    zip_cache = load_zipcodes_dict()
    existing = load_observations(store_path)
    existing_ids = set(existing["obs_id"].tolist()) if not existing.empty and "obs_id" in existing.columns else set()

    new_rows: list[dict] = []
    for path in excel_paths:
        if not path.exists():
            continue
        df = pd.read_excel(path)
        for _, row in df.iterrows():
            obs = row_to_observation(row, source=source, zip_cache=zip_cache)
            if obs and obs["obs_id"] not in existing_ids:
                new_rows.append(obs)
                existing_ids.add(obs["obs_id"])

    if not new_rows:
        return {"appended": 0, "total": len(existing)}

    combined = pd.concat([existing, pd.DataFrame(new_rows)], ignore_index=True)
    store_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_parquet(store_path, index=False)
    return {"appended": len(new_rows), "total": len(combined)}


def _cell_key_for_obs(row: pd.Series) -> str:
    return index_cell_key(
        str(row["origin_region"]),
        str(row["dest_region"]),
        float(row["miles"]),
        str(row.get("type_clean", "all")),
        simple_band=True,
    )


def rebuild_index_history(
    obs_path: Path = OBSERVATIONS,
    history_path: Path = MARKET_INDEX_HISTORY,
    *,
    only_latest_periods: int = 2,
) -> dict[str, Any]:
    obs = load_observations(obs_path)
    if obs.empty:
        return {"cells": 0, "periods": 0}

    obs = obs.copy()
    obs["period"] = obs["move_date"].map(week_period)
    obs = obs[obs["period"] != "unknown"]
    obs["cell_key"] = obs.apply(_cell_key_for_obs, axis=1)

    weekly = (
        obs.groupby(["cell_key", "period"], as_index=False)["per_car_ppm"]
        .median()
        .rename(columns={"per_car_ppm": "raw_median_ppm"})
    )
    if weekly.empty:
        return {"cells": 0, "periods": 0}

    periods = sorted(weekly["period"].unique())
    if not periods:
        return {"cells": 0, "periods": 0}

    # Load existing immutable history
    if history_path.exists():
        hist = pd.read_parquet(history_path)
    else:
        hist = pd.DataFrame(columns=["cell_key", "period", "level"])

    immutable_periods = set(hist["period"].unique()) - set(periods[-only_latest_periods:])
    hist_immutable = hist[hist["period"].isin(immutable_periods)].copy() if not hist.empty else hist

    # Build levels per cell: normalize first period to 1.0, then chain with clip
    new_levels: list[dict] = []
    for cell_key, grp in weekly.groupby("cell_key"):
        grp = grp.sort_values("period")
        levels: dict[str, float] = {}
        prev_level = BASE_PERIOD_LEVEL
        first_period = grp["period"].iloc[0]
        for _, r in grp.iterrows():
            period = r["period"]
            if period == first_period:
                levels[period] = BASE_PERIOD_LEVEL
                prev_level = BASE_PERIOD_LEVEL
                continue
            prev_ppm = grp.loc[grp["period"] == grp["period"].tolist()[max(0, list(grp["period"]).index(period) - 1)], "raw_median_ppm"]
            prev_ppm_val = float(prev_ppm.iloc[0]) if len(prev_ppm) else float(r["raw_median_ppm"])
            cur_ppm = float(r["raw_median_ppm"])
            if prev_ppm_val <= 0:
                ratio = 1.0
            else:
                ratio = cur_ppm / prev_ppm_val
            ratio = float(np.clip(ratio, 1.0 - MAX_PERIOD_CHANGE, 1.0 + MAX_PERIOD_CHANGE))
            level = prev_level * ratio
            levels[period] = level
            prev_level = level

        # EWMA smooth levels in time order
        period_list = sorted(levels.keys())
        if len(period_list) >= 2:
            vals = pd.Series([levels[p] for p in period_list])
            smoothed = vals.ewm(span=EWMA_SPAN, adjust=False).mean()
            for p, v in zip(period_list, smoothed):
                levels[p] = float(v)

        for period, level in levels.items():
            if period in immutable_periods:
                continue
            new_levels.append({"cell_key": cell_key, "period": period, "level": float(level)})

    new_df = pd.DataFrame(new_levels)
    if hist_immutable.empty:
        combined = new_df
    elif new_df.empty:
        combined = hist_immutable
    else:
        combined = pd.concat([hist_immutable, new_df], ignore_index=True)
        combined = combined.drop_duplicates(subset=["cell_key", "period"], keep="last")

    history_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_parquet(history_path, index=False)
    return {
        "cells": int(combined["cell_key"].nunique()) if not combined.empty else 0,
        "periods": int(combined["period"].nunique()) if not combined.empty else 0,
        "rows": len(combined),
    }


def lookup_index_level(
    move_date: Any,
    origin_region: str,
    dest_region: str,
    miles: float,
    type_clean: str,
    history_path: Path = MARKET_INDEX_HISTORY,
    *,
    reference_date: Optional[datetime] = None,
) -> tuple[float, str]:
    """Return (level, cell_key_used). Falls back region → national."""
    if reference_date is None:
        reference_date = datetime.utcnow()

    if not history_path.exists():
        return 1.0, "none"

    hist = pd.read_parquet(history_path)
    if hist.empty:
        return 1.0, "none"

    period = week_period(move_date if move_date is not None else reference_date)

    keys_to_try = [
        index_cell_key(origin_region, dest_region, miles, type_clean, simple_band=True),
        index_cell_key(origin_region, dest_region, miles, "all", simple_band=True),
        index_cell_key(origin_region, dest_region, miles, "sedan", simple_band=True),
    ]

    for key in keys_to_try:
        sub = hist[(hist["cell_key"] == key) & (hist["period"] == period)]
        if not sub.empty:
            return float(sub.iloc[-1]["level"]), key
        sub = hist[hist["cell_key"] == key].sort_values("period")
        if not sub.empty:
            return float(sub.iloc[-1]["level"]), key

    # National fallback: median level for period
    nat = hist[hist["period"] == period]
    if not nat.empty:
        return float(nat["level"].median()), "national"
    nat = hist.sort_values("period")
    if not nat.empty:
        return float(nat.iloc[-1]["level"]), "national"
    return 1.0, "global"


def deflate_log_ppm(log_ppm: np.ndarray, index_levels: np.ndarray) -> np.ndarray:
    levels = np.clip(index_levels, 1e-6, None)
    return log_ppm - np.log(levels)


def audit_master_contamination(master_path: Path) -> dict[str, Any]:
    """Check if adj_price is systematically inflated vs raw Price."""
    if not master_path.exists():
        return {"ok": False, "reason": "master missing"}
    df = pd.read_excel(master_path, usecols=lambda c: c in {"Price", "adj_price"})
    if "Price" not in df.columns or "adj_price" not in df.columns:
        return {"ok": True, "reason": "columns missing — skip"}
    ratio = (pd.to_numeric(df["adj_price"], errors="coerce") / pd.to_numeric(df["Price"], errors="coerce")).replace(
        [np.inf, -np.inf], np.nan
    )
    ratio = ratio.dropna()
    if ratio.empty:
        return {"ok": True, "reason": "no comparable rows"}
    mean_r = float(ratio.mean())
    contaminated = mean_r > 1.05 or mean_r < 0.95
    return {
        "ok": not contaminated,
        "mean_adj_over_price": mean_r,
        "p50": float(ratio.median()),
        "contaminated": contaminated,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Market index observations and history")
    parser.add_argument("--append", nargs="+", metavar="XLSX", help="Append observations from enriched Excel files")
    parser.add_argument("--source", default="refresh", choices=["refresh", "new_route", "actual"])
    parser.add_argument("--rebuild-index", action="store_true", help="Rebuild latest index periods")
    parser.add_argument("--audit-master", metavar="XLSX", help="Check master for index contamination")
    args = parser.parse_args()

    if args.audit_master:
        result = audit_master_contamination(Path(args.audit_master))
        print(json.dumps(result, indent=2))
        return

    if args.append:
        result = append_observations_from_excel([Path(p) for p in args.append], source=args.source)
        print(json.dumps(result, indent=2))

    if args.rebuild_index:
        result = rebuild_index_history()
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
