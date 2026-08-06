"""Disease-fingerprint radar tab.

A go.Scatterpolar radar/spider chart of scDRS disease association across the
atlas's 10 traits. One trace per selected group (subtype / cluster): the polar
axes are the traits and the radius is that group's MEAN scDRS score for the
trait. To make the 10 traits comparable on one shared radial axis (some traits
run hotter than others atlas-wide), each trait's per-group means are z-scored
ACROSS GROUPS before plotting, so the radius encodes "how disease-enriched is
this group for this trait, relative to the other groups" rather than the raw
score magnitude. A toggle exposes the raw group means as well.

Build contract matches v3_tabs.py / htabs.concordance:
``build_disease_radar_tab(data, widgets=None, callbacks=None, cfg=None)``
-> ``pn.Column``. The tab owns its own controls. cfg.cluster_groupings seed
the grouping menu when supplied; per GROUPING RULE the grouping defaults to the
HMoE subtype grouping. Trait labels + ids follow cfg.scdrs (constants.trait_display).
"""
from __future__ import annotations

import numpy as np
import panel as pn
import plotly.graph_objects as go

from ..constants import (SCDRS_EXCLUDED_GROUPING_COLS,
                         drop_duplicate_groupings, trait_display)

_PLOTLY_FONT = "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"

# Plotly's default qualitative cycle (plotly.colors.qualitative.Plotly), used to
# colour radar traces whose label the resolved grouping palette does not cover,
# so every trace still gets a stable, distinct colour instead of a shared grey.
_FALLBACK_CYCLE = [
    "#636efa", "#ef553b", "#00cc96", "#ab63fa", "#ffa15a",
    "#19d3f3", "#ff6692", "#b6e880", "#ff97ff", "#fecb52",
]

# How many groups to overlay by default (top-N by cell count). Keeping it
# small avoids a 30-trace spaghetti radar on first render.
_DEFAULT_N_GROUPS = 4

# Candidate grouping columns (obs column -> display label), in menu order, used
# only when cfg is absent. cfg.cluster_groupings take precedence when present.
_CANDIDATE_GROUPINGS = [
    ("hmoe_subtype", "HMoE subtype"),
    ("orig_subtype", "Ground truth (orig)"),
    ("consensus_subtype", "Integrated subtype"),
    ("kamath_subtype", "Kamath subtype"),
    ("siletti_subtype", "Siletti subtype"),
    ("family", "Family"),
]

# Sentinels treated as "no label".
_MISSING = ("nan", "NaN", "None", "", "NA", "<NA>")


def _ctrl_label(text: str) -> pn.pane.HTML:
    return pn.pane.HTML(
        f'<div style="font-size:10px;font-weight:700;color:#718096;'
        f'text-transform:uppercase;letter-spacing:1px;margin:0 0 3px 2px;">'
        f'{text}</div>', margin=(0, 0, 0, 0))


def _grouping_options(data, cfg):
    """Return {display_label: obs_column} for every available grouping.

    Prefers cfg.cluster_groupings (display_name -> obs_column); then unions in
    the known atlas columns so a sensible menu exists even without cfg.
    """
    obs = data["obs"]
    opts: dict[str, str] = {}
    if cfg is not None and getattr(cfg, "cluster_groupings", None):
        for g in cfg.cluster_groupings:
            if g.obs_column in obs.columns \
                    and g.obs_column not in SCDRS_EXCLUDED_GROUPING_COLS:
                opts[g.display_name] = g.obs_column
    for col, label in _CANDIDATE_GROUPINGS:
        if col in obs.columns and col not in opts.values() \
                and col not in SCDRS_EXCLUDED_GROUPING_COLS:
            opts[label] = col
    opts = drop_duplicate_groupings(opts)
    # Group-by-ANY: offer every cfg.cluster_grouping present in obs (family,
    # consensus, ground truth, HMoE, integrated leiden, disease, study, ...),
    # not just the cell-type subtypes. Grouping by disease/study yields a valid
    # scDRS fingerprint whose series are conditions/datasets instead of subtypes.
    return opts


def _default_grouping_label(opts, cfg):
    """Pick the HMoE grouping per the mandatory GROUPING RULE; fall back to the
    first option. Identify HMoE by cfg key/obs_column first, then by name."""
    if cfg is not None and getattr(cfg, "cluster_groupings", None):
        for g in cfg.cluster_groupings:
            if (getattr(g, "key", "") == "hmoe"
                    or g.obs_column == "hmoe_subtype") \
                    and g.display_name in opts:
                return g.display_name
    for label, col in opts.items():
        if "hmoe" in label.lower() or col == "hmoe_subtype":
            return label
    return next(iter(opts))


def _resolve_grouping_palette(data, cfg, obs_column):
    """{label: hex} for an obs column. data.py pre-computes a palette for every
    cfg.cluster_grouping under data['palette_by_col'][obs_column] (same colours
    as the UMAP); fall back to cluster_cats, else None (caller auto-colours)."""
    pbc = data.get("palette_by_col") or {}
    if obs_column in pbc:
        return pbc[obs_column]
    return data.get("cluster_cats") or None


def _col_str(obs, col):
    vals = np.asarray(obs[col].values, dtype=str)
    vals[np.isin(vals, _MISSING)] = ""
    return vals


def _score_column(obs, trait, score_type):
    """obs column name for (trait, score_type), or None if absent."""
    z_col = f"scdrs_{trait}_zscore"
    n_col = f"scdrs_{trait}_norm_score"
    if score_type == "norm_score":
        return n_col if n_col in obs.columns else None
    return z_col if z_col in obs.columns else None


def _group_means(data, obs_column, traits, score_type):
    """Per-group mean scDRS score for each trait.

    Returns (group_labels, counts, M) where M[g, t] is the mean score of group
    g for trait t over cells with a real (non-NaN) score; group_labels sorted by
    descending cell count, counts aligned to group_labels.
    """
    obs = data["obs"]
    labels = _col_str(obs, obs_column)
    has_label = labels != ""

    score_cols = [_score_column(obs, t, score_type) for t in traits]
    scores = [
        (obs[c].values.astype(float) if c is not None else None)
        for c in score_cols
    ]

    uniq, cnts = np.unique(labels[has_label], return_counts=True)
    order = np.argsort(-cnts)
    group_labels = list(uniq[order])
    counts = list(cnts[order].astype(int))

    M = np.full((len(group_labels), len(traits)), np.nan, dtype=float)
    for gi, g in enumerate(group_labels):
        gmask = labels == g
        for ti, s in enumerate(scores):
            if s is None:
                continue
            v = s[gmask]
            v = v[~np.isnan(v)]
            if v.size:
                M[gi, ti] = float(v.mean())
    return group_labels, counts, M


def _zscore_columns(M):
    """Z-score each trait column ACROSS GROUPS so the 10 traits share one radial
    scale. nan-safe: columns with <2 finite groups are left as raw (no spread to
    standardize)."""
    Z = np.array(M, dtype=float, copy=True)
    for t in range(Z.shape[1]):
        col = Z[:, t]
        finite = np.isfinite(col)
        if finite.sum() < 2:
            continue
        mu = col[finite].mean()
        sd = col[finite].std()
        if sd == 0 or not np.isfinite(sd):
            Z[finite, t] = 0.0
        else:
            Z[finite, t] = (col[finite] - mu) / sd
    return Z


def build_disease_radar_tab(data, widgets=None, callbacks=None, cfg=None):
    """Disease-fingerprint radar (go.Scatterpolar).

    Parameters
    ----------
    data : dict
        Standard exploreseq data dict (needs ``obs`` with scdrs_{trait}_* and
        the grouping columns, plus ``palette_by_col`` for trace colours).
    widgets, callbacks : optional
        Accepted for contract parity with v3_tabs.build_* functions; unused
        (this tab owns its controls).
    cfg : DatasetConfig, optional
        cfg.cluster_groupings seed the grouping menu (default HMoE per the
        grouping rule); cfg.scdrs drives the trait labels.
    """
    obs = data["obs"]

    # Trait id -> display label, dataset-driven; keep only traits that actually
    # have a precomputed scDRS column in this dataset.
    trait_map = trait_display(cfg)
    traits = [
        t for t in trait_map
        if (f"scdrs_{t}_zscore" in obs.columns
            or f"scdrs_{t}_norm_score" in obs.columns)
    ]
    if len(traits) < 3:
        return pn.Column(pn.pane.Markdown(
            "### Disease radar\n*Fewer than 3 scDRS traits found in this "
            "dataset; a radar needs at least 3 axes.*"))
    trait_labels = [trait_map.get(t, t) for t in traits]

    opts = _grouping_options(data, cfg)
    if not opts:
        return pn.Column(pn.pane.Markdown(
            "### Disease radar\n*No grouping columns found in this dataset.*"))

    grouping_select = pn.widgets.Select(
        name="", options=list(opts.keys()),
        value=_default_grouping_label(opts, cfg),
        sizing_mode="stretch_width")
    score_select = pn.widgets.Select(
        name="", options={"z-score (across groups)": "zscore",
                          "norm score": "norm_score"},
        value="zscore", sizing_mode="stretch_width")
    radius_select = pn.widgets.RadioButtonGroup(
        name="Radius", options=["Comparable (z)", "Raw mean"],
        value="Comparable (z)", button_type="default", button_style="outline",
        sizing_mode="stretch_width")
    # Searchable multi-select: type to filter the (potentially long) list of
    # subtypes/groups and add them as chips, instead of scrolling a fixed list.
    group_select = pn.widgets.MultiChoice(
        name="", options=[], value=[], sizing_mode="stretch_width",
        option_limit=200, placeholder="Search groups to overlay...")

    plot_pane = pn.pane.Plotly(
        height=560, sizing_mode="stretch_width",
        config={"displayModeBar": False})
    note_pane = pn.pane.HTML("", sizing_mode="stretch_width",
                             margin=(2, 4, 6, 4))

    # Cache the current (labels, counts, M) so toggling which groups to overlay
    # or the radius mode does not recompute the per-group means.
    state = {"obs_column": None, "score_type": None,
             "labels": [], "counts": [], "M": None}

    def _recompute_means():
        obs_column = opts[grouping_select.value]
        score_type = score_select.value
        labels, counts, M = _group_means(data, obs_column, traits, score_type)
        state.update(obs_column=obs_column, score_type=score_type,
                     labels=labels, counts=counts, M=M)
        # Refresh the group multi-select options, defaulting to the top-N by
        # cell count, preserving any still-valid prior selection.
        cnt_by = dict(zip(labels, counts))
        new_opts = [f"{g}  (n={cnt_by[g]:,})" for g in labels]
        opt_map = dict(zip(new_opts, labels))
        group_select._opt_to_label = opt_map  # stash for _selected_groups
        prev_selected = set(_selected_groups())
        group_select.options = new_opts
        default_sel = new_opts[:_DEFAULT_N_GROUPS]
        keep = [o for o in new_opts if opt_map[o] in prev_selected]
        group_select.value = keep if keep else default_sel

    def _selected_groups():
        opt_map = getattr(group_select, "_opt_to_label", {})
        return [opt_map.get(o, o) for o in (group_select.value or [])]

    def _render(*_e):
        labels = state["labels"]
        M = state["M"]
        if M is None or not labels:
            plot_pane.object = None
            note_pane.object = (
                "<span style='color:#dc2626;font-size:13px;'>No scored cells "
                "for this grouping.</span>")
            return

        sel = _selected_groups()
        sel = [g for g in sel if g in labels]
        if not sel:
            plot_pane.object = None
            note_pane.object = (
                "<span style='color:#94a3b8;font-size:13px;'>Select at least "
                "one group to plot.</span>")
            return

        use_z = radius_select.value == "Comparable (z)"
        R = _zscore_columns(M) if use_z else M

        palette = _resolve_grouping_palette(data, cfg, state["obs_column"])
        idx_by = {g: i for i, g in enumerate(labels)}

        # Close the polygon: repeat the first axis at the end so each trace is a
        # closed loop.
        theta = trait_labels + trait_labels[:1]

        fig = go.Figure()
        for g in sel:
            gi = idx_by[g]
            row = R[gi]
            r = np.where(np.isfinite(row), row, 0.0).astype(float)
            r_closed = list(r) + [r[0]]
            # Use the grouping palette when it covers this label; otherwise fall
            # back to a stable qualitative cycle keyed on the group's index so
            # uncovered traces stay distinct (not all the same grey).
            color = (palette.get(str(g)) if palette else None) \
                or _FALLBACK_CYCLE[gi % len(_FALLBACK_CYCLE)]
            fig.add_trace(go.Scatterpolar(
                r=r_closed, theta=theta, mode="lines+markers",
                name=str(g), connectgaps=True,
                line=dict(color=color, width=2),
                marker=dict(color=color, size=5),
                fill="toself", fillcolor=_rgba(color, 0.12),
                hovertemplate="<b>%{theta}</b><br>" + str(g)
                + ": %{r:.2f}<extra></extra>",
            ))

        radial_title = ("trait z-score (across groups)" if use_z
                        else ("scDRS norm score" if state["score_type"]
                              == "norm_score" else "mean scDRS z-score"))
        fig.update_layout(
            height=560,
            margin=dict(l=40, r=40, t=50, b=30),
            font=dict(family=_PLOTLY_FONT, size=11, color="#1e293b"),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            title=dict(text=f"Disease fingerprint  ·  {grouping_select.value}",
                       x=0.01, font=dict(size=13)),
            polar=dict(
                bgcolor="rgba(0,0,0,0)",
                radialaxis=dict(
                    title=dict(text=radial_title, font=dict(size=10)),
                    gridcolor="#e2e8f0", linecolor="#cbd5e1",
                    tickfont=dict(size=9, color="#64748b"),
                    angle=90,
                ),
                angularaxis=dict(
                    gridcolor="#e2e8f0", linecolor="#cbd5e1",
                    tickfont=dict(size=10, color="#334155"),
                ),
            ),
            legend=dict(font=dict(size=10), orientation="v",
                        yanchor="top", y=1, xanchor="left", x=1.02),
        )
        plot_pane.object = fig

        kind = ("z-scored across groups (radius = SDs from the per-trait group "
                "mean)" if use_z else "raw per-group mean scores")
        note_pane.object = (
            f"<span style='color:#64748b;font-size:12px;'>{len(sel)} group(s) "
            f"× {len(traits)} traits · radius = {kind}.</span>")

    def _on_basis_change(*_e):
        _recompute_means()
        _render()

    grouping_select.param.watch(_on_basis_change, "value")
    score_select.param.watch(_on_basis_change, "value")
    group_select.param.watch(_render, "value")
    radius_select.param.watch(_render, "value")

    _recompute_means()
    _render()

    controls = pn.Row(
        pn.Column(_ctrl_label("Grouping"), grouping_select,
                  sizing_mode="stretch_width"),
        pn.Column(_ctrl_label("Score type"), score_select,
                  sizing_mode="stretch_width"),
        pn.Column(_ctrl_label("Radius"), radius_select,
                  sizing_mode="stretch_width"),
        sizing_mode="stretch_width", margin=(2, 0, 6, 0))

    body = pn.Row(
        pn.Column(_ctrl_label("Groups (overlay)"), group_select,
                  width=300, margin=(0, 8, 0, 0)),
        pn.Column(note_pane, plot_pane, sizing_mode="stretch_width"),
        sizing_mode="stretch_width")

    return pn.Column(controls, body, sizing_mode="stretch_width")


def _rgba(hex_color, alpha):
    """'#rrggbb' -> 'rgba(r,g,b,alpha)' for a translucent fill. Non-hex inputs
    pass through unchanged."""
    h = (hex_color or "").lstrip("#")
    if len(h) != 6:
        return hex_color
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return hex_color
    return f"rgba({r},{g},{b},{alpha})"
