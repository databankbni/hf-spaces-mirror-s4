"""Kamath <-> Siletti concordance tab (replaces the old Label Cross-Tab).

The two studies in the human-DA atlas each carry only their OWN per-cell
subtype column (Kamath cells have ``kamath_subtype`` but no Siletti label, and
vice-versa). To compare them we mediate through the shared ``consensus_subtype``
clustering that every cell has: map dataset-A subtype -> consensus_subtype ->
dataset-B subtype, a two-hop crosstab. When the chosen row/column groupings
already co-occur on the same cells (e.g. both are pan-atlas columns like
hmoe_subtype / orig_subtype / consensus_subtype) we fall back to a direct
single-hop crosstab over cells that carry both labels.

Build contract matches v3_tabs.py: ``build_concordance_tab(data, widgets,
callbacks)`` -> ``pn.Column``. ``cfg`` is accepted optionally so the grouping
options can follow cfg.cluster_groupings when wired up; otherwise the options
are discovered from the obs columns that are present.
"""
from __future__ import annotations

import numpy as np
import panel as pn
import plotly.graph_objects as go

from ..button_group import wide_radio_group
from ..heatmap import fraction_color_limits

# Mediating column that every cell carries (shared integrated clustering).
_MEDIATOR_COL = "consensus_subtype"

# Candidate grouping columns (obs column -> display label), in menu order.
# Only those actually present in data["obs"] are surfaced.
_CANDIDATE_GROUPINGS = [
    ("kamath_subtype", "Kamath subtype"),
    ("siletti_subtype", "Siletti subtype"),
    ("orig_subtype", "Ground truth (orig)"),
    ("hmoe_subtype", "HMoE subtype"),
    ("consensus_subtype", "Integrated subtype"),
    ("leiden_rpca", "Leiden (RPCA)"),
    ("leiden_scvi", "Leiden (scVI)"),
    ("leiden_sccraft", "Leiden (scCRAFT)"),
]

_PLOTLY_FONT = "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"


def _ctrl_label(text: str) -> pn.pane.HTML:
    return pn.pane.HTML(
        f'<div style="font-size:10px;font-weight:700;color:#718096;'
        f'text-transform:uppercase;letter-spacing:1px;margin:0 0 3px 2px;">'
        f'{text}</div>', margin=(0, 0, 0, 0))


def _grouping_options(data, cfg):
    """Return {display_label: obs_column} for every available grouping.

    Prefers cfg.cluster_groupings (display_name -> obs_column) when supplied,
    then unions in the known atlas columns so the per-study subtype columns and
    the integrated clustering are always offered regardless of cfg.
    """
    obs = data["obs"]
    opts: dict[str, str] = {}
    if cfg is not None and getattr(cfg, "cluster_groupings", None):
        for g in cfg.cluster_groupings:
            if g.obs_column in obs.columns:
                opts[g.display_name] = g.obs_column
    for col, label in _CANDIDATE_GROUPINGS:
        if col in obs.columns and col not in opts.values():
            opts[label] = col
    return opts


def _col_str(obs, col):
    """Per-cell label array as str, with empty/NaN sentinels blanked out."""
    vals = np.asarray(obs[col].values, dtype=str)
    # Treat the usual missing-value sentinels as "no label".
    vals[np.isin(vals, ("nan", "NaN", "None", "", "NA", "<NA>"))] = ""
    return vals


def _twohop_pairs(row_vals, col_vals, med_vals):
    """Expand a two-hop A -> mediator -> B mapping into weighted (row, col)
    contributions, used when the row and column labels never co-occur on the
    same cell (each study only labels its own cells).

    For each mediator cluster m: row cells in m define a distribution over row
    labels; col cells in m define a distribution over col labels. Their outer
    product (scaled by the cells available on each side) is the expected joint
    flow through that cluster. Returns parallel arrays (row_lab, col_lab,
    weight) suitable for accumulating into a crosstab.

    Marginals (verified): per cluster the weights sum to n_row, so the ROW
    marginal equals the actual row-cell counts per cluster. The COLUMN marginal
    of a label is sum_m (n_row_m * c_frac_m[label]) -- the row-weighted
    outer-product mass, i.e. an expected co-abundance estimate, NOT an observed
    co-occurrence count.
    """
    out_rows: list[str] = []
    out_cols: list[str] = []
    out_w: list[float] = []
    has_row = row_vals != ""
    has_col = col_vals != ""
    for m in np.unique(med_vals[med_vals != ""]):
        in_m = med_vals == m
        r_lab = row_vals[in_m & has_row]
        c_lab = col_vals[in_m & has_col]
        if r_lab.size == 0 or c_lab.size == 0:
            continue
        r_u, r_c = np.unique(r_lab, return_counts=True)
        c_u, c_c = np.unique(c_lab, return_counts=True)
        r_frac = r_c / r_c.sum()
        # Weight = (#row cells in cluster) split across col distribution. This
        # keeps the row marginal equal to the actual row-cell counts per
        # cluster, so row% normalization stays interpretable.
        n_row = float(r_c.sum())
        c_frac = c_c / c_c.sum()
        for i, rl in enumerate(r_u):
            for j, cl in enumerate(c_u):
                out_rows.append(rl)
                out_cols.append(cl)
                out_w.append(n_row * r_frac[i] * c_frac[j])
    if not out_rows:
        return (np.array([], dtype=str), np.array([], dtype=str),
                np.array([], dtype=float))
    return (np.asarray(out_rows, dtype=str), np.asarray(out_cols, dtype=str),
            np.asarray(out_w, dtype=float))


def _build_crosstab(data, row_col, col_col):
    """Return (row_labels, col_labels, matrix, mediated) for the chosen
    groupings. ``matrix[i, j]`` is the (possibly fractional) cell count for
    row_labels[i] x col_labels[j]. ``mediated`` flags the two-hop path.

    Direct path: cells carrying BOTH labels (single-hop crosstab).
    Two-hop path: when no cell carries both labels (disjoint study columns),
    mediate through consensus_subtype.
    """
    obs = data["obs"]
    row_vals = _col_str(obs, row_col)
    col_vals = _col_str(obs, col_col)

    both = (row_vals != "") & (col_vals != "")
    n_both = int(both.sum())

    if n_both > 0:
        r = row_vals[both]
        c = col_vals[both]
        w = np.ones(r.shape[0], dtype=float)
        mediated = False
    elif _MEDIATOR_COL in obs.columns:
        med_vals = _col_str(obs, _MEDIATOR_COL)
        r, c, w = _twohop_pairs(row_vals, col_vals, med_vals)
        mediated = True
    else:
        return None

    if r.size == 0:
        return None

    row_labels = sorted(np.unique(r))
    col_labels = sorted(np.unique(c))
    r_idx = {v: i for i, v in enumerate(row_labels)}
    c_idx = {v: j for j, v in enumerate(col_labels)}
    matrix = np.zeros((len(row_labels), len(col_labels)), dtype=float)
    for rl, cl, wt in zip(r, c, w):
        matrix[r_idx[rl], c_idx[cl]] += wt
    return row_labels, col_labels, matrix, mediated


def _normalize(matrix, mode):
    if mode == "Row %":
        s = matrix.sum(axis=1, keepdims=True)
        s[s == 0] = 1.0
        return matrix / s
    if mode == "Col %":
        s = matrix.sum(axis=0, keepdims=True)
        s[s == 0] = 1.0
        return matrix / s
    return matrix


def _ordered_axes(matrix, row_labels):
    """Return (row_order, col_order) matching build_probability_heatmap:
    columns by cosine dendrogram on the row-normalized RAW counts, rows grouped
    by family (prefix before _ or :) then label. Ordering is derived from the
    raw count matrix so it is identical across the Row%/Col% toggle (the
    toggle only changes the displayed cell values, never the axis order)."""
    from scipy.cluster.hierarchy import linkage, leaves_list
    from scipy.spatial.distance import pdist

    row_sums = matrix.sum(axis=1, keepdims=True)
    row_sums[row_sums == 0] = 1.0
    matrix_norm = matrix / row_sums

    if matrix_norm.shape[1] > 2:
        col_dist = pdist(matrix_norm.T, metric="cosine")
        col_dist = np.nan_to_num(col_dist, nan=0.0)
        col_order = list(leaves_list(linkage(col_dist, method="average")))
    else:
        col_order = list(range(matrix_norm.shape[1]))

    def _get_family(name):
        for sep in ("_", ":"):
            if sep in name:
                return name.split(sep)[0]
        return name

    families = [_get_family(s) for s in row_labels]
    row_order = sorted(range(len(row_labels)),
                       key=lambda i: (families[i], row_labels[i]))
    return row_order, col_order


def _heatmap_figure(matrix, norm, row_labels, col_labels,
                    row_label, col_label, mode):
    """Heatmap built directly from the already-normalized matrix ``norm`` so the
    cell values honor the chosen normalization (Row % or Col %).

    Column/row ordering reuses build_probability_heatmap's dendrogram + family
    ordering (computed from the raw counts ``matrix`` via _ordered_axes), but
    the z values come straight from ``norm``, not from a re-row-normalized
    crosstab. This is what makes Col % a real alternative to Row %.
    """
    row_order, col_order = _ordered_axes(matrix, row_labels)
    ordered_rows = [row_labels[i] for i in row_order]
    ordered_cols = [col_labels[j] for j in col_order]
    z = norm[np.ix_(row_order, col_order)]

    cbar_title = "Fraction"
    z_fmt = "%{z:.3f}"

    # z is a share in [0, 1]; see fraction_color_limits.
    display_min, display_max = fraction_color_limits(z)

    fig = go.Figure(data=go.Heatmap(
        z=z,
        x=ordered_cols,
        y=ordered_rows,
        colorscale="Viridis",
        zmin=display_min,
        zmax=display_max,
        colorbar=dict(title=cbar_title),
        hovertemplate=(
            f"{row_label}: %{{y}}<br>"
            f"{col_label}: %{{x}}<br>"
            f"{cbar_title}: {z_fmt}<extra></extra>"
        ),
    ))
    fig.update_layout(
        xaxis_title=col_label,
        yaxis_title=row_label,
        height=max(500, len(ordered_rows) * 22),
        margin=dict(l=160, r=20, t=30, b=120),
        xaxis_tickangle=-45,
        yaxis=dict(dtick=1),
        font=dict(family=_PLOTLY_FONT),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    cap_text = (
        f"color range {display_min:.3g} to {display_max:.3g} (full); "
        "hover shows exact values"
    )
    fig.add_annotation(
        x=1, y=1.06, xref="paper", yref="paper",
        xanchor="right", showarrow=False, text=cap_text,
        font=dict(size=10, color="#64748b"),
    )
    return fig


_SANKEY_FAMCOL = {"sox6": "#2e75b6", "calb1": "#e8792b", "gad2": "#4a9d3f"}


def _sankey_famcolor(label):
    """Family colour (Sox6 blue / Calb1 orange / Gad2 green) from a subtype label's
    prefix, e.g. 'Sox6:Vcan', 'CALB1_CALCR', 'Gad2:Ebf2'. Grey for anything else."""
    s = str(label).lower()
    for key, col in _SANKEY_FAMCOL.items():
        if s.startswith(key):
            return col
    return "#9aa3b2"


def _sankey_rgba(hex_color, alpha):
    # tolerate non-#rrggbb palette entries (named colors, short hex) -> neutral grey
    if not (isinstance(hex_color, str) and len(hex_color) == 7 and hex_color[0] == "#"):
        return f"rgba(154,163,178,{alpha})"
    try:
        r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    except ValueError:
        return f"rgba(154,163,178,{alpha})"
    return f"rgba({r},{g},{b},{alpha})"


def _sankey_tint(hex_color, idx, n):
    """Lighten/darken a family colour by rank so each subtype gets its own shade
    (same scheme the config palette uses for the UMAP)."""
    import colorsys
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    l = max(0.32, min(0.72, l + 0.16 * (idx - n / 2)))
    rn, gn, bn = colorsys.hls_to_rgb(h, l, s)
    return f"#{int(rn * 255):02x}{int(gn * 255):02x}{int(bn * 255):02x}"


def _sankey_subtype_palette(base_pal, labels):
    """Per-subtype colours for a column. Use the config/UMAP palette where present
    (exact UMAP match); otherwise family-shade each subtype so it's still per-subtype
    (columns like kamath_subtype/siletti_subtype carry no config palette)."""
    base_pal = base_pal or {}
    pal = {}
    by_fam = {}
    for L in labels:
        L = str(L)
        if L in base_pal:
            pal[L] = base_pal[L]
        else:
            by_fam.setdefault(_sankey_famcolor(L), []).append(L)
    for base, subs in by_fam.items():
        subs = sorted(subs)
        for i, L in enumerate(subs):
            pal[L] = _sankey_tint(base, i, len(subs)) if base.startswith("#") and len(base) == 7 else base
    return pal


def _sankey_metric_color(v, vmin, vmax, diverging=False):
    """Node tint for the scDRS / depletion overlay. Sequential Reds for scDRS,
    diverging blue(depleted)->red(enriched) for PD depletion."""
    if v is None or vmax is None:
        return "#cbd5e1"
    if diverging:
        m = max(abs(vmin), abs(vmax)) or 1.0
        t = max(-1.0, min(1.0, v / m))
        if t >= 0:
            return _sankey_rgba("#d62728", round(0.2 + 0.65 * t, 3))
        return _sankey_rgba("#2563eb", round(0.2 + 0.65 * (-t), 3))
    rng = (vmax - vmin) or 1.0
    t = max(0.0, min(1.0, (v - vmin) / rng))
    r, g, b = int(255 - 90 * t), int(238 - 170 * t), int(226 - 182 * t)
    return f"rgba({r},{g},{b},0.95)"


#: Sankey node geometry. Shared by the trace and the height calculation so the
#: figure can never be shorter than the nodes it has to draw.
_NODE_THICKNESS = 16
_NODE_PAD = 18
_VERTICAL_MARGINS = 50          # title + top/bottom margin


def _sankey_figure(matrix, row_labels, col_labels, row_label, col_label,
                   row_pal=None, col_pal=None, node_values=None,
                   color_mode="Subtype", value_range=None, diverging=False,
                   counts=None, share_label="of row", mediated=False):
    """go.Sankey over the crosstab. Nodes/ribbons use the SAME per-subtype palette as
    the UMAP (row_pal / col_pal); ribbon opacity scales with flow magnitude so small
    flows fade but stay. Optional node overlay tints by scDRS / PD depletion. Transparent
    background. Tiny flows (<0.2%) are dropped for legibility.

    `mediated` marks the two-hop path, where the two label sets never co-occur
    on a cell and `counts` holds EXPECTED co-abundance mass rather than observed
    cells. Calling that "cells" overstates it badly (a Siletti node read 6,651
    "cells" against 823 real ones), so the unit word changes with it.

    `matrix` is the NORMALIZED crosstab, so ribbon width reads as the share the
    Display-values toggle promises. Hover text must therefore come from
    `counts` (the raw crosstab): formatting the normalized value directly
    printed every flow as "0" (fractions in [0, 1] through `%{value:.0f}`) and
    labelled node totals -- sums of fractions -- as "cells"."""
    n_rows = len(row_labels)
    nodes = [str(r) for r in row_labels] + [str(c) for c in col_labels]
    row_pal = row_pal or {}
    col_pal = col_pal or {}
    node_values = node_values or {}

    def sub_color(i):
        pal = row_pal if i < n_rows else col_pal
        return pal.get(nodes[i]) or _sankey_famcolor(nodes[i])

    if color_mode != "Subtype" and node_values:
        vmin, vmax = value_range if value_range else (0.0, 1.0)
        palette = [_sankey_metric_color(node_values.get(nodes[i]), vmin, vmax, diverging)
                   for i in range(len(nodes))]
    else:
        palette = [sub_color(i) for i in range(len(nodes))]

    src: list[int] = []
    tgt: list[int] = []
    val: list[float] = []
    link_meta: list[list[float]] = []      # [raw cells, share %] per ribbon
    total = matrix.sum()
    thresh = 0.0 if total == 0 else total * 0.002  # drop <0.2% flows
    for i in range(n_rows):
        for j in range(len(col_labels)):
            v = float(matrix[i, j])
            if v > thresh:
                src.append(i)
                tgt.append(n_rows + j)
                val.append(v)
                link_meta.append([
                    float(counts[i, j]) if counts is not None else float("nan"),
                    v * 100.0,
                ])
    # Node totals are real cell counts from the raw crosstab, not the sum of
    # normalized ribbon values that plotly's %{value} would otherwise report.
    if counts is not None:
        node_totals = ([float(counts[i, :].sum()) for i in range(n_rows)]
                       + [float(counts[:, j].sum()) for j in range(len(col_labels))])
    else:
        node_totals = [float("nan")] * len(nodes)
    vmax_link = max(val) if val else 1.0
    # ribbon keeps the SOURCE subtype colour; opacity grows with flow so the big
    # flows read and the small ones recede without disappearing.
    link_color = [_sankey_rgba(sub_color(s), round(0.09 + 0.55 * (val[k] / vmax_link), 3))
                  for k, s in enumerate(src)]

    unit = "expected cells" if mediated else "cells"
    fig = go.Figure(go.Sankey(
        arrangement="snap",
        node=dict(
            label=nodes, color=palette,
            pad=_NODE_PAD, thickness=_NODE_THICKNESS,
            line=dict(color="rgba(148,163,184,0.5)", width=0.4),
            customdata=node_totals,
            hovertemplate=("%{label}<br>%{customdata:,.0f} "
                           + unit + "<extra></extra>"),
        ),
        link=dict(source=src, target=tgt, value=val, color=link_color,
                  customdata=link_meta,
                  hovertemplate=("%{source.label} → %{target.label}<br>"
                                 "%{customdata[0]:,.0f} " + unit + " "
                                 f"(%{{customdata[1]:.1f}}% {share_label})"
                                 "<extra></extra>")),
    ))
    # Height from what the nodes actually need, not a flat per-node guess.
    # Only the TALLER side constrains the figure (rows and columns are stacked
    # independently), and each node occupies thickness + pad. `len(nodes) * 18`
    # allowed roughly half that, so plotly crushed the nodes together and the
    # ribbons piled into an unreadable tangle.
    _tallest = max(n_rows, len(col_labels))
    _needed = (_tallest * _NODE_THICKNESS
               + max(_tallest - 1, 0) * _NODE_PAD
               + _VERTICAL_MARGINS)
    fig.update_layout(
        height=max(560, _needed),
        margin=dict(l=10, r=10, t=40, b=10),
        font=dict(family=_PLOTLY_FONT, size=11.5, color="#64748b"),
        title=dict(text=f"{row_label}  →  {col_label}", x=0.01, font=dict(size=13, color="#64748b")),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def build_concordance_tab(data, widgets=None, callbacks=None, cfg=None):
    """Kamath <-> Siletti concordance tab.

    Parameters
    ----------
    data : dict
        The standard exploreseq data dict (needs ``obs`` with the subtype /
        consensus_subtype columns).
    widgets, callbacks : optional
        Accepted for contract parity with v3_tabs.build_* functions; unused
        here (this tab owns its own controls).
    cfg : DatasetConfig, optional
        When given, cfg.cluster_groupings seed the grouping menus; the known
        atlas columns are always unioned in regardless.
    """
    obs = data["obs"]
    opts = _grouping_options(data, cfg)
    if len(opts) < 2:
        return pn.Column(pn.pane.Markdown(
            "### Concordance\n*No comparable label columns found in this "
            "dataset.*"))

    # Default comparison for both Sankey and heatmap: the study-authored Kamath
    # subtype on the left, and the per-cell HMoE subtype prediction on the right.
    col_to_label = {v: k for k, v in opts.items()}
    row_default = col_to_label.get("kamath_subtype", next(iter(opts)))
    col_default = col_to_label.get("hmoe_subtype",
                                   list(opts)[1] if len(opts) > 1
                                   else next(iter(opts)))

    rows_select = pn.widgets.Select(
        name="", options=list(opts.keys()), value=row_default,
        sizing_mode="stretch_width")
    cols_select = pn.widgets.Select(
        name="", options=list(opts.keys()), value=col_default,
        sizing_mode="stretch_width")
    normalize_toggle = wide_radio_group(
        name="Display values",
        options={
            "Where each row maps": "Row %",
            "What makes each column": "Col %",
        },
        value="Row %")
    view_toggle = wide_radio_group(
        name="View", options=["Sankey", "Heatmap"], value="Sankey")
    # scDRS / depletion overlay for the Sankey nodes (only offered if the data carries it)
    _oc = set(obs.columns)
    _node_opts = ["Subtype"]
    if "scdrs_pd_norm_score" in _oc:
        _node_opts.append("scDRS PD")
    if "disease_status" in _oc:
        _node_opts.append("PD depletion")
    nodecolor_toggle = wide_radio_group(
        name="Node color", options=_node_opts, value="Subtype",
        visible=len(_node_opts) > 1)
    scope_note = ""
    if {"study", "hmoe_family"}.issubset(obs.columns):
        study = _col_str(obs, "study")
        family = _col_str(obs, "hmoe_family")
        kamath_n = int((study == "Kamath").sum())
        kamath_gad2 = int(((study == "Kamath") & (family == "Gad2")).sum())
        siletti_gad2 = int(((study == "Siletti") & (family == "Gad2")).sum())
        scope_note = (
            "<div style='font-size:12px;color:#64748b;margin:2px 4px 8px;'>"
            f"Kamath scope: <b>{kamath_n:,}</b> cells and "
            f"<b>{kamath_gad2}</b> HMoE-predicted Gad2 cells. "
            f"The <b>{siletti_gad2}</b> HMoE Gad2 cells belong to Siletti and "
            "are not included as Kamath populations.</div>"
        )

    def _node_metric(mode, row_col, col_col, row_labels, col_labels):
        """Per-node value + range for the overlay. Computed over ALL cells with that
        label (robust to the two-hop case)."""
        if mode == "Subtype":
            return None, None, False
        vals = {}
        if mode == "scDRS PD" and "scdrs_pd_norm_score" in obs:
            s = np.asarray(obs["scdrs_pd_norm_score"].values, float)
            for col, labs in ((row_col, row_labels), (col_col, col_labels)):
                arr = obs[col].astype(str).values
                for L in labs:
                    m = arr == str(L)
                    if m.any():
                        vals[str(L)] = float(np.nanmean(s[m]))
            vv = list(vals.values())
            return (vals, (min(vv), max(vv)), False) if vv else (None, None, False)
        if mode == "PD depletion" and "disease_status" in obs:
            ds = obs["disease_status"].astype(str).values
            pdm, ctm = ds == "PD", ds == "Ctrl"
            npd, nct = int(pdm.sum()), int(ctm.sum())
            if npd and nct:
                for col, labs in ((row_col, row_labels), (col_col, col_labels)):
                    arr = obs[col].astype(str).values
                    for L in labs:
                        m = arr == str(L)
                        a = (m & pdm).sum() / npd
                        b = (m & ctm).sum() / nct
                        vals[str(L)] = float(np.log2((a + 1e-6) / (b + 1e-6)))
                vv = list(vals.values())
                return (vals, (min(vv), max(vv)), True) if vv else (None, None, False)
        return None, None, False

    plot_pane = pn.pane.Plotly(
        height=560, sizing_mode="stretch_width",
        config={"displayModeBar": False})

    def _show(fig):
        """Assign `fig` and let the pane take the figure's own height.

        The pane was pinned at 560px while _sankey_figure sizes itself to
        max(560, n_nodes * 18): 18 rows against 18 columns is a 648px figure,
        so the ribbons were squeezed into a pane 88px too short. Any layout
        that adds labels made it worse.
        """
        height = getattr(getattr(fig, "layout", None), "height", None)
        if height:
            plot_pane.height = int(height)
        plot_pane.object = fig
    note_pane = pn.pane.HTML("", sizing_mode="stretch_width",
                             margin=(2, 4, 6, 4))
    normalization_note = pn.pane.HTML(
        "", sizing_mode="stretch_width", margin=(0, 4, 5, 4)
    )

    def _render(*_e):
        row_label = rows_select.value
        col_label = cols_select.value
        row_col = opts[row_label]
        col_col = opts[col_label]

        if row_col == col_col:
            plot_pane.object = None
            normalization_note.object = ""
            note_pane.object = (
                "<span style='color:#94a3b8;font-size:13px;'>Pick two "
                "different groupings to compare.</span>")
            return

        res = _build_crosstab(data, row_col, col_col)
        if res is None:
            plot_pane.object = None
            normalization_note.object = ""
            note_pane.object = (
                "<span style='color:#dc2626;font-size:13px;'>No cells carry "
                "both labels and no consensus_subtype mediator is available "
                "for a two-hop mapping.</span>")
            return
        row_labels, col_labels, matrix, mediated = res
        if normalize_toggle.value == "Row %":
            normalization_note.object = (
                "<div style='font-size:11.5px;color:#64748b;'>"
                f"<b>Where each row maps:</b> every {row_label} row sums to 100%. "
                f"This asks where each {row_label} maps across "
                f"{col_label}.</div>"
            )
        elif normalize_toggle.value == "Col %":
            normalization_note.object = (
                "<div style='font-size:11.5px;color:#64748b;'>"
                f"<b>What makes each column:</b> every {col_label} column sums to "
                f"100%. This asks which {row_label} populations contribute "
                f"to each {col_label}.</div>"
            )
        if mediated:
            note_pane.object = (
                "<span style='color:#64748b;font-size:12px;'>Two-hop "
                f"mapping via <b>{_MEDIATOR_COL}</b> (the two label sets never "
                "co-occur on the same cell). Each cell is an <b>expected "
                "co-abundance</b> estimate, not an observed count: per shared "
                "cluster, the row-cell count is split across the column "
                "distribution (row-weighted outer product). The row marginal "
                "equals the actual row-cell counts per cluster; the column "
                "marginal is the row-weighted expected joint mass.</span>")
        else:
            n_both = int(matrix.sum())
            note_pane.object = (
                "<span style='color:#64748b;font-size:12px;'>Direct crosstab "
                f"over {n_both:,} cells carrying both labels.</span>")

        norm = _normalize(matrix, normalize_toggle.value)

        if view_toggle.value == "Sankey":
            # per-subtype palette (same colours as the UMAP) + optional scDRS/depletion overlay
            pbc = data.get("palette_by_col") or {}
            nvals, vrange, diverging = _node_metric(
                nodecolor_toggle.value, row_col, col_col, row_labels, col_labels)
            _show(_sankey_figure(
                norm, row_labels, col_labels, row_label, col_label,
                row_pal=_sankey_subtype_palette(pbc.get(row_col), row_labels),
                col_pal=_sankey_subtype_palette(pbc.get(col_col), col_labels),
                node_values=nvals, color_mode=nodecolor_toggle.value,
                value_range=vrange, diverging=diverging,
                counts=matrix,
                share_label=("of row" if normalize_toggle.value == "Row %"
                             else "of column"),
                mediated=mediated))
            return

        # Heatmap built directly from the already-normalized matrix so the cell
        # Values reflect the chosen normalization (Row % or Col %).
        # Axis ordering still reuses build_probability_heatmap's dendrogram +
        # family ordering (computed from the raw counts inside _heatmap_figure).
        _show(_heatmap_figure(
            matrix, norm, row_labels, col_labels,
            row_label, col_label, normalize_toggle.value))

    for w in (
        rows_select, cols_select, normalize_toggle, view_toggle,
        nodecolor_toggle,
    ):
        w.param.watch(_render, "value")
    _render()

    # Two purposeful lines instead of one 1248px line in a ~1040px tab, which
    # `nowrap` simply cut off at "Node color". Letting all five wrap freely
    # packs them 4 + 1, which reads as an accident; splitting them by what they
    # do -- WHAT is being compared, then HOW it is drawn -- gives 540px and
    # 660px, both of which fit with room to spare. Each line still wraps on its
    # own if the window gets narrow, and widths stay fixed (flex 0 0) so a label
    # is never compressed to the point of clipping.
    def _control_line(*groups):
        return pn.FlexBox(
            *groups, flex_direction="row", flex_wrap="wrap",
            justify_content="start", align_items="end", gap="8px 12px",
            sizing_mode="stretch_width", margin=(0, 0, 0, 0))

    controls = pn.Column(
        _control_line(
            pn.Column(_ctrl_label("Rows"), rows_select,
                      width=180, max_width=180, styles={"flex": "0 0 180px"}),
            pn.Column(_ctrl_label("Columns"), cols_select,
                      width=180, max_width=180, styles={"flex": "0 0 180px"}),
            pn.Column(_ctrl_label("View"), view_toggle,
                      width=180, max_width=180, styles={"flex": "0 0 180px"}),
        ),
        _control_line(
            pn.Column(_ctrl_label("Display values"), normalize_toggle,
                      width=310, max_width=310, styles={"flex": "0 0 310px"}),
            pn.Column(_ctrl_label("Node color"), nodecolor_toggle,
                      width=350, max_width=350, styles={"flex": "0 0 350px"}),
        ),
        sizing_mode="stretch_width", margin=(2, 0, 6, 0))

    return pn.Column(
        controls, normalization_note, pn.pane.HTML(scope_note), note_pane,
        plot_pane, sizing_mode="stretch_width"
    )
