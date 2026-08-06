"""
US ZIP code -> latitude/longitude using the same data as the npm `zipcodes` package.

Source: zipcodes v8.0.0 (codes.js inside the published tarball)
  https://www.npmjs.com/package/zipcodes

No Nominatim / OSM API. Data is downloaded once and cached on disk for reuse
(batch enrichment, live price queries).
"""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests

from paths import ZIP_CACHE

DEFAULT_CACHE_PATH = ZIP_CACHE
NPM_TGZ_URL = "https://registry.npmjs.org/zipcodes/-/zipcodes-8.0.0.tgz"


def _download_zipcodes_dict() -> Dict[str, Any]:
    r = requests.get(NPM_TGZ_URL, timeout=60)
    r.raise_for_status()
    with tarfile.open(fileobj=io.BytesIO(r.content), mode="r:gz") as t:
        f = t.extractfile("package/lib/codes.js")
        if f is None:
            raise RuntimeError("Could not read package/lib/codes.js from zipcodes tarball")
        content = f.read().decode()
    start = content.index("{")
    zip_data, _ = json.JSONDecoder().raw_decode(content, start)
    if not isinstance(zip_data, dict):
        raise RuntimeError("Unexpected zipcodes dataset shape")
    return zip_data


def load_zipcodes_dict(
    cache_path: Path | None = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """
    Return mapping: 5-digit ZIP string -> {"latitude": float, "longitude": float, ...}.

    Uses local JSON cache when present unless force_refresh is True.
    """
    path = cache_path or DEFAULT_CACHE_PATH
    if not force_refresh and path.exists():
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    data = _download_zipcodes_dict()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    return data


def lookup_us_zip_latlon(
    zip_value: Any,
    zip_data: Optional[Dict[str, Any]] = None,
    *,
    cache_path: Path | None = None,
    force_refresh: bool = False,
) -> Tuple[Optional[float], Optional[float]]:
    """
    Look up one US ZIP (any string/int form). Returns (lat, lon) or (None, None) if unknown.
    """
    if zip_data is None:
        zip_data = load_zipcodes_dict(cache_path=cache_path, force_refresh=force_refresh)

    if zip_value is None or (isinstance(zip_value, float) and str(zip_value) == "nan"):
        return None, None
    s = str(zip_value).strip()
    if not s:
        return None, None
    digits = "".join(ch for ch in s if ch.isdigit())
    if not digits:
        return None, None
    z = digits[-5:].zfill(5)
    entry = zip_data.get(z)
    if not entry or not isinstance(entry, dict):
        return None, None
    try:
        lat = float(entry["latitude"])
        lon = float(entry["longitude"])
    except (KeyError, TypeError, ValueError):
        return None, None
    return lat, lon


def lookup_us_zip_state(
    zip_value: Any,
    zip_data: Optional[Dict[str, Any]] = None,
    *,
    cache_path: Path | None = None,
    force_refresh: bool = False,
) -> Optional[str]:
    """Return the 2-letter state for a US ZIP, or None if unknown."""
    if zip_data is None:
        zip_data = load_zipcodes_dict(cache_path=cache_path, force_refresh=force_refresh)
    if zip_value is None:
        return None
    s = str(zip_value).strip()
    if not s:
        return None
    digits = "".join(ch for ch in s if ch.isdigit())
    if not digits:
        return None
    z = digits[-5:].zfill(5)
    entry = zip_data.get(z)
    if not entry or not isinstance(entry, dict):
        return None
    st = entry.get("state")
    if not st:
        return None
    return str(st).strip().upper() or None
