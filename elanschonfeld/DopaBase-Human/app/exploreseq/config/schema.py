"""DatasetConfig schema for any dataset DopaBase 2.0 can serve.

The schema captures every v2 hard-coded seam (paths, palettes, default
gene/coord/cluster, gene-name case) plus the v3 surfaces (cluster
groupings, imputation model, binary-tree source, precomputed-artifact
paths).
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ClusterGrouping(BaseModel):
    """One way to group cells (e.g. kmeans / Gaertner / Yaghmaeian)."""

    key: str = Field(..., description="Internal key: 'kmeans' | 'gaertner' | 'yaghmaeian' | custom")
    display_name: str = Field(..., description="UI label shown to the user")
    obs_column: str = Field(..., description="adata.obs column holding the labels")
    palette_key: str | None = Field(
        None, description="Key into the palette registry; None → auto-assign")


class DEParams(BaseModel):
    """Defaults for differential expression. Canonical scanpy/pydeseq2."""

    method: Literal["wilcoxon", "t-test", "logreg"] = "wilcoxon"
    layer: str = Field("lognorm", description="layers[<layer>] used; lognorm = CP10K+log1p")
    use_raw: bool = False
    min_pct: float = Field(0.10, ge=0.0, le=1.0,
                           description="Gene must be expressed in ≥ this fraction of either group")
    logfc_threshold: float = Field(0.25, ge=0.0,
                                   description="Absolute log2FC threshold (Seurat default)")
    min_cells_per_group: int = 10
    corr_method: Literal["benjamini-hochberg", "bonferroni"] = "benjamini-hochberg"
    fdr_threshold: float = 0.05


class GSEAParams(BaseModel):
    """Defaults for GSEA / ORA. Canonical gseapy."""

    # Mouse default library set; user can override per-call.
    libraries_mouse: tuple[str, ...] = (
        "KEGG_2026",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Mouse",
    )
    libraries_human: tuple[str, ...] = (
        "KEGG_2026",
        "Reactome_Pathways_2024",
        "WikiPathways_2024_Human",
    )
    min_size: int = 25
    max_size: int = 500
    n_perm: int = 1000
    seed: int = 42
    fdr_threshold: float = 0.05
    ora_top_n: int = 500
    ora_fdr_threshold: float = 0.05


class ResidualProgramParams(BaseModel):
    """Defaults for within-cluster residual gene programs (algorithm 1)."""

    n_top_hvg: int = 2000
    k_max: int = 15
    horn_n_shuffles: int = 20
    horn_alpha: float = 0.05
    bootstrap_n: int = 50
    bootstrap_frac: float = 0.80
    jaccard_min: float = 0.40  # PCs below this flagged "low stability"
    min_cells_per_cluster: int = 30
    covariates: tuple[str, ...] = ("log_nCount", "percent_mt", "sample")


class SpatialMeta(BaseModel):
    """Spatial coordinate convention (only used when adata has obsm['spatial'])."""

    space: Literal["slab_local", "ccf", "mni", "arbitrary"] = "slab_local"
    units: Literal["um", "mm", "px", "au"] = "um"
    section_column: str | None = None  # obs column for slice picker
    measured_genes_attr: str = "var_measured"  # in adata.uns
    imputation_model_path: Path | None = None


class FilterParams(BaseModel):
    """Cell/gene QC + doublet filtering applied BEFORE PCA/clustering.

    Recorded for provenance so results regenerate from raw + config. The
    provenance fields (n_cells_*, n_doublets_removed, raw_h5ad_sha256) are
    filled in by precompute, never set by the user.
    """

    enabled: bool = True
    min_genes_per_cell: int = Field(200, ge=0, description="sc.pp.filter_cells(min_genes=)")
    min_counts_per_cell: int = Field(500, ge=0, description="sc.pp.filter_cells(min_counts=)")
    max_percent_mito: float = Field(10.0, ge=0.0, le=100.0)
    min_cells_per_gene: int = Field(3, ge=0, description="sc.pp.filter_genes(min_cells=)")
    scrublet: bool = True
    scrublet_threshold: float | None = None  # None → scrublet auto-threshold

    # provenance (written back by precompute)
    n_cells_before: int | None = None
    n_cells_after: int | None = None
    n_doublets_removed: int | None = None
    raw_h5ad_sha256: str | None = None


class PagaRootParams(BaseModel):
    """How the PAGA-initialised embedding chooses its layout root."""

    mode: Literal["unsupervised", "manual"] = "unsupervised"
    root_cluster: str | None = None       # a category of the primary cluster column
    root_grouping_key: str | None = None  # which grouping root_cluster belongs to


class ScdrsTrait(BaseModel):
    """One GWAS trait to score with scDRS (any trait, not a fixed catalog)."""

    trait_id: str = Field(..., description="slug used in scdrs_{trait_id}_zscore")
    display_name: str = Field(..., description="UI label in the scDRS trait dropdown")
    source: Literal["gwas_file", "gwas_catalog", "catalog_gs"] = "gwas_file"
    gwas_path: Path | None = None          # source=gwas_file: local sumstats file
    gwas_catalog_accession: str | None = None  # source=gwas_catalog: GCST id to fetch
    gwas_format: Literal["generic", "gwas_catalog", "nalls", "pgc", "bolt", "ssf"] = "generic"
    fixed_n: int | None = None             # override N when sumstats lack a per-SNP N
    catalog_trait: str | None = None       # source=catalog_gs: trait name in a multi-trait .gs


class ScdrsConfig(BaseModel):
    """Opt-in scDRS scoring config. Disabled by default; never blocks launch."""

    enabled: bool = False
    traits: list[ScdrsTrait] = []
    refdata_dir: Path | None = None        # None → ~/.exploreseq/refdata
    catalog_gs: Path | None = None         # optional multi-trait .gs for catalog_gs traits
    n_ctrl: int = 1000
    ctrl_match_key: str = "mean_var"
    weight_opt: str = "vs"
    n_mean_bin: int = 20
    n_var_bin: int = 20


class DatasetConfig(BaseModel):
    """Everything DopaBase 2.0 needs to know to serve one AnnData."""

    # identity
    name: str = Field(..., description="slug-safe display name")
    display_title: str | None = Field(
        None, description="header/footer brand (overrides 'exploreSeq · name')")
    footer_html: str | None = Field(
        None, description="footer credit line HTML (overrides the default)")
    description: str = ""
    species: Literal["mouse", "human", "rat", "macaque", "other"] = "other"
    modality: Literal["snrna", "scrna", "merfish", "vizgen", "visium",
                      "slideseq", "spatial", "multiome"] = "snrna"

    # data location
    h5ad_path: Path = Field(..., description="Absolute path to .h5ad")
    counts_layer: str | None = Field(
        None, description="layer for raw counts; None → adata.X (only OK if X is raw)")
    lognorm_layer: str = "lognorm"  # plan §B: precomputed at build time

    # gene names
    gene_case: Literal["title", "upper", "lower", "mixed"] = "mixed"

    # cluster groupings (ordered; first is UI default)
    cluster_groupings: list[ClusterGrouping] = Field(..., min_length=1)

    # other obs columns
    sample_columns: list[str] = []           # for "Pseudobulk by:" dropdown
    donor_columns: list[str] = []
    status_columns: list[str] = []
    continuous_columns: list[str] = []       # scdrs scores, pseudotime, etc.

    # coordinate systems
    coord_systems: list[str] = Field(..., min_length=1,
                                     description="adata.obsm keys to expose; first is default")

    # palettes
    palette_overrides: dict[str, dict[str, str]] = {}
    ordinal_orderings: dict[str, list[str]] = {}

    # QC filtering + embedding root (collected by the startup config page)
    filter_params: FilterParams = Field(default_factory=FilterParams)
    paga_root: PagaRootParams = Field(default_factory=PagaRootParams)

    # analysis params
    de_params: DEParams = Field(default_factory=DEParams)
    gsea_params: GSEAParams = Field(default_factory=GSEAParams)
    residual_program_params: ResidualProgramParams = Field(default_factory=ResidualProgramParams)

    # scDRS (opt-in; GWAS trait disease-relevance scoring)
    scdrs: ScdrsConfig = Field(default_factory=ScdrsConfig)

    # spatial / MERFISH companion
    spatial_present: bool = False
    spatial_meta: SpatialMeta = Field(default_factory=SpatialMeta)

    # binary cluster tree (plan §E)
    tree_source: Literal["build_cluster_tree", "collaborator_v1", "none"] = "build_cluster_tree"
    tree_artifact_dir: Path | None = None  # populated at precompute time

    # precomputed artifacts (parquets/npzs/jsons under tree_artifact_dir parent)
    precompute_dir: Path | None = None

    # provenance
    infer_version: str = "0.1"
    notes: str = ""

    @model_validator(mode="after")
    def _check_groupings(self) -> "DatasetConfig":
        keys = [g.key for g in self.cluster_groupings]
        if len(keys) != len(set(keys)):
            raise ValueError(f"cluster_groupings have duplicate keys: {keys}")
        return self

    def grouping(self, key: str) -> ClusterGrouping:
        """Look up one grouping by key. Raises if not found."""
        for g in self.cluster_groupings:
            if g.key == key:
                return g
        raise KeyError(
            f"grouping {key!r} not in cluster_groupings (have: "
            f"{[g.key for g in self.cluster_groupings]})")


class RegistryConfig(BaseModel):
    """Multiple datasets exposed by one server (e.g. snRNA + MERFISH)."""

    title: str = "DopaBase 2.0"
    default_dataset: str
    datasets: list[DatasetConfig] = Field(..., min_length=1)
    # Cross-link: when user clicks a cluster in one dataset, highlight the
    # corresponding cells in the other(s) via the named grouping.
    cross_link_grouping: str | None = None

    @model_validator(mode="after")
    def _check_default(self) -> "RegistryConfig":
        names = [d.name for d in self.datasets]
        if self.default_dataset not in names:
            raise ValueError(
                f"default_dataset={self.default_dataset!r} not in dataset names: {names}")
        return self
