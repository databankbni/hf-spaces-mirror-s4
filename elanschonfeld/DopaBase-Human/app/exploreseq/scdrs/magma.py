"""GWAS summary statistics -> MAGMA gene analysis -> scDRS .gs (top-1000 z).

Ported from the lab's validated pipeline (run_magma_pipeline.py; z-score
r=0.9991 vs FUMA). The MAGMA invocations and the .gs writer match it exactly;
only the hard-coded paths are replaced by the resolved ``refdata`` dict.

Primary input is a GWAS Catalog *harmonized* sumstats file (uniform GWAS-SSF
columns) or any sumstats with an rsID + p-value + N column. We require an rsID
column (hm_rsid / rsid / snp); chr:bp-only files should be lifted to rsIDs
upstream (the GWAS Catalog harmonized files always carry hm_rsid).
"""
from __future__ import annotations

import gzip
import subprocess
from pathlib import Path

import pandas as pd

N_TOP_GENES = 1000

# Candidate column names (lowercased) for auto-detection, widest-first.
_SNP_COLS = ["hm_rsid", "rsid", "rs_id", "snp", "snpid", "markername",
             "variant_id", "id", "rs"]
_P_COLS = ["p_value", "pval", "p", "pvalue", "p.value", "p-value", "p_bolt_lmm",
           "p_bolt_lmm_inf"]
_N_COLS = ["n", "n_total", "neff", "n_eff", "neff_half", "samplesize",
           "n_complete_samples"]
_NCASE_COLS = ["n_cases", "ncase", "ncas", "nca"]
_NCTRL_COLS = ["n_controls", "ncontrol", "ncon", "nco"]


def _open(path: Path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)


def _pick(cols_lower: dict, candidates: list[str]) -> str | None:
    for c in candidates:
        if c in cols_lower:
            return cols_lower[c]
    return None


def format_sumstats(gwas_path: Path, trait_id: str, work_dir: Path,
                    fixed_n: int | None = None) -> Path:
    """Read arbitrary/harmonized sumstats -> a MAGMA `.pval` file: SNP\\tP\\tN.

    Auto-detects the SNP (rsID), P, and N columns. Drops non-rs SNPs and
    P outside (0, 1]. Uses ``fixed_n`` when no per-SNP N column exists.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    # Sniff separator from the header line.
    with _open(gwas_path) as fh:
        header = fh.readline().rstrip("\n")
    sep = "\t" if "\t" in header else (r"\s+" if " " in header else ",")
    df = pd.read_csv(gwas_path, sep=sep, engine="python",
                     compression="gzip" if str(gwas_path).endswith(".gz") else None,
                     comment="#")
    cols_lower = {c.lower(): c for c in df.columns}

    snp_c = _pick(cols_lower, _SNP_COLS)
    p_c = _pick(cols_lower, _P_COLS)
    if snp_c is None or p_c is None:
        raise ValueError(
            f"Could not find SNP(rsID) and P columns in {gwas_path.name}; "
            f"have {list(df.columns)[:20]}. Use GWAS Catalog harmonized "
            "summary statistics (they carry hm_rsid + p_value).")

    out = pd.DataFrame({"SNP": df[snp_c].astype(str), "P": pd.to_numeric(df[p_c],
                        errors="coerce")})
    # N: explicit total, else cases+controls, else fixed_n, else 1 (with fixed_n
    # override applied downstream by MAGMA's ncol).
    n_c = _pick(cols_lower, _N_COLS)
    nca_c = _pick(cols_lower, _NCASE_COLS)
    nco_c = _pick(cols_lower, _NCTRL_COLS)
    if n_c is not None:
        out["N"] = pd.to_numeric(df[n_c], errors="coerce")
    elif nca_c is not None and nco_c is not None:
        out["N"] = (pd.to_numeric(df[nca_c], errors="coerce")
                    + pd.to_numeric(df[nco_c], errors="coerce"))
    else:
        out["N"] = fixed_n if fixed_n else 1
    if fixed_n:
        out["N"] = fixed_n

    out = out[out["SNP"].str.startswith("rs")]
    out = out[(out["P"] > 0) & (out["P"] <= 1)].dropna(subset=["P"])
    out = out.drop_duplicates(subset=["SNP"], keep="first")
    if out.empty:
        raise ValueError(f"No usable rsID/P rows in {gwas_path.name}")

    pval_path = work_dir / f"{trait_id}_formatted.pval"
    out[["SNP", "P", "N"]].to_csv(pval_path, sep="\t", index=False)
    print(f"  [magma] formatted {len(out):,} SNPs -> {pval_path.name}")
    return pval_path


def run_gene_analysis(pval_file: Path, trait_id: str, refdata: dict,
                      out_dir: Path) -> Path:
    """MAGMA gene analysis using the whole-genome g1000_eur bfile + cached
    annotation. Matches the validated command exactly."""
    out_dir.mkdir(parents=True, exist_ok=True)
    out_prefix = out_dir / trait_id
    cmd = [refdata["magma_bin"], "--bfile", refdata["bfile"]]
    if refdata.get("synonyms"):
        cmd += [f"synonyms={refdata['synonyms']}", "synonym-dup=skip-dup"]
    cmd += ["--pval", str(pval_file), "use=SNP,P", "ncol=N",
            "--gene-annot", refdata["annot"],
            "--out", str(out_prefix)]
    print(f"  [magma] gene analysis for {trait_id} (this can take ~8 min) ...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    genes_out = Path(str(out_prefix) + ".genes.out")
    if res.returncode != 0 or not genes_out.exists():
        raise RuntimeError(
            f"MAGMA gene analysis failed (exit {res.returncode}): "
            f"{res.stderr[:300]}")
    n_genes = max(0, sum(1 for _ in open(genes_out)) - 1)
    print(f"  [magma] {trait_id}: {n_genes} genes analysed -> {genes_out.name}")
    return genes_out


def generate_gene_set(genes_out: Path, trait_id: str, symbol_map_path: Path,
                      gs_path: Path, n_top: int = N_TOP_GENES) -> Path:
    """MAGMA .genes.out -> scDRS .gs: Ensembl->symbol, ZSTAT>0, top-N by z,
    written as `trait\\tSYMBOL:z,SYMBOL:z,...` under header `TRAIT\\tGENESET`."""
    df = pd.read_csv(genes_out, sep=r"\s+")
    df["ZSTAT"] = pd.to_numeric(df["ZSTAT"], errors="coerce")
    df = df.dropna(subset=["ZSTAT"])

    sym_map = pd.read_csv(symbol_map_path, sep="\t")
    sym_dict = dict(zip(sym_map["ENSEMBL_ID"], sym_map["SYMBOL"]))
    df["SYMBOL"] = df["GENE"].map(sym_dict)
    df = df[df["SYMBOL"].notna()].copy()

    top = df[df["ZSTAT"] > 0].sort_values("ZSTAT", ascending=False).head(n_top)
    if top.empty:
        raise ValueError(f"No positive-z genes for {trait_id}")
    weights = ",".join(f"{r['SYMBOL']}:{r['ZSTAT']:.4f}" for _, r in top.iterrows())
    gs_path.parent.mkdir(parents=True, exist_ok=True)
    with open(gs_path, "w") as f:
        f.write("TRAIT\tGENESET\n")
        f.write(f"{trait_id}\t{weights}\n")
    print(f"  [magma] wrote {gs_path.name} ({len(top)} genes)")
    return gs_path


def build_gs_for_trait(trait, refdata: dict, work_dir: Path) -> Path:
    """Full sumstats -> .gs for one trait. ``trait`` is a ScdrsTrait whose
    gwas_path points at a local (already-fetched) sumstats file."""
    if trait.gwas_path is None:
        raise ValueError(f"trait {trait.trait_id}: no gwas_path to run MAGMA on")
    gwas_path = Path(trait.gwas_path).expanduser()
    if not gwas_path.exists():
        raise FileNotFoundError(gwas_path)
    pval = format_sumstats(gwas_path, trait.trait_id, work_dir / "magma",
                           fixed_n=trait.fixed_n)
    genes_out = run_gene_analysis(pval, trait.trait_id, refdata, work_dir / "magma")
    gs_path = work_dir / "gs" / f"{trait.trait_id}.gs"
    return generate_gene_set(genes_out, trait.trait_id,
                             Path(refdata["symbol_map"]), gs_path)
