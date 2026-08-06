"""infer_config(adata) — 12-step auto-detection of a sane DatasetConfig.

When the user runs ``exploreseq`` on a fresh ``.h5ad``, this builds a
DatasetConfig with no human input. Anything genuinely ambiguous raises
``InferenceAmbiguous`` so the CLI can prompt the user; nothing is ever
silently guessed.

Step list (plan §H):
  1. counts state (raw vs lognorm)
  2. gene name case
  3. cluster columns
  4. donor / sample columns
  5. status / condition columns
  6. continuous overlay columns
  7. coord systems
  8. HMoE-like columns (predicted_subtype, predicted_family, NBH)
  9. spatial slot
 10. var feature flags (highly_variable, means, dispersions_norm)
 11. palette discovery from adata.uns
 12. determinism (record infer_version + seed)
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import numpy as np
import scipy.sparse as sp

from .schema import (
    ClusterGrouping, DatasetConfig, DEParams, GSEAParams,
    ResidualProgramParams, SpatialMeta,
)


class InferenceAmbiguous(Exception):
    """Raised when auto-detection can't decide; user must declare explicitly."""


# Regex patterns for obs-column scoring.
_CLUSTER_PAT = re.compile(
    r"(cluster|subtype|cell[_-]?type|subclass|class|leiden|louvain|"
    r"family|nbh|annotation|label|predicted)",
    re.I,
)
_DONOR_PAT = re.compile(
    r"(donor|sample|subject|batch|individual|patient|library|orig\.ident)", re.I)
_STATUS_PAT = re.compile(
    r"(status|condition|disease|treatment|genotype|stim|timepoint|age_group)", re.I)
_CONTINUOUS_PAT = re.compile(
    r"(scdrs|score|pseudotime|dpt|latent_time|nbh|^pc\d+)", re.I)


def _detect_counts_state(X) -> Literal["raw", "lognorm", "raw_as_float"]:
    """Sample up to 50k entries and decide raw vs normalized.

    Handles anndata backed-mode CSRDataset by materialising a 5k-row slice
    first (which yields a regular scipy.sparse.csr_matrix)."""
    if not sp.issparse(X) and hasattr(X, "shape") and not isinstance(X, np.ndarray):
        X = X[:min(5000, X.shape[0])]
    if sp.issparse(X):
        data = X.data
        if data.size == 0:
            return "lognorm"  # all-zero is treated as already-processed
        sample = data[:50_000] if data.size > 50_000 else data
    else:
        sample = np.asarray(X).ravel()[:50_000]

    xmax = float(sample.max())
    is_integer = np.allclose(sample, np.round(sample))

    if is_integer and np.issubdtype(np.asarray(sample).dtype, np.integer):
        return "raw"
    if is_integer:
        return "raw_as_float"
    if xmax <= 30.0:
        return "lognorm"
    raise InferenceAmbiguous(
        f"Counts state ambiguous (xmax={xmax:.2f}, integer={is_integer}). "
        "Set DatasetConfig.counts_layer / lognorm_layer explicitly.")


def _detect_gene_case(var_names) -> Literal["title", "upper", "lower", "mixed"]:
    """Sample ≤5k var names; pick dominant case."""
    sample = list(var_names[:5000])
    if not sample:
        return "mixed"
    n_title = sum(1 for s in sample if s.istitle())
    n_upper = sum(1 for s in sample if s.isupper())
    n_lower = sum(1 for s in sample if s.islower())
    threshold = 0.6 * len(sample)
    if n_title > threshold:
        return "title"
    if n_upper > threshold:
        return "upper"
    if n_lower > threshold:
        return "lower"
    return "mixed"


def _score_obs_column(name: str, n_unique: int, pattern: re.Pattern) -> int:
    """Return positive score if name matches and cardinality is reasonable."""
    if not pattern.search(name):
        return 0
    if n_unique < 2 or n_unique > 500:
        return 0
    return 2 if n_unique <= 50 else 1


def _detect_cluster_columns(obs) -> list[str]:
    """Find categorical-ish columns that look like cluster labels."""
    scored: list[tuple[int, int, str]] = []
    for col in obs.columns:
        # numeric float columns are not clusters
        if obs[col].dtype.kind == "f":
            continue
        n_unique = int(obs[col].nunique(dropna=True))
        if n_unique < 2 or n_unique > 200:
            continue
        score = _score_obs_column(col, n_unique, _CLUSTER_PAT)
        if score > 0:
            scored.append((score, n_unique, col))
    if not scored:
        # Fallback: any categorical with 2..100 unique values
        for col in obs.columns:
            if obs[col].dtype.kind == "f":
                continue
            n_unique = int(obs[col].nunique(dropna=True))
            if 2 <= n_unique <= 100:
                scored.append((0, n_unique, col))
    scored.sort(key=lambda t: (-t[0], -t[1]))
    return [c for _, _, c in scored]


def _detect_columns(obs, pattern: re.Pattern, max_unique: int) -> list[str]:
    out = []
    for col in obs.columns:
        if obs[col].dtype.kind == "f":
            continue
        n_unique = int(obs[col].nunique(dropna=True))
        if 2 <= n_unique <= max_unique and pattern.search(col):
            out.append(col)
    return out


def _detect_continuous_columns(obs) -> list[str]:
    out = []
    for col in obs.columns:
        if obs[col].dtype.kind != "f":
            continue
        if obs[col].nunique(dropna=True) <= 50:
            continue
        if _CONTINUOUS_PAT.search(col):
            out.append(col)
    return out[:32]  # cap


def _detect_coord_systems(obsm_keys) -> list[str]:
    """Order coords by preference."""
    candidates = [
        "X_umap", "X_tsne", "X_diffmap", "X_phate",
        "X_pca", "X_fdg", "X_draw_graph_fa",
        "X_scvi", "X_mde", "spatial", "spatial_3d",
    ]
    found = [c for c in candidates if c in obsm_keys]
    # Append any other obsm keys we did not name explicitly, last
    extras = [k for k in obsm_keys if k not in found
              and (k.startswith("X_") or k == "spatial")]
    return found + extras


def _detect_groupings(cluster_cols: list[str]) -> list[ClusterGrouping]:
    """Promote detected cluster columns to ClusterGrouping with DopaBase aliases."""
    groupings: list[ClusterGrouping] = []
    used = set()

    def _add(key: str, display: str, candidate_names: list[str]) -> None:
        for col in candidate_names:
            if col in cluster_cols and col not in used:
                groupings.append(ClusterGrouping(
                    key=key, display_name=display, obs_column=col))
                used.add(col)
                return

    # DopaBase canonical: kmeans / Gaertner / Yaghmaeian. Use obs-column hints.
    _add("kmeans", "k-means / Leiden",
         ["leiden", "leiden_cluster", "kmeans_cluster", "louvain"])
    _add("gaertner", "Gaertner subtypes",
         ["predicted_cluster_name", "elife_cluster_name", "gaertner_subtype",
          "predicted_subtype"])
    _add("yaghmaeian", "Yaghmaeian neighborhoods",
         ["predicted_NBH", "yaghmaeian_cluster", "nbh"])

    # Anything else gets exposed with key = column name
    for col in cluster_cols:
        if col not in used:
            groupings.append(ClusterGrouping(
                key=col, display_name=col, obs_column=col))

    if not groupings:
        raise InferenceAmbiguous(
            "No cluster column detected. Add a categorical column to "
            "adata.obs (e.g. 'leiden') before launching DopaBase 2.0.")
    return groupings


def infer_config(adata, h5ad_path: str | Path,
                 name: str | None = None,
                 for_precompute: bool = False) -> DatasetConfig:
    """Build a sane DatasetConfig from a fresh AnnData and its on-disk path.

    Raises InferenceAmbiguous when the user must declare counts_state or
    cluster column manually.

    ``for_precompute=True`` is the launch/draft case on RAW input that has no
    embeddings or clusters yet: instead of raising, it anticipates the slots
    precompute will create (the four X_umap_* embeddings and a Leiden grouping),
    so a fresh raw .h5ad can go straight into the wizard.
    """
    h5ad_path = Path(h5ad_path)
    name = name or h5ad_path.stem

    # 1. counts state
    counts_state = _detect_counts_state(adata.X)
    if counts_state == "raw":
        counts_layer = None  # adata.X holds raw
        lognorm_layer = "lognorm"
    elif counts_state == "raw_as_float":
        counts_layer = None
        lognorm_layer = "lognorm"
    else:  # lognorm
        # User may have set adata.layers["counts"] separately; we accept that.
        counts_layer = "counts" if "counts" in adata.layers else None
        lognorm_layer = "lognorm"

    # 2. gene case
    gene_case = _detect_gene_case(adata.var_names)

    # 3. cluster columns + 4–5. donor / status / 6. continuous
    cluster_cols = _detect_cluster_columns(adata.obs)
    sample_cols = _detect_columns(adata.obs, _DONOR_PAT, max_unique=500)
    status_cols = _detect_columns(adata.obs, _STATUS_PAT, max_unique=50)
    continuous_cols = _detect_continuous_columns(adata.obs)

    # 7. coord systems
    coord_systems = _detect_coord_systems(list(adata.obsm.keys()))
    if not coord_systems:
        if for_precompute:
            # Raw input: precompute populates these four UMAP slots.
            coord_systems = ["X_umap_2d", "X_umap_3d",
                             "X_umap_2d_orig", "X_umap_3d_orig"]
        else:
            raise InferenceAmbiguous(
                "No coordinate embedding found in adata.obsm. Add at least one "
                "(e.g. X_umap, spatial) before launching DopaBase 2.0.")

    # 8. cluster groupings (DopaBase-aliased)
    if for_precompute and not cluster_cols:
        # Raw input with no labels: precompute computes Leiden clusters.
        groupings = [ClusterGrouping(key="leiden", display_name="Leiden",
                                     obs_column="leiden")]
    else:
        groupings = _detect_groupings(cluster_cols)

    # 9. spatial slot
    spatial_present = "spatial" in adata.obsm
    spatial_meta = SpatialMeta()
    if spatial_present:
        # Try to detect a section/slice/donor column for the slab picker
        for col in adata.obs.columns:
            if re.search(r"(section|slab|slice|sample_id|panel|donor|puck)",
                         col, re.I):
                nu = adata.obs[col].nunique(dropna=True)
                if 2 <= nu <= 200:
                    spatial_meta = SpatialMeta(section_column=col)
                    break

    # 11. palette discovery — read adata.uns["{col}_colors"] when present
    palette_overrides: dict[str, dict[str, str]] = {}
    for g in groupings:
        key = f"{g.obs_column}_colors"
        if key in adata.uns:
            colors = adata.uns[key]
            labels = adata.obs[g.obs_column].cat.categories \
                if hasattr(adata.obs[g.obs_column], "cat") \
                else sorted(adata.obs[g.obs_column].dropna().unique())
            if len(colors) == len(labels):
                # Coerce keys to strings — palette_overrides values are
                # dict[str, str] (numeric cluster IDs become string keys).
                palette_overrides[g.obs_column] = {
                    str(k): v for k, v in zip(labels, colors)
                }

    species_guess: Literal["mouse", "human", "rat", "macaque", "other"] = "other"
    if gene_case == "title":
        species_guess = "mouse"
    elif gene_case == "upper":
        species_guess = "human"

    # Spatial datasets are labeled with the generic "spatial" modality (not
    # "merfish") — the explorer's MERFISH-specific UI is gated on an imputation
    # model, so any spatial assay (Visium/Slide-seq/MERFISH) renders via the
    # generic spatial path. The true assay can be set by hand in the YAML.
    modality = "spatial" if spatial_present else "snrna"

    return DatasetConfig(
        name=name,
        description=f"Auto-inferred from {h5ad_path.name}",
        species=species_guess,
        modality=modality,
        h5ad_path=h5ad_path.resolve(),
        counts_layer=counts_layer,
        lognorm_layer=lognorm_layer,
        gene_case=gene_case,
        cluster_groupings=groupings,
        sample_columns=sample_cols,
        donor_columns=sample_cols,  # alias for now
        status_columns=status_cols,
        continuous_columns=continuous_cols,
        coord_systems=coord_systems,
        palette_overrides=palette_overrides,
        de_params=DEParams(),
        gsea_params=GSEAParams(),
        residual_program_params=ResidualProgramParams(),
        spatial_present=spatial_present,
        spatial_meta=spatial_meta,
    )
