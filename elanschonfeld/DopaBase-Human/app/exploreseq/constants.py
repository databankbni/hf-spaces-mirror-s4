"""Shared constants: palettes, camera presets, trait display names."""

# ---------------------------------------------------------------------------
# ONE random seed for the entire webapp. Every stochastic step (plot
# downsampling, DE cell subsampling, scDRS control sampling, GSEA permutations,
# residual-program bootstraps, offline precompute UMAP/PCA/Leiden/ALRA, network
# layouts) imports SEED from here. Set it once; it is used everywhere.
# ---------------------------------------------------------------------------
SEED = 42

# ---------------------------------------------------------------------------
# Shared "card" grammar — ONE visual language for every floating control card
# on the main canvas (main-view switcher, slice scrubber, subtype legend). They
# used to each carry their own frame/header/accent; centralizing the style here
# is what makes the three read as one component family.
# ---------------------------------------------------------------------------
CARD_STYLE = {
    "background": "#ffffff",
    "border": "1px solid #e5e7eb",
    "border-radius": "8px",
    "box-shadow": "0 1px 3px rgba(20,30,50,0.06)",
}


def card_header_html(text, align="left"):
    """The shared uppercase micro-header used atop every control card."""
    return (
        f'<div style="font-family:Inter,sans-serif;font-size:10px;'
        f'font-weight:800;color:#718096;text-transform:uppercase;'
        f'letter-spacing:1.1px;margin:0 0 5px 1px;text-align:{align};">'
        f'{text}</div>'
    )


# Active-segment accent for segmented controls = the app's primary green,
# matching the global `.bk-btn-group .bk-btn.bk-active` rule. Slice + view
# switchers both use it so the two segmented controls are visually identical.
CARD_ACTIVE_GREEN = "linear-gradient(135deg, #2ecc71, #27ae60)"

# Palettes matching Gaertner, Oram, Schonfeld et al. (eLife 2025)
FAMILY_COLORS = {
    "Anxa1": "#9467bd",  # purple — Sox6:Tafa1+Vcan, split out of Sox6
    "Sox6":  "#1f77b4",  # blue  — webapp palette (≠ canonical figure code)
    "Calb1": "#d62728",  # red
    "Gad2":  "#2ca02c",  # green
    "Other": "#999999",
}

SUBTYPE_COLORS = {
    # In-model subtypes (v4 HMoE training set — 18 subtypes)
    "Calb1:Ccdc192": "#1f77b4",
    "Calb1:Chrm2": "#aec7e8",
    "Calb1:Gipr": "#ff7f0e",
    "Calb1:Kctd8": "#ffbb78",
    "Calb1:Lpar1": "#2ca02c",
    "Calb1:Pde11a": "#d62728",
    "Calb1:Ptprt": "#ff9896",
    "Calb1:Stac": "#9467bd",
    "Calb1:Sulf1": "#8c564b",
    "Gad2:Ebf2": "#c49c94",
    "Gad2:Egfr": "#e377c2",
    "Sox6:Arhgap28": "#f7b6d2",
    "Sox6:Kcnmb2": "#c7c7c7",
    "Sox6:March3": "#bcbd22",
    "Sox6:Tafa1": "#dbdb8d",
    "Sox6:Tmem132d": "#17becf",
    "Sox6:Vcan": "#9edae5",
    # Out-of-model subtypes (not in v4 training set — for Subtype (Old) mode)
    "Gad2:Syndig1":          "#e6194b",   # cluster 0
    "Lef1":                  "#9400d3",   # cluster 17, its own lineage
    "Doublets (cluster 16)": "#cccccc",
    "Doublets (cluster 21)": "#cccccc",
    # Calb1:Sox6 is a valid subtype name (Calb1 family, Sox6 marker)
    "Calb1:Sox6": "#98df8a",
}

SAMPLE_COLORS = {
    "control1": "#1b9e77",
    "control2": "#66a61e",
    "lrrk1": "#d95f02",
    "lrrk2": "#e7298a",
}

# ---------------------------------------------------------------------------
# Consensus dataset additions (v3_consensus webapp)
# ---------------------------------------------------------------------------

# 22 Neighborhood-based cell type colors (predicted_NBH)
NBH_COLORS = {
    "Sox6_NH1":    "#006d2c",
    "Sox6_NH2":    "#238b45",
    "Sox6_NH3":    "#41ae76",
    "Sox6_NH4":    "#74c476",
    "Pcsk6_NH1":   "#08519c",
    "Pcsk6_NH2":   "#2171b5",
    "Gad2_NH1":    "#a50f15",
    "Gad2_NH2":    "#de2d26",
    "Otx2_NH1":    "#7a0177",
    "Otx2_NH2":    "#ae017e",
    "Pdia5_NH1":   "#fd8d3c",
    "Pdia5_NH2":   "#f16913",
    "Fbn2_NH1":    "#54278f",
    "Fbn2_NH2":    "#756bb1",
    "Ebf1_NH1":    "#8c6d31",
    "Ebf1_NH2":    "#bd9e39",
    "ML_NH1":      "#525252",
    "ML_NH2":      "#737373",
    "nonmDA_GABA": "#969696",
    "nonmDA_Glut": "#bdbdbd",
    "nonmDA_mODC": "#d9d9d9",
    "HyDA":        "#c7e9c0",
}

# Consensus dataset sample colors (18 samples, 3 cohorts)
CONSENSUS_SAMPLE_COLORS = {
    # Control cohort (greens)
    "ctrl_922":    "#1b9e77",
    "ctrl_0311":   "#52b788",
    "ctrl_2829":   "#74c69d",
    "ctrl_1123":   "#95d5b2",
    # P18856 disease cohort (oranges/reds)
    "P18856_3002": "#d62728",
    "P18856_3004": "#e6550d",
    "P18856_3006": "#fd8d3c",
    "P18856_3008": "#fdae6b",
    "P18856_3010": "#fdd0a2",
    "P18856_3012": "#c7b24a",
    # s-series cohort (blues/purples)
    "s06":         "#3182bd",
    "s07":         "#6baed6",
    "s08":         "#9ecae1",
    "s09":         "#756bb1",
    "s10":         "#9e9ac8",
    "s11":         "#cbc9e2",
}

# Extend SAMPLE_COLORS so callbacks.py key lookups find consensus samples
SAMPLE_COLORS = {**SAMPLE_COLORS, **CONSENSUS_SAMPLE_COLORS}


CAMERA_PRESETS = {
    "Default 3D": dict(eye=dict(x=-1.18, y=1.18, z=0.82), up=dict(x=0, y=0, z=1)),
    "Top-down": dict(eye=dict(x=0, y=0, z=2.5), up=dict(x=0, y=1, z=0)),
    "Front": dict(eye=dict(x=0, y=-2.5, z=0), up=dict(x=0, y=0, z=1)),
    "Side": dict(eye=dict(x=2.5, y=0, z=0), up=dict(x=0, y=0, z=1)),
}

TRAIT_DISPLAY = {
    "pd": "Parkinson's Disease",
    "scz": "Schizophrenia",
    "mdd": "Major Depressive Disorder",
    "adhd": "ADHD",
    "chronic_pain": "Chronic Pain",
    "anxiety_any": "Anxiety",
    "bipolar": "Bipolar Disorder",
    "nicotine_dep": "Nicotine Dependence",
    "ocd": "OCD",
    "oud": "Opioid Use Disorder",
}
TRAITS = list(TRAIT_DISPLAY.keys())


def trait_display(cfg=None) -> dict:
    """scDRS trait_id -> display label, derived from the dataset config.

    Order of preference: cfg.scdrs.traits (explicit user choice) → trait ids
    stripped from cfg.continuous_columns (scdrs_{id}_zscore) → the legacy
    DopaBase TRAIT_DISPLAY (used when cfg is None or has no scDRS columns)."""
    if cfg is not None:
        sc = getattr(cfg, "scdrs", None)
        if sc is not None and getattr(sc, "traits", None):
            return {t.trait_id: t.display_name for t in sc.traits}
        derived = {}
        for c in (getattr(cfg, "continuous_columns", None) or []):
            if c.startswith("scdrs_") and c.endswith("_zscore"):
                tid = c[len("scdrs_"):-len("_zscore")]
                derived[tid] = tid
        if derived:
            return derived
    return dict(TRAIT_DISPLAY)

# Main atlas canvas height. This keeps the snRNA/MERFISH explorer dominant
# while leaving a first-viewport hint of the analysis workspace below it.
# Trimmed from 570 -> 490: the default 3D/PAGA view sits low in the pane (the
# tilted "Default 3D" camera projects the cloud below center, leaving dead
# headroom on top), so a shorter pane eats that headroom AND lifts the analysis
# tab strip into the first viewport on laptop-height screens.
ATLAS_PLOT_HEIGHT = 490

# Cross-tab grouping selector — canonical option set + mapping. The sidebar
# RadioButtonGroup uses these display labels; `SelectionStore.grouping`
# stores the lowercase key. Tabs read the key, choose label column and
# palette, then render.
GROUPING_OPTIONS = ["Gaertner", "Yaghmaeian", "K-means"]
GROUPING_DISPLAY_TO_KEY = {
    "Gaertner": "gaertner",
    "Yaghmaeian": "yaghmaeian",
    "K-means": "kmeans",
}
GROUPING_KEY_TO_DISPLAY = {v: k for k, v in GROUPING_DISPLAY_TO_KEY.items()}
# Per-grouping obs column for label assignment. Tabs that need a single
# categorical column for each cell read this map. K-means lives in km29;
# Yaghmaeian neighborhoods in predicted_NBH; Gaertner subtypes in
# elife_cluster_name (fallback to predicted_cluster_name if absent — see
# loaders).
GROUPING_OBS_COL = {
    "gaertner":   "elife_cluster_name",
    "yaghmaeian": "predicted_NBH",
    "kmeans":     "km29",
}


# Gene expression colorscale: light gray (no expression) to dark red
GENE_COLORSCALE = [
    [0.0, "#e8e8e8"],
    [0.05, "#fdd49e"],
    [0.2, "#fdbb84"],
    [0.4, "#fc8d59"],
    [0.6, "#e34a33"],
    [0.8, "#b30000"],
    [1.0, "#7f0000"],
]


def resolve_gene_colorscale(name):
    """Map the gene-colorscale picker label to a Plotly colorscale, shared by
    the UMAP and MERFISH gene-expression views so they always match."""
    return {
        "Reds": GENE_COLORSCALE,
        "Cool-warm": "RdBu_r",
        "Viridis": "Viridis",
        "Inferno": "Inferno",
    }.get(name, GENE_COLORSCALE)

# ---------------------------------------------------------------------------
# Vulnerability / spatial constants
# ---------------------------------------------------------------------------

# Trait cluster colors (for PCA biplot)
CLUSTER_COLORS = {1: "#e74c3c", 2: "#3498db", 3: "#2ecc71", 4: "#f39c12"}


# Allen CCF structure colors for coronal section (from plot_brain_projections_3d.py)
STRUCTURE_COLORS = {
    "CP": "#E8A87C", "ACB": "#85C1E9", "OT": "#82E0AA",
    "LS": "#F9E79F", "BLA": "#D98880", "CEA": "#C39BD3",
    "BST": "#AED6F1",
}

# Projection colorscale: white → warm orange → dark red
PROJECTION_COLORSCALE = [
    [0.0, "#fefefe"],
    [0.2, "#fee5d9"],
    [0.4, "#fcae91"],
    [0.6, "#fb6a4a"],
    [0.8, "#de2d26"],
    [1.0, "#a50f15"],
]

# Vulnerability colorscale: blue (protective) → white → red (vulnerable)
VULN_DIVERGING_COLORSCALE = [
    [0.0, "#2166ac"],
    [0.25, "#67a9cf"],
    [0.45, "#d1e5f0"],
    [0.5, "#f7f7f7"],
    [0.55, "#fddbc7"],
    [0.75, "#ef8a62"],
    [1.0, "#b2182b"],
]

# Cluster groupings the Disease Risk (scDRS) tab does not stratify by, applied
# to all of its views (Heatmap, Radar, Stratified). `family_anxa1` is the Family
# grouping with Sox6:Tafa1 + Sox6:Vcan split out as Anxa1 -- a UMAP colouring
# for the extended figure, not a scoring axis, and it overlaps Family.
SCDRS_EXCLUDED_GROUPING_COLS = frozenset({"family_anxa1"})


# obs column -> the column carrying the SAME partition under a better name.
# `integrated_leiden` is the numeric form of `consensus_subtype`: ARI = 1.0 and a
# perfect 17 <-> 17 bijection on the shipped browser object, so a menu that
# already offers the named column must not also offer the numeric one.
DUPLICATE_GROUPING_COLS = {"integrated_leiden": "consensus_subtype"}


def drop_duplicate_groupings(opts: dict) -> dict:
    """Drop {label: obs_column} entries already offered under a better name.

    Only drops when the canonical partner is present, so menus that offer the
    numeric clustering alone (Cross-dataset, which mediates through it) keep it.
    """
    present = set(opts.values())
    return {label: col for label, col in opts.items()
            if DUPLICATE_GROUPING_COLS.get(col) not in present}
