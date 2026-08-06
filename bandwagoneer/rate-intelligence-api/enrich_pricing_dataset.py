#!/usr/bin/env python3
"""
Deterministic end-to-end enrichment pipeline for pricing data.

Workflow:
1) Build `type_clean` in Safercar data from BODY_STYLE and VEHICLE_TYPE rules.
2) Deduplicate Safercar on (MAKE, MODEL, type_clean), preferring non-missing/higher MAX_GROSS_WEIGHT.
3) Standardize pricing make/model via Safercar matching; merge `type_clean` and `max_gross_weight` (from Safercar).
4) Fill missing pricing `type_clean` from `type_missing.xlsx` mapping (if provided).
5) Infer remaining missing pricing `type_clean` via deterministic make/model matching + keyword fallback.
6) Add RUCA exact codes to:
   - origin_urbanicity from Origin ZIP
   - destination_urbanicity from Dest ZIP
   with ZIP fallback from Search origin/dest ZIP when not found.
7) Add `origin_lat`, `origin_lon`, `dest_lat`, `dest_lon` from the npm `zipcodes`
   dataset (see `zip_latlon.py`; cached locally, no Nominatim).
8) Add weekly diesel `fuel_cost` from EIA API for the move week.
9) Add adjusted pricing columns:
   - `adj_price` = Price / total cars moved
   - `adj_ppm` = PPM / total cars moved
   where total cars moved = 1 + parsed `N additional` (e.g., +3 -> 4 total).

All logic is rule-based and programmatic (no chat/manual decisions).
"""

from __future__ import annotations

import argparse
import time
import re
import numpy as np
from dataclasses import dataclass
from datetime import timedelta
from difflib import SequenceMatcher
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import requests

from zip_latlon import load_zipcodes_dict
from eia_diesel import ensure_diesel_cache, load_diesel_history
from paths import EIA_KEY, RUCA, SAFERCAR, TYPE_MISSING, ZIP_CACHE

VALID_TYPE_CLEAN = {"sedan", "suv", "pickup", "truck", "van", "minivan", "other"}

NON_VEHICLE_RE = re.compile(
    r"\b(atv|boat|motorcycle|trailer|rv|tractor|dozer|excavator|bulldozer|forklift|"
    r"container|\d+\s?ft|foot\b|pod)\b",
    re.IGNORECASE,
)


def coerce_zip_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for col in ["Search origin ZIP", "Search dest ZIP", "Origin ZIP", "Dest ZIP"]:
        if col in out.columns:
            out[col] = out[col].map(lambda z: zip5(z) if pd.notna(z) and str(z).strip() else "")
    return out


def reject_junk_rows(pricing: pd.DataFrame) -> pd.DataFrame:
    mk = pricing.get("Vehicle make", pd.Series("", index=pricing.index)).astype(str)
    md = pricing.get("Vehicle model", pd.Series("", index=pricing.index)).astype(str)
    combined = (mk + " " + md).str.upper()
    mask = ~combined.str.contains(NON_VEHICLE_RE, na=False)
    dropped = (~mask).sum()
    if dropped:
        print(f"  junk-row rejection: dropped {dropped} non-vehicle rows")
    return pricing.loc[mask].copy()


def log_enrichment_coverage(pricing: pd.DataFrame) -> dict[str, float]:
    lat_cov = pricing["origin_lat"].notna().mean() if "origin_lat" in pricing.columns else 0.0
    type_cov = (pricing.get("type_clean", pd.Series()) != "other").mean() if "type_clean" in pricing.columns else 0.0
    fuel_cov = pricing["fuel_cost"].notna().mean() if "fuel_cost" in pricing.columns else 0.0
    stats = {"lat_lon_pct": float(lat_cov), "type_clean_pct": float(type_cov), "fuel_cost_pct": float(fuel_cov)}
    print(
        f"  enrichment coverage: lat/lon={stats['lat_lon_pct']:.1%} "
        f"type={stats['type_clean_pct']:.1%} fuel={stats['fuel_cost_pct']:.1%}"
    )
    return stats


def norm_text(value: object) -> str:
    if pd.isna(value):
        return ""
    s = str(value).upper().strip()
    s = re.sub(r"[^A-Z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def zip5(value: object) -> str:
    if pd.isna(value):
        return ""
    s = str(value).strip()
    if re.fullmatch(r"\d+\.0", s):
        s = s.split(".")[0]
    s = "".join(ch for ch in s if ch.isdigit())
    if not s:
        return ""
    return s[-5:].zfill(5)


def safercar_type_clean(body_style: object, vehicle_type: object) -> str:
    b = norm_text(body_style).lower()
    v = norm_text(vehicle_type).lower()
    txt = f"{b} {v}".strip()

    # User-specified overrides
    if b == "sw":
        return "suv"
    if b == "5 hb":
        return "suv"
    if b in {"4 dr", "2 dr"} and v == "mpv":
        return "suv"
    if b == "c" and v == "mpv":
        return "sedan"
    if b == "pv" and v == "bus":
        return "van"
    if b in {"4dr", "4 dr"} and v == "4 dr":
        return "sedan"
    if b == "cv" and v == "":
        return "van"

    # Core precedence logic
    if ("sport utility" in txt) or ("suv" in b) or ("extended suv" in b) or (v == "suv"):
        return "suv"
    if ("pickup" in txt) or b.startswith("pu/") or (" cab" in b):
        return "pickup"
    if "truck" in txt:
        return "truck"
    if "van" in b:
        return "van"
    if ("minivan" in txt) or (v == "mpv"):
        return "minivan"

    passenger_markers = {
        "pc",
        "mini passenger car",
        "compact passenger car",
        "light passenger car",
        "medium passenger car",
        "heavy passenger car",
    }
    passenger_body_markers = {
        "4 dr",
        "2 dr",
        "4dr",
        "4-dr",
        "4-dr w/sab",
        "3 dr",
        "c",
        "5 hb",
        "3 hb",
        "sw",
        "wagon",
    }
    if v in passenger_markers or b in passenger_body_markers:
        return "sedan"

    if "van" in txt:
        return "van"
    return "other"


def impute_max_gross_weight_prefix_siblings(df: pd.DataFrame) -> pd.DataFrame:
    """
    Fill missing MAX_GROSS_WEIGHT from longer model strings under the same make.

    Example: after normalization, "F 150" may have no weight while "F 150 REGULAR CAB"
    does. Any row whose MODEL_N starts with ``{short} + " "`` supplies a weight; we
    use the median of those positive values (reduces outlier BEV/HEV maxima).
    """
    if "MAX_GROSS_WEIGHT" not in df.columns or "MAKE_N" not in df.columns or "MODEL_N" not in df.columns:
        return df
    df = df.copy()
    w = pd.to_numeric(df["MAX_GROSS_WEIGHT"], errors="coerce")
    mns = df["MODEL_N"].fillna("").astype(str)
    mks = df["MAKE_N"]
    for mk in mks.dropna().unique():
        if str(mk).strip() == "":
            continue
        sub_idx = df.index[mks == mk]
        for idx in sub_idx:
            if pd.notna(w.loc[idx]) and float(w.loc[idx]) > 0:
                continue
            mdl = mns.loc[idx]
            if len(mdl) < 2:
                continue
            pref = mdl + " "
            oix = [j for j in sub_idx if j != idx and str(mns.loc[j]).startswith(pref)]
            if not oix:
                continue
            wvals = pd.to_numeric(df.loc[oix, "MAX_GROSS_WEIGHT"], errors="coerce")
            wvals = wvals[wvals > 0]
            if wvals.empty:
                continue
            med = float(wvals.median())
            if pd.notna(med) and med > 0:
                w.loc[idx] = med
    df["MAX_GROSS_WEIGHT"] = w
    return df


def prepare_safercar(safercar_path: Path) -> pd.DataFrame:
    df = pd.read_csv(safercar_path)
    required = {"MAKE", "MODEL"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Safercar missing required columns: {sorted(missing)}")

    if "type_clean" not in df.columns:
        if not {"BODY_STYLE", "VEHICLE_TYPE"}.issubset(df.columns):
            raise ValueError("Safercar needs BODY_STYLE and VEHICLE_TYPE to derive type_clean")
        df["type_clean"] = [safercar_type_clean(b, v) for b, v in zip(df["BODY_STYLE"], df["VEHICLE_TYPE"])]
    else:
        tc = df["type_clean"].astype(str).str.strip().str.lower()
        needs_rebuild = (~tc.isin(VALID_TYPE_CLEAN)).any()
        if needs_rebuild and {"BODY_STYLE", "VEHICLE_TYPE"}.issubset(df.columns):
            df["type_clean"] = [safercar_type_clean(b, v) for b, v in zip(df["BODY_STYLE"], df["VEHICLE_TYPE"])]
        else:
            df["type_clean"] = tc.where(tc.isin(VALID_TYPE_CLEAN), "other")

    # Normalize make/model first so prefix rules align (F-150 vs F-150 REGULAR CAB)
    df["MAKE_N"] = df["MAKE"].map(norm_text)
    df["MODEL_N"] = df["MODEL"].map(norm_text)
    df["type_clean"] = df["type_clean"].astype(str).str.strip().str.lower()
    if "MAX_GROSS_WEIGHT" not in df.columns:
        df["MAX_GROSS_WEIGHT"] = pd.NA
    df = impute_max_gross_weight_prefix_siblings(df)

    # Deduplicate by MAKE, MODEL, type_clean with weight priority if available
    keys = ["MAKE", "MODEL", "type_clean"]
    if "MAX_GROSS_WEIGHT" in df.columns:
        work = df.copy()
        work["_weight_missing"] = work["MAX_GROSS_WEIGHT"].isna()
        work["_weight_num"] = pd.to_numeric(work["MAX_GROSS_WEIGHT"], errors="coerce")
        work = work.sort_values(
            by=keys + ["_weight_missing", "_weight_num"],
            ascending=[True, True, True, True, False],
            kind="mergesort",
        )
        df = work.drop_duplicates(subset=keys, keep="first").drop(columns=["_weight_missing", "_weight_num"])
    else:
        df = df.drop_duplicates(subset=keys, keep="first")

    df = df[(df["MAKE_N"] != "") & (df["MODEL_N"] != "")]
    return df


def model_score(a: object, b: object) -> float:
    na, nb = norm_text(a), norm_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if na in nb or nb in na:
        return 0.92
    ta, tb = set(na.split()), set(nb.split())
    jac = (len(ta & tb) / len(ta | tb)) if (ta and tb) else 0.0
    seq = SequenceMatcher(None, na, nb).ratio()
    return max(jac, seq * 0.9)


@dataclass
class SaferLookup:
    by_make: Dict[str, List[dict]]
    all_makes: List[str]
    safer: pd.DataFrame


def build_lookup(safer_df: pd.DataFrame) -> SaferLookup:
    by_make: Dict[str, List[dict]] = {}
    for mk, grp in safer_df.groupby("MAKE_N", sort=False):
        by_make[mk] = (
            grp[["MODEL", "MODEL_N", "type_clean", "MAKE", "MAX_GROSS_WEIGHT"]]
            .drop_duplicates()
            .to_dict("records")
        )
    return SaferLookup(by_make=by_make, all_makes=list(by_make.keys()), safer=safer_df)


def max_gross_for_match(lookup: SaferLookup, mk: str, model_n: str, type_val: str) -> Optional[float]:
    """Max Safercar MAX_GROSS_WEIGHT for this make/model, preferring type_clean==type_val when set."""
    if "MAX_GROSS_WEIGHT" not in lookup.safer.columns:
        return None
    t = (type_val or "").strip().lower()
    mdl = (model_n or "").strip()

    def _positive_median(sframe: pd.DataFrame) -> Optional[float]:
        w = pd.to_numeric(sframe["MAX_GROSS_WEIGHT"], errors="coerce")
        w = w[w > 0]
        if w.empty:
            return None
        m = w.median()
        return float(m) if pd.notna(m) else None

    sp = lookup.safer[(lookup.safer["MAKE_N"] == mk) & (lookup.safer["MODEL_N"] == mdl)]
    if not sp.empty:
        if t:
            tmatch = sp[sp["type_clean"].astype(str).str.strip().str.lower() == t]
            if not tmatch.empty:
                sp = tmatch
        got = _positive_median(sp)
        if got is not None:
            return got

    # No weight on exact MODEL_N: use longer model variants (e.g. F 150 -> F 150 REGULAR CAB)
    sp_all = lookup.safer[lookup.safer["MAKE_N"] == mk]
    if t:
        tmatch2 = sp_all[sp_all["type_clean"].astype(str).str.strip().str.lower() == t]
        if not tmatch2.empty:
            sp_all = tmatch2
    if len(mdl) >= 2:
        pref = mdl + " "
        sib = sp_all[sp_all["MODEL_N"].astype(str).str.startswith(pref)]
        got = _positive_median(sib)
        if got is not None:
            return got
    return None


def make_candidates(raw_make: object, raw_model: object, lookup: SaferLookup) -> Dict[str, float]:
    rm = norm_text(raw_make)
    rmod = norm_text(raw_model)
    cands: Dict[str, float] = {}
    aliases = {
        "TOYT": "TOYOTA",
        "CHEVY": "CHEVROLET",
        "MERC": "MERCEDES BENZ",
        "M BENZ": "MERCEDES BENZ",
        "BENZ": "MERCEDES BENZ",
        "VW": "VOLKSWAGEN",
        "LINC": "LINCOLN",
        "HYUND": "HYUNDAI",
    }
    if rm in aliases:
        ali = norm_text(aliases[rm])
        if ali in lookup.by_make:
            cands[ali] = max(cands.get(ali, 0.0), 0.98)
    if rm in lookup.by_make:
        cands[rm] = max(cands.get(rm, 0.0), 1.0)
    if rm:
        for mk in lookup.all_makes:
            if mk == rm:
                continue
            if len(rm) >= 3 and (mk.startswith(rm) or rm.startswith(mk)):
                cands[mk] = max(cands.get(mk, 0.0), 0.86)
            elif len(rm) >= 4 and rm in mk:
                cands[mk] = max(cands.get(mk, 0.0), 0.8)
    if rmod:
        for mk in lookup.all_makes:
            if len(mk) >= 4 and mk in rmod:
                cands[mk] = max(cands.get(mk, 0.0), 0.9)
    if not cands and rm:
        best, best_score = "", 0.0
        for mk in lookup.all_makes:
            s = SequenceMatcher(None, rm, mk).ratio()
            if s > best_score:
                best_score, best = s, mk
        if best and best_score >= 0.62:
            cands[best] = best_score * 0.9
    return cands


def choose_type(type_vals: List[str], existing_vehicle_type: object) -> str:
    vals = [v for v in dict.fromkeys(type_vals) if v]
    if not vals:
        return ""
    if len(vals) == 1:
        return vals[0]
    vt = norm_text(existing_vehicle_type).lower()
    for v in vals:
        if v in vt:
            return v
    for pref in ["suv", "pickup", "truck", "van", "minivan", "sedan", "other"]:
        if pref in vals:
            return pref
    return vals[0]


def match_pricing_row(
    raw_make: object, raw_model: object, vehicle_type: object, lookup: SaferLookup
) -> Tuple[str, str, str, Optional[float]]:
    cands = make_candidates(raw_make, raw_model, lookup)
    if not cands:
        return "", "", "", None

    best = None
    best_total = -1.0
    for mk, mk_score in cands.items():
        models = lookup.by_make.get(mk, [])
        if not models:
            continue
        row_best = None
        row_best_model_score = -1.0
        for rec in models:
            s = model_score(raw_model, rec["MODEL_N"])
            if s > row_best_model_score:
                row_best_model_score = s
                row_best = rec
        total = (mk_score * 0.45) + (row_best_model_score * 0.55)
        if total > best_total:
            best_total = total
            best = (mk, row_best, row_best_model_score, mk_score)

    if best is None:
        return "", "", "", None

    mk, rec, mod_sc, mk_sc = best
    if not (mod_sc >= 0.66 or (mod_sc >= 0.52 and mk_sc >= 0.84)):
        return "", "", "", None

    same_pair = lookup.safer[(lookup.safer["MAKE_N"] == mk) & (lookup.safer["MODEL_N"] == rec["MODEL_N"])]
    type_val = choose_type(same_pair["type_clean"].tolist(), vehicle_type)
    mgw = max_gross_for_match(lookup, mk, rec["MODEL_N"], type_val)
    return rec["MAKE"], rec["MODEL"], type_val, mgw


def apply_type_missing_mapping(pricing: pd.DataFrame, type_missing_path: Path | None) -> pd.DataFrame:
    if type_missing_path is None or not type_missing_path.exists():
        return pricing
    mapping = pd.read_excel(type_missing_path)
    if not {"Vehicle type", "type_clean"}.issubset(mapping.columns):
        return pricing
    m = mapping.copy()
    m["vt_norm"] = m["Vehicle type"].astype(str).str.strip().str.lower()
    m["tc_norm"] = m["type_clean"].astype(str).str.strip().str.lower()
    vt_to_tc = dict(zip(m["vt_norm"], m["tc_norm"]))

    miss = pricing["type_clean"].isna() | (pricing["type_clean"].astype(str).str.strip() == "")
    vt_norm = pricing["Vehicle type"].fillna("").astype(str).str.strip().str.lower()
    fill_vals = vt_norm.map(vt_to_tc)
    pricing.loc[miss, "type_clean"] = fill_vals[miss].where(fill_vals[miss].notna(), pricing.loc[miss, "type_clean"])
    return pricing


def infer_missing_type_clean(pricing: pd.DataFrame, lookup: SaferLookup) -> pd.DataFrame:
    miss = pricing["type_clean"].isna() | (pricing["type_clean"].astype(str).str.strip() == "")
    if not miss.any():
        return pricing

    by_make = lookup.by_make
    all_makes = lookup.all_makes
    aliases = {
        "TOYT": "TOYOTA",
        "LINC": "LINCOLN",
        "CHEVY": "CHEVROLET",
        "MERC": "MERCEDES BENZ",
        "VW": "VOLKSWAGEN",
        "HYUND": "HYUNDAI",
    }
    model_make_hints = {
        "COROLLA": "TOYOTA",
        "CAMRY": "TOYOTA",
        "RAV4": "TOYOTA",
        "TUNDRA": "TOYOTA",
        "TACOMA": "TOYOTA",
        "4RUNNER": "TOYOTA",
        "SIENNA": "TOYOTA",
        "F150": "FORD",
        "F 150": "FORD",
        "F250": "FORD",
        "F 250": "FORD",
        "TRANSIT": "FORD",
        "SILVERADO": "CHEVROLET",
        "SUBURBAN": "CHEVROLET",
        "TAHOE": "CHEVROLET",
        "SIERRA": "GMC",
        "WRANGLER": "JEEP",
        "CHEROKEE": "JEEP",
        "CIVIC": "HONDA",
        "ACCORD": "HONDA",
        "ROGUE": "NISSAN",
        "MURANO": "NISSAN",
        "FORESTER": "SUBARU",
        "TUCSON": "HYUNDAI",
        "SANTA FE": "HYUNDAI",
        "CORSAIR": "LINCOLN",
        "NAUTILUS": "LINCOLN",
        "AVIATOR": "LINCOLN",
    }

    kw_pickup = [r"\bF ?1?50\b", r"\bF ?2?50\b", r"\bTACOMA\b", r"\bTUNDRA\b", r"\bSIERRA\b", r"\bSILVERADO\b", r"\bRAM\b", r"\bPICKUP\b"]
    kw_van = [r"\bTRANSIT\b", r"\bSPRINTER\b", r"\bODYSSEY\b", r"\bSIENNA\b", r"\bCARAVAN\b", r"\bPACIFICA\b", r"\bVAN\b"]
    kw_suv = [r"\bRAV4\b", r"\bCR ?V\b", r"\bROGUE\b", r"\bMURANO\b", r"\bFORESTER\b", r"\bWRANGLER\b", r"\bCHEROKEE\b", r"\bTAHOE\b", r"\bSUBURBAN\b", r"\bEXPLORER\b", r"\bTUCSON\b", r"\bSANTA FE\b", r"\bSUV\b"]
    kw_sedan = [r"\bCOROLLA\b", r"\bCAMRY\b", r"\bCIVIC\b", r"\bACCORD\b", r"\bALTIMA\b", r"\bSENTRA\b", r"\bELANTRA\b", r"\bSONATA\b", r"\bMALIBU\b", r"\bSEDAN\b", r"\bCOUPE\b"]

    def infer_make(raw_make: object, model_norm: str) -> str:
        rm = norm_text(raw_make)
        if rm in aliases:
            rm = norm_text(aliases[rm])
        if rm in by_make:
            return rm
        for token, mk in model_make_hints.items():
            if token in model_norm:
                return norm_text(mk)
        cands = []
        if rm:
            for mk in all_makes:
                sc = 0.0
                if mk.startswith(rm) or rm.startswith(mk):
                    sc = 0.86
                elif len(rm) >= 4 and rm in mk:
                    sc = 0.8
                else:
                    s = SequenceMatcher(None, rm, mk).ratio()
                    if s >= 0.72:
                        sc = s * 0.85
                if sc > 0:
                    cands.append((sc, mk))
        if cands:
            cands.sort(reverse=True)
            return cands[0][1]
        return ""

    def infer_type_and_weight(raw_make: object, raw_model: object) -> Tuple[str, Optional[float]]:
        mn = norm_text(raw_model)
        if not mn:
            return "other", None
        mk = infer_make(raw_make, mn)
        if mk and mk in by_make:
            best_sc = 0.0
            best_recs: List[dict] = []
            for rec in by_make[mk]:
                sm = rec["MODEL_N"]
                if mn == sm:
                    sc = 1.0
                elif mn in sm or sm in mn:
                    sc = 0.93
                else:
                    ta, tb = set(mn.split()), set(sm.split())
                    jac = (len(ta & tb) / len(ta | tb)) if (ta and tb) else 0
                    seq = SequenceMatcher(None, mn, sm).ratio()
                    sc = max(jac, seq * 0.9)
                if sc > best_sc:
                    best_sc = sc
                    best_recs = [rec]
                elif abs(sc - best_sc) < 1e-9:
                    best_recs.append(rec)
            if best_sc >= 0.66:
                tlist = [str(r.get("type_clean", "")).strip().lower() for r in best_recs]
                chosen = choose_type(tlist, "")
                tmatch = [r for r in best_recs if str(r.get("type_clean", "")).strip().lower() == chosen]
                pool = tmatch or best_recs
                wvals = [pd.to_numeric(r.get("MAX_GROSS_WEIGHT"), errors="coerce") for r in pool]
                wvals2 = [float(x) for x in wvals if pd.notna(x)]
                w = max(wvals2) if wvals2 else None
                return chosen, w

        for pat in kw_pickup:
            if re.search(pat, mn):
                return "pickup", None
        for pat in kw_van:
            if re.search(pat, mn):
                return "van", None
        for pat in kw_suv:
            if re.search(pat, mn):
                return "suv", None
        for pat in kw_sedan:
            if re.search(pat, mn):
                return "sedan", None
        if re.search(r"\b(ATV|BOAT|MOTORCYCLE|TRAILER|RV|TRACTOR|DOZER|EXCAVATOR|BULLDOZER|FORKLIFT)\b", mn):
            return "other", None
        return "other", None

    sub = pricing.loc[miss, ["Vehicle make", "Vehicle model"]].fillna("")
    inferred = [infer_type_and_weight(r["Vehicle make"], r["Vehicle model"]) for _, r in sub.iterrows()]
    pricing.loc[miss, "type_clean"] = [p[0] for p in inferred]
    pricing.loc[miss, "max_gross_weight"] = [p[1] if p[1] is not None else np.nan for p in inferred]
    pricing["type_clean"] = pricing["type_clean"].astype(str).str.strip().str.lower().where(
        pricing["type_clean"].astype(str).str.strip().str.lower().isin(VALID_TYPE_CLEAN),
        "other",
    )
    return pricing


def apply_ruca(pricing: pd.DataFrame, ruca_path: Path) -> pd.DataFrame:
    ruca = pd.read_csv(ruca_path)
    if not {"ZIPCode", "PrimaryRUCA"}.issubset(ruca.columns):
        raise ValueError("RUCA file must include ZIPCode and PrimaryRUCA")

    ruca["zip5"] = ruca["ZIPCode"].map(zip5)
    ruca["PrimaryRUCA_num"] = pd.to_numeric(ruca["PrimaryRUCA"], errors="coerce")
    zip_to_ruca = (
        ruca[ruca["zip5"] != ""][["zip5", "PrimaryRUCA_num"]]
        .drop_duplicates(subset=["zip5"])
        .set_index("zip5")["PrimaryRUCA_num"]
        .to_dict()
    )

    origin_zip = pricing["Origin ZIP"].map(zip5)
    dest_zip = pricing["Dest ZIP"].map(zip5)
    pricing["origin_urbanicity"] = origin_zip.map(zip_to_ruca)
    pricing["destination_urbanicity"] = dest_zip.map(zip_to_ruca)

    origin_missing = pricing["origin_urbanicity"].isna()
    dest_missing = pricing["destination_urbanicity"].isna()
    pricing.loc[origin_missing, "Origin ZIP"] = pricing.loc[origin_missing, "Search origin ZIP"]
    pricing.loc[dest_missing, "Dest ZIP"] = pricing.loc[dest_missing, "Search dest ZIP"]

    origin_zip2 = pricing["Origin ZIP"].map(zip5)
    dest_zip2 = pricing["Dest ZIP"].map(zip5)
    pricing["origin_urbanicity"] = origin_zip2.map(zip_to_ruca)
    pricing["destination_urbanicity"] = dest_zip2.map(zip_to_ruca)

    for col in ["origin_urbanicity", "destination_urbanicity"]:
        pricing[col] = pricing[col].apply(lambda x: "" if pd.isna(x) else (str(int(x)) if float(x).is_integer() else str(x)))
    return pricing


def apply_zip_lat_lon(
    pricing: pd.DataFrame,
    *,
    cache_path: Path | None = None,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """Add origin/dest lat-lon from npm zipcodes data (after RUCA ZIP resolution)."""
    zip_data = load_zipcodes_dict(cache_path=cache_path, force_refresh=force_refresh)
    oz = pricing["Origin ZIP"].map(zip5)
    dz = pricing["Dest ZIP"].map(zip5)
    uniq = {z for z in pd.concat([oz, dz]).tolist() if z}
    lat_by: Dict[str, float] = {}
    lon_by: Dict[str, float] = {}
    for z in uniq:
        entry = zip_data.get(z)
        if not entry or not isinstance(entry, dict):
            continue
        try:
            lat_by[z] = float(entry["latitude"])
            lon_by[z] = float(entry["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
    pricing["origin_lat"] = oz.map(lambda z: lat_by.get(z) if z else None)
    pricing["origin_lon"] = oz.map(lambda z: lon_by.get(z) if z else None)
    pricing["dest_lat"] = dz.map(lambda z: lat_by.get(z) if z else None)
    pricing["dest_lon"] = dz.map(lambda z: lon_by.get(z) if z else None)
    return pricing


def fetch_weekly_diesel(api_key: str, start: str, end: str, duoarea: str) -> pd.DataFrame:
    base = "https://api.eia.gov/v2/petroleum/pri/gnd/data/"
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
    js = None
    for attempt in range(3):
        try:
            resp = requests.get(base, params=params, timeout=60)
            resp.raise_for_status()
            js = resp.json()
            break
        except requests.RequestException:
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            return pd.DataFrame(columns=["period_dt", "value_num"])
    if js is None:
        return pd.DataFrame(columns=["period_dt", "value_num"])
    rows = js.get("response", {}).get("data", []) or []
    if not rows:
        return pd.DataFrame(columns=["period_dt", "value_num"])
    diesel = pd.DataFrame(rows)
    diesel["period_dt"] = pd.to_datetime(diesel["period"], errors="coerce")
    diesel["value_num"] = pd.to_numeric(diesel["value"], errors="coerce")
    diesel = diesel.dropna(subset=["period_dt", "value_num"])
    return diesel[["period_dt", "value_num"]].drop_duplicates("period_dt").sort_values("period_dt")


def apply_fuel_cost(pricing: pd.DataFrame, eia_key_path: Path, prefer_duoarea: str = "STX") -> pd.DataFrame:
    api_key = eia_key_path.read_text(encoding="utf-8").strip()
    if not api_key:
        raise ValueError("EIA key file is empty")

    if "Available / Delivery date" in pricing.columns:
        available_date = pd.to_datetime(pricing["Available / Delivery date"], errors="coerce")
    else:
        available_date = pd.Series(pd.NaT, index=pricing.index)
    posted_date = pd.to_datetime(pricing["Posted / Dispatch date"], errors="coerce")
    move_date = available_date.fillna(posted_date)
    if move_date.isna().all():
        pricing["fuel_cost"] = ""
        return pricing

    valid_moves = move_date.dropna()
    if not valid_moves.empty:
        ensure_diesel_cache(
            valid_moves.min().to_pydatetime(),
            valid_moves.max().to_pydatetime(),
            api_key_path=eia_key_path,
            prefer_duoarea=prefer_duoarea,
        )

    lookup = load_diesel_history()
    if lookup.empty:
        lookup = fetch_weekly_diesel(
            api_key=api_key,
            start=(move_date.min() - timedelta(days=21)).strftime("%Y-%m-%d"),
            end=(move_date.max() + timedelta(days=21)).strftime("%Y-%m-%d"),
            duoarea=prefer_duoarea,
        )
    if lookup.empty and prefer_duoarea != "NUS":
        lookup = fetch_weekly_diesel(
            api_key=api_key,
            start=(move_date.min() - timedelta(days=21)).strftime("%Y-%m-%d"),
            end=(move_date.max() + timedelta(days=21)).strftime("%Y-%m-%d"),
            duoarea="NUS",
        )
    if lookup.empty:
        pricing["fuel_cost"] = ""
        return pricing

    area_lookup = lookup[lookup["duoarea"] == prefer_duoarea] if "duoarea" in lookup.columns else lookup
    if area_lookup.empty:
        area_lookup = lookup[lookup["duoarea"] == "NUS"] if "duoarea" in lookup.columns else lookup

    work = pricing.copy().reset_index(drop=True)
    work["_row_id"] = range(len(work))
    work["move_date"] = pd.to_datetime(move_date, errors="coerce").astype("datetime64[ns]")
    area_sorted = area_lookup.sort_values("period_dt").copy()
    area_sorted["period_dt"] = pd.to_datetime(area_sorted["period_dt"], errors="coerce").astype("datetime64[ns]")
    work = work.sort_values("move_date")
    merged = pd.merge_asof(work, area_sorted, left_on="move_date", right_on="period_dt", direction="backward")
    merged = merged.sort_values("_row_id")
    pricing["fuel_cost"] = merged["value_num"].round(3).to_numpy()
    return pricing


def apply_adjusted_pricing(pricing: pd.DataFrame) -> pd.DataFrame:
    def parse_additional(v: object) -> int:
        if pd.isna(v):
            return 0
        s = str(v).strip()
        if s == "":
            return 0
        m = re.search(r"-?\d+", s)
        if not m:
            return 0
        return max(int(m.group(0)), 0)

    additional = pricing["N additional"].map(parse_additional) if "N additional" in pricing.columns else pd.Series(0, index=pricing.index)
    total_cars = 1 + additional
    total_cars = total_cars.where(total_cars > 0, 1)

    price_num = pd.to_numeric(pricing["Price"], errors="coerce") if "Price" in pricing.columns else pd.Series(pd.NA, index=pricing.index)
    ppm_num = pd.to_numeric(pricing["PPM"], errors="coerce") if "PPM" in pricing.columns else pd.Series(pd.NA, index=pricing.index)

    pricing["adj_price"] = (price_num / total_cars).round(4)
    pricing["adj_ppm"] = (ppm_num / total_cars).round(6)
    return pricing


def enrich_pricing(
    pricing_path: Path,
    safercar_path: Path,
    ruca_path: Path,
    eia_key_path: Path,
    output_path: Path,
    type_missing_path: Path | None,
    *,
    zip_cache_path: Path | None = None,
    zip_force_refresh: bool = False,
) -> None:
    pricing = pd.read_excel(pricing_path)
    pricing = coerce_zip_columns(pricing)
    pricing = reject_junk_rows(pricing)
    required_pricing_cols = {"Vehicle make", "Vehicle model", "Vehicle type", "Origin ZIP", "Dest ZIP", "Search origin ZIP", "Search dest ZIP"}
    missing = required_pricing_cols - set(pricing.columns)
    if missing:
        raise ValueError(f"Pricing dataset missing columns: {sorted(missing)}")

    # Allow idempotent reruns by removing previously generated enrichment columns.
    rerun_cols = [
        "vehicle_make_std",
        "vehicle_model_std",
        "type_clean",
        "max_gross_weight",
        "origin_urbanicity",
        "destination_urbanicity",
        "origin_lat",
        "origin_lon",
        "dest_lat",
        "dest_lon",
        "fuel_cost",
        "adj_price",
        "adj_ppm",
    ]
    drop_existing = [c for c in rerun_cols if c in pricing.columns]
    if drop_existing:
        pricing = pricing.drop(columns=drop_existing)

    safer = prepare_safercar(safercar_path)
    lookup = build_lookup(safer)

    key_cols = ["Vehicle make", "Vehicle model", "Vehicle type"]
    uniq = pricing[key_cols].fillna("").drop_duplicates().copy()
    matches = [match_pricing_row(r["Vehicle make"], r["Vehicle model"], r["Vehicle type"], lookup) for _, r in uniq.iterrows()]
    uniq["vehicle_make_std"] = [m[0] for m in matches]
    uniq["vehicle_model_std"] = [m[1] for m in matches]
    uniq["type_clean"] = [m[2] for m in matches]
    uniq["max_gross_weight"] = [m[3] if m[3] is not None else np.nan for m in matches]
    pricing = pricing.merge(uniq, on=key_cols, how="left")

    pricing = apply_type_missing_mapping(pricing, type_missing_path)
    pricing = infer_missing_type_clean(pricing, lookup)
    pricing = apply_ruca(pricing, ruca_path)
    pricing = apply_zip_lat_lon(pricing, cache_path=zip_cache_path, force_refresh=zip_force_refresh)
    pricing = apply_fuel_cost(pricing, eia_key_path, prefer_duoarea="STX")
    pricing = apply_adjusted_pricing(pricing)
    log_enrichment_coverage(pricing)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pricing.to_excel(output_path, index=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Deterministic pricing data enrichment pipeline.")
    parser.add_argument("--pricing", default="pricing_dataset.xlsx", help="Input pricing workbook path")
    parser.add_argument("--safercar", default=str(SAFERCAR), help="Input Safercar CSV path")
    parser.add_argument("--ruca", default=str(RUCA), help="Input RUCA CSV path")
    parser.add_argument("--eia-key", default=str(EIA_KEY), help="File containing EIA API key")
    parser.add_argument("--type-missing", default=str(TYPE_MISSING), help="Optional Vehicle type -> type_clean mapping workbook")
    parser.add_argument("--zip-cache", default=str(ZIP_CACHE), help="Path to zipcodes npm JSON cache (default: zip_latlon default)")
    parser.add_argument("--zip-force-refresh", action="store_true", help="Re-download npm zipcodes dataset into cache")
    parser.add_argument("--output", default="pricing_dataset_enriched.xlsx", help="Output workbook path")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    type_missing_path = Path(args.type_missing)
    zip_cache = Path(args.zip_cache) if str(args.zip_cache).strip() else None
    enrich_pricing(
        pricing_path=Path(args.pricing),
        safercar_path=Path(args.safercar),
        ruca_path=Path(args.ruca),
        eia_key_path=Path(args.eia_key),
        output_path=Path(args.output),
        type_missing_path=type_missing_path if type_missing_path.exists() else None,
        zip_cache_path=zip_cache,
        zip_force_refresh=bool(args.zip_force_refresh),
    )
    print(f"Enrichment complete: {args.output}")


if __name__ == "__main__":
    main()
