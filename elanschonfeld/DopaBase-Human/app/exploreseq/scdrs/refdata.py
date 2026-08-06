"""Resolve the reference data the MAGMA -> scDRS pipeline needs, portably.

Resolution order per artifact:
  1. already present under ``refdata_dir`` (default ~/.exploreseq/refdata)
  2. found in a known local/drive cache  -> symlinked into ``refdata_dir``
  3. downloaded from a public source      -> cached into ``refdata_dir``

Big files (1000G bfile) are symlinked, never copied, when found on the drive
(honoring "keep large files out of the project"). The MAGMA gene annotation is
regenerated from bfile + gene.loc if it is the only thing missing.

Raises :class:`RefdataError` with an actionable message when an artifact cannot
be resolved (drive unmounted AND no download available).
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

REFDATA_DEFAULT = Path.home() / ".exploreseq" / "refdata"

# Known local/drive caches to search before downloading. The first existing one
# wins. These are lab-specific fast paths; absence just falls through to download.
DRIVE_REF_CANDIDATES = [
    Path("/Volumes/Elans Drive/Awatramani Lab/m2h_manuscript/archive/magma_1000g_reference"),
    Path("/Volumes/Elans Drive/Awatramani Lab/NEW LRRK2/magma_dir"),
]
DRIVE_CATALOG_CANDIDATES = [
    Path("/Volumes/Elans Drive/Awatramani Lab/LRRK2/gs_file/"
         "magma_10kb_top1000_zscore.74_traits.rv1.gs"),
]

# Public download fallbacks (best-effort; the big 1000G EUR reference is the
# canonical MAGMA auxiliary bundle). Small derived files (gene.loc, symbol map,
# catalog .gs) are not publicly hosted in this exact form, so when they are
# missing we raise a clear error rather than guess.
MAGMA_BIN_NAME = "magma"
G1000_EUR_ZIP_URL = "https://vu.data.surfsara.nl/index.php/s/MeijMSdmTL2gxlz/download"

# Artifact filenames as they live in the drive reference dir.
_BFILE_STEM = "g1000_eur"          # .bed/.bim/.fam
_SYNONYMS = "g1000_eur.synonyms"
_GENE_LOC = "ensembl_grch37.gene.loc"
_SYMBOL_MAP = "ensembl_to_symbol.tsv"
_ANNOT = "out/ensembl_annotation_0kb_withMHC.genes.annot"


class RefdataError(RuntimeError):
    """Reference data could not be resolved (drive unmounted / no download)."""


def _symlink(src: Path, dst: Path) -> None:
    """Symlink src -> dst, replacing a stale/broken link. Never copies."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.is_symlink() or dst.exists():
        try:
            if dst.resolve() == src.resolve():
                return
        except OSError:
            pass
        dst.unlink()
    os.symlink(src, dst)


def _find_in_caches(relname: str, caches: list[Path]) -> Path | None:
    for base in caches:
        cand = base / relname
        if cand.exists():
            return cand
    return None


def _resolve_magma_bin() -> str:
    """MAGMA binary on PATH or /usr/local/bin, else a clear per-OS error."""
    found = shutil.which(MAGMA_BIN_NAME) or (
        "/usr/local/bin/magma" if Path("/usr/local/bin/magma").exists() else None)
    if found:
        return found
    plat = sys.platform
    url = "https://cncr.nl/research/magma/"
    raise RefdataError(
        "MAGMA binary not found on PATH or /usr/local/bin.\n"
        f"  Download the {plat} build from {url}, unzip it, and either put "
        "`magma` on your PATH or at /usr/local/bin/magma.\n"
        "  (MAGMA is only needed to score a GWAS from summary statistics; "
        "picking a trait from a prebuilt catalog .gs does not need it.)")


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"  [refdata] downloading {url} -> {dest}")
    with urllib.request.urlopen(url) as r, open(tmp, "wb") as fh:
        shutil.copyfileobj(r, fh)
    os.replace(tmp, dest)


def _ensure_g1000_eur(refdata_dir: Path) -> None:
    """Make g1000_eur.{bed,bim,fam}[.synonyms] available in refdata_dir."""
    drive = next((b for b in DRIVE_REF_CANDIDATES
                  if (b / f"{_BFILE_STEM}.bed").exists()), None)
    if drive is not None:
        for suf in (".bed", ".bim", ".fam"):
            _symlink(drive / f"{_BFILE_STEM}{suf}", refdata_dir / f"{_BFILE_STEM}{suf}")
        if (drive / _SYNONYMS).exists():
            _symlink(drive / _SYNONYMS, refdata_dir / _SYNONYMS)
        return
    if (refdata_dir / f"{_BFILE_STEM}.bed").exists():
        return
    # Download + unzip the public MAGMA EUR reference as a last resort.
    zip_path = refdata_dir / "g1000_eur.zip"
    try:
        _download(G1000_EUR_ZIP_URL, zip_path)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(refdata_dir)
    except Exception as e:  # noqa: BLE001
        raise RefdataError(
            "1000G EUR reference (g1000_eur.bed/.bim/.fam) not found locally and "
            f"the public download failed ({e}). Mount the lab drive or place the "
            f"MAGMA EUR reference under {refdata_dir}.") from e
    finally:
        if zip_path.exists():
            zip_path.unlink()


def _ensure_small_artifact(refdata_dir: Path, relname: str, caches: list[Path],
                           human_name: str) -> Path:
    """Symlink a small derived file (gene.loc / symbol map) from a cache."""
    dst = refdata_dir / Path(relname).name
    if dst.exists():
        return dst
    src = _find_in_caches(relname, caches)
    if src is None:
        raise RefdataError(
            f"{human_name} ({relname}) not found in {refdata_dir} or any known "
            "cache. Mount the lab drive, or run `exploreseq scdrs setup` after "
            f"placing it under {refdata_dir}.")
    _symlink(src, dst)
    return dst


def ensure_refdata(refdata_dir: Path | str | None = None) -> dict:
    """Resolve every reference artifact, returning a dict of absolute paths:
    ``{magma_bin, bfile, synonyms, gene_loc, symbol_map, annot, catalog_gs}``.

    ``bfile`` is the plink prefix (no extension). ``annot`` is regenerated from
    bfile+gene.loc if it is the only thing missing. ``catalog_gs`` may be None
    when no prebuilt catalog is available (gwas-file/gwas-catalog modes don't
    need it).
    """
    refdata_dir = Path(refdata_dir).expanduser() if refdata_dir else REFDATA_DEFAULT
    refdata_dir.mkdir(parents=True, exist_ok=True)

    magma_bin = _resolve_magma_bin()
    _ensure_g1000_eur(refdata_dir)

    gene_loc = _ensure_small_artifact(
        refdata_dir, _GENE_LOC, DRIVE_REF_CANDIDATES, "gene location file")
    symbol_map = _ensure_small_artifact(
        refdata_dir, _SYMBOL_MAP, DRIVE_REF_CANDIDATES, "Ensembl->symbol map")

    # Annotation: symlink the precomputed one if present, else regenerate.
    annot_dst = refdata_dir / "ensembl_annotation_0kb_withMHC.genes.annot"
    if not annot_dst.exists():
        src = _find_in_caches(_ANNOT, DRIVE_REF_CANDIDATES)
        if src is not None:
            _symlink(src, annot_dst)
        else:
            annot_dst = _run_annotation(magma_bin, refdata_dir, gene_loc)

    # Catalog .gs is optional.
    catalog_gs = None
    cat = refdata_dir / "catalog.gs"
    if cat.exists():
        catalog_gs = cat
    else:
        src = next((c for c in DRIVE_CATALOG_CANDIDATES if c.exists()), None)
        if src is not None:
            _symlink(src, cat)
            catalog_gs = cat

    bfile = refdata_dir / _BFILE_STEM
    syn = refdata_dir / _SYNONYMS
    return {
        "magma_bin": magma_bin,
        "bfile": str(bfile),
        "synonyms": str(syn) if syn.exists() else None,
        "gene_loc": str(gene_loc),
        "symbol_map": str(symbol_map),
        "annot": str(annot_dst),
        "catalog_gs": str(catalog_gs) if catalog_gs else None,
        "refdata_dir": str(refdata_dir),
    }


def _run_annotation(magma_bin: str, refdata_dir: Path, gene_loc: Path) -> Path:
    """MAGMA --annotate (run once, reused for every trait). 0kb window, with MHC,
    matching the validated FUMA convention."""
    out_prefix = refdata_dir / "ensembl_annotation_0kb_withMHC"
    snp_loc = refdata_dir / f"{_BFILE_STEM}.bim"
    cmd = [magma_bin, "--annotate",
           "--snp-loc", str(snp_loc),
           "--gene-loc", str(gene_loc),
           "--out", str(out_prefix)]
    print(f"  [refdata] running MAGMA annotation (one-time): {' '.join(cmd[:4])} ...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    annot = Path(str(out_prefix) + ".genes.annot")
    if res.returncode != 0 or not annot.exists():
        raise RefdataError(
            f"MAGMA annotation failed (exit {res.returncode}): {res.stderr[:300]}")
    return annot
