"""Layout assembly for DopaBase 2.0 / exploreseq.

Uses Panel's FastListTemplate with aggressive CSS overrides to achieve
a clean, modern aesthetic comparable to production SaaS dashboards.
"""

import os
from html import escape as html_escape
from pathlib import Path

import numpy as np
import panel as pn

from .v3_tabs import (
    build_gene_programs_tab,
    build_spatial_companions_tab,
    build_spatial_de_tab,
    build_tree_tab,
    shared_store,
    _header_help,
    _divider_help,
)
from .constants import (FAMILY_COLORS, SAMPLE_COLORS, NBH_COLORS,
                        ATLAS_PLOT_HEIGHT, card_header_html,
                        CARD_ACTIVE_GREEN, SCDRS_EXCLUDED_GROUPING_COLS)
from .button_group import wide_radio_group
from .spatial_tab_generic import build_spatial_tab_generic
from .htabs.dotplot import build_dotplot_tab
from .htabs.coexpr import build_coexpr_tab
from .htabs.scdrs_heatmap import build_scdrs_heatmap_tab
from .htabs.radar import build_disease_radar_tab
from .htabs.disease_circuit import build_disease_circuit
from .htabs.disease import build_disease_tab
from .htabs.scdrs_disease import build_scdrs_disease_tab
from .htabs.concordance import build_concordance_tab
from .htabs.crossspecies import build_crossspecies_tab
from .htabs.midbrain_mni import build_midbrain_panel
from .htabs.projections import build_broadregion_panel
from .htabs.fda_atlas_redesign import build_fda_atlas_tab
from .tour import tour_button, tour_tab_button


# Color modes that paint a continuous scale (plots carry their own colorbar)
# rather than a categorical legend.
_CONTINUOUS_MODES = {"Gene", "Gene Set", "Co-expression", "QC",
                     "Cluster Purity", "scDRS"}


def _right_rail_metrics(width=250, pad_x=8, content_safety=0):
    """Sizing contract for the DopaBase MERFISH right rail."""
    content_width = width - (2 * pad_x) - content_safety
    return {
        "width": width,
        "pad_x": pad_x,
        "content_safety": content_safety,
        "content_width": content_width,
    }


def _legend_entries_for(data, color_mode, grouping):
    """(label, hex, count) entries matching what the UMAP/MERFISH paint for
    the given color_mode + cluster grouping. Empty for continuous modes."""
    if color_mode in _CONTINUOUS_MODES:
        return []
    if color_mode == "Family":
        cv, cats = data.get("family_cv"), FAMILY_COLORS
    elif color_mode == "Sample":
        cv, cats = data.get("sample_cv"), SAMPLE_COLORS
    elif grouping == "yaghmaeian":
        cv, cats = data.get("nbh_cv"), NBH_COLORS
    elif grouping == "kmeans":
        cv, cats = data.get("cluster_cv"), data.get("cluster_cats", {})
    else:  # gaertner subtypes (default)
        cv, cats = data.get("subtype_old_cv"), data.get("subtype_old_cats", {})
    if cv is None:
        return []
    vals, counts = np.unique(np.asarray(cv).astype(str), return_counts=True)
    order = sorted(range(len(vals)),
                   key=lambda i: (int(vals[i]) if vals[i].isdigit()
                                  else float("inf"), vals[i]))
    return [(vals[i], cats.get(vals[i], "#888888"), int(counts[i]))
            for i in order]


def _shared_legend_html(entries, title="Cluster"):
    if not entries:
        return ("<div style='font-size:11px;color:#999;padding:8px;'>"
                "Continuous color — see the colorbar on each plot.</div>")
    rows = "".join(
        f"<div style='display:flex;align-items:center;margin:1px 0;'>"
        f"<span style='width:11px;height:11px;border-radius:50%;"
        f"background:{c};margin-right:7px;flex:none;'></span>"
        f"<span style='font-size:11px;color:#333;white-space:nowrap;'>"
        f"{lbl} <span style='color:#999;'>({n:,})</span></span></div>"
        for lbl, c, n in entries)
    return (
        "<div style='font-family:Inter,sans-serif;'>"
        f"<div style='font-size:10px;font-weight:800;color:#718096;"
        f"text-transform:uppercase;letter-spacing:1px;margin:0 0 6px 2px;'>"
        f"{title}</div>"
        f"<div style='overflow-y:auto;max-height:430px;padding-right:2px;'>"
        f"{rows}</div></div>")


def _should_show_tab(cfg, kind: str) -> bool:
    """Graceful-degradation gate: hide tabs whose prerequisite artifacts
    or obs columns are missing on a generic dataset. Returns True (show
    everything) when cfg is None (DopaBase / HF-identical mode)."""
    if cfg is None:
        return True
    if kind == "spatial":
        # Two valid spatial sources:
        # (a) imputation_model_path → separate MERFISH h5ad (DopaBase pattern)
        # (b) spatial_present → main h5ad has obsm['spatial'] (Slide-seq pattern)
        sm = cfg.spatial_meta
        if sm and sm.imputation_model_path and Path(sm.imputation_model_path).exists():
            return True
        return bool(cfg.spatial_present)
    if kind == "scdrs":
        # Data-driven: show the scDRS tab whenever the dataset actually carries
        # scDRS score columns (scdrs_{trait}_zscore), which precompute writes
        # when the user opts into scDRS for one or more GWAS traits. DopaBase
        # (cfg is None) shows it unconditionally above.
        cols = cfg.continuous_columns or []
        return any(c.startswith("scdrs_") and c.endswith("_zscore") for c in cols)
    if kind == "tree":
        return cfg.tree_artifact_dir is not None and Path(cfg.tree_artifact_dir).exists()
    if kind == "programs":
        return cfg.precompute_dir is not None and (Path(cfg.precompute_dir) / "gene_programs").exists()
    if kind == "projections":
        # WITHHELD FOR NOW. The AHBA midbrain map is built and its artifacts ship, but it is not
        # going out for first review -- set DOPABASE_MIDBRAIN=1 to turn it back on for submission.
        # Off, this takes the same path as any dataset without the artifacts: no Midbrain (AHBA)
        # sidebar card, no UMAP+Midbrain / Midbrain view options, no scDRS "Circuit" view.
        if os.environ.get("DOPABASE_MIDBRAIN", "0") != "1":
            return False
        # Show when the AHBA midbrain punch artifacts ship next to the h5ad.
        if cfg.h5ad_path:
            return (Path(cfg.h5ad_path).parent
                    / "ahba_midbrain_expr.npz").exists()
        return False
    return True


def _wip_banner(detail=""):
    """A 'work in progress' banner for preliminary tabs."""
    msg = "🚧 **Work in progress** — " + (detail or "preliminary.")
    return pn.pane.Markdown(
        msg, sizing_mode="stretch_width", margin=(0, 0, 6, 0),
        styles={"background": "#fff3cd", "border": "1px solid #ffe69c",
                "border-radius": "6px", "padding": "6px 12px",
                "font-size": "12px", "color": "#664d03"})


# ---------------------------------------------------------------------------
# Comprehensive CSS overrides - transforms Panel's default look into a
# modern, polished interface. Injected into <head> via pn.config.raw_css.
# ---------------------------------------------------------------------------
_GLOBAL_CSS = """
/* ===== GOOGLE FONTS (Inter) ===== */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

/* ===== BASE TYPOGRAPHY ===== */
body, .bk-root, .bk-input, .bk-btn, label, .bk-slider-parent,
.bk-input-group, select, input, textarea, .pnx-tabulator {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI',
                 Roboto, 'Helvetica Neue', sans-serif !important;
}

/* ===== HEADER ===== */
#header {
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%) !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.20) !important;
    height: 42px !important;
}
#header .title {
    font-size: 13px !important;
    font-weight: 600 !important;
    letter-spacing: 0.25px !important;
    color: #ffffff !important;
}
#header .title::before {
    content: "◉ ";
    color: #27ae60;
    font-size: 11px;
}

/* ===== SIDEBAR ===== */
#sidebar {
    background: #f5f7fa !important;
    border-right: 1px solid #e2e8f0 !important;
    padding: 10px 8px !important;
}

/* ===== WIDGET LABELS ===== */
.bk-input-group > label,
.bk-slider-parent > div > label,
label.bk-label {
    font-size: 11.5px !important;
    font-weight: 600 !important;
    color: #4a5568 !important;
    margin-bottom: 4px !important;
    letter-spacing: 0.2px !important;
    text-transform: uppercase !important;
}

/* ===== TEXT INPUTS & SELECTS ===== */
.bk-input {
    border-radius: 8px !important;
    border: 1.5px solid #e2e8f0 !important;
    font-size: 13px !important;
    padding: 7px 11px !important;
    color: #2d3748 !important;
    background: #ffffff !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    height: auto !important;
    box-shadow: 0 1px 2px rgba(0,0,0,0.04) !important;
}
.bk-input:focus {
    border-color: #27ae60 !important;
    box-shadow: 0 0 0 3px rgba(39,174,96,0.12), 0 1px 2px rgba(0,0,0,0.04) !important;
    outline: none !important;
}
.bk-input::placeholder {
    color: #a0aec0 !important;
}

/* ===== BUTTONS ===== */
.bk-btn {
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 13px !important;
    padding: 7px 16px !important;
    transition: all 0.18s cubic-bezier(0.4,0,0.2,1) !important;
    cursor: pointer !important;
    letter-spacing: 0.1px !important;
}
.bk-btn-primary {
    background: linear-gradient(135deg, #2ecc71, #27ae60) !important;
    border-color: #27ae60 !important;
    color: white !important;
    box-shadow: 0 2px 6px rgba(39,174,96,0.30) !important;
}
.bk-btn-primary:hover {
    background: linear-gradient(135deg, #27ae60, #219a52) !important;
    border-color: #1e8449 !important;
    box-shadow: 0 4px 12px rgba(39,174,96,0.35) !important;
    transform: translateY(-1px) !important;
}
.bk-btn-primary:active {
    transform: translateY(0) !important;
    box-shadow: 0 1px 4px rgba(39,174,96,0.25) !important;
}
.bk-btn-light {
    background: #ffffff !important;
    border: 1.5px solid #e2e8f0 !important;
    color: #4a5568 !important;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06) !important;
}
.bk-btn-light:hover {
    background: #f7fafc !important;
    border-color: #cbd5e0 !important;
    color: #2d3748 !important;
    box-shadow: 0 2px 6px rgba(0,0,0,0.08) !important;
}
.bk-btn-warning {
    background: linear-gradient(135deg, #f6ad55, #ed8936) !important;
    border-color: #ed8936 !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    color: white !important;
    box-shadow: 0 2px 6px rgba(237,137,54,0.30) !important;
}
.bk-btn-warning:hover {
    background: linear-gradient(135deg, #ed8936, #dd6b20) !important;
    box-shadow: 0 4px 12px rgba(237,137,54,0.35) !important;
    transform: translateY(-1px) !important;
}
.bk-btn-success {
    background: linear-gradient(135deg, #2ecc71, #27ae60) !important;
    border-color: #27ae60 !important;
    border-radius: 8px !important;
    color: white !important;
    box-shadow: 0 2px 6px rgba(39,174,96,0.25) !important;
}
.bk-btn-success:hover {
    box-shadow: 0 4px 12px rgba(39,174,96,0.35) !important;
    transform: translateY(-1px) !important;
}

/* ===== RADIO BUTTON GROUP (equal width + active state) ===== */
/* Force the input-group wrapper to stretch to parent width */
.bk-input-group {
    width: 100% !important;
    display: block !important;
}
.bk-btn-group {
    display: flex !important;
    width: 100% !important;
    gap: 4px !important;
    box-sizing: border-box !important;
}
.bk-btn-group .bk-btn {
    flex: 1 1 0% !important;
    min-width: 0 !important;
    max-width: none !important;
    width: auto !important;
    box-sizing: border-box !important;
    text-align: center !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}
.bk-btn-group .bk-btn.bk-active {
    background: linear-gradient(135deg, #2ecc71, #27ae60) !important;
    color: white !important;
    border-color: #27ae60 !important;
    box-shadow: 0 2px 6px rgba(39,174,96,0.30) !important;
}
.bk-btn.bk-btn-primary.bk-active {
    background: linear-gradient(135deg, #27ae60, #1e8449) !important;
    border-color: #1e8449 !important;
}

/* ===== HOVER TOOLTIP ===== */
/* Use Plotly's built-in hover (custom JS tooltip removed for reliability). */

/* ===== SLIDERS ===== */
.noUi-connect {
    background: linear-gradient(to right, #2ecc71, #27ae60) !important;
}
.noUi-handle {
    border-radius: 50% !important;
    border: 2px solid #27ae60 !important;
    box-shadow: 0 1px 5px rgba(0,0,0,0.18), 0 0 0 3px rgba(39,174,96,0.12) !important;
    cursor: grab !important;
}
.noUi-handle:active { cursor: grabbing !important; }
.bk-slider-parent .bk-slider-value {
    font-size: 12px !important;
    font-weight: 600 !important;
    color: #27ae60 !important;
}

/* ===== CHECKBOXES ===== */
.bk-input-group input[type="checkbox"] {
    accent-color: #27ae60 !important;
    width: 14px !important;
    height: 14px !important;
}

/* ===== MULTI-CHOICE ===== */
.bk-input.choices__inner {
    min-height: 36px !important;
    border-radius: 8px !important;
}
.choices__item--selectable.is-highlighted {
    background-color: #27ae60 !important;
}

/* ===== TAB BAR ===== */
.bk-headers {
    border-bottom: 2px solid #e2e8f0 !important;
    background: transparent !important;
    padding: 0 8px !important;
    gap: 2px !important;
}
/* Tab content panels - transparent bg to match main area */
.bk-Tabs > div:not(.bk-headers) {
    background: transparent !important;
}
.bk-tab {
    font-size: 12.5px !important;
    font-weight: 600 !important;
    letter-spacing: 0.1px !important;
    padding: 10px 18px !important;
    color: #a0aec0 !important;
    border: none !important;
    border-bottom: 2.5px solid transparent !important;
    margin-bottom: -2px !important;
    background: transparent !important;
    transition: color 0.15s ease, border-color 0.15s ease !important;
    border-radius: 4px 4px 0 0 !important;
}
.bk-tab:hover {
    color: #4a5568 !important;
    background: rgba(39,174,96,0.05) !important;
}
.bk-tab.bk-active {
    color: #1a202c !important;
    border-bottom: 2.5px solid #27ae60 !important;
    background: transparent !important;
}

/* ===== SCROLLBAR ===== */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: #cbd5e0; border-radius: 10px; }
::-webkit-scrollbar-thumb:hover { background: #a0aec0; }

/* ===== TABULATOR TABLES ===== */
.pnx-tabulator .tabulator-header {
    background: #f7fafc !important;
    border-bottom: 2px solid #e2e8f0 !important;
}
.pnx-tabulator .tabulator-header .tabulator-col {
    font-size: 11px !important;
    font-weight: 700 !important;
    color: #718096 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.5px !important;
}
.pnx-tabulator .tabulator-row {
    font-size: 12.5px !important;
    border-bottom: 1px solid #f7fafc !important;
    transition: background 0.12s ease !important;
}
.pnx-tabulator .tabulator-row:hover {
    background: #f0fff4 !important;
}
.pnx-tabulator .tabulator-row.tabulator-selected {
    background: #c6f6d5 !important;
}

/* ===== MAIN CONTENT AREA - zero out all extra space above plot ===== */
#main {
    background: #f5f7fa !important;
    padding: 0 8px !important;
    margin: 0 !important;
    /* CSS custom properties pierce shadow DOM into fast-card */
    --card-padding: 0;
    --card-fill-color: #f5f7fa;
    --card-margin: 0;
    --stroke-width: 0;
    --card-box-shadow: none;
    --elevation: 0;
    --neutral-fill-card-rest: #f5f7fa;
    --neutral-stroke-layer-rest: transparent;
}
/* FastListTemplate wraps main items in .card-margin (margin:1em 0) */
#main .card-margin,
body .card-margin,
.card-margin.stretch_both,
.card-margin.stretch_width,
.card-margin {
    margin: 0 !important;
    padding: 0 !important;
}
/* Regular CSS for non-shadow-DOM wrappers */
#main div.pn-wrapper,
div.pn-wrapper {
    padding: 0 !important;
    margin: 0 !important;
    background: #f5f7fa !important;
}
/* CSS custom properties on fast-card itself (pierce its shadow DOM) */
#main fast-card.pn-wrapper,
#main fast-card,
fast-card.pn-wrapper,
fast-card {
    --card-padding: 0;
    --card-fill-color: #f5f7fa;
    --card-margin: 0;
    --stroke-width: 0;
    --card-box-shadow: none;
    --elevation: 0;
    --neutral-fill-card-rest: #f5f7fa;
    --neutral-stroke-layer-rest: transparent;
}
/* Also zero out .main-margin which FastListTemplate adds */
.main-margin,
#main .main-margin {
    margin: 0 !important;
    margin-top: 0 !important;
}

/* ===== LOADING SPINNER ===== */
.pn-loading-spinner {
    border-color: #27ae60 transparent transparent transparent !important;
}

/* ===== PLOTLY TRANSPARENT BACKGROUND ===== */
.js-plotly-plot, .plot-container, .plotly { background: transparent !important; }

/* ===== PLOTLY MODEBAR (hover toolbar) ===== */
.modebar-group {
    background: rgba(255,255,255,0.92) !important;
    border-radius: 8px !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.10) !important;
    border: 1px solid rgba(0,0,0,0.06) !important;
}
.modebar-btn:hover {
    background: rgba(39,174,96,0.10) !important;
    color: #27ae60 !important;
}

/* ===== PANEL LOADING INDICATOR ===== */
.bk-overlay-content {
    border-radius: 12px !important;
}

/* ===== INLINE CHECKBOX (Performance mode) ===== */
.inline-check .bk-input-group {
    display: flex !important;
    align-items: center !important;
    gap: 6px !important;
}
.inline-check .bk-input-group > label {
    order: 2 !important;
    margin-bottom: 0 !important;
    text-transform: none !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    color: #4a5568 !important;
}
"""

# ---------------------------------------------------------------------------
# Card component - white card with soft shadow on the gray sidebar
# ---------------------------------------------------------------------------
_CARD_CSS = """
:host {
    background: #ffffff;
    border: 1.5px solid #e2e8f0;
    border-radius: 12px;
    padding: 14px;
    margin-bottom: 10px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04);
}
"""

_TITLE_HTML = (
    '<div style="'
    "font-family: 'Inter', -apple-system, sans-serif; "
    "font-size: 10px; font-weight: 800; color: #718096; "
    "text-transform: uppercase; letter-spacing: 1.4px; "
    "margin: 0 0 12px 0; padding-bottom: 8px; "
    'border-bottom: 2px solid #27ae60;">'
    "{title}</div>"
)

_DIVIDER_HTML = (
    '<div style="'
    "font-family: 'Inter', -apple-system, sans-serif; "
    "font-size: 10px; font-weight: 800; color: #718096; "
    "text-transform: uppercase; letter-spacing: 1.4px; "
    "margin: 4px 0 12px 0; padding-bottom: 8px; "
    'border-bottom: 2px solid #27ae60;">'
    "{title}</div>"
)

_FOOTER_HTML = """
<div style="
    font-family: 'Inter', -apple-system, sans-serif;
    border-top: 1px solid #e2e8f0;
    margin-top: 20px;
    padding: 16px 8px 10px 8px;
    text-align: center;
    color: #a0aec0;
    font-size: 11.5px;
    line-height: 1.7;
">
    <strong style="color: #718096;">{brand}</strong>
    <br>
    MIT License &nbsp;·&nbsp;
    {credit}
</div>
"""
_FOOTER_DEFAULT_BRAND = "DopaBase Human"
_FOOTER_DEFAULT_CREDIT = (
    "© 2026 Awatramani Lab, Northwestern University "
    "&amp; Perlmann Lab, Karolinska Institutet")


def _card(title, *contents, margin=(0, 0, 0, 0)):
    """Wrap sidebar widgets in a styled white card."""
    return pn.Column(
        pn.pane.HTML(
            _TITLE_HTML.format(title=title),
            margin=(0, 0, 0, 0),
        ),
        *contents,
        stylesheets=[_CARD_CSS],
        margin=margin,
    )


def _section_divider(title):
    """Styled section divider for analysis panels."""
    return pn.pane.HTML(
        _DIVIDER_HTML.format(title=title),
        margin=(4, 5, 4, 5),
    )


def build_layout(widgets, callbacks, marker_node_options, load_marker_genes, nav=None,
                 data=None, cfg=None, get_gene_expression=None,
                 get_alra_expression=None):
    """Assemble the full app layout and return the template.

    Parameters
    ----------
    nav : pn.pane.HTML, optional
        Navigation bar HTML pane (from shared_nav.build_nav) to inject
        at the top of the main area for multi-page routing.
    """
    w = widgets
    cb = callbacks

    # Populate marker node options
    w["marker_node_select"].options = marker_node_options

    # ------------------------------------------------------------------
    # Sidebar cards
    # ------------------------------------------------------------------

    # 1. View controls
    view_card = _card(
        "View",
        w["dataset_mode"],
        pn.Column(
            pn.pane.HTML(
                '<div style="font-family:Inter,sans-serif;font-size:10px;'
                'font-weight:700;color:#475569;text-transform:uppercase;'
                'letter-spacing:1px;margin:2px 0 2px 0;">Integration method</div>',
                margin=0),
            w["method_mode"],
            visible=pn.bind(lambda d: d == "Integrated", w["dataset_mode"]),
            margin=(2, 0, 4, 0),
        ),
        pn.Row(
            pn.Column(w["view_mode"], sizing_mode="stretch_width", margin=0,
                      styles={"flex": "1 1 0", "min-width": "0"}),
            pn.Column(w["umap_type"], sizing_mode="stretch_width", margin=0,
                      styles={"flex": "1 1 0", "min-width": "0"}),
            sizing_mode="stretch_width", margin=0,
            styles={"display": "flex", "gap": "4px"},
        ),
        pn.Column(
            w["camera_view"],
            visible=pn.bind(lambda v: v == "3D", w["view_mode"]),
        ),
        w["point_size"],
        w["merfish_point_size"],
        w["opacity_slider"],
        w["downsample_toggle"],
        w["reset_view_btn"],
    )

    # 2. Gene input
    gene_card = _card(
        "Gene Input",
        w["gene_input"],
        w["gene_input_b"],
        w["log_transform"],
    )

    # 3. Color mode + mode-specific options
    _color_ui = data is not None and data.get("color_ui")
    # DopaBase keeps the "Cluster grouping" button row; the human-DA color_ui
    # replaces it with the dropdown + a Subtype-source (Ground truth / HMoE) toggle.
    _grouping_section = (
        pn.Column(
            w["subtype_source"],
            visible=pn.bind(
                lambda m: m == getattr(w["subtype_source"], "_mode_label", None),
                w["color_mode"]),
            margin=(2, 0, 0, 0),
        ) if _color_ui else
        pn.Column(
            pn.pane.HTML(
                '<div style="font-family:Inter,sans-serif; font-size:10px; '
                'font-weight:700; color:#475569; text-transform:uppercase; '
                'letter-spacing:1px; margin:0 0 4px 0;">Cluster grouping</div>',
                margin=(0, 0, 0, 0)),
            w["cluster_grouping"],
            pn.layout.Divider(margin=(8, 0, 6, 0)),
        )
    )
    color_card = _card(
        "Color Mode",
        w["color_mode"] if _color_ui else _grouping_section,
        _grouping_section if _color_ui else w["color_mode"],
        pn.Column(
            w["gene_colorscale"],
            visible=pn.bind(lambda m: m in ("Gene", "Co-expression", "Gene Set"),
                            w["color_mode"]),
            margin=(4, 0, 0, 0),
        ),
        pn.Column(
            w["gene_set_input"],
            visible=pn.bind(lambda m: m == "Gene Set", w["color_mode"]),
            margin=(4, 0, 0, 0),
        ),
        pn.Column(
            w["scdrs_trait"],
            w["scdrs_score_type"],
            pn.Column(
                w["scdrs_grouping"],
                visible=pn.bind(lambda s: s == "Per Group", w["scdrs_score_type"]),
                margin=(4, 0, 0, 0),
            ),
            visible=pn.bind(lambda m: m == "scDRS", w["color_mode"]),
            margin=(4, 0, 0, 0),
        ),
        pn.Column(
            w["qc_metric"],
            visible=pn.bind(lambda m: m == "QC", w["color_mode"]),
            margin=(4, 0, 0, 0),
        ),
    )

    # 4. Filters
    filter_card = _card(
        "Filters",
        w["subtype_filter"],
        w["sample_filter"],
        w["group_filter"],
    )

    # 4a. Guided tour. The tour auto-runs once per browser (exploreseq/tour.py); this is the
    # only way back to it afterwards, which is why it lives in the sidebar rather than behind a
    # URL parameter.
    tour_card = _card(
        "Guided tour",
        tour_button(pn, sizing_mode="stretch_width"),
    )

    # 4b. MERFISH spatial controls. Slice is driven by the in-view rostral→
    # caudal stepper (built into the canvas below), so it's not repeated here.
    # Imputed/Measured only appears when a real panel gene is being shown.
    merfish_card = _card(
        "MERFISH (spatial)",
        w["merfish_population"],
        w["merfish_expr_source"],
        w["merfish_show_backdrop"],
    )
    # Hide the whole MERFISH card when there's no spatial companion.
    merfish_card.visible = bool(w["merfish_slice_select"].visible)

    # Imputed/Measured is only meaningful when coloring by a gene that is a
    # real MERSCOPE panel probe — hide it otherwise.
    from .v3_tabs import _merfish_gene_is_measured
    def _sync_expr_visibility(*_):
        cm = w["color_mode"].value
        gene = (w["gene_input"].value or "").strip()
        w["merfish_expr_source"].visible = bool(
            w["merfish_slice_select"].visible and cm == "Gene"
            and gene and _merfish_gene_is_measured(gene))
    w["color_mode"].param.watch(_sync_expr_visibility, "value")
    w["gene_input"].param.watch(_sync_expr_visibility, "value")
    _sync_expr_visibility()

    # ------------------------------------------------------------------
    # Sidebar assembly
    # ------------------------------------------------------------------
    # AHBA midbrain map (Projections): controls dock in their own sidebar card,
    # shown only when the main-view toggle is in a midbrain mode. The plot pane
    # itself is placed in the main viewer (brain_area, used by _atlas_canvas).
    _brain_on = cfg is not None and _should_show_tab(cfg, "projections")
    if _brain_on:
        _brain_controls, brain_area = build_midbrain_panel(data, w, cb, cfg=cfg)
        _brain_card = pn.Column(
            _card("Midbrain (AHBA)", _brain_controls),
            visible=pn.bind(lambda v: v != "UMAP only", w["merfish_layout"]),
            margin=(0, 0, 0, 0))
    else:
        _brain_controls, brain_area, _brain_card = None, None, None

    sidebar = pn.Column(
        view_card,
        *([_brain_card] if _brain_card is not None else []),
        gene_card,
        color_card,
        filter_card,
        tour_card,
        merfish_card,
        pn.Spacer(height=8),
        cb["export_csv_btn"],
        scroll=True,
        margin=(8, 6),
    )

    # ------------------------------------------------------------------
    # DE panel (with volcano plot + GSEA)
    # ------------------------------------------------------------------
    _de_help_text = (
        "Cell-level uses a Wilcoxon rank-sum test (scanpy rank_genes_groups) "
        "on log-normalized counts between the two groups. Pseudobulk sums "
        "counts per replicate, then applies Welch's t-test for replicate-aware "
        "inference. Genes ranked by BH-adjusted p-value.")
    _gsea_help_text = (
        "Prerank (GSEApy) scores the signed DE ranking; ORA (Fisher exact) "
        "tests over-representation of the top DE genes. Both run against a "
        "dopaminergic background: only genes detected in at least 10% of cells "
        "in the compared populations, not the whole genome. Reports NES and "
        "FDR.")
    _de_method_label = (
        '<span style="font-size:10px;font-weight:700;color:#718096;'
        'text-transform:uppercase;letter-spacing:1px;">DE method</span>')
    _snrna_de_block = pn.Column(
        _header_help(_de_method_label, _de_help_text, "DE help",
                     margin=(2, 0, 3, 2)),
        pn.Column(
            w["de_method"],
            pn.Column(
                w["de_pseudobulk_by"],
                visible=pn.bind(lambda m: m == "Pseudobulk", w["de_method"]),
                margin=(0, 0, 0, 0),
            ),
            # Wrapped only so the tour can highlight "pick two groups and run" as one thing
            # (exploreseq/tour.py); margin=0 keeps the spacing identical to the flat version.
            pn.Column(
                w["de_group_a"], w["de_group_b"], w["de_run_button"],
                sizing_mode="stretch_width", margin=(0, 0, 0, 0),
                css_classes=["tour-de-groups"],
            ),
            sizing_mode="stretch_width",
        ),
        cb["de_progress"],
        cb["de_status"],
        pn.Row(
            cb["de_table_container"],
            cb["de_volcano_container"],
            sizing_mode="stretch_width",
            css_classes=["tour-de-results"],   # guided-tour hook (exploreseq/tour.py)
        ),
        cb["de_download_btn"],
        pn.layout.Divider(margin=(10, 0)),
        _divider_help("Gene Set Enrichment Analysis", _gsea_help_text,
                      "GSEA help"),
        pn.Column(
            # organism is mouse-only and hidden; method toggle takes the row
            w["gsea_method"],
            w["gsea_library"], w["gsea_auto_run"], w["gsea_run_button"],
            sizing_mode="stretch_width",
            css_classes=["tour-gsea"],         # guided-tour hook (exploreseq/tour.py)
        ),
        cb["gsea_progress"],
        cb["gsea_status"],
        cb["gsea_table_container"],
        sizing_mode="stretch_width",
    )

    # Spatial DE (MERINGUE) mode lives alongside the snRNA DE block, switched
    # by a top-of-tab "Analysis" toggle. Only offered when MERFISH is present
    # (the spatial neighbor graph needs it); otherwise the tab is the plain
    # snRNA DE panel. The spatial pane degrades gracefully if the R backend
    # is missing (shows a "backend not installed" note).
    _has_merfish = False
    if data is not None:
        try:
            from .v3_tabs import _load_merfish
            _has_merfish = _load_merfish() is not None
        except Exception:
            _has_merfish = False

    if _has_merfish:
        _spatial_de_pane = build_spatial_de_tab(data, w, cb)
        # Force 50/50 equal-width buttons so this toggle lines up vertically
        # with the Cell-level / Pseudobulk toggle below it (which already uses
        # the same flex:1 1 0 rule). Without it the buttons size to their text
        # ("snRNA DE" vs "Spatial SVG (MERFISH)") and the divider misaligns.
        _de_equal_btn_css = """
        :host { width: 100% !important; }
        .bk-input-group { width: 100% !important; display: block !important; }
        .bk-btn-group {
            display: flex !important; width: 100% !important;
            gap: 4px !important; box-sizing: border-box !important;
        }
        .bk-btn-group .bk-btn {
            flex: 1 1 0% !important; min-width: 0 !important;
            max-width: none !important; width: 0 !important;
            display: flex !important; align-items: center !important;
            justify-content: center !important;
            height: 30px !important; line-height: 20px !important;
            font-size: 12px !important; padding: 4px 8px !important;
            border-radius: 6px !important; font-weight: 500 !important;
            box-sizing: border-box !important;
        }
        """
        de_analysis_type = pn.widgets.RadioButtonGroup(
            name="Analysis",
            options=["snRNA DE", "Spatial SVG (MERFISH)"],
            value="snRNA DE", button_type="default", button_style="outline",
            sizing_mode="stretch_width",
            stylesheets=[_de_equal_btn_css],
        )
        de_panel = pn.Column(
            pn.pane.HTML('<div style="font-size:10px;font-weight:700;'
                         'color:#718096;text-transform:uppercase;'
                         'letter-spacing:1px;margin:0 0 3px 2px;">Analysis</div>',
                         margin=(0, 0, 0, 0)),
            de_analysis_type,
            pn.Column(_snrna_de_block, sizing_mode="stretch_width",
                      visible=pn.bind(lambda t: t == "snRNA DE", de_analysis_type)),
            pn.Column(_spatial_de_pane, sizing_mode="stretch_width",
                      visible=pn.bind(lambda t: t == "Spatial SVG (MERFISH)",
                                      de_analysis_type)),
            sizing_mode="stretch_width",
        )
    else:
        de_panel = _snrna_de_block

    # ------------------------------------------------------------------
    # Bottom tabs
    # ------------------------------------------------------------------
    # In generic-wrapper mode, only build the heavy tree/programs panes
    # if cfg says their precomputed artifacts exist; else None → hidden tab.
    if data is not None and _should_show_tab(cfg, "tree"):
        tree_tab_pane = build_tree_tab(data, w, cb)
    else:
        tree_tab_pane = None
    # Spatial Companions replaces the old Gene Programs tab: co-expression
    # network (snRNA) + anatomical locator (MERFISH) + per-subtype bar. Needs
    # only the main expression matrix, so it shows whenever data is present.
    if data is not None:
        companions_tab_pane = build_spatial_companions_tab(data, w, cb)
    else:
        companions_tab_pane = None

    # In-tab grouping selector. The Gene Violin / Label Cross-Tab / Co-expression
    # tabs all already react to the sidebar `cluster_grouping` (Violin & Cross-Tab
    # via @pn.depends; Co-expression via the shared store). To surface that control
    # INSIDE each tab — like the Binary Tree panel — we make a small mirror
    # RadioButtonGroup that DISPLAYS credited labels but carries the SAME terse
    # value as the sidebar, bidirectionally linked. Flipping it sets
    # cluster_grouping, which drives the existing reactivity. No callback changes.
    # Per-tab credit: shorter than the main-view "et al." labels (only the
    # Color Mode grouping spells out "et al."). Consensus leads the order.
    _GROUP_CREDIT = {"K-means": "Consensus",
                     "Gaertner": "Gaertner and Oram",
                     "Yaghmaeian": "Yaghmaeian"}

    #: Watchers this helper has put on the session-lived sidebar grouping
    #: widget, so the next rebuild can remove them (see _make_tab_grouping).
    _sidebar_grouping_watchers = []

    def _make_tab_grouping(exclude_cols=()):
        """Shared grouping control. `exclude_cols` drops cfg groupings by obs
        column for tabs that cannot stratify by them (see the scDRS tab)."""
        sb = w["cluster_grouping"]
        # sb.options may be a dict (display->value) or a list; build from the
        # terse VALUES either way so the credited labels stay consistent.
        _vals = (list(sb.options.values()) if isinstance(sb.options, dict)
                 else list(sb.options))
        if exclude_cols and cfg is not None and cfg.cluster_groupings:
            _drop = {g.display_name for g in cfg.cluster_groupings
                     if g.obs_column in exclude_cols}
            _vals = [v for v in _vals if v not in _drop]
        opts = {_GROUP_CREDIT.get(v, v): v for v in _vals}
        # Default to the HMoE grouping when this dataset has one (generic mode);
        # otherwise inherit the sidebar's current grouping. Linking below keeps
        # the tab control and sidebar in sync after this initial value.
        _default = sb.value if sb.value in _vals else (
            _vals[0] if _vals else sb.value)
        if cfg is not None and cfg.cluster_groupings:
            _hmoe = next(
                (g.display_name for g in cfg.cluster_groupings
                 if g.key == "hmoe" or g.obs_column == "hmoe_subtype"
                 or "hmoe" in g.display_name.lower()), None)
            if _hmoe is not None and _hmoe in _vals:
                _default = _hmoe
        # Grid, not a single row: eight groupings with labels this long
        # overflow one row and clip (see button_group.wide_radio_group).
        # margin matches _expr_view below: Panel's widget default is (5, 10),
        # whose 10px left inset would offset this grid from the view row.
        rbg = wide_radio_group(
            name="Cluster grouping", options=opts, value=_default,
            margin=(2, 0, 6, 0))
        # Drop the watchers the PREVIOUS control left on the sidebar widget.
        # `sb` lives for the whole session while this function re-runs on every
        # view toggle (pn.bind rebuilds the Expression and scDRS panels), so
        # registering without unwatching grows the sidebar's watcher list
        # without bound and re-fires the whole stack of dead controls on every
        # grouping change.
        for _stale in _sidebar_grouping_watchers:
            try:
                sb.param.unwatch(_stale)
            except Exception:  # noqa: BLE001 - already gone is fine
                pass
        _sidebar_grouping_watchers.clear()

        # Two-way: tab flips sidebar, sidebar flips tab. Panel guards equal sets.
        if exclude_cols:
            # One-way guarded instead: pushing a grouping this control does not
            # offer would set a value outside its options, which raises.
            def _from_sidebar(event, _rbg=rbg, _ok=frozenset(_vals)):
                if event.new in _ok:
                    _rbg.value = event.new
            _sidebar_grouping_watchers.append(
                sb.param.watch(_from_sidebar, "value"))
        else:
            _sidebar_grouping_watchers.append(sb.link(rbg, value="value"))
        rbg.link(sb, value="value")
        return pn.Column(
            pn.pane.HTML('<div style="font-size:10px;font-weight:700;color:#718096;'
                         'text-transform:uppercase;letter-spacing:1px;'
                         'margin:0 0 3px 0;">Cluster grouping</div>',
                         margin=(0, 0, 0, 0)),
            rbg, sizing_mode="stretch_width", margin=(2, 0, 6, 0))

    # Analysis-tab specifications. Heavy callable contents are mounted into the
    # persistent tab slots below only when first visited.
    def _has_obs(col):
        return data is not None and col in data.get("obs", {})

    _tab_specs = [("Differential Expression", de_panel)]
    if tree_tab_pane is not None:
        _tab_specs.append(("Cluster Dendrogram", tree_tab_pane))

    # ------------------------------------------------------------------
    # Expression: Gene Violin + Gene Correlation + marker dotplot + the
    # non-spatial co-expression module, under one tab with a view selector.
    # ------------------------------------------------------------------
    # Same grid treatment as the grouping row below it, so the two control
    # rows share cell width, gap and corner style instead of one being a
    # collapsed segmented strip and the other a set of separated buttons.
    # css_classes=["tour-view"] is reused by every in-tab view selector; the tour resolves it
    # inside the ACTIVE tab body, so the same hook name serves all of them (exploreseq/tour.py).
    _expr_view = wide_radio_group(
        name="View", options=["Gene Violin", "Gene Correlation",
                              "Dotplot", "Co-expression"],
        value="Gene Violin", margin=(2, 0, 6, 0), css_classes=["tour-view"])

    def _expr_panel(view):
        if view == "Gene Violin":
            return pn.Column(_make_tab_grouping(), cb["update_violin"],
                             sizing_mode="stretch_width")
        if view == "Gene Correlation":
            return pn.Column(w["corr_grouping"], cb["update_gene_correlation"],
                             sizing_mode="stretch_width")
        if view == "Dotplot":
            return build_dotplot_tab(data, w, cb, get_gene_expression,
                                     get_alra_expression, cfg=cfg)
        return build_coexpr_tab(data, w, cb, cfg=cfg,
                                get_alra_expression=get_alra_expression)

    _tab_specs.append(("Expression", pn.Column(
        _expr_view, pn.bind(_expr_panel, _expr_view),
        sizing_mode="stretch_width")))

    # The old spatial-only "Co-expression" companions tab is now gated behind
    # spatial presence (MERFISH / in-h5ad spatial); the general co-expression
    # explorer lives in the Expression tab above.
    if companions_tab_pane is not None and _should_show_tab(cfg, "spatial"):
        _tab_specs.append(("Spatial Co-expression",
                           pn.Column(_make_tab_grouping(), companions_tab_pane,
                                     sizing_mode="stretch_width")))

    _tab_specs.append(("Composition", pn.Column(
        w["comp_grouping"],
        w.get("comp_grouping_choice") or pn.Spacer(height=0),
        pn.Column(cb["update_composition"], margin=0, sizing_mode="stretch_width",
                  css_classes=["tour-result"]),   # guided-tour hook (exploreseq/tour.py)
        sizing_mode="stretch_width",
    )))

    # ------------------------------------------------------------------
    # Cross-dataset/species: concordance plus recorded donor-pseudobulk
    # mouse-to-human subtype correspondence.
    # ------------------------------------------------------------------
    _xds_view = wide_radio_group(
        name="View", options=["Concordance", "Cross-species"],
        value="Concordance", margin=(2, 0, 6, 0), css_classes=["tour-view"])

    def _xds_panel(view):
        if view == "Concordance":
            return build_concordance_tab(data, w, cb, cfg=cfg)
        return build_crossspecies_tab(data, w, cb, cfg=cfg)

    _tab_specs.append(("Cross-dataset/species", pn.Column(
        _xds_view,
        pn.Column(pn.bind(_xds_panel, _xds_view), margin=0, sizing_mode="stretch_width",
                  css_classes=["tour-result"]),   # guided-tour hook (exploreseq/tour.py)
        sizing_mode="stretch_width")))

    _tab_specs.append(("FDA Drug Target Atlas", lambda: build_fda_atlas_tab(
        data, w, cb, cfg=cfg)))

    # NB: in-h5ad spatial (Slide-seq / Visium / Stereo-seq) no longer
    # uses a bottom tab — it lives in the MAIN canvas slot via the
    # layout toggle ("UMAP only / Shared / Spatial only"), matching the
    # DopaBase MERFISH UX. See _atlas_canvas + cb["spatial_pane"] below.

    # ------------------------------------------------------------------
    # Disease (PD/LBD) tab removed per user request (disease.py / scdrs_disease.py
    # modules kept in htabs/ but not wired into the UI).
    # ------------------------------------------------------------------

    if _should_show_tab(cfg, "scdrs"):
        # Gene inputs are only relevant when stratifying by Gene.
        _scdrs_gene_box = pn.Row(
            w["scdrs_split_gene_a"], w["scdrs_split_gene_b"],
            sizing_mode="stretch_width",
            styles={"gap": "12px", "width": "100%"},
            margin=(0, 0, 4, 0),
            visible=pn.bind(lambda m: m == "Gene", w["scdrs_split_mode"]))
        _scdrs_gene_mode_box = pn.Column(
            # 20px spacer stands in for the missing field label so the One
            # gene / Two genes buttons drop to the SAME baseline as the Trait /
            # Stratify-by dropdown boxes and the Run button (which uses the
            # same spacer trick).
            pn.Spacer(height=20),
            w["scdrs_split_gene_mode"],
            width=220,
            min_width=180,
            margin=(0, 0, 0, 0),
            visible=pn.bind(lambda m: m == "Gene", w["scdrs_split_mode"]))

        _scdrs_trait_box = pn.Column(
            w["scdrs_split_trait"],
            width=300,
            min_width=220,
            margin=(0, 0, 0, 0),
        )
        _scdrs_mode_box = pn.Column(
            w["scdrs_split_mode"],
            width=240,
            min_width=180,
            margin=(0, 0, 0, 0),
        )
        _scdrs_run_box = pn.Column(
            pn.Spacer(height=20),
            w["scdrs_split_run"],
            width=100,
            margin=(0, 0, 0, 0),
        )
        _scdrs_toolbar = pn.Column(
            pn.Row(
                _scdrs_trait_box,
                _scdrs_mode_box,
                _scdrs_gene_mode_box,
                _scdrs_run_box,
                sizing_mode="stretch_width",
                styles={"display": "flex", "flex-wrap": "wrap",
                        "gap": "12px 16px", "width": "100%",
                        "align-items": "flex-start",
                        "box-sizing": "border-box"},
                margin=(0, 0, 8, 0),
            ),
            _scdrs_gene_box,
            sizing_mode="stretch_width",
            margin=(0, 0, 0, 0),
        )

        _scdrs_stratified = pn.Column(
            _header_help(
                '<span style="font-size:13px;color:#334155;font-weight:600;">'
                'scDRS score comparison</span>',
                "scDRS scores each cell's expression of a trait's GWAS "
                "risk genes against matched control gene sets, giving a "
                "per-cell association z-score (precomputed). Bars show "
                "group mean ± 95% CI; per-cell scores overlap, so the "
                "signal is in the group means.", "scDRS help",
                margin=(6, 0, 4, 2)),
            _scdrs_toolbar,
            cb["scdrs_split_container"],
            sizing_mode="stretch_width",
        )

        # "Circuit" (disease-driven flow) only makes sense when the 3D brain is
        # wired -- it lights up the high-risk family's projection. Gate on
        # _brain_on so non-brain datasets keep the original three views.
        _scdrs_views = ["Heatmap", "Radar", "Stratified"]
        if _brain_on:
            _scdrs_views.append("Circuit")
        _scdrs_view = wide_radio_group(
            name="View", options=_scdrs_views,
            value="Heatmap", margin=(2, 0, 6, 0), css_classes=["tour-view"])

        def _scdrs_tab_grouping():
            """Grouping control for every scDRS view, minus the groupings this
            tab does not score by (constants.SCDRS_EXCLUDED_GROUPING_COLS)."""
            return _make_tab_grouping(exclude_cols=SCDRS_EXCLUDED_GROUPING_COLS)

        def _scdrs_panel(view):
            if view == "Heatmap":
                # inject cfg + the shared grouping control so the heatmap uses
                # trait_display(cfg) labels and cfg.cluster_groupings (HMoE
                # default) instead of the DopaBase cfg=None fallback. The module
                # reads these from its callbacks dict.
                return build_scdrs_heatmap_tab(
                    data, w, {**cb, "cfg": cfg,
                              "_make_tab_grouping": _scdrs_tab_grouping})
            if view == "Radar":
                return build_disease_radar_tab(data, w, cb, cfg=cfg)
            if view == "Circuit":
                return build_disease_circuit(data, w, cb, cfg=cfg)
            return _scdrs_stratified

        _tab_specs.append(("Disease Risk (scDRS)", pn.Column(
            _scdrs_view, pn.bind(_scdrs_panel, _scdrs_view),
            sizing_mode="stretch_width")))

    # Projections (3D striatum-in-brain) are NOT a tab -- they live in the MAIN
    # viewer as a layout toggle (UMAP / UMAP + Brain / Brain), wired below via
    # _brain_on + brain_area + _atlas_canvas.

    # Lazy + persistent analysis tabs. Panel's dynamic=True destroys the inactive
    # tab model and rebuilds it on every return, which made Plotly-heavy views feel
    # frozen. Attaching empty slots up front and filling each slot only on first
    # activation gives us both properties we need: no all-tabs startup payload,
    # and no remount cost after a tab has been visited.
    # tour-tabbody lets the tour scope a hook to whichever tab is OPEN: inactive slots are
    # collapsed to height 0 by _sync_bottom_tab_heights below, so "the one with a non-zero rect"
    # is exactly the active tab. That is what lets one `tour-view` hook serve three tabs.
    _bottom_tab_slots = [
        pn.Column(sizing_mode="stretch_width", margin=0,
                  css_classes=["tour-tabbody"])
        for _ in _tab_specs
    ]
    _bottom_tab_loaded = set()

    def _mount_bottom_tab(index):
        if index in _bottom_tab_loaded or not (0 <= index < len(_tab_specs)):
            return
        content = _tab_specs[index][1]
        if callable(content) and not isinstance(content, pn.viewable.Viewable):
            # Building a tab reads parquet and h5ad from disk. After the app has
            # been idle the OS has usually evicted those pages, so the first
            # click re-reads them (from the external drive in a local run) and
            # can take many seconds. Without this the slot is simply EMPTY for
            # that whole time, which reads as a broken tab rather than a slow
            # one. Show the label and a spinner while the build runs.
            slot = _bottom_tab_slots[index]
            slot.loading = True
            slot.objects = [pn.pane.HTML(
                '<div style="padding:26px 4px;font:12.5px Inter,sans-serif;'
                'color:#66727d">Loading '
                f'{html_escape(str(_tab_specs[index][0]))}…</div>',
                sizing_mode="stretch_width")]
            try:
                content = content()
            finally:
                slot.loading = False
        _bottom_tab_slots[index].objects = [content]
        _bottom_tab_loaded.add(index)

    _mount_bottom_tab(0)
    if os.environ.get("DOPABASE_PREWARM_FDA") == "1":
        fda_index = next(
            (index for index, (label, _) in enumerate(_tab_specs)
             if label == "FDA Drug Target Atlas"),
            None,
        )
        if fda_index is not None:
            _mount_bottom_tab(fda_index)
    bottom_tabs = pn.Tabs(
        *[
            (label, _bottom_tab_slots[index])
            for index, (label, _) in enumerate(_tab_specs)
        ],
        sizing_mode="stretch_width",
        dynamic=False,
        css_classes=["tour-tabs"],             # guided-tour hook (exploreseq/tour.py)
    )

    def _sync_bottom_tab_heights(active):
        # Bokeh sizes a non-dynamic Tabs layout against its largest child,
        # including hidden children. The prewarmed FDA atlas is much taller
        # than Differential Expression, which otherwise leaves a large blank
        # block under DE. Keep inactive persistent slots mounted but collapse
        # their layout contribution to zero.
        for index, slot in enumerate(_bottom_tab_slots):
            if index == active:
                slot.height = None
                slot.max_height = None
                slot.styles = {"overflow": "visible"}
            else:
                slot.height = 0
                slot.max_height = 0
                slot.styles = {"overflow": "hidden"}

    def _on_bottom_tab(event):
        _mount_bottom_tab(int(event.new))
        _sync_bottom_tab_heights(int(event.new))

    bottom_tabs.param.watch(_on_bottom_tab, "active")
    _sync_bottom_tab_heights(int(bottom_tabs.active))

    # Gene B (second gene) is only useful in two-gene contexts: UMAP gene /
    # co-expression colouring, and the Gene Correlation / Co-expression expression
    # views. Hide it on single-gene views (Gene Violin, Dotplot) so they don't show a
    # stray second gene box. (Owns gene_input_b.visible; callbacks only does colorscale.)
    def _sync_geneb_visible(*_):
        at = bottom_tabs.active
        tab_name = _tab_specs[at][0] if 0 <= at < len(_tab_specs) else ""
        on_expr = (tab_name == "Expression")
        two_gene_view = on_expr and _expr_view.value in ("Gene Correlation", "Co-expression")
        single_gene_view = on_expr and _expr_view.value in ("Gene Violin", "Dotplot")
        mode = w["color_mode"].value
        # Co-expression colouring ALWAYS needs Gene B (the main UMAP blend), regardless
        # of the bottom sub-view. Plain Gene mode shows it too (to add a partner and
        # auto-switch), except on single-gene analysis views where it's just noise.
        w["gene_input_b"].visible = (
            mode == "Co-expression" or two_gene_view
            or (mode == "Gene" and not single_gene_view))
    bottom_tabs.param.watch(_sync_geneb_visible, "active")
    _expr_view.param.watch(_sync_geneb_visible, "value")
    w["color_mode"].param.watch(_sync_geneb_visible, "value")
    _sync_geneb_visible()

    # ------------------------------------------------------------------
    # Main area
    # ------------------------------------------------------------------
    # Persistent Plotly panes: updates via Plotly.react() (no DOM rebuild).
    # plot_area  → UMAP / fallback message
    # pooled_area → spatial pane. In DopaBase HF mode this is the MERFISH
    # cross-modal pooled view. In generic-wrapper mode with in-h5ad
    # spatial, this is the generic Slide-seq/Visium scatter built from
    # adata.obsm['spatial'].
    plot_area = cb["plot_container"]
    # _brain_on / brain_area / _brain_controls created above (before the sidebar,
    # so the brain controls can dock in a sidebar card). brain_area is the brain
    # plot pane used by _atlas_canvas's brain branch.
    pooled_area = None
    if cfg is not None and data is not None and data.get("spatial") is not None \
            and not (cfg.spatial_meta and cfg.spatial_meta.imputation_model_path):
        # Generic in-h5ad spatial → replace pooled_area with our scatter.
        # embedded=True drops the per-pane header / Clear button / title /
        # legend so it visually peers with the UMAP canvas.
        pooled_area = build_spatial_tab_generic(data, w, cb, cfg, embedded=True)
    elif cfg is not None and cfg.spatial_meta \
            and cfg.spatial_meta.imputation_model_path \
            and Path(cfg.spatial_meta.imputation_model_path).exists():
        # Configured deployment WITH a separate MERFISH companion (DopaBase
        # pattern) → original combined container (brain + legend). A configured
        # dataset with NO spatial data leaves pooled_area None so the view is
        # UMAP-only (no "MERFISH unavailable" placeholder).
        pooled_area = pn.Row(
            cb["merfish_brain_col"], cb["merfish_legend"],
            sizing_mode="stretch_width", margin=(0, 0, 0, 0))

    # In-view rostral→caudal slice scrubber, built into the MERFISH canvas.
    # A SINGLE segmented RadioButtonGroup (one segment per coronal section,
    # rostral→caudal) — aligned by construction, no fragile button+HTML mix.
    # Clicking a segment jumps straight to that section. Bidirectionally linked
    # to merfish_slice_select so the rest of the app stays in sync.
    if bool(w["merfish_slice_select"].visible):
        _AP_ORDER = ["slicea", "sliceb", "slicec", "slicee", "sliceg"]
        # Explicitly inject the app's green active fill (the global rule does not
        # reliably reach this component's shadow root) so this segmented control
        # is visually identical to the Main-view switcher.
        # Buttons stretch to fill the right panel (5 equal segments) so none
        # clips; active fill inherits the app green to match the view switcher.
        _SCRUB_CSS = (
            ":host(.merf-scrub) .bk-btn-group { gap: 3px !important;"
            " width: 100% !important; }"
            ":host(.merf-scrub) .bk-btn { flex: 1 1 0 !important;"
            " min-width: 0 !important; width: auto !important;"
            " padding: 3px 0 !important; font-size: 11px !important;"
            " font-weight: 700 !important; min-height: 24px !important;"
            " border-radius: 6px !important; color: #7e8aa0 !important;"
            " border-color: #e2e6ec !important; }"
            ":host(.merf-scrub) .bk-btn.bk-active {"
            f" background: {CARD_ACTIVE_GREEN} !important; color: #ffffff"
            " !important; border-color: #27ae60 !important;"
            " box-shadow: 0 2px 6px rgba(39,174,96,0.30) !important; }"
        )
        _slice_rbg = pn.widgets.RadioButtonGroup(
            name="", options={str(i + 1): sl for i, sl in enumerate(_AP_ORDER)},
            value=w["merfish_slice_select"].value,
            button_type="default",
            sizing_mode="stretch_width", css_classes=["merf-scrub"],
            stylesheets=[_SCRUB_CSS],
        )
        # Two-way sync with the canonical slice widget.
        _slice_rbg.link(w["merfish_slice_select"], value="value")
        w["merfish_slice_select"].link(_slice_rbg, value="value")

        # Slice picker as a SECTION of the right-side panel, docked beneath the
        # legend (a hairline divider separates them) so legend + picker read as
        # one feature. flex:none keeps it pinned at the bottom while the legend
        # above it scrolls/expands.
        slice_section = pn.Column(
            pn.pane.HTML(
                '<div style="border-top:1px solid #eef0f3;'
                'margin:10px 2px 9px;"></div>', margin=0),
            pn.pane.HTML(card_header_html("Rostral &rarr; Caudal"),
                         margin=(0, 0, 4, 1)),
            _slice_rbg,
            sizing_mode="stretch_width",
            styles={"flex": "0 0 auto"},
            margin=(0, 0, 0, 0),
        )
    else:
        slice_section = None

    _right_rail = _right_rail_metrics()
    _RIGHT_W = _right_rail["width"]
    _RIGHT_PAD_X = _right_rail["pad_x"]
    _RIGHT_CONTENT_W = _right_rail["content_width"]
    # Narrow legend rail for human-brain Shared mode (UMAP + brain + legend all
    # fit); the full right rail (~280px) left the two plots too cramped.
    _SLIM_LEGEND_W = 200
    _RIGHT_RAIL_LIFT = 26
    _BOTTOM_TABS_GAP = 12

    # Stage header: keep only the cell-count chip in normal flow for DopaBase.
    # The main-view toggle lives at the top of the fixed right rail there, so it
    # does not make this row taller and push the UMAP/MERFISH canvas down.
    # Shown for ANY spatial source — separate MERFISH companion (DopaBase)
    # OR in-h5ad obsm['spatial'] (Slide-seq / Visium / generic).
    _spatial_on = cfg is None or _brain_on or bool(
        (cfg.spatial_meta and cfg.spatial_meta.imputation_model_path)
        or (cfg.spatial_present and data is not None
            and data.get("spatial") is not None))
    _right_rail_border = "1px solid #eef0f3"
    # Dock the View toggle into the right rail (above the legend) for BOTH the
    # DopaBase MERFISH app (cfg is None) AND the human brain atlas (_brain_on).
    # Otherwise the toggle lands in the full-width stage_header row above the
    # plot, and its ~180px of stacked buttons push the whole UMAP pane down,
    # leaving a dead band across the top-left of the viewer. Embedding it beside
    # the plot lets the UMAP fill from the top of the View area downward.
    _embed_toggle_in_right_rail = bool((cfg is None or _brain_on) and _spatial_on)
    _right_rail_lift = _RIGHT_RAIL_LIFT if _embed_toggle_in_right_rail else 0
    # 8px narrower than the content box so the buttons keep a guaranteed gap to
    # the rail's right border and can never be clipped by its overflow:hidden
    # (some browsers render the button text a hair wider than Chromium does).
    _view_toggle_w = (_RIGHT_CONTENT_W - 8 if _embed_toggle_in_right_rail
                      else _RIGHT_W)
    _view_toggle_styles = {"min-width": f"{_RIGHT_W}px",
                           "box-sizing": "border-box",
                           "padding": f"0 {_RIGHT_PAD_X}px 4px {_RIGHT_PAD_X}px"}
    if _embed_toggle_in_right_rail:
        _view_toggle_styles = {
            "flex": "0 0 auto",
            "box-sizing": "border-box",
            "min-width": "0",
            # Relative to whichever rail hosts it, not the widest one.
            "max-width": "100%",
            "overflow": "visible",
            # Match the cell-count pill's +6px translateY so the "View" header
            # stays vertically aligned with it (the -26px rail lift above was
            # tuned to align them; the pill nudge shifted it, this restores it).
            "transform": "translateY(6px)",
        }
    else:
        _view_toggle_styles["border-left"] = _right_rail_border
    _right_rail_toggle_css = """
    :host {
        width: 100% !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
        overflow: visible !important;
    }
    .bk-input-group,
    .bk-btn-group {
        width: 100% !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
        overflow: visible !important;
    }
    .bk-btn {
        min-width: 0 !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
        overflow: visible !important;
        text-overflow: clip !important;
    }
    """
    if _embed_toggle_in_right_rail:
        if _right_rail_toggle_css not in w["merfish_layout"].stylesheets:
            w["merfish_layout"].stylesheets = [
                *w["merfish_layout"].stylesheets, _right_rail_toggle_css]
        # Panel's default widget margin is (5, 10). Inside a 200px rail those
        # 10px insets push a stretched button group past the rail's right edge,
        # where overflow-x:hidden clips it.
        w["merfish_layout"].margin = (0, 0, 0, 0)

    if _brain_on:
        # Relabel the layout toggle for the AHBA midbrain map. Displayed labels
        # map to the same VALUES the _atlas_canvas branches already key on.
        w["merfish_layout"].options = {"UMAP": "UMAP only",
                                       "UMAP + Midbrain": "Shared",
                                       "Midbrain": "Spatial only"}
        w["merfish_layout"].value = "UMAP only"
        w["merfish_layout"].visible = True
    # In the rail the toggle must FIT ITS HOST, because two different rails host
    # it: the 250px _right_panel and the 200px slim column used by Brain-only
    # and Shared. A fixed _view_toggle_w (226, sized for the wide rail) is 32px
    # too wide for the slim one, whose overflow-x:hidden then cut the buttons
    # off -- the clipped "View" panel in Brain mode. Stretch instead of pinning.
    view_toggle = pn.Column(
        pn.pane.HTML(card_header_html("View"), margin=(0, 0, 4, 0),
                     sizing_mode="stretch_width"),
        w["merfish_layout"],
        sizing_mode="stretch_width" if _embed_toggle_in_right_rail else None,
        width=None if _embed_toggle_in_right_rail else _view_toggle_w,
        styles=_view_toggle_styles,
        margin=(0, 0, 8, 0) if _embed_toggle_in_right_rail else (0, 0, 0, 0),
    ) if _spatial_on else pn.Spacer(width=0)
    stage_header_items = [
        # Nudge the cell-count pill down a few px. translateY is a visual-only
        # shift (no layout flow), so the UMAP pane below does not move.
        pn.Column(cb["update_info"], margin=0,
                  styles={"transform": "translateY(6px)"}),
        pn.Spacer(sizing_mode="stretch_width"),
    ]
    if _spatial_on and not _embed_toggle_in_right_rail:
        stage_header_items.append(view_toggle)
    stage_header = pn.Row(
        *stage_header_items,
        sizing_mode="stretch_width",
        styles={"align-items": "start"},
        margin=(0, 2, 4, 2),
    )

    # One global right-side panel: legend (top, scrolls/expands) + slice picker
    # (bottom, only when a section is shown). Same element in every mode, so the
    # legend + picker read as a single webapp feature; in UMAP-only the picker is
    # dropped and the legend grows to fill its space.
    def _right_panel(include_slice):
        kids = []
        if _embed_toggle_in_right_rail:
            kids.append(view_toggle)
        kids.append(cb["merfish_legend"])
        if include_slice and slice_section is not None:
            kids.append(slice_section)
        right_panel_height = ATLAS_PLOT_HEIGHT + _right_rail_lift
        right_panel_styles = {
            "border-left": _right_rail_border,
            "box-sizing": "border-box",
            "padding": f"0 {_RIGHT_PAD_X}px 4px {_RIGHT_PAD_X}px",
            "overflow": "hidden",
            "display": "flex", "flex-direction": "column",
            "height": f"{right_panel_height}px",
        }
        return pn.Column(
            *kids,
            width=_RIGHT_W, height=right_panel_height,
            styles=right_panel_styles,
            margin=(-_right_rail_lift, 0, 0, 0) if _right_rail_lift
            else (0, 0, 0, 0))

    def _pane_col(content, overflow="hidden"):
        return pn.Column(content, sizing_mode="stretch_width",
                         height=ATLAS_PLOT_HEIGHT,
                         styles={"min-width": "0", "overflow": overflow,
                                 "height": f"{ATLAS_PLOT_HEIGHT}px"},
                         margin=(0, 0, 0, 0))

    def _atlas_canvas(layout_mode):
        # DopaBase (cfg is None): brain gets its OWN track, the legend + slice
        # live in the shared right panel. The plots sit in content-independent
        # grid tracks (fixed fr + fixed right px) so re-rendering never shifts
        # the UMAP.
        if cfg is None or _brain_on:
            # DopaBase uses the MERFISH brain pane; the human atlas uses the 3D
            # striatum brain. The slice scrubber (_right_panel(True)) is DopaBase-
            # only -- the human brain has no coronal sections.
            brain = cb["merfish_brain_col"] if cfg is None else brain_area
            _slice = cfg is None
            # The categorical legend describes the UMAP, so it follows the UMAP:
            # shown in UMAP-only and Shared, DROPPED in Brain-only (the 3D brain
            # carries its own family colorbar). A slim legend column keeps the
            # UMAP + brain + legend all fitting in human Shared mode.
            def _slim_legend():
                # Keep the View toggle docked at the top of the rail in Shared
                # mode too (it is embedded there, not in stage_header), so the
                # user can always switch back to UMAP-only / Brain-only.
                kids = []
                if _embed_toggle_in_right_rail:
                    kids.append(view_toggle)
                kids.append(cb["brain_guide"])
                kids.append(cb["merfish_legend"])
                return pn.Column(
                    *kids, width=_SLIM_LEGEND_W,
                    height=ATLAS_PLOT_HEIGHT,
                    styles={"overflow-y": "auto", "overflow-x": "hidden",
                            "min-width": "0",
                            "height": f"{ATLAS_PLOT_HEIGHT}px",
                            "padding": "0 2px 0 4px"},
                    margin=(0, 0, 0, 0))
            if layout_mode in ("MERFISH only", "Spatial only"):
                # Human 3D brain (cfg is not None): no UMAP -> drop the legend,
                # brain full width. Keep a slim right column holding just the
                # View toggle so the user can switch back out of Brain-only.
                if cfg is not None:
                    if _embed_toggle_in_right_rail:
                        return pn.Row(
                            _pane_col(brain),
                            pn.Column(view_toggle, cb["brain_guide"],
                                      width=_SLIM_LEGEND_W,
                                      height=ATLAS_PLOT_HEIGHT,
                                      styles={"min-width": "0", "overflow-x": "hidden",
                                              "padding": "0 2px 0 4px"},
                                      margin=(0, 0, 0, 0)),
                            sizing_mode="stretch_width",
                            styles={"display": "grid",
                                    "grid-template-columns":
                                        f"minmax(0,1fr) {_SLIM_LEGEND_W}px",
                                    "gap": "8px", "width": "100%",
                                    "max-width": "100%",
                                    "align-items": "start",
                                    "overflow": "visible"},
                            margin=(0, 0, 0, 0))
                    return _pane_col(brain)
                return pn.Row(
                    _pane_col(brain), _right_panel(_slice),
                    sizing_mode="stretch_width",
                    styles={"display": "grid",
                            "grid-template-columns": f"minmax(0,1fr) {_RIGHT_W}px",
                            "gap": "2px", "width": "100%", "max-width": "100%",
                            "align-items": "start", "overflow": "visible"},
                    margin=(0, 0, 0, 0))
            if layout_mode == "Shared":
                if cfg is None:
                    return pn.Row(
                        _pane_col(plot_area, overflow="visible"),
                        _pane_col(brain), _right_panel(_slice),
                        sizing_mode="stretch_width",
                        styles={"display": "grid",
                                "grid-template-columns":
                                    f"minmax(0,1.08fr) minmax(0,1fr) {_RIGHT_W}px",
                                "gap": "2px", "width": "100%", "max-width": "100%",
                                "align-items": "start", "overflow": "visible"},
                        margin=(0, 0, 0, 0))
                # Human brain Shared: UMAP + brain + a SLIM legend column.
                return pn.Row(
                    _pane_col(plot_area, overflow="visible"),
                    _pane_col(brain), _slim_legend(),
                    sizing_mode="stretch_width",
                    styles={"display": "grid",
                            "grid-template-columns":
                                f"minmax(0,1fr) minmax(0,1fr) {_SLIM_LEGEND_W}px",
                            "gap": "8px", "width": "100%", "max-width": "100%",
                            "align-items": "start", "overflow": "visible"},
                    margin=(0, 0, 0, 0))
            # UMAP only — picker dropped, legend expands to fill the panel.
            return pn.Row(
                _pane_col(plot_area), _right_panel(False),
                sizing_mode="stretch_width",
                styles={"display": "grid",
                        "grid-template-columns": f"minmax(0,1fr) {_RIGHT_W}px",
                        "gap": "2px", "width": "100%", "max-width": "100%",
                        "align-items": "start", "overflow": "visible"},
                margin=(0, 0, 0, 0))

        # ---- Generic wrapper (cfg is not None) keeps the original layout. ----
        # No spatial data → always UMAP-only, regardless of a stale layout_mode
        # (the view toggle is hidden in this case, but its value may persist).
        if not _spatial_on or pooled_area is None:
            # UMAP-only, but still show the right-rail categorical legend.
            return pn.Row(
                _pane_col(plot_area, overflow="visible"),
                _right_panel(False),
                sizing_mode="stretch_width",
            )
        # Generic "Spatial only" and DopaBase legacy "MERFISH only" both
        # mean "show only the right-hand canvas full-width".
        if layout_mode in ("MERFISH only", "Spatial only"):
            return pooled_area
        if layout_mode == "Shared":
            # Size each pane to the shape its content actually wants and CENTER
            # the group: the 3D UMAP cloud is round-ish (square pane), the
            # MERFISH coronal section is wide-and-short (capped-wide pane), and
            # the legend is a fixed strip. Equal flex made the UMAP pane too
            # wide, stranding the cloud on the left — fixed/capped widths fix it.
            # Cut the center dead-space: cap the UMAP pane so the round 3D
            # cloud actually fills it (no wide empty margins), and let MERFISH
            # take the remaining width so the section + far-right colorbar fill
            # the right side. Panes sit flush — minimal gap between them.
            # CSS GRID with fixed fractional tracks. Flexbox (even `flex:0 0 46%`)
            # still let a child's intrinsic content nudge its sibling during a
            # re-render, so the UMAP shifted whenever the MERFISH pane re-laid
            # itself out. Grid tracks are sized ONLY by the template, never by
            # content: `grid-template-columns: 0.85fr 1fr` is computed from the
            # container width alone, so re-rendering MERFISH cannot move the UMAP.
            # `min-width:0` on the children lets the plots shrink inside the
            # tracks instead of forcing overflow.
            return pn.Row(
                pn.Column(
                    plot_area,
                    sizing_mode="stretch_width",
                    styles={"min-width": "0", "overflow": "hidden"},
                    margin=(0, 0, 0, 0),
                ),
                pn.Column(
                    pooled_area,
                    sizing_mode="stretch_width",
                    styles={"min-width": "0", "overflow": "hidden"},
                    margin=(0, 0, 0, 0),
                ),
                sizing_mode="stretch_width",
                styles={"display": "grid",
                        "grid-template-columns": "minmax(0, 0.98fr) minmax(0, 1fr)",
                        "gap": "12px", "width": "100%", "max-width": "100%",
                        "align-items": "start", "overflow": "hidden"},
                margin=(0, 0, 0, 0),
            )
        # "UMAP only" (default)
        return plot_area

    atlas_canvas = pn.panel(
        pn.bind(_atlas_canvas, w["merfish_layout"]),
        sizing_mode="stretch_width",
    )

    _brand = (getattr(cfg, "display_title", None) or _FOOTER_DEFAULT_BRAND)
    _credit = (getattr(cfg, "footer_html", None) or _FOOTER_DEFAULT_CREDIT)
    footer = pn.pane.HTML(
        _FOOTER_HTML.format(brand=_brand, credit=_credit),
        sizing_mode="stretch_width",
        margin=(0, 0, 0, 0),
    )

    # CSS overrides for FastListTemplate card margins
    hover_js = pn.pane.HTML(
        """<style>
        #main .card-margin { margin: 0 !important; padding: 0 !important; }
        #main fast-card, fast-card { --card-padding: 0; --card-fill-color: #f5f7fa; --stroke-width: 0; --card-box-shadow: none; --elevation: 0; --neutral-fill-card-rest: #f5f7fa; --neutral-stroke-layer-rest: transparent; }
        .main-margin, #main .main-margin { margin: 0 !important; margin-top: 0 !important; }
        </style>""",
        height=0, width=0, margin=0,
    )

    # Viewport-aware sizing: cap the atlas canvas wrapper at
    # calc(100vh - <chrome>) so the analysis-tab strip below it is
    # ALWAYS visible above the fold, regardless of monitor size.
    # Chrome budget breakdown:
    #   ~ 56 px HF Spaces top frame
    #   ~ 70 px DopaBase header
    #   ~ 22 px update_info bar
    #   ~ 56 px layout_toggle_row
    #   ~ 60 px tab header strip (the affordance!)
    #   ~ 20 px assorted gutters
    # → ~ 284 px. Round up to 300 for a small safety margin so the tabs
    # have a few pixels of content visible too.
    viewport_css = pn.pane.HTML(
        """<style>
        /* Let the atlas canvas render at its natural height — clipping it to
           the viewport was cutting off the bottom of the plots on shorter
           screens. The page scrolls to reach the tab strip if needed. */
        .atlas-canvas-wrapper {
            overflow: visible;
        }
        </style>""",
        height=0, width=0, margin=0,
    )

    atlas_canvas_wrapped = pn.Column(
        atlas_canvas,
        css_classes=["atlas-canvas-wrapper"],
        sizing_mode="stretch_width",
        margin=(0, 0, 0, 0),
    )

    # The unified "stage": header + plot grid (UMAP | brain+scrubber | legend)
    # inside ONE subtly-framed panel, so the workspace reads as a single
    # instrument rather than scattered floating cards.
    stage = pn.Column(
        stage_header,
        atlas_canvas_wrapped,
        styles={"background": "#ffffff", "border": "1px solid #e8eaed",
                "border-radius": "12px",
                "box-shadow": "0 1px 4px rgba(20,30,50,0.05)",
                "padding": "6px 10px 8px"},
        sizing_mode="stretch_width",
        margin=(0, 0, 0, 0),
    )

    main_area = pn.Column(
        hover_js,
        viewport_css,
        stage,
        pn.Spacer(height=_BOTTOM_TABS_GAP),
        # The "?" chip sits ON the tab strip, at its right end, rather than floating in a row of
        # its own above it: absolutely positioned inside a relative wrapper so it costs no layout
        # height and stays welded to the strip at any width. It resolves its chapter in the
        # browser from whichever tab is active (exploreseq/tour.py `__dopabaseTourTab`), so one
        # chip covers all six tabs.
        pn.Column(
            bottom_tabs,
            pn.Column(tour_tab_button(pn), width=20, height=20, margin=(0, 0, 0, 0),
                      styles={"position": "absolute", "right": "8px", "top": "9px",
                              "z-index": "6"}),
            styles={"position": "relative"},
            sizing_mode="stretch_width", margin=(0, 0, 0, 0),
        ),
        footer,
        sizing_mode="stretch_width",
        margin=(0, 5, 0, 5),
    )

    # ------------------------------------------------------------------
    # Template
    # ------------------------------------------------------------------
    main_content = []
    if nav is not None:
        main_content.append(nav)
    main_content.append(main_area)

    _title = (getattr(cfg, "display_title", None)
              or ("DopaBase Human" if cfg is None else f"exploreSeq · {cfg.name}"))
    template = pn.template.FastListTemplate(
        title=_title,
        sidebar=[sidebar],
        main=main_content,
        accent_base_color="#27ae60",
        header_background="#1a1a2e",
        sidebar_width=310,
        theme_toggle=False,
    )

    return template
