"""Analysis engines: DE, gene set scoring, composition stats, violin/volcano builders."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .constants import SUBTYPE_COLORS, FAMILY_COLORS, SEED
from .heatmap import fraction_color_limits, percentile_color_limits

# Consistent font stack for all Plotly figures
_FONT = "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
_FIG_DEFAULTS = dict(
    font=dict(family=_FONT),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
)


@dataclass(frozen=True)
class DEResult:
    """Container returned by the public DE helper used by tests and tools."""

    table: pd.DataFrame
    n_kept: int
    n_tested: int
    group: str
    reference: str
    method: str


def cp10k_gene_means(matrix) -> np.ndarray:
    """Per-gene mean of CP10K-normalised counts.

    Each cell is scaled to a common total (10,000 counts) BEFORE averaging, so a
    fold change reflects relative expression rather than sequencing depth.
    Cells with no counts are left at zero rather than dividing by zero.
    """
    import scipy.sparse as sp

    totals = np.asarray(matrix.sum(axis=1)).flatten().astype(float)
    scale = np.zeros_like(totals)
    nonzero = totals > 0
    scale[nonzero] = 1e4 / totals[nonzero]
    if sp.issparse(matrix):
        scaled = sp.diags(scale) @ matrix
        return np.asarray(scaled.mean(axis=0)).flatten()
    return np.asarray((matrix * scale[:, None]).mean(axis=0)).flatten()


def _get_matrix_for_de(adata, layer="counts", use_raw=False):
    """Return the expression matrix requested for DE."""
    if use_raw and getattr(adata, "raw", None) is not None:
        return adata.raw.X
    if layer is not None and layer in adata.layers:
        return adata.layers[layer]
    if "counts" in adata.layers:
        return adata.layers["counts"]
    return adata.X


def run_de(
    adata,
    *,
    groupby: str,
    group: str,
    reference: str = "rest",
    method: str = "wilcoxon",
    # sparse_wilcoxon_de re-normalizes (normalize_total + log1p) internally, so run_de must pass RAW counts here.
    layer: str | None = "counts",
    use_raw: bool = False,
    min_pct: float = 0.10,
    logfc_threshold: float = 0.0,
    min_cells_per_group: int = 10,
) -> DEResult:
    """Canonical cell-level DE helper.

    Public API for tests and non-UI callers; the app callback calls
    ``sparse_wilcoxon_de`` directly. Both run scanpy's Wilcoxon rank-sum test.

    ``logfc_threshold`` defaults to 0 (no effect-size prefilter), matching the
    app path. Seurat v5 lowered its own default from 0.25 to 0.1 and documents
    the parameter as a speed heuristic that "can miss weaker signals"; more
    importantly, this table feeds preranked GSEA, whose enrichment score is
    calibrated against the COMPLETE ranking, and ORA, whose background is
    defined as every gene tested. Truncating by fold change breaks both.
    """
    from statsmodels.stats.multitest import multipletests

    if groupby not in adata.obs.columns:
        raise KeyError(f"groupby column {groupby!r} not found in adata.obs")
    if method != "wilcoxon":
        raise ValueError("Only method='wilcoxon' is currently supported")

    labels = adata.obs[groupby].astype(str).to_numpy()
    idx_a = np.where(labels == str(group))[0]
    if reference == "rest":
        idx_b = np.where(labels != str(group))[0]
        ref_label = "rest"
    else:
        idx_b = np.where(labels == str(reference))[0]
        ref_label = str(reference)

    if len(idx_a) < min_cells_per_group or len(idx_b) < min_cells_per_group:
        raise ValueError(
            f"Need at least {min_cells_per_group} cells per group; got "
            f"{len(idx_a)} and {len(idx_b)}")

    X = _get_matrix_for_de(adata, layer=layer, use_raw=use_raw)
    Xa = X[idx_a]
    Xb = X[idx_b]

    pct_a = np.asarray((Xa > 0).mean(axis=0)).flatten()
    pct_b = np.asarray((Xb > 0).mean(axis=0)).flatten()
    # log2FC must be computed on DEPTH-NORMALISED expression. On raw counts the
    # ratio is dominated by how deeply each group was sequenced: if group A has
    # 1.4x the median UMI count of group B, every gene picks up ~+0.5 log2FC and
    # the volcano is a library-size plot. CP10K per cell, then mean, then log2.
    mean_a_all = cp10k_gene_means(Xa)
    mean_b_all = cp10k_gene_means(Xb)
    log2fc_all = np.log2((mean_a_all + 1.0) / (mean_b_all + 1.0))

    keep = ((pct_a >= min_pct) | (pct_b >= min_pct))
    if logfc_threshold > 0:
        keep &= np.abs(log2fc_all) >= logfc_threshold
    gene_idx = np.where(keep)[0]

    if len(gene_idx) == 0:
        empty = pd.DataFrame(
            columns=["gene", "log2FC", "pct_A", "pct_B", "pval", "padj"])
        return DEResult(empty, 0, 0, str(group), ref_label, method)

    _, _, pvals = sparse_welch_t(Xa, Xb, gene_idx)
    _, padj, _, _ = multipletests(pvals, method="fdr_bh")
    # Same depth-normalised means as the pre-filter, subset to the kept genes.
    log2fc = log2fc_all[gene_idx]
    genes = np.asarray(adata.var_names)[gene_idx]

    table = pd.DataFrame({
        "gene": genes,
        "log2FC": log2fc,
        "pct_A": pct_a[gene_idx],
        "pct_B": pct_b[gene_idx],
        "pval": pvals,
        "padj": padj,
    }).sort_values(["padj", "pval", "gene"]).reset_index(drop=True)

    return DEResult(
        table=table,
        n_kept=int(len(table)),
        n_tested=int(len(gene_idx)),
        group=str(group),
        reference=ref_label,
        method=method,
    )


def sparse_wilcoxon_de(Xa_sp, Xb_sp, gene_idx, return_scores=False):
    """Canonical **Wilcoxon rank-sum DE** via ``scanpy.tl.rank_genes_groups``.

    No Welch's t — the body runs scanpy's vectorized Wilcoxon (the same
    test Seurat's ``FindMarkers(test.use="wilcox")`` uses). Default
    return shape is ``(mean_a, mean_b, pvals)``; pass ``return_scores=True``
    to additionally receive the Wilcoxon z-statistic per gene. The
    z-score is retained for callers that want the test statistic. The app's
    paper-style fgsea path ranks genes by log2FC.
    """
    import anndata as ad
    import scanpy as sc
    import scipy.sparse as sp

    Xa = Xa_sp[:, gene_idx]
    Xb = Xb_sp[:, gene_idx]
    n_a, n_b = Xa.shape[0], Xb.shape[0]

    # Means are computed on *raw* counts so the downstream log2FC remains
    # interpretable (mean-count-per-cell ratio). The Wilcoxon test itself
    # runs on lognormalized counts (below).
    mean_a = np.asarray(Xa.mean(axis=0)).flatten()
    mean_b = np.asarray(Xb.mean(axis=0)).flatten()

    # Stack the two groups but build the AnnData using the *full* per-cell
    # row sums (not just the genes we're testing) so the lognormalization
    # uses the real library size. Pulling Xa_sp / Xb_sp again — not the
    # gene-sliced views — gives us correct library sizes.
    if sp.issparse(Xa_sp) or sp.issparse(Xb_sp):
        X_full = sp.vstack([sp.csr_matrix(Xa_sp),
                            sp.csr_matrix(Xb_sp)]).tocsr()
    else:
        X_full = np.vstack([np.asarray(Xa_sp), np.asarray(Xb_sp)])

    n_g_full = X_full.shape[1]
    ad_tmp = ad.AnnData(X=X_full)
    ad_tmp.obs_names = [f"c{i}" for i in range(n_a + n_b)]
    ad_tmp.var_names = [f"g{j}" for j in range(n_g_full)]
    ad_tmp.obs["group"] = pd.Categorical(
        ["A"] * n_a + ["B"] * n_b, categories=["A", "B"])

    # Canonical scanpy / Seurat preprocessing for cell-level Wilcoxon DE:
    # per-cell library-size normalization then log1p. Without this, the
    # rank test sees raw count differences driven by sequencing depth and
    # returns ribosomal / OxPhos / translation pathways as the top hits
    # (library-size confound, not biology). This is the same recipe v3's
    # plan §B specifies for the lognorm layer; we apply it on-the-fly so
    # the DE result is independent of whether the source h5ad shipped a
    # precomputed lognorm layer.
    sc.pp.normalize_total(ad_tmp, target_sum=1e4)
    sc.pp.log1p(ad_tmp)

    sc.tl.rank_genes_groups(
        ad_tmp, groupby="group", groups=["A"], reference="B",
        method="wilcoxon", n_genes=n_g_full, pts=False,
    )
    res = ad_tmp.uns["rank_genes_groups"]
    names = np.asarray(res["names"]["A"])
    pvals_ranked = np.asarray(res["pvals"]["A"], dtype=float)
    name_to_p = dict(zip(names.tolist(), pvals_ranked.tolist()))
    # Re-index test results to align with the caller's gene_idx ordering.
    # We named genes ``g{j}`` where j is the original column index in
    # the input matrices, so ``f"g{gene_idx[k]}"`` is the right key.
    pvals = np.array([name_to_p.get(f"g{int(j)}", 1.0) for j in gene_idx],
                     dtype=float)
    if not return_scores:
        return mean_a, mean_b, pvals

    scores_ranked = np.asarray(res["scores"]["A"], dtype=float)
    name_to_s = dict(zip(names.tolist(), scores_ranked.tolist()))
    scores = np.array([name_to_s.get(f"g{int(j)}", 0.0) for j in gene_idx],
                      dtype=float)
    return mean_a, mean_b, pvals, scores


def pseudobulk_welch_de(X, obs, idx_a, idx_b, gene_idx, replicate_col):
    """Aggregate raw counts by replicate and run Welch t tests on log2 CPM."""
    from scipy.stats import ttest_ind
    import scipy.sparse as sp

    if replicate_col not in obs.columns:
        raise KeyError(f"replicate column {replicate_col!r} not found in obs")

    def _sum_by_replicate(indices):
        labels = obs.iloc[indices][replicate_col].astype(str).to_numpy()
        rows = []
        reps = []
        for rep in sorted(pd.unique(labels)):
            rep_idx = indices[labels == rep]
            if len(rep_idx) == 0:
                continue
            block = X[rep_idx]
            if sp.issparse(block):
                summed = np.asarray(block.sum(axis=0)).ravel()
            else:
                summed = np.asarray(block).sum(axis=0)
            rows.append(summed.astype(np.float64, copy=False))
            reps.append(rep)
        if not rows:
            return np.empty((0, X.shape[1]), dtype=np.float64), []
        return np.vstack(rows), reps

    counts_a, reps_a = _sum_by_replicate(np.asarray(idx_a, dtype=int))
    counts_b, reps_b = _sum_by_replicate(np.asarray(idx_b, dtype=int))
    if len(reps_a) < 2 or len(reps_b) < 2:
        raise ValueError(
            "Pseudobulk DE needs at least 2 replicates in each group; got "
            f"{len(reps_a)} and {len(reps_b)} for {replicate_col}.")

    def _log2_cpm(counts):
        totals = counts.sum(axis=1).astype(np.float64)
        totals[totals == 0] = 1.0
        return np.log2((counts / totals[:, None]) * 1e6 + 1.0)

    log_a = _log2_cpm(counts_a)[:, gene_idx]
    log_b = _log2_cpm(counts_b)[:, gene_idx]
    mean_a = log_a.mean(axis=0)
    mean_b = log_b.mean(axis=0)
    stat, pvals = ttest_ind(
        log_a, log_b, axis=0, equal_var=False, nan_policy="omit")
    stat = np.nan_to_num(stat, nan=0.0, posinf=0.0, neginf=0.0)
    pvals = np.nan_to_num(pvals, nan=1.0, posinf=1.0, neginf=1.0)
    return {
        "log2fc": mean_a - mean_b,
        "pval": pvals,
        "score": stat,
        "n_bulk_a": len(reps_a),
        "n_bulk_b": len(reps_b),
        "reps_a": reps_a,
        "reps_b": reps_b,
    }


def pseudobulk_deseq2_wald(X, obs, idx_a, idx_b, gene_idx, replicate_col,
                           min_cells=10):
    """Pseudobulk **DESeq2 Wald** DE — the canonical GSEA ranking statistic.

    Aggregates RAW counts per ``replicate_col`` (animal/sample for mouse, donor
    for human) within each group and fits DESeq2, returning the Wald statistic
    (log2FC / lfcSE) as ``score``. This is what ``run_prerank_gsea`` ranks by —
    a signed, variance-aware metric that, unlike raw log2FC, does not over-rank
    noisy low-count genes. Per-replicate pseudobulk avoids the pseudoreplication
    that inflates cell-level tests on multi-animal / multi-donor data.

    Design is **paired** (``~replicate + group``, controlling replicate/donor
    variance) whenever >=2 replicates contribute >= ``min_cells`` cells to BOTH
    groups; otherwise it falls back to **unpaired** (``~group``). Paired matches
    the manuscript figure method for subtype-vs-rest contrasts (every donor on
    both sides). Only replicate-groups with >= ``min_cells`` cells form a sample.

    Return contract mirrors ``pseudobulk_welch_de`` (arrays aligned to
    ``gene_idx``; NaN score for genes DESeq2's low-count filter drops), plus a
    ``design`` key ('paired'/'unpaired').
    """
    import scipy.sparse as sp
    from pydeseq2.dds import DeseqDataSet
    from pydeseq2.ds import DeseqStats

    gene_idx = np.asarray(gene_idx, dtype=int)

    def _agg(indices, grp):
        indices = np.asarray(indices, dtype=int)
        labels = obs.iloc[indices][replicate_col].astype(str).to_numpy()
        rows, reps = {}, []
        for rep in sorted(pd.unique(labels)):
            sel = indices[labels == rep]
            if len(sel) < min_cells:                       # per-replicate cell guard
                continue
            block = X[sel][:, gene_idx]
            summed = (np.asarray(block.sum(axis=0)).ravel()
                      if sp.issparse(block) else np.asarray(block).sum(axis=0))
            rows[rep] = np.rint(summed).astype(np.int64); reps.append(rep)
        return rows, reps

    agg_a, reps_a = _agg(idx_a, "A")
    agg_b, reps_b = _agg(idx_b, "B")
    if len(reps_a) < 2 or len(reps_b) < 2:
        raise ValueError(
            f"Pseudobulk DESeq2 needs >=2 replicates (with >={min_cells} cells) "
            f"per group; got {len(reps_a)} and {len(reps_b)} for {replicate_col}.")

    shared = [r for r in reps_a if r in agg_b]
    paired = len(shared) >= 2
    if paired:                                             # one A + one B per shared replicate
        sids = [f"{r}__A" for r in shared] + [f"{r}__B" for r in shared]
        mat = [agg_a[r] for r in shared] + [agg_b[r] for r in shared]
        rep_lab = shared + shared
        grp_lab = ["A"] * len(shared) + ["B"] * len(shared)
    else:
        sids = [f"{r}__A" for r in reps_a] + [f"{r}__B" for r in reps_b]
        mat = [agg_a[r] for r in reps_a] + [agg_b[r] for r in reps_b]
        rep_lab = reps_a + reps_b
        grp_lab = ["A"] * len(reps_a) + ["B"] * len(reps_b)

    counts = pd.DataFrame(np.vstack(mat), index=sids,
                          columns=[str(j) for j in gene_idx])
    meta = pd.DataFrame(
        {"replicate": pd.Categorical(rep_lab),
         "group": pd.Categorical(grp_lab, categories=["B", "A"])},
        index=sids)
    # DESeq2 low-count guard (the caller's >=10% detection filter already
    # removed noise genes; this drops any residual all-near-zero columns).
    keep = (counts.sum(axis=0).values >= 10) & ((counts.values > 0).sum(axis=0) >= 2)

    design = ["replicate", "group"] if paired else ["group"]
    dds = DeseqDataSet(counts=counts.loc[:, keep].astype(int), metadata=meta,
                       design_factors=design, ref_level=["group", "B"], quiet=True)
    dds.deseq2()
    st = DeseqStats(dds, contrast=["group", "A", "B"], quiet=True)
    st.summary()
    res = st.results_df
    lfc, stat, pv = (res["log2FoldChange"].to_dict(), res["stat"].to_dict(),
                     res["pvalue"].to_dict())

    n = len(gene_idx)
    log2fc = np.full(n, np.nan); score = np.full(n, np.nan); pval = np.full(n, 1.0)
    for k, j in enumerate(gene_idx):
        key = str(j)
        if key in stat:
            log2fc[k] = lfc.get(key, np.nan); score[k] = stat.get(key, np.nan)
            p = pv.get(key, np.nan); pval[k] = p if np.isfinite(p) else 1.0
    n_a = len(shared) if paired else len(reps_a)
    n_b = len(shared) if paired else len(reps_b)
    return {"log2fc": log2fc, "pval": pval, "score": score,
            "n_bulk_a": n_a, "n_bulk_b": n_b, "design": "paired" if paired else "unpaired",
            "reps_a": reps_a, "reps_b": reps_b}


# Backwards-compat alias for any caller that still imports the legacy name.
sparse_welch_t = sparse_wilcoxon_de


def build_volcano_figure(de_df, a_name, b_name):
    """Build a Plotly volcano plot from DE results DataFrame."""
    if de_df is None or de_df.empty:
        return None

    df = de_df.copy()
    df["neg_log10_padj"] = -np.log10(df["padj"].clip(lower=1e-300))

    # Classify points
    sig_up = (df["padj"] < 0.05) & (df["log2FC"] > 1)
    sig_down = (df["padj"] < 0.05) & (df["log2FC"] < -1)

    fig = go.Figure()

    # Non-significant
    ns = ~sig_up & ~sig_down
    if ns.any():
        fig.add_trace(go.Scattergl(
            x=df.loc[ns, "log2FC"],
            y=df.loc[ns, "neg_log10_padj"],
            mode="markers",
            marker=dict(size=5, color="#cccccc", opacity=0.6),
            name="NS",
            text=df.loc[ns, "gene"],
            hovertemplate="%{text}<br>log2FC: %{x:.2f}<br>-log10(padj): %{y:.1f}<extra></extra>",
        ))
    # Significant up
    if sig_up.any():
        fig.add_trace(go.Scattergl(
            x=df.loc[sig_up, "log2FC"],
            y=df.loc[sig_up, "neg_log10_padj"],
            mode="markers+text",
            marker=dict(size=7, color="#d62728", opacity=0.8),
            name=f"Up in {a_name}",
            text=df.loc[sig_up, "gene"],
            textposition="top center",
            textfont=dict(size=8),
            hovertemplate="%{text}<br>log2FC: %{x:.2f}<br>-log10(padj): %{y:.1f}<extra></extra>",
        ))
    # Significant down
    if sig_down.any():
        fig.add_trace(go.Scattergl(
            x=df.loc[sig_down, "log2FC"],
            y=df.loc[sig_down, "neg_log10_padj"],
            mode="markers+text",
            marker=dict(size=7, color="#1f77b4", opacity=0.8),
            name=f"Up in {b_name}",
            text=df.loc[sig_down, "gene"],
            textposition="top center",
            textfont=dict(size=8),
            hovertemplate="%{text}<br>log2FC: %{x:.2f}<br>-log10(padj): %{y:.1f}<extra></extra>",
        ))

    # Threshold lines
    fig.add_hline(y=-np.log10(0.05), line_dash="dash", line_color="gray", opacity=0.5)
    fig.add_vline(x=1, line_dash="dash", line_color="gray", opacity=0.5)
    fig.add_vline(x=-1, line_dash="dash", line_color="gray", opacity=0.5)

    fig.update_layout(
        xaxis_title="log2 Fold Change",
        yaxis_title="-log10(adjusted p-value)",
        height=350,
        margin=dict(l=50, r=20, t=30, b=50),
        legend=dict(font=dict(size=9, family=_FONT)),
        showlegend=True,
        **_FIG_DEFAULTS,
    )
    return fig


def build_violin_figure(expr, subtypes_or_obs, gene_name, log_xform=True,
                        scale_label=None, color_map=None):
    """Build a Plotly violin plot of gene expression per subtype.

    Parameters
    ----------
    subtypes_or_obs : np.ndarray or pd.DataFrame
        Either a numpy array of subtype labels (preferred, faster) or
        a pandas DataFrame with a subtype column (legacy compat).
    scale_label : str, optional
        Custom scale label (e.g. "ALRA") for the y-axis.
    color_map : dict, optional
        Group-label -> hex color, matching the active grouping's UMAP palette
        (Gaertner subtypes / Yaghmaeian neighborhoods / K-means clusters). When
        omitted, falls back to the Gaertner SUBTYPE_COLORS so each violin is
        colored per cluster exactly like the 3D UMAP.
    """
    _palette = color_map if color_map else SUBTYPE_COLORS
    if expr is None or len(expr) == 0:
        return None

    vals = np.log1p(expr) if log_xform else expr.copy()
    if scale_label:
        label = f"{gene_name} ({scale_label})"
    elif log_xform:
        label = f"{gene_name} (log1p)"
    else:
        label = gene_name

    if isinstance(subtypes_or_obs, np.ndarray):
        subtypes = subtypes_or_obs
    else:
        _st_col = ("elife_cluster_name" if "elife_cluster_name" in subtypes_or_obs.columns
                    else "predicted_cluster_name")
        subtypes = subtypes_or_obs[_st_col].values

    # Order groups numerically when they are numeric labels (k-means cluster
    # ids: "0","1",...,"10" sort ascending, not lexicographically "0","1","10").
    _uniq = np.unique(subtypes)
    if all(str(s).lstrip("-").isdigit() for s in _uniq):
        _order = sorted(_uniq, key=lambda s: int(s))
    else:
        _order = sorted(_uniq)
    fig = go.Figure()
    for st in _order:
        mask = subtypes == st
        color = _palette.get(st, "#888888")
        yv = vals[mask]
        n = int(mask.sum())
        med = float(np.median(yv)) if n else 0.0
        # One concise tooltip per violin (name + median + n) instead of Plotly's
        # default min/Q1/median/Q3/max/mean dump, which read as "crazy busy".
        fig.add_trace(go.Violin(
            y=yv,
            name=st,
            box_visible=True,
            meanline_visible=True,
            line_color=color,
            fillcolor=color,
            opacity=0.6,
            points=False,
            hoveron="violins",
            hovertemplate=(f"<b>{st}</b><br>median {med:.2f}"
                           f"<br>{n:,} cells<extra></extra>"),
        ))

    fig.update_layout(
        yaxis_title=label,
        height=350,
        margin=dict(l=50, r=20, t=30, b=80),
        xaxis_tickangle=-45,
        showlegend=False,
        **_FIG_DEFAULTS,
    )
    return fig


def build_gene_correlation_figure(expr_a, expr_b, gene_a, gene_b,
                                  group_labels, color_map, log_xform=True,
                                  scale_label=None):
    """Build a per-group mean gene-gene correlation scatter with regression line.

    One dot per group (mean expression), colored by group color, with
    Pearson r and Spearman rho statistics and a line of best fit.

    Parameters
    ----------
    expr_a, expr_b : np.ndarray
        Raw expression arrays (all cells, pre-filtered).
    gene_a, gene_b : str
        Gene names for axis labels.
    group_labels : np.ndarray
        Group label per cell (e.g. Leiden cluster, Gaertner subtype, Yaghmaeian).
    color_map : dict
        Mapping from group label -> hex color.
    log_xform : bool
        Whether to log1p-transform expression values.
    scale_label : str, optional
        Custom scale label (e.g. "ALRA") for axis labels.
    """
    from scipy.stats import pearsonr, spearmanr

    va = np.log1p(expr_a) if log_xform else expr_a.copy()
    vb = np.log1p(expr_b) if log_xform else expr_b.copy()

    # Compute per-group means
    unique_groups = sorted(np.unique(group_labels),
                           key=lambda x: (int(x) if x.isdigit() else float('inf'), x))
    means_a = []
    means_b = []
    counts = []
    for g in unique_groups:
        m = group_labels == g
        means_a.append(va[m].mean())
        means_b.append(vb[m].mean())
        counts.append(m.sum())
    means_a = np.array(means_a)
    means_b = np.array(means_b)
    counts = np.array(counts)
    colors = [color_map.get(str(g), "#888888") for g in unique_groups]

    # Statistics
    if len(means_a) >= 3:
        r_val, r_pval = pearsonr(means_a, means_b)
        rho_val, rho_pval = spearmanr(means_a, means_b)
    else:
        r_val, r_pval, rho_val, rho_pval = 0, 1, 0, 1

    fig = go.Figure()

    # One trace per group for proper legend
    for i, g in enumerate(unique_groups):
        fig.add_trace(go.Scatter(
            x=[means_a[i]], y=[means_b[i]],
            mode="markers",
            marker=dict(
                size=np.clip(8 + np.log1p(counts[i]) * 2, 10, 24),
                color=colors[i],
                line=dict(width=1, color="#333333"),
            ),
            name=f"{g} (n={counts[i]:,})",
            showlegend=True,
            hovertemplate=(
                f"<b>{g}</b><br>"
                f"n = {counts[i]:,}<br>"
                f"Mean {gene_a}: " + "%{x:.3f}<br>"
                f"Mean {gene_b}: " + "%{y:.3f}"
                "<extra></extra>"
            ),
        ))

    # Line of best fit
    if len(means_a) >= 2:
        z = np.polyfit(means_a, means_b, 1)
        x_line = np.linspace(means_a.min(), means_a.max(), 100)
        y_line = np.polyval(z, x_line)
        fig.add_trace(go.Scatter(
            x=x_line, y=y_line,
            mode="lines",
            line=dict(color="#555555", width=2, dash="dash"),
            showlegend=False,
            hoverinfo="skip",
        ))

    if scale_label:
        label_a = f"Mean {gene_a} ({scale_label})"
        label_b = f"Mean {gene_b} ({scale_label})"
    elif log_xform:
        label_a = f"Mean {gene_a} (log1p)"
        label_b = f"Mean {gene_b} (log1p)"
    else:
        label_a = f"Mean {gene_a}"
        label_b = f"Mean {gene_b}"

    stats_text = (
        f"Pearson r = {r_val:.3f} (p = {r_pval:.2e})"
        f"  |  Spearman rho = {rho_val:.3f} (p = {rho_pval:.2e})"
    )

    fig.update_layout(
        xaxis_title=label_a,
        yaxis_title=label_b,
        title=dict(text=stats_text, font=dict(size=11, family=_FONT)),
        height=420,
        margin=dict(l=50, r=20, t=60, b=50),
        legend=dict(font=dict(size=9, family=_FONT)),
        **_FIG_DEFAULTS,
    )
    return fig


def build_composition_figure(label_arr, sample_vals, color_map=None):
    """Build a stacked bar chart of label composition per sample.

    Parameters
    ----------
    label_arr : np.ndarray
        Category labels per cell (subtype, cluster, NBH, etc.).
    sample_vals : np.ndarray
        Sample labels array.
    color_map : dict, optional
        Mapping from label -> hex color.  Falls back to SUBTYPE_COLORS.
    """
    if label_arr is None or sample_vals is None:
        return None
    if color_map is None:
        color_map = SUBTYPE_COLORS

    # Numpy-based crosstab (avoids pandas overhead)
    unique_samples = sorted(np.unique(sample_vals))
    unique_labels = sorted(np.unique(label_arr),
                           key=lambda x: (int(x) if str(x).isdigit() else float('inf'), str(x)))
    counts = np.zeros((len(unique_samples), len(unique_labels)))
    sample_idx = {s: i for i, s in enumerate(unique_samples)}
    label_idx = {st: j for j, st in enumerate(unique_labels)}
    for s, st in zip(sample_vals, label_arr):
        counts[sample_idx[s], label_idx[st]] += 1
    # Normalize each row to proportions
    row_sums = counts.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1
    props = counts / row_sums

    fig = go.Figure()
    for j, lbl in enumerate(unique_labels):
        color = color_map.get(str(lbl), "#888888")
        fig.add_trace(go.Bar(
            x=unique_samples,
            y=props[:, j],
            name=str(lbl),
            marker_color=color,
        ))

    fig.update_layout(
        barmode="stack",
        yaxis_title="Proportion",
        xaxis_title="Sample",
        height=350,
        margin=dict(l=50, r=20, t=30, b=50),
        legend=dict(font=dict(size=8, family=_FONT)),
        **_FIG_DEFAULTS,
    )
    return fig


def build_probability_heatmap(old_subtypes, nbh_labels,
                              row_label="Rows", col_label="Columns"):
    """Build a cross-tabulation heatmap of the row grouping vs the column
    grouping (the user picks both axes).

    Rows are grouped by family (prefix before _ or :), columns are ordered
    by hierarchical clustering (dendrogram) for visual clarity.

    Parameters
    ----------
    old_subtypes : np.ndarray
        Row-grouping label per cell.
    nbh_labels : np.ndarray
        Column-grouping label per cell.
    row_label, col_label : str
        Display names for the chosen groupings (axis titles + hover).
    """
    from scipy.cluster.hierarchy import linkage, leaves_list
    from scipy.spatial.distance import pdist

    if old_subtypes is None or nbh_labels is None:
        return None
    if len(old_subtypes) == 0:
        return None

    # Build cross-tabulation: rows = old subtypes, cols = NBH labels
    unique_old = sorted(np.unique(old_subtypes))
    unique_nbh = sorted(np.unique(nbh_labels))

    matrix = np.zeros((len(unique_old), len(unique_nbh)))
    old_to_idx = {v: i for i, v in enumerate(unique_old)}
    nbh_to_idx = {v: i for i, v in enumerate(unique_nbh)}

    for o, n in zip(old_subtypes, nbh_labels):
        matrix[old_to_idx[o], nbh_to_idx[n]] += 1

    # Normalize each row to show fraction (what % of each old subtype → each NBH)
    row_sums = matrix.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1
    matrix_norm = matrix / row_sums

    # --- Dendrogram ordering of columns (NBH labels) ---
    if matrix_norm.shape[1] > 2:
        col_dist = pdist(matrix_norm.T, metric="cosine")
        col_dist = np.nan_to_num(col_dist, nan=0.0)
        col_link = linkage(col_dist, method="average")
        col_order = leaves_list(col_link)
    else:
        col_order = np.arange(matrix_norm.shape[1])
    ordered_nbh = [unique_nbh[i] for i in col_order]
    matrix_norm = matrix_norm[:, col_order]

    # --- Group rows by family (prefix before _ or :) ---
    def _get_family(name):
        for sep in ("_", ":"):
            if sep in name:
                return name.split(sep)[0]
        return name

    families = [_get_family(s) for s in unique_old]
    # Sort rows: first by family name, then by subtype name within family
    row_order = sorted(range(len(unique_old)), key=lambda i: (families[i], unique_old[i]))
    ordered_old = [unique_old[i] for i in row_order]
    matrix_norm = matrix_norm[row_order]
    # Normalized shares, not long-tailed data; keep the full range.
    zmin, zmax = fraction_color_limits(matrix_norm)

    fig = go.Figure(data=go.Heatmap(
        z=matrix_norm,
        x=ordered_nbh,
        y=ordered_old,
        colorscale="Viridis",
        zmin=zmin,
        zmax=zmax,
        colorbar=dict(title="Fraction"),
        hovertemplate=(
            f"{row_label}: %{{y}}<br>"
            f"{col_label}: %{{x}}<br>"
            "Fraction: %{z:.3f}<extra></extra>"
        ),
    ))
    fig.update_layout(
        xaxis_title=col_label,
        yaxis_title=row_label,
        height=max(500, len(ordered_old) * 22),
        margin=dict(l=160, r=20, t=30, b=120),
        xaxis_tickangle=-45,
        yaxis=dict(dtick=1),
        **_FIG_DEFAULTS,
    )
    return fig


def compute_gene_set_score(gene_list, get_gene_expression_fn, n_cells,
                            gene_names=None, gene_means=None,
                            n_bins=25, n_ctrl=50, random_state=SEED):
    """Background-corrected gene set scoring (Tirosh et al. 2016 / scanpy score_genes).

    For each gene in the set, samples n_ctrl expression-level-matched control genes
    from the same mean-expression bin and subtracts their mean. This removes the
    bias where highly-expressed genes inflate scores.

    v3: removed v2's silent mean-z-score fallback path (data.py always
    provides ``gene_means``, so the fallback was dead-but-dangerous code
    that masked control-set bugs). Returns (scores, matched_genes,
    missing_genes).
    """
    from collections import defaultdict

    if gene_means is None or gene_names is None:
        raise ValueError(
            "compute_gene_set_score now requires gene_means and gene_names "
            "(v3: the v2 silent mean-z-score fallback path was removed).")

    matched = []
    exprs = []
    missing = []
    matched_indices = []

    gene_lower_idx = {g.lower(): i for i, g in enumerate(gene_names)}

    for gene in gene_list:
        gene = gene.strip()
        if not gene:
            continue
        expr = get_gene_expression_fn(gene)
        if expr is not None:
            matched.append(gene)
            exprs.append(expr)
            matched_indices.append(gene_lower_idx.get(gene.lower()))
        else:
            missing.append(gene)

    if len(exprs) < 2:
        return None, matched, missing
    if not all(i is not None for i in matched_indices):
        raise ValueError(
            "compute_gene_set_score: at least one matched gene was missing "
            "from gene_names (canonical Tirosh scoring requires every gene "
            "to be in the var_names index).")

    mat = np.stack(exprs, axis=0)  # (n_set_genes, n_cells)

    # Canonical Tirosh: sample n_ctrl control genes per bin and subtract mean.
    percentiles = np.percentile(gene_means, np.linspace(0, 100, n_bins + 1))
    all_bins = np.digitize(gene_means, percentiles[1:-1])  # 0..n_bins-1

    bin_to_idx = defaultdict(list)
    for i, b in enumerate(all_bins):
        bin_to_idx[b].append(i)

    rng = np.random.default_rng(random_state)
    set_idx_set = set(matched_indices)
    ctrl_exprs = []

    for gene_idx in matched_indices:
        b = all_bins[gene_idx]
        pool = [p for p in bin_to_idx[b] if p not in set_idx_set]
        if len(pool) == 0:
            continue
        n_sample = min(n_ctrl, len(pool))
        ctrl_idxs = rng.choice(pool, n_sample, replace=False)
        for ci in ctrl_idxs:
            ctrl_expr = get_gene_expression_fn(gene_names[ci])
            if ctrl_expr is not None:
                ctrl_exprs.append(ctrl_expr)

    if len(ctrl_exprs) < 2:
        raise ValueError(
            "compute_gene_set_score: couldn't sample enough background "
            "control genes (n_bins / n_ctrl too small for this gene set).")
    ctrl_mat = np.stack(ctrl_exprs, axis=0)
    scores = (mat.mean(axis=0) - ctrl_mat.mean(axis=0)).astype(np.float32)
    return scores, matched, missing


# ---------------------------------------------------------------------------
# GSEA / GO enrichment
# ---------------------------------------------------------------------------

# v3: separate Mouse and Human library catalogs. The user picks organism
# explicitly in the UI; we never silently substitute. Display-name → lib list.
GSEA_LIBRARIES_MOUSE = {
    "Canonical Pathways (KEGG/Reactome/Wiki)": [
        "KEGG_2026",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Mouse",
    ],
    "All Gene Sets (Combined)": [
        "MSigDB_Hallmark_2020",
        "KEGG_2026",
        "KEGG_2019_Mouse",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Mouse",
        "GO_Biological_Process_2026",
        "GO_Cellular_Component_2026",
        "GO_Molecular_Function_2026",
        "GO_Biological_Process_2025",
        "GO_Cellular_Component_2025",
        "GO_Molecular_Function_2025",
    ],
    "MSigDB_Hallmark_2020": ["MSigDB_Hallmark_2020"],
    "GO_Biological_Process_2026": ["GO_Biological_Process_2026"],
    "GO_Cellular_Component_2026": ["GO_Cellular_Component_2026"],
    "GO_Molecular_Function_2026": ["GO_Molecular_Function_2026"],
    "GO_Biological_Process_2025": ["GO_Biological_Process_2025"],
    "GO_Cellular_Component_2025": ["GO_Cellular_Component_2025"],
    "GO_Molecular_Function_2025": ["GO_Molecular_Function_2025"],
    "KEGG_2026": ["KEGG_2026"],
    "KEGG_2019_Mouse": ["KEGG_2019_Mouse"],
    "Reactome_Pathways_2024": ["Reactome_Pathways_2024"],
    "WikiPathways_2024_Mouse": ["WikiPathways_2024_Mouse"],
}
GSEA_LIBRARIES_HUMAN = {
    "Canonical Pathways (C2-style)": [
        "KEGG_2026",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Human",
        "BioCarta_2016",
    ],
    "All Gene Sets (Combined)": [
        "MSigDB_Hallmark_2020",
        "KEGG_2026",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Human",
        "BioCarta_2016",
        "GO_Biological_Process_2026",
        "GO_Cellular_Component_2026",
        "GO_Molecular_Function_2026",
        "GO_Biological_Process_2025",
        "GO_Cellular_Component_2025",
        "GO_Molecular_Function_2025",
    ],
    "MSigDB_Hallmark_2020": ["MSigDB_Hallmark_2020"],
    "MSigDB C2 (Combined)": [
        "KEGG_2026",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Human",
        "BioCarta_2016",
    ],
    "GO_Biological_Process_2026": ["GO_Biological_Process_2026"],
    "GO_Cellular_Component_2026": ["GO_Cellular_Component_2026"],
    "GO_Molecular_Function_2026": ["GO_Molecular_Function_2026"],
    "GO_Biological_Process_2025": ["GO_Biological_Process_2025"],
    "GO_Cellular_Component_2025": ["GO_Cellular_Component_2025"],
    "GO_Molecular_Function_2025": ["GO_Molecular_Function_2025"],
    "KEGG_2026": ["KEGG_2026"],
    "Reactome_Pathways_2024": ["Reactome_Pathways_2024"],
    "WikiPathways_2024_Human": ["WikiPathways_2024_Human"],
    "BioCarta_2016": ["BioCarta_2016"],
}
# Back-compat alias for any v2 code that still imports GSEA_LIBRARIES.
GSEA_LIBRARIES = GSEA_LIBRARIES_MOUSE


def _libs_for_organism(organism):
    """Return the right display-name → lib-list dict for an organism."""
    if organism == "Mouse":
        return GSEA_LIBRARIES_MOUSE
    if organism == "Human":
        return GSEA_LIBRARIES_HUMAN
    raise ValueError(f"organism must be 'Mouse' or 'Human'; got {organism!r}")


def select_default_libraries(organism, params):
    """Return default library names from a GSEAParams object."""
    if organism == "Mouse":
        return tuple(params.libraries_mouse)
    if organism == "Human":
        return tuple(params.libraries_human)
    raise ValueError(f"Unknown organism: {organism!r}")


def _resolve_library_names(library_display_name, organism):
    """Resolve a display label or explicit iterable to concrete Enrichr libs."""
    if isinstance(library_display_name, str):
        libs_map = _libs_for_organism(organism)
        lib_names = tuple(libs_map.get(library_display_name,
                                       [library_display_name]))
    else:
        lib_names = tuple(library_display_name)
    _validate_lib_organism(lib_names, organism)
    return lib_names


def run_prerank(de_df, *, libraries, organism="Mouse", **kwargs):
    """Public prerank wrapper accepting explicit library names.

    This small API is used by tests and scripts that want to validate the
    exact library set before any network-backed Enrichr request is made.
    """
    libraries = tuple(libraries)
    _validate_lib_organism(libraries, organism)
    display = libraries[0] if len(libraries) == 1 else libraries
    return run_prerank_gsea(de_df, display, organism=organism, **kwargs)


def run_ora(de_df, *, libraries, organism="Mouse", **kwargs):
    """Public ORA wrapper accepting explicit library names."""
    libraries = tuple(libraries)
    _validate_lib_organism(libraries, organism)
    display = libraries[0] if len(libraries) == 1 else libraries
    return run_ora_enrichment(de_df, display, organism=organism, **kwargs)


def _validate_lib_organism(lib_names, organism):
    """Hard-fail if any library name contains the other-organism tag."""
    wrong_tag = "_Mouse" if organism == "Human" else "_Human"
    bad = [l for l in lib_names if wrong_tag in l]
    if bad:
        raise ValueError(
            f"organism={organism!r} but libraries contain {wrong_tag}: {bad}. "
            f"v3 refuses to silently mix organism / library sets.")


def _fetch_enrichr_library(lib_name, organism):
    """Bytes-tolerant Enrichr fetch that works around gseapy 1.1.11 bug.

    gseapy.parser.download_library passes ``decode_unicode="utf-8"`` (a str,
    not bool) to ``requests.iter_lines``; for Enrichr endpoints that omit a
    charset (e.g. ``KEGG_2019_Mouse``, ``WikiPathways_2024_Mouse``) the
    response stays as raw bytes and ``line.strip().split("\\t")`` then raises
    ``TypeError: a bytes-like object is required, not 'str'``.

    This wrapper tries gseapy first (so we inherit its on-disk cache), and
    on TypeError falls through to a direct ``requests.get`` that decodes
    each line. The cache file gseapy expects is then written so subsequent
    calls hit the fast path.
    """
    import gseapy as gp

    try:
        return gp.get_library(name=lib_name, organism=organism)
    except TypeError as e:
        if "bytes-like" not in str(e):
            raise

    import os
    import requests
    from gseapy.parser import DEFAULT_CACHE_PATH

    # Mouse + Human Enrichr libraries both live under /Enrichr (the library
    # name itself disambiguates species). Only Fly/Yeast/Worm/Fish use a
    # species-prefixed modEnrichr endpoint, which we don't ship for in v3.
    db_map = {"Human": "Enrichr", "Mouse": "Enrichr"}
    database = db_map.get(organism)
    if database is None:
        raise ValueError(
            f"organism={organism!r} not supported by Enrichr fallback fetch.")

    url = (f"http://maayanlab.cloud/{database}/geneSetLibrary"
           f"?mode=text&libraryName={lib_name}")
    resp = requests.get(url, timeout=60, stream=True)
    if not resp.ok:
        raise LookupError(
            f"Enrichr fetch failed for {lib_name!r} ({organism}): "
            f"HTTP {resp.status_code}. v3 refuses to silently substitute "
            f"a different library.")

    gene_sets = {}
    for raw in resp.iter_lines(chunk_size=4096):
        if not raw:
            continue
        line = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        parts = line.strip().split("\t")
        if len(parts) < 3:
            continue
        term = parts[0]
        genes = [p.split(",")[0] for p in parts[2:] if p]
        gene_sets[term] = [g for g in genes if g]

    if not gene_sets:
        raise LookupError(
            f"Enrichr returned an empty library for {lib_name!r} ({organism}).")

    try:
        os.makedirs(DEFAULT_CACHE_PATH, exist_ok=True)
        cache_path = os.path.join(DEFAULT_CACHE_PATH,
                                  f"{database}.{lib_name}.gmt")
        with open(cache_path, "w") as fh:
            for term, genes in gene_sets.items():
                fh.write(f"{term}\t{lib_name}\t" + "\t".join(genes) + "\n")
    except Exception:
        pass  # cache write failure is non-fatal

    return gene_sets


@lru_cache(maxsize=8)
def _load_combined_library(lib_names, organism):
    """Load and merge multiple Enrichr libraries into one dict.

    v3: organism is explicit, validated upfront, and routed through the
    bytes-tolerant ``_fetch_enrichr_library`` so KEGG_2019_Mouse /
    WikiPathways_2024_Mouse don't trip gseapy's str/bytes bug.
    """
    combined = {}
    prefix_map = {
        "KEGG_2026":              "[KEGG]",
        "KEGG_2019_Mouse":        "[KEGG]",
        "Reactome_Pathways_2024": "[Reactome]",
        "WikiPathways_2024_Human": "[WikiPath]",
        "WikiPathways_2024_Mouse": "[WikiPath]",
        "BioCarta_2016":          "[BioCarta]",
        "MSigDB_Hallmark_2020":   "[Hallmark]",
        "GO_Biological_Process_2026": "[GO BP 2026]",
        "GO_Cellular_Component_2026": "[GO CC 2026]",
        "GO_Molecular_Function_2026": "[GO MF 2026]",
        "GO_Biological_Process_2025": "[GO BP 2025]",
        "GO_Cellular_Component_2025": "[GO CC 2025]",
        "GO_Molecular_Function_2025": "[GO MF 2025]",
    }
    use_prefixes = len(lib_names) > 1
    for lib_name in lib_names:
        gene_sets = _fetch_enrichr_library(lib_name, organism)
        prefix = prefix_map.get(lib_name, f"[{lib_name}]") if use_prefixes else ""
        for term, genes in gene_sets.items():
            key = f"{prefix} {term}" if prefix else term
            combined[key] = genes
    return combined


#: Gene-set size bounds, shared by preranked GSEA and ORA so both report from
#: the SAME term universe. 15-500 is the Broad GSEA default and gseapy's own
#: ``prerank`` default: below ~15 an enrichment score can be carried by two or
#: three genes and the NES normalisation is unreliable, above 500 the set is too
#: generic to interpret. ORA used to use a floor of 5, which on this atlas tested
#: 3,034 canonical-pathway terms where GSEA tested 1,316 -- so switching method
#: in the UI silently changed the term universe, and the BH family with it.
#: Sizes are measured AFTER intersecting the set with the tested background.
GENE_SET_MIN_SIZE = 15
GENE_SET_MAX_SIZE = 500


def _count_testable_gene_sets(gene_sets, ranked_genes,
                              min_size=GENE_SET_MIN_SIZE,
                              max_size=GENE_SET_MAX_SIZE):
    ranked = {str(g).upper() for g in ranked_genes}
    n = 0
    for genes in gene_sets.values():
        overlap = {str(g).upper() for g in genes} & ranked
        if min_size <= len(overlap) <= max_size:
            n += 1
    return n


def run_prerank_gsea(de_df_full, library_display_name, permutation_num=1000,
                     organism="Mouse", ortholog_table=None):
    """Run canonical pre-ranked GSEA (``gseapy.prerank``) on full DE results.

    Ranking statistic (v4): the **pseudobulk DESeq2 Wald statistic** (the ``score``
    column from ``pseudobulk_deseq2_wald``) — signed and variance-aware. log2FC
    ranking has been removed: raw log2FC over-ranks noisy low-count genes. For
    cell-level DE the ``score`` column is the Wilcoxon z-statistic (also signed),
    but the canonical GSEA input is pseudobulk-DESeq2 Wald.

    Other invariants:
    - ``organism`` explicit; default Mouse (consensus data is mouse). When
      organism="Human", mouse → human mapping uses the lab's ortholog TSV.
    - Library set must match organism; mismatch raises (no silent substitute).
    """
    import gseapy as gp

    if de_df_full is None or de_df_full.empty:
        return None

    if "score" not in de_df_full.columns:
        raise ValueError(
            "run_prerank_gsea ranks by the DE test statistic ('score' column, "
            "pseudobulk DESeq2 Wald). The DE result has no 'score' column.")
    tie_col = "pval" if "pval" in de_df_full.columns else (
        "padj" if "padj" in de_df_full.columns else None)
    required_cols = ["gene", "score"] + ([tie_col] if tie_col else [])
    df = de_df_full.dropna(subset=required_cols).copy()
    if len(df) < 50:
        return None

    lib_names = _resolve_library_names(library_display_name, organism)

    # Map genes ONLY when scoring human libraries from MOUSE-cased data. A
    # native-human atlas (gene_case=upper, e.g. SOX6) already has human symbols;
    # mapping them through the mouse→human table would drop everything.
    if organism == "Human" and not _genes_look_human(df["gene"]):
        if ortholog_table is None:
            ortholog_table = _load_ortholog_table()
        df["gene"] = df["gene"].map(ortholog_table)
        df = df.dropna(subset=["gene"])  # drop unmapped, no .upper() fallback

    df["rank_score"] = df["score"].astype(float)     # pseudobulk DESeq2 Wald stat
    df["_rank_tie_p"] = (
        pd.to_numeric(df[tie_col], errors="coerce").fillna(1.0)
        if tie_col else 1.0
    )
    rnk = df[["gene", "rank_score", "_rank_tie_p"]].sort_values(
        ["rank_score", "_rank_tie_p", "gene"], ascending=[False, True, True])
    rnk = rnk[["gene", "rank_score"]]
    rnk.columns = ["gene", "score"]
    # Enrichr stores every library — including _Mouse / _Human — with
    # UPPERCASE gene symbols (a storage convention, not a species swap).
    # Case-aligning same-organism symbols for matching is NOT the silent
    # mouse→human .upper() conversion the v3 plan forbids; it's literally
    # the only way the rank list can match the gmt. Display labels are
    # not affected because gseapy reports terms (not genes) in res2d.
    rnk["gene"] = rnk["gene"].astype(str).str.upper()
    rnk = rnk.drop_duplicates(subset="gene", keep="first")

    # Always fetch via the bytes-tolerant wrapper. Even single libraries
    # need this — KEGG_2019_Mouse / WikiPathways_2024_Mouse hit gseapy's
    # str/bytes bug if we let gp.prerank fetch by name internally.
    gene_sets = _load_combined_library(tuple(lib_names), organism)
    if not gene_sets:
        return None
    n_gene_sets_tested = _count_testable_gene_sets(
        gene_sets, rnk["gene"],
        min_size=GENE_SET_MIN_SIZE, max_size=GENE_SET_MAX_SIZE)

    result = gp.prerank(
        rnk=rnk,
        gene_sets=gene_sets,
        min_size=GENE_SET_MIN_SIZE,
        max_size=GENE_SET_MAX_SIZE,
        permutation_num=permutation_num,
        threads=4,
        no_plot=True,
        seed=SEED,
    )
    res_df = result.res2d
    if res_df.empty:
        return None

    for col in ["NES", "FDR q-val", "FWER p-val", "NOM p-val"]:
        if col in res_df.columns:
            res_df[col] = pd.to_numeric(res_df[col], errors="coerce")

    # Paper-style threshold: FDR-adjusted p < 0.05.
    fdr_col = "FDR q-val" if "FDR q-val" in res_df.columns else "fdr"
    res_df["significant"] = res_df[fdr_col] < 0.05
    nes_col = "NES" if "NES" in res_df.columns else "nes"
    res_df["abs_NES"] = res_df[nes_col].abs()
    n_significant = int(res_df["significant"].sum())
    res_df = res_df.sort_values(
        ["significant", "abs_NES"], ascending=[False, False]).head(100)
    res_df = res_df.drop(columns=["abs_NES"], errors="ignore")
    res_df = res_df.reset_index(drop=True)
    res_df.attrs.update({
        "n_significant": n_significant,
        "n_returned": len(res_df),
        "n_ranked_genes": len(rnk),
        "n_gene_sets_input": len(gene_sets),
        "n_gene_sets_tested": n_gene_sets_tested,
        "libraries": tuple(lib_names),
        "fdr_threshold": 0.05,
    })
    return res_df


@lru_cache(maxsize=1)
def _load_ortholog_table():
    """One-shot lazy load of the lab's Mouse_Human_Gene_Orthologs.tsv.

    Returns a dict {mouse_symbol: human_symbol}. Raises FileNotFoundError if
    the file is absent — caller (UI) shows a clear error, no silent fallback.
    """
    from pathlib import Path
    candidates = [
        Path(__file__).resolve().parents[3] / "Data" / "Mouse" / "Mouse_Human_Gene_Orthologs.tsv",
        Path("/Users/elanschonfeld/Desktop/Awatramani Lab/m2h_manuscript/Data/Mouse/Mouse_Human_Gene_Orthologs.tsv"),
    ]
    for c in candidates:
        if c.exists():
            df = pd.read_csv(c, sep="\t")
            cols = {c.lower(): c for c in df.columns}
            mcol = (cols.get("mouse_symbol") or cols.get("mouse")
                    or cols.get("symbol_mouse"))
            hcol = (cols.get("human_symbol") or cols.get("human")
                    or cols.get("symbol_human"))
            if not mcol or not hcol:
                raise ValueError(
                    f"Ortholog TSV {c} has unexpected columns: {list(df.columns)}")
            return dict(zip(df[mcol].dropna(), df[hcol].dropna()))
    raise FileNotFoundError(
        "Mouse_Human_Gene_Orthologs.tsv not found in expected locations. "
        "v3 requires this table for any mouse → human GSEA mapping.")


def _genes_look_human(genes):
    """True if the symbols are already human-cased (majority ALL-CAPS, e.g. SOX6).

    A native-human atlas (gene_case=upper) carries human symbols directly, so it
    must NOT be pushed through the mouse→human ortholog table (which is keyed on
    Title-case mouse symbols like Sox6 and would drop every human gene). The
    ortholog mapping is only for the cross-species case: mouse-cased input scored
    against human libraries.
    """
    sample = [str(g) for g in list(genes)[:300] if str(g)]
    if not sample:
        return False
    return sum(g.isupper() for g in sample) / len(sample) >= 0.5


def run_ora_enrichment(de_df_full, library_display_name, top_n=None,
                       padj_threshold=0.05, organism="Mouse", direction="both",
                       ortholog_table=None):
    """Over-representation analysis (ORA) via Fisher's exact test.

    v3 vs v2:
    - ``organism`` explicit (no silent ``.upper()`` for human libraries).
    - ``direction`` ∈ {"up", "down", "both"} — v2 only did "up"; v3 reports
      both branches with a ``direction`` column when "both" is selected.
    - Library/organism mismatch raises (no silent substitute).
    """
    from scipy.stats import fisher_exact, false_discovery_control

    if de_df_full is None or de_df_full.empty:
        return None

    score_col = "padj" if "padj" in de_df_full.columns else None
    if score_col is None and "pval" in de_df_full.columns:
        score_col = "pval"
    if score_col is None:
        return None
    required_cols = ["gene", "log2FC"] + ([score_col] if score_col else [])
    df = de_df_full.dropna(subset=required_cols).copy()
    if len(df) < 20:
        return None

    lib_names = _resolve_library_names(library_display_name, organism)

    # Map genes ONLY for MOUSE-cased data (see run_prerank_gsea); a native-human
    # atlas already carries human symbols.
    if organism == "Human" and not _genes_look_human(df["gene"]):
        if ortholog_table is None:
            ortholog_table = _load_ortholog_table()
        df["gene"] = df["gene"].map(ortholog_table)
        df = df.dropna(subset=["gene"])
    # Same-organism case alignment for Enrichr (see run_prerank_gsea comment).
    df["gene"] = df["gene"].astype(str).str.upper()
    df = df.drop_duplicates(subset="gene", keep="first")
    background = set(df["gene"].tolist())

    df["rank_score"] = (np.sign(df["log2FC"])
                        * -np.log10(df[score_col].clip(lower=1e-300)))

    # Gaertner-Oram foreground: the DEGs at padj<=threshold, taken separately per
    # direction (two independent Fisher runs when direction="both"). A caller may
    # pass top_n to cap by |rank| (e.g. gene-program loadings with constant padj).
    sig = df if padj_threshold is None else df[df[score_col] <= padj_threshold]
    branches = {}
    if direction in ("up", "both"):
        up = sig[sig["rank_score"] > 0].sort_values("rank_score", ascending=False)
        branches["up"] = set((up.head(top_n) if top_n else up)["gene"].tolist())
    if direction in ("down", "both"):
        dn = sig[sig["rank_score"] < 0].sort_values("rank_score", ascending=True)
        branches["down"] = set((dn.head(top_n) if top_n else dn)["gene"].tolist())
    if not any(len(v) >= 5 for v in branches.values()):
        return None

    # Route through the bytes-tolerant fetcher (gseapy 1.1.11 bug workaround).
    gene_sets = _load_combined_library(tuple(lib_names), organism)
    if not gene_sets:
        return None

    n_bg = len(background)
    n_gene_sets_tested = 0
    rows = []
    for term, term_genes in gene_sets.items():
        gs = set(term_genes) & background
        n_gs = len(gs)
        if n_gs < GENE_SET_MIN_SIZE or n_gs > GENE_SET_MAX_SIZE:
            continue
        n_gene_sets_tested += 1
        for branch, foreground in branches.items():
            if len(foreground) < 5:
                continue
            n_fg = len(foreground)
            a = len(foreground & gs)
            if a == 0:
                continue
            b = n_gs - a
            c = n_fg - a
            d = n_bg - n_fg - b
            if d < 0:
                continue
            _, pval = fisher_exact([[a, b], [c, d]], alternative="greater")
            overlap = sorted(foreground & gs)
            rows.append({
                "Term": term,
                "direction": branch,
                "Overlap": f"{a}/{n_gs}",
                "n_overlap": a,
                "Genes": "; ".join(overlap[:20]),
                "p-value": pval,
            })

    if not rows:
        return None

    res_df = pd.DataFrame(rows)
    # BH within each direction stratum (canonical)
    out_frames = []
    for branch, sub in res_df.groupby("direction"):
        sub = sub.copy()
        sub["adj p-val"] = false_discovery_control(
            sub["p-value"].to_numpy(), method="bh")
        out_frames.append(sub)
    res_df = pd.concat(out_frames, ignore_index=True)
    res_df["significant"] = res_df["adj p-val"] < 0.05
    n_significant = int(res_df["significant"].sum())
    res_df = res_df.sort_values(
        ["significant", "adj p-val", "p-value"],
        ascending=[False, True, True],
    )
    out_cols = [
        "Term", "direction", "Overlap", "adj p-val", "p-value",
        "significant", "Genes",
    ]
    out = res_df.head(150)[out_cols].reset_index(drop=True)
    out.attrs.update({
        "n_significant": n_significant,
        "n_returned": len(out),
        "n_background": n_bg,
        "n_gene_sets_input": len(gene_sets),
        "n_gene_sets_tested": n_gene_sets_tested,
        "n_foreground_up": len(branches.get("up", set())),
        "n_foreground_down": len(branches.get("down", set())),
        "libraries": tuple(lib_names),
        "fdr_threshold": 0.05,
    })
    return out


def get_gene_set_genes_from_library(term, library_display_name, organism="Mouse"):
    """Retrieve the gene list for a specific term from a gseapy library.

    v3: ``organism`` parameter added (default Mouse). Returns list of gene
    names, or empty list if not found.
    """
    lib_names = _resolve_library_names(library_display_name, organism)
    try:
        gene_sets = _load_combined_library(tuple(lib_names), organism)
    except Exception:
        return []

    genes = list(gene_sets.get(term, []))
    if organism == "Mouse":
        # Enrichr stores Mouse libraries as UPPER (e.g. SOX6) but the
        # consensus AnnData uses MGI nomenclature ("Sox6", "Il23a") —
        # first letter upper, *everything else* lower, regardless of digits.
        # ``str.title()`` would mistakenly give "Il23A" because Python
        # treats digits as word boundaries; explicit slicing avoids that.
        # Same-organism case alignment, not species swap.
        genes = [s[:1].upper() + s[1:].lower() for s in (str(g) for g in genes)]
    return genes


from .analysis_residual import fit_residual_programs  # noqa: E402
