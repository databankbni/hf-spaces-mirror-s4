"""Pre-computed vehicle physical specs lookup for quote API enrichment."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd

from enrich_pricing_dataset import safercar_type_clean
from paths import SAFERCAR, VPIC_SPECS

DEFAULT_SAFERCAR = SAFERCAR
DEFAULT_VPIC = VPIC_SPECS

SOURCE_NOTE = "Weight: NHTSA Safercar | GVWR class + wheelbase: NHTSA vPIC"

_TYPE_LABEL = {
    "sedan": "Sedan",
    "suv": "SUV",
    "pickup": "Pickup",
    "truck": "Truck",
    "van": "Van",
    "minivan": "Minivan",
    "other": "Vehicle",
}


def _norm_key(make: str, model: str) -> Tuple[str, str]:
    return (str(make or "").strip().upper(), str(model or "").strip().upper())


def _weight_class_label(percentile: float, type_clean: str) -> str:
    tc = (type_clean or "other").strip().lower()
    label = _TYPE_LABEL.get(tc, tc.replace("_", " ").title() or "Vehicle")
    if percentile <= 33.0:
        return f"Light {label}"
    if percentile <= 66.0:
        return f"Mid-weight {label}"
    return f"Heavy {label}"


def _build_safercar_weight_table(safercar_path: Path) -> pd.DataFrame:
    df = pd.read_csv(safercar_path, low_memory=False)
    if "type_clean" not in df.columns:
        if not {"BODY_STYLE", "VEHICLE_TYPE"}.issubset(df.columns):
            raise ValueError("Safercar needs type_clean or BODY_STYLE + VEHICLE_TYPE")
        df["type_clean"] = [
            safercar_type_clean(b, v) for b, v in zip(df["BODY_STYLE"], df["VEHICLE_TYPE"])
        ]

    df = df.copy()
    df["MAKE"] = df["MAKE"].astype(str).str.strip().str.upper()
    df["MODEL"] = df["MODEL"].astype(str).str.strip().str.upper()
    df["type_clean"] = df["type_clean"].astype(str).str.strip().str.lower()
    df["MAX_GROSS_WEIGHT"] = pd.to_numeric(df.get("MAX_GROSS_WEIGHT"), errors="coerce")
    df["CURB_WEIGHT"] = pd.to_numeric(df.get("CURB_WEIGHT"), errors="coerce")

    g = (
        df.groupby(["MAKE", "MODEL"], as_index=False)
        .agg(
            type_clean=("type_clean", lambda s: str(s.mode().iloc[0]) if len(s.mode()) else str(s.iloc[0])),
            gvwr_lbs=("MAX_GROSS_WEIGHT", "median"),
            curb_weight_lbs=("CURB_WEIGHT", "median"),
        )
    )
    g["gvwr_lbs"] = pd.to_numeric(g["gvwr_lbs"], errors="coerce")
    g["curb_weight_lbs"] = pd.to_numeric(g["curb_weight_lbs"], errors="coerce")
    g.loc[g["curb_weight_lbs"] <= 0, "curb_weight_lbs"] = np.nan

    g["weight_percentile_in_type"] = np.nan
    for _, grp in g.groupby("type_clean"):
        valid = grp["gvwr_lbs"].notna() & (grp["gvwr_lbs"] > 0)
        if valid.sum() == 0:
            continue
        ranks = grp.loc[valid, "gvwr_lbs"].rank(pct=True) * 100.0
        g.loc[ranks.index, "weight_percentile_in_type"] = ranks

    g["weight_class_label"] = [
        _weight_class_label(p, tc)
        if pd.notna(p)
        else None
        for p, tc in zip(g["weight_percentile_in_type"], g["type_clean"])
    ]
    return g


def _pick_gvwr_class(gvwr_rows: pd.DataFrame, gvwr_lbs: float | None) -> tuple[str | None, float | None, float | None]:
    if gvwr_rows.empty:
        return None, None, None
    if gvwr_lbs is not None and pd.notna(gvwr_lbs) and gvwr_lbs > 0:
        in_range = gvwr_rows[
            (gvwr_rows["gvwr_min_lbs"] <= gvwr_lbs) & (gvwr_rows["gvwr_max_lbs"] >= gvwr_lbs)
        ]
        if not in_range.empty:
            row = in_range.iloc[0]
            return row.get("gvwr_class"), row.get("gvwr_min_lbs"), row.get("gvwr_max_lbs")
        gvwr_rows = gvwr_rows.copy()
        gvwr_rows["dist"] = (gvwr_rows["gvwr_max_lbs"] - gvwr_lbs).abs()
        row = gvwr_rows.sort_values("dist").iloc[0]
        return row.get("gvwr_class"), row.get("gvwr_min_lbs"), row.get("gvwr_max_lbs")
    row = gvwr_rows.iloc[0]
    return row.get("gvwr_class"), row.get("gvwr_min_lbs"), row.get("gvwr_max_lbs")


def _load_vpic_table(vpic_path: Path) -> pd.DataFrame:
    if not vpic_path.exists():
        return pd.DataFrame(columns=["make", "model", "gvwr_class", "gvwr_min_lbs", "gvwr_max_lbs", "wheelbase_in"])
    df = pd.read_csv(vpic_path)
    df["make"] = df["make"].astype(str).str.strip().str.upper()
    df["model"] = df["model"].astype(str).str.strip().str.upper()
    for col in ("gvwr_min_lbs", "gvwr_max_lbs", "wheelbase_in"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


class VehicleSpecsLookup:
    def __init__(
        self,
        safercar_path: Path | str = DEFAULT_SAFERCAR,
        vpic_csv_path: Path | str = DEFAULT_VPIC,
    ):
        self.safercar_path = Path(safercar_path)
        self.vpic_csv_path = Path(vpic_csv_path)
        self._table: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def load(self) -> None:
        safer = _build_safercar_weight_table(self.safercar_path)
        vpic = _load_vpic_table(self.vpic_csv_path)

        table: Dict[Tuple[str, str], Dict[str, Any]] = {}
        for _, row in safer.iterrows():
            key = _norm_key(row["MAKE"], row["MODEL"])
            gvwr_lbs = float(row["gvwr_lbs"]) if pd.notna(row.get("gvwr_lbs")) else None
            vpic_rows = vpic[(vpic["make"] == key[0]) & (vpic["model"] == key[1])]
            gvwr_class, _, _ = _pick_gvwr_class(vpic_rows, gvwr_lbs)
            wb_vals = vpic_rows["wheelbase_in"].dropna() if "wheelbase_in" in vpic_rows.columns else pd.Series(dtype=float)
            wheelbase_in = float(wb_vals.iloc[0]) if not wb_vals.empty else None

            pct = row.get("weight_percentile_in_type")
            specs: Dict[str, Any] = {
                "make": key[0],
                "model": key[1],
                "type_clean": row.get("type_clean"),
                "gvwr_lbs": gvwr_lbs,
                "curb_weight_lbs": (
                    float(row["curb_weight_lbs"]) if pd.notna(row.get("curb_weight_lbs")) else None
                ),
                "weight_percentile_in_type": float(pct) if pd.notna(pct) else None,
                "weight_class_label": row.get("weight_class_label"),
                "gvwr_class": gvwr_class,
                "wheelbase_in": wheelbase_in,
                "source_note": SOURCE_NOTE,
            }
            table[key] = specs

        self._table = table

    def lookup(self, make: str, model: str) -> Optional[Dict[str, Any]]:
        if not self._table:
            self.load()
        return self._table.get(_norm_key(make, model))
