"""Build make/model selection table from Safercar_data.csv (type + weight)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from enrich_pricing_dataset import safercar_type_clean


def load_safercar_vehicle_table(safercar_path: Path | str) -> pd.DataFrame:
    """
    One row per (MAKE, MODEL) with type_clean, weights, and optional metadata.
    If multiple type_clean for same make+model, keep the mode; weights = median of non-null.
    """
    p = Path(safercar_path)
    df = pd.read_csv(p, low_memory=False)
    need = {"MAKE", "MODEL"}
    if not need.issubset(df.columns):
        raise ValueError("Safercar file needs MAKE, MODEL")

    if "type_clean" not in df.columns:
        if not {"BODY_STYLE", "VEHICLE_TYPE"}.issubset(df.columns):
            raise ValueError("Safercar needs type_clean or BODY_STYLE + VEHICLE_TYPE")
        df["type_clean"] = [
            safercar_type_clean(b, v) for b, v in zip(df["BODY_STYLE"], df["VEHICLE_TYPE"])
        ]

    if "MAX_GROSS_WEIGHT" not in df.columns:
        df["MAX_GROSS_WEIGHT"] = pd.NA
    if "CURB_WEIGHT" not in df.columns:
        df["CURB_WEIGHT"] = pd.NA

    df = df.copy()
    df["MAKE"] = df["MAKE"].astype(str).str.strip()
    df["MODEL"] = df["MODEL"].astype(str).str.strip()
    df["type_clean"] = df["type_clean"].astype(str).str.strip().str.lower()

    def _mode(s: pd.Series) -> str:
        m = s.mode()
        return str(m.iloc[0]) if len(m) else str(s.iloc[0])

    agg: dict = {
        "type_clean": ("type_clean", _mode),
        "max_gross_weight": ("MAX_GROSS_WEIGHT", "median"),
        "curb_weight": ("CURB_WEIGHT", "median"),
    }
    if "MODEL_YR" in df.columns:
        agg["model_year_max"] = ("MODEL_YR", "max")
    if "BODY_STYLE" in df.columns:
        agg["body_style"] = ("BODY_STYLE", _mode)

    g = df.groupby(["MAKE", "MODEL"], as_index=False).agg(**agg)
    g["max_gross_weight"] = pd.to_numeric(g["max_gross_weight"], errors="coerce")
    g["curb_weight"] = pd.to_numeric(g["curb_weight"], errors="coerce")
    g = g.sort_values(["MAKE", "MODEL"])
    return g.reset_index(drop=True)
