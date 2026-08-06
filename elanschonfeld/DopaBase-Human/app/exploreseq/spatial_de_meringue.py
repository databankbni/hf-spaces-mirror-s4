"""MERINGUE spatial differential expression (spatially variable genes) for MERFISH.

This is the "Spatial (MERFISH)" mode of the Differential Expression tab. Where
the snRNA DE path asks "which genes differ BETWEEN groups", this asks "which
genes are spatially STRUCTURED within a coronal section" - the spatial analog
of DE. It uses the real R `MERINGUE` package (Miller/Fan lab) via rpy2:

  1. getSpatialNeighbors(pos)  -> Delaunay-triangulation binary adjacency graph
     (density-agnostic; handles non-uniform MERSCOPE cell density).
  2. getSpatialPatterns(mat, w) -> per-gene Moran's I spatial autocorrelation
     with a permutation-free p-value, BH-adjusted.

Gene universe:
  - "measured": the 482 directly-assayed MERSCOPE panel genes (trustworthy).
  - "imputed":  panel + CCA-imputed genes. Imputed genes inherit spatial
     structure partly FROM the imputation, so their Moran's I is exploratory,
     not measured signal - the UI flags this.

Graceful degradation: if R / rpy2 / MERINGUE is unavailable (e.g. a slim deploy
image without R), `MeringueUnavailable` is raised and the UI shows a "backend
not installed" message rather than crashing the whole app.
"""
from __future__ import annotations

import os
import numpy as np
import pandas as pd
import scipy.sparse as sp


class MeringueUnavailable(RuntimeError):
    """R / rpy2 / MERINGUE is not importable in this environment."""


# Lazy, memoized R handle. None = not tried; False = tried and failed.
_R = None
# Result cache keyed by (section, universe, n_cells) so repeat Runs are instant.
_CACHE: dict = {}


def _ensure_r():
    """Import rpy2 + MERINGUE once. Raise MeringueUnavailable on any failure."""
    global _R
    if _R is False:
        raise MeringueUnavailable(
            "R / rpy2 / MERINGUE not available in this environment.")
    if _R is not None:
        return _R
    try:
        # rpy2 auto-detects R_HOME when R is on PATH; set it explicitly from
        # `R RHOME` as a fallback so this works in conda envs where R lives
        # outside the env (e.g. /usr/local/bin/R locally).
        if not os.environ.get("R_HOME"):
            rhome = os.popen("R RHOME").read().strip()
            if rhome:
                os.environ["R_HOME"] = rhome
        import rpy2.robjects as ro
        from rpy2.robjects import numpy2ri, default_converter
        from rpy2.robjects.conversion import localconverter
        from rpy2.robjects.packages import importr
        importr("MERINGUE")  # hard-fail here if the package is missing
        _R = dict(ro=ro, numpy2ri=numpy2ri,
                  default_converter=default_converter,
                  localconverter=localconverter)
        return _R
    except Exception as exc:  # noqa: BLE001 - any failure means "no backend"
        _R = False
        raise MeringueUnavailable(
            f"Could not load the R MERINGUE backend: {exc}")


def backend_available() -> bool:
    """True if the MERINGUE R backend can be loaded (cheap after first call)."""
    try:
        _ensure_r()
        return True
    except MeringueUnavailable:
        return False


def _dense_cols(mat, idx):
    """Dense (cells x len(idx)) float32 slice from a sparse/dense matrix."""
    sub = mat[:, idx]
    if sp.issparse(sub):
        sub = sub.toarray()
    return np.asarray(sub, dtype=np.float32)


def _section_inputs(merfish, section, universe, min_frac):
    """Return (gene_names, measured_flags, expr genes x cells, pos cells x 2)
    for one section, after dropping genes expressed in < min_frac of cells."""
    obs = merfish.obs
    if "sample" not in obs.columns:
        raise ValueError("MERFISH obs has no 'sample' column.")
    cell_mask = (obs["sample"].astype(str).to_numpy() == str(section))
    n_cells = int(cell_mask.sum())
    if n_cells < 1:
        raise ValueError(f"No cells in section '{section}'.")

    # Physical per-section centroids = the right geometry for a within-slice
    # Delaunay graph (CCF-aligned coords would distort within-section spacing).
    if {"center_x", "center_y"}.issubset(obs.columns):
        pos = np.column_stack([
            obs["center_x"].to_numpy()[cell_mask],
            obs["center_y"].to_numpy()[cell_mask]]).astype(float)
    elif "spatial_raw" in getattr(merfish, "obsm", {}):
        pos = np.asarray(merfish.obsm["spatial_raw"])[cell_mask, :2].astype(float)
    else:
        raise ValueError("No per-cell spatial coordinates found for MERFISH.")

    var = merfish.var
    measured_all = (var["measured_in_merfish"].to_numpy().astype(bool)
                    if "measured_in_merfish" in var.columns
                    else np.ones(merfish.n_vars, dtype=bool))

    if universe == "measured":
        gene_idx = np.where(measured_all)[0]
        # measured panel = raw counts in layers['measured']; lognorm for Moran's I
        layer = merfish.layers.get("measured") if hasattr(merfish, "layers") else None
        src = layer if layer is not None else merfish.X
        X = _dense_cols(src[cell_mask], gene_idx)
        if layer is not None:
            # CP10k + log1p so depth differences don't drive the statistic
            tot = X.sum(axis=1, keepdims=True)
            tot[tot == 0] = 1.0
            X = np.log1p(X / tot * 1e4)
    else:  # "imputed" = panel + imputed; .X is already lognorm
        gene_idx = np.arange(merfish.n_vars)
        X = _dense_cols(merfish.X[cell_mask], gene_idx)

    names = np.asarray(merfish.var_names)[gene_idx].astype(str)
    measured = measured_all[gene_idx]

    # Drop genes barely expressed in this section (Moran's I is meaningless and
    # MERINGUE warns/NaNs on near-constant rows).
    frac = (X > 0).mean(axis=0)
    keep = frac >= min_frac
    if keep.sum() < 1:
        raise ValueError(
            f"No genes expressed in >= {min_frac:.0%} of cells in section "
            f"'{section}' for universe '{universe}'.")
    return names[keep], measured[keep], X[:, keep].T, pos  # mat = genes x cells


def compute_svgs(merfish, section, universe="measured",
                 min_frac=0.05, max_genes=5000) -> pd.DataFrame:
    """Spatially variable genes for one MERFISH section via R MERINGUE.

    Returns a DataFrame sorted by Moran's I (desc):
      gene, morans_I, expected, sd, p_value, p_adj, measured (bool), pct_cells.
    Raises MeringueUnavailable if the R backend is missing.
    """
    universe = "imputed" if str(universe).lower().startswith(("+", "imp")) else "measured"
    key = (str(section), universe, int(merfish.n_obs))
    if key in _CACHE:
        return _CACHE[key]

    R = _ensure_r()
    ro = R["ro"]
    names, measured, mat, pos = _section_inputs(
        merfish, section, universe, min_frac)
    pct = (mat > 0).mean(axis=1)  # per-gene fraction of cells (mat is genes x cells)

    # Cap the imputed universe (transcriptome-wide) to the most-expressed genes
    # so a single Run stays responsive; measured panel (~482) is never capped.
    capped_note = None
    if max_genes and mat.shape[0] > max_genes:
        order = np.argsort(-pct)[:max_genes]
        names, measured, mat, pct = names[order], measured[order], mat[order], pct[order]
        capped_note = f"showing top {max_genes} by detection rate"

    # Gene names must be an explicit R StrVector (the numpy converter does not
    # map a Python list of str), so set it outside the numpy conversion block.
    ro.globalenv["gene_names"] = ro.StrVector([str(g) for g in names])
    with R["localconverter"](R["default_converter"] + R["numpy2ri"].converter):
        ro.globalenv["pos"] = np.ascontiguousarray(pos, dtype=float)
        ro.globalenv["mat"] = np.ascontiguousarray(mat, dtype=float)
    ro.r('''
        suppressMessages(library(MERINGUE))
        rownames(pos) <- paste0("c", seq_len(nrow(pos)))
        colnames(pos) <- c("x", "y")
        colnames(mat) <- rownames(pos)
        rownames(mat) <- gene_names
        w <- getSpatialNeighbors(pos, verbose = FALSE)
        res <- getSpatialPatterns(mat, w, verbose = FALSE)
        res_mat <- as.matrix(res)          # genes x stats, numeric
        res_genes <- rownames(res)         # preserve MERINGUE's gene order
        res_cols <- colnames(res)
    ''')
    with R["localconverter"](R["default_converter"] + R["numpy2ri"].converter):
        res_mat = np.asarray(ro.r("res_mat"), dtype=float)
    res_genes = [str(g) for g in ro.r("res_genes")]
    cols = [str(c) for c in ro.r("res_cols")]
    df = pd.DataFrame(res_mat, columns=cols)
    df.insert(0, "gene", res_genes)
    df = df.rename(columns={"observed": "morans_I", "p.value": "p_value",
                            "p.adj": "p_adj"})
    # Map per-gene flags back by gene name (MERINGUE may reorder rows).
    meas_map = dict(zip(names, measured))
    pct_map = dict(zip(names, pct))
    df["measured"] = df["gene"].map(meas_map).fillna(False).astype(bool)
    df["pct_cells"] = df["gene"].map(pct_map)
    for c in ("morans_I", "expected", "sd", "p_value", "p_adj"):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.sort_values("morans_I", ascending=False).reset_index(drop=True)
    df.attrs["capped_note"] = capped_note
    df.attrs["n_cells"] = int(pos.shape[0])
    _CACHE[key] = df
    return df
