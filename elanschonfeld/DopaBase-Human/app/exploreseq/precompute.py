"""Precompute pipeline for an arbitrary .h5ad → exploreseq artifacts.

Run once per dataset to populate everything the live dashboard expects:

  - cfg.precompute_dir/gene_programs/{grouping}/{cluster}/{scores,loadings}.parquet
  - cfg.tree_artifact_dir/{grouping}/{tree.json, node_index.json, markers.csv}
  - cfg.precompute_dir/lognorm.npz   (cached normalised matrix, optional)
  - cfg.precompute_dir/qc_cache.npz  (per-cell totals + per-gene means)

Designed to be called from `exploreseq precompute <h5ad>` (cli.py) or
directly from Python via `precompute_dataset(h5ad_path, cfg=None)`.

NOT in scope:
  - MERFISH alignment (Gaertner-specific)
  - ALRA imputation (opt-in via separate flag if added later)
  - Allen CCF atlas contours (DopaBase-specific)

Graceful skip rules:
  - Gene programs need ≥50 cells per cluster (else skipped silently)
  - Cluster tree needs ≥3 clusters with ≥10 cells each (else skipped)
  - Both need either obsm['X_pca'] or raw counts to fall back on PCA
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
import scipy.sparse as sp

from .constants import SEED


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]", "_", str(name))


def _sha256(path: Path, _chunk: int = 1 << 20) -> str:
    """Streaming SHA-256 of a file (used to tie artifacts to the raw input)."""
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(_chunk), b""):
            h.update(block)
    return h.hexdigest()


def _fingerprint(raw_sha: str, filter_params, paga_root,
                 grouping_cols) -> str:
    """Stable hash of every input that determines the processed output, so
    `exploreseq launch` can decide whether a cached processed.h5ad is current.
    Filter provenance fields (n_cells_*, sha) are excluded — they are outputs."""
    import hashlib
    payload = {
        "raw": raw_sha,
        "filter": (filter_params.model_dump(
            exclude={"n_cells_before", "n_cells_after",
                     "n_doublets_removed", "raw_h5ad_sha256"})
            if filter_params is not None else None),
        "paga_root": paga_root.model_dump() if paga_root is not None else None,
        "groupings": sorted(map(str, grouping_cols)),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _apply_filters(adata: ad.AnnData, fp) -> tuple[ad.AnnData, dict]:
    """Cell/gene QC + scrublet doublet removal, BEFORE lognorm/PCA/clustering
    (so it runs while .X is still raw counts, which both filter_cells and
    scrublet require). Returns (filtered_adata, provenance_report)."""
    import scanpy as sc

    _ensure_qc_metrics(adata)
    n0 = int(adata.n_obs)
    report = {"n_cells_before": n0, "n_cells_after": n0, "n_doublets_removed": 0}
    if fp is None or not fp.enabled:
        return adata, report

    sc.pp.filter_cells(adata, min_genes=fp.min_genes_per_cell)
    sc.pp.filter_cells(adata, min_counts=fp.min_counts_per_cell)
    mito_col = ("percent_mito" if "percent_mito" in adata.obs.columns
                else ("percent.mt" if "percent.mt" in adata.obs.columns else None))
    if mito_col is not None:
        adata = adata[adata.obs[mito_col] <= fp.max_percent_mito].copy()
    sc.pp.filter_genes(adata, min_cells=fp.min_cells_per_gene)

    n_dbl = 0
    if fp.scrublet:
        try:
            sc.pp.scrublet(adata, threshold=fp.scrublet_threshold, random_state=SEED)
            if "predicted_doublet" in adata.obs.columns:
                mask = adata.obs["predicted_doublet"].to_numpy().astype(bool)
                n_dbl = int(mask.sum())
                adata = adata[~mask].copy()
        except Exception as e:  # scrublet is fragile on tiny/odd data; never fatal
            print(f"  [filter] scrublet skipped: {e}")

    report["n_cells_after"] = int(adata.n_obs)
    report["n_doublets_removed"] = n_dbl
    return adata, report


# _looks_like_raw_counts is defined once below (near the gene-programs code);
# the previous duplicate here was dead (shadowed) and has been removed.


def _ensure_qc_metrics(adata: ad.AnnData) -> list[str]:
    """Add nCount_RNA / nFeature_RNA / percent_mito when missing. Returns the
    list of column names actually added."""
    import scanpy as sc

    added = []
    if "nCount_RNA" not in adata.obs.columns and "n_counts" not in adata.obs.columns:
        if sp.issparse(adata.X):
            adata.obs["nCount_RNA"] = np.asarray(adata.X.sum(axis=1)).ravel()
        else:
            adata.obs["nCount_RNA"] = np.asarray(adata.X).sum(axis=1)
        added.append("nCount_RNA")
    if "nFeature_RNA" not in adata.obs.columns and "n_genes" not in adata.obs.columns:
        if sp.issparse(adata.X):
            adata.obs["nFeature_RNA"] = np.asarray((adata.X > 0).sum(axis=1)).ravel()
        else:
            adata.obs["nFeature_RNA"] = np.asarray((adata.X > 0).sum(axis=1))
        added.append("nFeature_RNA")
    if "percent_mito" not in adata.obs.columns and "percent.mt" not in adata.obs.columns:
        # Detect mito genes by prefix (mt- for mouse, MT- for human, case-insens.)
        mito_mask = adata.var_names.str.upper().str.startswith("MT-")
        if mito_mask.any():
            X = adata.X
            mt_sum = np.asarray((X[:, mito_mask]).sum(axis=1)).ravel() if sp.issparse(X) \
                else np.asarray(X[:, mito_mask]).sum(axis=1)
            total = (np.asarray(X.sum(axis=1)).ravel()
                     if sp.issparse(X) else np.asarray(X).sum(axis=1))
            with np.errstate(divide="ignore", invalid="ignore"):
                pct = np.where(total > 0, mt_sum / total * 100.0, 0.0)
            adata.obs["percent_mito"] = pct.astype(np.float32)
            added.append("percent_mito")
    return added


def _primary_cluster_col(adata: ad.AnnData) -> str | None:
    """The obs column PAGA should group on: the UI's default clustering."""
    for c in ("leiden", "leiden_cluster", "louvain", "seurat_clusters", "km29",
              "predicted_clusters", "predicted_cluster_name", "predicted_NBH",
              "cell_type", "cluster"):
        if c in adata.obs.columns and adata.obs[c].nunique(dropna=True) >= 2:
            return c
    return None


def _paga_init_positions(adata: ad.AnnData, cluster_col: str,
                         seed: int = SEED, root_label: str | None = None) -> np.ndarray:
    """Per-cell 2D initialisation that carries PAGA's global topology.

    This reimplements the PAGA-init idea directly on the kNN graph instead of
    scanpy's ``sc.tl.paga`` (whose igraph adjacency call is broken under the
    igraph/scipy combo in some envs):

      1. cluster-cluster connectivity  C = Zᵀ · connectivities · Z
      2. force-directed (Fruchterman-Reingold) layout of that k-node graph
      3. each cell starts at its cluster's position + tiny jitter

    Feeding this as ``init_pos`` to UMAP reproduces the hallmark of a PAGA UMAP:
    related clusters start near each other, so global structure is preserved.
    Also stashes a paga-like ``adata.uns['paga']`` for downstream consumers.

    When ``root_label`` names a category of ``cluster_col`` we pin that cluster
    at the origin and let the force-directed layout grow outward from it, so the
    embedding radiates from the user-chosen root (the 'manual root' option).
    """
    import networkx as nx

    conn = adata.obsp["connectivities"]
    cats = adata.obs[cluster_col].astype("category")
    codes = cats.cat.codes.to_numpy()
    k = len(cats.cat.categories)
    n = len(codes)
    Z = sp.csr_matrix((np.ones(n), (np.arange(n), codes)), shape=(n, k))
    C = np.asarray((Z.T @ conn @ Z).todense())
    np.fill_diagonal(C, 0.0)

    G = nx.from_numpy_array(C)
    categories = list(cats.cat.categories)
    if root_label is not None and root_label in categories:
        ri = categories.index(root_label)
        pos = nx.spring_layout(G, weight="weight", seed=seed, dim=2,
                               pos={ri: (0.0, 0.0)}, fixed=[ri])
    else:
        root_label = None
        pos = nx.spring_layout(G, weight="weight", seed=seed, dim=2)
    cluster_pos = np.array([pos[i] for i in range(k)], dtype=np.float32)
    cluster_pos -= cluster_pos.mean(axis=0)

    rng = np.random.default_rng(seed)
    init = (cluster_pos[codes]
            + rng.normal(scale=0.01, size=(n, 2)).astype(np.float32))
    adata.uns["paga"] = {"groups": cluster_col,
                         "connectivities": sp.csr_matrix(C),
                         "pos": cluster_pos,
                         "root": root_label}
    return init.astype(np.float32)


def _resolve_root_label(adata: ad.AnnData, cluster_col: str, paga_root) -> str | None:
    """Map a PagaRootParams choice onto a category of the layout cluster column.
    Returns None (unsupervised) unless mode=='manual' and the chosen root_cluster
    is actually a category of cluster_col."""
    if paga_root is None or getattr(paga_root, "mode", "unsupervised") != "manual":
        return None
    root = getattr(paga_root, "root_cluster", None)
    if root is None:
        return None
    cats = set(map(str, adata.obs[cluster_col].astype("category").cat.categories))
    if str(root) in cats:
        return str(root)
    print(f"  [prep] manual PAGA root {root!r} not a category of {cluster_col!r}; "
          f"falling back to unsupervised")
    return None


def _ensure_embeddings(adata: ad.AnnData, seed: int = SEED, paga_root=None) -> list[str]:
    """Populate the FOUR embedding slots the live app toggles between:

        X_umap_2d / X_umap_3d            = PAGA-initialised  ('PAGA' toggle)
        X_umap_2d_orig / X_umap_3d_orig  = plain spectral-init ('RPCA' toggle)

    Any slot already present is kept (skip-if-exists, per the 'reuse the
    object's embedding if it has one' rule). Degrades gracefully: with no kNN
    graph nothing is computed; with no usable cluster column the PAGA slots
    mirror the plain ones so the toggle still functions.
    """
    import scanpy as sc

    steps: list[str] = []
    om = adata.obsm
    if "neighbors" not in adata.uns:
        return steps

    # --- plain (orig) 2D: reuse any existing UMAP, else compute ---
    if "X_umap_2d_orig" not in om:
        existing = om.get("X_umap_2d", om.get("X_umap"))
        if existing is not None:
            om["X_umap_2d_orig"] = np.asarray(existing)[:, :2]
            steps.append("plain 2D (reused existing UMAP)")
        else:
            sc.tl.umap(adata, n_components=2, random_state=seed)
            om["X_umap_2d_orig"] = np.asarray(om["X_umap"]).copy()
            steps.append("plain UMAP 2D")

    # --- plain (orig) 3D ---
    if "X_umap_3d_orig" not in om:
        existing = om.get("X_umap_3d")
        if existing is not None and np.asarray(existing).shape[1] >= 3:
            om["X_umap_3d_orig"] = np.asarray(existing)[:, :3]
            steps.append("plain 3D (reused existing UMAP_3d)")
        else:
            saved = om.get("X_umap")
            sc.tl.umap(adata, n_components=3, random_state=seed)
            om["X_umap_3d_orig"] = np.asarray(om["X_umap"]).copy()
            if saved is not None:
                om["X_umap"] = saved
            steps.append("plain UMAP 3D")

    # --- PAGA layout (needs a cluster column) ---
    cluster_col = _primary_cluster_col(adata)
    if cluster_col is None:
        om.setdefault("X_umap_2d", om["X_umap_2d_orig"])
        om.setdefault("X_umap_3d", om["X_umap_3d_orig"])
        return steps
    root_label = _resolve_root_label(adata, cluster_col, paga_root)

    # --- PAGA-init 2D ---
    # Default: canonical scanpy PAGA (sc.tl.paga -> sc.pl.paga(plot=False) ->
    # umap init_pos='paga'). scanpy's graph layout cannot pin a chosen cluster,
    # so the manual-root case uses the custom cluster-graph layout below; the
    # custom path is also the fallback if scanpy's PAGA errors in some env.
    if "X_umap_2d" not in om:
        done = False
        if root_label is None:
            try:
                os.environ.setdefault("MPLBACKEND", "Agg")
                sc.tl.paga(adata, groups=cluster_col)
                sc.pl.paga(adata, plot=False)        # fills uns['paga']['pos']
                saved = om.get("X_umap")
                sc.tl.umap(adata, init_pos="paga", random_state=seed)
                om["X_umap_2d"] = np.asarray(om["X_umap"]).copy()
                if saved is not None:
                    om["X_umap"] = saved
                steps.append(f"PAGA-init UMAP 2D (scanpy, groups={cluster_col})")
                done = True
            except Exception as e:
                print(f"  [prep] scanpy PAGA failed ({e}); using networkx fallback")
        if not done:
            try:
                init2d = _paga_init_positions(adata, cluster_col, seed=seed,
                                              root_label=root_label)
                saved = om.get("X_umap")
                sc.tl.umap(adata, init_pos=init2d, random_state=seed)
                om["X_umap_2d"] = np.asarray(om["X_umap"]).copy()
                if saved is not None:
                    om["X_umap"] = saved
                _rn = f", root={root_label}" if root_label else ""
                steps.append(f"PAGA-init UMAP 2D (custom{_rn})")
            except Exception as e:
                print(f"  [prep] PAGA UMAP 2D skipped: {e}")
                om["X_umap_2d"] = om["X_umap_2d_orig"]

    # --- custom PAGA-init 3D. scanpy's init_pos='paga' only produces 2D positions, so
    #     seed each cell at its cluster's node in a 3D layout of the PAGA graph.
    #
    #     Do NOT route this through sc.tl.umap. simplicial_set_embedding min-max rescales
    #     EVERY init column independently to [0,10] (umap-learn 0.5.9), so the previous
    #     "2D PAGA coords + 1e-4 random z" init was silently turned into a full-range
    #     RANDOM third axis with x/y anisotropically stretched. Mirrors the fix in
    #     human_integration/scripts/13_build_browser.py::_paga_seed_3d. ---
    if "X_umap_3d" not in om:
        try:
            from umap.umap_ import find_ab_params, make_epochs_per_sample
            from umap.layouts import optimize_layout_euclidean
            from scipy.sparse.csgraph import shortest_path
            import scipy.sparse as _sp

            # 3D layout of the PAGA cluster graph: classical MDS on graph distances
            C = np.asarray(_sp.csr_matrix(adata.uns["paga"]["connectivities"]).todense(), float)
            C = 0.5 * (C + C.T); C[C < 0.01] = 0.0
            nn_ = C.shape[0]
            D = shortest_path(_sp.csr_matrix(np.where(C > 0, 1.0 / np.maximum(C, 1e-12), 0.0)),
                              directed=False)
            ok = np.isfinite(D)
            if not ok.all():
                D = np.where(ok, D, D[ok].max() * 2.0)
            J = np.eye(nn_) - np.ones((nn_, nn_)) / nn_
            w_, V_ = np.linalg.eigh(-0.5 * J @ (D ** 2) @ J)
            idx_ = np.argsort(w_)[::-1][:3]
            N = V_[:, idx_] * np.sqrt(np.clip(w_[idx_], 0.0, None))
            N = N - N.mean(0)
            N = N / (np.abs(N).max() + 1e-12) * 5.0          # UNIFORM scale, all three axes

            codes_ = adata.obs[adata.uns["paga"]["groups"]].cat.codes.values.copy()
            codes_[codes_ < 0] = 0
            rng = np.random.default_rng(seed)
            init3 = (N[codes_] + rng.normal(scale=0.08 * float(np.abs(N).max()),
                                            size=(adata.n_obs, 3))).astype(np.float32)

            g_ = adata.obsp["connectivities"].tocoo(); g_.sum_duplicates()
            n_epochs = 200
            g_.data[g_.data < (g_.data.max() / float(n_epochs))] = 0.0
            g_.eliminate_zeros()
            a_, b_ = find_ab_params(1.0, 0.5)
            rs_ = np.random.RandomState(seed).randint(
                np.iinfo(np.int32).min, np.iinfo(np.int32).max, 3).astype(np.int64)
            emb_ = np.ascontiguousarray(init3)
            om["X_umap_3d"] = np.asarray(optimize_layout_euclidean(
                emb_, emb_, g_.row.astype(np.int32), g_.col.astype(np.int32), n_epochs,
                g_.shape[1], make_epochs_per_sample(g_.data, n_epochs), a_, b_, rs_,
                gamma=1.0, initial_alpha=1.0, negative_sample_rate=5.0,
                move_other=True, verbose=False), np.float32)
            steps.append("PAGA-init UMAP 3D (custom)")
        except Exception as e:
            print(f"  [prep] PAGA UMAP 3D skipped: {e}")
            om["X_umap_3d"] = om["X_umap_3d_orig"]
    return steps


def _ensure_pipeline_basics(adata: ad.AnnData, n_pcs: int = 50,
                             n_neighbors: int = 15, resolution: float = 0.8,
                             paga_root=None) -> list[str]:
    """Counts-matrix → webapp-ready in one pass. Each step skipped if its
    output is already present, so re-runs are cheap. Returns a list of
    short descriptions of what was computed.

    Order: QC → lognorm → HVG → PCA → neighbors → Leiden → UMAP 2D → UMAP 3D.
    """
    import scanpy as sc

    seed = SEED  # fixed seed so PCA / neighbors / Leiden / UMAP are reproducible

    steps: list[str] = []

    # 1. QC metrics
    qc_added = _ensure_qc_metrics(adata)
    if qc_added:
        steps.append(f"QC: {', '.join(qc_added)}")

    # 2. Lognorm layer (handled separately below by _ensure_lognorm, but we
    #    need .X to be lognorm-ish for everything that follows; if .X is raw
    #    counts, we operate on a normalised copy so adata.X stays raw).
    if _looks_like_raw_counts(adata):
        if "lognorm" not in adata.layers:
            tmp = adata.copy()
            sc.pp.normalize_total(tmp, target_sum=1e4)
            sc.pp.log1p(tmp)
            adata.layers["lognorm"] = tmp.X
            steps.append("lognorm layer (CP10K + log1p)")
        # Use lognorm for downstream HVG/PCA so we don't mutate raw .X.
        work = ad.AnnData(X=adata.layers["lognorm"], obs=adata.obs,
                          var=adata.var, uns=dict(adata.uns), obsm=dict(adata.obsm))
    else:
        # .X already lognorm-ish; alias as the lognorm layer too.
        if "lognorm" not in adata.layers:
            adata.layers["lognorm"] = adata.X.copy()
        work = adata

    # 3. HVG flag in var
    if "highly_variable" not in adata.var.columns:
        try:
            sc.pp.highly_variable_genes(work, n_top_genes=2000, flavor="seurat",
                                         span=1.0)
            adata.var["highly_variable"] = work.var["highly_variable"].values
            steps.append("HVG (2,000 highly variable genes)")
        except Exception as e:
            print(f"  [prep] HVG selection skipped: {e}")

    # 4. PCA (only on HVGs if available, else all genes capped at 5,000 for speed)
    if "X_pca" not in adata.obsm:
        n_max = adata.shape[1]
        n_cells = adata.shape[0]
        n_pcs_use = min(n_pcs, n_max - 1, n_cells - 1)
        try:
            sc.pp.scale(work, max_value=10, zero_center=False)
            sc.tl.pca(work, n_comps=n_pcs_use, random_state=seed)
            adata.obsm["X_pca"] = work.obsm["X_pca"]
            steps.append(f"PCA ({n_pcs_use} components)")
        except Exception as e:
            print(f"  [prep] PCA skipped: {e}")

    # 5. Neighbors graph (always rebuild if PCA is present but neighbors aren't)
    if "neighbors" not in adata.uns and "X_pca" in adata.obsm:
        try:
            sc.pp.neighbors(adata, n_neighbors=n_neighbors,
                             n_pcs=min(n_pcs, adata.obsm["X_pca"].shape[1]),
                             random_state=seed)
            steps.append(f"kNN graph (k={n_neighbors})")
        except Exception as e:
            print(f"  [prep] kNN graph skipped: {e}")

    # 6. Leiden clusters (only if no usable cluster column was detected)
    has_cluster_col = any(c in adata.obs.columns for c in (
        "leiden", "leiden_cluster", "louvain", "seurat_clusters",
        "km29", "predicted_clusters", "predicted_cluster_name",
        "predicted_NBH", "cell_type", "cluster"))
    if not has_cluster_col and "neighbors" in adata.uns:
        try:
            sc.tl.leiden(adata, resolution=resolution, key_added="leiden",
                          random_state=seed)
            steps.append(f"Leiden clusters (resolution={resolution})")
        except Exception as e:
            print(f"  [prep] Leiden skipped: {e}")

    # 7. Embeddings — four slots: plain (RPCA) + PAGA-initialised, 2D + 3D.
    steps += _ensure_embeddings(adata, seed=seed, paga_root=paga_root)

    return steps


def _ensure_lognorm(adata: ad.AnnData, layer_name: str = "lognorm") -> bool:
    """Ensure adata.layers[layer_name] holds CP10K+log1p values. Kept for
    backward compatibility; new code should call _ensure_pipeline_basics."""
    if layer_name in adata.layers:
        return False
    import scanpy as sc

    X = adata.X
    sample = X.data[:50_000] if sp.issparse(X) else np.asarray(X).ravel()[:50_000]
    if sample.size == 0:
        return False
    xmax = float(np.abs(sample).max())
    is_integer = bool(np.allclose(sample, np.round(sample)))
    if not is_integer and xmax <= 30.0:
        adata.layers[layer_name] = adata.X.copy()
        return False

    tmp = adata.copy()
    sc.pp.normalize_total(tmp, target_sum=1e4)
    sc.pp.log1p(tmp)
    adata.layers[layer_name] = tmp.X
    return True


def _cluster_centroids(adata: ad.AnnData, grouping_col: str,
                       embed_key: str = "X_pca", max_pcs: int = 50
                       ) -> tuple[pd.DataFrame, np.ndarray]:
    """Mean PC-coordinate per cluster, used as the input to hierarchical
    clustering for the binary tree.

    Returns (centroids_df indexed by cluster label, cluster_sizes)."""
    if embed_key not in adata.obsm:
        # Compute a quick PCA on the lognorm matrix.
        import scanpy as sc
        if "lognorm" in adata.layers:
            tmp = adata.copy()
            tmp.X = tmp.layers["lognorm"]
        else:
            tmp = adata.copy()
        sc.pp.highly_variable_genes(tmp, n_top_genes=2000, flavor="seurat_v3",
                                    span=1.0)
        sc.pp.scale(tmp, max_value=10)
        sc.tl.pca(tmp, n_comps=min(max_pcs, tmp.shape[1] - 1, tmp.shape[0] - 1))
        adata.obsm[embed_key] = tmp.obsm["X_pca"]

    X = np.asarray(adata.obsm[embed_key])[:, :max_pcs]
    labels = adata.obs[grouping_col].astype(str).to_numpy()
    cats = sorted(c for c in np.unique(labels) if c not in ("nan", "NA", ""))
    centroids = np.vstack([X[labels == c].mean(axis=0) for c in cats])
    sizes = np.array([(labels == c).sum() for c in cats])
    return pd.DataFrame(centroids, index=cats), sizes


def _linkage_to_tree(Z: np.ndarray, leaf_labels: list[str]
                     ) -> tuple[dict, dict]:
    """Convert a scipy linkage matrix into the (tree.json, node_index.json)
    schema the Binary Tree tab expects.

    Z is (n-1) × 4: [left, right, dist, n_descendants] with leaf indices
    < n and internal node indices ≥ n.
    """
    n_leaves = len(leaf_labels)
    # First, build the full set of descendant-leaves per node (recursive).
    descendants: dict[int, list[str]] = {}

    def _descend(node_id: int) -> list[str]:
        if node_id < n_leaves:
            return [leaf_labels[node_id]]
        if node_id in descendants:
            return descendants[node_id]
        row = Z[node_id - n_leaves]
        left, right = int(row[0]), int(row[1])
        leaves = _descend(left) + _descend(right)
        descendants[node_id] = leaves
        return leaves

    for i in range(n_leaves, n_leaves + len(Z)):
        _descend(i)

    # Build node_index.json (internal nodes only).
    node_index: dict = {}
    for i in range(len(Z)):
        node_id = n_leaves + i
        row = Z[i]
        left, right = int(row[0]), int(row[1])
        node_index[str(node_id)] = {
            "leaves": _descend(node_id),
            "left": _descend(left),
            "right": _descend(right),
        }

    # Build the nested tree.json starting at the root.
    def _to_nested(node_id: int) -> dict:
        if node_id < n_leaves:
            return {
                "name": leaf_labels[node_id],
                "leaf": True,
                "node_id": int(node_id),
            }
        row = Z[node_id - n_leaves]
        left, right = int(row[0]), int(row[1])
        return {
            "name": f"N{node_id}",
            "leaf": False,
            "node_id": int(node_id),
            "children": [_to_nested(left), _to_nested(right)],
        }

    root_id = n_leaves + len(Z) - 1
    tree_json = _to_nested(root_id)
    return tree_json, node_index


def _precompute_tree(adata: ad.AnnData, grouping_col: str, grouping_key: str,
                      out_dir: Path, min_cells_per_cluster: int = 10
                      ) -> int:
    """Build tree.json + node_index.json + markers.csv for one grouping.

    Returns the number of leaves the tree contains; 0 if skipped.
    """
    from scipy.cluster.hierarchy import linkage

    out_dir.mkdir(parents=True, exist_ok=True)
    centroids, sizes = _cluster_centroids(adata, grouping_col)
    keep_mask = sizes >= min_cells_per_cluster
    if int(keep_mask.sum()) < 3:
        print(f"  [tree] {grouping_key}: only {int(keep_mask.sum())} cluster(s) "
              "have ≥10 cells; skipping tree (need ≥3).")
        return 0

    leaf_labels = list(centroids.index[keep_mask])
    C = centroids.values[keep_mask]
    # Match Seurat::BuildClusterTree(dims=...) EXACTLY (Azcorra & Gaertner 2023):
    # ape::as.phylo(hclust(dist(cluster_avg_embedding), method="complete")). scipy
    # complete-linkage on Euclidean reproduces hclust's default "complete" bit-for-bit.
    Z = linkage(C, method="complete", metric="euclidean")
    tree_json, node_index = _linkage_to_tree(Z, leaf_labels)
    (out_dir / "tree.json").write_text(json.dumps(tree_json, indent=2))
    (out_dir / "node_index.json").write_text(json.dumps(node_index, indent=2))
    print(f"  [tree] {grouping_key}: {len(leaf_labels)} leaves, "
          f"{len(node_index)} internal nodes")

    # Per-split markers via Wilcoxon on the lognorm layer.
    rows = _per_split_markers(adata, grouping_col, node_index)
    markers_df = pd.DataFrame(rows)
    if not markers_df.empty:
        markers_df.to_csv(out_dir / "markers.csv", index=False)
        print(f"  [tree] {grouping_key}: {len(markers_df)} marker rows")
    return len(leaf_labels)


def _per_split_markers(adata: ad.AnnData, grouping_col: str,
                       node_index: dict, top_n: int = 30,
                       n_candidates: int = 200) -> list[dict]:
    """Per internal node: ROC markers (AUROC + Seurat-style power) on the
    lognorm layer between the left and right child leaves.

    Wilcoxon is used only as a fast pre-filter to pick ~``n_candidates`` genes;
    each candidate then gets a true AUROC (gene as a classifier of left-vs-right)
    and the node's markers are ranked by power = |2·(AUROC − 0.5)|, matching
    Seurat's ``test.use='roc'`` (myAUC / power) that DopaBase's tree shipped.
    AUROC is computed from the rank-sum (Mann-Whitney U), tie-corrected.
    """
    import scanpy as sc
    from scipy.sparse import issparse
    from scipy.stats import rankdata

    rows: list[dict] = []
    labels = adata.obs[grouping_col].astype(str).to_numpy()
    use_layer = "lognorm" if "lognorm" in adata.layers else None

    for node_id_str, payload in node_index.items():
        left_set = set(payload["left"])
        right_set = set(payload["right"])
        in_left = np.isin(labels, list(left_set))
        in_right = np.isin(labels, list(right_set))
        n_left, n_right = int(in_left.sum()), int(in_right.sum())
        if n_left < 5 or n_right < 5:
            continue
        sub = adata[in_left | in_right].copy()
        sub.obs["__split__"] = pd.Categorical(
            np.where(np.isin(sub.obs[grouping_col].astype(str), list(left_set)),
                     "left", "right"),
            categories=["left", "right"])
        # Cheap candidate pre-filter (both directions) via Wilcoxon.
        try:
            sc.tl.rank_genes_groups(
                sub, groupby="__split__", reference="right",
                method="wilcoxon", layer=use_layer, use_raw=False,
                n_genes=n_candidates, key_added="rgg")
        except Exception as e:
            print(f"    [markers] node {node_id_str}: skipped ({e})")
            continue
        result = sub.uns["rgg"]
        lfc_by_gene = dict(zip(result["names"]["left"],
                               result["logfoldchanges"]["left"]))
        padj_by_gene = dict(zip(result["names"]["left"],
                                result["pvals_adj"]["left"]))
        candidates = list(result["names"]["left"][:n_candidates])

        X = sub.layers[use_layer] if use_layer else sub.X
        gene_idx = {g: i for i, g in enumerate(sub.var_names)}
        left_mask = (sub.obs["__split__"] == "left").to_numpy()
        right_mask = ~left_mask
        denom = float(n_left * n_right)

        scored: list[dict] = []
        for gene in candidates:
            j = gene_idx.get(gene)
            if j is None:
                continue
            col = (X[:, j].toarray().ravel() if issparse(X)
                   else np.asarray(X[:, j]).ravel())
            # AUROC of this gene as a left-vs-right classifier (tie-corrected).
            ranks = rankdata(col)
            u_left = ranks[left_mask].sum() - n_left * (n_left + 1) / 2.0
            auc = float(u_left / denom)            # >0.5 ⇒ higher in 'left'
            power = abs(2.0 * (auc - 0.5))
            scored.append({
                "gene": str(gene),
                "roc_auc": round(auc, 4),
                "power": round(power, 4),
                "avg_log2FC": float(lfc_by_gene.get(gene, np.nan)),
                "p_val_adj": float(padj_by_gene.get(gene, np.nan)),
                "pct.1": round(float((col[left_mask] > 0).mean()), 3),
                "pct.2": round(float((col[right_mask] > 0).mean()), 3),
                "node_id": int(node_id_str),
                "left": "|".join(payload["left"]),
                "right": "|".join(payload["right"]),
            })
        # Rank by ROC power, keep the strongest markers either direction.
        scored.sort(key=lambda r: r["power"], reverse=True)
        rows.extend(scored[:top_n])
    return rows


def _looks_like_raw_counts(adata: ad.AnnData) -> bool:
    """True iff adata.X looks like integer raw UMI counts.

    Residual gene programs require raw counts (Pearson residualisation
    breaks on already-normalised data → emits NaNs that crash PCA)."""
    X = adata.X
    sample = X.data[:50_000] if sp.issparse(X) else np.asarray(X).ravel()[:50_000]
    if sample.size == 0:
        return False
    return bool(np.allclose(sample, np.round(sample)) and sample.min() >= 0)


def _precompute_gene_programs(adata: ad.AnnData, grouping_col: str,
                               grouping_key: str, out_dir: Path,
                               k_max: int = 5, min_cells: int = 50
                               ) -> int:
    """Run within-cluster residual gene programs. Returns count of
    successfully-processed clusters. Skips entirely (returns 0) if X
    isn't raw counts — Pearson residuals NaN out otherwise."""
    if not _looks_like_raw_counts(adata):
        print(f"    [programs] {grouping_key}: X is not raw counts "
              "(Pearson residuals need raw UMIs); skipping. Provide a "
              "h5ad with raw counts in .X to enable gene programs.")
        return 0
    out_dir.mkdir(parents=True, exist_ok=True)
    from .analysis_residual import fit_residual_programs

    obs_vals = adata.obs[grouping_col].astype(str)
    cats = sorted(c for c in obs_vals.dropna().unique()
                  if c not in ("NA", "", "nan"))
    n_ok = 0
    for cluster in cats:
        n = int((obs_vals == cluster).sum())
        if n < min_cells:
            continue
        cdir = out_dir / _safe(cluster)
        cdir.mkdir(exist_ok=True)
        try:
            b = fit_residual_programs(
                adata, cluster=cluster, groupby=grouping_col,
                n_top_hvg=2000, K_max=k_max,
                bootstrap_n=0, horn_n_shuffles=20,
            )
        except Exception as e:
            print(f"    [programs] {cluster!r} n={n} FAILED: {e}")
            continue
        b.scores.to_parquet(cdir / "scores.parquet")
        b.loadings.to_parquet(cdir / "loadings.parquet")
        top = {pc: b.loadings.loc[pc].abs().nlargest(10).index.tolist()
               for pc in b.scores.columns}
        (cdir / "meta.json").write_text(json.dumps({
            "cluster": cluster, "n_cells": b.n_cells, "K": b.K,
            "var_explained": b.var_explained.to_dict(),
            "top_loading_genes_abs": top, "params": b.params,
        }, indent=2, default=str))
        n_ok += 1
        print(f"    [programs] {cluster:30s} n={n:5d} K={b.K} "
              f"top-PC var={b.var_explained.iloc[0]:.3f}")
    return n_ok


# ---------------------------------------------------------------------------
# ALRA — Adaptively-thresholded Low-Rank Approximation (denoising/imputation)
# ---------------------------------------------------------------------------
def _choose_alra_k(s: np.ndarray, noise_start: int, z_thresh: float) -> int:
    """Pick the ALRA rank from the singular-value spectrum (the 'spectral gap').

    Spacings d_i = s_i - s_{i+1} are large while we are still inside signal and
    collapse to noise once the singular values are random-matrix junk. We model
    the noise spacings (the tail beyond ``noise_start``) as Gaussian and keep the
    largest leading spacing whose z-score exceeds ``z_thresh``. k = that index+1.
    """
    spacings = s[:-1] - s[1:]                      # length K-1
    noise_start = min(noise_start, len(spacings) - 1)
    noise = spacings[noise_start:]
    mu = float(noise.mean())
    sigma = float(noise.std())
    if sigma <= 0:
        return max(2, min(10, len(s) - 1))
    z = (spacings[:noise_start] - mu) / sigma
    sig = np.nonzero(z > z_thresh)[0]
    if sig.size == 0:
        return max(2, min(10, len(s) - 1))         # no clear gap → conservative
    return int(sig.max()) + 1                       # spacing j ⇒ keep j+1 comps


def _precompute_alra(adata: ad.AnnData, out_path: Path, *,
                     K: int = 100, noise_start: int = 80,
                     z_thresh: float = 6.0, seed: int = SEED,
                     gene_chunk: int = 512) -> dict:
    """Write ``alra_factors.npz`` (rank-k SVD factors) next to the dataset.

    The live app never stores a dense imputed matrix; it reconstructs ONE gene
    on demand via the canonical-ALRA contract in data.py::

        raw = U_scaled @ Vt[:, g]
        col = where(raw > t_thresh[g], raw * scale[g] + offset[g], 0.0)
        col = clip(col, 0, None)                       # ALRA clamps negatives
        col[orig_lognorm > 0 & col == 0] = orig_lognorm  # zero-preserve

    so this generator emits exactly these arrays:
      U_scaled   (n_cells, k) = U_k * s_k        float32
      Vt         (k, n_genes) = V_k^T            float32
      t_thresh   (n_genes,)   = |quantile(recon[:, g], 0.001)|  (ALRA noise level)
      scale      (n_genes,)   = sd(orig nonzero) / sd(surviving imputed)
      offset     (n_genes,)   = mean(orig) - mean(surviving)*scale
      gene_names (n_genes,)

    Validated against the reference KlugerLab/ALRA R package: with a shared
    rank-k reconstruction the output is identical to machine precision, and the
    full pipeline agrees with R ALRA better than R ALRA agrees with itself
    across runs (randomized-SVD stochasticity).

    The threshold + affine rescale + negative-clamp + zero-preserve match the
    reference KlugerLab/ALRA alra.R exactly (validated by correlation). Rank k is
    chosen from the spectrum (``_choose_alra_k``), not hard-coded.
    """
    from sklearn.utils.extmath import randomized_svd

    # ALRA runs on the library-normalised log matrix, NOT raw counts and NOT
    # mean-centred (it factorises A directly, like the reference implementation).
    if "lognorm" not in adata.layers:
        _ensure_lognorm(adata)
    A = adata.layers["lognorm"]
    A = sp.csc_matrix(A) if not sp.issparse(A) else A.tocsc()
    n_cells, n_genes = A.shape

    K_use = int(min(K, n_cells - 1, n_genes - 1))
    if K_use < 3:
        print(f"  [alra] dataset too small for SVD (K={K_use}); skipped")
        return {"alra": "skipped_too_small"}

    # n_iter=10 matches the reference ALRA (alra.R uses q=10 power iterations),
    # so the top-k reconstruction converges to the same subspace as the package.
    U, s, Vt = randomized_svd(A, n_components=K_use, n_iter=10, random_state=seed)
    k = min(_choose_alra_k(s, noise_start, z_thresh), K_use - 1)
    print(f"  [alra] chose rank k={k} (of {K_use} computed singular values)")

    U_scaled = (U[:, :k] * s[:k]).astype(np.float32)     # (n_cells, k)
    Vt_k = Vt[:k, :].astype(np.float32)                  # (k, n_genes)

    # Per-gene canonical-ALRA rescale params (matches KlugerLab/ALRA alra.R):
    # surviving entries are mapped x -> scale*x + offset, where
    #   scale  = sd(orig nonzero) / sd(surviving imputed)        [sigma_2/sigma_1]
    #   offset = mean(orig nonzero) - mean(surviving)*scale      [toadd]
    # using nonzero means/sds (ddof=1, matching R's sd). The live reconstruction
    # then clamps negatives to 0 and zero-preserves (data.py).
    t_thresh = np.zeros(n_genes, dtype=np.float32)
    scale = np.ones(n_genes, dtype=np.float32)
    offset = np.zeros(n_genes, dtype=np.float32)
    indptr, data = A.indptr, A.data
    for j0 in range(0, n_genes, gene_chunk):
        j1 = min(j0 + gene_chunk, n_genes)
        recon = U_scaled @ Vt_k[:, j0:j1]                # (n_cells, chunk) dense
        # Canonical ALRA threshold: |0.001 quantile| per gene (robust near-min;
        # using the bare minimum over-zeros genes with one extreme-negative cell).
        thr = np.abs(np.quantile(recon, 0.001, axis=0))
        for c, j in enumerate(range(j0, j1)):
            col = recon[:, c]
            surviving = col[col > thr[c]]                # R zeroes entries <= thr
            orig = data[indptr[j]:indptr[j + 1]]         # nonzero lognorm values
            t_thresh[j] = thr[c]
            if surviving.size > 1 and orig.size > 1:
                sd_imp = float(surviving.std(ddof=1))
                sd_orig = float(orig.std(ddof=1))
                if sd_imp > 0:
                    sc = sd_orig / sd_imp
                    scale[j] = sc
                    offset[j] = float(orig.mean()) - float(surviving.mean()) * sc

    gene_names = np.asarray(adata.var_names.tolist(), dtype=object)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(out_path, U_scaled=U_scaled, Vt=Vt_k,
             t_thresh=t_thresh, scale=scale, offset=offset, gene_names=gene_names)
    print(f"  [alra] wrote {out_path}  (k={k}, "
          f"{n_cells:,} cells x {n_genes:,} genes)")
    return {"alra": str(out_path), "alra_rank": int(k)}


# ---------------------------------------------------------------------------
# Top-level orchestrator
# ---------------------------------------------------------------------------
def _write_h5ad_atomic(adata: ad.AnnData, dest: Path) -> None:
    """Write to a temp sibling then os.replace so a crash mid-write can never
    leave `dest` half-written."""
    tmp_path = dest.with_name(dest.name + ".tmp")
    try:
        adata.write_h5ad(tmp_path)
        os.replace(tmp_path, dest)
    except BaseException:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def precompute_dataset(h5ad_path: Path | str, *,
                        cfg=None, out_root: Path | str | None = None,
                        skip_programs: bool = False,
                        skip_tree: bool = False,
                        skip_alra: bool = False,
                        skip_scdrs: bool = True,
                        filter_params=None,
                        paga_root=None,
                        k_max: int = 5,
                        ) -> dict:
    """Run every precompute step for a single dataset.

    The user's raw ``h5ad_path`` is treated as read-only: the augmented,
    QC-filtered matrix is written to ``out_root/processed.h5ad`` so the result
    always regenerates deterministically from (raw + cfg). ``cfg.h5ad_path`` is
    repointed at the processed file.

    Parameters
    ----------
    h5ad_path : Path | str
        The RAW .h5ad to process (never mutated).
    cfg : DatasetConfig, optional
        If provided, drives grouping choice, filter_params, paga_root, scdrs.
        Otherwise we auto-detect via infer_config and apply no filtering.
    out_root : Path | str, optional
        Root for precomputes. Defaults to ~/.exploreseq/precompute/<h5ad_stem>.
    skip_programs, skip_tree, skip_alra : bool
        Toggle the heavy steps off for quick smoke tests.
    skip_scdrs : bool
        scDRS is opt-in; only runs when False AND cfg.scdrs.enabled.
    filter_params : FilterParams, optional
        QC/doublet filtering. Falls back to cfg.filter_params, else no filtering.
    paga_root : PagaRootParams, optional
        PAGA embedding root choice. Falls back to cfg.paga_root, else unsupervised.
    k_max : int
        Max PCs per gene-programs bundle (default 5).

    Returns a dict summarising what was written.
    """
    from .config.schema import FilterParams
    h5ad_path = Path(h5ad_path).expanduser().resolve()
    if not h5ad_path.exists():
        raise FileNotFoundError(h5ad_path)
    if out_root is None:
        out_root = Path.home() / ".exploreseq" / "precompute" / h5ad_path.stem
    out_root = Path(out_root).expanduser().resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    processed_path = out_root / "processed.h5ad"

    # Resolve filtering / root from explicit args, else cfg, else no-op defaults.
    fp = (filter_params if filter_params is not None
          else (cfg.filter_params if cfg is not None else FilterParams(enabled=False)))
    pr = (paga_root if paga_root is not None
          else (cfg.paga_root if cfg is not None else None))

    print(f"[precompute] dataset:  {h5ad_path}")
    print(f"[precompute] out_root: {out_root}")

    t0 = time.time()
    raw_sha = _sha256(h5ad_path)
    adata = ad.read_h5ad(h5ad_path)
    print(f"[precompute] loaded: {adata.shape[0]:,} cells x "
          f"{adata.shape[1]:,} genes  ({time.time() - t0:.1f}s)")

    # 0. QC filtering (cells + genes + scrublet) BEFORE anything downstream, so
    #    PCA/clustering/embeddings see only the cells that survive. Runs while
    #    .X is still raw counts. Provenance recorded for reproducibility.
    fp.raw_h5ad_sha256 = raw_sha
    if fp.enabled:
        print("\n[precompute] === QC filtering ===")
    adata, filt_report = _apply_filters(adata, fp)
    fp.n_cells_before = filt_report["n_cells_before"]
    fp.n_cells_after = filt_report["n_cells_after"]
    fp.n_doublets_removed = filt_report["n_doublets_removed"]
    if fp.enabled:
        print(f"  [filter] cells {fp.n_cells_before:,} → {fp.n_cells_after:,} "
              f"({fp.n_doublets_removed:,} doublets removed)")

    # 1. Counts-matrix → webapp-ready: QC, lognorm, HVG, PCA, neighbors,
    #    Leiden, UMAP 2D + 3D (PAGA-init root from pr).
    print("\n[precompute] === pipeline basics ===")
    steps = _ensure_pipeline_basics(adata, paga_root=pr)
    for s in steps:
        print(f"  [prep] computed {s}")
    # Persist the augmented matrix to processed.h5ad (NOT the raw source) so the
    # launcher's data loader sees the new obs/obsm/var/layers and the raw stays
    # pristine for reproducibility.
    print(f"\n[precompute] writing processed .h5ad → {processed_path}")
    _write_h5ad_atomic(adata, processed_path)

    # 2. Determine which groupings to process.
    if cfg is not None and cfg.cluster_groupings:
        groupings = [(g.key, g.obs_column) for g in cfg.cluster_groupings
                      if g.obs_column in adata.obs.columns]
    else:
        # Best-effort fallback: just whatever looks like a cluster column.
        from .config.infer import infer_config
        c = infer_config(adata, h5ad_path, name=h5ad_path.stem)
        groupings = [(g.key, g.obs_column) for g in c.cluster_groupings
                      if g.obs_column in adata.obs.columns]
    print(f"[precompute] groupings: {[g[0] for g in groupings]}")

    summary: dict = {
        "h5ad": str(h5ad_path),                 # raw source (read-only)
        "processed_h5ad": str(processed_path),  # augmented/filtered, what the app serves
        "out_root": str(out_root),
        "n_cells": int(adata.shape[0]),
        "n_genes": int(adata.shape[1]),
        "filter": fp.model_dump(mode="json"),
        "paga_root": pr.model_dump(mode="json") if pr is not None else None,
        "fingerprint": _fingerprint(raw_sha, fp, pr, [g[1] for g in groupings]),
        "groupings": {},
    }

    # Groupings whose obs_column is also a donor/sample column are technical
    # (library_label, barcoded_cell_sample_label, donor) — they get a tree
    # because trees are cheap and answering "do my donors cluster apart?"
    # is genuinely useful, but they SKIP gene programs because Pearson
    # residual PCA on cells grouped by sample ID gives biologically
    # meaningless components.
    _sample_cols = set()
    if cfg is not None:
        _sample_cols.update(cfg.sample_columns or [])
        _sample_cols.update(cfg.donor_columns or [])

    for grouping_key, obs_col in groupings:
        print(f"\n[precompute] === {grouping_key} ({obs_col}) ===")
        gsum = {"obs_col": obs_col}

        if not skip_tree:
            tree_dir = out_root / "cluster_tree" / grouping_key
            n_leaves = _precompute_tree(adata, obs_col, grouping_key, tree_dir)
            gsum["tree_leaves"] = n_leaves

        if not skip_programs:
            if obs_col in _sample_cols:
                print(f"  [programs] skipping — {obs_col} is a sample/donor "
                      f"column (technical grouping, not biological)")
                gsum["gene_programs_ok"] = "skipped_sample_grouping"
            else:
                prog_dir = out_root / "gene_programs" / grouping_key
                n_ok = _precompute_gene_programs(
                    adata, obs_col, grouping_key, prog_dir, k_max=k_max)
                gsum["gene_programs_ok"] = n_ok

        summary["groupings"][grouping_key] = gsum

    # 3. QC cache: per-cell totals + per-gene means (used by GSEA background).
    print("\n[precompute] qc_cache: per-cell totals + per-gene means")
    X = adata.X
    if sp.issparse(X):
        cell_totals = np.asarray(X.sum(axis=1)).ravel().astype(np.float32)
        gene_means = np.asarray(X.mean(axis=0)).ravel().astype(np.float32)
    else:
        cell_totals = np.asarray(X).sum(axis=1).astype(np.float32)
        gene_means = np.asarray(X).mean(axis=0).astype(np.float32)
    np.savez(out_root / "qc_cache.npz",
             cell_totals=cell_totals, gene_means=gene_means)
    summary["qc_cache"] = str(out_root / "qc_cache.npz")

    # 3b. ALRA denoising → alra_factors.npz NEXT TO THE PROCESSED H5AD (the live
    #     data loader reads it from the served h5ad's parent = out_root).
    if not skip_alra:
        print("\n[precompute] === ALRA denoising ===")
        try:
            summary.update(
                _precompute_alra(adata, processed_path.parent / "alra_factors.npz"))
        except Exception as e:
            print(f"  [alra] FAILED ({e}); continuing without ALRA")
            summary["alra"] = f"failed: {e}"

    # 3c. scDRS (opt-in; never blocks launch). Writes scdrs_{trait}_{zscore,
    #     norm_score} columns into adata.obs, then re-persists processed.h5ad so
    #     the live loader and infer_config (step 5) pick the new columns up.
    if not skip_scdrs and cfg is not None and getattr(cfg, "scdrs", None) \
            and cfg.scdrs.enabled and cfg.scdrs.traits:
        print("\n[precompute] === scDRS (opt-in) ===")
        try:
            from .scdrs.refdata import ensure_refdata
            from .scdrs.score import score_into_obs
            refdata = ensure_refdata(cfg.scdrs.refdata_dir)
            if cfg.scdrs.catalog_gs is None and refdata.get("catalog_gs"):
                cfg.scdrs.catalog_gs = refdata["catalog_gs"]
            written = score_into_obs(adata, cfg.scdrs.traits, cfg.scdrs,
                                     refdata, cfg.species, out_root / "scdrs")
            summary["scdrs_columns"] = written
            if written:
                print(f"  [scdrs] wrote {len(written)} columns; "
                      f"re-persisting {processed_path.name}")
                _write_h5ad_atomic(adata, processed_path)
        except Exception as e:
            print(f"  [scdrs] FAILED ({e}); continuing without scDRS")
            summary["scdrs"] = f"failed: {e}"

    # 4. Manifest.
    (out_root / "manifest.json").write_text(
        json.dumps(summary, indent=2, default=str))

    # 5. Refresh the cached DatasetConfig YAML so `exploreseq launch` /
    #    `panel serve … EXPLORESEQ_CONFIG=…` auto-discovers the new
    #    precompute output dirs. If no cfg was passed, generate one via
    #    infer_config; if cfg WAS passed, just rewrite its tree/precompute
    #    paths and re-dump.
    from .config.loader import dump_config
    cfg_path = Path.home() / ".exploreseq" / "configs" / f"{h5ad_path.stem}.yaml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    # When no cfg was passed, ALWAYS infer fresh from the data we just
    # processed. Reusing an existing cfg_path silently inherits a stale
    # grouping/coord/h5ad_path from a prior (possibly different) dataset that
    # happened to share this stem — e.g. processed-vs-raw pbmc3k (louvain vs
    # leiden). A user who wants to preserve hand-edits passes cfg= explicitly.
    if cfg is None:
        from .config.infer import infer_config
        cfg = infer_config(adata, h5ad_path, name=h5ad_path.stem)
    # Serve the processed (augmented + filtered) matrix; the raw stays pristine.
    cfg.h5ad_path = processed_path
    cfg.precompute_dir = out_root
    cfg.tree_artifact_dir = out_root / "cluster_tree"
    dump_config(cfg, cfg_path)
    summary["cached_config"] = str(cfg_path)
    print(f"[precompute] cached config: {cfg_path}")
    print(f"[precompute] DONE — wrote {out_root / 'manifest.json'}")
    print(f"[precompute] total time: {time.time() - t0:.1f}s")
    return summary


def _cli_main(argv: list[str] | None = None) -> int:
    """`python -m exploreseq.precompute <h5ad>` entry; also wired into cli.py."""
    import argparse
    p = argparse.ArgumentParser(prog="exploreseq.precompute")
    p.add_argument("h5ad", type=Path)
    p.add_argument("--out", type=Path, default=None,
                   help="Output root (default: ~/.exploreseq/precompute/<stem>)")
    p.add_argument("--skip-programs", action="store_true")
    p.add_argument("--skip-tree", action="store_true")
    p.add_argument("--skip-alra", action="store_true")
    p.add_argument("--filter", action="store_true",
                   help="Apply default QC + scrublet filtering (off by default "
                        "on the bare CLI; the config page enables it via cfg)")
    p.add_argument("--scdrs", action="store_true",
                   help="Run scDRS scoring (requires cfg.scdrs.enabled + traits)")
    p.add_argument("--k-max", type=int, default=5)
    p.add_argument("--config", type=Path, default=None,
                   help="Optional DatasetConfig YAML to drive grouping choice")
    args = p.parse_args(argv)

    cfg = None
    if args.config:
        from .config.loader import load_config
        cfg = load_config(args.config)
    filter_params = None
    if args.filter:
        from .config.schema import FilterParams
        filter_params = FilterParams(enabled=True)
    precompute_dataset(args.h5ad, cfg=cfg, out_root=args.out,
                        skip_programs=args.skip_programs,
                        skip_tree=args.skip_tree, skip_alra=args.skip_alra,
                        skip_scdrs=not args.scdrs,
                        filter_params=filter_params, k_max=args.k_max)
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli_main())
