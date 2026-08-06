"""Plot builders: 3D/2D scatter, co-expression colors, legends."""

import numpy as np
import plotly.graph_objects as go

from .constants import ATLAS_PLOT_HEIGHT, GENE_COLORSCALE

# Consistent font stack for all Plotly figures
PLOTLY_FONT = "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"

# ---------------------------------------------------------------------------
# Vectorized uint8 RGB → hex string conversion (~10x faster than Python loop)
# ---------------------------------------------------------------------------
_HEX_LUT = np.array([f'{i:02x}' for i in range(256)])


def rgb_to_hex(packed):
    """Convert (N, 3) uint8 array to list of '#rrggbb' hex strings.

    Uses numpy LUT + vectorized char operations instead of a Python loop.
    """
    h = _HEX_LUT[packed.ravel()].reshape(-1, 3)
    return np.char.add(
        '#', np.char.add(h[:, 0], np.char.add(h[:, 1], h[:, 2]))
    ).tolist()


def _clamp_range(values):
    """Compute robust cmin/cmax from 2nd/98th percentile with edge-case guards."""
    if len(values) == 0:
        return 0.0, 1.0
    vmin = float(np.nanpercentile(values, 2))
    vmax = float(np.nanpercentile(values, 98))
    if vmin == vmax:
        vmin = float(np.nanmin(values))
        vmax = float(np.nanmax(values))
        if vmin == vmax:
            vmax = vmin + 1.0
    return vmin, vmax


def _scene_axis_ranges(coords, pad_frac=0.04):
    """Return fixed 3D scene ranges for the supplied UMAP coordinates."""
    ranges = []
    for i in range(3):
        vals = np.asarray(coords[:, i], dtype=float)
        vals = vals[np.isfinite(vals)]
        if vals.size == 0:
            ranges.append([-1.0, 1.0])
            continue
        lo = float(np.min(vals))
        hi = float(np.max(vals))
        span = hi - lo
        pad = span * pad_frac if span > 0 else 1.0
        ranges.append([lo - pad, hi + pad])
    return tuple(ranges)


def _apply_scene_axis_ranges(scene, axis_ranges):
    if axis_ranges is None:
        return
    for axis_name, axis_range in zip(("xaxis", "yaxis", "zaxis"), axis_ranges):
        axis = dict(scene.get(axis_name, {}))
        axis["range"] = [float(axis_range[0]), float(axis_range[1])]
        axis["autorange"] = False
        scene[axis_name] = axis


def _scene_aspectratio_from_ranges(axis_ranges):
    if axis_ranges is None:
        return None
    spans = []
    for axis_range in axis_ranges:
        try:
            lo, hi = float(axis_range[0]), float(axis_range[1])
        except (TypeError, ValueError, IndexError):
            return None
        span = max(hi - lo, 1e-9)
        spans.append(span)
    max_span = max(spans) if spans else 1.0
    return {
        key: float(max(span / max_span, 0.05))
        for key, span in zip(("x", "y", "z"), spans)
    }


def _coexpression_legend_traces(gene_a="Gene A", gene_b="Gene B", mode_3d=True):
    """Return a list of trace dicts for the co-expression color legend.
    Returns dicts (not go.Scatter3d/Scattergl objects) to skip Plotly's
    per-attribute Python validation — the figure builders all return
    plain dicts now to avoid the O(N) validation cost on the main trace
    (3.1 s → ~0 ms for 58k points)."""
    legend_items = [
        (f"{gene_a} (high)", "rgb(230,30,30)"),
        (f"{gene_b} (high)", "rgb(30,30,230)"),
        ("Both high", "rgb(200,30,200)"),
        ("Neither", "rgb(210,210,210)"),
    ]
    out = []
    for label, color in legend_items:
        coord_kw = (dict(x=[None], y=[None], z=[None]) if mode_3d
                    else dict(x=[None], y=[None]))
        out.append(dict(
            type="scatter3d" if mode_3d else "scattergl",
            **coord_kw,
            mode="markers",
            marker=dict(size=8, color=color),
            name=label,
            showlegend=True,
        ))
    return out


def build_3d_scatter(
    coords,
    color_values,
    color_label,
    rgb_colors=None,
    colorscale="Viridis",
    point_size=1.5,
    opacity=0.7,
    hover_text=None,
    camera=None,
    coexpression_genes=None,
    customdata=None,
    hovertemplate_override=None,
    hoverinfo_mode=None,
    cmin=None,
    cmax=None,
    legend_entries=None,
    axis_ranges=None,
):
    """Build a Plotly 3D scatter figure."""
    _axis_common = dict(
        showgrid=True,
        showticklabels=True,
        gridcolor="#eaeaea",
        tickfont=dict(size=9, family=PLOTLY_FONT),
        backgroundcolor="rgba(0,0,0,0)",
        showspikes=True,
        spikecolor="#999999",
        spikethickness=1,
    )

    def _axis_layout(title_text):
        axis = dict(_axis_common)
        axis["title"] = dict(
            text=title_text,
            font=dict(size=11, family=PLOTLY_FONT),
        )
        return axis

    layout = dict(
        scene=dict(
            xaxis=_axis_layout("UMAP 1"),
            yaxis=_axis_layout("UMAP 2"),
            zaxis=_axis_layout("UMAP 3"),
            domain=dict(x=[0, 1], y=[0, 1]),
            aspectmode="data",
            # Orbital drag mode: cursor drags rotate the cells around the
            # scene's center point (vs. Plotly's default "turntable" which
            # is constrained to one axis). Feels more natural for browsing
            # high-D embeddings — every direction maps directly to a tilt.
            dragmode="orbit",
            # Persist the 3D CAMERA across data/layout updates the same way
            # layout.uirevision persists 2D zoom/pan. Without a scene-level
            # uirevision, hiding/showing a subtype via the legend (an in-place
            # data update) resets the camera to the default framing. Callbacks
            # override BOTH layout.uirevision and scene.uirevision to the same
            # per-view string so switching view/umap still reframes.
            uirevision="constant",
        ),
        # Reserve right margin for the in-figure legend ONLY when there is one
        # (UMAP-only / continuous colorbar). In Shared mode the legend lives in
        # a separate column, so r≈0 lets the 3D scene fill its pane instead of
        # being shoved left by empty reserved space.
        margin=dict(l=0,
                    r=(60 if (legend_entries or color_values is not None) else 0),
                    t=0, b=0, pad=0, autoexpand=False),
        height=ATLAS_PLOT_HEIGHT,
        template="plotly_white",
        font=dict(family=PLOTLY_FONT),
        legend=dict(
            itemsizing="constant",
            font=dict(size=10, family=PLOTLY_FONT),
            bgcolor="rgba(255,255,255,0.85)",
            bordercolor="#e0e0e0",
            borderwidth=1,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        hovermode="closest",
        hoverdistance=8,
        hoverlabel=dict(namelength=-1, font_size=12),
        uirevision="constant",  # preserve camera/zoom on data updates
    )
    _apply_scene_axis_ranges(layout["scene"], axis_ranges)
    # Render the embedding box as a CUBE (equal axis lengths). UMAP/PAGA axes
    # carry no absolute scale, so the old data-proportional ("manual") aspect
    # just squashed whichever axis had the smaller span — e.g. PAGA 3D, whose
    # x-span is ~0.77 of its z-span, looked compressed. Cube keeps the cloud
    # balanced and lets it fill the pane.
    if axis_ranges is not None:
        layout["scene"]["aspectmode"] = "cube"

    if camera is not None:
        layout["scene"]["camera"] = camera

    # Helper: apply hover settings to a trace_kw dict
    def _apply_hover(kw):
        if customdata is not None:
            kw["customdata"] = customdata
        if hover_text is not None:
            kw["text"] = hover_text
        if hoverinfo_mode == "none":
            kw["hoverinfo"] = "none"
        elif hovertemplate_override:
            kw["hovertemplate"] = hovertemplate_override

    # KEY perf: build the figure as a plain dict and skip Plotly's
    # Python-level validation layer. For 58k points, go.Scatter3d +
    # go.Figure spends ~3.1 s validating per-color, per-coord — pure
    # waste because pn.pane.Plotly accepts dicts and the browser-side
    # Plotly.js does its own validation. Returning a dict drops the
    # build cost to ~0 ms.
    if rgb_colors is not None:
        trace = dict(
            type="scatter3d",
            x=coords[:, 0],
            y=coords[:, 1],
            z=coords[:, 2],
            mode="markers",
            marker=dict(size=point_size, color=rgb_colors,
                        opacity=opacity, line_width=0),
            showlegend=False,
        )
        _apply_hover(trace)
        data = [trace]
        if coexpression_genes:
            data.extend(_coexpression_legend_traces(
                *coexpression_genes, mode_3d=True))
        if legend_entries:
            for label, color, count in legend_entries:
                data.append(dict(
                    type="scatter3d",
                    x=[None], y=[None], z=[None], mode="markers",
                    marker=dict(size=6, color=color),
                    name=f"{label} ({count:,})", showlegend=True,
                ))
        return dict(data=data, layout=layout)

    if cmin is not None and cmax is not None:
        vmin, vmax = cmin, cmax
    else:
        vmin, vmax = _clamp_range(color_values)

    trace = dict(
        type="scatter3d",
        x=coords[:, 0],
        y=coords[:, 1],
        z=coords[:, 2],
        mode="markers",
        marker=dict(
            size=point_size,
            color=color_values,
            colorscale=colorscale,
            opacity=opacity,
            colorbar=dict(title=color_label, thickness=12, len=0.78,
                          y=0.5, yanchor="middle", yref="container"),
            cmin=vmin,
            cmax=vmax,
            line_width=0,
        ),
    )
    _apply_hover(trace)
    if "hoverinfo" not in trace and "hovertemplate" not in trace:
        trace["hovertemplate"] = (
            color_label + ": %{marker.color:.3f}<extra></extra>")
    return dict(data=[trace], layout=layout)


def build_2d_scatter(
    coords,
    color_values,
    color_label,
    rgb_colors=None,
    colorscale="Viridis",
    point_size=2.5,
    opacity=0.7,
    hover_text=None,
    coexpression_genes=None,
    customdata=None,
    hovertemplate_override=None,
    hoverinfo_mode=None,
    cmin=None,
    cmax=None,
    legend_entries=None,
):
    """Build a Plotly 2D scatter figure (standard UMAP view)."""
    layout = dict(
        xaxis_title="UMAP 1",
        yaxis_title="UMAP 2",
        xaxis=dict(gridcolor="#eaeaea", tickfont=dict(size=10, family=PLOTLY_FONT)),
        # scaleanchor keeps UMAP1:UMAP2 at 1:1 so non-square embeddings (e.g. a
        # narrow Siletti UMAP) keep their true shape instead of stretching to
        # fill the panel.
        yaxis=dict(gridcolor="#eaeaea", tickfont=dict(size=10, family=PLOTLY_FONT),
                   scaleanchor="x", scaleratio=1),
        margin=dict(l=50, r=20, t=0, b=40),
        height=ATLAS_PLOT_HEIGHT,
        template="plotly_white",
        font=dict(family=PLOTLY_FONT),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        uirevision="constant",  # preserve zoom/pan on data updates
        hovermode="closest",
        hoverlabel=dict(namelength=-1, font_size=12),
        legend=dict(
            itemsizing="constant",
            font=dict(size=10, family=PLOTLY_FONT),
            bgcolor="rgba(255,255,255,0.85)",
            bordercolor="#e0e0e0",
            borderwidth=1,
        ),
    )

    # Helper: apply hover settings to a trace_kw dict
    def _apply_hover(kw):
        if customdata is not None:
            kw["customdata"] = customdata
        if hover_text is not None:
            kw["text"] = hover_text
        if hoverinfo_mode == "none":
            kw["hoverinfo"] = "none"
        elif hovertemplate_override:
            kw["hovertemplate"] = hovertemplate_override

    # Equal-aspect axes — set via layout (matches go.Figure.update_yaxes)
    layout["yaxis"]["scaleanchor"] = "x"
    layout["yaxis"]["scaleratio"] = 1

    # See build_3d_scatter for the rationale: returning a plain dict
    # rather than go.Figure skips Plotly's per-trace validation, which
    # is O(N) in marker count and dominates wall time for 58k points.
    if rgb_colors is not None:
        trace = dict(
            type="scattergl",
            x=coords[:, 0],
            y=coords[:, 1],
            mode="markers",
            marker=dict(size=point_size, color=rgb_colors, opacity=opacity),
            showlegend=False,
        )
        _apply_hover(trace)
        data = [trace]
        if coexpression_genes:
            data.extend(_coexpression_legend_traces(
                *coexpression_genes, mode_3d=False))
        if legend_entries:
            for label, color, count in legend_entries:
                data.append(dict(
                    type="scattergl",
                    x=[None], y=[None], mode="markers",
                    marker=dict(size=6, color=color),
                    name=f"{label} ({count:,})", showlegend=True,
                ))
        return dict(data=data, layout=layout)

    if cmin is not None and cmax is not None:
        vmin, vmax = cmin, cmax
    else:
        vmin, vmax = _clamp_range(color_values)

    trace = dict(
        type="scattergl",
        x=coords[:, 0],
        y=coords[:, 1],
        mode="markers",
        marker=dict(
            size=point_size,
            color=color_values,
            colorscale=colorscale,
            opacity=opacity,
            colorbar=dict(title=color_label, thickness=12, len=0.78,
                          y=0.5, yanchor="middle", yref="container"),
            cmin=vmin,
            cmax=vmax,
        ),
    )
    _apply_hover(trace)
    if "hoverinfo" not in trace and "hovertemplate" not in trace:
        trace["hovertemplate"] = (
            color_label + ": %{marker.color:.3f}<extra></extra>")
    return dict(data=[trace], layout=layout)


def make_coexpression_colors(expr_a, expr_b, log_xform=True):
    """Create per-cell RGB hex colors for dual-gene co-expression.

    Red = gene A, Blue = gene B, Magenta = both, Light gray = neither.
    Vectorized for performance.
    """
    if log_xform:
        expr_a = np.log1p(expr_a)
        expr_b = np.log1p(expr_b)

    def _norm(x):
        nz = x[x > 0]
        if len(nz) == 0:
            return np.zeros_like(x)
        vmax = float(np.percentile(nz, 98))
        return np.clip(x / vmax, 0, 1) if vmax > 0 else np.zeros_like(x)

    a = _norm(expr_a)
    b = _norm(expr_b)

    base = 1.0 - np.maximum(a, b)
    r = np.clip((a * 230 + base * 210), 0, 255).astype(np.uint8)
    g = np.clip((base * 210), 0, 255).astype(np.uint8)
    b_ch = np.clip((b * 230 + base * 210), 0, 255).astype(np.uint8)

    packed = np.stack([r, g, b_ch], axis=1)  # (N, 3) uint8
    return rgb_to_hex(packed)
