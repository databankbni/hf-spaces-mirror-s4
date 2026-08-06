"""scDRS x grouping heatmap tab.

A go.Heatmap with rows = scDRS traits, columns = the active grouping's
categories, value = mean scdrs_{trait}_{norm_score|zscore} per group
(groupby-mean over data["obs"]). Diverging colorscale centered at 0, with
significance stars where |group-mean z| exceeds a threshold. Columns are
ordered by hierarchical clustering, matching analysis.build_probability_heatmap.

Contract: build_scdrs_heatmap_tab(data, widgets, callbacks) -> pn.Column,
matching the existing v3_tabs build_*_tab functions. The cross-tab grouping
control, label resolver, and palette resolver are reused from the callbacks
closures when wired in (callbacks["_make_tab_grouping"] /
callbacks["_resolve_grouping_vals"] / callbacks["_resolve_grouping_palette"] /
callbacks["get_filter_mask"]); a cfg-driven fallback keeps the module usable
standalone.
"""

import numpy as np
import pandas as pd
import panel as pn
import plotly.graph_objects as go

from ..constants import trait_display
from ..heatmap import percentile_color_limits

# Sentinels treated as "no label" (mirror radar.py's _MISSING handling).
_MISSING = ("nan", "NaN", "None", "", "NA", "<NA>")

# Control-donor restriction for this tab. Kamath labels controls "Ctrl", Siletti
# labels them "Control"; anything else (PD, LBD) is diseased tissue.
CONTROL_COL = "disease_status"
CONTROL_VALUES = ("Ctrl", "Control")

# Match the look of analysis.py figures.
_FONT = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
_FIG_DEFAULTS = dict(
    font=dict(family=_FONT),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
)


def _hmoe_default(options):
    """Pick the HMoE option from a grouping Select's options (mandatory
    default per the project grouping rule). Falls back to the first option."""
    if not options:
        return None
    keys = list(options.keys()) if isinstance(options, dict) else list(options)
    for k in keys:
        if "hmoe" in str(k).lower():
            return options[k] if isinstance(options, dict) else k
    first = keys[0]
    return options[first] if isinstance(options, dict) else first


_FAM_RANK = {"Sox6": 0, "Calb1": 1, "Gad2": 2}


def _family_prefix(c):
    s = str(c)
    for fam in ("Sox6", "Calb1", "Gad2"):
        if s.startswith(fam):
            return fam
    return None


def _family_order_indices(cats, drop_gad2=True):
    """Indices into `cats` arranged by family Sox6 -> Calb1 -> Gad2 (Gad2 dropped
    when drop_gad2; it is GABAergic, not part of the DA-vulnerability analysis),
    sorted by label within family. Returns None when cats are not family-prefixed
    subtypes, so the caller keeps clustering order for clusters/disease/etc."""
    fams = [_family_prefix(c) for c in cats]
    if not any(fams):
        return None
    idx = list(range(len(cats)))
    if drop_gad2:
        idx = [i for i in idx if fams[i] != "Gad2"]
    idx.sort(key=lambda i: (_FAM_RANK.get(fams[i], 9), str(cats[i])))
    return idx


# Trait rows are shown in CONFIG ORDER, not clustered (2026-08-02). A dendrogram
# order was tried and removed: it reorders the rows whenever the scores change, so
# the same figure re-rendered after a scDRS release comes back with the traits in a
# different sequence and nothing in the panel says why. Config order is stable
# across releases and is the order the traits are listed in the methods, which is
# what a reader compares the panel against.


def _family_block_edges(cats):
    """Column indices where the family changes, for the panel-a separator rules."""
    fams = [_family_prefix(c) for c in cats]
    return [j for j in range(1, len(cats)) if fams[j] != fams[j - 1]]


def _bh_fdr(pvals):
    """Benjamini-Hochberg FDR (matches run_scdrs_human_kamath.bh_fdr)."""
    p = np.asarray(pvals, dtype=float)
    n = p.size
    if n == 0:
        return p
    order = np.argsort(p)
    ranks = np.empty(n, dtype=float)
    ranks[order] = np.arange(1, n + 1)
    q = p * n / ranks
    out = np.empty(n)
    out[order] = np.minimum.accumulate(q[order][::-1])[::-1]
    return np.clip(out, 0.0, 1.0)


def _order_columns(matrix):
    """Hierarchical-clustering column order (cosine / average linkage),
    matching the leaves_list pattern in analysis.build_probability_heatmap.
    matrix: (n_rows, n_cols). Returns an index array over columns."""
    n_cols = matrix.shape[1]
    if n_cols <= 2:
        return np.arange(n_cols)
    from scipy.cluster.hierarchy import linkage, leaves_list
    from scipy.spatial.distance import pdist
    col_dist = pdist(matrix.T, metric="cosine")
    col_dist = np.nan_to_num(col_dist, nan=0.0)
    col_link = linkage(col_dist, method="average")
    return leaves_list(col_link)


def build_scdrs_heatmap_tab(data, widgets, callbacks):
    """scDRS x grouping mean-score heatmap.

    Parameters mirror the v3_tabs build_*_tab contract: ``data`` (the data
    dict, with ``obs``), ``widgets`` (unused here but kept for signature
    parity), ``callbacks`` (closures wired by build_callbacks). Returns a
    pn.Column.
    """
    cb = callbacks or {}
    obs = data["obs"]

    cfg = cb.get("cfg")
    make_tab_grouping = cb.get("_make_tab_grouping")
    resolve_vals = cb.get("_resolve_grouping_vals")
    get_filter_mask = cb.get("get_filter_mask")

    traits = trait_display(cfg)  # {trait_id: display label}

    # ------------------------------------------------------------------ #
    # Grouping control. Prefer the shared cross-tab grouping (_make_tab_     #
    # grouping) so this tab tracks the sidebar; default it to HMoE. Fall    #
    # back to a self-contained Select over cfg.cluster_groupings.           #
    # ------------------------------------------------------------------ #
    grouping_ctrl = None
    grouping_widget = None
    if callable(make_tab_grouping):
        grouping_ctrl = make_tab_grouping()
        # The RadioButtonGroup lives inside the returned Column; find it so we
        # can read .value and default it to HMoE.
        for o in getattr(grouping_ctrl, "objects", []):
            if isinstance(o, pn.widgets.RadioButtonGroup):
                grouping_widget = o
                break
        if grouping_widget is not None:
            hmoe = _hmoe_default(grouping_widget.options)
            if hmoe is not None:
                grouping_widget.value = hmoe

    if grouping_widget is None:
        # Fallback: cfg.cluster_groupings -> {display_name: obs_column}.
        opts = {}
        if cfg is not None and getattr(cfg, "cluster_groupings", None):
            opts = {g.display_name: g.obs_column for g in cfg.cluster_groupings}
        if not opts:
            opts = {c: c for c in obs.columns}
        grouping_widget = pn.widgets.Select(
            name="Grouping", options=opts,
            value=_hmoe_default(opts), sizing_mode="stretch_width")
        grouping_ctrl = grouping_widget

    # Drop non-cell-type grouping modes (Disease / Dataset) from this tab -- the
    # scDRS vulnerability heatmap groups by cell-type subtype, not by condition.
    def _is_celltype(name):
        n = str(name).lower()
        return not (n.startswith("disease") or n == "dataset")
    _opts = grouping_widget.options
    if isinstance(_opts, dict):
        _filt = {k: v for k, v in _opts.items() if _is_celltype(k)}
        _valid = set(_filt) | set(_filt.values())
    else:
        _filt = [o for o in _opts if _is_celltype(o)]
        _valid = set(_filt)
    if _filt and len(_filt) != len(_opts):
        _newval = grouping_widget.value if grouping_widget.value in _valid else (
            _hmoe_default(_filt)
            or (list(_filt.values())[0] if isinstance(_filt, dict) else _filt[0]))
        grouping_widget.options = _filt
        grouping_widget.value = _newval

    # Map a grouping selector value -> obs column (fallback path needs this;
    # the shared path resolves through _resolve_grouping_vals).
    def _grouping_obs_column():
        val = grouping_widget.value
        if cfg is not None and getattr(cfg, "cluster_groupings", None):
            for g in cfg.cluster_groupings:
                if val in (g.display_name, g.obs_column) \
                        and g.obs_column in obs.columns:
                    return g.obs_column
        return val if val in obs.columns else None

    # GAD2 IS EXCLUDED IN HUMAN, and this is a data decision, not a display preference
    # (2026-07-30). In the integrated human atlas every Gad2 cell comes from Siletti:
    # 257 of Siletti's 823 cells, and ZERO of Kamath's 22,048. So a "Gad2" row here is a
    # measurement of one small study read against a mean that is 96% Kamath, and the two
    # studies carry a real offset in the pooled scores (PD -0.52, p=1e-49; nicotine -0.15,
    # p=2e-4). That inflated the apparent Gad2 effect: PD read -1.13 pooled versus -0.91
    # measured within Siletti alone. 257 cells from a single donor set is not enough to
    # support a family-level claim, so the family is dropped rather than shown with a
    # caveat. Mouse (990 Gad2 cells) and rhesus (177) are unaffected and keep Gad2.
    DROP_GAD2_HUMAN = True

    plot_pane = pn.pane.Plotly(
        sizing_mode="stretch_width", min_height=420,
        config={"displayModeBar": False})
    status = pn.pane.Markdown("", sizing_mode="stretch_width")

    def _group_labels(mask):
        """Per-cell grouping label over the masked cells. Prefer the shared
        resolver (matches UMAP labels); else read the obs column directly."""
        gval = grouping_widget.value
        if callable(resolve_vals):
            try:
                return np.asarray(resolve_vals(gval, mask), dtype=str)
            except Exception:
                pass
        col = _grouping_obs_column()
        if col is None:
            return None
        return np.asarray(obs[col].values, dtype=str)[mask]

    def _render(*_e):
        # Active filter mask (so the heatmap respects sidebar filters when
        # wired); full dataset otherwise.
        if callable(get_filter_mask):
            try:
                mask = np.asarray(get_filter_mask(), dtype=bool)
            except Exception:
                mask = np.ones(len(obs), dtype=bool)
        else:
            mask = np.ones(len(obs), dtype=bool)

        # CONTROL DONORS ONLY (2026-07-31). This tab used to score all 22,871 cells,
        # 28% of which are diseased tissue (Kamath PD 2,715 + LBD 3,649), while every
        # manuscript figure uses control-only. Two reasons this is the right default:
        #   1. scDRS asks which subtypes CARRY genetic risk. In PD/LBD tissue the most
        #      vulnerable neurons are already gone, so scoring them is survivorship
        #      biased - the selection you are trying to measure has already happened.
        #   2. Siletti contributes no disease axis at all (823 Control, no PD/LBD), so
        #      "all conditions" silently means Kamath supplies 3 conditions and Siletti 1.
        # Effect on the numbers is small (PD Anxa1 +0.216 -> +0.207, Calb1 -0.201 ->
        # -0.244); the point is that the app and the figures now report the same thing.
        # Scoped to this tab only - the rest of the app still shows every cell.
        if CONTROL_COL in obs.columns:
            ctrl = obs[CONTROL_COL].astype(str).isin(CONTROL_VALUES).to_numpy()
            mask = mask & ctrl

        labels = _group_labels(mask)
        if labels is None or labels.size == 0:
            plot_pane.object = None
            status.object = "**No grouping labels available.**"
            return

        # Drop cells whose grouping label is a missing-value sentinel (e.g.
        # kamath_subtype=='NA' on Siletti cells) so it does not become a
        # spurious heatmap column. labels and the mask are positionally
        # aligned, so shrink the mask to the kept positions as well.
        keep_lbl = ~np.isin(labels, _MISSING)
        # Gad2 is removed at the CELL level, not just hidden from the axis: the group z is
        # (group_mean - global_mean)/global_sd, so leaving Gad2 cells in the pool would keep
        # them in the global mean and sd and shift every other group. See DROP_GAD2_HUMAN.
        if DROP_GAD2_HUMAN:
            keep_lbl &= ~np.array([_family_prefix(x) == "Gad2" for x in labels], dtype=bool)
        if not keep_lbl.all():
            labels = labels[keep_lbl]
            mask = mask.copy()
            mask[mask] = keep_lbl
        if labels.size == 0:
            plot_pane.object = None
            status.object = "**No grouping labels available.**"
            return

        # Manuscript scDRS group-vulnerability method (run_scdrs_human_kamath.py
        # compute_subtype_vulnerability + figure11 panel d): per (trait, group),
        # z = (group_mean - global_mean)/global_std on the per-cell NORM SCORE, a
        # one-sided Mann-Whitney (group > rest) p-value, then BH-FDR across groups
        # per trait. COLOUR = that z-matrix standardised PER TRAIT across subtypes
        # (so each trait's contrast is visible -- the figure look); STARS = FDR.
        from scipy import stats
        present = [t for t in traits if f"scdrs_{t}_norm_score" in obs.columns]
        if not present:
            plot_pane.object = None
            status.object = "**No scdrs_<trait>_norm_score columns in this dataset.**"
            return

        cats = sorted(pd.unique(labels))
        idx_of = {c: j for j, c in enumerate(cats)}
        gidx = np.array([idx_of[c] for c in labels])
        n_cat = len(cats)
        n_grp = np.array([int((gidx == j).sum()) for j in range(n_cat)])

        zval = np.full((len(present), n_cat), np.nan)   # (grp_mean-gmean)/gstd
        pmat = np.ones((len(present), n_cat))           # one-sided MWU p
        for i, t in enumerate(present):
            ns = obs[f"scdrs_{t}_norm_score"].values[mask].astype(float)
            ok = np.isfinite(ns)
            gmean = float(ns[ok].mean()) if ok.any() else 0.0
            gstd = float(ns[ok].std(ddof=1)) if ok.sum() > 1 else 1.0
            if gstd <= 0:
                gstd = 1.0
            for j in range(n_cat):
                inmask = (gidx == j) & ok
                if inmask.sum() == 0:
                    continue
                sub = ns[inmask]
                rest = ns[(gidx != j) & ok]
                zval[i, j] = (sub.mean() - gmean) / gstd
                if sub.size and rest.size:
                    try:
                        pmat[i, j] = stats.mannwhitneyu(
                            sub, rest, alternative="greater").pvalue
                    except ValueError:
                        pmat[i, j] = 1.0

        keep = ~np.all(np.isnan(zval), axis=0)
        if not keep.any():
            plot_pane.object = None
            status.object = "**No scored cells in any group.**"
            return
        cats = [c for c, k in zip(cats, keep) if k]
        zval = zval[:, keep]
        pmat = pmat[:, keep]
        n_grp = n_grp[keep]

        # Family order: Sox6 -> Calb1 -> Gad2 (Gad2 shown unless the user unticks it);
        # other groupings keep hierarchical clustering order.
        order = _family_order_indices(cats, drop_gad2=DROP_GAD2_HUMAN)
        if order is None:
            order = _order_columns(np.nan_to_num(zval, nan=0.0))
        cats = [cats[i] for i in order]
        zval = zval[:, order]
        pmat = pmat[:, order]
        n_grp = n_grp[order]

        # BH-FDR across groups, per trait (row).
        fdr = np.ones_like(pmat)
        for i in range(pmat.shape[0]):
            fdr[i, :] = _bh_fdr(pmat[i, :])

        # COLOUR: standardise the z-matrix per trait (row) across subtypes so each
        # trait's subtype contrast reads clearly (figure11 panel d). Symmetric to
        # the 95th percentile of |value|.
        czi = zval.copy()
        rmu = np.nanmean(czi, axis=1, keepdims=True)
        rsd = np.nanstd(czi, axis=1, ddof=1, keepdims=True)
        rsd[~np.isfinite(rsd) | (rsd == 0)] = 1.0
        czi = (czi - rmu) / rsd

        zmin, zmax = percentile_color_limits(czi, diverging=True)

        row_labels = [traits[t] for t in present]
        fig = go.Figure(data=go.Heatmap(
            z=czi, x=cats, y=row_labels,
            zmin=zmin, zmax=zmax, zmid=0, colorscale="RdBu_r",
            colorbar=dict(title="Vulnerability<br>(per-trait z)"),
            customdata=zval,
            hovertemplate=("Trait: %{y}<br>Group: %{x}<br>"
                           "group z: %{customdata:.3f}<extra></extra>"),
        ))

        # Significance stars from BH-FDR (figure11: <.001 ***, <.01 **, <.05 *).
        sx, sy, st = [], [], []
        for i in range(fdr.shape[0]):
            for j in range(fdr.shape[1]):
                f = fdr[i, j]
                s = ("***" if f < 0.001 else "**" if f < 0.01
                     else "*" if f < 0.05 else None)
                if s:
                    sx.append(cats[j])
                    sy.append(row_labels[i])
                    st.append(s)
        if sx:
            fig.add_trace(go.Scatter(
                x=sx, y=sy, mode="text", text=st,
                textfont=dict(size=11, color="#111111"),
                hoverinfo="skip", showlegend=False))

        # Family separator rules on the subtype axis (figure 2 panel a). Drawn
        # between categories, so they sit at the half-way point in category space.
        for j in _family_block_edges(cats):
            fig.add_vline(x=j - 0.5, line_width=1.2, line_color="#111111",
                          opacity=0.85)

        fig.update_layout(
            xaxis_title=str(grouping_widget.value),
            yaxis_title="scDRS trait",
            height=max(360, len(row_labels) * 34 + 140),
            margin=dict(l=200, r=20, t=20, b=160),
            xaxis_tickangle=-45,
            yaxis=dict(autorange="reversed", dtick=1),
            **_FIG_DEFAULTS,
        )
        plot_pane.object = fig
        status.object = (
            f"{len(row_labels)} traits x {len(cats)} subtypes, "
            f"{int(n_grp.sum()):,} cells")

    # One short legend line. The scoping decisions (control donors only, Gad2
    # excluded) are deliberately NOT spelled out in the UI - they are documented in
    # the code above and in the methods, and the panel should read as a figure.
    method_note = pn.pane.HTML(
        '<div style="font-size:11px;color:#718096;margin:2px 2px 4px;">'
        'Colour = per-trait z of group scDRS score. '
        'Stars = BH-FDR (group &gt; rest): *** &lt;0.001, ** &lt;0.01, * &lt;0.05.</div>',
        margin=(0, 0, 0, 0))

    # Wire reactivity.
    grouping_widget.param.watch(_render, "value")
    _render()

    return pn.Column(
        grouping_ctrl,
        method_note,
        status,
        plot_pane,
        sizing_mode="stretch_width",
    )
