"""Generic Spatial tab — renders adata.obsm['spatial'] from the MAIN
h5ad (no separate MERFISH companion file required).

Use when the lab's dataset has its own per-cell (x, y) coordinates
(Slide-seq, Visium, Stereo-seq, etc.). The MERFISH cross-modal overlay
(separate h5ad pointed to by cfg.spatial_meta.imputation_model_path) is
still available for DopaBase-style datasets.

Builds:
  - Plotly scatter of spatial coords
  - Colored by the same widgets["cluster_grouping"] the UMAP uses
  - Optional slice picker if cfg.spatial_meta.section_column is set
  - Subscribes to shared_store: tree-node clicks / DE-group subsets dim
    unselected cells in this tab
  - Publishes to shared_store: clicking a point / lasso-selecting cells
    sets the subset everywhere (UMAP + tree + composition all subset)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn
import plotly.graph_objects as go

from .v3_tabs import shared_store
from .constants import ATLAS_PLOT_HEIGHT


def _auto_palette(labels):
    """Cycle through the SAME qualitative palette as data.py uses for
    cluster_cats (see data.py:113-121), so the spatial pane and UMAP
    pane assign identical colors to identical labels at the FIRST
    cluster_grouping. Labels are sorted with digit-aware ordering to
    match data.py's _cluster_ids sort."""
    palette = [
        "#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
        "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990",
        "#dcbeff", "#9A6324", "#fffac8", "#800000", "#aaffc3",
        "#808000", "#ffd8b1", "#000075", "#a9a9a9", "#e6beff",
        "#1abc9c", "#e74c3c", "#2ecc71", "#3498db", "#9b59b6",
        "#f39c12", "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728",
    ]
    sorted_labels = sorted(
        {str(l) for l in labels},
        key=lambda x: (int(x) if x.isdigit() else float("inf"), x),
    )
    return {lab: palette[i % len(palette)] for i, lab in enumerate(sorted_labels)}


def build_spatial_tab_generic(data, widgets, callbacks, cfg, embedded=False):
    """Generic spatial scatter. `data` is the loaded data dict; we read
    obsm['spatial'] from it and color by whatever the user's currently
    chosen `color_mode` is (Cluster / Gene / Co-expression / Gene Set /
    QC / Sample), respecting the active cluster_grouping when in
    'Cluster' mode.

    embedded=True: render as a peer canvas for the Shared main-view
    layout — no Markdown header, no Clear-selection button, no in-figure
    title, no legend, height matched to ATLAS_PLOT_HEIGHT. The sidebar's
    cluster_grouping picker + the global toggle pill provide all context.
    embedded=False: render as a standalone bottom tab with header etc."""
    obs = data["obs"]
    spatial = data.get("spatial")
    if spatial is None or len(spatial) == 0:
        return pn.Column(pn.pane.Markdown(
            "### Spatial — no `obsm['spatial']` found on this dataset.\n"
            "Add per-cell (x, y) coordinates to the main h5ad to enable "
            "this tab."))

    xy = np.asarray(spatial)
    if xy.ndim != 2 or xy.shape[1] < 2:
        return pn.Column(pn.pane.Markdown(
            f"### Spatial — `obsm['spatial']` has shape {xy.shape}; "
            "expected (n_cells, ≥2)."))

    x = xy[:, 0]
    y = xy[:, 1]

    # Pre-grab once for fast gene lookups
    X_csc = data.get("X_csc")
    gene_idx = data.get("gene_names_lower", {})
    gene_means = data.get("gene_means")

    def _gene_vec(gene_name):
        if not gene_name or X_csc is None:
            return None
        idx = gene_idx.get(str(gene_name).lower())
        if idx is None:
            return None
        col = X_csc[:, idx]
        if hasattr(col, "toarray"):
            col = col.toarray()
        return np.asarray(col, dtype=np.float32).ravel()

    # Section picker (slice / donor / sample) if cfg specifies one.
    section_col = (cfg.spatial_meta.section_column
                   if cfg and cfg.spatial_meta else None)
    section_picker = None
    if section_col and section_col in obs.columns:
        sections = sorted(obs[section_col].dropna().unique().astype(str))
        section_picker = pn.widgets.Select(
            name=f"Section ({section_col})",
            options=["(all)"] + list(sections),
            value="(all)",
            sizing_mode="fixed", width=240,
        )

    plot_pane = pn.pane.Plotly(height=ATLAS_PLOT_HEIGHT,
                               sizing_mode="stretch_width",
                               config={"displayModeBar": True})

    def _grouping_to_col(grouping_value: str) -> str | None:
        """Map the cluster_grouping radio value (display name) back to an
        obs column via cfg.cluster_groupings."""
        if cfg is None:
            return None
        for g in cfg.cluster_groupings:
            if g.display_name == grouping_value:
                return g.obs_column
        return None

    store = shared_store()

    def _render(*_evts):
        grouping = widgets["cluster_grouping"].value
        color_mode = widgets.get("color_mode",
            pn.widgets.Select(value="Cluster")).value or "Cluster"
        gene_a = widgets.get("gene_input",
            pn.widgets.TextInput(value="")).value or ""
        gene_b = widgets.get("gene_input_b",
            pn.widgets.TextInput(value="")).value or ""
        gene_set_text = widgets.get("gene_set_input",
            pn.widgets.TextInput(value="")).value or ""
        qc_metric = widgets.get("qc_metric",
            pn.widgets.Select(value=None)).value
        log_xform = (widgets.get("log_transform",
            pn.widgets.Select(value="Normalized")).value == "Normalized")

        # Section filter
        mask = np.ones(len(x), dtype=bool)
        if section_picker is not None and section_picker.value != "(all)":
            sec_vals = obs[section_col].astype(str).values
            mask = sec_vals == section_picker.value

        # Cross-link: shared_store.subtype_subset dims unselected cells.
        subset = set(store.subtype_subset or set())
        if widgets.get("subtype_filter") is not None:
            sf_val = widgets["subtype_filter"].value or []
            if sf_val:
                subset = subset | set(map(str, sf_val))
        dim_mode = bool(subset)
        opacity_full = float(widgets.get("opacity_slider",
                          pn.widgets.FloatSlider(value=0.7)).value or 0.7)
        opacity_dim = 0.08
        # Sidebar point_size is tuned for the 3D UMAP (where camera depth
        # amplifies apparent size). For 2D Scattergl at canvas scale,
        # 1.5px is invisible — multiply by ~3 so dots actually read on
        # the slide-seq / Visium / Stereo-seq spatial canvas.
        size_pt = max(
            3.0,
            float(widgets.get("point_size",
                              pn.widgets.FloatSlider(value=2.0)
                              ).value or 2.0) * 3.0,
        )

        units = (cfg.spatial_meta.units if cfg and cfg.spatial_meta else "au")
        fig = go.Figure()

        # ----------------------------------------------------------------
        # Branch on color_mode. Cluster mode = one trace per category for
        # legend toggling + cross-link. Continuous modes = single trace
        # with a color scale.
        # ----------------------------------------------------------------
        if color_mode in ("Gene", "Co-expression", "Gene Set", "QC"):
            # Continuous coloring → single Scattergl trace with cmap
            cvec = None
            cbar_title = ""
            if color_mode == "Gene":
                cvec = _gene_vec(gene_a)
                if cvec is not None and log_xform:
                    cvec = np.log1p(cvec)
                cbar_title = gene_a or "(no gene)"
            elif color_mode == "Co-expression":
                va = _gene_vec(gene_a)
                vb = _gene_vec(gene_b)
                if va is not None and vb is not None:
                    if log_xform:
                        va = np.log1p(va); vb = np.log1p(vb)
                    cvec = va * vb
                cbar_title = f"{gene_a} × {gene_b}"
            elif color_mode == "Gene Set":
                genes = [g.strip() for g in gene_set_text.split(",") if g.strip()]
                vecs = [_gene_vec(g) for g in genes]
                vecs = [v for v in vecs if v is not None]
                if vecs:
                    arr = np.vstack(vecs).astype(np.float32)
                    if log_xform:
                        arr = np.log1p(arr)
                    cvec = arr.mean(axis=0)
                cbar_title = f"mean({len(vecs)} genes)" if vecs else "(empty)"
            elif color_mode == "QC":
                if qc_metric and qc_metric in obs.columns:
                    cvec = np.asarray(obs[qc_metric].values, dtype=np.float32)
                cbar_title = qc_metric or "(no QC)"

            if cvec is None:
                cvec = np.zeros(len(x), dtype=np.float32)
                cbar_title = f"{color_mode} not available"
            cvec = cvec[mask]
            fig.add_trace(go.Scattergl(
                x=x[mask], y=y[mask], mode="markers",
                marker=dict(
                    size=size_pt, opacity=opacity_full,
                    color=cvec, colorscale="Viridis",
                    cmin=float(np.nanpercentile(cvec, 1)) if cvec.size else 0,
                    cmax=float(np.nanpercentile(cvec, 99)) if cvec.size else 1,
                    colorbar=dict(title=dict(text=cbar_title, side="right")),
                ),
                hovertemplate="value=%{marker.color:.2f}"
                              "<br>x=%{x:.1f}<br>y=%{y:.1f}<extra></extra>",
                showlegend=False,
            ))
            title_extra = f" · {color_mode} ({cbar_title})"
        else:
            # Categorical coloring (Cluster, Family, Sample modes).
            # "Family" → cfg's family column if present. "Sample" → first
            # cfg.sample_columns. Otherwise default to active grouping.
            if color_mode == "Family":
                fam_col = next((c for c in ("pred_family", "true_family",
                               "family", "Family")
                               if c in obs.columns), None)
                col = fam_col or _grouping_to_col(grouping)
            elif color_mode == "Sample":
                col = (cfg.sample_columns[0]
                       if (cfg and cfg.sample_columns
                           and cfg.sample_columns[0] in obs.columns)
                       else next((c for c in ("sample", "orig.ident",
                                              "donor", "donor_label")
                                  if c in obs.columns),
                                 _grouping_to_col(grouping)))
            else:  # "Cluster"
                col = _grouping_to_col(grouping)
            labels = (obs[col].astype(str).values
                      if col and col in obs.columns
                      else np.full(len(x), "(no label)"))
            unique_labels = sorted(set(labels[mask]))
            # PALETTE UNIFICATION (deep): data.py pre-computes a
            # {label: hex} map for EVERY cfg.cluster_grouping column
            # under data["palette_by_col"]. Look up by the active obs
            # column → identical colors with the UMAP pane regardless
            # of which grouping the user picks. Fall back to
            # cluster_cats (first-grouping legacy), then _auto_palette.
            palette_by_col = data.get("palette_by_col") or {}
            cluster_cats = data.get("cluster_cats", {}) or {}
            if col and col in palette_by_col:
                palette = {str(lab): palette_by_col[col].get(str(lab), "#888888")
                           for lab in unique_labels}
            elif (color_mode == "Cluster" and cluster_cats
                    and all(str(lab) in cluster_cats for lab in unique_labels)):
                palette = {str(lab): cluster_cats[str(lab)]
                           for lab in unique_labels}
            else:
                palette = _auto_palette(unique_labels)
            for lab in unique_labels:
                sub = mask & (labels == lab)
                if not sub.any():
                    continue
                in_subset = (not dim_mode) or (str(lab) in subset)
                fig.add_trace(go.Scattergl(
                    x=x[sub], y=y[sub], mode="markers",
                    marker=dict(
                        size=size_pt, color=palette[lab],
                        opacity=(opacity_full if in_subset else opacity_dim),
                    ),
                    name=str(lab),
                    customdata=np.full(int(sub.sum()), str(lab)),
                    hovertemplate=f"<b>{lab}</b><br>x=%{{x:.1f}}"
                                  f"<br>y=%{{y:.1f}}<extra></extra>",
                ))
            title_extra = f" · colored by <b>{grouping}</b>"

        focus = f"  ·  focus: <b>{', '.join(sorted(subset))}</b>" if subset else ""
        # Embedded (Shared/Spatial-only main view): minimal chrome so the
        # canvas matches the UMAP pane on its left. Standalone (bottom tab,
        # legacy): include title for context.
        if embedded:
            layout_extras = dict(
                title=None,
                showlegend=False,
                margin=dict(l=30, r=10, t=10, b=30),
            )
        else:
            layout_extras = dict(
                title=dict(
                    text=f"Spatial{title_extra}"
                         f"  ·  {int(mask.sum()):,} cells{focus}",
                    x=0.01, xanchor="left", font=dict(size=14),
                ),
                showlegend=True,
                legend=dict(orientation="v", x=1.02, y=1,
                            bgcolor="rgba(255,255,255,0.7)"),
                margin=dict(l=40, r=40, t=50, b=40),
            )
        fig.update_layout(
            xaxis=dict(title=f"x ({units})", scaleanchor="y",
                       scaleratio=1, showgrid=False,
                       zeroline=False),
            yaxis=dict(title=f"y ({units})", showgrid=False,
                       zeroline=False),
            template="plotly_white",
            # Transparent backgrounds → blend with the page (#f5f7fa) and
            # match the UMAP pane's chrome instead of popping as a white
            # block next to it. Set both paper (overall figure) and plot
            # (inside-axes area) so the canvas reads as glass.
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=ATLAS_PLOT_HEIGHT,
            dragmode="lasso",
            **layout_extras,
        )
        plot_pane.object = fig

    # ------------------------------------------------------------------
    # Bi-directional cross-link
    # ------------------------------------------------------------------
    # SUBSCRIBE: any other component that calls store.set_subset (binary
    # tree click, DE filter, etc.) triggers a re-render here so selected
    # spatial cells stay highlighted and unselected ones dim.
    store.subscribe(_render)

    # PUBLISH: clicking a point or lasso-selecting cells calls
    # store.set_subset, which fans out to UMAP + tree + composition.
    def _on_click(_evt):
        cd = plot_pane.click_data
        if not cd or "points" not in cd or not cd["points"]:
            return
        clicked = {str(p.get("customdata"))
                   for p in cd["points"] if p.get("customdata") is not None}
        if clicked:
            store.set_subset(clicked,
                             label=f"spatial: {', '.join(sorted(clicked))}")

    def _on_lasso(_evt):
        sd = plot_pane.selected_data
        if not sd or "points" not in sd or not sd["points"]:
            return
        selected = {str(p.get("customdata"))
                    for p in sd["points"] if p.get("customdata") is not None}
        if selected:
            store.set_subset(selected,
                             label=f"spatial lasso: {len(selected)} labels")

    plot_pane.param.watch(_on_click, "click_data")
    plot_pane.param.watch(_on_lasso, "selected_data")

    # Watch widgets that should re-trigger render. All the sidebar
    # controls that affect the UMAP also affect the spatial pane — same
    # widgets, two canvases, fully unified UX.
    for wname in ("cluster_grouping", "color_mode", "gene_input",
                  "gene_input_b", "gene_set_input", "qc_metric",
                  "log_transform", "point_size", "opacity_slider",
                  "subtype_filter"):
        try:
            widgets[wname].param.watch(_render, "value")
        except Exception:
            pass

    # Live-typing for AutocompleteInput gene boxes: .value only commits on
    # Enter or dropdown click, so users typing "MOG" wouldn't trigger a
    # render until they pressed Enter. value_input fires per keystroke.
    def _gene_input_render(*_):
        try:
            gi = widgets["gene_input"]
            if hasattr(gi, "value_input") and gi.value_input:
                gi.value = gi.value_input  # commit so _render reads it
        except Exception:
            pass
        _render()

    for wname in ("gene_input", "gene_input_b"):
        w = widgets.get(wname)
        if w is not None and hasattr(w, "param") \
                and "value_input" in w.param:
            try:
                w.param.watch(_gene_input_render, "value_input")
            except Exception:
                pass
    if section_picker is not None:
        section_picker.param.watch(_render, "value")

    _render()

    if embedded:
        # Embedded as the right-hand canvas of the Shared layout (or the
        # full canvas of "Spatial only"). No header, no Clear button —
        # the global Main-view pill above + sidebar controls own context.
        rows = [plot_pane]
        if section_picker is not None:
            rows.insert(0, section_picker)
        return pn.Column(*rows, sizing_mode="stretch_width",
                         height=ATLAS_PLOT_HEIGHT + (30 if section_picker else 0))

    # Standalone (bottom tab, legacy). Keep header + Clear-selection.
    header_md = pn.pane.Markdown(
        f"### Spatial — `obsm['spatial']` "
        f"({xy.shape[0]:,} cells × {xy.shape[1]} dims, "
        f"units: {cfg.spatial_meta.units if cfg and cfg.spatial_meta else 'au'})\n"
        f"Click a point or lasso-select to subset the UMAP, binary tree, "
        f"and composition views. Switch the cluster grouping in the "
        f"sidebar to recolor.")
    clear_btn = pn.widgets.Button(
        name="Clear selection", button_type="light", width=160)
    clear_btn.on_click(lambda *_: store.clear())
    controls = pn.Row(clear_btn, sizing_mode="stretch_width")
    if section_picker is not None:
        controls.insert(0, section_picker)
    return pn.Column(header_md, controls, plot_pane,
                     sizing_mode="stretch_width")
