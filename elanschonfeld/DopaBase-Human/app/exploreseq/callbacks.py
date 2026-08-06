"""Reactive callbacks: plot updates, info bar, summary, DE runner."""

import asyncio
import io
import threading
import time

import numpy as np
import pandas as pd
import panel as pn
import scipy.sparse

from .constants import (
    ATLAS_PLOT_HEIGHT,
    CAMERA_PRESETS,
    SEED,
    card_header_html,
    FAMILY_COLORS,
    GENE_COLORSCALE,
    resolve_gene_colorscale,
    NBH_COLORS,
    SAMPLE_COLORS,
    SUBTYPE_COLORS,
    TRAIT_DISPLAY,
    trait_display,
)
from .plots import (
    build_2d_scatter, build_3d_scatter, make_coexpression_colors,
    rgb_to_hex, _scene_aspectratio_from_ranges, _scene_axis_ranges,
    _clamp_range,
)
from .analysis import (
    cp10k_gene_means,
    sparse_wilcoxon_de,
    pseudobulk_welch_de,
    pseudobulk_deseq2_wald,
    build_volcano_figure,
    build_violin_figure,
    build_gene_correlation_figure,
    build_composition_figure,
    build_probability_heatmap,
    compute_gene_set_score,
    run_prerank_gsea,
    run_ora_enrichment,
    get_gene_set_genes_from_library,
    GSEA_LIBRARIES,
)

# Plotly pane config for publication-quality screenshots.
# `responsive: True` forces Plotly to re-measure its SVG overlay (used for
# drag-select / zoom-box) whenever the parent CSS box changes. Without it,
# resizing the sidebar or layout splits leaves the overlay anchored to
# stale dimensions — symptom is the zoom rectangle appearing offset from
# the cursor.
PLOTLY_CONFIG = {
    "responsive": True,
    "displaylogo": False,
    # Double-click resets the view. It was disabled here on the argument that
    # Reset View is the explicit route, but users expect double-click to undo a
    # zoom and it is the only way back on the 2D embedding. The lens listens for
    # dblclick and clears itself, so the two gestures do not fight.
    "doubleClick": "reset+autosize",
    "toImageButtonOptions": {
        "format": "png",
        "width": 1600,
        "height": 1100,
        "filename": "m2h_explorer",
    },
}

# Kept as a distinct name so the flat spatial pane can diverge later; both panes
# currently want double-click to reset.
PLOTLY_2D_CONFIG = dict(PLOTLY_CONFIG)


async def _off_loop(fn):
    """Await a blocking computation in a worker thread.

    Panel callbacks run on the same Tornado IOLoop that services the websocket,
    so a synchronous multi-second computation freezes everything: the progress
    indicator never paints (its property change cannot be flushed until the
    callback returns) and the heartbeat stalls, which is what produced the
    "Reconnecting to DopaBase..." banner on long jobs. Running the work off the
    loop keeps both alive. ``fn`` must take no arguments and must not touch
    Bokeh models -- return plain data and render it back on the loop.
    """
    await asyncio.sleep(0)          # flush the pending UI state to the browser
    return await asyncio.get_running_loop().run_in_executor(None, fn)


def _plotly_coord_is_all_none(values):
    if isinstance(values, np.ndarray):
        values = values.tolist()
    return isinstance(values, (list, tuple)) and len(values) > 0 \
        and all(v is None for v in values)


def _trace_is_legend_stub(trace):
    if not isinstance(trace, dict):
        return False
    xs = trace.get("x")
    ys = trace.get("y")
    zs = trace.get("z")
    return (_plotly_coord_is_all_none(xs)
            and _plotly_coord_is_all_none(ys)
            and (zs is None or _plotly_coord_is_all_none(zs)))


_LENS_TRACE_NAME = "Local neighborhood"


def _lens_overlay_is_2d(fig):
    """True/False if this figure is a cell scatter the lens can attach to.

    None means "not a cell scatter" (placeholder, message, empty selection), in
    which case no overlay should be inserted.
    """
    if not isinstance(fig, dict):
        return None
    data = fig.get("data")
    if not data or not isinstance(data[0], dict):
        return None
    kind = data[0].get("type")
    if kind not in ("scattergl", "scatter3d"):
        return None
    xs = data[0].get("x")
    if xs is None or len(xs) == 0:
        return None
    return kind == "scattergl"


def _add_neighborhood_lens_layers(fig, is_2d):
    """Add an empty click-pinned neighborhood overlay without changing layout.

    The overlay stays PICKABLE (it inherits trace 0's hovertemplate rather than
    setting hoverinfo="skip"). Plotly's GPU pick buffer has no per-trace opt-out:
    a skipped overlay still occludes trace 0, so every highlighted cell became a
    dead zone that could not be clicked to re-centre the lens.

    Kept at index 1 so the browser-side lens can address it as a fixed trace.
    x=[] is NOT an all-None coord list, so _trace_is_legend_stub leaves it alone
    and _strip_shared_umap_chrome keeps it in place while dropping the stubs.
    """
    if not isinstance(fig, dict) or not fig.get("data"):
        return
    # Idempotent: a second call would insert a second overlay at index 1 and
    # demote the first to a dead trace at 2, which the browser-side lens (which
    # addresses the overlay as a fixed index) would then never clear. Keyed on
    # `meta` because _strip_shared_umap_chrome pops `name` off every trace.
    if (len(fig["data"]) > 1 and isinstance(fig["data"][1], dict)
            and fig["data"][1].get("meta") == _LENS_TRACE_NAME):
        return
    base = fig["data"][0]
    marker = dict(base.get("marker", {}))
    overlay_marker = {
        "size": float(marker.get("size", 2.0)) * 1.35,
        "opacity": 1.0,
        "line": {"width": 0},
        "showscale": False,
    }
    for key in ("colorscale", "cmin", "cmax"):
        if key in marker:
            overlay_marker[key] = marker[key]
    overlay = {
        "type": "scattergl" if is_2d else "scatter3d",
        "x": [],
        "y": [],
        "customdata": [],
        "mode": "markers",
        "marker": overlay_marker,
        "showlegend": False,
        "name": _LENS_TRACE_NAME,
        # `meta`, not `name`, is the identity the guard above tests:
        # _strip_shared_umap_chrome does trace.pop("name", None) on every
        # surviving trace, which would silently defeat a name-based guard.
        "meta": _LENS_TRACE_NAME,
    }
    hovertemplate = base.get("hovertemplate")
    if hovertemplate:
        overlay["hovertemplate"] = hovertemplate
        # Continuous colour modes (Gene / Gene Set / scDRS / QC / Co-expression)
        # put the hovered VALUE in trace 0's `text` and read it back with
        # %{text}. Without a text array the overlay's tooltip renders the
        # template with an empty value, so the slot has to exist here and be
        # filled alongside x/y/z by the browser-side lens.
        if base.get("text") is not None:
            overlay["text"] = []
    else:
        overlay["hoverinfo"] = "skip"
    if not is_2d:
        overlay["z"] = []
    fig["data"].insert(1, overlay)


def _plotly_obj_to_dict(obj):
    if isinstance(obj, dict):
        return obj
    to_dict = getattr(obj, "to_dict", None)
    if callable(to_dict):
        return to_dict()
    to_plotly_json = getattr(obj, "to_plotly_json", None)
    if callable(to_plotly_json):
        return to_plotly_json()
    return obj


_UMAP_COLORBAR_MODES = {"Gene", "Gene Set", "QC", "Cluster Purity", "scDRS",
                        "Co-expression"}
_UMAP_3D_AXIS_TITLES = {
    "xaxis": "UMAP 1",
    "yaxis": "UMAP 2",
    "zaxis": "UMAP 3",
}


def _color_mode_uses_gene_b(mode):
    return mode == "Co-expression"


def _active_gene_b_for_color_mode(mode, gene_b):
    if not _color_mode_uses_gene_b(mode):
        return ""
    return (gene_b or "").strip()


def _color_mode_after_gene_a_sync(current_mode, gene_b_valid):
    if current_mode == "Co-expression" and gene_b_valid:
        return "Co-expression"
    if current_mode not in ("Gene", "Co-expression"):
        return "Gene"
    return current_mode


def _scdrs_split_uses_gene_inputs(mode):
    return mode == "Gene"


def _scdrs_split_uses_gene_b(mode, gene_mode):
    return _scdrs_split_uses_gene_inputs(mode) and gene_mode == "Two genes"


def _active_scdrs_split_gene_b(mode, gene_b, gene_mode="One gene"):
    if not _scdrs_split_uses_gene_b(mode, gene_mode):
        return ""
    return (gene_b or "").strip()


def _restore_3d_umap_axis_titles(scene):
    if not isinstance(scene, dict):
        return
    for axis_name, title_text in _UMAP_3D_AXIS_TITLES.items():
        scene.pop(f"{axis_name}_title", None)
        axis = scene.get(axis_name)
        if not isinstance(axis, dict):
            axis = {}
        title = axis.get("title")
        if not isinstance(title, dict):
            title = {}
        title["text"] = title_text
        axis["title"] = title
        scene[axis_name] = axis


def _strip_shared_umap_chrome(fig, *, keep_colorbar=False, reserve_right=False):
    """Disable Plotly-native legends and color guides on a shared UMAP figure.

    reserve_right keeps the right margin at the colorbar width (60) even when the
    bar is hidden. This holds the layout CONSTANT across colour modes so a colour
    change never changes margin.r (0<->60); a margin change forces Plotly to
    relayout the gl3d scene, which reallocates the WebGL buffer and clears the
    canvas for a frame (the 3D-UMAP "rebuild"/jump). The colorbar is shown/hidden
    via marker.showscale (a trace-level restyle), not the margin."""
    fig = _plotly_obj_to_dict(fig)
    if not isinstance(fig, dict):
        return fig
    layout = _plotly_obj_to_dict(fig.get("layout", {}))
    if not isinstance(layout, dict):
        layout = {}
    fig["layout"] = layout
    layout["showlegend"] = False
    layout["legend"] = {"x": 2.0, "y": 2.0}
    margin = layout.get("margin")
    if not isinstance(margin, dict):
        margin = {"l": 0, "t": 0, "b": 0}
        layout["margin"] = margin
    # Pin the right margin INDEPENDENTLY of keep_colorbar. reserve_right holds
    # r=60 in EVERY colour mode (categorical AND continuous), so switching colour
    # /mode never changes margin.r (20/0 <-> 60) and never relayouts the plot area
    # -- the leftward twitch. Previously the pin lived inside the `not
    # keep_colorbar` branch, so continuous modes kept the builder's margin (2D
    # r=20) while categorical got r=60, shifting the plot horizontally. Bar
    # visibility is handled separately via marker.showscale.
    if reserve_right:
        margin["r"] = 60
        margin["pad"] = 0
        margin["autoexpand"] = False
    elif not keep_colorbar:
        margin["r"] = 0
        margin["pad"] = 0
        margin["autoexpand"] = False
    scene = layout.get("scene")
    if isinstance(scene, dict):
        scene["domain"] = {"x": [0, 1], "y": [0, 1]}
        _restore_3d_umap_axis_titles(scene)
        for axis_name in ("xaxis", "yaxis", "zaxis"):
            axis = scene.get(axis_name)
            if isinstance(axis, dict):
                axis["showticklabels"] = False
    for key, value in list(layout.items()):
        if (not keep_colorbar and str(key).startswith("coloraxis")
                and isinstance(value, dict)):
            value["showscale"] = False
            value.pop("colorbar", None)

    stripped = []
    for trace in fig.get("data", []):
        trace = _plotly_obj_to_dict(trace)
        if _trace_is_legend_stub(trace):
            continue
        if isinstance(trace, dict):
            trace["showlegend"] = False
            if "showscale" in trace and not keep_colorbar:
                trace["showscale"] = False
            trace.pop("name", None)
            if not keep_colorbar:
                trace.pop("colorbar", None)
            marker = trace.get("marker")
            if isinstance(marker, dict):
                if not keep_colorbar:
                    marker["showscale"] = False
                    marker.pop("colorbar", None)
        stripped.append(trace)
    fig["data"] = stripped
    return fig


def _rgba(hexc, a):
    hexc = (hexc or "#888888").lstrip("#")
    r, g, bl = int(hexc[0:2], 16), int(hexc[2:4], 16), int(hexc[4:6], 16)
    return f"rgba({r},{g},{bl},{a})"


def _build_scdrs_stratified_plot(group_data, title_text, score_label):
    import plotly.graph_objects as go
    from scipy.stats import mannwhitneyu
    from itertools import combinations

    # Per-cell scDRS z-scores overlap heavily (sd~1), so per-cell violins make
    # every group look identical. The real, testable signal is the GROUP MEAN.
    # This is a horizontal forest plot of mean ± 95% CI, sorted, on an x-axis
    # ZOOMED to the mean±CI envelope — so even small but real shifts separate
    # visibly, and non-overlapping intervals read as a genuine difference.
    rows = []
    for label, gs, n, color in group_data:
        m = float(np.nanmean(gs))
        sd = float(np.nanstd(gs))
        se = sd / np.sqrt(max(n, 1))
        rows.append({"label": label, "m": m, "ci": 1.96 * se, "se": se,
                     "n": int(n), "color": color})
    rows.sort(key=lambda r: r["m"])
    labels_sorted = [r["label"] for r in rows]
    means = [r["m"] for r in rows]
    cis = [r["ci"] for r in rows]

    glob = float(np.nanmean(np.concatenate([g[1] for g in group_data])))
    n_groups = len(rows)
    # generous per-row height so 20+ subtypes never crowd; no inline value
    # labels (those were the source of the overlap) — exact values live in
    # hover and the stats table below.
    fig_height = min(1040, max(340, 110 + 40 * n_groups))
    fig = go.Figure()

    # zebra row bands carry the eye from each marker across to its y label
    for i in range(n_groups):
        if i % 2 == 0:
            fig.add_shape(type="rect", xref="paper", yref="y",
                          x0=0, x1=1, y0=i - 0.5, y1=i + 0.5,
                          fillcolor="rgba(148,163,184,0.07)",
                          line_width=0, layer="below")
    # overall-mean reference (labelled at the BOTTOM of the line so it never
    # collides with the caption running along the top of the figure)
    fig.add_vline(x=glob, line=dict(color="rgba(100,116,139,0.55)", width=1,
                                    dash="dot"), layer="below")
    fig.add_annotation(x=glob, y=0, xref="x", yref="paper",
                       text="overall mean", showarrow=False,
                       xanchor="center", yanchor="bottom", yshift=3,
                       font=dict(size=9, color="#94a3b8"),
                       bgcolor="rgba(255,255,255,0.7)")
    # faint spine connecting the sorted means so the gradient reads
    fig.add_trace(go.Scatter(
        x=means, y=labels_sorted, mode="lines",
        line=dict(color="rgba(148,163,184,0.40)", width=1),
        hoverinfo="skip", showlegend=False))
    # per-group mean ± 95% CI: lighter whisker, solid marker on top
    for r in rows:
        zmean = r["m"] / r["se"] if r["se"] > 0 else 0.0
        fig.add_trace(go.Scatter(
            x=[r["m"]], y=[r["label"]], mode="markers",
            marker=dict(size=12, color=r["color"],
                        line=dict(width=1.4, color="white")),
            error_x=dict(type="data", array=[r["ci"]], visible=True,
                         thickness=2, width=5, color=_rgba(r["color"], 0.5)),
            showlegend=False,
            hovertemplate=(f"<b>{r['label']}</b><br>mean = {r['m']:+.4f}"
                           f"<br>95% CI ± {r['ci']:.4f}"
                           f"<br>mean/SE = {zmean:+.1f}"
                           f"<br>n = {r['n']:,}<extra></extra>")))

    lo = min(r["m"] - r["ci"] for r in rows)
    hi = max(r["m"] + r["ci"] for r in rows)
    pad = (hi - lo) * 0.14 or 0.05
    fig.update_xaxes(title_text=f"group mean {score_label}  (± 95% CI)",
                     range=[lo - pad, hi + pad], zeroline=False,
                     gridcolor="#eef0f3", ticks="outside",
                     tickcolor="#cbd5e1", tickfont=dict(size=10))
    fig.update_yaxes(categoryorder="array", categoryarray=labels_sorted,
                     tickfont=dict(size=10), automargin=True,
                     showgrid=False, ticks="")
    fig.update_layout(
        title=dict(text=title_text, font=dict(size=13)), showlegend=False,
        height=fig_height, paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=30, t=52, b=50))

    stat_rows = []
    for ga, gb in combinations(group_data, 2):
        (la, sa, na, _), (lb, sb, nb, _) = ga, gb
        if na < 1 or nb < 1:
            continue
        try:
            _U, pv = mannwhitneyu(sa, sb, alternative="two-sided")
        except ValueError:
            continue
        dmean = float(np.nanmean(sa) - np.nanmean(sb))
        pooled = float(np.sqrt((np.nanvar(sa) + np.nanvar(sb)) / 2))
        d = dmean / pooled if pooled > 0 else 0.0
        stat_rows.append({
            "Comparison": f"{la} vs {lb}", "n1": na, "n2": nb,
            "mean1": round(float(np.nanmean(sa)), 3),
            "mean2": round(float(np.nanmean(sb)), 3),
            "diff": round(dmean, 3), "Cohen's d": round(d, 3),
            "p (MWU)": f"{pv:.1e}", "_p": pv,
            "": "***" if pv < 1e-3 else "**" if pv < 1e-2 else "*" if pv < 0.05 else "",
        })
    if len(stat_rows) > 12:
        stat_rows = sorted(stat_rows, key=lambda r: r["_p"])[:12]
    for r in stat_rows:
        r.pop("_p", None)

    return fig, stat_rows, fig_height


def _coords_with_hidden_points(coords, hidden_mask):
    """Keep UMAP data length stable while hiding selected labels."""
    if hidden_mask is None:
        return coords
    hidden_mask = np.asarray(hidden_mask, dtype=bool)
    if hidden_mask.size == 0 or not np.any(hidden_mask):
        return coords
    out = np.array(coords, copy=True)
    out[hidden_mask, :] = np.nan
    return out


def _updated_2d_axis_ranges(relayout_data, previous=None):
    """Merge Plotly 2D zoom/pan relayout fields into a saved axis view."""
    relayout_data = relayout_data or {}
    view = dict(previous or {})
    for axis_name in ("xaxis", "yaxis"):
        if relayout_data.get(f"{axis_name}.autorange") is True:
            view.pop(axis_name, None)
        axis_range = relayout_data.get(f"{axis_name}.range")
        if axis_range is None:
            lo = relayout_data.get(f"{axis_name}.range[0]")
            hi = relayout_data.get(f"{axis_name}.range[1]")
            if lo is not None and hi is not None:
                axis_range = [lo, hi]
        try:
            values = [float(axis_range[0]), float(axis_range[1])]
        except (TypeError, ValueError, IndexError):
            continue
        if np.all(np.isfinite(values)) and values[0] != values[1]:
            view[axis_name] = values
    return view


def _apply_2d_axis_ranges(layout, view):
    """Bake a saved 2D zoom/pan into a replacement Plotly figure."""
    for axis_name in ("xaxis", "yaxis"):
        axis_range = (view or {}).get(axis_name)
        if axis_range is None:
            continue
        axis = dict(layout.get(axis_name, {}))
        axis["range"] = [float(axis_range[0]), float(axis_range[1])]
        axis["autorange"] = False
        layout[axis_name] = axis


def _hidden_subtype_revision(hidden_labels):
    labels = sorted(str(lbl) for lbl in (hidden_labels or ()))
    return "|".join(labels) if labels else "none"


def create_callbacks(data, widgets, get_gene_expression, get_alra_expression,
                     cfg=None):
    """Wire up all reactive callbacks. Returns dict of panes/containers."""

    w = widgets  # shorthand
    from .v3_tabs import (_load_merfish, render_merfish_pooled_view,
                          render_merfish_single_slice, shared_store)
    _shared_store = shared_store()

    # The human atlas pairs the UMAP with the AHBA MIDBRAIN MAP (not MERFISH). In
    # its Shared mode that map carries its own scale, NOT the UMAP's gene scale --
    # so (unlike DopaBase MERFISH) the UMAP's legend + gene colorbar must be
    # rendered here, in the right rail, rather than deferred to the spatial pane.
    _has_brain = False
    if cfg is not None and getattr(cfg, "h5ad_path", None):
        try:
            from pathlib import Path as _Path
            _has_brain = (_Path(cfg.h5ad_path).parent
                          / "ahba_midbrain_expr.npz").exists()
        except Exception:
            _has_brain = False

    # Pin the originating session's Bokeh document once, at wire-up time (on
    # the session thread). Debounce timers fire on a worker thread where
    # pn.state.curdoc is None, so we schedule updates back onto this doc's
    # event loop via add_next_tick_callback instead of mutating models
    # off-thread.
    _doc = pn.state.curdoc

    # Canonical lognorm matches scanpy ``normalize_total(target_sum=1e4) +
    # log1p`` and Seurat ``LogNormalize(scale.factor=10000)``. Identical
    # formula in both tools, and the same one the DE/GSEA path uses now —
    # so the "Normalized" gene-expression toggle and the GSEA enrichment
    # tables are guaranteed to be on the same normalization.
    _cell_totals = data.get("cell_totals")

    def _lognorm(expr_raw):
        if _cell_totals is None:
            return np.log1p(expr_raw)
        return np.log1p(expr_raw / _cell_totals * 1e4)

    def _configured_lognorm_expr(gene_name):
        X = data.get("X_lognorm_csc")
        if X is None:
            return None
        idx = data["gene_names_lower"].get((gene_name or "").lower())
        if idx is None:
            return None
        col = X[:, idx]
        if scipy.sparse.issparse(col):
            return np.asarray(col.todense()).flatten().astype(np.float32)
        return np.asarray(col).flatten().astype(np.float32)

    # -----------------------------------------------------------------------
    # Filter mask
    # -----------------------------------------------------------------------
    def _active_dataset_mode():
        """Selected human-DA dataset mode dict, or None (integrated / feature off)."""
        ds = data.get("dataset_switch")
        if not ds:
            return None
        label = w["dataset_mode"].value
        return next((m for m in ds["modes"] if m["label"] == label), None)

    def _active_method():
        """Selected integration-method embeddings (integrated view), or None."""
        ms = data.get("method_switch")
        if not ms:
            return None
        label = w["method_mode"].value
        return next((m for m in ms["methods"] if m["label"] == label), None)

    def _embedding_rev():
        """uirevision suffix identifying the active dataset + integration method.
        Without it, switching Kamath<->Siletti or the embedding method keeps the
        same uirevision, so Plotly preserves the OLD camera/zoom and frames the
        new (differently-scaled) embedding wrong until a manual re-fit. Safe when
        the switch features are off (helpers short-circuit to None)."""
        dm, mm = _active_dataset_mode(), _active_method()
        return f"_{dm['label'] if dm else ''}_{mm['label'] if mm else ''}"

    # color_ui: the active categorical color column (overrides the Cluster path
    # and the legend) for the human-DA color-mode dropdown. None when off or when
    # a built-in mode (Gene/Co-expression/...) is selected.
    _cu_active_col = [None]
    # The last categorical grouping column the user coloured by. Persists across a
    # switch to a CONTINUOUS colour mode (Gene/Co-expression/QC/scDRS-per-cell) so
    # the legend keeps listing+toggling THAT grouping instead of snapping back to
    # the subtype source -- i.e. the legend always tracks the active grouping.
    _active_grouping_col = [None]
    # Last camera-preset value applied. The preset camera is baked into the figure
    # ONLY when the user changes the preset (or hits Reset View, which sets
    # camera_view._force_cam); otherwise camera=None so uirevision preserves the
    # user's interactive zoom/rotation across recolor / regroup / toggle.
    _last_cam_view = [None]
    _CU_FAMILY_COLS = ("orig_subtype", "hmoe_subtype",
                       "consensus_subtype", "tier1_named", "family")

    def _resolve_color_ui_col():
        cu = data.get("color_ui")
        if not cu:
            return None
        mode = w["color_mode"].value
        spec = next((m for m in cu.get("modes", []) if m["label"] == mode), None)
        if spec is None:
            return None
        if "sources" in spec:
            sl = w["subtype_source"].value
            col = next((s["col"] for s in spec["sources"] if s["label"] == sl),
                       spec["sources"][0]["col"])
        else:
            col = spec.get("col")
        return col if col in data["obs"].columns else None

    def _cu_subtype_col():
        """The active subtype column from color_ui's Subtype mode, resolved by the
        Ground-truth/HMoE source toggle. Used so CONTINUOUS colour modes (Gene/
        scDRS/Co-expression) still show + toggle the SUBTYPE legend (HMoE/ground
        truth), instead of the generic cluster_grouping which defaults to Family.
        None when there is no color_ui subtype mode (e.g. DopaBase)."""
        cu = data.get("color_ui")
        if not cu:
            return None
        spec = next((m for m in cu.get("modes", []) if "sources" in m), None)
        if spec is None:
            return None
        sl = w["subtype_source"].value
        col = next((s["col"] for s in spec["sources"] if s["label"] == sl),
                   spec["sources"][0]["col"])
        return col if col in data["obs"].columns else None

    def get_filter_mask():
        """Compute filter mask using pre-computed per-value boolean arrays.

        O(k) boolean OR ops instead of O(n) pandas .isin() hash lookups.
        """
        mask = np.ones(data["n_cells"], dtype=bool)
        _dm = _active_dataset_mode()
        if _dm is not None and _dm.get("value") is not None:
            _sm = data["dataset_switch"]["masks"].get(str(_dm["value"]))
            if _sm is not None:
                mask &= _sm
        selected_subtypes = w["subtype_filter"].value
        if selected_subtypes:
            st_mask = np.zeros(data["n_cells"], dtype=bool)
            for st in selected_subtypes:
                m = data["subtype_masks"].get(str(st))
                if m is not None:
                    st_mask |= m
            mask &= st_mask
        selected_samples = w["sample_filter"].value
        if selected_samples:
            s_mask = np.zeros(data["n_cells"], dtype=bool)
            for s in selected_samples:
                m = data["sample_masks"].get(str(s))
                if m is not None:
                    s_mask |= m
            mask &= s_mask
        selected_groups = w["group_filter"].value
        if selected_groups:
            g_mask = np.zeros(data["n_cells"], dtype=bool)
            for g in selected_groups:
                m = data["group_masks"].get(str(g))
                if m is not None:
                    g_mask |= m
            mask &= g_mask
        return mask

    # Fixed RNG for deterministic downsampling (no visual jitter between updates)
    _ds_rng = np.random.default_rng(SEED)
    # Cache: (mask_hash, target) -> downsampled mask
    _ds_cache = {}

    def _maybe_downsample(mask):
        """Optionally downsample to 15K cells, stratified by subtype.

        Uses a fixed seed so the same filter → same subset (no jitter).
        Caches results so repeated calls with the same mask are free.
        """
        if not w["downsample_toggle"].value:
            return mask
        n = mask.sum()
        if n <= 15000:
            return mask
        # Cache key: hash of the boolean mask
        key = hash(mask.tobytes())
        if key in _ds_cache:
            return _ds_cache[key]
        rng = np.random.default_rng(SEED)  # deterministic per filter combo
        indices = np.where(mask)[0]
        subtypes = _all_subtype_vals[indices]
        unique_st = np.unique(subtypes)
        sampled = []
        per_st = max(1, 15000 // len(unique_st))
        for st in unique_st:
            st_idx = indices[subtypes == st]
            k = min(len(st_idx), per_st)
            sampled.append(rng.choice(st_idx, k, replace=False))
        sampled = np.concatenate(sampled)
        if len(sampled) < 15000:
            remaining = np.setdiff1d(indices, sampled)
            extra = min(15000 - len(sampled), len(remaining))
            if extra > 0:
                sampled = np.concatenate([sampled, rng.choice(remaining, extra, replace=False)])
        new_mask = np.zeros(data["n_cells"], dtype=bool)
        new_mask[sampled] = True
        # Keep cache bounded (max 16 entries)
        if len(_ds_cache) >= 16:
            _ds_cache.pop(next(iter(_ds_cache)))
        _ds_cache[key] = new_mask
        return new_mask

    # -----------------------------------------------------------------------
    # Build customdata for rich hover tooltips (COMPACT INTEGER ENCODING)
    # -----------------------------------------------------------------------
    # Pre-compute full arrays once (avoids repeated pandas .get on each callback)
    # Use best available subtype column: "subtype" (ground-truth for LRRK2 + pred for others)
    # then "pred_subtype" (per-cell MoE), then "predicted_cluster_name" (Leiden→modal mapping)
    _gaertner_col = ("elife_cluster_name" if "elife_cluster_name" in data["obs"].columns
                     else "predicted_cluster_name")
    _best_subtype_col = ("subtype" if "subtype" in data["obs"].columns
                         else "pred_subtype" if "pred_subtype" in data["obs"].columns
                         else _gaertner_col)
    _family_col = "pred_family" if "pred_family" in data["obs"].columns else "true_family"
    _all_subtype_vals = np.asarray(data["obs"][_best_subtype_col].values, dtype=str) if _best_subtype_col in data["obs"].columns else np.full(data["n_cells"], "?")
    _all_family_vals = np.asarray(data["obs"][_family_col].values, dtype=str) if _family_col in data["obs"].columns else np.full(data["n_cells"], "?")

    # String arrays still needed by correlation/violin/composition callbacks
    _yaghmaeian_hover_vals = np.asarray(
        data["obs"]["predicted_NBH"].values if "predicted_NBH" in data["obs"].columns
        else np.full(data["n_cells"], "?"), dtype=str
    )
    _old_col = "elife_cluster_name" if "elife_cluster_name" in data["obs"].columns else "predicted_cluster_name"
    _old_hover_vals = np.asarray(
        data["obs"][_old_col].values if _old_col in data["obs"].columns
        else np.full(data["n_cells"], "?"), dtype=str
    )
    _leiden_col = next(
        (c for c in ("km29", "leiden_cluster", "predicted_clusters") if c in data["obs"].columns),
        None,
    )
    _leiden_hover_vals = np.asarray(
        data["obs"][_leiden_col].values if _leiden_col is not None
        else np.full(data["n_cells"], "?"), dtype=str
    )
    # Show Consensus (km29) clusters by their Cluster-Dendrogram display names
    # (e.g. "Sox6:March3 (K-1)") everywhere this label surfaces to the user:
    # UMAP hover (customdata col 0) + Violin / Correlation / Composition /
    # Cross-Tab / scDRS via _resolve_grouping_vals. The raw id stays the legend
    # toggle/hide key (data["cluster_cv"]), which is a separate array; the (K-N)
    # suffix keeps every display name unique so grouping/aggregation is exact.
    _cluster_disp_map = data.get("cluster_display") or {}
    if _cluster_disp_map:
        _leiden_hover_vals = np.asarray(
            [_cluster_disp_map.get(v, v) for v in _leiden_hover_vals],
            dtype=str)

    # ---------------------------------------------------------------------
    # Generic-mode grouping resolver. Maps the sidebar's `cluster_grouping`
    # display value back to the obs column via cfg.cluster_groupings and
    # returns the masked string array — used by Violin / Correlation /
    # Composition / Label Cross-Tab tabs so they all show data for whatever
    # the user picked at launch (not the DopaBase canon).
    # ---------------------------------------------------------------------
    def _resolve_grouping_vals(grouping_display, mask):
        if cfg is not None and cfg.cluster_groupings:
            for g in cfg.cluster_groupings:
                if g.display_name == grouping_display \
                        and g.obs_column in data["obs"].columns:
                    return np.asarray(
                        data["obs"][g.obs_column].values, dtype=str)[mask]
        # Fallback: DopaBase hardcoded paths.
        gd = grouping_display or ""
        if "yagh" in gd.lower():
            return _yaghmaeian_hover_vals[mask]
        if "k-mean" in gd.lower() or "kmean" in gd.lower() \
                or gd == "Leiden Clusters":
            return _leiden_hover_vals[mask]
        if "gaert" in gd.lower():
            return _old_hover_vals[mask]
        return _all_subtype_vals[mask]

    def _resolve_grouping_palette(grouping_display):
        """Pick the right colour map for a grouping (so legend entries +
        bar colours match what the UMAP / Spatial show). Generic mode
        looks up data['palette_by_col'][obs_column] (built per-grouping
        by data.py with the SAME palette as the UMAP); else falls back
        to cluster_cats / NBH_COLORS / SUBTYPE_COLORS."""
        if cfg is not None and cfg.cluster_groupings:
            pbc = data.get("palette_by_col") or {}
            for g in cfg.cluster_groupings:
                if g.display_name == grouping_display and g.obs_column in pbc:
                    return pbc[g.obs_column]
            return data.get("cluster_cats", {}) or {}
        gd = grouping_display or ""
        if "yagh" in gd.lower():
            return NBH_COLORS
        if "k-mean" in gd.lower() or "kmean" in gd.lower() \
                or gd == "Leiden Clusters":
            # Re-key by display name so colours match the Consensus labels now
            # emitted by _resolve_grouping_vals (which are the K-N display names).
            cats = data.get("cluster_cats", {}) or {}
            disp = data.get("cluster_display") or {}
            if disp:
                return {disp.get(k, k): v for k, v in cats.items()}
            return cats
        return SUBTYPE_COLORS

    # Map a grouping VALUE (as carried by the scDRS/cross-tab controls) to a human
    # title. Generic mode: the value IS the cfg display_name, so it titles itself.
    # DopaBase keeps the credited names for its terse trio.
    _SCDRS_GROUP_LABELS_DOPABASE = {
        "Gaertner": "Gaertner and Oram subtypes",
        "Yaghmaeian": "Yaghmaeian neighborhoods",
        "K-means": "Consensus clusters",
    }

    # The set of grouping values that resolve to an obs column (i.e. NOT the
    # "Gene"/"Family" pseudo-modes). Generic: cfg display_names; else the trio.
    if cfg is not None and cfg.cluster_groupings:
        _grouping_values = {g.display_name for g in cfg.cluster_groupings}
    else:
        _grouping_values = set(_SCDRS_GROUP_LABELS_DOPABASE)

    def _scdrs_group_label(value):
        return _SCDRS_GROUP_LABELS_DOPABASE.get(value, value)

    def _is_grouping_value(value):
        return value in _grouping_values

    def _canonical_scdrs_grouping(value):
        # Generic mode: the value is already a cfg display_name -> identity.
        if cfg is not None and cfg.cluster_groupings:
            return value
        val = value or "Gaertner"
        if val == "Gaertner and Oram":
            return "Gaertner"
        if val == "Subtype":
            return "Gaertner"
        if val == "Cluster":
            return "K-means"
        return val

    # Customdata: raw label strings decoded by Plotly hovertemplate (no JS).
    # Generic datasets drive the hover from uns["hover_fields"] (label/obs-column
    # pairs, optionally integrated-only); DopaBase keeps its hardcoded trio.
    _HOVER_LABELS_DOPABASE = (
        "<b>Cluster:</b> %{customdata[0]}<br>"
        "<b>Gaertner and Oram:</b> %{customdata[1]}<br>"
        "<b>Yaghmaeian:</b> %{customdata[2]}"
    )

    def _hover_active_fields():
        """[(label, vals)] for hover, honoring integrated_only + dataset mode."""
        hf = data.get("hover_fields")
        if not hf:
            return None
        _dm = _active_dataset_mode()
        integrated = (_dm is None or _dm.get("value") is None)
        return [(lbl, vals) for (lbl, vals, intonly) in hf
                if integrated or not intonly]

    _cd_cache = {}

    def _build_customdata(mask):
        # Cache by (mask, dataset-mode). The hover customdata depends only on which
        # cells are shown and the integrated/dataset hover-field set -- NOT on the
        # colour mode -- so returning the SAME ndarray across recolors lets Panel's
        # identity diff skip re-sending these compact string arrays (the dominant
        # recolor payload). Bounded to 16 entries, mirroring _ds_cache.
        _dm = _active_dataset_mode()
        key = (hash(mask.tobytes()), None if _dm is None else _dm.get("value"))
        hit = _cd_cache.get(key)
        if hit is not None:
            return hit
        flds = _hover_active_fields()
        if flds is None:
            hover_columns = [
                _leiden_hover_vals[mask], _old_hover_vals[mask],
                _yaghmaeian_hover_vals[mask]]
        else:
            hover_columns = [v[mask] for (_, v) in flds]
        hmoe = (
            data["obs"]["hmoe_subtype"].astype(str).to_numpy()[mask]
            if "hmoe_subtype" in data["obs"].columns
            else np.full(int(np.sum(mask)), "Unassigned", dtype=object)
        )
        # The last customdata column is reserved for the browser-local pinned
        # neighborhood summary. Hover templates keep using the preceding fields.
        cd = np.column_stack([*hover_columns, hmoe])
        if len(_cd_cache) >= 16:
            _cd_cache.pop(next(iter(_cd_cache)))
        _cd_cache[key] = cd
        return cd

    def _hover_labels_str():
        flds = _hover_active_fields()
        if flds is None:
            return _HOVER_LABELS_DOPABASE
        return "<br>".join(
            f"<b>{lbl}:</b> %{{customdata[{i}]}}"
            for i, (lbl, _) in enumerate(flds)
        )

    def _hover_base_str():
        return _hover_labels_str() + "<extra></extra>"
    # -----------------------------------------------------------------------
    # Persistent Plotly pane — avoids DOM reconstruction on every update.
    # Panel updates via Plotly.react() (efficient diff) instead of
    # Plotly.newPlot() (full WebGL context rebuild for 58K points).
    # -----------------------------------------------------------------------
    # Placeholder figure shown before the first real render lands. Pure
    # transparent canvas + centered "Loading…" — avoids the default Plotly
    # empty plot with auto-axes [-1, 6] that would otherwise flash on
    # cold load.
    _PLACEHOLDER_FIG = dict(
        data=[],
        layout=dict(
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=0, r=0, t=0, b=0),
            annotations=[dict(
                text="Loading…",
                x=0.5, y=0.5, xref="paper", yref="paper",
                showarrow=False,
                font=dict(size=13, color="#94a3b8",
                          family="Inter, -apple-system, sans-serif"),
            )],
        ),
    )

    _plot_pane = pn.pane.Plotly(
        _PLACEHOLDER_FIG, sizing_mode="stretch_width",
        height=ATLAS_PLOT_HEIGHT, config=PLOTLY_CONFIG,
        # Panel pins the inner plotly div to `width: calc(100% - 20px)`, i.e. 20px
        # narrower than its wrapper. On every newPlot, Plotly's autosize first
        # measures the full wrapper width, draws the scene there, then snaps back
        # into the 20px-narrower box — a one-frame rightward flick visible on any
        # figure swap (recolour / regroup / 2D<->3D). Forcing the div to fill its
        # wrapper removes the gap, so there is nothing to overshoot into.
        stylesheets=[".js-plotly-plot, .plot-container { width: 100% !important; }"],
        css_classes=["tour-umap"],             # guided-tour hook (exploreseq/tour.py)
    )
    # ------------------------------------------------------------------
    # Click-pinned "nearest 50 cells" lens. The neighbour search and the
    # highlight both happen in the browser -- nothing round-trips through a
    # Python callback -- though Panel does mirror each Plotly.restyle back into
    # its (unwatched) restyle_data property.
    #
    # WHY THIS IS NOT DRIVEN BY plotly_click: plotly's gl3d renderer has no
    # click gesture at all. Its scene render loop ends with
    #
    #     pick.distance < 5 && (pick.buttons || touch)
    #         ? gd.emit("plotly_click") : gd.emit("plotly_hover")
    #
    # i.e. "plotly_click" means "a mouse button is HELD DOWN near a point". It
    # therefore fires on mousedown, before any movement, and then again on every
    # rendered frame for as long as the button is held. Acting on it pinned the
    # lens at the START of an orbit drag, and because each Plotly.restyle
    # re-renders the scene -- which re-emits the pseudo-click -- it fed back on
    # itself until mouseup. That was the freeze, not a slow computation.
    #
    # So plotly's events are used ONLY to record which cell is under the cursor.
    # The lens is driven by a real pointerdown -> pointerup gesture on the graph,
    # where "was this a drag?" is knowable because the movement has happened.
    # ------------------------------------------------------------------
    _plot_pane.jscallback(
        _render_count="""
            const K = 50;
            let attempts = 0;
            const install = () => {
              const view = Bokeh.index.find_one_by_id(source.id);
              const graph = view && view.container;
              if (!graph || typeof graph.on !== "function" ||
                  !graph._fullLayout || !graph.data || graph.data.length < 2) {
                attempts += 1;
                if (attempts < 40) setTimeout(install, 50);
                return;
              }
              const registry = window.__dopabaseLens || (window.__dopabaseLens = {
                graphs: new Set(), installed: false});
              if (graph.__dopabaseLens) {
                // Panel bumps _render_count after every figure change, and by the
                // time we get here Plotly.react has re-applied the Python-side
                // figure: overlay empty, trace 0 back at its base opacity. So drop
                // the pin STATE without restyling. (The previous version called a
                // real clear() here, which meant every recolour paid two full
                // 22.8k-point gl3d recalcs for nothing.)
                graph.__dopabaseLens.reset();
                graph.__dopabaseLens.rebind();
                registry.graphs.add(graph);
                return;
              }
              view.el.style.position = "relative";

              // The popup is positioned inside the plot container, but it should
              // read as flush-left with the cell-count pill in the stage header
              // ABOVE the plot. The container is inset from that pill (measured
              // 384 vs 376), so a plain left:10px landed 18px inboard and the
              // two boxes looked misaligned. Measure the pill on each open
              // rather than baking in an offset a layout change would break.
              const alignPopupLeft = (el) => {
                try {
                  // Measure against the popup's REAL offset parent. `left` is
                  // resolved against the nearest positioned ancestor, which is
                  // view.el (set position:relative above) -- not the element
                  // the popup is appended to. Measuring the wrong one silently
                  // fell back to the default and moved nothing.
                  const parent = el.offsetParent;
                  if (!parent) return;
                  const host = parent.getBoundingClientRect();
                  let best = null;
                  const visit = (root) => {
                    root.querySelectorAll("*").forEach((node) => {
                      // Plain string test, not a regex: this JS lives in a
                      // non-raw python string, where a regex character class
                      // escape would itself be an invalid escape sequence.
                      const text = (node.textContent || "").trim();
                      if (node.children.length === 0
                          && text.endsWith("cells") && text.includes("/")) {
                        const box = node.getBoundingClientRect();
                        // Above the plot, so the popup's own "N cells" span
                        // can never match itself.
                        if (box.width && box.bottom <= host.top
                            && (best === null || box.left < best)) {
                          best = box.left;
                        }
                      }
                      if (node.shadowRoot) visit(node.shadowRoot);
                    });
                  };
                  visit(document);
                  if (best !== null) {
                    el.style.left = Math.round(best - host.left) + "px";
                  }
                } catch (_error) {
                  /* keep the default left from cssText */
                }
              };

              let pinned = null;       // trace-0 index the lens is pinned to
              let dimmed = false;      // is trace 0 currently dimmed?
              let baseOpacity = null;  // trace 0 opacity before dimming
              let popup = null;
              let overlayIdx = null;   // overlay position -> trace-0 index
              let candidate = null;    // trace-0 index under the cursor
              let busy = false;
              // Gesture state: a click is OUR pointerdown on the graph followed by
              // a pointerup on the graph with no drag in between.
              let downAt = 0, downX = 0, downY = 0, moved = false;
              let activeId = null;               // pointerId of the live gesture
              let suppressNextDocClick = false;  // set when a drag ended off-plot
              let downOnModebar = false;         // press landed on the modebar

              const escapeHtml = (value) => String(value)
                .replaceAll("&", "&amp;")
                .replaceAll("<", "&lt;")
                .replaceAll(">", "&gt;")
                .replaceAll('"', "&quot;");

              const removePopup = () => {
                if (popup) { popup.remove(); popup = null; }
              };

              const emptyOverlayUpdate = () => {
                const overlay = graph.data && graph.data[1];
                if (!overlay) return null;
                const empty = {"x": [[]], "y": [[]], "customdata": [[]]};
                if (overlay.type === "scatter3d") empty.z = [[]];
                if (overlay.text !== undefined) empty.text = [[]];
                return empty;
              };

              // EVERY restyle goes through here. gl3d re-applies
              // _fullLayout.scene.camera on every replot (Scene.plot ->
              // setViewport -> camera.lookAt), and every scatter3d attribute is
              // editType:"calc" -- so a restyle replots the scene and snaps the
              // camera back to whatever the layout still holds, which is the
              // preset baked by _resolve_3d_camera, not wherever the user has
              // since orbited to. Committing the live camera into the layout
              // first (plotly's own end-of-orbit path) makes that re-apply a
              // no-op. saveLayout self-guards on isCameraChanged, so this is
              // free when the camera has not moved, and a 2D figure has no
              // scene at all.
              const restyle = (update, traces) => {
                const scene = graph._fullLayout && graph._fullLayout.scene;
                const impl = scene && scene._scene;
                if (impl) {
                  try {
                    if (typeof impl.saveLayout === "function" && graph.layout) {
                      impl.saveLayout(graph.layout);
                    } else if (typeof impl.getCamera === "function") {
                      const cam = impl.getCamera();
                      if (cam && cam.eye) scene.camera = cam;
                    }
                  } catch (err) { /* scene not ready; fall through */ }
                }
                window.Plotly.restyle(graph, update, traces);
              };

              // Reset after a figure replacement. Plotly.react has normally
              // already restored the overlay and trace 0's opacity from the
              // Python-side figure, so this costs no restyle. But Panel's
              // _get_trace does a SHALLOW clone, i.e. gd.data[0].marker can BE
              // the Bokeh model's marker object -- our dim can survive into the
              // next react and would then be stuck at 12% forever. So verify
              // and heal, rather than assume.
              const reset = () => {
                removePopup();
                if (dimmed && baseOpacity !== null) {
                  const live = graph.data && graph.data[0] && graph.data[0].marker;
                  if (live && Number(live.opacity) === 0.12) {
                    restyle({"marker.opacity": baseOpacity}, [0]);
                  }
                }
                pinned = null; dimmed = false; baseOpacity = null;
                overlayIdx = null; candidate = null; busy = false;
              };

              // Undo the live restyles. Costs ZERO restyles when nothing is
              // pinned, so dismissing on a stray click is free.
              const clear = () => {
                removePopup();
                overlayIdx = null;
                if (pinned === null) return;
                pinned = null;
                const empty = emptyOverlayUpdate();
                if (empty) {
                  restyle(empty, [1]);
                }
                if (dimmed) {
                  restyle(
                    {"marker.opacity": baseOpacity === null
                      ? 0.7 : baseOpacity}, [0]);
                  dimmed = false; baseOpacity = null;
                }
              };

              const show = (pointNumber) => {
                if (busy || pointNumber === pinned) return;
                const trace = graph.data && graph.data[0];
                const overlay = graph.data && graph.data[1];
                if (!trace || !overlay || !trace.x) return;
                const n = trace.x.length;
                if (!(pointNumber >= 0 && pointNumber < n)) return;
                const zsrc = trace.z || null;
                const x0 = Number(trace.x[pointNumber]);
                const y0 = Number(trace.y[pointNumber]);
                const z0 = zsrc ? Number(zsrc[pointNumber]) : 0;
                if (!Number.isFinite(x0) || !Number.isFinite(y0) ||
                    !Number.isFinite(z0)) return;

                // Bounded top-K selection in a single pass. The old version
                // allocated n two-element arrays and full-sorted them on the UI
                // thread for every click; at 22.8k cells that is pure GC churn.
                const bestD = new Float64Array(K).fill(Infinity);
                const bestI = new Int32Array(K).fill(-1);
                let filled = 0;
                let worst = Infinity;
                for (let i = 0; i < n; i += 1) {
                  const x = Number(trace.x[i]);
                  const y = Number(trace.y[i]);
                  const z = zsrc ? Number(zsrc[i]) : 0;
                  if (!Number.isFinite(x) || !Number.isFinite(y) ||
                      !Number.isFinite(z)) continue;
                  const dx = x - x0, dy = y - y0, dz = z - z0;
                  const d = dx * dx + dy * dy + dz * dz;
                  if (filled === K && d >= worst) continue;
                  let j = filled < K ? filled : K - 1;
                  while (j > 0 && bestD[j - 1] > d) {
                    bestD[j] = bestD[j - 1]; bestI[j] = bestI[j - 1]; j -= 1;
                  }
                  bestD[j] = d; bestI[j] = i;
                  if (filled < K) filled += 1;
                  worst = bestD[filled - 1];
                }
                if (!filled) return;
                const indices = [];
                for (let j = 0; j < filled; j += 1) indices.push(bestI[j]);

                const marker = trace.marker || {};
                const rawSize = Array.isArray(marker.size)
                  ? Number(marker.size[pointNumber])
                  : Number(marker.size || 2);
                const selectedMarker = {
                  size: Math.max(rawSize * 2.4, rawSize + 2.5),
                  opacity: 1,
                  line: {width: 0.7, color: "rgba(15,23,42,.58)"},
                  showscale: false,
                };
                const colors = marker.color;
                if (colors != null && typeof colors !== "string" &&
                    typeof colors.length === "number" &&
                    colors.length === n) {
                  selectedMarker.color = indices.map((i) => colors[i]);
                } else if (colors != null) {
                  selectedMarker.color = colors;
                }
                for (const key of ["colorscale", "cmin", "cmax"]) {
                  if (marker[key] !== undefined) selectedMarker[key] = marker[key];
                }
                const cd = trace.customdata || null;
                const update = {
                  x: [indices.map((i) => trace.x[i])],
                  y: [indices.map((i) => trace.y[i])],
                  customdata: [cd ? indices.map((i) => cd[i]) : []],
                  marker: [selectedMarker],
                };
                if (zsrc) update.z = [indices.map((i) => zsrc[i])];
                // Continuous colour modes read the hovered VALUE out of `text`
                // via %{text}. Without this slice the overlay would inherit the
                // template but render it against an empty text array.
                const txt = trace.text;
                if (txt && typeof txt.length === "number" && txt.length === n) {
                  update.text = [indices.map((i) => txt[i])];
                }

                // The LAST customdata column is the HMoE subtype (see
                // _build_customdata); the hover template only reads the ones
                // before it.
                const labels = indices.map((i) => {
                  const row = cd && cd[i];
                  return row && row.length
                    ? String(row[row.length - 1]) : "Unassigned";
                });
                const counts = new Map();
                labels.forEach((label) => counts.set(
                  label, (counts.get(label) || 0) + 1));
                const ranked = Array.from(counts.entries())
                  .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]));
                const top = ranked.slice(0, 3);
                const other = ranked.slice(3).reduce(
                  (sum, item) => sum + item[1], 0);
                if (other) top.push(["Other", other]);
                const selectedColors = selectedMarker.color;
                const firstColor = new Map();
                indices.forEach((index, j) => {
                  const label = labels[j];
                  const color = Array.isArray(selectedColors)
                    ? selectedColors[j] : selectedColors;
                  if (!firstColor.has(label) && typeof color === "string") {
                    firstColor.set(label, color);
                  }
                });

                // Every scatter3d attribute is editType:"calc", so ONE restyle
                // re-runs doCalcdata over all 22.8k points. Dim trace 0 only on
                // the first pin: moving the lens from cell to cell then costs a
                // single overlay restyle instead of four full recalcs.
                // Publish the new pin BEFORE restyling. gl3d redraws
                // synchronously inside Plotly.restyle (Scene.plot ends in
                // glplot.redraw()), so if a button is still held the re-emitted
                // pseudo-click lands mid-call -- and would otherwise be mapped
                // through the PREVIOUS neighbourhood's overlayIdx.
                pinned = pointNumber;
                overlayIdx = indices;
                busy = true;
                try {
                  removePopup();
                  if (!dimmed) {
                    const o = Number(marker.opacity);
                    baseOpacity = Number.isFinite(o) ? o : 0.7;
                    restyle({"marker.opacity": 0.12}, [0]);
                    dimmed = true;
                  }
                  restyle(update, [1]);
                } finally {
                  busy = false;
                }

                popup = document.createElement("div");
                popup.style.cssText = [
                  "position:absolute", "top:10px", "left:10px", "z-index:40",
                  "min-width:200px", "max-width:250px",
                  "background:rgba(255,255,255,.96)",
                  "border:1px solid #dfe5ec", "border-radius:8px",
                  "padding:6px 28px 6px 8px",
                  "box-shadow:0 2px 8px rgba(15,23,42,.10)",
                  "font:10px Inter,-apple-system,sans-serif",
                  "color:#334155", "line-height:1.35",
                ].join(";");
                const rows = top.map(([label, count]) => {
                  const color = firstColor.get(label) || "#7c8798";
                  const pct = Math.round(100 * count / indices.length);
                  return `<div><span style="color:${escapeHtml(color)}">●</span> ` +
                    `${escapeHtml(label)} <b>${pct}%</b></div>`;
                }).join("");
                popup.innerHTML =
                  `<b>Nearby HMoE subtypes</b> ` +
                  `<span style="font-size:8.5px;color:#7c8798">` +
                  `${indices.length} cells</span>${rows}` +
                  `<div style="margin-top:3px;font-size:8.5px;color:#94a3b8">` +
                  `click elsewhere or press Esc to dismiss</div>`;
                const close = document.createElement("button");
                close.type = "button";
                close.textContent = "×";
                close.setAttribute("aria-label", "Dismiss neighborhood");
                close.style.cssText = [
                  "position:absolute", "top:3px", "right:4px",
                  "border:0", "background:transparent", "color:#64748b",
                  "font-size:17px", "line-height:20px", "cursor:pointer",
                ].join(";");
                close.addEventListener("click", (event) => {
                  event.stopPropagation();
                  clear();
                });
                popup.appendChild(close);
                view.shadow_el.appendChild(popup);
                // Only now does the popup have an offsetParent to measure.
                alignPopupLeft(popup);
              };

              // --- plotly events: RECORD ONLY, never act -------------------
              const recordPoint = (payload) => {
                const p = payload && payload.points && payload.points[0];
                if (!p) return;
                if (p.curveNumber === 0) {
                  const v = Number(p.pointNumber);
                  if (Number.isFinite(v)) candidate = v;
                } else if (p.curveNumber === 1 && overlayIdx) {
                  const v = overlayIdx[Number(p.pointNumber)];
                  candidate = (v === undefined) ? null : v;
                }
              };
              // An unhover DURING a press is plotly hiding its own tooltip for
              // the drag, not the cursor leaving the point. Observed live in
              // 2D: pointerdown -> mousedown -> plotly_unhover -> plotly_click.
              // Honouring that unhover would null the candidate; it only works
              // today because a plotly_click happens to follow and re-record
              // it. Ignore unhover while a gesture is in flight so the pin does
              // not depend on that ordering.
              const forgetPoint = () => {
                if (activeId !== null) return;
                candidate = null;
              };
              const rebind = () => {
                if (typeof graph.removeListener === "function") {
                  graph.removeListener("plotly_hover", recordPoint);
                  graph.removeListener("plotly_click", recordPoint);
                  graph.removeListener("plotly_unhover", forgetPoint);
                }
                graph.on("plotly_hover", recordPoint);
                graph.on("plotly_click", recordPoint);
                graph.on("plotly_unhover", forgetPoint);
              };
              rebind();

              // --- gesture: a click is a press+release with no drag ---------
              // Scoped to ONE pointerId: a second finger landing mid-orbit must
              // not reset `moved`/`downAt` and turn a two-finger rotate into a
              // click.
              const onMove = (event) => {
                if (moved || event.pointerId !== activeId) return;
                const dx = event.clientX - downX, dy = event.clientY - downY;
                if (dx * dx + dy * dy >= 36) moved = true;
              };
              const detachDrag = () => {
                activeId = null;
                window.removeEventListener("pointermove", onMove, true);
                window.removeEventListener("pointerup", onUp, true);
                window.removeEventListener("pointercancel", onCancel, true);
              };
              const onCancel = (event) => {
                if (event && event.pointerId !== activeId) return;
                moved = true;
                detachDrag();
              };
              const onUp = (event) => {
                if (event.pointerId !== activeId) return;
                const wasDrag = moved;
                detachDrag();
                if (event.button !== 0) return;
                const path = event.composedPath();
                if (wasDrag) {
                  // A 3D orbit legitimately ends outside the plot. That release
                  // still fires a DOM click at the common ancestor of press and
                  // release, which the document dismiss handler would read as
                  // "clicked away". Arm the swallow ONLY when the release really
                  // was off-plot -- arming it for every drag left the flag lying
                  // around to eat an unrelated dismiss much later.
                  if (!path.includes(graph)) suppressNextDocClick = true;
                  return;
                }
                if (performance.now() - downAt > 700) return;
                // Deliberately NOT `path.includes(graph)`. In 2D, plotly's
                // dragElement lays a transparent full-window "dragcover" over
                // the page on mousedown, so the release lands OUTSIDE the graph
                // element and that test rejected every 2D click. It is also
                // redundant: the press is known to have started on the graph
                // (that is what set activeId) and !moved means the pointer has
                // travelled under 6px, so the release is at the press point.
                // Whether the press was on the modebar is likewise decided at
                // pointerdown, for the same reason.
                if (downOnModebar) return;
                if (candidate === null || candidate === undefined) {
                  clear();
                  return;
                }
                show(candidate);
              };
              // Tracked on WINDOW, not the graph, so a drag that leaves the plot
              // is still recognised as a drag -- and detached on release, so
              // nothing accumulates.
              // A double-click is plotly's reset gesture. Its first click would
              // otherwise leave the lens pinned over a view that just reset, and
              // the second would re-pin. Clear on dblclick and let plotly reset.
              graph.addEventListener("dblclick", () => {
                suppressNextDocClick = false;
                clear();
              }, true);
              graph.addEventListener("pointerdown", (event) => {
                if (event.button !== 0 || activeId !== null) return;
                activeId = event.pointerId;
                downOnModebar = event.composedPath().some(
                  (node) => node.classList && node.classList.contains("modebar"));
                // Belt and braces: a swallow armed by a previous gesture must
                // never survive into this one.
                suppressNextDocClick = false;
                moved = false;
                downX = event.clientX; downY = event.clientY;
                downAt = performance.now();
                window.addEventListener("pointermove", onMove, true);
                window.addEventListener("pointerup", onUp, true);
                window.addEventListener("pointercancel", onCancel, true);
              }, true);

              graph.__dopabaseLens = {
                clear: clear, reset: reset, rebind: rebind,
                popupEl: () => popup,
                consumeDocClick: () => {
                  const skip = suppressNextDocClick;
                  suppressNextDocClick = false;
                  return skip;
                },
              };
              registry.graphs.add(graph);

              // --- dismiss: ONE document listener pair for the whole session --
              // The previous version added five unremovable document listeners
              // per pane render (Panel builds a fresh container div on every
              // re-render), and its outside-click handler began with
              // `if (!inPanel) return;`, so a click outside the plot -- the one
              // gesture meant to dismiss -- was the one gesture it ignored.
              if (!registry.installed) {
                registry.installed = true;
                const eachLens = (fn) => {
                  registry.graphs.forEach((g) => {
                    if (!g.isConnected) { registry.graphs.delete(g); return; }
                    if (g.__dopabaseLens) fn(g, g.__dopabaseLens);
                  });
                };
                document.addEventListener("click", (event) => {
                  const path = event.composedPath();
                  eachLens((g, lens) => {
                    if (lens.consumeDocClick()) return;
                    if (path.includes(g)) return;
                    const el = lens.popupEl();
                    if (el && path.includes(el)) return;
                    lens.clear();
                  });
                }, {capture: true, passive: true});
                document.addEventListener("keydown", (event) => {
                  if (event.key !== "Escape") return;
                  eachLens((g, lens) => lens.clear());
                }, {capture: true, passive: true});
              }
            };
            setTimeout(install, 0);
        """,
    )
    _plot_msg = pn.pane.Markdown("", visible=False, sizing_mode="stretch_width")
    # Non-blocking hint pill, absolutely positioned OVER the plot (out of flow,
    # so showing/hiding it never resizes the UMAP). Used when a colour mode needs
    # an input that isn't provided yet, so switching to Gene/Gene Set/Co-expr
    # with an empty field keeps the current UMAP on screen instead of blanking it.
    _plot_hint = pn.pane.HTML(
        "", visible=False, margin=0,
        styles={"position": "absolute", "top": "10px", "left": "50%",
                "transform": "translateX(-50%)", "z-index": "25",
                "pointer-events": "none"})
    plot_container = pn.Column(
        _plot_hint, _plot_pane, _plot_msg,
        sizing_mode="stretch_width",
        height=ATLAS_PLOT_HEIGHT,
        styles={"height": f"{ATLAS_PLOT_HEIGHT}px", "overflow": "visible",
                "position": "relative"},
        margin=(0, 0, 0, 0),
    )

    # Panel's Plotly pane does newPlot on a figure replacement (verified: with no
    # camera in the figure, a recolor resets the 3D camera to Plotly's default),
    # so uirevision alone cannot save it. We CAPTURE the user's camera from
    # relayout events into _last_camera -- WITHOUT reassigning the figure (which
    # caused a self-zoom feedback loop during live interaction) -- and re-bake it
    # into every rebuild. _pin_3d_scene_uirevision bumps scene.uirevision so Plotly
    # applies the baked camera rather than ignoring it.
    _last_camera = [None]
    _last_2d_views = {}
    _last_umap_state = {}

    def _capture_camera(event):
        # PURE CAPTURE. Record the user's live 2D axes or 3D camera from relayout
        # events so a later recolor/regroup/toggle rebuild can re-bake the view.
        # We deliberately do NOT reassign _plot_pane.object here: writing an
        # explicit scene.camera back into the pane overrides scene.uirevision, so
        # Plotly.react discards the live WebGL camera and re-applies the stored
        # value -- which, ~0.4s after the user releases a drag, is the visible
        # "glitches back on release" snap. The recolor path already re-bakes
        # _last_camera via _resolve_3d_camera, so no write-back is needed.
        rd = event.new or {}
        state = _last_umap_state
        revision = state.get("revision") if state else None
        if revision and state.get("is_2d"):
            view = _updated_2d_axis_ranges(
                rd, _last_2d_views.get(revision))
            if view:
                _last_2d_views[revision] = view
            else:
                _last_2d_views.pop(revision, None)
            return
        cam = rd.get("scene.camera")
        if isinstance(cam, dict) and cam.get("eye"):
            new_cam = dict(cam)
        else:
            # During a drag Plotly streams the camera as FLATTENED keys
            # (scene.camera.eye.x, ...). Reconstruct eye/center/up (+projection)
            # and MERGE onto the previous camera so a partial orbit delta never
            # drops center/up -- dropping them resets the orientation to defaults,
            # which is itself a snap.
            new_cam = {}
            for part in ("eye", "center", "up"):
                vec = {a: rd[f"scene.camera.{part}.{a}"]
                       for a in ("x", "y", "z")
                       if f"scene.camera.{part}.{a}" in rd}
                if vec:
                    new_cam[part] = vec
            ptype = rd.get("scene.camera.projection.type")
            if ptype is not None:
                new_cam["projection"] = {"type": ptype}
            if not new_cam:
                return
        prev = _last_camera[0]
        if isinstance(prev, dict):
            merged = dict(prev)
            merged.update(new_cam)
            _last_camera[0] = merged
        else:
            _last_camera[0] = new_cam

    _plot_pane.param.watch(_capture_camera, "relayout_data")

    def _resolve_3d_camera(cam_view):
        """Preset camera on a real preset change / forced Reset View; otherwise the
        user's last captured camera so recolor/regroup/toggle hold the view."""
        force = bool(getattr(w["camera_view"], "_force_cam", False))
        if force:
            w["camera_view"]._force_cam = False
            # Reset View means reset. This is the SECOND consumer of the flag
            # (the other is the 2D branch of _do_update_plot); the legend fast
            # path _apply_hidden_subtypes_to_current_umap also lands here, so
            # clearing in both places is what makes the reset unconditional.
            _last_2d_views.clear()
        if force or cam_view != _last_cam_view[0]:
            _last_cam_view[0] = cam_view
            return CAMERA_PRESETS.get(cam_view)
        _last_cam_view[0] = cam_view
        return _last_camera[0] or CAMERA_PRESETS.get(cam_view)

    # UMAP → shared_store cross-link (audit item #10). Clicking a UMAP
    # point publishes the cluster label(s) to the shared store so the
    # Spatial pane, Binary Tree, Composition, etc. all subset to that
    # cluster. Lasso-select does the same for many cells at once.
    # customdata is shipped as (N, 3) string array: [leiden, gaertner,
    # yaghmaeian] — we pull the column matching the active grouping.
    def _customdata_index_for(grouping_display):
        if cfg is not None and cfg.cluster_groupings:
            for i, g in enumerate(cfg.cluster_groupings):
                if g.display_name == grouping_display:
                    return min(i, 2)
        gd = grouping_display or ""
        if "yagh" in gd.lower(): return 2
        if "gaert" in gd.lower(): return 1
        return 0  # leiden / kmeans / generic default

    def _on_umap_click(_evt):
        cd = _plot_pane.click_data
        if not cd or "points" not in cd or not cd["points"]:
            return
        idx = _customdata_index_for(widgets["cluster_grouping"].value)
        labs = set()
        for p in cd["points"]:
            cust = p.get("customdata")
            if isinstance(cust, (list, tuple)) and len(cust) > idx:
                labs.add(str(cust[idx]))
            elif cust is not None:
                labs.add(str(cust))
        if labs:
            _shared_store.set_subset(
                labs, label=f"umap click: {', '.join(sorted(labs))}")

    def _on_umap_lasso(_evt):
        sd = _plot_pane.selected_data
        if not sd or "points" not in sd or not sd["points"]:
            return
        idx = _customdata_index_for(widgets["cluster_grouping"].value)
        labs = set()
        for p in sd["points"]:
            cust = p.get("customdata")
            if isinstance(cust, (list, tuple)) and len(cust) > idx:
                labs.add(str(cust[idx]))
            elif cust is not None:
                labs.add(str(cust))
        if labs:
            _shared_store.set_subset(
                labs, label=f"umap lasso: {len(labs)} labels")

    # NOTE: single-click → subset is intentionally NOT wired. On the 3D UMAP a
    # click is how you grab-to-rotate, so it fired accidentally and filtered the
    # whole app to a random subtype. Use lasso-select for an intentional subset.
    _plot_pane.param.watch(_on_umap_lasso, "selected_data")

    # Second persistent pane for the MERFISH pooled view. Co-rendered in
    # Shared / MERFISH-only layouts; refreshed by _do_update_plot whenever
    # a control changes, regardless of which mode is active (cheap to keep
    # in sync, and ensures the pane is current when the layout flips on).
    _merfish_pane = pn.pane.Plotly(
        _PLACEHOLDER_FIG, sizing_mode="stretch_width",
        height=ATLAS_PLOT_HEIGHT, config=PLOTLY_2D_CONFIG,
        # Same newPlot overshoot fix as _plot_pane (see note there).
        stylesheets=[".js-plotly-plot, .plot-container { width: 100% !important; }"],
    )
    _merfish_msg = pn.pane.Markdown("", visible=False, sizing_mode="stretch_width")
    # INTERACTIVE subtype legend in a FRAMED, fixed-width strip RIGHT of the
    # section. Living OUTSIDE the Plotly plot keeps the plot a constant width
    # (no automargin resize = no jump). Each row is a button: click to hide/show
    # that subtype on the section (like the old native-legend toggle).
    _legend_hidden: set = set()
    _legend_col = pn.Column(
        sizing_mode="stretch_width", margin=(0, 0, 0, 0),
        styles={"gap": "1px"})
    # label -> (button, color, count_str) from the last full legend render, so a
    # pure hide/show toggle can restyle the ONE clicked button in place instead of
    # destroying and recreating every button (the slow part of toggling).
    _legend_btn_map = {}
    # Scrollable legend CONTENT only. The right-side panel (built in layout.py)
    # owns the frame, fixed width and height, and docks the slice picker beneath
    # this — so legend + slice read as one webapp feature. flex:1 lets the
    # legend grow to fill the panel (and take the slice picker's space in
    # UMAP-only mode, where the picker is absent).
    _merfish_legend = pn.Column(
        _legend_col,
        sizing_mode="stretch_width",
        styles={"overflow-y": "auto", "flex": "1 1 auto", "min-height": "0",
                "padding": "0 4px 4px 0"},
        margin=(0, 0, 0, 0),
        css_classes=["tour-legend"],           # guided-tour hook (exploreseq/tour.py)
    )
    # position:relative so the slice scrubber (added by layout.py) can overlay
    # the empty lower band of the wide-short coronal section, docking it to the
    # brain instead of stranding it in the page margin.
    _merfish_brain_col = pn.Column(
        _merfish_pane, _merfish_msg,
        sizing_mode="stretch_width",
        styles={"min-width": "0"},
        margin=(0, 0, 0, 0))
    # NB: the brain + legend are exposed SEPARATELY and composed by layout.py.
    # They must not also live in a pre-built container here — a Panel/Bokeh model
    # can have only one parent, and a second (even unrendered) parent leaves the
    # Plotly pane reparented and blank. layout.py builds the combined container
    # for the configured-MERFISH deployment; DopaBase places them directly.

    # Match the app's canonical legend grammar (layout._shared_legend_html):
    # ROUND 11px swatch, 11px label in #333, grey count, Inter. Keeping the
    # exact swatch shape/typography here is what makes this interactive legend
    # read as the SAME component as the static legend used elsewhere — the
    # only addition is hover + click-to-toggle affordance.
    _LEG_BTN_CSS = (
        ":host {{ --c:{color}; }} "
        ":host .bk-btn {{ display:flex !important; align-items:center "
        "!important; gap:7px !important; text-align:left !important; "
        "padding:2px 6px !important; font-family:Inter,sans-serif !important; "
        "font-size:11px !important; font-weight:400 !important; "
        "line-height:1.25 !important; min-height:0 !important; "
        "border:none !important; border-radius:6px !important; "
        "background:transparent !important; color:#333 !important; "
        "box-shadow:none !important; opacity:{op} !important; "
        "text-decoration:{dec} !important; white-space:nowrap; "
        "overflow:hidden !important; text-overflow:ellipsis !important; }} "
        ":host .bk-btn::before {{ content:''; display:inline-block; "
        "flex:0 0 auto; width:11px; height:11px; border-radius:50%; "
        "background:var(--c); }} "
        # count chip as a LITERAL string (not content:var(--x) — that form of
        # `content` is unreliable in Safari, which made the counts vanish for
        # some users). Right-aligned in a tidy column via margin-left:auto.
        ":host .bk-btn::after {{ content:\"{count}\"; margin-left:auto; "
        "flex:0 0 auto; padding-left:8px; color:#9aa3b2; font-size:10px; "
        "font-weight:400; font-variant-numeric:tabular-nums; }} "
        ":host .bk-btn:hover {{ background:#f6f7f9 !important; }}")

    # Family sub-headers (the app's organizing principle) — a thin uppercase
    # divider before each family's subtypes, matching the SUBTYPES header.
    def _family_of(lbl):
        u = str(lbl).upper()
        for fam, key in (("Sox6", "SOX6"), ("Calb1", "CALB1"), ("Gad2", "GAD2")):
            if u.startswith(key):
                return fam
        return "Other"

    def _legend_header_html(text, top=False):
        # Top header uses the exact shared card header; family sub-headers are a
        # lighter, smaller variant so the hierarchy reads (card > family > row)
        # while staying in the same grammar.
        if top:
            return pn.pane.HTML(card_header_html(text), margin=0)
        return pn.pane.HTML(
            f'<div style="font-family:Inter,sans-serif;font-size:9px;'
            f'font-weight:700;color:#9aa3b2;text-transform:uppercase;'
            f'letter-spacing:0.9px;margin:9px 0 3px 1px;">{text}</div>',
            margin=0)

    def _scdrs_legend_tuple():
        """Legend arrays for the scDRS 'Group by' clustering, active ONLY while
        colouring by scDRS per group -- so changing 'Group by' re-keys the legend
        (and the toggle keys) to the chosen clustering, instead of leaving them on
        the fixed subtype source which never reflects the clustering. None
        otherwise. Mirrors the cfg / DopaBase branches of _grouping_legend_arrays."""
        if w["color_mode"].value != "scDRS" \
                or w["scdrs_score_type"].value != "Per Group":
            return None
        val = w["scdrs_grouping"].value
        _pbc = data.get("palette_by_col") or {}
        if cfg is not None and cfg.cluster_groupings:
            for g in cfg.cluster_groupings:
                if g.display_name == val and g.obs_column in data["obs"].columns:
                    return (np.asarray(data["obs"][g.obs_column].values, dtype=str),
                            _pbc.get(g.obs_column, {}),
                            g.obs_column in _CU_FAMILY_COLS, {})
            return None
        canon = _canonical_scdrs_grouping(val)
        if canon == "Yaghmaeian":
            return data.get("nbh_cv"), NBH_COLORS, False, {}
        if canon == "K-means":
            return (data.get("cluster_cv"), (data.get("cluster_cats") or {}),
                    True, (data.get("cluster_display") or {}))
        return data.get("subtype_old_cv"), SUBTYPE_COLORS, True, {}

    def _grouping_legend_arrays():
        """(per-cell label array, color map, family_grouped, display_map) for the
        ACTIVE grouping, so the right-rail legend lists the same categories the
        UMAP is coloured by and updates when the grouping changes. Only Gaertner
        uses the Sox6/Calb1/Gad2 family sub-headers. display_map maps the raw
        category key -> the human label shown (Consensus only; the raw id stays
        the toggle/hide key)."""
        # scDRS per group: follow the 'Group by' clustering so the legend tracks
        # it (takes priority over the static subtype source below).
        _sg = _scdrs_legend_tuple()
        if _sg is not None:
            return _sg
        # color_ui dropdown: legend follows the active color column (subtype
        # modes group under Sox6/Calb1/Gad2 family headers, DopaBase-style).
        if _cu_active_col[0] is not None:
            _col = _cu_active_col[0]
            _pbc = data.get("palette_by_col") or {}
            return (np.asarray(data["obs"][_col].values, dtype=str),
                    _pbc.get(_col, {}), _col in _CU_FAMILY_COLS, {})
        # Continuous colour modes (Gene/scDRS-per-cell/Co-expression/QC): keep the
        # legend on the LAST categorical grouping the user coloured by (so it
        # always tracks the active grouping), falling back to the subtype source.
        _col = _active_grouping_col[0]
        if _col is None or _col not in data["obs"].columns:
            _col = _cu_subtype_col()
        if _col is not None and _col in data["obs"].columns:
            _pbc = data.get("palette_by_col") or {}
            return (np.asarray(data["obs"][_col].values, dtype=str),
                    _pbc.get(_col, {}), _col in _CU_FAMILY_COLS, {})
        # Generic (cfg) datasets: list the active grouping's obs categories with
        # the same palette the UMAP uses.
        if cfg is not None and cfg.cluster_groupings:
            _gd = w["cluster_grouping"].value
            _pbc = data.get("palette_by_col") or {}
            for g in cfg.cluster_groupings:
                if g.display_name == _gd and g.obs_column in data["obs"].columns:
                    return (np.asarray(data["obs"][g.obs_column].values, dtype=str),
                            _pbc.get(g.obs_column, {}), False, {})
        grp = getattr(_shared_store, "grouping", "gaertner")
        if grp == "yaghmaeian":
            return data.get("nbh_cv"), NBH_COLORS, False, {}
        if grp == "kmeans":
            # Family-grouped like Gaertner: the Consensus display names carry the
            # family prefix (Sox6:/Calb1:/Gad2:), so _family_of(display) gives the
            # same Sox6/Calb1/Gad2/Other sub-headers.
            return (data.get("cluster_cv"), (data.get("cluster_cats") or {}),
                    True, (data.get("cluster_display") or {}))
        return data.get("subtype_old_cv"), SUBTYPE_COLORS, True, {}

    def _legend_color(lbl, color_map, family_grouped):
        if lbl in color_map:
            return color_map[lbl]
        if family_grouped:
            for fam in ("Sox6", "Calb1", "Gad2"):
                if lbl.startswith(fam):
                    return FAMILY_COLORS.get(fam, "#888888")
        return "#888888"

    # Right-rail color guide for the CONTINUOUS / co-expression color modes.
    # _do_update_plot stashes the active spec here; _render_merfish_legend
    # prepends the matching guide ABOVE the subtype toggle buttons. None ->
    # categorical color mode -> no guide (the swatch rows are the guide).
    _color_guide_spec = {"spec": None}

    def _colorscale_css_stops(colorscale):
        """Resolve a Plotly colorscale (named string OR list of [pos, color])
        to an ordered list of (pos, css_color) for a CSS linear-gradient."""
        if isinstance(colorscale, (list, tuple)):
            stops = [(float(p), str(c)) for p, c in colorscale]
        else:
            import plotly.colors as _pco
            try:
                resolved = _pco.get_colorscale(str(colorscale))
            except Exception:
                resolved = [[0.0, "#e8e8e8"], [1.0, "#7f0000"]]
            stops = [(float(p), str(c)) for p, c in resolved]
        if not stops:
            stops = [(0.0, "#e8e8e8"), (1.0, "#7f0000")]
        return stops

    def _render_color_guide(spec):
        """Build the HTML color guide pane for the stashed spec, or None."""
        if not spec:
            return None
        if spec.get("kind") == "coexpr":
            ga = spec.get("gene_a", "Gene A")
            gb = spec.get("gene_b", "Gene B")
            # 2x2 bivariate key matching make_coexpression_colors:
            # red=A high, blue=B high, magenta=both, light grey=neither.
            cell = ("font-family:Inter,sans-serif;font-size:9.5px;color:#fff;"
                    "padding:5px 6px;height:26px;display:flex;align-items:center;"
                    "border-radius:4px;line-height:1.1;text-shadow:0 1px 2px "
                    "rgba(0,0,0,.35);")
            html = (
                f'<div style="display:grid;grid-template-columns:1fr 1fr;'
                f'gap:3px;margin:2px 1px 2px 1px;">'
                f'<div style="background:rgb(200,30,200);{cell}">Both high</div>'
                f'<div style="background:rgb(230,30,30);{cell}">{ga} high</div>'
                f'<div style="background:rgb(30,30,230);{cell}">{gb} high</div>'
                f'<div style="background:rgb(210,210,210);{cell}'
                f'color:#555;text-shadow:none;">Neither</div>'
                f'</div>')
            return pn.pane.HTML(html, margin=0,
                                sizing_mode="stretch_width")
        if spec.get("kind") == "swatches":
            # Categorical key for the AHBA midbrain map's territory / dominant-
            # family modes, which have no gradient to show. Same rail slot and
            # same typography as the continuous bar below.
            ttl_s = ("font-family:Inter,sans-serif;font-size:10px;color:#555;"
                     "font-weight:600;margin:0 0 3px 1px;white-space:nowrap;"
                     "overflow:hidden;text-overflow:ellipsis;")
            row = ("display:flex;align-items:center;gap:5px;margin:0 1px 3px 1px;"
                   "font-family:Inter,sans-serif;font-size:9.5px;color:#5a606e;")
            sw = ("width:11px;height:11px;border-radius:3px;flex:none;"
                  "border:1px solid rgba(0,0,0,.18);")
            items = "".join(
                f'<div style="{row}"><span style="{sw}background:{i["color"]};'
                f'"></span><span style="overflow:hidden;text-overflow:ellipsis;'
                f'white-space:nowrap;">{i["label"]}</span></div>'
                for i in spec.get("items", []))
            return pn.pane.HTML(
                f'<div style="margin:2px 1px 4px 1px;">'
                f'<div style="{ttl_s}">{spec.get("label", "")}</div>{items}</div>',
                margin=0, sizing_mode="stretch_width")
        # Continuous gradient colorbar (Gene / Gene Set / scDRS / QC).
        stops = _colorscale_css_stops(spec.get("colorscale"))
        grad = ", ".join(f"{c} {p * 100:.1f}%" for p, c in stops)
        cmin = spec.get("cmin")
        cmax = spec.get("cmax")
        label = spec.get("label", "")
        if cmin is None or cmax is None:
            tmin, tmid, tmax = "", "", ""
        else:
            tmin = f"{cmin:.2g}"
            tmax = f"{cmax:.2g}"
            tmid = f"{(cmin + cmax) / 2.0:.2g}"
        tick = ("font-family:Inter,sans-serif;font-size:9px;color:#9aa3b2;"
                "font-variant-numeric:tabular-nums;")
        ttl = ("font-family:Inter,sans-serif;font-size:10px;color:#555;"
               "font-weight:600;margin:0 0 3px 1px;white-space:nowrap;"
               "overflow:hidden;text-overflow:ellipsis;")
        html = (
            f'<div style="margin:2px 1px 4px 1px;">'
            f'<div style="{ttl}">{label}</div>'
            f'<div style="height:11px;border-radius:3px;'
            f'border:1px solid #e0e0e0;'
            f'background:linear-gradient(to right, {grad});"></div>'
            f'<div style="display:flex;justify-content:space-between;'
            f'margin-top:2px;"><span style="{tick}">{tmin}</span>'
            f'<span style="{tick}">{tmid}</span>'
            f'<span style="{tick}">{tmax}</span></div></div>')
        return pn.pane.HTML(html, margin=0, sizing_mode="stretch_width")

    # The AHBA midbrain map (build_midbrain_panel) publishes its colour key here
    # as a compact gradient (or swatch list) docked in the right rail beside the
    # subtype legend -- REPLACING the native Plotly colorbar, which stole
    # horizontal width and compressed the legend in UMAP+Brain / Brain modes.
    # Reuses _render_color_guide so it matches the gene/scDRS colorbar exactly.
    # layout.py docks this column in both the Shared slim legend and the
    # Brain-only slim rail.
    _brain_guide_col = pn.Column(sizing_mode="stretch_width",
                                 margin=(0, 0, 6, 0), styles={"min-width": "0"})

    def _publish_brain_guide(spec):
        pane = _render_color_guide(spec) if spec else None
        _brain_guide_col[:] = [pane] if pane is not None else []

    def _render_merfish_legend(entries, family_grouped=True, display_fn=None):
        """Rebuild the interactive subtype legend from (label, color, count_str).
        Gaertner subtypes AND Consensus clusters group under Sox6/Calb1/Gad2
        family sub-headers (family read from the displayed name); Yaghmaeian
        neighbourhoods list flat. `label` is always the RAW category key (toggle /
        hide key); display_fn(label) gives the human text shown on the button
        (used to render Consensus clusters as "Sox6:March3 (K-1)" while toggling
        on the raw id "1"). count_str is PRE-FORMATTED by the caller so the mode
        controls what is shown (Shared = "in view · N in section", UMAP-only =
        "in view", MERFISH = "in section")."""
        _disp = display_fn or (lambda x: x)
        rows = []
        _legend_btn_map.clear()
        # Color guide ABOVE the toggle buttons: a gradient colorbar for
        # continuous modes (Gene/Gene Set/scDRS/QC) or a 2x2 bivariate key for
        # Co-expression. None in categorical modes (the swatch rows are the key).
        # Only in UMAP-only layout: in Shared/MERFISH the spatial pane carries
        # its own native colorbar, so a second guide here would be redundant.
        # UMAP-only always; plus the brain atlas's Shared mode (its spatial pane
        # shows the projection scale, not the gene scale, so the gene colorbar
        # must live here). DopaBase Shared still defers to the MERFISH colorbar.
        _ml = w["merfish_layout"].value
        if _ml == "UMAP only" or (_has_brain and _ml == "Shared"):
            _guide = _render_color_guide(_color_guide_spec["spec"])
            if _guide is not None:
                rows.append(_guide)
        rows.append(_legend_header_html("Subtypes", top=True))
        # Small key so the right-aligned per-row numbers aren't cryptic. The
        # count grammar depends on mode (Shared shows both numbers).
        _has_section = any("section" in c for _, _, c in entries)
        _has_two = any("·" in c for _, _, c in entries)
        if _has_two:
            _key = "n = cells in view · cells in section"
        elif _has_section:
            _key = "n = cells in section"
        else:
            _key = "n = cells in view"
        rows.append(pn.pane.HTML(
            f'<div style="font-family:Inter,sans-serif;font-size:9px;'
            f'color:#9aa3b2;margin:1px 0 4px 1px;">{_key}</div>', margin=0))
        # Family is derived from the DISPLAYED name (so Consensus clusters, whose
        # raw key is "1".."29", group by their "Sox6:March3 (K-1)" display prefix
        # exactly like Gaertner's subtype names). Sort within family by display.
        def _fam_of(e):
            return _family_of(str(_disp(e[0])))
        if family_grouped:
            _fam_order = {"Sox6": 0, "Calb1": 1, "Gad2": 2, "Other": 3}
            ordered = sorted(
                entries,
                key=lambda e: (_fam_order.get(_fam_of(e), 99), str(_disp(e[0]))))
        else:
            def _natkey(e):
                s = str(e[0])
                return (0, int(s), "") if s.isdigit() else (1, 0, s)
            ordered = sorted(entries, key=_natkey)
        cur_fam = None
        for lbl, color, cnt in ordered:
            if family_grouped:
                fam = _family_of(str(_disp(lbl)))
                if fam != cur_fam:
                    rows.append(_legend_header_html(fam))
                    cur_fam = fam
            hidden = lbl in _legend_hidden
            # strip the prose so only the numbers ride in the right-hand column
            cnt_compact = (cnt.replace(" in view", "")
                              .replace(" in section", "").strip())
            btn = pn.widgets.Button(
                name=str(_disp(lbl)),
                sizing_mode="stretch_width",
                button_type="light", margin=(0, 0, 0, 0),
                stylesheets=[_LEG_BTN_CSS.format(
                    color=color, count=cnt_compact,
                    op=(0.4 if hidden else 1.0),
                    dec=("line-through" if hidden else "none"))])
            _legend_btn_map[lbl] = (btn, color, cnt_compact)

            def _toggle(_ev, _lbl=lbl):
                if _lbl in _legend_hidden:
                    _legend_hidden.discard(_lbl)
                else:
                    _legend_hidden.add(_lbl)
                # ONE legend for the whole webapp: mirror to the shared store so
                # the UMAP and spatial panes hide the same labels.
                _shared_store.hidden_subtypes = set(_legend_hidden)
                layout_mode = w["merfish_layout"].value
                if layout_mode == "MERFISH only":
                    _render_merfish_only()
                elif _apply_hidden_subtypes_to_current_umap():
                    if layout_mode == "Shared":
                        _render_merfish_only()
                    else:
                        # Pure hide/show: restyle ONLY the clicked button in place
                        # (opacity + strike-through) instead of destroying and
                        # rebuilding every legend button via _render_legend_from_umap
                        # -- the recreation is the slow part of toggling. Per-row "in
                        # view" counts may go briefly stale; the next full update
                        # (grouping/filter/recolor) refreshes them.
                        _ent = _legend_btn_map.get(_lbl)
                        if _ent is not None:
                            _b, _c, _cnt = _ent
                            _hid = _lbl in _legend_hidden
                            _b.stylesheets = [_LEG_BTN_CSS.format(
                                color=_c, count=_cnt,
                                op=(0.4 if _hid else 1.0),
                                dec=("line-through" if _hid else "none"))]
                        else:
                            legend_mask = _last_umap_state.get("legend_mask")
                            if legend_mask is not None:
                                _render_legend_from_umap(legend_mask)
                else:
                    _do_update_plot()
            btn.on_click(_toggle)
            rows.append(btn)
        _legend_col[:] = rows

    def _show_fig(fig):
        """Update the persistent UMAP Plotly pane (triggers Plotly.react)."""
        # SINGLE FUNNEL for the neighborhood lens. Every colour mode, dataset,
        # method, embedding and layout builds its figure on a different branch
        # of _do_update_plot but they all arrive here, so attaching the overlay
        # at this one point is what makes the lens work everywhere instead of
        # only on the branches somebody remembered to annotate. Idempotent, and
        # a no-op for anything that is not a cell scatter (placeholder, message).
        lens_is_2d = _lens_overlay_is_2d(fig)
        if lens_is_2d is not None:
            _add_neighborhood_lens_layers(fig, lens_is_2d)
        layout_mode = w["merfish_layout"].value
        if layout_mode == "Shared":
            fig = _strip_shared_umap_chrome(fig)
        elif layout_mode == "UMAP only":
            # The sidebar color guide (_render_color_guide) shows the scale, so the
            # in-plot Plotly colorbar is ALWAYS stripped here: avoids the DUPLICATE
            # colorbar (one in-plot + one in the sidebar), and with no colorbar
            # appearing/disappearing the plot area is constant across colour/mode
            # switches -- no left/right jerk. r=0 reclaims the unused colorbar slot.
            fig = _strip_shared_umap_chrome(
                fig, keep_colorbar=False, reserve_right=False)
        _plot_msg.visible = False
        _plot_hint.visible = False
        _plot_pane.visible = True
        _plot_pane.object = fig

    def _show_msg(msg):
        """Blank the UMAP and show a message instead (hard errors: gene not
        found, empty selection)."""
        _plot_hint.visible = False
        _plot_pane.visible = False
        _plot_msg.object = msg
        _plot_msg.visible = True

    def _show_hint(msg):
        """Keep the current UMAP visible and float a small non-blocking hint
        over it (soft 'needs input' prompts: switch to Gene/Gene Set/Co-expr
        with an empty field -> the view stays put until you type, then recolours,
        instead of blanking)."""
        _plot_msg.visible = False
        _plot_pane.visible = True
        _txt = str(msg).strip().strip("*").strip()
        _plot_hint.object = (
            "<div style='background:rgba(30,41,59,0.9);color:#f1f5f9;"
            "font-size:11.5px;font-weight:500;padding:5px 13px;"
            "border-radius:14px;box-shadow:0 2px 8px rgba(15,23,42,.28);"
            "font-family:Inter,-apple-system,sans-serif;white-space:nowrap;'>"
            f"{_txt}</div>")
        _plot_hint.visible = True

    def _show_merfish_fig(fig):
        _merfish_msg.visible = False
        _merfish_pane.visible = True
        _merfish_pane.object = fig

    def _show_merfish_msg(msg):
        _merfish_pane.visible = False
        _merfish_msg.object = msg
        _merfish_msg.visible = True

    def _strip_current_umap_if_shared(*_events):
        layout_mode = w["merfish_layout"].value
        if layout_mode == "Shared":
            _plot_pane.object = _strip_shared_umap_chrome(_plot_pane.object)
        elif layout_mode == "UMAP only":
            # In-plot colorbar always stripped (sidebar guide shows the scale);
            # constant plot area -> no twitch, no duplicate colorbar.
            _plot_pane.object = _strip_shared_umap_chrome(
                _plot_pane.object, keep_colorbar=False, reserve_right=False)

    def _hidden_label_values():
        if _cu_active_col[0] is not None:   # color_ui: hide by the active column
            return np.asarray(data["obs"][_cu_active_col[0]].values).astype(str)
        # scDRS per group: toggle by the 'Group by' clustering so the hide keys
        # match the legend re-keyed in _grouping_legend_arrays.
        _sg = _scdrs_legend_tuple()
        if _sg is not None and _sg[0] is not None:
            return np.asarray(_sg[0]).astype(str)
        # Continuous modes: hide by the last categorical grouping (matches the
        # legend re-keyed in _grouping_legend_arrays), falling back to the
        # subtype source, so toggling tracks whatever the legend lists.
        _col = _active_grouping_col[0]
        if _col is None or _col not in data["obs"].columns:
            _col = _cu_subtype_col()
        if _col is not None and _col in data["obs"].columns:
            return np.asarray(data["obs"][_col].values).astype(str)
        key = {"gaertner": "subtype_old_cv", "yaghmaeian": "nbh_cv",
               "kmeans": "cluster_cv"}.get(
                   getattr(_shared_store, "grouping", "gaertner"),
                   "subtype_old_cv")
        vals = data.get(key)
        return None if vals is None else np.asarray(vals).astype(str)

    def _hidden_mask_for_plot_mask(plot_mask):
        n = int(np.sum(plot_mask))
        labels = _hidden_label_values()
        if labels is None or not _legend_hidden:
            return np.zeros(n, dtype=bool)
        return np.isin(labels[plot_mask], list(_legend_hidden))

    def _umap_coord_source(is_2d, use_paga):
        _dm = _active_dataset_mode()
        if _dm is not None and _dm.get("value") is not None:
            if use_paga and _dm.get("umap_2d_paga") is not None:
                return _dm["umap_2d_paga"] if is_2d else _dm["umap_3d_paga"]
            return _dm["umap_2d"] if is_2d else _dm["umap_3d"]
        # integrated view: pick the embedding by integration method + layout
        _m = _active_method()
        if _m is not None:
            if use_paga and _m.get("paga_2d") is not None:
                return _m["paga_2d"] if is_2d else _m["paga_3d"]
            return _m["spec_2d"] if is_2d else _m["spec_3d"]
        if is_2d:
            return data["umap_2d"] if use_paga else data["umap_2d_orig"]
        return data["umap_3d"] if use_paga else data["umap_3d_orig"]

    def _remember_umap_state(plot_mask, legend_mask, is_2d, use_paga,
                             view_mode_val, umap_type_val, axis_ranges):
        _last_umap_state.clear()
        revision = f"{view_mode_val}_{umap_type_val}{_embedding_rev()}"
        _last_umap_state.update({
            "plot_mask": np.array(plot_mask, dtype=bool, copy=True),
            "legend_mask": np.array(legend_mask, dtype=bool, copy=True),
            "is_2d": bool(is_2d),
            "use_paga": bool(use_paga),
            "view_mode": view_mode_val,
            "umap_type": umap_type_val,
            "axis_ranges": axis_ranges,
            "revision": revision,
        })

    def _pin_3d_scene_ranges(layout, axis_ranges):
        if axis_ranges is None:
            return
        scene = dict(layout.get("scene", {}))
        scene["domain"] = {"x": [0, 1], "y": [0, 1]}
        for axis_name, axis_range in zip(("xaxis", "yaxis", "zaxis"),
                                          axis_ranges):
            axis = dict(scene.get(axis_name, {}))
            axis["range"] = [float(axis_range[0]), float(axis_range[1])]
            axis["autorange"] = False
            scene[axis_name] = axis
        # Match build_3d_scatter (aspectmode="cube"). Using "manual"+aspectratio
        # here meant the FIRST in-place legend/hide update flipped the displayed
        # scene cube->manual, a layout change that relayouts the gl3d scene and
        # rebuilds the WebGL canvas (the "first toggle remakes the UMAP" report).
        # Subsequent toggles stayed "manual" so only the first one rebuilt. Cube
        # keeps the scene identical to the build, so every toggle is in-place.
        scene["aspectmode"] = "cube"
        scene.pop("aspectratio", None)
        layout["scene"] = scene

    def _pin_3d_scene_uirevision(layout, revision):
        # CONSTANT scene.uirevision. Panel updates the pane via Plotly.react (the
        # gl3d canvas is reused, not recreated), so a constant uirevision lets
        # Plotly PRESERVE the user's camera across recolor/regroup/toggle natively.
        # (Bumping it every render forced a scene re-apply each recolor -- the
        # residual "jump".) It still reframes when the revision string itself
        # changes (different view/umap/dataset/method).
        scene = dict(layout.get("scene", {}))
        scene["uirevision"] = revision
        layout["scene"] = scene

    def _apply_hidden_subtypes_to_current_umap():
        state = _last_umap_state
        fig_obj = _plot_pane.object
        if not state or not isinstance(fig_obj, dict) or not _plot_pane.visible:
            return False
        traces = fig_obj.get("data")
        if not traces or not isinstance(traces[0], dict):
            return False

        plot_mask = state["plot_mask"]
        coords = _umap_coord_source(state["is_2d"], state["use_paga"])[plot_mask]
        hidden_mask = _hidden_mask_for_plot_mask(plot_mask)
        coords = _coords_with_hidden_points(coords, hidden_mask)

        fig = dict(fig_obj)
        data_traces = list(traces)
        first_trace = dict(data_traces[0])
        first_trace["x"] = coords[:, 0]
        first_trace["y"] = coords[:, 1]
        if not state["is_2d"]:
            first_trace["z"] = coords[:, 2]
        data_traces[0] = first_trace
        fig["data"] = data_traces

        layout = dict(fig.get("layout", {}))
        revision_base = f"{state['view_mode']}_{state['umap_type']}{_embedding_rev()}"
        layout["uirevision"] = revision_base
        layout["datarevision"] = (
            f"{revision_base}_{int(np.sum(plot_mask))}_"
            f"{_hidden_subtype_revision(_legend_hidden)}"
        )
        if not state["is_2d"]:
            _pin_3d_scene_ranges(layout, state.get("axis_ranges"))
            _pin_3d_scene_uirevision(layout, revision_base)
            # Re-bake the user's current camera so toggling a subtype doesn't snap
            # the 3D view back to the camera baked at the last full rebuild.
            _cam = _resolve_3d_camera(w["camera_view"].value)
            if _cam is not None:
                layout.setdefault("scene", {})["camera"] = _cam
        else:
            _apply_2d_axis_ranges(
                layout, _last_2d_views.get(revision_base))
        fig["layout"] = layout
        _show_fig(fig)
        return True

    # Helper: build legend entries from pre-computed hex + label arrays
    def _legend_for_categorical(labels_masked, color_map, numeric_sort=False):
        """Compute legend entries from masked label array."""
        unique_vals, counts = np.unique(labels_masked, return_counts=True)
        if numeric_sort:
            order = sorted(range(len(unique_vals)),
                           key=lambda i: (int(unique_vals[i]) if str(unique_vals[i]).isdigit() else float('inf'), str(unique_vals[i])))
            unique_vals = unique_vals[order]
            counts = counts[order]
        return [(str(v), color_map.get(str(v), '#888888'), int(c))
                for v, c in zip(unique_vals, counts)]

    # -----------------------------------------------------------------------
    # MERFISH-only refresh — re-renders JUST the spatial pane. Wired to the
    # MERFISH-specific controls (slice, population, measured/imputed, backdrop)
    # so changing a slice does NOT re-render the UMAP (which made it jump).
    # -----------------------------------------------------------------------
    def _render_merfish_only(*_e):
        if w["merfish_layout"].value not in ("Shared", "MERFISH only"):
            return
        _ss = _shared_store
        focus_labels = list(w["subtype_filter"].value or [])
        if _ss.subtype_subset:
            focus_labels = sorted(set(focus_labels) | set(_ss.subtype_subset))
        try:
            _pop = ("Full DA" if str(w["merfish_population"].value).startswith("Full")
                    else "Confident")
            # scDRS color mode: MERFISH has no per-cell scDRS, so pass a
            # subtype -> mean-snRNA-scDRS map; the renderer colors each spatial
            # cell by its subtype's mean (a spatial trait-enrichment proxy).
            _legend_sink = []
            _scdrs_map = None
            _scdrs_label = ""
            if w["color_mode"].value == "scDRS":
                _trait = w["scdrs_trait"].value
                _zc = f"scdrs_{_trait}_zscore"
                _nc = f"scdrs_{_trait}_norm_score"
                _c = _zc if _zc in data["obs"].columns else _nc
                _scol = ("pred_subtype" if "pred_subtype" in data["obs"].columns
                         else "predicted_subtype")
                if _c in data["obs"].columns and _scol in data["obs"].columns:
                    _df = pd.DataFrame({
                        "s": data["obs"][_scol].astype(str).values,
                        "v": data["obs"][_c].values.astype(float)})
                    _scdrs_map = _df.groupby("s")["v"].mean().to_dict()
                    _scdrs_label = "mean z" if _c == _zc else "mean score"
            merfish_fig = render_merfish_single_slice(
                slice_id=str(w["merfish_slice_select"].value),
                population=_pop,
                color_mode=w["color_mode"].value,
                gene_a=w["gene_input"].value or "",
                gene_b=_active_gene_b_for_color_mode(
                    w["color_mode"].value, w["gene_input_b"].value),
                gene_set_text=w["gene_set_input"].value or "",
                expr_source=str(w["merfish_expr_source"].value),
                point_size=w["merfish_point_size"].value,
                opacity=w["opacity_slider"].value,
                log_xform=(w["log_transform"].value == "Normalized"),
                focus_labels=focus_labels, store=_ss,
                show_backdrop=bool(w["merfish_show_backdrop"].value),
                show_legend=True,
                gene_colorscale=resolve_gene_colorscale(w["gene_colorscale"].value),
                scdrs_map=_scdrs_map, scdrs_label=_scdrs_label,
                legend_sink=_legend_sink, hidden_labels=_legend_hidden,
            )
            _show_merfish_fig(merfish_fig)
            # Legend reflects the ACTIVE grouping's categories (so it updates on
            # a grouping change) using snRNA "in view" counts. MERFISH "in
            # section" counts are added only when MERFISH carries this grouping's
            # labels (Gaertner today); for Yaghmaeian / Consensus the spatial
            # cells are grey and have no per-category section count.
            cv, cmap, fam, dispmap = _grouping_legend_arrays()
            grp = getattr(_shared_store, "grouping", "gaertner")
            _shared = (w["merfish_layout"].value == "Shared")
            inview = {}
            if cv is not None:
                _vv = np.asarray(cv).astype(str)[get_filter_mask()]
                _u, _c = np.unique(_vv, return_counts=True)
                inview = {str(a): int(b) for a, b in zip(_u, _c)}
            # legend_sink keys only match the grouping categories when MERFISH is
            # coloured by them (Gaertner subtypes); the dict intersection is
            # self-correcting if it doesn't (Family/Sample colour modes).
            section = ({str(_l): int(_sn) for _l, _c2, _sn in _legend_sink}
                       if grp == "gaertner" else {})
            _final = []
            for _lbl, _g in inview.items():
                _sn = section.get(_lbl)
                if _sn is not None and _shared:
                    _cs = f"{_g:,} · {_sn:,} in section"
                elif _sn is not None:
                    _cs = f"{_sn:,} in section"
                else:
                    _cs = f"{_g:,} in view"
                _final.append((_lbl, _legend_color(_lbl, cmap, fam), _cs))
            _render_merfish_legend(_final, family_grouped=fam,
                                   display_fn=lambda x: dispmap.get(x, x))
        except Exception as err:  # noqa: BLE001
            _show_merfish_msg(f"**MERFISH slice view failed:** {err}")

    def _global_subtype_counts():
        """Per-subtype cell count over the current filter (the UMAP 'in view'
        count), keyed by subtype label — annotates the legend in Shared mode."""
        cv = data.get("subtype_old_cv")
        if cv is None:
            return {}
        vals = np.asarray(cv).astype(str)[get_filter_mask()]
        uniq, cnts = np.unique(vals, return_counts=True)
        return {str(u): int(c) for u, c in zip(uniq, cnts)}

    def _render_legend_from_umap(base_mask):
        """Populate the shared legend in UMAP-only mode (no MERFISH render),
        from the ACTIVE grouping's per-cell array (the SAME array the UMAP hidden
        filter uses) so it updates on a grouping change and toggles hide
        consistently. base_mask is the pre-hidden mask so toggled-off categories
        stay listed (struck through)."""
        cv, cmap, fam, dispmap = _grouping_legend_arrays()
        if cv is None:
            return
        vals = np.asarray(cv).astype(str)[base_mask]
        if vals.size == 0:
            _render_merfish_legend([], family_grouped=fam)
            return
        uniq, cnts = np.unique(vals, return_counts=True)
        _render_merfish_legend(
            [(str(v), _legend_color(str(v), cmap, fam), f"{int(c):,} in view")
             for v, c in zip(uniq, cnts)],
            family_grouped=fam, display_fn=lambda x: dispmap.get(x, x))

    def _reuse_static_arrays(fig):
        # Recolor fast-path. When the point coords + hover payload are unchanged
        # from the currently-shown figure (identical datarevision = a pure colour /
        # trait / gene change), REUSE the previous trace's x/y/z, customdata and
        # hover text objects. Plotly.react then does a pure marker-colour restyle:
        # (1) no GPU coord re-upload, so the WebGL scene doesn't re-render and JUMP;
        # (2) the large customdata/hover string arrays (~22.9k x 3) are not re-sent,
        # so recolor is near-instant. Gated on datarevision, so any cell / hidden /
        # embedding change falls back to a full rebuild. Single-trace scatter (same
        # assumption the original x/y/z fast-path relied on); layout/camera untouched.
        _prev = _plot_pane.object
        if (isinstance(_prev, dict) and _prev.get("data")
                and isinstance(_prev["data"][0], dict)
                and _prev.get("layout", {}).get("datarevision")
                    == fig["layout"].get("datarevision")
                and fig.get("data") and isinstance(fig["data"][0], dict)):
            _pt, _nt = _prev["data"][0], fig["data"][0]
            # Reuse ONLY colour-independent arrays: point geometry (x/y/z) and the
            # cell-metadata hover customdata (both depend only on which cells are
            # shown = the datarevision). NOT `text`: that is the per-point hovered
            # VALUE (gene expr / scDRS score) and changes with the colour mode, so
            # reusing it would show stale hover numbers on the new colouring.
            for _k in ("x", "y", "z", "customdata"):
                if _k in _pt and _k in _nt:
                    _nt[_k] = _pt[_k]

    # -----------------------------------------------------------------------
    # Main plot update — called via param.watch, not pn.depends
    # -----------------------------------------------------------------------
    def _do_update_plot(*_events):
        mode = w["color_mode"].value
        # color_ui: a categorical color-mode (Subtype/Family/Disease/...) routes
        # through the Cluster path with the resolved obs column.
        _cu_active_col[0] = _resolve_color_ui_col()
        if _cu_active_col[0] is not None:
            mode = "Cluster"
            # Remember it so the legend stays on this grouping after the user
            # switches to a continuous colour mode (Gene/scDRS/...).
            _active_grouping_col[0] = _cu_active_col[0]
        gene_a = w["gene_input"].value
        gene_b = _active_gene_b_for_color_mode(
            mode, w["gene_input_b"].value)
        log_xform = (w["log_transform"].value == "Normalized")
        gene_set_text = w["gene_set_input"].value
        purity_ref = w["purity_metric"].value
        qc_col = w["qc_metric"].value
        pt_size = w["point_size"].value
        merfish_pt_size = w["merfish_point_size"].value
        opacity = w["opacity_slider"].value
        cam_view = w["camera_view"].value
        view_mode_val = w["view_mode"].value
        umap_type_val = w["umap_type"].value
        # v3: cross-link from Binary Tree / Gene Programs tabs.
        _ss = _shared_store
        if getattr(_ss, "hidden_subtypes", None) is not None \
                and set(_ss.hidden_subtypes) != _legend_hidden:
            _legend_hidden.clear()
            _legend_hidden.update(str(lbl) for lbl in _ss.hidden_subtypes)

        layout_mode = w["merfish_layout"].value
        merfish_visible = layout_mode in ("Shared", "MERFISH only")
        if layout_mode == "Shared":
            _strip_current_umap_if_shared()

        # In MERFISH-only mode the UMAP pane is hidden anyway; skip its
        # (potentially expensive) render to avoid wasted work.
        if layout_mode == "MERFISH only":
            _render_merfish_only()
            return

        base_mask = get_filter_mask()
        # Binary Tree click → restrict to descendant leaves
        if _ss.subtype_subset:
            # Match against Gaertner subtype column primarily
            _gcol = ("elife_cluster_name" if "elife_cluster_name" in data["obs"].columns
                     else "predicted_cluster_name")
            if _gcol in data["obs"].columns:
                tree_mask = data["obs"][_gcol].astype(str).isin(_ss.subtype_subset).to_numpy()
                # Also match Yaghmaeian
                if "predicted_NBH" in data["obs"].columns:
                    tree_mask |= data["obs"]["predicted_NBH"].astype(str).isin(_ss.subtype_subset).to_numpy()
                # Also match kmeans cluster IDs
                if "km29" in data["obs"].columns:
                    tree_mask |= data["obs"]["km29"].astype(str).isin(_ss.subtype_subset).to_numpy()
                base_mask &= tree_mask
        # UMAP-only mode: the MERFISH renderer is idle, so populate the shared
        # legend from the UMAP subtype composition. The pre-hidden mask keeps
        # toggled-off subtypes listed (struck through). The actual render is
        # DEFERRED to the end of this function so _color_guide_spec (set by the
        # per-mode colour branches below) is already populated when the legend's
        # color guide is built above the toggle buttons.
        legend_mask = np.array(base_mask, dtype=bool, copy=True)

        # Downsample before applying shared-legend hidden labels so toggling
        # subtypes does not change which cells are in the UMAP payload.
        mask = _maybe_downsample(base_mask)
        hidden_mask = _hidden_mask_for_plot_mask(mask)
        visible_count = int(np.sum(mask) - np.sum(hidden_mask))

        if mask.sum() == 0 or visible_count == 0:
            _show_msg("**No cells match current filters / tree selection.**")
            return

        is_2d = (view_mode_val == "2D")
        use_paga = (umap_type_val == "PAGA")
        coord_source = _umap_coord_source(is_2d, use_paga)
        raw_coords = np.asarray(coord_source[mask])
        coords = _coords_with_hidden_points(raw_coords, hidden_mask)
        revision_base = (
            f"{view_mode_val}_{umap_type_val}{_embedding_rev()}")
        if bool(getattr(w["camera_view"], "_force_cam", False)):
            # Reset View drops EVERY saved 2D zoom/pan, not just this revision's.
            # It also forces view_mode back to "3D" (widgets._on_reset_view), so a
            # revision-scoped pop gated on is_2d could never fire: by the time the
            # flag arrives is_2d is already False, and switching back to 2D
            # restored the stale zoom. Consume the flag only in the 2D branch --
            # in 3D, _resolve_3d_camera below still needs to see it to re-apply
            # the preset camera.
            _last_2d_views.clear()
            if is_2d:
                w["camera_view"]._force_cam = False
        axis_ranges = None
        if not is_2d:
            range_source = _umap_coord_source(False, use_paga)
            axis_ranges = _scene_axis_ranges(range_source[legend_mask])
            # Preserve the user's interactive 3D camera across recolor / regroup /
            # toggle. uirevision does NOT survive the figure replacement here (the
            # camera reset to default on every update), so we explicitly re-bake
            # the user's current camera -- Panel captures it in relayout_data. The
            # preset camera is used only on a real preset change or Reset View.
            cam = _resolve_3d_camera(cam_view)

        # Adaptive point size: scale up when few cells are shown so a small
        # subset (e.g. the 854-cell Siletti view) reads as densely as the full
        # atlas instead of sparse specks. No-op (~1.0x) at full-atlas counts.
        _n_vis = int(np.count_nonzero(mask))
        _pt_scale = min(2.5, max(1.0, (5000.0 / max(_n_vis, 1)) ** 0.4))
        scatter_kwargs = dict(
            point_size=pt_size * _pt_scale,
            opacity=opacity,
            customdata=_build_customdata(mask),
            hovertemplate_override=_hover_base_str(),
        )

        # v3: Gene Programs / scDRS overlay short-circuits the color path.
        if _ss.continuous_overlay is not None:
            try:
                overlay = _ss.continuous_overlay.reindex(data["obs"].index).to_numpy()
            except Exception:
                overlay = None
            if overlay is not None:
                vals = overlay[mask].astype(float)
                vals = np.round(vals, 3)
                vals_display = np.nan_to_num(vals, nan=0.0)
                label = _ss.overlay_label or "overlay"
                scatter_kwargs.update(
                    color_values=vals_display, color_label=label,
                    colorscale="RdBu_r",
                    hover_text=np.char.mod("%.2f", vals_display),
                    hovertemplate_override="<b>" + label
                        + ":</b> %{text}<br>" + _hover_labels_str() + "<extra></extra>",
                )
                # Skip the regular per-mode branches; render now using the
                # module-level scatter builders (already imported at top of file).
                if is_2d:
                    _fig = build_2d_scatter(coords, **scatter_kwargs)
                else:
                    _fig = build_3d_scatter(
                        coords, camera=cam, axis_ranges=axis_ranges,
                        **scatter_kwargs)
                # build_*_scatter now returns plain dicts (skips Plotly's
                # O(N) Python-side validation), so merge into layout dict
                # directly instead of fig.update_layout().
                _fig["layout"]["uirevision"] = f"{view_mode_val}_{umap_type_val}{_embedding_rev()}"
                _fig["layout"]["datarevision"] = (
                    f"{view_mode_val}_{umap_type_val}{_embedding_rev()}_{int(mask.sum())}_"
                    f"{_hidden_subtype_revision(_legend_hidden)}"
                )
                if not is_2d:
                    _pin_3d_scene_uirevision(
                        _fig["layout"], revision_base)
                else:
                    _apply_2d_axis_ranges(
                        _fig["layout"], _last_2d_views.get(revision_base))
                _reuse_static_arrays(_fig)
                _remember_umap_state(
                    mask, legend_mask, is_2d, use_paga,
                    view_mode_val, umap_type_val, axis_ranges)
                _color_guide_spec["spec"] = {
                    "kind": "continuous", "colorscale": "RdBu_r",
                    "cmin": float(np.nanmin(vals_display)),
                    "cmax": float(np.nanmax(vals_display)),
                    "label": label,
                }
                if layout_mode == "UMAP only":
                    _render_legend_from_umap(legend_mask)
                _show_fig(_fig)
                if merfish_visible:
                    _render_merfish_only()
                return

        if mode == "Gene":
            if not gene_a:
                _show_hint("Type a gene name in the sidebar to color by expression.")
                return
            scale_val = w["log_transform"].value
            if scale_val == "Imputed":
                expr = get_alra_expression(gene_a)
                if expr is None:
                    _show_msg(f"**Gene '{gene_a}' not found** (or ALRA not available).")
                    return
                expr = np.round(expr[mask], 2)
                label = f"{gene_a} (ALRA)"
            else:
                expr = get_gene_expression(gene_a)
                if expr is None:
                    _show_msg(f"**Gene '{gene_a}' not found.**")
                    return
                if scale_val == "Normalized":
                    expr_norm = _configured_lognorm_expr(gene_a)
                    if expr_norm is None:
                        expr_norm = _lognorm(expr)
                    expr = np.round(expr_norm[mask], 2)
                    label = f"{gene_a} (lognorm)"
                else:
                    expr = np.round(expr[mask], 2)
                    label = gene_a
            scatter_kwargs.update(
                color_values=expr, color_label=label,
                colorscale=resolve_gene_colorscale(w["gene_colorscale"].value),
                hover_text=np.char.mod("%.2f", expr),
                hovertemplate_override="<b>" + label + ":</b> %{text}<br>" + _hover_labels_str() + "<extra></extra>",
            )

        elif mode == "Co-expression":
            ga = (gene_a or "").strip()
            gb = (gene_b or "").strip()
            if not ga or not gb:
                _show_hint("Enter two gene names (Gene A and Gene B) in the sidebar.")
                return
            scale_val = w["log_transform"].value
            if scale_val == "Imputed":
                expr_a = get_alra_expression(ga)
                expr_b = get_alra_expression(gb)
            else:
                expr_a = get_gene_expression(ga)
                expr_b = get_gene_expression(gb)
            if expr_a is None:
                _show_msg(f"**Gene '{ga}' not found.** Check spelling.")
                return
            if expr_b is None:
                _show_msg(f"**Gene '{gb}' not found.** Check spelling.")
                return
            # Canonical lognorm needs full-vector cell totals; apply BEFORE
            # masking. ALRA values are already normalized — they bypass this.
            if scale_val == "Normalized":
                expr_a_n = _configured_lognorm_expr(ga)
                expr_b_n = _configured_lognorm_expr(gb)
                if expr_a_n is None:
                    expr_a_n = _lognorm(expr_a)
                if expr_b_n is None:
                    expr_b_n = _lognorm(expr_b)
            else:
                expr_a_n, expr_b_n = expr_a, expr_b
            expr_a, expr_b = expr_a_n[mask], expr_b_n[mask]
            coexpr_log = (scale_val == "Normalized")
            rgb = make_coexpression_colors(
                expr_a, expr_b,
                log_xform=False,  # already lognorm'd above when Normalized
            )
            disp_a = np.round(expr_a, 1)
            disp_b = np.round(expr_b, 1)
            hover = np.char.add(
                np.char.add(ga + ": ", np.char.mod("%.1f", disp_a)),
                np.char.add(", " + gb + ": ", np.char.mod("%.1f", disp_b)),
            )
            scatter_kwargs.update(
                rgb_colors=rgb, color_values=None, color_label="",
                hover_text=hover,
                hovertemplate_override="%{text}<br>" + _hover_labels_str() + "<extra></extra>",
                coexpression_genes=(ga, gb),
            )

        elif mode == "Gene Set":
            text = (gene_set_text or "").strip()
            if not text:
                _show_hint("Enter a comma-separated gene list in the sidebar.")
                return
            gene_list = [g.strip() for g in text.split(",") if g.strip()]
            # Canonical Tirosh scoring operates on LOGNORM expression, so feed
            # the score function a lognorm expr fn (both set genes AND sampled
            # control genes are then lognorm → consistent subtraction). This
            # makes the score depth-robust without a precomputed lognorm layer.
            # gene_means stays RAW (used for BINNING only; raw means are
            # monotonic with lognorm means, so bin assignment is unaffected).
            get_lognorm_expression = lambda g: (
                lambda e: None if e is None else _lognorm(e)
            )(get_gene_expression(g))
            scores, matched, missing = compute_gene_set_score(
                gene_list, get_lognorm_expression, data["n_cells"],
                gene_names=data["gene_names"],
                gene_means=data.get("gene_means"),
            )
            if scores is None:
                _show_msg(
                    f"**Need at least 2 matched genes.** Matched: {matched}. Missing: {missing}."
                )
                return
            scores = np.round(scores[mask], 2)
            label = f"Gene Set ({len(matched)} genes)"
            scatter_kwargs.update(
                color_values=scores, color_label=label,
                colorscale="RdBu_r",
                hover_text=np.char.mod("%.3f", scores),
                hovertemplate_override="<b>Score:</b> %{text}<br>" + _hover_labels_str() + "<extra></extra>",
            )

        elif mode == "Family":
            scatter_kwargs.update(
                rgb_colors=data["family_hex"][mask],
                color_values=None, color_label="",
                legend_entries=_legend_for_categorical(
                    data["family_cv"][mask], FAMILY_COLORS),
            )

        elif mode == "Sample":
            scatter_kwargs.update(
                rgb_colors=data["sample_hex"][mask],
                color_values=None, color_label="",
                legend_entries=_legend_for_categorical(
                    data["sample_cv"][mask], SAMPLE_COLORS),
            )

        elif mode == "Cluster":
            # "Cluster" respects the sidebar's `cluster_grouping`. Generic
            # (cfg-driven) datasets colour by the selected grouping's obs
            # column using data["palette_by_col"] (same palette the other
            # tabs use); DopaBase keeps its pre-baked hex arrays below.
            _grp_disp = w["cluster_grouping"].value
            _gcol = _cu_active_col[0]   # color_ui dropdown override
            if _gcol is None and cfg is not None and cfg.cluster_groupings:
                _pbc = data.get("palette_by_col") or {}
                _gcol = next(
                    (g.obs_column for g in cfg.cluster_groupings
                     if g.display_name == _grp_disp and g.obs_column in _pbc),
                    None)
            grp = getattr(_shared_store, "grouping", "gaertner")
            if _gcol is not None:
                _vals = np.asarray(data["obs"][_gcol].values, dtype=str)[mask]
                _pal = data["palette_by_col"][_gcol]
                scatter_kwargs.update(
                    rgb_colors=np.array(
                        [_pal.get(str(v), "#888888") for v in _vals],
                        dtype=object),
                    color_values=None, color_label="",
                    legend_entries=_legend_for_categorical(_vals, _pal),
                )
            elif grp == "gaertner" and "subtype_old_hex" in data:
                scatter_kwargs.update(
                    rgb_colors=data["subtype_old_hex"][mask],
                    color_values=None, color_label="",
                    legend_entries=_legend_for_categorical(
                        data["subtype_old_cv"][mask],
                        data["subtype_old_cats"]),
                )
            elif grp == "yaghmaeian" and "nbh_hex" in data:
                scatter_kwargs.update(
                    rgb_colors=data["nbh_hex"][mask],
                    color_values=None, color_label="",
                    legend_entries=_legend_for_categorical(
                        data["nbh_cv"][mask], NBH_COLORS),
                )
            else:
                scatter_kwargs.update(
                    rgb_colors=data["cluster_hex"][mask],
                    color_values=None, color_label="",
                    legend_entries=_legend_for_categorical(
                        data["cluster_cv"][mask], data["cluster_cats"],
                        numeric_sort=True),
                )

        elif mode == "scDRS":
            trait = w["scdrs_trait"].value
            score_type = w["scdrs_score_type"].value
            # Use z-scores for per-cell (mean~0, σ~1, unscored cells→NaN→0)
            # Fall back to norm_score if zscore column not yet in h5ad
            z_col = f"scdrs_{trait}_zscore"
            norm_col = f"scdrs_{trait}_norm_score"
            col_name = z_col if z_col in data["obs"].columns else norm_col
            if col_name not in data["obs"].columns:
                _show_msg(f"**scDRS column '{norm_col}' not found.**")
                return
            # vals_raw: NaN for unscored cells — used for group means
            # vals_display: NaN→0 so unscored cells render as neutral white on UMAP
            vals_raw = data["obs"][col_name].values[mask].astype(float)
            vals_display = np.where(np.isnan(vals_raw), 0.0, vals_raw)
            trait_name = trait_display(cfg).get(trait, trait)

            # Diverging colorscale — full symmetric ColorBrewer RdBu_r.
            # Perceptually balanced: each blue stop matches its paired red stop in
            # chroma/luminance. max_abs=4.0 keeps most cells near-white, only the
            # top/bottom ~5% of cells (|z|>1.5) show clear color.
            _SCDRS_COLORSCALE = [
                [0.00, "#053061"],  # deep navy
                [0.10, "#2166ac"],
                [0.22, "#4393c3"],
                [0.35, "#92c5de"],
                [0.43, "#d1e5f0"],
                [0.50, "#f7f7f7"],  # white (z = 0)
                [0.57, "#fddbc7"],
                [0.65, "#f4a582"],
                [0.78, "#d6604d"],
                [0.90, "#b2182b"],
                [1.00, "#67001f"],  # deep crimson
            ]

            if score_type == "Per Group":
                grp_key = _canonical_scdrs_grouping(w["scdrs_grouping"].value)
                grp_vals = _resolve_grouping_vals(grp_key, mask)
                # nanmean on vals_raw: ignores 0-filled unscored cells
                grp_means = {}
                for g in np.unique(grp_vals):
                    grp_means[g] = float(np.nanmean(vals_raw[grp_vals == g]))
                display_vals = np.array([grp_means.get(g, 0.0) for g in grp_vals])
                grp_label = _scdrs_group_label(grp_key)
                label = f"{trait_name} ({grp_label} mean)"
            else:
                display_vals = vals_display
                label = f"{trait_name} (per cell)"

            # Color scaling:
            # Per Cell: diverging blue–white–red centered at z=0 (max_abs=4.0 floor).
            # Per Group: diverging blue–white–red symmetric around z=0.
            if score_type == "Per Group":
                # Always center at z=0 (biological null): positive group means → red,
                # negative → blue. Range = symmetric around 0, reaching the most
                # extreme group mean in either direction.
                valid_grp = display_vals[~np.isnan(display_vals)]
                if len(valid_grp) > 1:
                    p2, p98 = np.nanpercentile(valid_grp, [2, 98])
                    half = max(abs(p2), abs(p98), 0.05)
                else:
                    half = 1.0
                _colorscale = _SCDRS_COLORSCALE
                _cmin = -half
                _cmax = half
            else:
                # Per Cell: diverging blue–white–red centered at 0.
                # Unscored cells (NaN→0) appear white (neutral). Below-null cells are blue.
                _colorscale = _SCDRS_COLORSCALE
                valid = vals_raw[~np.isnan(vals_raw)]
                # Use 4.0 as floor so only |z|>1.5 (top/bottom ~5%) show clear color.
                # This prevents the "too red" appearance caused by a tight ±2.5 range.
                max_abs = max(4.0, float(np.nanpercentile(np.abs(valid), 99.5))) if len(valid) > 0 else 4.0
                _cmin = -max_abs
                _cmax = max_abs

            scatter_kwargs.update(
                color_values=display_vals,
                color_label=label,
                colorscale=_colorscale,
                cmin=_cmin,
                cmax=_cmax,
                hover_text=[f"{v:.3f}" for v in display_vals],
                hovertemplate_override="<b>" + label + ":</b> %{text}<br>" + _hover_labels_str() + "<extra></extra>",
            )


        elif mode == "QC":
            qc_arr = data["qc_arrays"].get(qc_col)
            if qc_arr is None:
                _show_msg(f"**QC column '{qc_col}' not found.**")
                return
            scatter_kwargs.update(
                color_values=qc_arr[mask], color_label=qc_col, colorscale="Viridis",
                hover_text=np.char.mod("%.1f", qc_arr[mask]),
                hovertemplate_override="<b>" + qc_col + ":</b> %{text}<br>" + _hover_labels_str() + "<extra></extra>",
            )
        else:
            _show_msg("Select a color mode.")
            return

        # Stash the right-rail color guide spec for _render_merfish_legend.
        # Co-expression -> 2x2 bivariate key; the continuous colorbar modes ->
        # a gradient bar reusing the SAME colorscale + cmin/cmax the builder
        # uses (computed here via _clamp_range when not pre-supplied). Categorical
        # Cluster colouring (no color_values) -> no guide (swatch rows are it).
        if mode == "Co-expression":
            _ga = (gene_a or "").strip()
            _gb = (gene_b or "").strip()
            _color_guide_spec["spec"] = {
                "kind": "coexpr", "gene_a": _ga, "gene_b": _gb}
        elif scatter_kwargs.get("color_values") is not None:
            _gcmin = scatter_kwargs.get("cmin")
            _gcmax = scatter_kwargs.get("cmax")
            if _gcmin is None or _gcmax is None:
                _gcmin, _gcmax = _clamp_range(scatter_kwargs["color_values"])
            _color_guide_spec["spec"] = {
                "kind": "continuous",
                "colorscale": scatter_kwargs.get("colorscale", "Viridis"),
                "cmin": _gcmin, "cmax": _gcmax,
                "label": scatter_kwargs.get("color_label", ""),
            }
        else:
            _color_guide_spec["spec"] = None

        # Shared mode = exactly ONE legend, carried by the MERFISH pane on the
        # right. Drop the UMAP's categorical legend AND its gene/QC colorbar so
        # the two panes don't show duplicate/competing scales. Solo UMAP keeps
        # its own legend/colorbar.
        if layout_mode == "Shared":
            scatter_kwargs["legend_entries"] = None

        # Deferred legend render (see note above): _color_guide_spec is now set,
        # so the right-rail guide reflects the active colour mode. UMAP-only
        # always; the brain atlas's Shared mode too (its spatial pane is the 3D
        # brain, which never renders the UMAP's categorical legend / gene colorbar).
        if layout_mode == "UMAP only" or (_has_brain and layout_mode == "Shared"):
            _render_legend_from_umap(legend_mask)

        if is_2d:
            fig = build_2d_scatter(coords, **scatter_kwargs)
        else:
            fig = build_3d_scatter(
                coords, camera=cam, axis_ranges=axis_ranges,
                **scatter_kwargs)
        if layout_mode == "Shared":
            _strip_shared_umap_chrome(fig)

        # build_*_scatter returns a plain dict (no Plotly Python validation).
        # Merge uirevision / datarevision into its layout directly.
        fig["layout"]["uirevision"] = f"{view_mode_val}_{umap_type_val}{_embedding_rev()}"
        fig["layout"]["datarevision"] = (
            f"{view_mode_val}_{umap_type_val}{_embedding_rev()}_{int(mask.sum())}_"
            f"{_hidden_subtype_revision(_legend_hidden)}"
        )
        if not is_2d:
            _pin_3d_scene_uirevision(
                fig["layout"], revision_base)
        else:
            _apply_2d_axis_ranges(
                fig["layout"], _last_2d_views.get(revision_base))
        _reuse_static_arrays(fig)
        _remember_umap_state(
            mask, legend_mask, is_2d, use_paga,
            view_mode_val, umap_type_val, axis_ranges)

        _show_fig(fig)
        # The brain atlas renders its 3D brain independently (build_spatial_panel),
        # so the MERFISH slice path doesn't apply -- and running it here would
        # re-render (clobber) the UMAP legend we just built above.
        if merfish_visible and not _has_brain:
            _render_merfish_only()

    # Debounced plot updater: coalesces rapid-fire widget changes (e.g.
    # gene_input_b + color_mode both setting in _sync_gene_b) into a single
    # rebuild. 250ms debounce — feels instant, prevents double work.
    _plot_timer = [None]

    def _debounced_update(*_events):
        t = _plot_timer[0]
        if t is not None:
            t.cancel()
        def _fire():
            if _doc is not None:
                try:
                    _doc.add_next_tick_callback(_do_update_plot)
                    return
                except Exception:
                    pass
            _do_update_plot()
        _plot_timer[0] = threading.Timer(0.25, _fire)
        _plot_timer[0].start()

    # Wire up param watchers (triggers debounced plot update on any change)
    _PLOT_WATCH = [
        ("color_mode", "value"), ("subtype_source", "value"), ("gene_input", "value"),
        ("gene_colorscale", "value"),
        ("gene_input_b", "value"), ("log_transform", "value"),
        ("gene_set_input", "value"), ("scdrs_trait", "value"),
        ("scdrs_score_type", "value"), ("scdrs_grouping", "value"),
        ("purity_metric", "value"),
        ("qc_metric", "value"),
        ("subtype_filter", "value"), ("sample_filter", "value"),
        ("group_filter", "value"), ("camera_view", "value"),
        ("downsample_toggle", "value"),
        ("merfish_layout", "value"),
    ]
    for wname, pname in _PLOT_WATCH:
        w[wname].param.watch(_debounced_update, pname)
    w["merfish_layout"].param.watch(_strip_current_umap_if_shared, "value")
    # UMAP + Brain (Shared) is Kamath-only: signaling/projections were computed on
    # Kamath, not Siletti. Entering Shared forces + locks the dataset to Kamath;
    # leaving restores the prior choice and re-enables the switch.
    if _has_brain and "Kamath" in (w["dataset_mode"].options or []):
        _prev_ds = {"v": None}

        def _kamath_only_in_shared(*_e):
            dm = w["dataset_mode"]
            shared = w["merfish_layout"].value == "Shared"
            if shared and not dm.disabled:
                if dm.value != "Kamath":
                    _prev_ds["v"] = dm.value
                    dm.value = "Kamath"
                dm.disabled = True
            elif not shared and dm.disabled:
                dm.disabled = False
                if _prev_ds["v"] is not None:
                    dm.value = _prev_ds["v"]
                    _prev_ds["v"] = None
        w["merfish_layout"].param.watch(_kamath_only_in_shared, "value")
        _kamath_only_in_shared()
    for wname in ("view_mode", "umap_type", "dataset_mode", "method_mode"):
        w[wname].param.watch(_do_update_plot, "value")
    # Debounced MERFISH-only refresh (does NOT touch the UMAP).
    _merfish_timer = [None]

    def _debounced_merfish(*_events):
        t = _merfish_timer[0]
        if t is not None:
            t.cancel()
        def _fire():
            if _doc is not None:
                try:
                    _doc.add_next_tick_callback(_render_merfish_only)
                    return
                except Exception:
                    pass
            _render_merfish_only()
        _merfish_timer[0] = threading.Timer(0.2, _fire)
        _merfish_timer[0].start()

    # Throttled sliders
    w["point_size"].param.watch(_debounced_update, "value_throttled")
    w["merfish_point_size"].param.watch(_debounced_merfish, "value_throttled")
    w["opacity_slider"].param.watch(_debounced_update, "value_throttled")
    # MERFISH-specific controls → repaint ONLY the MERFISH pane (so changing a
    # slice / population doesn't reset the UMAP camera).
    w["merfish_slice_filter"].param.watch(_debounced_merfish, "value")  # legacy
    w["merfish_slice_select"].param.watch(_debounced_merfish, "value")
    w["merfish_population"].param.watch(_debounced_merfish, "value")
    w["merfish_expr_source"].param.watch(_debounced_merfish, "value")
    w["merfish_show_backdrop"].param.watch(_debounced_merfish, "value")

    # Cluster grouping (cross-tab basis). Push to SelectionStore so every
    # tab that subscribes (Tree, Programs, MERFISH, DE, Violin, …) sees
    # the change and re-renders with the matching label column / palette.
    # Also bidirectionally sync the legacy per-tab `corr_grouping` and
    # `comp_grouping` widgets so they don't drift out of the sidebar's
    # selection.
    _SIDEBAR_TO_LEGACY = {
        "Gaertner":   "Gaertner, Oram, et al.",
        "Yaghmaeian": "Yaghmaeian, et al.",
        "K-means":    "Leiden Clusters",
    }
    _LEGACY_TO_SIDEBAR = {v: k for k, v in _SIDEBAR_TO_LEGACY.items()}

    def _push_to_legacy(new_val):
        """Generic-mode unification: the sidebar's cluster_grouping is the
        single source of truth. Other tabs' grouping pickers (corr_grouping,
        comp_grouping) just mirror it. We try the DopaBase label-map first
        (for HF), then fall back to direct value passthrough — works as
        long as the legacy widget's options include the same display_name
        the sidebar uses (true in generic mode since both come from
        cfg.cluster_groupings)."""
        legacy = _SIDEBAR_TO_LEGACY.get(new_val, new_val)
        for name in ("corr_grouping", "comp_grouping"):
            widget = w.get(name)
            if widget is None:
                continue
            target = legacy if legacy in widget.options else (
                new_val if new_val in widget.options else None)
            if target is not None and widget.value != target:
                widget.value = target

    def _push_to_sidebar(new_val):
        sidebar_val = _LEGACY_TO_SIDEBAR.get(new_val, new_val)
        if sidebar_val in w["cluster_grouping"].options \
                and w["cluster_grouping"].value != sidebar_val:
            w["cluster_grouping"].value = sidebar_val

    def _on_grouping_change(event):
        _shared_store.set_grouping(event.new)
        _push_to_legacy(event.new)

    w["cluster_grouping"].param.watch(_on_grouping_change, "value")
    for _wn in ("corr_grouping", "comp_grouping"):
        _wid = w.get(_wn)
        if _wid is not None:
            _wid.param.watch(lambda e: _push_to_sidebar(e.new), "value")
    # Seed the store with the initial value so first-render tabs match.
    _shared_store.set_grouping(w["cluster_grouping"].value)
    _push_to_legacy(w["cluster_grouping"].value)
    # v3: shared store from Binary Tree / Gene Programs tabs repaints us.
    _shared_store.subscribe(lambda: _debounced_update())

    # Initial render (immediate, no debounce)
    _do_update_plot()

    # Re-render shortly AFTER the page lays out. The 3D UMAP's first render runs
    # before the CSS grid settles, so it measures a slightly-too-wide container
    # and draws the cloud ~20px too large; the next render (e.g. the first gene
    # pick) re-measures to the settled width and the cloud SHRINKS — the reported
    # "UMAP jumps when I pick a gene". Re-rendering once on load makes the UMAP
    # settle to its final size up front, so picking a gene no longer resizes it.
    def _resettle_umap():
        def _fire():
            try:
                pn.state.execute(_do_update_plot)
            except Exception:
                try:
                    _do_update_plot()
                except Exception:
                    pass
        threading.Timer(0.7, _fire).start()
    try:
        pn.state.onload(_resettle_umap)
    except Exception:
        pass

    # -----------------------------------------------------------------------
    # Info bar (styled HTML badges)
    # -----------------------------------------------------------------------
    @pn.depends(
        w["subtype_filter"], w["sample_filter"], w["group_filter"],
        w["downsample_toggle"], w["merfish_layout"],
        w["merfish_slice_select"], w["merfish_population"], w["dataset_mode"],
    )
    def update_info(subtypes, samples, groups, downsample, merfish_layout,
                    merfish_slice, merfish_pop, dataset_mode=None):
        badge_style = (
            "display:inline-block; padding:2px 8px; border-radius:10px; "
            "font-size:12px; font-weight:600; margin-right:6px;"
        )
        if merfish_layout == "MERFISH only":
            merfish = _load_merfish()
            if merfish is not None:
                sl = str(merfish_slice)
                is_full = str(merfish_pop).startswith("Full")
                m = (merfish.obs["sample"].astype(str) == sl).to_numpy()
                if not is_full and "confident" in merfish.obs.columns:
                    m &= merfish.obs["confident"].astype(bool).to_numpy()
                pop_tag = "full DA" if is_full else "confident"
                parts = [
                    f'<span style="{badge_style} background:#2ecc71; color:white;">'
                    f'{sl} · {int(m.sum()):,} {pop_tag} DA cells</span>',
                    f'<span style="{badge_style} background:#3182bd; color:white;">'
                    f'one slice at a time</span>',
                ]
                return pn.pane.HTML(
                    f'<div style="padding:0; margin:0; line-height:1.4;">{"".join(parts)}</div>',
                    sizing_mode="stretch_width",
                    margin=(0, 0, 0, 0),
                )
        mask = get_filter_mask()
        if downsample:
            mask = _maybe_downsample(mask)
        n = mask.sum()
        # total reflects the active dataset mode (so Kamath/Siletti show their own size)
        _dm = _active_dataset_mode()
        if _dm is not None and _dm.get("value") is not None:
            _sm = data["dataset_switch"]["masks"].get(str(_dm["value"]))
            total = int(_sm.sum()) if _sm is not None else data["n_cells"]
        else:
            total = data["n_cells"]

        parts = [
            f'<span style="{badge_style} background:#2ecc71; color:white;">'
            f'{n:,} / {total:,} cells</span>'
        ]
        if downsample and n < total:
            parts.append(
                f'<span style="{badge_style} background:#f39c12; color:white;">'
                f'downsampled</span>'
            )
        if subtypes:
            parts.append(
                f'<span style="{badge_style} background:#3498db; color:white;">'
                f'Subtypes: {len(subtypes)}</span>'
            )
        if samples:
            parts.append(
                f'<span style="{badge_style} background:#9b59b6; color:white;">'
                f'Samples: {", ".join(samples)}</span>'
            )
        if groups:
            parts.append(
                f'<span style="{badge_style} background:#e67e22; color:white;">'
                f'Groups: {", ".join(groups)}</span>'
            )

        return pn.pane.HTML(
            f'<div style="padding:0; margin:0; line-height:1.4;">{"".join(parts)}</div>',
            sizing_mode="stretch_width",
            margin=(0, 0, 0, 0),
        )

    # -----------------------------------------------------------------------
    # Marker gene table
    # -----------------------------------------------------------------------
    marker_table_container = pn.Column(sizing_mode="stretch_width")

    def update_marker_table(load_marker_genes_fn):
        @pn.depends(w["marker_node_select"])
        def _update(gate_id):
            if not gate_id:
                return pn.pane.Markdown("*Select a hierarchy node.*")
            df = load_marker_genes_fn(gate_id)
            if df.empty:
                return pn.pane.Markdown("*No marker genes found for this node.*")
            top = df.groupby("child").head(20).reset_index(drop=True)
            table = pn.widgets.Tabulator(
                top, pagination="local", page_size=20,
                sizing_mode="stretch_width", height=300,
            )
            # Click a gene row -> auto-color the plot by that gene
            def _on_click(event):
                if event.column == "gene":
                    gene = event.value
                    w["color_mode"].value = "Gene"
                    w["gene_input"].value = gene
            table.on_click(_on_click)
            return table
        return _update

    # -----------------------------------------------------------------------
    # DE callback
    # -----------------------------------------------------------------------
    de_progress = pn.indicators.Progress(
        name="DE Progress", active=False, bar_color="primary",
        width=300, visible=False,
    )
    de_status = pn.pane.Markdown("*Select two groups and click Run DE.*")
    de_table_container = pn.Column(sizing_mode="stretch_width")
    de_volcano_container = pn.Column(sizing_mode="stretch_width")
    _last_de_df = {"df": None}  # mutable container for download (top 50)
    _last_de_full = {
        "df": None,
        "gene_universe_label": None,
        "method": None,
    }

    def _de_download_callback():
        df = _last_de_df["df"]
        if df is None:
            return io.StringIO("No DE results yet.")
        buf = io.StringIO()
        df.to_csv(buf, index=False)
        buf.seek(0)
        return buf

    de_download_btn = pn.widgets.FileDownload(
        callback=_de_download_callback,
        filename="de_results.csv",
        button_type="success",
        label="Download DE Results",
        sizing_mode="stretch_width",
        visible=False,  # only appears once there are results to download
    )

    def _resolve_de_group(selection_key):
        """Resolve a unified DE selection key to (col, value, indices, label).

        Returns (col, value, indices, display_label).
        """
        de_options = w["_de_options"]
        if selection_key not in de_options:
            return None, None, np.array([], dtype=int), selection_key
        col, value = de_options[selection_key]
        obs = data["obs"]
        selected = obs[col].astype(str).values == str(value)
        # DE must run on the cells the user is actually looking at. Without this
        # it silently tested all 22,871 cells regardless of the dataset switch
        # (Integrated / Kamath / Siletti) and every sidebar filter, so a result
        # labelled "Kamath" could be computed from Siletti cells too.
        selected &= get_filter_mask()
        indices = np.where(selected)[0]
        return col, value, indices, selection_key

    def _get_family_for_subtype(subtype_value):
        """Extract family prefix from a subtype name (e.g. 'Sox6:Tafa1' -> 'Sox6')."""
        if ":" in subtype_value:
            return subtype_value.split(":")[0]
        return subtype_value  # e.g. "Lef1" — no family match expected

    async def run_de(event):
        from statsmodels.stats.multitest import multipletests

        a_key = w["de_group_a"].value
        b_key = w["de_group_b"].value
        de_method = w["de_method"].value
        if a_key == b_key:
            de_status.object = "**Select two different groups.**"
            de_table_container.clear()
            de_volcano_container.clear()
            de_download_btn.visible = False
            return

        t0 = time.time()
        de_progress.visible = True
        de_progress.active = True
        # Uncapped DE on a large group is a real wait; block re-entry so the
        # user cannot stack jobs onto the same thread pool while it runs.
        w["de_run_button"].disabled = True
        de_table_container.clear()
        de_volcano_container.clear()

        try:
            col_a, val_a, idx_a, label_a = _resolve_de_group(a_key)
            col_b, val_b, idx_b, label_b = _resolve_de_group(b_key)

            # Auto-exclusion: if one is a subtype and the other is its parent family,
            # exclude the subtype's cells from the family group
            fam_col = "pred_family" if "pred_family" in data["obs"].columns else "true_family"
            if col_a == _gaertner_col and col_b == fam_col:
                fam_prefix = _get_family_for_subtype(val_a)
                if fam_prefix == val_b:
                    idx_b = np.setdiff1d(idx_b, idx_a)
                    label_b = f"{val_b} (family, excl. {val_a})"
            elif col_b == _gaertner_col and col_a == fam_col:
                fam_prefix = _get_family_for_subtype(val_b)
                if fam_prefix == val_a:
                    idx_a = np.setdiff1d(idx_a, idx_b)
                    label_a = f"{val_a} (family, excl. {val_b})"

            if len(idx_a) == 0 or len(idx_b) == 0:
                de_status.object = (
                    f"**Error:** Group A has {len(idx_a)} cells, "
                    f"Group B has {len(idx_b)} cells. Need >0 in both."
                )
                return

            X = data.get("X_counts", data["adata"].X)
            if de_method == "Pseudobulk":
                rep_col = w["de_pseudobulk_by"].value
                if rep_col == "N/A" or rep_col not in data["obs"].columns:
                    de_status.object = "**Pseudobulk DE needs a sample or donor column.**"
                    return
            else:
                rep_col = None

            de_status.object = (
                f"*Running DE: {label_a} ({len(idx_a):,} cells) vs "
                f"{label_b} ({len(idx_b):,} cells)...*"
            )

            def _compute():
                """Gene filter + statistical test on EVERY selected cell.

                There is no cell cap. Capping used to equalise the two group
                sizes, which cost the larger group most of its power and so
                biased the up-regulated and down-regulated gene counts against
                each other -- the two directions are reported separately in ORA,
                so that asymmetry was not something a reader could correct for.
                Runs in a worker thread (see ``_off_loop``); touches no widgets.
                """
                Xa_sp = X[idx_a]
                Xb_sp = X[idx_b]

                # Pre-filter genes before DE testing (standard approach):
                # 1. Detection: gene expressed in >=10% of cells in at least one group
                # 2. Mean expression: average count > 0.1 in at least one group
                # This filtering happens BEFORE statistical testing, not before GSEA.
                pct_a_all = np.asarray((Xa_sp > 0).mean(axis=0)).flatten()
                pct_b_all = np.asarray((Xb_sp > 0).mean(axis=0)).flatten()
                mean_a_all = np.asarray(Xa_sp.mean(axis=0)).flatten()
                mean_b_all = np.asarray(Xb_sp.mean(axis=0)).flatten()
                gene_mask = (
                    ((pct_a_all >= 0.10) | (pct_b_all >= 0.10))
                    & ((mean_a_all > 0.1) | (mean_b_all > 0.1))
                )
                gene_idx = np.where(gene_mask)[0]
                if len(gene_idx) == 0:
                    return None

                extra_cols = {}
                if de_method == "Pseudobulk":
                    # pseudobulk DESeq2 Wald: 'score' = Wald stat (LFC/lfcSE), the
                    # canonical GSEA ranking statistic (run_prerank_gsea ranks by it).
                    pb = pseudobulk_deseq2_wald(
                        X, data["obs"], idx_a, idx_b, gene_idx, rep_col)
                    log2fc = pb["log2fc"]
                    pvals = pb["pval"]
                    scores = pb["score"]
                    extra_cols["n_bulk_A"] = pb["n_bulk_a"]
                    extra_cols["n_bulk_B"] = pb["n_bulk_b"]
                    method_text = (
                        f"pseudobulk DESeq2 Wald ({pb.get('design', 'paired')}) by "
                        f"{rep_col}, {pb['n_bulk_a']} vs {pb['n_bulk_b']} replicates")
                else:
                    # ``return_scores=True`` pulls the Wilcoxon z-statistic from
                    # scanpy — the signed rank statistic GSEA falls back to when no
                    # replicate column is available (pseudobulk-DESeq2 Wald preferred).
                    mean_a, mean_b, pvals, scores = sparse_wilcoxon_de(
                        Xa_sp, Xb_sp, gene_idx, return_scores=True)
                    # log2FC on CP10K-normalised means, NOT raw-count means:
                    # raw means make any depth difference between the groups look
                    # like a fold change. Xa_sp/Xb_sp are cell-subset but FULL-gene,
                    # so normalise on the true library size, then select genes.
                    log2fc = np.log2(
                        (cp10k_gene_means(Xa_sp)[gene_idx] + 1.0)
                        / (cp10k_gene_means(Xb_sp)[gene_idx] + 1.0))
                    method_text = "canonical Wilcoxon rank-sum via scanpy, BH FDR"
                _, pvals_adj, _, _ = multipletests(pvals, method="fdr_bh")
                return {
                    "gene_idx": gene_idx, "pct_a_all": pct_a_all,
                    "pct_b_all": pct_b_all, "log2fc": log2fc, "pvals": pvals,
                    "pvals_adj": pvals_adj, "scores": scores,
                    "extra_cols": extra_cols, "method_text": method_text,
                }

            computed = await _off_loop(_compute)
            if computed is None:
                de_status.object = "**No genes passed the DE expression filters.**"
                return
            gene_idx = computed["gene_idx"]
            n_test = len(gene_idx)
            pct_a_all = computed["pct_a_all"]
            pct_b_all = computed["pct_b_all"]
            log2fc = computed["log2fc"]
            pvals = computed["pvals"]
            pvals_adj = computed["pvals_adj"]
            scores = computed["scores"]
            extra_cols = computed["extra_cols"]
            method_text = computed["method_text"]

            gene_names_arr = np.array(data["gene_names"])

            # Full DE results (all tested genes) — saved for GSEA
            # Use short column names so Tabulator renders correctly on narrow screens
            de_payload = {
                "gene": gene_names_arr[gene_idx],
                "log2FC": log2fc,
                "pct_A": pct_a_all[gene_idx],
                "pct_B": pct_b_all[gene_idx],
                "pval": pvals,
                "padj": pvals_adj,
                "score": scores,
            }
            de_payload.update(extra_cols)
            de_df_full = pd.DataFrame(de_payload).sort_values("padj")
            _last_de_full["df"] = de_df_full.reset_index(drop=True)
            _rank_stat = "Wald" if de_method == "Pseudobulk" else "Wilcoxon-z"
            _last_de_full["gene_universe_label"] = (
                f"{n_test:,} {_rank_stat}-ranked genes "
                "(>=10% detection in either group)")
            _last_de_full["method"] = de_method

            # Top 50 for display
            de_df = de_df_full.head(50).reset_index(drop=True).copy()
            for col in ("log2FC", "pct_A", "pct_B", "score"):
                if col in de_df.columns:
                    de_df[col] = de_df[col].round(3)
            _last_de_df["df"] = de_df

            elapsed = time.time() - t0
            de_status.object = (
                f"**{label_a} vs {label_b}** - {n_test:,} genes tested in {elapsed:.1f}s "
                f"({method_text})"
            )
            de_table_container.clear()
            de_table = pn.widgets.Tabulator(
                de_df, pagination="local", page_size=15,
                sizing_mode="stretch_width", height=280,
            )
            def _on_de_click(click_event):
                if click_event.column == "gene" and click_event.value:
                    w["gene_input"].value = str(click_event.value)
                    w["color_mode"].value = "Gene"
            de_table.on_click(_on_de_click)
            de_table_container.append(de_table)
            de_download_btn.visible = True  # results exist → offer download

            # Volcano plot
            volcano_fig = build_volcano_figure(de_df_full, label_a, label_b)
            if volcano_fig:
                de_volcano_container.clear()
                de_volcano_container.append(
                    pn.pane.Plotly(volcano_fig, sizing_mode="stretch_width", min_height=350)
                )

            # Auto-trigger GSEA if enabled
            if hasattr(w.get("gsea_auto_run", None), "value") and w["gsea_auto_run"].value:
                await _run_gsea(None)

        except Exception as e:
            de_status.object = f"**DE Error:** {e}"
        finally:
            de_progress.active = False
            de_progress.visible = False
            w["de_run_button"].disabled = False

    w["de_run_button"].on_click(run_de)

    # -----------------------------------------------------------------------
    # GSEA enrichment callback
    # -----------------------------------------------------------------------
    gsea_progress = pn.indicators.Progress(
        name="GSEA Progress", active=False, bar_color="warning",
        width=300, visible=False,
    )
    gsea_status = pn.pane.Markdown("*Run DE first, then GSEA will auto-run (or click Run GSEA).*")
    gsea_table_container = pn.Column(sizing_mode="stretch_width")
    _last_gsea_library = {"name": None}

    async def _run_gsea(event):
        de_full = _last_de_full.get("df")
        if de_full is None or de_full.empty:
            gsea_status.object = "**No DE results available.** Run DE first."
            return

        library_name = w["gsea_library"].value
        _last_gsea_library["name"] = library_name

        # v3: method is an EXPLICIT user choice (no silent switching based on
        # library size). organism is also explicit; library set is validated
        # against organism inside the analysis function.
        method_choice = w["gsea_method"].value
        organism = w["gsea_organism"].value
        use_ora = "ORA" in method_choice
        gene_universe_label = (
            _last_de_full.get("gene_universe_label")
            or f"{len(de_full):,} log2FC-ranked genes")
        universe_term = "background" if use_ora else "ranked input"

        gsea_progress.visible = True
        gsea_progress.active = True
        w["gsea_run_button"].disabled = True
        gsea_table_container.clear()
        method_label = "ORA (Fisher's exact)" if use_ora else "Prerank GSEA"
        gsea_status.object = (
            f"*Running canonical **{method_label}** ({organism}) against "
            f"{library_name}; {universe_term}: {gene_universe_label}...*")

        try:
            t0 = time.time()
            # Off the IOLoop: a 1,000-permutation prerank over ~1,300 gene sets
            # takes long enough to stall the websocket heartbeat if run inline.
            if use_ora:
                enrichment_df = await _off_loop(lambda: run_ora_enrichment(
                    de_full, library_name, organism=organism, direction="both"))
            else:
                enrichment_df = await _off_loop(lambda: run_prerank_gsea(
                    de_full, library_name, organism=organism))
            elapsed = time.time() - t0

            if enrichment_df is None or enrichment_df.empty:
                gsea_status.object = (
                    f"**No enriched terms** found in {library_name} ({elapsed:.1f}s). "
                    f"{universe_term.title()}: {gene_universe_label}. "
                    "Try a different gene set library or a larger/different DE comparison."
                )
                return

            # Select display columns based on method (v3: ORA now reports
            # both up- and down-regulated branches with a `direction` column).
            if use_ora:
                candidate_cols = ["Term", "direction", "Overlap",
                                  "adj p-val", "p-value", "significant",
                                  "Genes"]
            else:
                candidate_cols = ["Term", "NES", "FDR q-val", "NOM p-val",
                                  "significant", "Lead_genes"]
            display_cols = [c for c in candidate_cols if c in enrichment_df.columns]
            if not display_cols:
                display_cols = enrichment_df.columns.tolist()

            display_df = enrichment_df[display_cols].copy()
            # Round numeric columns
            for col in display_df.columns:
                if display_df[col].dtype in ("float64", "float32"):
                    display_df[col] = display_df[col].round(4)

            n_terms = len(display_df)
            n_sig = int(enrichment_df.attrs.get("n_significant", n_terms))
            n_tested_sets = enrichment_df.attrs.get("n_gene_sets_tested")
            n_input_sets = enrichment_df.attrs.get("n_gene_sets_input")
            fdr_label = "adj p < 0.05" if use_ora else "FDR < 0.05"
            set_count_text = ""
            if n_tested_sets is not None and n_input_sets is not None:
                set_count_text = (
                    f" Searched {n_input_sets:,} loaded gene sets; "
                    f"{n_tested_sets:,} passed size/background filters.")
            gsea_status.object = (
                f"**{n_sig} significant gene sets** ({fdr_label}); showing "
                f"{n_terms} results from {library_name} in {elapsed:.1f}s using "
                f"{universe_term}: {gene_universe_label}.{set_count_text} "
                "Click a term to color UMAP by its gene set score."
            )

            gsea_table = pn.widgets.Tabulator(
                display_df, pagination="local", page_size=15,
                sizing_mode="stretch_width", height=280,
            )

            # Click a term -> color plot by that gene set's score
            def _on_gsea_click(event):
                term_col = "Term" if "Term" in display_df.columns else display_df.columns[0]
                if event.column == term_col:
                    term = event.value
                    lib_name = _last_gsea_library.get("name", w["gsea_library"].value)
                    org = w["gsea_organism"].value  # v3: explicit organism
                    genes = get_gene_set_genes_from_library(
                        term, lib_name, organism=org)
                    if genes:
                        w["gene_set_input"].value = ", ".join(genes)
                        w["color_mode"].value = "Gene Set"
                    else:
                        gsea_status.object = f"*Could not retrieve genes for '{term}'.*"

            gsea_table.on_click(_on_gsea_click)
            gsea_table_container.clear()
            gsea_table_container.append(gsea_table)

        except Exception as e:
            gsea_status.object = f"**GSEA Error:** {e}"
        finally:
            gsea_progress.active = False
            gsea_progress.visible = False
            w["gsea_run_button"].disabled = False

    w["gsea_run_button"].on_click(_run_gsea)

    # -----------------------------------------------------------------------
    # Violin plot (reactive to gene input, filters, and shared grouping)
    # -----------------------------------------------------------------------
    @pn.depends(
        w["gene_input"], w["log_transform"], w["cluster_grouping"],
        w["subtype_filter"], w["sample_filter"], w["group_filter"],
    )
    def update_violin(gene_a, log_xform_val, grouping_display,
                      subtypes, samples, groups):
        if not gene_a:
            return pn.pane.Markdown("*Type a gene name in the sidebar to see the violin plot.*")
        scale_val = log_xform_val
        if scale_val == "Imputed":
            expr = get_alra_expression(gene_a)
        else:
            expr = get_gene_expression(gene_a)
        if expr is None:
            return pn.pane.Markdown(f"**Gene '{gene_a}' not found.**")
        mask = get_filter_mask()
        use_log = (scale_val == "Normalized")
        scale_label = "ALRA" if scale_val == "Imputed" else None
        # Generic-mode: resolve to whatever obs column cfg says this
        # grouping maps to. Falls back to DopaBase canon when cfg is None.
        group_vals = _resolve_grouping_vals(grouping_display, mask)
        fig = build_violin_figure(
            expr[mask], group_vals, gene_a,
            log_xform=use_log, scale_label=scale_label,
            color_map=_resolve_grouping_palette(grouping_display),
        )
        if fig is None:
            return pn.pane.Markdown("*No data to display.*")
        return pn.pane.Plotly(fig, sizing_mode="stretch_width", min_height=350)

    # -----------------------------------------------------------------------
    # Gene correlation (reactive to both gene inputs + grouping mode)
    # -----------------------------------------------------------------------
    @pn.depends(
        w["gene_input"], w["gene_input_b"], w["log_transform"],
        w["corr_grouping"],
        w["subtype_filter"], w["sample_filter"], w["group_filter"],
    )
    def update_gene_correlation(gene_a, gene_b, log_xform_val, grouping,
                                subtypes, samples, groups):
        ga = (gene_a or "").strip()
        gb = (gene_b or "").strip()
        if not ga or not gb:
            return pn.pane.Markdown("*Enter Gene A and Gene B in the sidebar to see the correlation plot.*")
        scale_val = log_xform_val
        if scale_val == "Imputed":
            expr_a = get_alra_expression(ga)
            expr_b = get_alra_expression(gb)
        else:
            expr_a = get_gene_expression(ga)
            expr_b = get_gene_expression(gb)
        if expr_a is None:
            return pn.pane.Markdown(f"**Gene '{ga}' not found.**")
        if expr_b is None:
            return pn.pane.Markdown(f"**Gene '{gb}' not found.**")
        use_log = (scale_val == "Normalized")
        scale_label = "ALRA" if scale_val == "Imputed" else None
        mask = get_filter_mask()

        # Generic-mode resolver: maps any sidebar grouping (cfg's display
        # name or DopaBase legacy label) to obs column + palette.
        group_labels = _resolve_grouping_vals(grouping, mask)
        color_map = _resolve_grouping_palette(grouping)

        fig = build_gene_correlation_figure(
            expr_a[mask], expr_b[mask], ga, gb,
            group_labels, color_map, log_xform=use_log,
            scale_label=scale_label,
        )
        if fig is None:
            return pn.pane.Markdown("*No data to display.*")
        return pn.pane.Plotly(fig, sizing_mode="stretch_width", min_height=420)

    # -----------------------------------------------------------------------
    # Composition bar chart
    # -----------------------------------------------------------------------
    # Pre-compute sample values array for composition (plain numpy, not
    # Categorical). Generic-mode: pick the first cfg.sample_columns entry
    # before falling back to DopaBase's hardcoded "sample" column.
    _sample_col_comp = None
    if cfg is not None and cfg.sample_columns:
        for c in cfg.sample_columns:
            if c in data["obs"].columns:
                _sample_col_comp = c
                break
    if _sample_col_comp is None:
        for c in ("sample", "orig.ident", "donor", "donor_label"):
            if c in data["obs"].columns:
                _sample_col_comp = c
                break
    _all_sample_vals = (np.asarray(data["obs"][_sample_col_comp].values, dtype=str)
                        if _sample_col_comp is not None else None)

    # Composition follows its own picker (HMoE / Integrated / ground truth),
    # not the sidebar grouping. Falls back to the synced legacy widget when the
    # dataset has no cfg.cluster_groupings.
    _comp_w = w.get("comp_grouping_choice") or w["comp_grouping"]
    @pn.depends(_comp_w, w["subtype_filter"], w["sample_filter"], w["group_filter"])
    def update_composition(grouping, subtypes, samples, groups):
        if _all_sample_vals is None:
            return pn.pane.Markdown("*Sample column not available.*")
        mask = get_filter_mask()
        labels = _resolve_grouping_vals(grouping, mask)
        cmap = _resolve_grouping_palette(grouping)
        fig = build_composition_figure(labels, _all_sample_vals[mask], color_map=cmap)
        if fig is None:
            return pn.pane.Markdown("*Sample column not available.*")
        return pn.pane.Plotly(fig, sizing_mode="stretch_width", min_height=350)

    # -----------------------------------------------------------------------
    # Probability heatmap (cluster cross-tabulation). Rows = active
    # grouping (sidebar `cluster_grouping`); columns stay paired
    # (Gaertner vs Yaghmaeian by default; K-means as rows compared
    # against the other two side-by-side).
    # -----------------------------------------------------------------------
    @pn.depends(
        w["crosstab_row_group"], w["crosstab_col_group"],
        w["subtype_filter"], w["sample_filter"], w["group_filter"],
    )
    def update_probabilities(row_grouping, col_grouping, subtypes, samples, groups):
        # The user explicitly picks BOTH axes (rows + columns) from the three
        # groupings, instead of an auto-paired partner.
        mask = get_filter_mask()
        row_vals = _resolve_grouping_vals(row_grouping, mask)
        col_vals = _resolve_grouping_vals(col_grouping, mask)
        # Generic mode: the grouping value is already the cfg display_name, so it
        # labels itself. DopaBase credits its terse trio.
        _xt_disp = {"K-means": "Consensus", "Gaertner": "Gaertner and Oram",
                    "Yaghmaeian": "Yaghmaeian"}
        fig = build_probability_heatmap(
            row_vals, col_vals,
            row_label=_xt_disp.get(row_grouping, str(row_grouping)),
            col_label=_xt_disp.get(col_grouping, str(col_grouping)))
        if fig is None:
            return pn.pane.Markdown("*Could not build cross-tabulation.*")
        return pn.pane.Plotly(fig, sizing_mode="stretch_width", min_height=400)

    # -----------------------------------------------------------------------
    # Summary stats
    # -----------------------------------------------------------------------
    @pn.depends(
        w["color_mode"], w["gene_input"], w["gene_input_b"],
        w["purity_metric"],
        w["subtype_filter"], w["sample_filter"], w["group_filter"],
    )
    def update_summary(mode, gene_a, gene_b, purity_ref, subtypes, samples, groups):
        mask = get_filter_mask()
        n = mask.sum()

        if n == 0:
            return pn.pane.Markdown(
                "*No cells in current selection.*",
                styles={"font-size": "12px"})

        lines = [f"**Cells shown:** {n:,} / {data['n_cells']:,}"]

        if mode == "Gene" and gene_a:
            expr = get_gene_expression(gene_a)
            if expr is not None:
                expr = expr[mask]
                pct_expr = 100 * (expr > 0).sum() / n
                lines.append(
                    f"**{gene_a}:** {pct_expr:.1f}% expressing, "
                    f"mean={expr.mean():.2f}, max={expr.max():.0f}"
                )

        elif mode == "Co-expression" and gene_a and gene_b:
            for g in [gene_a, gene_b]:
                expr = get_gene_expression(g)
                if expr is not None:
                    expr = expr[mask]
                    pct_expr = 100 * (expr > 0).sum() / n
                    lines.append(
                        f"**{g}:** {pct_expr:.1f}% expressing, mean={expr.mean():.2f}"
                    )

        fam_masked = _all_family_vals[mask]
        if fam_masked is not None and len(fam_masked) > 0:
            unique_fam, fam_counts = np.unique(fam_masked, return_counts=True)
            fam_parts = [f"{f}: {c:,}" for f, c in zip(unique_fam, fam_counts)]
            lines.append(f"**Families:** {' | '.join(fam_parts)}")

        return pn.pane.Markdown("\n\n".join(lines), styles={"font-size": "12px"})

    # -----------------------------------------------------------------------
    # Gene input: fire on exact match when user types and clicks away (blur/Enter)
    # Watches value_input (fires on every keystroke); sets value only on exact match.
    # This means typing "Sox6" triggers the plot without needing to click the dropdown.
    # -----------------------------------------------------------------------
    _gene_names_lower = data["gene_names_lower"]  # dict: lowercase gene → index
    _gene_names_list = data["gene_names"]

    def _sync_gene_b_visibility(event=None):
        mode = w["color_mode"].value
        # gene_input_b visibility is owned by the layout watcher (_sync_geneb_visible):
        # it depends on the active bottom tab / expression view too, so a second gene
        # box does not appear on single-gene views (Gene Violin, Dotplot). Here we only
        # manage the colorscale picker.
        # A 1-D colorscale cannot apply to the bivariate Co-expression blend
        # (red=A / blue=B / magenta=both), so hide the gene_colorscale picker
        # in that mode; the 2x2 bivariate key in the right rail is the guide.
        w["gene_colorscale"].visible = (mode != "Co-expression")

    def _sync_gene_a(event):
        val = (event.new or "").strip()
        if len(val) >= 2:
            idx = _gene_names_lower.get(val.lower())
            if idx is not None:
                proper = _gene_names_list[idx]
                if w["gene_input"].value != proper:
                    w["gene_input"].value = proper
                # Auto-switch color mode when a valid gene is typed
                gene_b_valid = bool(_gene_names_lower.get((w["gene_input_b"].value or "").lower()))
                next_mode = _color_mode_after_gene_a_sync(
                    w["color_mode"].value, gene_b_valid)
                if w["color_mode"].value != next_mode:
                    w["color_mode"].value = next_mode

    def _sync_gene_b(event):
        val = (event.new or "").strip()
        if not val:
            # Cleared the second gene -> drop back to single-gene expression.
            if w["color_mode"].value == "Co-expression":
                w["color_mode"].value = "Gene"
            return
        if len(val) >= 2:
            idx = _gene_names_lower.get(val.lower())
            if idx is not None:
                proper = _gene_names_list[idx]
                if w["gene_input_b"].value != proper:
                    w["gene_input_b"].value = proper
                # Auto-switch to Co-expression when both genes are valid
                gene_a_valid = bool(_gene_names_lower.get((w["gene_input"].value or "").lower()))
                if gene_a_valid and w["color_mode"].value != "Co-expression":
                    w["color_mode"].value = "Co-expression"

    w["gene_input"].param.watch(_sync_gene_a, "value_input")
    w["gene_input_b"].param.watch(_sync_gene_b, "value_input")
    w["color_mode"].param.watch(_sync_gene_b_visibility, "value")
    _sync_gene_b_visibility()

    # -----------------------------------------------------------------------
    # CSV export of filtered cells
    # -----------------------------------------------------------------------
    def _export_filtered_csv():
        mask = get_filter_mask()
        obs = data["obs"][mask]
        key_cols = [c for c in obs.columns if not c.startswith("prob_")]
        buf = io.StringIO()
        obs[key_cols].to_csv(buf)
        buf.seek(0)
        return buf

    export_csv_btn = pn.widgets.FileDownload(
        callback=_export_filtered_csv,
        filename="m2h_filtered_cells.csv",
        button_type="success",
        label="Export Filtered Cells (CSV)",
        width=220,
    )

    # -----------------------------------------------------------------------
    # scDRS stratified analysis: compare scores between gene+/- populations
    # -----------------------------------------------------------------------
    scdrs_split_container = pn.Column(
        pn.pane.Markdown("*Select a trait and grouping, then click Run.*",
                         styles={"color": "#888", "font-size": "13px"}),
        sizing_mode="stretch_width",
    )

    def _sync_scdrs_split_gene_visibility(event=None):
        mode = _canonical_scdrs_grouping(w["scdrs_split_mode"].value)
        gene_mode = _scdrs_split_uses_gene_inputs(mode)
        two_gene = _scdrs_split_uses_gene_b(
            mode, w["scdrs_split_gene_mode"].value)
        w["scdrs_split_gene_mode"].visible = gene_mode
        w["scdrs_split_gene_a"].visible = gene_mode
        w["scdrs_split_gene_b"].visible = two_gene
        if not two_gene and (w["scdrs_split_gene_b"].value or ""):
            w["scdrs_split_gene_b"].value = ""

    def _run_scdrs_split(event):
        def _err(msg):
            scdrs_split_container.clear()
            scdrs_split_container.append(pn.pane.Markdown(msg))

        trait = w["scdrs_split_trait"].value
        mode = _canonical_scdrs_grouping(w["scdrs_split_mode"].value)
        z_col = f"scdrs_{trait}_zscore"
        norm_col = f"scdrs_{trait}_norm_score"
        col_name = z_col if z_col in data["obs"].columns else norm_col
        if col_name not in data["obs"].columns:
            return _err(f"**scDRS scores not found for trait '{trait}'.**")

        obs = data["obs"]
        mask = get_filter_mask()
        scores_all = obs[col_name].values[mask].astype(float)
        scored_mask = ~np.isnan(scores_all)          # cells with real scDRS scores
        scores = scores_all[scored_mask]
        trait_name = trait_display(cfg).get(trait, trait)
        score_label = ("scDRS z-score" if col_name.endswith("_zscore")
                       else "scDRS norm_score")

        # Build comparison groups as (label, scores, n, color). The scDRS tab
        # stratifies by ARBITRARY groupings: a gene (or gene-vs-gene), the family,
        # or the subtype — all reduce to "split the cells, compare the score".
        group_data = []
        if mode == "Family" and "pred_family" in obs.columns:
            labels = obs["pred_family"].values[mask][scored_mask].astype(str)
            order = [g for g in pd.unique(labels)]
            for g in order:
                gm = labels == g
                if gm.sum():
                    group_data.append((g, scores[gm], int(gm.sum()),
                                       FAMILY_COLORS.get(g, "#888888")))
            title_text = f"{trait_name} by family"
        elif _is_grouping_value(mode):
            labels = _resolve_grouping_vals(mode, mask)[scored_mask]
            color_map = _resolve_grouping_palette(mode)
            uniq = list(pd.unique(labels))
            gmean = {g: float(np.nanmean(scores[labels == g])) for g in uniq}
            for g in sorted(uniq, key=lambda x: -gmean[x]):  # most→least relevant
                gm = labels == g
                if gm.sum():
                    group_data.append((g, scores[gm], int(gm.sum()),
                                       color_map.get(str(g), "#7d8aa0")))
            title_text = f"{trait_name} by {_scdrs_group_label(mode)}"
        else:  # Gene
            gene_a = (w["scdrs_split_gene_a"].value or "").strip()
            gene_b = _active_scdrs_split_gene_b(
                mode, w["scdrs_split_gene_b"].value,
                w["scdrs_split_gene_mode"].value)
            if not gene_a:
                return _err("**Enter Gene A (Stratify by = Gene).**")
            expr_a = get_gene_expression(gene_a)
            if expr_a is None:
                return _err(f"**Gene '{gene_a}' not found.**")
            ea = expr_a[mask][scored_mask]
            # HIGH vs LOW split (median-of-expressing): on raw counts a >0 split
            # just captures dropout, not high/low. Threshold = median over cells
            # with expr>0; "high" = expr >= thr, "low" = expr < thr (zeros → low).
            def _hi_lo(e):
                pos = e[e > 0]
                thr = float(np.median(pos)) if pos.size else 0.0
                return e >= thr  # boolean: True = high
            if gene_b:
                expr_b = get_gene_expression(gene_b)
                if expr_b is None:
                    return _err(f"**Gene '{gene_b}' not found.**")
                eb = expr_b[mask][scored_mask]
                # 2x2 interaction: the four high/low combinations of the two
                # genes, with pairwise stats for every pair (the table prints
                # all six).
                a_hi, b_hi = _hi_lo(ea), _hi_lo(eb)
                pairs = [(f"{gene_a} high / {gene_b} low", a_hi & ~b_hi, "#c0392b"),
                         (f"{gene_a} high / {gene_b} high", a_hi & b_hi, "#e67e22"),
                         (f"{gene_a} low / {gene_b} low", ~a_hi & ~b_hi, "#7f8c8d"),
                         (f"{gene_a} low / {gene_b} high", ~a_hi & b_hi, "#2980b9")]
                title_text = f"{trait_name} stratified by {gene_a} high/low × {gene_b} high/low"
            else:
                a_hi = _hi_lo(ea)
                pairs = [(f"{gene_a} high", a_hi, "#c0392b"),
                         (f"{gene_a} low", ~a_hi, "#2980b9")]
                title_text = f"{trait_name} stratified by {gene_a} high/low"
            # Order groups so the most disease-relevant extreme (highest mean
            # scDRS) is leftmost, matching the family/subtype branches.
            cand = [(label, scores[gm], int(gm.sum()), color)
                    for label, gm, color in pairs if gm.sum()]
            cand.sort(key=lambda t: -float(np.nanmean(t[1])))
            group_data.extend(cand)

        if len(group_data) < 2:
            return _err("**Need at least two non-empty groups to compare.**")

        fig, stat_rows, fig_height = _build_scdrs_stratified_plot(
            group_data, title_text, score_label)

        scdrs_split_container.clear()
        scdrs_split_container.append(
            pn.pane.Plotly(fig, sizing_mode="stretch_width",
                           min_height=fig_height + 20,
                           config={"displayModeBar": False}))
        if stat_rows:
            scdrs_split_container.append(pn.widgets.Tabulator(
                pd.DataFrame(stat_rows), sizing_mode="stretch_width",
                height=min(360, 35 + 28 * len(stat_rows)), show_index=False,
                disabled=True,
                configuration={"columnDefaults": {"headerSort": False}}))

    w["scdrs_split_run"].on_click(_run_scdrs_split)
    w["scdrs_split_mode"].param.watch(_sync_scdrs_split_gene_visibility, "value")
    w["scdrs_split_gene_mode"].param.watch(
        _sync_scdrs_split_gene_visibility, "value")
    _sync_scdrs_split_gene_visibility()

    return {
        "hover_label_lists": data["hover_label_lists"],
        "plot_container": plot_container,
        "merfish_brain_col": _merfish_brain_col,
        "merfish_legend": _merfish_legend,
        "update_info": update_info,
        "update_marker_table": update_marker_table,
        "update_violin": update_violin,
        "update_gene_correlation": update_gene_correlation,
        "update_composition": update_composition,
        "update_probabilities": update_probabilities,
        "update_summary": update_summary,
        "de_progress": de_progress,
        "de_status": de_status,
        "de_table_container": de_table_container,
        "de_volcano_container": de_volcano_container,
        "de_download_btn": de_download_btn,
        "gsea_progress": gsea_progress,
        "gsea_status": gsea_status,
        "gsea_table_container": gsea_table_container,
        "export_csv_btn": export_csv_btn,
        "scdrs_split_container": scdrs_split_container,
        "brain_guide": _brain_guide_col,
        "_brain_publish_guide": _publish_brain_guide,
    }
