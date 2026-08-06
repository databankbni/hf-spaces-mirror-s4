"""Disease (PD/LBD) module: abundance shift + within-disease DE.

The human-DA atlas carries case/control disease labels for the **Kamath** study
only (``disease_status`` in {Ctrl, PD, LBD}); Siletti cells have no disease
annotation. So every contrast here is *within Kamath*: the tab auto-filters to
``study == Kamath`` and surfaces the per-condition donor counts, and a banner
makes the Kamath-only caveat explicit in the UI.

Two views, switched by an internal toggle:

  - **Abundance**: for the chosen grouping, compute each subtype's *per-donor*
    proportion (donor = replicate) within each condition, then a forest plot of
    the log2 proportion fold-change (case vs Ctrl) with per-donor dots, reusing
    the mean +/- 95% CI aesthetic of callbacks._build_scdrs_stratified_plot.
    If ``milopy`` is importable, an additional Milo neighborhood beeswarm is
    offered; otherwise only the donor-proportion forest is shown.

  - **DE**: pick one subtype + a contrast (PD vs Ctrl / LBD vs Ctrl) and run
    analysis.sparse_wilcoxon_de (cell-level Wilcoxon) or, when "Pseudobulk" is
    chosen, analysis.pseudobulk_welch_de(replicate_col="donor"), then render
    analysis.build_volcano_figure.

Build contract matches v3_tabs.py / htabs.concordance:
``build_disease_tab(data, widgets, callbacks, cfg=None)`` -> ``pn.Column``.
``cfg`` is accepted optionally so grouping options follow cfg.cluster_groupings
when wired up; otherwise options are discovered from obs columns present.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import panel as pn
import plotly.graph_objects as go

from .. import analysis
from ..button_group import wide_radio_group
from ..constants import SEED, drop_duplicate_groupings

_PLOTLY_FONT = ("Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, "
                "sans-serif")

# Obs columns the module depends on.
_STUDY_COL = "study"
_DISEASE_COL = "disease_status"
_DONOR_COL = "donor"

# Disease labels are Kamath-only.
_KAMATH = "Kamath"
_CTRL = "Ctrl"
_CASE_LABELS = ("PD", "LBD")

# Grouping menu order (obs column -> display label); only present columns shown.
_CANDIDATE_GROUPINGS = [
    ("hmoe_subtype", "HMoE subtype"),
    ("orig_subtype", "Ground truth (orig)"),
    ("family", "Family"),
    ("kamath_subtype", "Kamath subtype"),
    ("consensus_subtype", "Integrated subtype"),
]
# Default grouping (mandatory: default to HMoE).
_DEFAULT_GROUPING_COL = "hmoe_subtype"


def _ctrl_label(text: str) -> pn.pane.HTML:
    return pn.pane.HTML(
        f'<div style="font-size:10px;font-weight:700;color:#718096;'
        f'text-transform:uppercase;letter-spacing:1px;margin:0 0 3px 2px;">'
        f'{text}</div>', margin=(0, 0, 0, 0))


def _hex_to_rgba(hexc: str, a: float) -> str:
    """#rrggbb -> 'rgba(r,g,b,a)' (local copy; callbacks._rgba is private)."""
    h = (hexc or "#888888").lstrip("#")
    if len(h) != 6:
        return f"rgba(136,136,136,{a})"
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{a})"


def _grouping_options(data, cfg):
    """Return {display_label: obs_column} for available groupings, preferring
    cfg.cluster_groupings then unioning in the known atlas columns."""
    obs = data["obs"]
    opts: dict[str, str] = {}
    if cfg is not None and getattr(cfg, "cluster_groupings", None):
        for g in cfg.cluster_groupings:
            if g.obs_column in obs.columns:
                opts[g.display_name] = g.obs_column
    for col, label in _CANDIDATE_GROUPINGS:
        if col in obs.columns and col not in opts.values():
            opts[label] = col
    return drop_duplicate_groupings(opts)


def _default_grouping_label(opts: dict) -> str:
    """The display label whose obs_column is HMoE (mandatory default), else the
    first available option."""
    for label, col in opts.items():
        if col == _DEFAULT_GROUPING_COL:
            return label
    return next(iter(opts))


def _col_str(obs, col):
    vals = np.asarray(obs[col].values, dtype=str)
    vals[np.isin(vals, ("nan", "NaN", "None", "", "NA", "<NA>"))] = ""
    return vals


def _kamath_mask(obs) -> np.ndarray:
    """Boolean per-cell mask for Kamath cells (disease labels are Kamath-only).
    If there is no study column, assume the whole atlas is Kamath."""
    if _STUDY_COL not in obs.columns:
        return np.ones(len(obs), dtype=bool)
    return _col_str(obs, _STUDY_COL) == _KAMATH


def _donor_counts(obs, kmask) -> dict:
    """{condition: n_donors} among Kamath cells for each disease condition."""
    out = {}
    if _DISEASE_COL not in obs.columns or _DONOR_COL not in obs.columns:
        return out
    disease = _col_str(obs, _DISEASE_COL)
    donor = _col_str(obs, _DONOR_COL)
    for cond in (_CTRL, *_CASE_LABELS):
        m = kmask & (disease == cond) & (donor != "")
        out[cond] = int(len(np.unique(donor[m]))) if m.any() else 0
    return out


# ---------------------------------------------------------------------------
# Abundance view: per-donor subtype proportions, case vs Ctrl forest plot.
# ---------------------------------------------------------------------------

def _per_donor_proportions(obs, kmask, group_col, condition):
    """DataFrame (rows=donors, cols=subtypes) of each subtype's proportion
    within that donor's cells, restricted to Kamath cells of `condition`."""
    disease = _col_str(obs, _DISEASE_COL)
    donor = _col_str(obs, _DONOR_COL)
    grp = _col_str(obs, group_col)
    sel = kmask & (disease == condition) & (donor != "") & (grp != "")
    if not sel.any():
        return pd.DataFrame()
    df = pd.DataFrame({"donor": donor[sel], "grp": grp[sel]})
    ct = pd.crosstab(df["donor"], df["grp"])
    props = ct.div(ct.sum(axis=1), axis=0)
    return props


def _build_abundance_forest(obs, kmask, group_col, case_label, palette=None):
    """Forest plot of log2 proportion fold-change (case vs Ctrl) per subtype,
    with per-donor dots. Mirrors the mean+/-95%CI aesthetic of
    callbacks._build_scdrs_stratified_plot. Returns (fig, stat_rows, height)."""
    ctrl_props = _per_donor_proportions(obs, kmask, group_col, _CTRL)
    case_props = _per_donor_proportions(obs, kmask, group_col, case_label)
    if ctrl_props.empty or case_props.empty:
        return None, [], 320

    subtypes = sorted(set(ctrl_props.columns) | set(case_props.columns))
    # Pseudocount so log of a zero proportion is finite; scaled to the smallest
    # non-zero proportion observed so it never dominates real shifts.
    nz = np.concatenate([
        ctrl_props.values[ctrl_props.values > 0],
        case_props.values[case_props.values > 0]])
    eps = float(nz.min()) / 2 if nz.size else 1e-4

    rows = []
    for st in subtypes:
        c = case_props[st].values if st in case_props.columns else np.array([])
        k = ctrl_props[st].values if st in ctrl_props.columns else np.array([])
        if len(c) < 1 or len(k) < 1:
            continue
        # Per-donor log2 proportion (then case mean - ctrl mean = log2 FC of
        # the geometric-mean proportion). Donor dots are the case-side log2
        # proportions minus the ctrl group mean, so the dot spread shows
        # case-donor variability around the contrast.
        log_c = np.log2(c + eps)
        log_k = np.log2(k + eps)
        l2fc = float(np.mean(log_c) - np.mean(log_k))
        # SE of the difference of two independent means.
        var = np.var(log_c, ddof=1) / len(log_c) if len(log_c) > 1 else 0.0
        var += np.var(log_k, ddof=1) / len(log_k) if len(log_k) > 1 else 0.0
        se = float(np.sqrt(var))
        color = (palette or {}).get(st, "#3b82f6")
        rows.append({
            "label": st, "l2fc": l2fc, "ci": 1.96 * se, "se": se,
            "n_case": len(c), "n_ctrl": len(k),
            "dots": (log_c - float(np.mean(log_k))).tolist(),
            "color": color,
        })
    if not rows:
        return None, [], 320

    rows.sort(key=lambda r: r["l2fc"])
    labels_sorted = [r["label"] for r in rows]
    n_groups = len(rows)
    fig_height = min(1040, max(340, 110 + 40 * n_groups))
    fig = go.Figure()

    for i in range(n_groups):
        if i % 2 == 0:
            fig.add_shape(type="rect", xref="paper", yref="y",
                          x0=0, x1=1, y0=i - 0.5, y1=i + 0.5,
                          fillcolor="rgba(148,163,184,0.07)",
                          line_width=0, layer="below")
    # No-change reference at log2FC = 0.
    fig.add_vline(x=0.0, line=dict(color="rgba(100,116,139,0.55)", width=1,
                                   dash="dot"), layer="below")
    fig.add_annotation(x=0.0, y=0, xref="x", yref="paper",
                       text="no change", showarrow=False,
                       xanchor="center", yanchor="bottom", yshift=3,
                       font=dict(size=9, color="#94a3b8"),
                       bgcolor="rgba(255,255,255,0.7)")

    # Per-donor dots (faint, jittered along y) behind the markers.
    for i, r in enumerate(rows):
        d = r["dots"]
        if not d:
            continue
        jit = (np.random.default_rng(SEED + i).random(len(d)) - 0.5) * 0.34
        fig.add_trace(go.Scatter(
            x=d, y=[i + j for j in jit], mode="markers",
            marker=dict(size=6, color=_hex_to_rgba(r["color"], 0.30),
                        line=dict(width=0)),
            hoverinfo="skip", showlegend=False))

    # Faint spine through the sorted point estimates.
    fig.add_trace(go.Scatter(
        x=[r["l2fc"] for r in rows], y=labels_sorted, mode="lines",
        line=dict(color="rgba(148,163,184,0.40)", width=1),
        hoverinfo="skip", showlegend=False))

    # Mean log2FC +/- 95% CI per subtype.
    for r in rows:
        z = r["l2fc"] / r["se"] if r["se"] > 0 else 0.0
        fig.add_trace(go.Scatter(
            x=[r["l2fc"]], y=[r["label"]], mode="markers",
            marker=dict(size=12, color=r["color"],
                        line=dict(width=1.4, color="white")),
            error_x=dict(type="data", array=[r["ci"]], visible=True,
                         thickness=2, width=5,
                         color=_hex_to_rgba(r["color"], 0.5)),
            showlegend=False,
            hovertemplate=(
                f"<b>{r['label']}</b><br>log2 FC = {r['l2fc']:+.3f}"
                f"<br>95% CI ± {r['ci']:.3f}"
                f"<br>l2fc/SE = {z:+.1f}"
                f"<br>n donors = {r['n_case']} {case_label} / "
                f"{r['n_ctrl']} {_CTRL}<extra></extra>")))

    all_x = [r["l2fc"] - r["ci"] for r in rows] + \
            [r["l2fc"] + r["ci"] for r in rows] + \
            [v for r in rows for v in r["dots"]]
    lo, hi = min(all_x), max(all_x)
    pad = (hi - lo) * 0.10 or 0.5
    fig.update_xaxes(
        title_text=f"log2 proportion fold-change  ({case_label} vs {_CTRL})",
        range=[lo - pad, hi + pad], zeroline=False, gridcolor="#eef0f3",
        ticks="outside", tickcolor="#cbd5e1", tickfont=dict(size=10))
    fig.update_yaxes(categoryorder="array", categoryarray=labels_sorted,
                     tickfont=dict(size=10), automargin=True,
                     showgrid=False, ticks="")
    fig.update_layout(
        title=dict(text=f"Subtype abundance shift: {case_label} vs {_CTRL} "
                        f"(per-donor proportions)", font=dict(size=13)),
        showlegend=False, height=fig_height,
        font=dict(family=_PLOTLY_FONT),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=30, t=52, b=50))

    # Per-subtype Mann-Whitney on the per-donor proportions. Only meaningful
    # with >= 2 donors per condition; with a single donor the MWU p-value is
    # uninformative, so report 'n/a' and still keep the per-donor dots.
    from scipy.stats import mannwhitneyu
    stat_rows = []
    for r in rows:
        st = r["label"]
        c = case_props[st].values if st in case_props.columns else np.array([])
        k = ctrl_props[st].values if st in ctrl_props.columns else np.array([])
        if len(c) < 2 or len(k) < 2:
            pv = float("nan")
        else:
            try:
                _U, pv = mannwhitneyu(c, k, alternative="two-sided")
            except ValueError:
                pv = float("nan")
        stat_rows.append({
            "Subtype": st, "log2FC": round(r["l2fc"], 3),
            "n " + case_label: r["n_case"], "n " + _CTRL: r["n_ctrl"],
            "p (MWU)": (f"{pv:.1e}" if pv == pv else "n/a"),
            "": ("***" if pv < 1e-3 else "**" if pv < 1e-2
                 else "*" if pv < 0.05 else "") if pv == pv else "",
            "_p": pv if pv == pv else 1.0,
        })
    stat_rows.sort(key=lambda x: x["_p"])
    for x in stat_rows:
        x.pop("_p", None)
    return fig, stat_rows, fig_height


def _build_milo_beeswarm(data, kmask, group_col, case_label):
    """Optional Milo neighborhood DA beeswarm. Only reachable when milopy is
    importable; returns a Plotly figure or None on failure."""
    try:
        import milopy  # noqa: F401
        import milopy.core as milo
        import scanpy as sc
        import anndata as ad
    except Exception:
        return None
    obs = data["obs"]
    disease = _col_str(obs, _DISEASE_COL)
    sel = kmask & np.isin(disease, [_CTRL, case_label])
    if sel.sum() < 50:
        return None
    try:
        X = data["X_csc"][sel]
        adata = ad.AnnData(X=X)
        adata.obs[_DISEASE_COL] = pd.Categorical(disease[sel])
        adata.obs[_DONOR_COL] = pd.Categorical(_col_str(obs, _DONOR_COL)[sel])
        sc.pp.normalize_total(adata, target_sum=1e4)
        sc.pp.log1p(adata)
        sc.pp.pca(adata, n_comps=30)
        sc.pp.neighbors(adata, n_neighbors=15)
        milo.make_nhoods(adata)
        milo.count_nhoods(adata, sample_col=_DONOR_COL)
        adata.obs[_DISEASE_COL] = adata.obs[_DISEASE_COL].cat.reorder_categories(
            [_CTRL, case_label])
        milo.DA_nhoods(adata, design=f"~ {_DISEASE_COL}")
        res = adata.uns["nhood_adata"].obs
        lfc = res["logFC"].to_numpy()
        spa = res["SpatialFDR"].to_numpy()
    except Exception:
        return None
    fig = go.Figure()
    sig = spa < 0.10
    fig.add_trace(go.Scatter(
        x=lfc[~sig], y=np.random.default_rng(SEED).random((~sig).sum()),
        mode="markers", marker=dict(size=5, color="#cbd5e1"),
        name="ns", hovertemplate="logFC %{x:.2f}<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=lfc[sig], y=np.random.default_rng(SEED + 1).random(sig.sum()),
        mode="markers", marker=dict(size=6, color="#d62728"),
        name="SpatialFDR<0.1",
        hovertemplate="logFC %{x:.2f}<extra></extra>"))
    fig.add_vline(x=0.0, line_dash="dot", line_color="gray", opacity=0.5)
    fig.update_yaxes(visible=False)
    fig.update_xaxes(title_text=f"neighborhood logFC ({case_label} vs {_CTRL})")
    fig.update_layout(
        title=dict(text="Milo neighborhood DA beeswarm", font=dict(size=13)),
        height=360, font=dict(family=_PLOTLY_FONT),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=20, t=52, b=46))
    return fig


# ---------------------------------------------------------------------------
# DE view: within-subtype case vs Ctrl, volcano.
# ---------------------------------------------------------------------------

def _run_disease_de(data, kmask, group_col, subtype, case_label, method):
    """Run case-vs-Ctrl DE within one subtype. Returns (de_df_full, status).

    de_df_full has the column contract build_volcano_figure expects
    (gene, log2FC, padj, ...). Matches the callbacks DE path: gene prefilter,
    Wilcoxon (cell-level) or pseudobulk Welch (replicate_col=donor), BH FDR."""
    from statsmodels.stats.multitest import multipletests
    obs = data["obs"]
    X = data["X_csc"]
    disease = _col_str(obs, _DISEASE_COL)
    grp = _col_str(obs, group_col)
    base = kmask & (grp == subtype)
    idx_a = np.where(base & (disease == case_label))[0]   # case
    idx_b = np.where(base & (disease == _CTRL))[0]        # ctrl
    if len(idx_a) < 3 or len(idx_b) < 3:
        return None, (f"Not enough cells for {subtype}: "
                      f"{len(idx_a)} {case_label} vs {len(idx_b)} {_CTRL} "
                      f"(need >= 3 each).")

    Xa_sp = X[idx_a]
    Xb_sp = X[idx_b]
    pct_a = np.asarray((Xa_sp > 0).mean(axis=0)).flatten()
    pct_b = np.asarray((Xb_sp > 0).mean(axis=0)).flatten()
    mean_a_all = np.asarray(Xa_sp.mean(axis=0)).flatten()
    mean_b_all = np.asarray(Xb_sp.mean(axis=0)).flatten()
    gene_mask = (((pct_a >= 0.10) | (pct_b >= 0.10))
                 & ((mean_a_all > 0.1) | (mean_b_all > 0.1)))
    gene_idx = np.where(gene_mask)[0]
    if len(gene_idx) == 0:
        return None, "No genes passed the DE expression filters."

    if method == "Pseudobulk":
        try:
            pb = analysis.pseudobulk_welch_de(
                X, obs, idx_a, idx_b, gene_idx, replicate_col=_DONOR_COL)
        except (ValueError, KeyError) as e:
            return None, f"Pseudobulk DE failed: {e}"
        log2fc = pb["log2fc"]
        pvals = pb["pval"]
        scores = pb["score"]
        method_text = (f"pseudobulk Welch t on log2 CPM by {_DONOR_COL} "
                       f"({pb['n_bulk_a']} vs {pb['n_bulk_b']} donors)")
    else:
        mean_a, mean_b, pvals, scores = analysis.sparse_wilcoxon_de(
            Xa_sp, Xb_sp, gene_idx, return_scores=True)
        # CP10K-normalised means: raw means turn a depth difference between
        # the groups into a fold change. Xa_sp/Xb_sp are full-gene.
        log2fc = np.log2(
            (analysis.cp10k_gene_means(Xa_sp)[gene_idx] + 1.0)
            / (analysis.cp10k_gene_means(Xb_sp)[gene_idx] + 1.0))
        method_text = "cell-level Wilcoxon rank-sum (scanpy), BH FDR"

    _, padj, _, _ = multipletests(pvals, method="fdr_bh")
    gene_names = np.array(data["gene_names"])[gene_idx]
    de_df_full = pd.DataFrame({
        "gene": gene_names,
        "log2FC": log2fc,
        "pct_A": pct_a[gene_idx],
        "pct_B": pct_b[gene_idx],
        "pval": pvals,
        "padj": padj,
        "score": scores,
    }).sort_values("padj").reset_index(drop=True)
    status = (f"{subtype}: {case_label} ({len(idx_a):,}) vs {_CTRL} "
              f"({len(idx_b):,}) cells, {len(gene_idx):,} genes tested, "
              f"{method_text}.")
    return de_df_full, status


# ---------------------------------------------------------------------------
# Build.
# ---------------------------------------------------------------------------

def build_disease_tab(data, widgets, callbacks, cfg=None):
    """Disease (PD/LBD) abundance + DE tab. See module docstring for contract.

    Controls: grouping (default HMoE), view toggle (Abundance / DE), contrast
    (PD vs Ctrl / LBD vs Ctrl), and (DE view) a subtype Select + DE method.
    Auto-filters to study == Kamath and surfaces per-condition donor counts.
    """
    obs = data["obs"]

    missing = [c for c in (_DISEASE_COL, _DONOR_COL) if c not in obs.columns]
    if missing:
        return pn.Column(pn.pane.Markdown(
            "### Disease module unavailable\n"
            f"Required obs column(s) missing: `{', '.join(missing)}`. "
            "This module needs per-cell disease labels and a donor column."))

    kmask = _kamath_mask(obs)
    counts = _donor_counts(obs, kmask)
    if counts.get(_CTRL, 0) == 0 or all(
            counts.get(c, 0) == 0 for c in _CASE_LABELS):
        return pn.Column(pn.pane.Markdown(
            "### Disease module unavailable\n"
            "No Ctrl/PD/LBD donors found among Kamath cells "
            f"(donor counts: {counts})."))

    opts = _grouping_options(data, cfg)
    grouping_select = wide_radio_group(
        name="Cluster grouping", options=opts,
        value=opts[_default_grouping_label(opts)])

    avail_cases = [c for c in _CASE_LABELS if counts.get(c, 0) > 0]
    contrast_select = pn.widgets.RadioButtonGroup(
        name="Contrast",
        options={f"{c} vs {_CTRL}": c for c in avail_cases},
        value=avail_cases[0], button_type="default", button_style="outline",
        sizing_mode="stretch_width")

    view_toggle = pn.widgets.RadioButtonGroup(
        name="View", options=["Abundance", "DE"], value="Abundance",
        button_type="primary", button_style="outline",
        sizing_mode="stretch_width")

    subtype_select = pn.widgets.Select(
        name="", options=[], sizing_mode="stretch_width")
    de_method = pn.widgets.RadioButtonGroup(
        name="DE method", options=["Wilcoxon", "Pseudobulk"],
        value="Wilcoxon", button_type="default", button_style="outline",
        sizing_mode="stretch_width")
    run_de_btn = pn.widgets.Button(
        name="Run DE", button_type="primary", sizing_mode="stretch_width")

    # Kamath-only caveat banner + donor-count chips.
    chips = " ".join(
        f"<span style='display:inline-block;padding:3px 9px;border-radius:999px;"
        f"font-size:12px;margin:0 5px 3px 0;background:#f1f5f9;color:#0f172a;"
        f"border:1px solid #e2e8f0;font-weight:600;'>{c}: "
        f"{counts.get(c, 0)} donors</span>"
        for c in (_CTRL, *_CASE_LABELS))
    caveat = pn.pane.HTML(
        "<div style='background:#fffbeb;border:1px solid #fde68a;"
        "border-radius:8px;padding:9px 12px;margin:0 0 6px 0;'>"
        "<b style='color:#92400e;'>Kamath-only:</b> "
        "<span style='color:#78350f;font-size:13px;'>disease labels exist for "
        "the Kamath study only, so all contrasts are computed within Kamath "
        "(cells auto-filtered to study == Kamath).</span><br>"
        f"<div style='margin-top:6px;'>{chips}</div></div>",
        sizing_mode="stretch_width")

    plot_pane = pn.pane.Plotly(sizing_mode="stretch_width",
                               config={"displayModeBar": False})
    table_container = pn.Column(sizing_mode="stretch_width")
    status_md = pn.pane.Markdown("", sizing_mode="stretch_width")

    _milo_ok = False
    try:
        import milopy  # noqa: F401
        _milo_ok = True
    except Exception:
        _milo_ok = False

    def _palette_for(col):
        pbc = (data.get("palette_by_col") or {})
        if col in pbc:
            return pbc[col]
        return (data.get("cluster_cats") or {})

    def _subtypes_for(col):
        grp = _col_str(obs, col)
        present = kmask & (grp != "")
        return sorted(np.unique(grp[present]))

    def _refresh_subtypes(*_e):
        col = grouping_select.value
        sts = _subtypes_for(col)
        subtype_select.options = sts
        if sts and subtype_select.value not in sts:
            subtype_select.value = sts[0]

    def _render_abundance(*_e):
        col = grouping_select.value
        case = contrast_select.value
        palette = _palette_for(col)
        fig, stat_rows, h = _build_abundance_forest(
            obs, kmask, col, case, palette)
        if fig is None:
            plot_pane.object = None
            plot_pane.height = 80
            status_md.object = (
                f"*No per-donor proportions available for {case} vs {_CTRL} "
                f"on this grouping.*")
            table_container[:] = []
            return
        plot_pane.height = h
        plot_pane.object = fig
        status_md.object = (
            f"Per-donor subtype proportions, {case} vs {_CTRL} "
            f"(donor = replicate). Dots are per-donor case-side log2 "
            f"proportions; markers are mean log2 FC +/- 95% CI.")
        extras = []
        if _milo_ok:
            milo_fig = _build_milo_beeswarm(data, kmask, col, case)
            if milo_fig is not None:
                extras.append(pn.pane.Plotly(
                    milo_fig, height=360, sizing_mode="stretch_width",
                    config={"displayModeBar": False}))
        if stat_rows:
            extras.append(pn.widgets.Tabulator(
                pd.DataFrame(stat_rows), pagination="local", page_size=12,
                sizing_mode="stretch_width", height=360, disabled=True))
        table_container[:] = extras

    def _render_de(*_e):
        col = grouping_select.value
        case = contrast_select.value
        st = subtype_select.value
        if not st:
            status_md.object = "*Pick a subtype.*"
            return
        status_md.object = (
            f"*Running DE: {st}, {case} vs {_CTRL} ({de_method.value})...*")
        de_full, msg = _run_disease_de(
            data, kmask, col, st, case, de_method.value)
        if de_full is None:
            plot_pane.object = None
            plot_pane.height = 80
            status_md.object = f"**{msg}**"
            table_container[:] = []
            return
        fig = analysis.build_volcano_figure(de_full, case, _CTRL)
        plot_pane.height = 360
        plot_pane.object = fig
        status_md.object = msg
        top = de_full.head(40).copy()
        for c in ("log2FC", "pct_A", "pct_B", "score"):
            if c in top.columns:
                top[c] = top[c].round(3)
        top["padj"] = top["padj"].map(lambda v: f"{v:.2e}")
        top = top.drop(columns=["pval"], errors="ignore")
        table_container[:] = [pn.widgets.Tabulator(
            top, pagination="local", page_size=15,
            sizing_mode="stretch_width", height=460, disabled=True)]

    # DE-only controls visibility follows the view toggle.
    de_controls = pn.Column(
        _ctrl_label("Subtype"), subtype_select,
        _ctrl_label("DE method"), de_method,
        run_de_btn, sizing_mode="stretch_width", margin=(2, 0, 0, 0))

    def _on_view(*_e):
        is_de = view_toggle.value == "DE"
        de_controls.visible = is_de
        table_container[:] = []
        if is_de:
            _refresh_subtypes()
            status_md.object = (
                "*Pick a subtype + contrast, then Run DE.*")
            plot_pane.object = None
            plot_pane.height = 80
        else:
            _render_abundance()

    def _on_grouping(*_e):
        _refresh_subtypes()
        if view_toggle.value == "Abundance":
            _render_abundance()

    def _on_contrast(*_e):
        if view_toggle.value == "Abundance":
            _render_abundance()

    view_toggle.param.watch(_on_view, "value")
    grouping_select.param.watch(_on_grouping, "value")
    contrast_select.param.watch(_on_contrast, "value")
    run_de_btn.on_click(_render_de)

    _refresh_subtypes()
    de_controls.visible = False
    _render_abundance()

    controls = pn.Column(
        _ctrl_label("Cluster grouping"), grouping_select,
        _ctrl_label("Contrast"), contrast_select,
        _ctrl_label("View"), view_toggle,
        de_controls,
        sizing_mode="stretch_width", margin=(2, 0, 6, 0))

    return pn.Column(
        caveat,
        controls,
        status_md,
        plot_pane,
        table_container,
        sizing_mode="stretch_width")
