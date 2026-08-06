"""Latest U.S. weekly average No. 2 diesel retail ($/gal) from EIA with local cache."""

from __future__ import annotations

import csv
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple

import pandas as pd
import requests

from paths import DIESEL_HISTORY, EIA_KEY


def _get_no_proxy(url: str, *, params: dict, timeout: int) -> requests.Response:
    with requests.Session() as s:
        s.trust_env = False
        return s.get(url, params=params, timeout=timeout)


def load_diesel_history(path: Path = DIESEL_HISTORY) -> pd.DataFrame:
    if path.exists():
        df = pd.read_csv(path)
        if {"period", "duoarea", "value"}.issubset(df.columns):
            df["period_dt"] = pd.to_datetime(df["period"], errors="coerce")
            df["value_num"] = pd.to_numeric(df["value"], errors="coerce")
            return df.dropna(subset=["period_dt", "value_num"])
    return pd.DataFrame(columns=["period", "duoarea", "value", "period_dt", "value_num"])


def save_diesel_history(df: pd.DataFrame, path: Path = DIESEL_HISTORY) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = df[["period", "duoarea", "value"]].drop_duplicates(subset=["period", "duoarea"], keep="last")
    out.to_csv(path, index=False)


def fetch_weekly_diesel_range(
    api_key: str,
    start: str,
    end: str,
    duoarea: str = "NUS",
    *,
    timeout: int = 60,
) -> pd.DataFrame:
    url = "https://api.eia.gov/v2/petroleum/pri/gnd/data/"
    params = {
        "api_key": api_key,
        "frequency": "weekly",
        "data[0]": "value",
        "facets[product][]": "EPD2D",
        "facets[duoarea][]": duoarea,
        "start": start,
        "end": end,
        "sort[0][column]": "period",
        "sort[0][direction]": "asc",
        "offset": 0,
        "length": 5000,
    }
    r = _get_no_proxy(url, params=params, timeout=timeout)
    r.raise_for_status()
    rows = r.json().get("response", {}).get("data", []) or []
    if not rows:
        return pd.DataFrame(columns=["period", "duoarea", "value", "period_dt", "value_num"])
    df = pd.DataFrame(rows)
    df["duoarea"] = duoarea
    df["period_dt"] = pd.to_datetime(df["period"], errors="coerce")
    df["value_num"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna(subset=["period_dt", "value_num"])


def ensure_diesel_cache(
    move_date_min: datetime,
    move_date_max: datetime,
    *,
    api_key_path: Path | str = EIA_KEY,
    prefer_duoarea: str = "STX",
    history_path: Path = DIESEL_HISTORY,
) -> pd.DataFrame:
    """Return diesel history covering [move_date_min, move_date_max], fetching missing weeks from EIA."""
    hist = load_diesel_history(history_path)
    start = (move_date_min - timedelta(days=21)).strftime("%Y-%m-%d")
    end = (move_date_max + timedelta(days=21)).strftime("%Y-%m-%d")

    key = Path(api_key_path).read_text(encoding="utf-8").strip()
    if not key:
        return hist

    for area in (prefer_duoarea, "NUS"):
        sub = hist[hist["duoarea"] == area] if not hist.empty and "duoarea" in hist.columns else hist.iloc[:0]
        need_fetch = sub.empty
        if not sub.empty:
            cached_min = sub["period_dt"].min()
            cached_max = sub["period_dt"].max()
            need_fetch = pd.to_datetime(start) < cached_min or pd.to_datetime(end) > cached_max
        if need_fetch:
            try:
                fetched = fetch_weekly_diesel_range(key, start, end, duoarea=area)
                if not fetched.empty:
                    hist = pd.concat([hist, fetched], ignore_index=True)
                    save_diesel_history(hist, history_path)
            except requests.RequestException:
                continue
        if area == prefer_duoarea and not hist[hist.get("duoarea", pd.Series()) == area].empty if "duoarea" in hist.columns else not hist.empty:
            break
    return hist


def lookup_diesel_for_date(
    move_date: datetime,
    *,
    history_path: Path = DIESEL_HISTORY,
    prefer_duoarea: str = "STX",
) -> Optional[float]:
    hist = load_diesel_history(history_path)
    if hist.empty:
        return None
    for area in (prefer_duoarea, "NUS"):
        sub = hist[hist["duoarea"] == area].sort_values("period_dt") if "duoarea" in hist.columns else hist.sort_values("period_dt")
        if sub.empty:
            continue
        sub = sub[sub["period_dt"] <= pd.Timestamp(move_date)]
        if not sub.empty:
            return float(sub.iloc[-1]["value_num"])
    return None


def latest_national_diesel_usd_per_gal(
    api_key_path: Path | str,
    *,
    timeout: int = 30,
) -> Tuple[float, str]:
    key = Path(api_key_path).read_text(encoding="utf-8").strip()
    if not key:
        raise ValueError("EIA key file is empty")

    hist = load_diesel_history()
    nat = hist[hist["duoarea"] == "NUS"].sort_values("period_dt") if not hist.empty and "duoarea" in hist.columns else hist
    if not nat.empty:
        row = nat.iloc[-1]
        return float(row["value_num"]), str(row["period"])

    url = "https://api.eia.gov/v2/petroleum/pri/gnd/data/"
    params = {
        "api_key": key,
        "frequency": "weekly",
        "data[0]": "value",
        "facets[product][]": "EPD2D",
        "facets[duoarea][]": "NUS",
        "sort[0][column]": "period",
        "sort[0][direction]": "desc",
        "offset": 0,
        "length": 1,
    }
    r = _get_no_proxy(url, params=params, timeout=timeout)
    r.raise_for_status()
    rows = r.json().get("response", {}).get("data", []) or []
    if not rows:
        raise ValueError("EIA returned no national diesel rows (NUS/EPD2D).")
    row = rows[0]
    val = float(row["value"])
    period = str(row.get("period", ""))
    new_row = pd.DataFrame([{"period": period, "duoarea": "NUS", "value": val, "period_dt": period, "value_num": val}])
    save_diesel_history(pd.concat([hist, new_row], ignore_index=True))
    return val, period
