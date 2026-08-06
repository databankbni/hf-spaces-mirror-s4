"""Marker dotplot tab (human-DA atlas).

A scanpy-style marker dotplot rendered as a single go.Scatter: x = group,
y = gene; marker SIZE encodes the fraction of cells in the group expressing the
gene ((expr > 0).mean() per group), marker COLOR encodes the group's mean
expression. Controls:

  - genes        : multi AutocompleteInput over data["gene_names"] (+ a comma
                   list box) to assemble the gene set.
  - grouping     : RadioButtonGroup over cfg.cluster_groupings, DEFAULT HMoE.
  - source       : Raw (log1p) via get_gene_expression vs ALRA via
                   get_alra_expression.
  - standardize  : z-score the colour (mean expr) per gene across groups.
  - order        : optionally reorder genes and/or groups by hierarchical
                   linkage on the mean-expression matrix.

This module is self-contained: it does NOT import the nested grouping helpers
from callbacks.py/layout.py (those are closures). Grouping resolution and the
palette come straight from cfg.cluster_groupings + data, mirroring
_resolve_grouping_vals / _make_tab_grouping exactly.
"""
from __future__ import annotations

import html

import numpy as np
import panel as pn
import plotly.graph_objects as go

from ..button_group import wide_radio_group


# ---------------------------------------------------------------------------
# Grouping helpers (standalone mirrors of callbacks._resolve_grouping_vals /
# layout._make_tab_grouping; both originals are nested closures we can't import).
# ---------------------------------------------------------------------------
def _grouping_options(cfg) -> dict[str, str]:
    """display_name -> obs_column for every cfg.cluster_groupings entry."""
    if cfg is not None and getattr(cfg, "cluster_groupings", None):
        return {g.display_name: g.obs_column for g in cfg.cluster_groupings}
    return {}


def _default_grouping_display(cfg) -> str | None:
    """The HMoE grouping's display_name (mandatory default), else the first."""
    if cfg is None or not getattr(cfg, "cluster_groupings", None):
        return None
    groupings = cfg.cluster_groupings
    for g in groupings:
        if getattr(g, "key", "") == "hmoe":
            return g.display_name
    for g in groupings:
        if "hmoe" in (g.display_name or "").lower():
            return g.display_name
    return groupings[0].display_name


def _resolve_group_vals(cfg, data, grouping_display) -> np.ndarray | None:
    """Per-cell string label array for the chosen grouping display name."""
    if cfg is not None and getattr(cfg, "cluster_groupings", None):
        for g in cfg.cluster_groupings:
            if g.display_name == grouping_display \
                    and g.obs_column in data["obs"].columns:
                return np.asarray(data["obs"][g.obs_column].values, dtype=str)
    return None


def _linkage_order(mat: np.ndarray) -> np.ndarray:
    """Leaf order of an average-linkage dendrogram over the rows of `mat`.

    Falls back to the identity order if scipy is unavailable or the matrix is
    degenerate (<3 rows / non-finite)."""
    n = mat.shape[0]
    if n < 3 or not np.all(np.isfinite(mat)):
        return np.arange(n)
    try:
        from scipy.cluster.hierarchy import leaves_list, linkage
        from scipy.spatial.distance import pdist
    except Exception:
        return np.arange(n)
    d = pdist(mat, metric="correlation")
    if not np.all(np.isfinite(d)):
        d = pdist(mat, metric="euclidean")
    if not np.all(np.isfinite(d)):
        return np.arange(n)
    return np.asarray(leaves_list(linkage(d, method="average")), dtype=int)


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------
def build_dotplot_tab(data, widgets, callbacks,
                      get_gene_expression, get_alra_expression, cfg=None):
    """Marker dotplot tab. Returns a pn.Column.

    Signature mirrors callbacks.create_callbacks(...) for the two expression
    accessors and cfg, so the integrator can pass the same objects it already
    holds in build_layout's scope.
    """
    gene_names = list(data["gene_names"])
    gene_set = set(g.lower() for g in gene_names)

    group_opts = _grouping_options(cfg)
    default_group = _default_grouping_display(cfg)

    # --- Controls --------------------------------------------------------
    gene_picker = pn.widgets.AutocompleteInput(
        name="Add gene",
        options=sorted(gene_names),
        case_sensitive=False, restrict=True, min_characters=2,
        placeholder="type a gene, press enter to add",
        sizing_mode="stretch_width",
    )
    genes_box = pn.widgets.TextAreaInput(
        name="Genes (comma / newline separated)",
        value="TH, SLC6A3, SLC18A2, CALB1, SOX6, GAD2, ALDH1A1",
        height=70, sizing_mode="stretch_width",
    )

    if group_opts:
        grouping_select = wide_radio_group(
            name="Grouping",
            options=group_opts,
            value=group_opts.get(default_group, next(iter(group_opts.values()))),
        )
    else:
        # cfg-less fallback: no groupings to offer.
        grouping_select = wide_radio_group(
            name="Grouping", options={"(none)": ""}, value="")

    source_select = pn.widgets.RadioButtonGroup(
        name="Expression source",
        # All three scales, matching the sidebar Expression Scale: raw counts,
        # depth-normalized lognorm, and ALRA (dropout-imputed).
        options={"Raw": "raw", "Normalized": "norm", "ALRA (Imputed)": "alra"},
        value="norm", button_type="default", button_style="outline",
        sizing_mode="stretch_width",
    )
    standardize_toggle = pn.widgets.Checkbox(
        name="Standardize (z-score colour per gene)", value=False)
    order_genes_toggle = pn.widgets.Checkbox(
        name="Order genes by linkage", value=False)
    order_groups_toggle = pn.widgets.Checkbox(
        name="Order groups by linkage", value=False)

    status = pn.pane.HTML("", sizing_mode="stretch_width", height=22)
    plot_pane = pn.pane.Plotly(
        height=560, sizing_mode="stretch_width",
        config={"displayModeBar": False})

    # --- gene picker appends into the textarea ---------------------------
    def _append_gene(event):
        g = (event.new or "").strip()
        if not g:
            return
        cur = [t.strip() for t in genes_box.value.replace("\n", ",").split(",")
               if t.strip()]
        if g.lower() not in {c.lower() for c in cur}:
            cur.append(g)
            genes_box.value = ", ".join(cur)
        gene_picker.value = ""

    gene_picker.param.watch(_append_gene, "value")

    def _parse_genes() -> tuple[list[str], list[str]]:
        """(valid genes preserving input order/case-as-in-data, missing tokens)."""
        toks = [t.strip() for t in genes_box.value.replace("\n", ",").split(",")
                if t.strip()]
        canon = {g.lower(): g for g in gene_names}
        valid, missing, seen = [], [], set()
        for t in toks:
            tl = t.lower()
            if tl in gene_set and tl not in seen:
                valid.append(canon[tl])
                seen.add(tl)
            elif tl not in gene_set:
                missing.append(t)
        return valid, missing

    # --- render ----------------------------------------------------------
    def _render(*_e):
        genes, missing = _parse_genes()
        warn = ""
        if missing:
            warn = (f"<span style='color:#b45309;'>skipped (not in data): "
                    f"{html.escape(', '.join(missing[:12]))}"
                    f"{'…' if len(missing) > 12 else ''}</span>")
        if not genes:
            status.object = warn or (
                "<span style='color:#94a3b8;'>add at least one gene.</span>")
            plot_pane.object = go.Figure()
            return

        grouping_display = next(
            (d for d, c in group_opts.items() if c == grouping_select.value),
            None)
        group_vals = _resolve_group_vals(cfg, data, grouping_display)
        if group_vals is None:
            status.object = ("<span style='color:#b91c1c;'>no grouping "
                             "available (cfg.cluster_groupings missing).</span>")
            plot_pane.object = go.Figure()
            return

        # Stable group order: categorical order if available, else sorted unique.
        obs_col = grouping_select.value
        col = data["obs"][obs_col] if obs_col in data["obs"].columns else None
        if col is not None and hasattr(col, "cat"):
            groups = [g for g in list(col.cat.categories.astype(str))
                      if g in set(group_vals)]
        else:
            groups = sorted(set(group_vals.tolist()))
        if not groups:
            status.object = "<span style='color:#b91c1c;'>empty grouping.</span>"
            plot_pane.object = go.Figure()
            return

        _src = source_select.value                         # raw | norm | alra
        get_expr = get_alra_expression if _src == "alra" else get_gene_expression
        src_label = {"alra": "ALRA", "norm": "Normalized", "raw": "Raw"}[_src]

        # group index lists, computed once.
        g_to_rows = {g: np.where(group_vals == g)[0] for g in groups}

        n_g, n_grp = len(genes), len(groups)
        mean_mat = np.full((n_g, n_grp), np.nan, dtype=float)   # colour
        frac_mat = np.zeros((n_g, n_grp), dtype=float)          # size
        unavailable = []
        for gi, gene in enumerate(genes):
            vec = get_expr(gene)
            if vec is None:
                unavailable.append(gene)
                continue
            vec = np.asarray(vec, dtype=float)
            # get_gene_expression returns integer counts. Normalized -> depth-normalize
            # to lognorm (log1p(raw/total*1e4)); Raw -> leave as counts; ALRA is already
            # on the lognorm scale.
            if _src == "norm":
                vec = np.log1p(vec / data["cell_totals"] * 1e4)
            for gj, grp in enumerate(groups):
                rows = g_to_rows[grp]
                if rows.size == 0:
                    continue
                sub = vec[rows]
                mean_mat[gi, gj] = float(sub.mean())
                frac_mat[gi, gj] = float((sub > 0).mean())

        if unavailable and src_label == "ALRA":
            warn = (warn + " " if warn else "") + (
                f"<span style='color:#b45309;'>no ALRA factors for: "
                f"{html.escape(', '.join(unavailable[:12]))}</span>")

        # Colour matrix: optionally z-score per gene (row) across groups.
        color_mat = mean_mat.copy()
        if standardize_toggle.value:
            mu = np.nanmean(color_mat, axis=1, keepdims=True)
            sd = np.nanstd(color_mat, axis=1, keepdims=True)
            sd = np.where(sd > 0, sd, 1.0)
            color_mat = (color_mat - mu) / sd

        # Optional linkage reordering on the mean-expression matrix.
        gene_order = np.arange(n_g)
        group_order = np.arange(n_grp)
        if order_genes_toggle.value and n_g >= 3:
            gene_order = _linkage_order(np.nan_to_num(mean_mat, nan=0.0))
        if order_groups_toggle.value and n_grp >= 3:
            group_order = _linkage_order(np.nan_to_num(mean_mat.T, nan=0.0))

        genes_o = [genes[i] for i in gene_order]
        groups_o = [groups[j] for j in group_order]
        mean_o = mean_mat[np.ix_(gene_order, group_order)]
        frac_o = frac_mat[np.ix_(gene_order, group_order)]
        color_o = color_mat[np.ix_(gene_order, group_order)]

        # Build scatter coordinates (skip cells with no data).
        xs, ys, sizes, colors, texts = [], [], [], [], []
        for gi, gene in enumerate(genes_o):
            for gj, grp in enumerate(groups_o):
                m = mean_o[gi, gj]
                if not np.isfinite(m):
                    continue
                f = frac_o[gi, gj]
                xs.append(grp)
                ys.append(gene)
                sizes.append(f)
                colors.append(color_o[gi, gj])
                texts.append(
                    f"<b>{html.escape(gene)}</b> · {html.escape(str(grp))}<br>"
                    f"mean {src_label}: {m:.3f}<br>"
                    f"fraction expressing: {f * 100:.1f}%")

        if not xs:
            status.object = warn or (
                "<span style='color:#94a3b8;'>no expression in any group.</span>")
            plot_pane.object = go.Figure()
            return

        # Marker size: scale fraction (0..1) into a readable pixel range.
        sizes = np.asarray(sizes, dtype=float)
        marker_px = 4.0 + 26.0 * sizes

        cbar_title = ("z-score" if standardize_toggle.value
                      else f"mean<br>{src_label}")
        colorscale = "RdBu_r" if standardize_toggle.value else "Viridis"

        fig = go.Figure(go.Scatter(
            x=xs, y=ys, mode="markers",
            marker=dict(
                size=marker_px,
                color=colors, colorscale=colorscale,
                showscale=True,
                colorbar=dict(title=dict(text=cbar_title, side="right"),
                              thickness=14, len=0.85),
                line=dict(width=0.5, color="rgba(60,60,60,0.45)"),
            ),
            text=texts, hovertemplate="%{text}<extra></extra>",
        ))
        fig.update_layout(
            template="plotly_white",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            height=max(360, 60 + 26 * len(genes_o)),
            margin=dict(l=10, r=10, t=24, b=10),
            xaxis=dict(
                categoryorder="array", categoryarray=groups_o,
                tickangle=-40, automargin=True,
                title=dict(text=grouping_display or "group")),
            yaxis=dict(
                categoryorder="array",
                categoryarray=list(reversed(genes_o)),  # first gene at top
                automargin=True, title=dict(text="")),
        )
        plot_pane.object = fig

        leg = (f"<span style='color:#475569;'>dot size = fraction expressing · "
               f"colour = {'z-scored ' if standardize_toggle.value else ''}"
               f"mean {src_label} · {len(genes_o)} genes × "
               f"{len(groups_o)} groups</span>")
        status.object = (warn + " &nbsp; " + leg) if warn else leg

    for ctrl in (genes_box, grouping_select, source_select,
                 standardize_toggle, order_genes_toggle, order_groups_toggle):
        ctrl.param.watch(_render, "value")

    _render()

    controls = pn.Column(
        pn.Row(
            pn.Column(_ctrl_label("Grouping"), grouping_select,
                      sizing_mode="stretch_width"),
            sizing_mode="stretch_width"),
        pn.Row(
            pn.Column(_ctrl_label("Expression source"), source_select,
                      width=260),
            pn.Column(_ctrl_label("Options"),
                      standardize_toggle, sizing_mode="stretch_width"),
            sizing_mode="stretch_width"),
        pn.Row(
            pn.Column(_ctrl_label("Add gene"), gene_picker,
                      sizing_mode="stretch_width"),
            pn.Column(order_genes_toggle, order_groups_toggle, width=240),
            sizing_mode="stretch_width"),
        genes_box,
        sizing_mode="stretch_width", margin=(2, 0, 6, 0))

    return pn.Column(
        pn.pane.HTML(
            "<span style='font-size:13px;color:#334155;font-weight:600;'>"
            "Marker dotplot</span>"
            "<div style='font-size:12px;color:#64748b;margin-top:2px;'>"
            "dot size = fraction of cells expressing · colour = mean "
            "expression per group</div>",
            margin=(6, 0, 4, 2)),
        controls,
        status,
        plot_pane,
        sizing_mode="stretch_width")


def _ctrl_label(label: str) -> pn.pane.HTML:
    """Local copy of v3_tabs._ctrl_label (a nested-module helper we avoid
    importing to keep this file edit-free of the existing tree)."""
    return pn.pane.HTML(
        "<span style='font-size:11px;color:#64748b;font-weight:600;"
        "text-transform:uppercase;letter-spacing:0.06em;'>"
        f"{html.escape(label)}</span>",
        height=20, margin=(0, 0, 4, 0))
