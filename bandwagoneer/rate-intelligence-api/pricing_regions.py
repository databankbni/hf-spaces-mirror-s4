"""US auto-transport region lookup, distance bands, and CH bias corrections."""

from __future__ import annotations

from typing import Optional

# State -> region (aligned with pricing analysis report buckets)
STATE_TO_REGION: dict[str, str] = {
    "ME": "Northeast",
    "NH": "Northeast",
    "VT": "Northeast",
    "MA": "Northeast",
    "RI": "Northeast",
    "CT": "Northeast",
    "NY": "Northeast",
    "NJ": "Northeast",
    "PA": "Northeast",
    "DE": "Southeast",
    "MD": "Southeast",
    "DC": "Southeast",
    "VA": "Southeast",
    "WV": "Southeast",
    "NC": "Southeast",
    "SC": "Southeast",
    "GA": "Southeast",
    "FL": "Southeast",
    "KY": "Southeast",
    "TN": "Southeast",
    "AL": "South Central",
    "MS": "South Central",
    "LA": "South Central",
    "AR": "South Central",
    "TX": "South Central",
    "OK": "South Central",
    "OH": "Midwest",
    "IN": "Midwest",
    "IL": "Midwest",
    "MI": "Midwest",
    "WI": "Midwest",
    "MN": "Midwest",
    "IA": "Midwest",
    "MO": "Midwest",
    "ND": "Midwest",
    "SD": "Midwest",
    "NE": "Midwest",
    "KS": "Midwest",
    "MT": "Mountain West",
    "WY": "Mountain West",
    "CO": "Mountain West",
    "ID": "Mountain West",
    "UT": "Mountain West",
    "AZ": "Southwest",
    "NM": "Southwest",
    "NV": "Southwest",
    "CA": "West",
    "WA": "Pacific Northwest",
    "OR": "Pacific Northwest",
    "AK": "Other",
    "HI": "Other",
}

REGION_ABBREV: dict[str, str] = {
    "Northeast": "NE",
    "Southeast": "SE",
    "South Central": "SC",
    "Midwest": "MW",
    "Mountain West": "MTW",
    "Southwest": "SW",
    "West": "W",
    "Pacific Northwest": "PNW",
    "Other": "O",
}

REGION_FROM_ABBREV = {v: k for k, v in REGION_ABBREV.items()}

# CarHauler247 regional bias correction (CH underestimates vs actual/SD)
CH_ORIGIN_BIAS_MULTIPLIER: dict[str, float] = {
    "Southeast": 1.27,
    "Southwest": 1.24,
    "South Central": 1.10,
    "Northeast": 1.10,
    "Midwest": 1.10,
    "Mountain West": 1.10,
    "West": 1.10,
    "Pacific Northwest": 0.94,
    "Other": 1.10,
}

DISTANCE_BANDS_DETAILED: tuple[tuple[str, float, float], ...] = (
    ("0-100", 0, 100),
    ("100-300", 100, 300),
    ("300-600", 300, 600),
    ("600-1000", 600, 1000),
    ("1000+", 1000, float("inf")),
)

DISTANCE_BANDS_SIMPLE: tuple[tuple[str, float, float], ...] = (
    ("short", 0, 300),
    ("medium", 300, 1000),
    ("long", 1000, float("inf")),
)

RURAL_RUCA_THRESHOLD = 7.0


def region_for_state(state: Optional[str]) -> str:
    if not state:
        return "Other"
    return STATE_TO_REGION.get(str(state).strip().upper(), "Other")


def region_abbrev(region: str) -> str:
    return REGION_ABBREV.get(region, "O")


def distance_band(miles: float, simple: bool = False) -> str:
    bands = DISTANCE_BANDS_SIMPLE if simple else DISTANCE_BANDS_DETAILED
    if miles is None or miles != miles or miles < 0:
        return "unknown"
    for name, lo, hi in bands:
        if lo <= miles < hi:
            return name
    return bands[-1][0]


def index_cell_key(
    origin_region: str,
    dest_region: str,
    miles: float,
    type_clean: str = "all",
    simple_band: bool = True,
) -> str:
    o = region_abbrev(origin_region)
    d = region_abbrev(dest_region)
    band = distance_band(miles, simple=simple_band)
    tc = (type_clean or "all").strip().lower()
    if tc not in {"sedan", "suv", "pickup", "truck", "van", "minivan"}:
        tc = "all"
    return f"{o}_{d}_{band}_{tc}"


def is_rural_urbanicity(urbanicity: Optional[str]) -> bool:
    if urbanicity is None or str(urbanicity).strip().lower() in {"", "unknown", "nan"}:
        return False
    try:
        return float(urbanicity) >= RURAL_RUCA_THRESHOLD
    except (TypeError, ValueError):
        return False
