"""Build the explorer page for a given DatasetConfig.

Extracted from app.py so both the HuggingFace entrypoint (app.py) and the
single-process launch wizard (unified_app.py) build the explorer the same way.

Why the imports are lazy: layout/v3_tabs capture the precompute directories from
EXPLORESEQ_TREE_DIR / EXPLORESEQ_PROG_DIR at *import* time. So this function sets
those env vars from the config FIRST, then imports the explorer modules — which
is what lets the wizard precompute and then build the explorer in the same
process (the modules must not be imported before precompute has run).
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
from html import escape as html_escape

from .constants import DUPLICATE_GROUPING_COLS

APP_DIR = Path(__file__).resolve().parents[1]          # app/
DEFAULT_DATA_PATH = APP_DIR / "data" / "explorer_consensus_slim.h5ad"
META_PATH = APP_DIR / "data" / "meta.json"
MARKERS_DIR = APP_DIR / "data" / "markers"


#: Donors whose released disease label contradicts the project's canonical
#: cohort. Kamath donor 4775 is annotated LBD in the CELLxGENE release but is a
#: PD donor in the curated cohort (Ctrl 8 / PD 7 / LBD 3), so leaving it makes
#: every PD-vs-control view in the app run on 6 PD donors instead of 7.
DONOR_DISEASE_OVERRIDES = {"4775": "PD"}

#: The release carries two spellings of the same control group, which surface as
#: two separate options under a label promising three.
DISEASE_STATUS_ALIASES = {"Control": "Ctrl"}


def _normalise_disease_status(data):
    """Collapse duplicate control spellings and apply donor label corrections."""
    if not isinstance(data, dict):
        return
    obs = data.get("obs")
    if obs is None or "disease_status" not in obs.columns:
        return
    status = obs["disease_status"].astype(str)
    status = status.replace(DISEASE_STATUS_ALIASES)
    if "donor" in obs.columns and DONOR_DISEASE_OVERRIDES:
        donor = obs["donor"].astype(str)
        for donor_id, corrected in DONOR_DISEASE_OVERRIDES.items():
            status = status.mask(donor.eq(donor_id), corrected)
    obs["disease_status"] = status.astype("category")


def _normalise_integrated_colour_modes(data):
    """Fix the "Color by" menu's two names for one clustering.

    `uns["color_ui"]` (baked into the h5ad) offers Subtype -> "Consensus"
    (consensus_subtype) AND a standalone "Integrated clusters" mode
    (integrated_leiden). Those are the SAME partition: ARI = 1.0 with a perfect
    17 <-> 17 bijection. Colouring by the numeric form adds nothing and loses
    the curated palette, so keep the named one and rename it for what it is.
    Done here rather than by rewriting the h5ad, which is a drive artifact.
    """
    if not isinstance(data, dict):
        return
    cu = data.get("color_ui")
    if not isinstance(cu, dict) or not isinstance(cu.get("modes"), list):
        return
    duplicate = DUPLICATE_GROUPING_COLS.get("integrated_leiden")
    named_present = any(
        s.get("col") == duplicate
        for m in cu["modes"] for s in (m.get("sources") or [])
    ) or any(m.get("col") == duplicate for m in cu["modes"])
    if named_present:
        cu["modes"] = [m for m in cu["modes"]
                       if m.get("col") != "integrated_leiden"]
    for mode in cu["modes"]:
        for source in mode.get("sources") or []:
            if source.get("col") == duplicate and source.get("label") == "Consensus":
                source["label"] = "Integrated"


def _inject_family_anxa1(data, cfg):
    """Add a 'Family + Anxa1' grouping (Anxa1 = Sox6:Tafa1 + Sox6:Vcan, split out
    of Sox6) so the UMAP can colour by Anxa1/Sox6/Calb1/Gad2 -- matching the
    extended figure. Runtime-derived from hmoe_subtype + family, so it needs no
    h5ad / config change. No-op unless those columns exist."""
    if cfg is None or not isinstance(data, dict):
        return
    obs = data.get("obs")
    if obs is None or "hmoe_subtype" not in obs.columns \
            or "family" not in obs.columns:
        return
    from .constants import FAMILY_COLORS
    from .config.schema import ClusterGrouping
    if "family_anxa1" not in obs.columns:
        hmoe = obs["hmoe_subtype"].astype(str)
        obs["family_anxa1"] = np.where(
            hmoe.isin(["Sox6:Tafa1", "Sox6:Vcan"]), "Anxa1",
            obs["family"].astype(str))
    pbc = data.setdefault("palette_by_col", {})
    pbc["family_anxa1"] = {lbl: FAMILY_COLORS.get(lbl, "#888888")
                           for lbl in obs["family_anxa1"].astype(str).unique()}
    # color_ui mode so the UMAP "Color by" dropdown offers it (colours via
    # palette_by_col["family_anxa1"], exactly like the existing "Family" mode).
    cu = data.get("color_ui")
    if isinstance(cu, dict) and isinstance(cu.get("modes"), list) \
            and not any(m.get("label") == "Family + Anxa1" for m in cu["modes"]):
        midx = next((i + 1 for i, m in enumerate(cu["modes"])
                     if m.get("col") == "family"), len(cu["modes"]))
        cu["modes"].insert(midx, {"label": "Family + Anxa1",
                                  "col": "family_anxa1"})
    cgs = getattr(cfg, "cluster_groupings", None)
    if cgs is not None and "family_anxa1" not in [g.obs_column for g in cgs]:
        idx = next((i + 1 for i, g in enumerate(cgs) if g.obs_column == "family"),
                   len(cgs))
        cgs.insert(idx, ClusterGrouping(key="family_anxa1",
                                        display_name="Family + Anxa1",
                                        obs_column="family_anxa1"))


def build_explorer_page(cfg=None, data_path: Path | None = None, nav=None):
    """Return the servable explorer layout for ``cfg`` (None → DopaBase default).

    Mirrors the historical app.py module body exactly; only difference is it is
    a callable so it can run after the wizard, with env vars set just-in-time.
    """
    # Point the explorer's precompute-dir env vars at this dataset BEFORE the
    # modules that read them are imported.
    if cfg is not None:
        if getattr(cfg, "tree_artifact_dir", None):
            os.environ["EXPLORESEQ_TREE_DIR"] = str(cfg.tree_artifact_dir)
        if getattr(cfg, "precompute_dir", None):
            os.environ["EXPLORESEQ_PROG_DIR"] = str(Path(cfg.precompute_dir) / "gene_programs")
        if data_path is None:
            data_path = cfg.h5ad_path
    if data_path is None:
        data_path = DEFAULT_DATA_PATH

    # Fail VISIBLY, not blankly. With the external drive unmounted the loader
    # raised inside the per-session handler, which Panel swallows into an empty
    # document: the server answered HTTP 200 with a 4.8 KB page and no content,
    # so an unmounted drive was indistinguishable from a broken app. Say so.
    if data_path is not None and not Path(data_path).is_file():
        import panel as _pn
        return _pn.Column(_pn.pane.HTML(
            "<div style='font:14px Inter,sans-serif;color:#7f1d1d;"
            "background:#fef2f2;border:1px solid #fecaca;border-radius:8px;"
            "padding:16px;max-width:760px;margin:40px auto;'>"
            "<b>Data file not found.</b><br><br>"
            f"Expected the atlas at:<br><code>{html_escape(str(data_path))}</code>"
            "<br><br>If this path is on an external drive, mount it and restart "
            "the app. The browser cannot start without it.</div>"))

    from .data import create_data_loader
    from .widgets import create_widgets
    from .callbacks import create_callbacks
    from .layout import build_layout

    (load_data, get_gene_expression, get_alra_expression,
     load_marker_node_options, load_marker_genes) = create_data_loader(
        data_path, META_PATH, MARKERS_DIR, cfg=cfg)

    data = load_data()
    _normalise_disease_status(data)
    _normalise_integrated_colour_modes(data)
    _inject_family_anxa1(data, cfg)
    widgets = create_widgets(data, cfg=cfg)
    callbacks = create_callbacks(
        data, widgets, get_gene_expression, get_alra_expression, cfg=cfg)
    marker_node_options = load_marker_node_options()
    return build_layout(widgets, callbacks, marker_node_options,
                        load_marker_genes, nav=nav, data=data, cfg=cfg,
                        get_gene_expression=get_gene_expression,
                        get_alra_expression=get_alra_expression)
