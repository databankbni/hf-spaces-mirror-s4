"""EBI GWAS Catalog browser: search studies by trait, fetch harmonized sumstats.

The GWAS Catalog hosts *harmonized* summary statistics (uniform GWAS-SSF
columns incl. ``hm_rsid`` + ``p_value``) under a predictable FTP tree. We:

  - :func:`search` studies for a trait query (REST API), keeping only those with
    a full summary-statistics set (``fullPvalueSet=true``);
  - :func:`fetch_sumstats` resolve a study accession's harmonised ``*.h.tsv.gz``
    by listing its FTP directory and download it.

Network access required. Errors are surfaced clearly; callers (the config page)
should always offer a local-file fallback (``gwas_file`` mode).
"""
from __future__ import annotations

import json
import re
import shutil
import urllib.parse
import urllib.request
from pathlib import Path

REST = "https://www.ebi.ac.uk/gwas/rest/api"
FTP_BASE = "https://ftp.ebi.ac.uk/pub/databases/gwas/summary_statistics"
_UA = {"User-Agent": "exploreseq-scdrs/0.1"}


def _get_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def search(query: str, size: int = 20) -> list[dict]:
    """Return studies matching ``query`` that have summary statistics, as
    ``[{accession, trait, pubmed, n_sumstats}]`` (best-effort)."""
    url = (f"{REST}/studies/search/findByDiseaseTrait?"
           f"diseaseTrait={urllib.parse.quote(query)}&size={size}")
    try:
        data = _get_json(url)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(f"GWAS Catalog search failed for {query!r}: {e}") from e
    out = []
    for s in data.get("_embedded", {}).get("studies", []):
        if not s.get("fullPvalueSet"):
            continue
        out.append({
            "accession": s.get("accessionId"),
            "trait": s.get("diseaseTrait", {}).get("trait"),
            "pubmed": (s.get("publicationInfo") or {}).get("pubmedId"),
        })
    return out


def _accession_range_dir(accession: str) -> str:
    """GWAS Catalog buckets accessions into GCST(N-999)001-GCST(N)000 ranges."""
    m = re.match(r"GCST0*?(\d+)$", accession)
    if not m:
        raise ValueError(f"not a GCST accession: {accession}")
    num = int(m.group(1))
    lo = ((num - 1) // 1000) * 1000 + 1
    hi = lo + 999
    return f"GCST{lo:06d}-GCST{hi:06d}"


def _list_harmonised(accession: str) -> list[str]:
    """List the study's harmonised/ dir and return candidate .h.tsv.gz URLs."""
    rng = _accession_range_dir(accession)
    base = f"{FTP_BASE}/{rng}/{accession}/harmonised/"
    req = urllib.request.Request(base, headers=_UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        html = r.read().decode("utf-8", "replace")
    files = re.findall(r'href="([^"]+\.h\.tsv\.gz)"', html)
    return [base + f if not f.startswith("http") else f for f in files]


def fetch_sumstats(accession: str, dest_dir: Path | str) -> Path:
    """Download the harmonised summary statistics for ``accession``. Returns the
    local path (cached; re-download skipped if present)."""
    dest_dir = Path(dest_dir).expanduser()
    dest_dir.mkdir(parents=True, exist_ok=True)
    try:
        urls = _list_harmonised(accession)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            f"Could not locate harmonised sumstats for {accession}: {e}. "
            "Provide a local sumstats file (gwas_file mode) instead.") from e
    if not urls:
        raise RuntimeError(
            f"{accession} has no harmonised .h.tsv.gz on the GWAS Catalog FTP.")
    url = urls[0]
    dest = dest_dir / url.rsplit("/", 1)[-1]
    if dest.exists():
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"  [gwas] downloading {accession}: {url.rsplit('/', 1)[-1]}")
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as fh:
        shutil.copyfileobj(r, fh)
    tmp.replace(dest)
    return dest
