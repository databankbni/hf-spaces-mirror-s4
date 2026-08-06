"""Widget definitions with conditional visibility logic."""

import panel as pn

from .constants import CAMERA_PRESETS, TRAIT_DISPLAY, trait_display


def _vertical_pill_css():
    """CSS for the vertical right-rail view switcher."""
    return """
    :host {
        width: 100% !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
    }
    .bk-input-group {
        width: 100% !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
    }
    .bk-btn-group {
        display: flex !important; flex-direction: column !important;
        width: 100% !important; max-width: 100% !important; gap: 4px !important;
        box-sizing: border-box !important;
    }
    .bk-btn {
        width: 100% !important; max-width: 100% !important;
        min-width: 0 !important; flex: none !important;
        display: flex !important; align-items: center !important;
        justify-content: center !important; min-height: 24px !important;
        height: auto !important;
        font-size: 11px !important; padding: 3px 2px !important;
        border-radius: 6px !important; font-weight: 700 !important;
        box-sizing: border-box !important;
        overflow: hidden !important; text-overflow: ellipsis !important;
        white-space: nowrap !important;
        color: #7e8aa0 !important; border-color: #e2e6ec !important;
    }
    .bk-btn.bk-active {
        background: linear-gradient(135deg, #2ecc71, #27ae60) !important;
        color: #fff !important; border-color: #27ae60 !important;
        box-shadow: 0 2px 6px rgba(39,174,96,0.30) !important;
    }
    """


def create_widgets(data, cfg=None):
    """Create all widgets and return them as a namespace dict.

    Parameters
    ----------
    data : dict
        The loaded data dict from data.load_data().
    cfg : DatasetConfig, optional
        When provided (generic-wrapper mode), `cluster_grouping` options
        come from `cfg.cluster_groupings` and GSEA defaults to cfg.species.
        When None, behaves exactly as before (DopaBase / HF-identical).
    """
    obs = data["obs"]

    # cfg-driven grouping options for the analysis tabs (scDRS, cross-tab, ...).
    # Generic mode: build from cfg.cluster_groupings (display_name -> display_name,
    # since _resolve_grouping_vals keys off display_name) and default to the HMoE
    # grouping when one exists. DopaBase (cfg is None) keeps the legacy terse trio.
    def _grouping_optmap_and_default():
        if cfg is not None and cfg.cluster_groupings:
            opts = {g.display_name: g.display_name for g in cfg.cluster_groupings}
            default = next(
                (g.display_name for g in cfg.cluster_groupings
                 if g.key == "hmoe" or g.obs_column == "hmoe_subtype"
                 or "hmoe" in g.display_name.lower()),
                cfg.cluster_groupings[0].display_name,
            )
            return opts, default
        opts = {"Consensus": "K-means", "Gaertner and Oram": "Gaertner",
                "Yaghmaeian": "Yaghmaeian"}
        return opts, "K-means"

    _grp_optmap, _grp_default = _grouping_optmap_and_default()

    # --- View controls ---
    _EQUAL_BTN_CSS = """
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
    # Vertical full-width pill stack for the right-sidebar view toggle.
    _VERT_PILL_CSS = _vertical_pill_css()
    view_mode = pn.widgets.RadioButtonGroup(
        name="Dimensions",
        options=["3D", "2D"],
        value="3D",
        button_type="default",
        button_style="outline",
        sizing_mode="stretch_width",
        stylesheets=[_EQUAL_BTN_CSS],
    )
    umap_type = pn.widgets.RadioButtonGroup(
        name="UMAP Type",
        options=["Default", "PAGA"],
        value="PAGA",
        button_type="default",
        button_style="outline",
        sizing_mode="stretch_width",
        stylesheets=[_EQUAL_BTN_CSS],
    )
    # Optional human-DA dataset switch (Integrated / Kamath / Siletti). Present
    # only when the h5ad carries uns["dataset_switch"]; hidden otherwise.
    _ds = data.get("dataset_switch")
    dataset_mode = pn.widgets.RadioButtonGroup(
        name="Dataset",
        options=[m["label"] for m in _ds["modes"]] if _ds else ["Integrated"],
        value=(_ds["modes"][0]["label"] if _ds else "Integrated"),
        button_type="default",
        button_style="outline",
        sizing_mode="stretch_width",
        stylesheets=[_EQUAL_BTN_CSS],
        visible=bool(_ds),
        css_classes=["tour-dataset"],          # guided-tour hook (exploreseq/tour.py)
    )
    # Integration-method selector (scVI / RPCA / scCRAFT) for the integrated view.
    _ms = data.get("method_switch")
    _ms_labels = [m["label"] for m in _ms["methods"]] if _ms else ["RPCA"]
    method_mode = pn.widgets.RadioButtonGroup(
        name="Method",
        options=_ms_labels,
        value=((_ms.get("default") if _ms and _ms.get("default") in _ms_labels
                else _ms_labels[0])),
        button_type="default", button_style="outline",
        sizing_mode="stretch_width", stylesheets=[_EQUAL_BTN_CSS],
        visible=bool(_ms),
    )
    camera_view = pn.widgets.Select(
        name="Camera Angle",
        options=list(CAMERA_PRESETS.keys()),
        value="Default 3D",
        sizing_mode="stretch_width",
    )
    reset_view_btn = pn.widgets.Button(
        name="Reset View", button_type="light", sizing_mode="stretch_width",
    )
    point_size = pn.widgets.FloatSlider(
        name="Point Size", start=0.5, end=5.0, step=0.5, value=2.5,
        sizing_mode="stretch_width",
    )
    # MERFISH-specific widgets: only shown when there's a SEPARATE MERFISH
    # companion h5ad pointed to by cfg.spatial_meta.imputation_model_path
    # (DopaBase pattern). In-h5ad spatial coords (Slide-seq, Visium) get
    # the new generic Spatial tab instead and don't need this pill.
    def _has_merfish_companion(c):
        if c is None:
            return True  # DopaBase HF path: always show
        sm = getattr(c, "spatial_meta", None)
        return bool(sm and sm.imputation_model_path)
    _has_merfish = _has_merfish_companion(cfg)
    merfish_point_size = pn.widgets.FloatSlider(
        name="MERFISH Point Size", start=0.3, end=4.0, step=0.1, value=1.5,
        sizing_mode="stretch_width", visible=_has_merfish,
    )
    merfish_slice_filter = pn.widgets.MultiChoice(
        name="MERFISH slices",
        options=["slicea", "sliceb", "slicec", "slicee", "sliceg"],
        value=["slicea", "sliceb", "slicec", "slicee", "sliceg"],
        sizing_mode="stretch_width", visible=False,  # legacy pooled view (hidden)
    )
    # One slice at a time, AP-ordered (rostral -> caudal). Only the 5
    # bilaterally-symmetric slices have a registered tissue backdrop + atlas;
    # d (AP 4) and f (AP 6) were excluded by the symmetry filter and can't be
    # spatially aligned, so they're not offered here.
    merfish_slice_select = pn.widgets.Select(
        name="Slice",
        options=["slicea", "sliceb", "slicec", "slicee", "sliceg"],
        value="slicea", sizing_mode="stretch_width", visible=_has_merfish,
    )
    # Confident subtype-labelled subset vs the full Th+ DA population.
    merfish_population = pn.widgets.RadioButtonGroup(
        name="Population",
        options=["Confident", "Full DA"],
        value="Confident", button_type="default",
        sizing_mode="stretch_width", visible=_has_merfish,
        stylesheets=[_EQUAL_BTN_CSS],
    )
    # Imputed (.X, all genes) vs Measured (raw panel counts; panel genes only).
    merfish_expr_source = pn.widgets.RadioButtonGroup(
        name="Gene values",
        options=["Imputed", "Measured"],
        value="Imputed", button_type="default",
        sizing_mode="stretch_width", visible=_has_merfish,
        stylesheets=[_EQUAL_BTN_CSS],
    )
    merfish_show_backdrop = pn.widgets.Checkbox(
        name="Show tissue (grey cells)",
        value=True, visible=_has_merfish,
    )
    opacity_slider = pn.widgets.FloatSlider(
        name="Opacity", start=0.1, end=1.0, step=0.05, value=0.7,
        sizing_mode="stretch_width",
    )

    # --- Cluster grouping (cross-tab basis) ---
    # Drives label-column selection across DE, Violin, Cross-Tab, Tree,
    # Programs, MERFISH, and scDRS. Stored in SelectionStore.grouping.
    # Vertical orientation so the three button labels never truncate in
    # the narrow sidebar — the horizontal RadioButtonGroup was squeezing
    # "Yaghmaeian" (the longest label) below readable size.
    # cfg-driven grouping options (generic wrapper); fallback to DopaBase trio.
    if cfg is not None and cfg.cluster_groupings:
        _grouping_options = [g.display_name for g in cfg.cluster_groupings]
        # Default to the HMoE subtype grouping (not the first = Family), matching
        # the scDRS/tab grouping default, so "Cluster grouping" never starts on
        # Family.
        _grouping_default = next(
            (g.display_name for g in cfg.cluster_groupings
             if g.key == "hmoe" or g.obs_column == "hmoe_subtype"
             or "hmoe" in g.display_name.lower()),
            _grouping_options[0])
    else:
        # display label -> terse internal value (values unchanged downstream).
        # This is the MAIN-view grouping (Color Mode), the only place that
        # spells out "et al."; other tabs use the shorter credit. Consensus
        # leads the order everywhere.
        _grouping_options = {"Consensus": "K-means",
                             "Gaertner and Oram et al.": "Gaertner",
                             "Yaghmaeian et al.": "Yaghmaeian"}
        _grouping_default = "K-means"  # Consensus is the default grouping
    cluster_grouping = pn.widgets.RadioButtonGroup(
        name="Cluster grouping",
        options=_grouping_options,
        value=_grouping_default,
        button_type="default", button_style="outline",
        orientation="vertical",
        sizing_mode="stretch_width",
    )

    # --- Color mode ---
    # In generic-wrapper mode the option list is built from what actually
    # exists in this dataset: "Family" only if the obs has a family-style
    # column, "scDRS" only if cfg.continuous_columns has scdrs_*, "Cluster
    # Purity" only if data["purity_arrays"] is non-empty. Hidden options
    # would otherwise dead-end (empty dropdowns, useless toggles).
    _family_candidates = ("pred_family", "true_family", "family",
                          "Family", "FAMILY")
    _has_family = any(c in obs.columns for c in _family_candidates)
    _has_scdrs = any(c.startswith("scdrs_") for c in obs.columns) or (
        cfg is not None and any(c.startswith("scdrs_")
                                 for c in (cfg.continuous_columns or []))
    )
    _has_purity = bool(data.get("purity_arrays"))
    _has_sample = any(c in obs.columns for c in
                      ("sample", "orig.ident", "donor", "donor_label"))
    _has_qc = any(c in obs.columns for c in
                  ("nCount_RNA", "nFeature_RNA", "n_counts", "n_genes",
                   "percent.mt", "percent_mito", "percent_mt"))
    # color_ui (human-DA): dropdown = the configured category modes + Gene.
    _cu = data.get("color_ui")
    if _cu:
        _color_opts = [m["label"] for m in _cu.get("modes", [])] + ["Gene", "Co-expression"]
        if _has_scdrs:
            # scDRS per-trait colouring (the "scDRS Trait" selector + the scDRS
            # branch in callbacks already exist); it was only missing from the
            # color_ui dropdown, so the human-DA browser could not colour by it.
            _color_opts.append("scDRS")
        _color_default = _cu.get("default", _color_opts[0])
    else:
        _color_opts = ["Cluster"]
        if _has_family:
            _color_opts.append("Family")
        _color_opts.extend(["Gene", "Co-expression", "Gene Set"])
        if _has_scdrs:
            _color_opts.append("scDRS")
        if _has_sample:
            _color_opts.append("Sample")
        if _has_qc:
            _color_opts.append("QC")
        _color_default = "Cluster"
    color_mode = pn.widgets.Select(
        name="Color by",
        options=_color_opts,
        value=_color_default,
        sizing_mode="stretch_width",
        css_classes=["tour-colorby"],          # guided-tour hook (exploreseq/tour.py)
    )
    # Subtype-source toggle (Ground truth / HMoE), shown only for the Subtype mode.
    _sub_sources = []
    _sub_mode_label = None
    for m in (_cu.get("modes", []) if _cu else []):
        if "sources" in m:
            _sub_sources = [s["label"] for s in m["sources"]]
            _sub_mode_label = m["label"]
            break
    # Default the subtype source to HMoE (the project-wide mandatory default), not
    # the config's first source (Consensus); fall back to the first if absent.
    _sub_default = next((s for s in _sub_sources if "hmoe" in s.lower()),
                        (_sub_sources[0] if _sub_sources else "Ground truth"))
    subtype_source = pn.widgets.RadioButtonGroup(
        name="Subtype source",
        options=_sub_sources or ["Ground truth"],
        value=_sub_default,
        button_type="default", button_style="outline",
        sizing_mode="stretch_width", stylesheets=[_EQUAL_BTN_CSS],
        visible=bool(_sub_sources),
        css_classes=["tour-subtype-source"],   # guided-tour hook (exploreseq/tour.py)
    )
    subtype_source._mode_label = _sub_mode_label  # which color_mode reveals it
    # Gene-expression colorscale picker (applies to UMAP + MERFISH gene mode).
    gene_colorscale = pn.widgets.Select(
        name="Gene colorscale",
        options=["Reds", "Cool-warm", "Viridis", "Inferno"],
        value="Reds", sizing_mode="stretch_width",
    )

    # --- Gene expression ---
    gene_input = pn.widgets.AutocompleteInput(
        name="Gene A",
        options=sorted(data["gene_names"]),
        case_sensitive=False,
        restrict=False,
        placeholder="e.g. Th, Sox6",
        min_characters=2,
        sizing_mode="stretch_width",
        css_classes=["tour-gene"],             # guided-tour hook (exploreseq/tour.py)
    )
    gene_input_b = pn.widgets.AutocompleteInput(
        name="Gene B (optional → co-expression)",
        options=sorted(data["gene_names"]),
        case_sensitive=False,
        restrict=False,
        placeholder="Add a 2nd gene to co-express",
        min_characters=2,
        sizing_mode="stretch_width",
    )
    # Drives BOTH the UMAP and the AHBA midbrain map, which is why the third
    # option is no longer named after a method: the single-nucleus side imputes
    # with ALRA, the microarray side with LLSimpute. "Imputed" is the only label
    # true of both. (dotplot.py and coexpr.py keep "ALRA (Imputed)" on their own
    # selectors -- those tabs really are ALRA-only.)
    log_transform = pn.widgets.Select(
        name="Expression Scale",
        options=["Raw", "Normalized", "Imputed"],
        value="Normalized",
        sizing_mode="stretch_width",
    )

    # --- Gene set ---
    gene_set_input = pn.widgets.TextAreaInput(
        name="Gene Set (comma-separated)",
        placeholder="E.g. Th, Sox6, Ddc, Calb1, Slc6a3...",
        height=80,
        sizing_mode="stretch_width",
    )

    # --- scDRS ---
    # Trait list is dataset-driven: cfg.scdrs.traits / scdrs_* columns, falling
    # back to the legacy DopaBase traits when cfg is None.
    _trait_map = trait_display(cfg)
    _trait_opts = {v: k for k, v in _trait_map.items()}
    _trait_default = next(iter(_trait_map), "pd")
    scdrs_trait = pn.widgets.Select(
        name="scDRS Trait",
        options=_trait_opts,
        value=_trait_default,
        sizing_mode="stretch_width",
    )
    scdrs_score_type = pn.widgets.Select(
        name="Score type",
        options=["Per Cell", "Per Group"],
        value="Per Group",
        width=140,
    )
    scdrs_grouping = pn.widgets.Select(
        name="Group by",
        options=dict(_grp_optmap),
        value=_grp_default,
        sizing_mode="stretch_width",
    )

    # --- scDRS gene-split analysis (bottom tab) ---
    scdrs_split_trait = pn.widgets.Select(
        name="Trait",
        options=_trait_opts,
        value=_trait_default,
        sizing_mode="stretch_width",
    )
    scdrs_split_mode = pn.widgets.Select(
        name="Stratify by",
        options={"Gene": "Gene", **_grp_optmap},
        value="Gene",
        sizing_mode="stretch_width",
    )
    scdrs_split_gene_mode = pn.widgets.RadioButtonGroup(
        name="Gene split",
        options=["One gene", "Two genes"],
        value="One gene",
        button_type="default",
        button_style="outline",
        sizing_mode="stretch_width",
        # match the 34px height of the Trait/Stratify-by dropdowns + Run button
        # so the buttons line up on BOTH edges, not just their tops.
        stylesheets=[_EQUAL_BTN_CSS,
                     ".bk-btn-group .bk-btn { height: 34px !important; }"],
    )

    # Label Cross-Tab: explicit row-axis and column-axis grouping pickers, so the
    # user chooses exactly which two groupings to cross-tabulate (instead of an
    # auto-paired partner). cfg-driven from cluster_groupings (display_name, which
    # _resolve_grouping_vals understands); rows default to HMoE, columns to the
    # first other grouping. DopaBase (cfg None) keeps the legacy terse trio.
    if cfg is not None and cfg.cluster_groupings:
        _xt_opts = dict(_grp_optmap)
        _xt_row_default = _grp_default
        _xt_col_default = next(
            (v for v in _xt_opts.values() if v != _xt_row_default),
            _xt_row_default)
    else:
        _xt_opts = {"Consensus": "K-means", "Gaertner and Oram": "Gaertner",
                    "Yaghmaeian": "Yaghmaeian"}
        _xt_row_default = "K-means"
        _xt_col_default = "Gaertner"
    crosstab_row_group = pn.widgets.RadioButtonGroup(
        name="Rows", options=_xt_opts, value=_xt_row_default,
        button_type="default", button_style="outline",
        sizing_mode="stretch_width",
    )
    crosstab_col_group = pn.widgets.RadioButtonGroup(
        name="Columns", options=_xt_opts, value=_xt_col_default,
        button_type="default", button_style="outline",
        sizing_mode="stretch_width",
    )
    scdrs_split_gene_a = pn.widgets.AutocompleteInput(
        name="Gene A",
        options=sorted(data["gene_names"]),
        case_sensitive=False,
        restrict=False,
        placeholder="e.g. Sox6, Th, Snca",
        min_characters=2,
        sizing_mode="stretch_width",
    )
    scdrs_split_gene_b = pn.widgets.AutocompleteInput(
        name="Gene B (optional)",
        options=sorted(data["gene_names"]),
        case_sensitive=False,
        restrict=False,
        placeholder="e.g. Calb1 (creates 2x2 grid)",
        min_characters=2,
        sizing_mode="stretch_width",
    )
    scdrs_split_run = pn.widgets.Button(
        name="Run", button_type="primary", width=100,
    )

    # --- Cluster Purity --- (purity of Leiden clusters against reference labels)
    _purity_opts = {k: k for k in data.get("purity_arrays", {}).keys()}
    if not _purity_opts:
        _purity_opts = {"N/A": "N/A"}
    purity_metric = pn.widgets.Select(
        name="Purity Reference",
        options=_purity_opts,
        value=list(_purity_opts.values())[0],
        sizing_mode="stretch_width",
    )

    # --- QC --- (columns vary between LRRK2 and consensus datasets)
    _qc_candidates = [
        ("nCount_RNA", "nCount_RNA"),
        ("nFeature_RNA", "nFeature_RNA"),
        ("n_counts", "n_counts"),
        ("n_genes", "n_genes"),
        ("percent.mt", "percent.mt"),
        ("percent_mito", "percent_mito"),
        ("percent_mt", "percent_mt"),
        ("percent.ribo", "percent.ribo"),
        ("percent_ribo", "percent_ribo"),
    ]
    _qc_opts = {label: col for col, label in _qc_candidates if col in obs.columns}
    if not _qc_opts:
        _qc_opts = {"nCount_RNA": "nCount_RNA"}
    qc_metric = pn.widgets.Select(
        name="QC Metric",
        options=_qc_opts,
        value=list(_qc_opts.values())[0],
        sizing_mode="stretch_width",
    )

    # --- Filters ---
    # Generic mode: subtype_filter targets the FIRST cluster_grouping (the
    # primary biological labels the user picked in the Tk dialog).
    # sample_filter targets the first cfg.sample_columns entry; group_filter
    # targets the first cfg.status_columns entry. Each is empty (and hidden)
    # if the cfg has nothing to populate it from.
    if cfg is not None:
        _subtype_col = (cfg.cluster_groupings[0].obs_column
                        if cfg.cluster_groupings else None)
        _subtype_label = (cfg.cluster_groupings[0].display_name
                          if cfg.cluster_groupings else "Filter")
        _sample_col = (cfg.sample_columns[0] if cfg.sample_columns else None)
        _group_col = (cfg.status_columns[0] if cfg.status_columns else None)
    else:
        # DopaBase HF path: original hardcoded columns.
        _subtype_col = ("elife_cluster_name" if "elife_cluster_name" in obs.columns
                        else "predicted_cluster_name")
        _subtype_label = "Subtypes"
        _sample_col = "sample" if "sample" in obs.columns else "orig.ident"
        _group_col = "group"

    subtype_filter = pn.widgets.MultiChoice(
        name=f"Filter {_subtype_label}",
        options=(sorted(obs[_subtype_col].dropna().unique().tolist())
                 if _subtype_col and _subtype_col in obs.columns else []),
        value=[], sizing_mode="stretch_width",
        visible=bool(_subtype_col and _subtype_col in obs.columns),
    )
    sample_filter = pn.widgets.MultiChoice(
        name="Filter Samples",
        options=(sorted(obs[_sample_col].dropna().unique().tolist())
                 if _sample_col and _sample_col in obs.columns else []),
        value=[], sizing_mode="stretch_width",
        visible=bool(_sample_col and _sample_col in obs.columns),
    )
    group_filter = pn.widgets.MultiChoice(
        name="Filter Groups",
        options=(sorted(obs[_group_col].dropna().unique().tolist())
                 if _group_col and _group_col in obs.columns else []),
        value=[], sizing_mode="stretch_width",
        visible=bool(_group_col and _group_col in obs.columns),
    )

    # --- Downsampling ---
    downsample_toggle = pn.widgets.Checkbox(
        name="Performance mode (15K cells)", value=False,
        css_classes=["inline-check"],
    )
    # Main-view layout toggle — appears when there's ANY spatial source:
    # either a separate MERFISH companion (DopaBase pattern) OR in-h5ad
    # spatial coords (Slide-seq / Visium / generic). Option labels are
    # generic ("Spatial only" not "MERFISH only") so they read sensibly
    # regardless of modality; DopaBase HF path keeps the MERFISH labels.
    _spatial_any = (cfg is None) or _has_merfish or bool(
        getattr(cfg, "spatial_present", False))
    if cfg is None:
        # DopaBase HF: preserve the historical "MERFISH" labels exactly
        _layout_opts = ["UMAP only", "Shared", "MERFISH only"]
    else:
        _layout_opts = ["UMAP only", "Shared", "Spatial only"]
    merfish_layout = pn.widgets.RadioButtonGroup(
        name="Main view layout",
        options=_layout_opts,
        # Default to "Shared" only when there IS spatial data; non-spatial
        # datasets must start in "UMAP only" or the sidebar color guide is
        # skipped and the legend toggle routes through the (nonexistent) spatial
        # pane (_render_merfish_only), so hiding a group does nothing.
        value=(_layout_opts[1] if (_spatial_any and len(_layout_opts) > 1)
               else "UMAP only"),
        button_type="primary",
        button_style="outline",
        orientation="vertical",          # stacks in the narrow right sidebar
        sizing_mode="stretch_width",
        css_classes=["merfish-layout-pill"],
        stylesheets=[_VERT_PILL_CSS],
        visible=_spatial_any,
    )

    # --- DE widgets (unified cross-level) ---
    def _build_de_options(obs_df):
        """Build unified DE options across all group levels.

        In generic-wrapper mode (cfg is not None) we ONLY enumerate
        cfg.cluster_groupings + cfg.sample_columns + cfg.status_columns
        — the DopaBase-specific "Gaertner and Oram" / "Yaghmaeian" /
        "Family" / hardcoded "sample" / "group" prefixes are skipped so
        the dropdown stays clean for whatever the lab actually has."""
        opts = {}
        if cfg is not None:
            # Generic mode: cfg-driven only, no DopaBase preamble.
            seen_cols = set()
            for grp in cfg.cluster_groupings:
                col = grp.obs_column
                if col in seen_cols or col not in obs_df.columns:
                    continue
                seen_cols.add(col)
                for v in sorted(obs_df[col].dropna().unique()):
                    opts[f"{grp.display_name}: {v}"] = (col, str(v))
            for col in (cfg.sample_columns or []):
                if col in seen_cols or col not in obs_df.columns:
                    continue
                seen_cols.add(col)
                for v in sorted(obs_df[col].dropna().unique()):
                    opts[f"{col}: {v}"] = (col, str(v))
            for col in (cfg.status_columns or []):
                if col in seen_cols or col not in obs_df.columns:
                    continue
                seen_cols.add(col)
                for v in sorted(obs_df[col].dropna().unique()):
                    opts[f"{col}: {v}"] = (col, str(v))
            return opts
        # DopaBase HF path: keep the historical hardcoded prefix order so
        # the live deployment renders identically.
        gaertner_st_col = ("elife_cluster_name" if "elife_cluster_name" in obs_df.columns
                           else "predicted_cluster_name")
        if gaertner_st_col in obs_df.columns:
            for v in sorted(obs_df[gaertner_st_col].dropna().unique()):
                opts[f"Gaertner and Oram: {v}"] = (gaertner_st_col, v)
        if "predicted_NBH" in obs_df.columns:
            for v in sorted(obs_df["predicted_NBH"].dropna().unique()):
                opts[f"Yaghmaeian: {v}"] = ("predicted_NBH", v)
        fam_col = "pred_family" if "pred_family" in obs_df.columns else "true_family"
        if fam_col in obs_df.columns:
            for v in sorted(obs_df[fam_col].unique()):
                opts[f"Family: {v}"] = (fam_col, v)
        if "sample" in obs_df.columns:
            for v in sorted(obs_df["sample"].unique()):
                opts[f"Sample: {v}"] = ("sample", v)
        if "group" in obs_df.columns:
            for v in sorted(obs_df["group"].unique()):
                opts[f"Group: {v}"] = ("group", v)
        return opts

    _de_options = _build_de_options(obs)
    de_option_labels = list(_de_options.keys())

    de_method = pn.widgets.RadioButtonGroup(
        name="DE method",
        options=["Cell-level", "Pseudobulk"],
        value="Cell-level",
        button_type="default",
        button_style="outline",
        sizing_mode="stretch_width",
        stylesheets=[_EQUAL_BTN_CSS],
        css_classes=["tour-de-method"],        # guided-tour hook (exploreseq/tour.py)
    )
    _pb_cols = []
    if cfg is not None:
        for col in list(cfg.donor_columns or []) + list(cfg.sample_columns or []):
            if col in obs.columns and col not in _pb_cols:
                _pb_cols.append(col)
    for col in ("sample", "donor", "donor_label", "orig.ident",
                "library_label", "barcoded_cell_sample_label"):
        if col in obs.columns and col not in _pb_cols:
            _pb_cols.append(col)
    _pb_options = _pb_cols if _pb_cols else ["N/A"]
    de_pseudobulk_by = pn.widgets.Select(
        name="Pseudobulk by",
        options=_pb_options,
        value=_pb_options[0],
        disabled=not bool(_pb_cols),
        sizing_mode="stretch_width",
    )
    de_group_a = pn.widgets.Select(name="Group A", options=de_option_labels, sizing_mode="stretch_width")
    de_group_b = pn.widgets.Select(
        name="Group B", options=de_option_labels,
        # default to a DIFFERENT group than A so the initial state is a real
        # comparison rather than a group against itself
        value=(de_option_labels[1] if len(de_option_labels) > 1
               else de_option_labels[0]),
        sizing_mode="stretch_width")
    de_run_button = pn.widgets.Button(
        name="Run DE", button_type="primary", sizing_mode="stretch_width",
    )

    # --- GSEA widgets ---
    _gsea_default_org = "Mouse"
    if cfg is not None and cfg.species == "human":
        _gsea_default_org = "Human"
    # Organism is inferred from the atlas (cfg.species) and hidden from the UI;
    # callbacks read .value. Human atlases must use HUMAN gene-set libraries.
    gsea_organism = pn.widgets.RadioButtonGroup(
        name="Organism",
        options=[_gsea_default_org],
        value=_gsea_default_org,
        button_type="default",
        button_style="outline",
        sizing_mode="stretch_width",
        stylesheets=[_EQUAL_BTN_CSS],
        visible=False,
    )
    gsea_method = pn.widgets.RadioButtonGroup(
        name="Method",
        options=["Prerank (preferred)", "ORA (Fisher)"],
        value="Prerank (preferred)",
        button_type="default",
        button_style="outline",
        sizing_mode="stretch_width",
        stylesheets=[_EQUAL_BTN_CSS],
    )
    _GSEA_LIB_OPTIONS_MOUSE = [
        "Canonical Pathways (KEGG/Reactome/Wiki)",
        "All Gene Sets (Combined)",
        "MSigDB_Hallmark_2020",
        "GO_Biological_Process_2026",
        "GO_Cellular_Component_2026",
        "GO_Molecular_Function_2026",
        "KEGG_2026",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Mouse",
        "KEGG_2019_Mouse",
    ]
    _GSEA_LIB_OPTIONS_HUMAN = [
        "Canonical Pathways (C2-style)",
        "All Gene Sets (Combined)",
        "MSigDB_Hallmark_2020",
        "MSigDB C2 (Combined)",
        "GO_Biological_Process_2026",
        "GO_Cellular_Component_2026",
        "GO_Molecular_Function_2026",
        "KEGG_2026",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Human",
        "BioCarta_2016",
    ]
    _is_human = _gsea_default_org == "Human"
    _gsea_lib_options = _GSEA_LIB_OPTIONS_HUMAN if _is_human else _GSEA_LIB_OPTIONS_MOUSE
    _gsea_lib_default = ("Canonical Pathways (C2-style)" if _is_human
                         else "Canonical Pathways (KEGG/Reactome/Wiki)")
    gsea_library = pn.widgets.Select(
        name="Gene Set Library",
        options=_gsea_lib_options,
        value=_gsea_lib_default,
        sizing_mode="stretch_width",
    )

    def _on_org_change(event):
        gsea_library.options = (
            _GSEA_LIB_OPTIONS_HUMAN if event.new == "Human"
            else _GSEA_LIB_OPTIONS_MOUSE)
        if gsea_library.value not in gsea_library.options:
            gsea_library.value = (
                "Canonical Pathways (C2-style)" if event.new == "Human"
                else "Canonical Pathways (KEGG/Reactome/Wiki)")
    gsea_organism.param.watch(_on_org_change, "value")

    gsea_auto_run = pn.widgets.Checkbox(name="Auto-run after DE", value=True)
    gsea_run_button = pn.widgets.Button(
        name="Run GSEA", button_type="warning", sizing_mode="stretch_width",
    )

    # --- Composition / Correlation grouping ---
    # In generic mode these mirror cfg.cluster_groupings 1:1 (and the
    # callbacks.py sync block keeps them aligned with cluster_grouping
    # bidirectionally — so the user only ever picks a grouping ONCE,
    # in the sidebar, and every tab follows). They render hidden so the
    # per-tab redundant picker is gone from the UI.
    if cfg is not None and cfg.cluster_groupings:
        _grp_opts = [g.display_name for g in cfg.cluster_groupings]
        _grp_default = _grp_opts[0]
        _grp_visible = False  # hide — sidebar's cluster_grouping is the source
    else:
        # display label -> legacy value (values unchanged so the sidebar sync
        # map _SIDEBAR_TO_LEGACY keeps matching).
        _grp_opts = {"Consensus": "Leiden Clusters",
                     "Gaertner and Oram": "Gaertner, Oram, et al.",
                     "Yaghmaeian": "Yaghmaeian, et al."}
        _grp_default = "Leiden Clusters"
        _grp_visible = True
    comp_grouping = pn.widgets.RadioButtonGroup(
        name="Group by",
        options=_grp_opts, value=_grp_default,
        button_type="default", button_style="outline",
        sizing_mode="stretch_width", stylesheets=[_EQUAL_BTN_CSS],
        visible=_grp_visible,
    )
    # Composition gets its OWN visible picker. Deliberately NOT part of the
    # sidebar<->legacy sync in callbacks.py: the sidebar drives UMAP colouring,
    # while composition is routinely wanted at a different label resolution than
    # whatever is currently coloured. Restricted to the three subtype callings
    # (HMoE default, Integrated, ground truth); family/disease/dataset stay
    # sidebar-only since they are not subtype labellings.
    _COMP_WANTED = ("HMoE subtype", "Integrated subtype", "Subtype (ground truth)")
    _comp_opts = []
    if cfg is not None and cfg.cluster_groupings:
        _have = {g.display_name for g in cfg.cluster_groupings}
        _comp_opts = [n for n in _COMP_WANTED if n in _have]
    comp_grouping_choice = pn.widgets.RadioButtonGroup(
        name="Group by",
        options=_comp_opts or list(_grp_opts),
        value=(_comp_opts[0] if _comp_opts else _grp_default),
        button_type="default", button_style="outline",
        sizing_mode="stretch_width", stylesheets=[_EQUAL_BTN_CSS],
        visible=bool(_comp_opts),
        # The tour hook goes HERE, not on comp_grouping above: in cfg mode that one is rendered
        # hidden (the sidebar owns it) and highlighting it framed a zero-size box.
        css_classes=["tour-grouping"],         # guided-tour hook (exploreseq/tour.py)
    )
    corr_grouping = pn.widgets.RadioButtonGroup(
        name="Group by",
        options=_grp_opts, value=_grp_default,
        button_type="default", button_style="outline",
        sizing_mode="stretch_width", stylesheets=[_EQUAL_BTN_CSS],
        visible=_grp_visible,
    )

    # --- Marker gene widgets ---
    marker_node_select = pn.widgets.Select(
        name="Hierarchy Node",
        options={},  # populated later
        sizing_mode="stretch_width",
    )

    # --- Reset view handler ---
    def _on_reset_view(event):
        # _force_cam makes _do_update_plot re-apply the preset camera even if
        # camera_view.value is unchanged; param.trigger forces a render even if no
        # widget value changed (e.g. already on Default 3D but the user zoomed).
        camera_view._force_cam = True
        camera_view.value = "Default 3D"
        view_mode.value = "3D"
        merfish_layout.value = "UMAP only"
        camera_view.param.trigger("value")

    reset_view_btn.on_click(_on_reset_view)

    return {
        "view_mode": view_mode,
        "umap_type": umap_type,
        "dataset_mode": dataset_mode,
        "method_mode": method_mode,
        "camera_view": camera_view,
        "reset_view_btn": reset_view_btn,
        "point_size": point_size,
        "merfish_point_size": merfish_point_size,
        "merfish_slice_filter": merfish_slice_filter,
        "merfish_slice_select": merfish_slice_select,
        "merfish_population": merfish_population,
        "merfish_expr_source": merfish_expr_source,
        "merfish_show_backdrop": merfish_show_backdrop,
        "opacity_slider": opacity_slider,
        "cluster_grouping": cluster_grouping,
        "color_mode": color_mode,
        "subtype_source": subtype_source,
        "gene_colorscale": gene_colorscale,
        "gene_input": gene_input,
        "gene_input_b": gene_input_b,
        "log_transform": log_transform,
        "gene_set_input": gene_set_input,
        "scdrs_trait": scdrs_trait,
        "scdrs_score_type": scdrs_score_type,
        "scdrs_grouping": scdrs_grouping,
        "scdrs_split_trait": scdrs_split_trait,
        "scdrs_split_mode": scdrs_split_mode,
        "scdrs_split_gene_mode": scdrs_split_gene_mode,
        "crosstab_row_group": crosstab_row_group,
        "crosstab_col_group": crosstab_col_group,
        "scdrs_split_gene_a": scdrs_split_gene_a,
        "scdrs_split_gene_b": scdrs_split_gene_b,
        "scdrs_split_run": scdrs_split_run,
        "purity_metric": purity_metric,
        "qc_metric": qc_metric,
        "subtype_filter": subtype_filter,
        "sample_filter": sample_filter,
        "group_filter": group_filter,
        "downsample_toggle": downsample_toggle,
        "merfish_layout": merfish_layout,
        "de_method": de_method,
        "de_pseudobulk_by": de_pseudobulk_by,
        "de_group_a": de_group_a,
        "de_group_b": de_group_b,
        "de_run_button": de_run_button,
        "gsea_library": gsea_library,
        "gsea_organism": gsea_organism,
        "gsea_method": gsea_method,
        "gsea_auto_run": gsea_auto_run,
        "gsea_run_button": gsea_run_button,
        "marker_node_select": marker_node_select,
        "comp_grouping": comp_grouping,
        "comp_grouping_choice": comp_grouping_choice,
        "corr_grouping": corr_grouping,
        # helpers
        "_de_options": _de_options,
    }
