from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


def _normalize_0_100(series: pd.Series) -> pd.Series:
    series = pd.to_numeric(series, errors="coerce")
    mn, mx = series.min(skipna=True), series.max(skipna=True)
    if pd.isna(mn) or pd.isna(mx) or mx == mn:
        return pd.Series(np.zeros(len(series)), index=series.index, dtype="float64")
    return 100 * (series - mn) / (mx - mn)


def _read_table(file_path: str | Path) -> pd.DataFrame:
    file_path = Path(file_path)
    suffix = file_path.suffix.lower()
    if suffix in [".xlsx", ".xls"]:
        return pd.read_excel(file_path)
    if suffix == ".csv":
        return pd.read_csv(file_path)
    if suffix == ".json":
        return pd.read_json(file_path)
    raise ValueError(f"Unsupported file type: {suffix}. Use .xlsx, .csv, or .json")


def load_and_process(file_path: str | Path) -> pd.DataFrame:
    """Load raw/cleaned study data and recreate the main Colab analytics locally.

    Expected columns from the provided Excel file include:
    act_name, act_type, hr, Time, Latitude, Longitude, stress_score, date, time,
    dom, month, weekday, hour, year.
    """
    df = _read_table(file_path).copy()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.rename(columns={"stress.score": "stress_score"})

    # Drop columns that the Colab notebook removed when present.
    df = df.drop(columns=[c for c in ["altitude", "datasource", "Distance"] if c in df.columns], errors="ignore")

    required = {"act_name", "hr", "Time", "Latitude", "Longitude"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"Missing required column(s): {missing}")

    df["hr"] = pd.to_numeric(df["hr"], errors="coerce")
    df["Latitude"] = pd.to_numeric(df["Latitude"], errors="coerce")
    df["Longitude"] = pd.to_numeric(df["Longitude"], errors="coerce")
    if "stress_score" in df.columns:
        df["stress_score"] = pd.to_numeric(df["stress_score"], errors="coerce")

    # Excel serial dates are common in the uploaded workbook. Otherwise parse normally.
    if pd.api.types.is_numeric_dtype(df["Time"]):
        df["Time"] = pd.to_datetime(df["Time"], unit="D", origin="1899-12-30", errors="coerce")
    else:
        df["Time"] = pd.to_datetime(df["Time"], errors="coerce", utc=True).dt.tz_localize(None)

    df = df.dropna(subset=["act_name", "hr", "Time", "Latitude", "Longitude"]).copy()
    df = df.sort_values(["act_name", "Time"]).reset_index(drop=True)

    df["date"] = df["Time"].dt.date
    df["time"] = df["Time"].dt.time
    df["dom"] = df["Time"].dt.day
    df["month"] = df["Time"].dt.month
    df["weekday"] = df["Time"].dt.weekday
    df["hour"] = df["Time"].dt.hour
    df["year"] = df["Time"].dt.year

    # Match the study window in the Colab notebook: 2023, February through May.
    df = df[(df["year"] == 2023) & (df["month"].between(2, 5))].copy()

    df["Hour_Category"] = pd.cut(
        df["hour"],
        bins=[0, 5, 9, 13, 17, 21, 24],
        labels=["Early Morning", "Morning", "Peak AM", "Afternoon", "Peak PM", "Late Evening"],
        include_lowest=True,
        right=True,
    ).astype("object")
    df["Hour_Category"] = df["Hour_Category"].fillna("Early Morning")
    df["Weekend"] = (df["weekday"] >= 5).astype(float)

    g = df.groupby("act_name", group_keys=False)
    df["hr_next"] = g["hr"].shift(-1)
    df["hr_diff"] = df["hr_next"] - df["hr"]
    df["hr_diff_sign"] = np.where(df["hr_diff"] > 0, "increase", "decrease")

    df["rr_int"] = 60000 / df["hr"]
    df["rr_int_diff"] = g["rr_int"].shift(-1) - df["rr_int"]
    df["rr_int_diff_sq"] = df["rr_int_diff"].pow(2).fillna(0)

    # Cumulative RMSSD and rolling-window RMSSD stress scores per participant.
    df["cumm_mean_rr_int_diff_sq"] = g["rr_int_diff_sq"].expanding().mean().reset_index(level=0, drop=True)
    df["cumm_root_mean_rr_int_diff_sq"] = np.sqrt(df["cumm_mean_rr_int_diff_sq"])
    df["cumm_stress_score"] = g["cumm_root_mean_rr_int_diff_sq"].transform(_normalize_0_100)

    for window in [2, 5, 10, 30]:
        mean_col = f"{window}_frame_mean_rr_int_diff_sq"
        root_col = f"{window}_frame_root_mean_rr_int_diff_sq"
        score_col = f"{window}_frame_stress_score"
        df[mean_col] = g["rr_int_diff_sq"].rolling(window=window, min_periods=window).mean().reset_index(level=0, drop=True)
        df[root_col] = np.sqrt(df[mean_col])
        df[score_col] = g[root_col].transform(_normalize_0_100).fillna(0)

    # Slope score recreated from notebook: rr_int_diff minus participant mean, sign inverted.
    df["slope"] = df["rr_int_diff"] - g["rr_int_diff"].transform("mean")
    df["slope_sign_inv"] = -1 * df["slope"]

    # Quadrants from HR direction and 2-frame RMSSD direction.
    df["2_frame_root_mean_rr_int_diff_sq_next"] = g["2_frame_root_mean_rr_int_diff_sq"].shift(-1)
    df["2_frame_root_mean_rr_int_diff_sq_diff"] = (
        df["2_frame_root_mean_rr_int_diff_sq_next"] - df["2_frame_root_mean_rr_int_diff_sq"]
    )
    df["2_frame_root_mean_rr_int_diff_sq_diff_sign"] = np.where(
        df["2_frame_root_mean_rr_int_diff_sq_diff"] > 0, "increase", "decrease"
    )

    conditions = [
        (df["hr_diff_sign"].eq("increase") & df["2_frame_root_mean_rr_int_diff_sq_diff_sign"].eq("increase")),
        (df["hr_diff_sign"].eq("decrease") & df["2_frame_root_mean_rr_int_diff_sq_diff_sign"].eq("increase")),
        (df["hr_diff_sign"].eq("decrease") & df["2_frame_root_mean_rr_int_diff_sq_diff_sign"].eq("decrease")),
        (df["hr_diff_sign"].eq("increase") & df["2_frame_root_mean_rr_int_diff_sq_diff_sign"].eq("decrease")),
    ]
    df["quadrant"] = np.select(conditions, ["Quadrant_1", "Quadrant_2", "Quadrant_3", "Quadrant_4"], default="Unclassified")

    df["Rank_by_Stress_Score"] = df["slope_sign_inv"].rank(method="first", ascending=False)
    df["top_5_percent"] = df["Rank_by_Stress_Score"] <= len(df) * 0.05
    df["top_10_percent"] = df["Rank_by_Stress_Score"] <= len(df) * 0.10

    return df.reset_index(drop=True)


def summarize(df: pd.DataFrame) -> dict:
    valid_hr_diff = df["hr_diff"].between(-20, 20).sum() if "hr_diff" in df else 0
    q14 = df["quadrant"].isin(["Quadrant_1", "Quadrant_4"]).sum() if "quadrant" in df else 0
    comfort = (df["slope_sign_inv"] <= 0).sum() if "slope_sign_inv" in df else 0
    return {
        "rows": int(len(df)),
        "participants": int(df["act_name"].nunique()),
        "start_time": str(df["Time"].min()),
        "end_time": str(df["Time"].max()),
        "avg_hr": round(float(df["hr"].mean()), 2),
        "avg_slope_stress": round(float(df["slope_sign_inv"].mean()), 2),
        "q1_q4_points": int(q14),
        "q1_q4_percent": float(round(100 * q14 / len(df), 2)) if len(df) else 0,
        "comfort_points": int(comfort),
        "comfort_percent": float(round(100 * comfort / len(df), 2)) if len(df) else 0,
        "hr_diff_within_20": int(valid_hr_diff),
    }
