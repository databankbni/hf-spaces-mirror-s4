"""Data loading: h5ad cache, gene expression extraction, marker genes."""

import json
from functools import lru_cache

import numpy as np
import pandas as pd
import scipy.sparse
import panel as pn
from pathlib import Path

from .constants import SUBTYPE_COLORS, FAMILY_COLORS, SAMPLE_COLORS, NBH_COLORS

# Neighborhoods excluded from MoE predictions: non-mDA cell types + dissection-stress artifacts.
# nonmDA_GABA / nonmDA_Glut / nonmDA_mODC: non-dopaminergic contaminants
# HyDA: hypothalamic DA neurons (different developmental origin from midbrain DA)
# ML_NH1 / ML_NH2: 47 cells total; top DE genes are Atf3+Sprr1a (dissociation stress markers)
#   and mixed subtype composition → likely Medial Lemniscus contamination / damaged cells
NON_CANONICAL_NBH = frozenset({
    "nonmDA_GABA", "nonmDA_Glut", "nonmDA_mODC",
    "HyDA",
    "ML_NH1", "ML_NH2",
})


def create_data_loader(data_path, meta_path, markers_dir, cfg=None):
    """Factory that returns loader functions bound to the given paths.

    When ``cfg`` (a DatasetConfig) is provided, ``cfg.h5ad_path`` overrides
    ``data_path``, ``cfg.cluster_groupings[0]`` is used as a cluster-column
    fallback for generic datasets, and ``cfg.palette_overrides`` is applied
    to the cluster colour map. When ``cfg`` is None the function behaves
    exactly as before (DopaBase / HF-identical path).
    """
    if cfg is not None and cfg.h5ad_path:
        data_path = cfg.h5ad_path

    @pn.cache
    def load_data():
        import anndata

        adata = anndata.read_h5ad(str(data_path))
        gene_names = list(adata.var_names)
        obs = adata.obs.copy()

        _gaertner_st_col = ("elife_cluster_name" if "elife_cluster_name" in obs.columns
                            else "predicted_cluster_name")

        def _first_existing(columns):
            for col in columns or []:
                if col in obs.columns:
                    return col
            return None

        if cfg is not None:
            _filter_subtype_col = (
                cfg.cluster_groupings[0].obs_column if cfg.cluster_groupings else None)
            _filter_sample_col = _first_existing(cfg.sample_columns)
            _filter_group_col = _first_existing(cfg.status_columns)
        else:
            _filter_subtype_col = _gaertner_st_col
            _filter_sample_col = _first_existing(("sample", "orig.ident"))
            _filter_group_col = "group" if "group" in obs.columns else None

        def _value_masks(col):
            masks = {}
            if not col or col not in obs.columns:
                return masks
            vals = obs[col].astype(str).to_numpy()
            for value in pd.unique(vals):
                masks[str(value)] = (vals == str(value))
            return masks

        subtype_masks = _value_masks(_filter_subtype_col)
        sample_masks = _value_masks(_filter_sample_col)
        group_masks = _value_masks(_filter_group_col)

        family_col = "pred_family" if "pred_family" in obs.columns else "true_family"

        # Pre-compute non-canonical cell mask
        if "predicted_NBH" in obs.columns:
            noncanonical_mask = np.isin(obs["predicted_NBH"].values, list(NON_CANONICAL_NBH))
        else:
            noncanonical_mask = np.zeros(len(obs), dtype=bool)

        # -----------------------------------------------------------------------
        # Pre-compute plain label arrays for categorical color modes.
        # -----------------------------------------------------------------------
        _nbh_v = np.asarray(
            obs["predicted_NBH"].values if "predicted_NBH" in obs.columns
            else np.full(len(obs), "?"), dtype=object)

        _fam_v = np.asarray(
            obs[family_col].values if family_col in obs.columns
            else np.full(len(obs), "?"), dtype=object)

        _samp_col = "sample" if "sample" in obs.columns else "orig.ident"
        _samp_v = np.asarray(
            obs[_samp_col].values if _samp_col in obs.columns
            else np.full(len(obs), "?"), dtype=object)

        _old_col = ("elife_cluster_name" if "elife_cluster_name" in obs.columns
                    else "predicted_cluster_name")
        _old_v = np.asarray(
            obs[_old_col].values if _old_col in obs.columns
            else np.full(len(obs), "?"), dtype=object)
        _old_cats = {str(v): SUBTYPE_COLORS.get(str(v), "#888888") for v in np.unique(_old_v)}

        # -----------------------------------------------------------------------
        # Cluster numbers — prefer km29 (29 k-means clusters from original
        # consensus Seurat object) over predicted_clusters (22 Gaertner eLife
        # clusters) or leiden_cluster.
        # -----------------------------------------------------------------------
        _cluster_col = ("km29" if "km29" in obs.columns
                        else "predicted_clusters" if "predicted_clusters" in obs.columns
                        else "leiden_cluster" if "leiden_cluster" in obs.columns
                        else None)
        # Generic-wrapper fallback: pick up cfg's first cluster grouping
        # when DopaBase canonical columns are absent.
        if _cluster_col is None and cfg is not None and cfg.cluster_groupings:
            _candidate = cfg.cluster_groupings[0].obs_column
            if _candidate in obs.columns:
                _cluster_col = _candidate
        if _cluster_col is not None:
            _cluster_v = np.asarray(obs[_cluster_col].values, dtype=object)
            _cluster_ids = sorted(set(str(c) for c in np.unique(_cluster_v)),
                                  key=lambda x: int(x) if x.isdigit() else x)
            # Generate distinct colors using a qualitative palette
            _palette = [
                "#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
                "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990",
                "#dcbeff", "#9A6324", "#fffac8", "#800000", "#aaffc3",
                "#808000", "#ffd8b1", "#000075", "#a9a9a9", "#e6beff",
                "#1abc9c", "#e74c3c", "#2ecc71", "#3498db", "#9b59b6",
                "#f39c12", "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728",
            ]
            _cluster_cats = {cid: _palette[i % len(_palette)] for i, cid in enumerate(_cluster_ids)}
            # cfg.palette_overrides: prefer user-curated colours over the
            # auto-assigned qualitative palette when keys match.
            if cfg is not None and cfg.palette_overrides:
                _palette_keys = [_cluster_col]
                for _g in cfg.cluster_groupings:
                    if _g.obs_column == _cluster_col and _g.palette_key:
                        _palette_keys.insert(0, _g.palette_key)
                for _pk in _palette_keys:
                    if _pk in cfg.palette_overrides:
                        for _lbl, _hex in cfg.palette_overrides[_pk].items():
                            if str(_lbl) in _cluster_cats:
                                _cluster_cats[str(_lbl)] = _hex
                        break
            _cluster_v_str = np.asarray([str(c) for c in _cluster_v], dtype=object)
        else:
            _cluster_v_str = np.full(len(obs), "?", dtype=object)
            _cluster_cats = {}

        # Consensus (km29) display names: the SAME human-readable labels the
        # Cluster Dendrogram tab shows (e.g. "Sox6:March3 (K-1)", "Doublet
        # (K-25)"), read from the kmeans leaf_definitions.json. Keyed by the raw
        # km29 id so every display site maps id -> name while the id stays the
        # data/toggle key. Empty dict if the bundle is absent (graceful).
        _cluster_display = {}
        try:
            import os as _os
            _tree_dir = Path(_os.environ.get("EXPLORESEQ_TREE_DIR")
                             or str(Path(__file__).resolve().parents[1]
                                    / "data" / "slim" / "cluster_tree"))
            _ldf = _tree_dir / "kmeans" / "leaf_definitions.json"
            if _ldf.exists():
                _defs = json.loads(_ldf.read_text())
                _cluster_display = {str(cid): (info.get("display") or str(cid))
                                    for cid, info in _defs.items()}
        except Exception:
            _cluster_display = {}

        # -----------------------------------------------------------------
        # Deep palette unification: for EVERY cfg.cluster_grouping (not
        # just the first), build a stable {label: hex} map using the SAME
        # qualitative palette + digit-aware sort + cfg.palette_overrides.
        # Stored as data["palette_by_col"][obs_column] so any tab can
        # look up the right palette for whatever grouping the user picks.
        # -----------------------------------------------------------------
        _palette = [
            "#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4",
            "#42d4f4", "#f032e6", "#bfef45", "#fabed4", "#469990",
            "#dcbeff", "#9A6324", "#fffac8", "#800000", "#aaffc3",
            "#808000", "#ffd8b1", "#000075", "#a9a9a9", "#e6beff",
            "#1abc9c", "#e74c3c", "#2ecc71", "#3498db", "#9b59b6",
            "#f39c12", "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728",
        ]
        _palette_by_col: dict[str, dict[str, str]] = {}
        if cfg is not None and cfg.cluster_groupings:
            for _g in cfg.cluster_groupings:
                _col = _g.obs_column
                if _col not in obs.columns:
                    continue
                _ids = sorted(
                    set(str(c) for c in obs[_col].dropna().unique()),
                    key=lambda x: (int(x) if x.isdigit() else float("inf"), x),
                )
                _pmap = {cid: _palette[i % len(_palette)]
                         for i, cid in enumerate(_ids)}
                if cfg.palette_overrides:
                    _keys = [_col]
                    if _g.palette_key:
                        _keys.insert(0, _g.palette_key)
                    for _pk in _keys:
                        if _pk in cfg.palette_overrides:
                            for _lbl, _hex in cfg.palette_overrides[_pk].items():
                                if str(_lbl) in _pmap:
                                    _pmap[str(_lbl)] = _hex
                            break
                _palette_by_col[_col] = _pmap

        # -------------------------------------------------------------------
        # Pre-compute integer indices for hover customdata (compact encoding).
        # Instead of sending 58K × 3 strings (~2.7 MB JSON) per render,
        # we send int16 indices (~0.35 MB base64) and decode in JavaScript.
        # -------------------------------------------------------------------
        _yaghmaeian_str = np.asarray(_nbh_v, dtype=str)
        _gaertner_str = np.asarray(_old_v, dtype=str)
        _leiden_str = np.asarray(_cluster_v_str, dtype=str)

        _yaghmaeian_labels = sorted(np.unique(_yaghmaeian_str).tolist())
        _gaertner_labels = sorted(np.unique(_gaertner_str).tolist())
        _leiden_labels = sorted(np.unique(_leiden_str).tolist(),
                                key=lambda x: int(x) if x.isdigit() else x)

        _yaghmaeian_idx = np.searchsorted(_yaghmaeian_labels, _yaghmaeian_str).astype(np.int16)
        _gaertner_idx = np.searchsorted(_gaertner_labels, _gaertner_str).astype(np.int16)
        # Leiden labels are sorted specially (numeric), so use a dict lookup
        _leiden_lut = {v: i for i, v in enumerate(_leiden_labels)}
        _leiden_idx = np.array([_leiden_lut.get(v, 0) for v in _leiden_str], dtype=np.int16)

        # -------------------------------------------------------------------
        # Pre-compute hex color arrays for categorical modes.
        # One-time vectorized lookup at load — avoids np.unique + dict lookup
        # on every callback (~5-10ms saved per plot update × 5 modes).
        # -------------------------------------------------------------------
        def _labels_to_hex(labels, color_map):
            unique_vals, inverse = np.unique(labels, return_inverse=True)
            unique_hex = np.array([color_map.get(str(v), '#888888') for v in unique_vals])
            return unique_hex[inverse]

        _nbh_hex = _labels_to_hex(_nbh_v, NBH_COLORS)
        _fam_hex = _labels_to_hex(_fam_v, FAMILY_COLORS)
        _old_hex = _labels_to_hex(_old_v, _old_cats)
        _samp_hex = _labels_to_hex(_samp_v, SAMPLE_COLORS)
        _cluster_hex = _labels_to_hex(_cluster_v_str, _cluster_cats) if _cluster_cats else np.full(len(obs), '#888888')

        # -------------------------------------------------------------------
        # Pre-extract numeric observation columns as float32 numpy arrays.
        # Avoids pandas .values[mask].astype(float) overhead on each callback.
        # -------------------------------------------------------------------
        # Compute Leiden cluster purity against different reference label sets.
        # Each cell gets the purity score of its Leiden cluster under that reference.
        _purity_arrays = {}
        if _cluster_col is not None:
            _purity_refs = {}
            if family_col in obs.columns:
                _purity_refs["Family"] = np.asarray(obs[family_col].values, dtype=str)
            if "predicted_NBH" in obs.columns:
                _purity_refs["Yaghmaeian"] = np.asarray(obs["predicted_NBH"].values, dtype=str)
            _gaertner_pur_col = ("elife_cluster_name" if "elife_cluster_name" in obs.columns
                                 else "predicted_cluster_name")
            if _gaertner_pur_col in obs.columns:
                _purity_refs["Gaertner"] = np.asarray(obs[_gaertner_pur_col].values, dtype=str)
            for ref_key, ref_labels in _purity_refs.items():
                k_total = len(np.unique(ref_labels))
                log2_k = np.log2(k_total) if k_total > 1 else 1.0
                pur = np.zeros(len(obs), dtype=np.float32)
                for cl in np.unique(_cluster_v_str):
                    cl_mask = (_cluster_v_str == cl)
                    refs = ref_labels[cl_mask]
                    if len(refs) > 0:
                        _, counts = np.unique(refs, return_counts=True)
                        p = counts / counts.sum()
                        entropy = -np.sum(p * np.log2(p + 1e-12))
                        pur[cl_mask] = 1.0 - (entropy / log2_k)
                _purity_arrays[ref_key] = pur

        # QC columns as float32
        _qc_arrays = {}
        for _qc_col in ["nCount_RNA", "nFeature_RNA", "n_counts", "n_genes",
                         "percent.mt", "percent_mito", "percent_mt",
                         "percent.ribo", "percent_ribo"]:
            if _qc_col in obs.columns:
                _qc_arrays[_qc_col] = np.asarray(obs[_qc_col].values, dtype=np.float32)

        # Round UMAP coords to 2 decimals to reduce Plotly JSON payload
        def _load_obsm(key, fallback_keys=()):
            for k in [key] + list(fallback_keys):
                if k in adata.obsm:
                    return np.round(np.asarray(adata.obsm[k], dtype=np.float32), 2)
            return None

        umap_3d = _load_obsm("X_umap_3d")
        umap_2d = _load_obsm("X_umap_2d", fallback_keys=("X_umap", "UMAP"))
        umap_3d_orig = _load_obsm("X_umap_3d_orig")
        umap_2d_orig = _load_obsm("X_umap_2d_orig")

        # Generic-wrapper fallback: when only a 2D UMAP exists (PBMC 3K and
        # most public datasets), synthesise a 3D embedding by padding z=0
        # so the 3D view doesn't crash. DopaBase has both so this no-ops.
        if umap_3d is None and umap_2d is not None:
            umap_3d = np.hstack([umap_2d,
                                 np.zeros((umap_2d.shape[0], 1), dtype=np.float32)])
        if umap_3d_orig is None:
            umap_3d_orig = umap_3d
        if umap_2d_orig is None:
            umap_2d_orig = umap_2d

        def _layer_matrix(layer_name):
            if layer_name and layer_name in adata.layers:
                return adata.layers[layer_name]
            return None

        counts_layer = getattr(cfg, "counts_layer", None) if cfg is not None else None
        lognorm_layer = getattr(cfg, "lognorm_layer", None) if cfg is not None else None
        X_counts = _layer_matrix(counts_layer)
        if X_counts is None:
            X_counts = adata.X

        if scipy.sparse.issparse(X_counts):
            X_csc = X_counts.tocsc()
        else:
            X_csc = X_counts

        X_lognorm = _layer_matrix(lognorm_layer)
        if X_lognorm is not None and scipy.sparse.issparse(X_lognorm):
            X_lognorm_csc = X_lognorm.tocsc()
        else:
            X_lognorm_csc = X_lognorm

        adata.raw = None  # Free .raw slot (unused, saves ~500MB)

        # Pre-compute per-gene mean expression for background-corrected gene set scoring.
        # Used to assign genes to expression bins (scanpy score_genes approach).
        gene_means = np.asarray(X_csc.mean(axis=0)).flatten().astype(np.float32)  # (n_genes,)

        # Pre-compute per-cell total UMI counts (canonical Seurat / scanpy
        # ``LogNormalize`` / ``normalize_total`` denominator). One ~58K-float
        # vector — negligible memory, computed once at load. Used by callbacks
        # to convert raw counts to canonical lognorm
        # ``log1p(count / total * 1e4)`` for both gene-expression plotting AND
        # the live DE → GSEA path, so the two are guaranteed to be on the
        # same normalization (the v3 plan and current scanpy/Seurat best
        # practice both require this).
        cell_totals = np.asarray(X_csc.sum(axis=1)).flatten().astype(np.float32)
        cell_totals[cell_totals == 0] = 1.0  # avoid div0 for empty cells

        # -----------------------------------------------------------------------
        # Load pre-computed ALRA SVD factors (if available).
        # Generated offline by scripts/compute_alra_consensus.R.
        # ~10-15 MB .npz file; per-gene reconstruction < 1ms.
        # -----------------------------------------------------------------------
        alra_path = Path(str(data_path)).parent / "alra_factors.npz"
        _has_alra = False
        if alra_path.exists():
            try:
                _alra = np.load(str(alra_path), allow_pickle=True)
                _alra_U      = _alra["U_scaled"]   # (n_cells, k) float32
                _alra_Vt     = _alra["Vt"]         # (k, n_genes) float32
                _alra_thresh = _alra["t_thresh"]   # (n_genes,) float32
                _alra_scale  = _alra["scale"]      # (n_genes,) float32
                # offset: present in canonical-ALRA factors; older factor files
                # (scale-only) lack it → default to 0 so they still load.
                _alra_offset = (_alra["offset"] if "offset" in _alra.files
                                else np.zeros_like(_alra_scale))
                _alra_names    = [str(g) for g in _alra["gene_names"].tolist()]
                _alra_gene_idx = {g.lower(): i for i, g in enumerate(_alra_names)}
                # Guard: factors must match THIS browser's cell count, else the
                # per-gene reconstruction (U @ Vt -> n_cells vector) mismatches the
                # obs vectors and crashes. A stale npz (different cell set) disables
                # ALRA gracefully instead of erroring at click time.
                if _alra_U.shape[0] != adata.n_obs:
                    print(f"[ALRA] factor cells {_alra_U.shape[0]} != browser cells "
                          f"{adata.n_obs}; disabling ALRA (regenerate alra_factors.npz).")
                    raise ValueError("ALRA factor/cell-count mismatch")
                _has_alra = True
            except Exception:
                pass  # ALRA disabled if npz can't load / mismatches
        if not _has_alra:
            _alra_U        = None
            _alra_Vt       = None
            _alra_thresh   = None
            _alra_scale    = None
            _alra_offset   = None
            _alra_gene_idx = {}
            _has_alra      = False

        # Spatial coords (Slide-seq / Visium / Stereo-seq) if present
        spatial_xy = _load_obsm("spatial")

        # -----------------------------------------------------------------------
        # Optional in-place dataset switch (human-DA only, NOT a canonical
        # exploreseq feature). Driven entirely by adata.uns["dataset_switch"]:
        # a per-dataset opt-in that wires a "Dataset" toggle to swap the shown
        # embedding + cell subset reactively. Each mode carries its own native
        # 2D/3D embedding ("emb" prefix) and the obs value to filter on.
        # -----------------------------------------------------------------------
        dataset_switch = None
        _ds_spec = adata.uns.get("dataset_switch")
        if _ds_spec is not None:
            import json
            if isinstance(_ds_spec, (str, bytes)):
                _ds_spec = json.loads(_ds_spec)
            _ds_col = _ds_spec.get("col", "study")
            _ds_modes = []
            for m in _ds_spec.get("modes", []):
                emb = m.get("emb")
                e2 = _load_obsm(f"{emb}_2d") if emb else umap_2d
                e3 = _load_obsm(f"{emb}_3d") if emb else umap_3d
                if e3 is None and e2 is not None:
                    e3 = np.hstack([e2, np.zeros((e2.shape[0], 1), dtype=np.float32)])
                embp = m.get("emb_paga")
                p2 = _load_obsm(f"{embp}_2d") if embp else None
                p3 = _load_obsm(f"{embp}_3d") if embp else None
                _ds_modes.append({"label": m["label"], "value": m.get("value"),
                                  "umap_2d": e2, "umap_3d": e3,
                                  "umap_2d_paga": p2, "umap_3d_paga": p3})
            dataset_switch = {"col": _ds_col, "masks": _value_masks(_ds_col),
                              "modes": _ds_modes}

        # Optional integration-method switch (scVI / RPCA / scCRAFT) for the
        # integrated view; each method carries a spectral + PAGA-init embedding.
        method_switch = None
        _ms_spec = adata.uns.get("method_switch")
        if _ms_spec is not None:
            import json as _json3
            if isinstance(_ms_spec, (str, bytes)):
                _ms_spec = _json3.loads(_ms_spec)
            _ms_methods = []
            for m in _ms_spec.get("methods", []):
                sp_, pg_ = m.get("spec"), m.get("paga")
                _ms_methods.append({
                    "label": m["label"],
                    "spec_2d": _load_obsm(f"{sp_}_2d"), "spec_3d": _load_obsm(f"{sp_}_3d"),
                    "paga_2d": _load_obsm(f"{pg_}_2d") if pg_ else None,
                    "paga_3d": _load_obsm(f"{pg_}_3d") if pg_ else None,
                })
            method_switch = {"default": _ms_spec.get("default"), "methods": _ms_methods}

        # Optional cfg-driven hover (label/obs-column pairs); integrated_only
        # fields (e.g. dataset/study) are dropped in single-dataset views.
        hover_fields = None
        _hf_spec = adata.uns.get("hover_fields")
        if _hf_spec is not None:
            import json as _json
            if isinstance(_hf_spec, (str, bytes)):
                _hf_spec = _json.loads(_hf_spec)
            hover_fields = []
            for hf in _hf_spec:
                _hc = hf.get("col")
                if _hc in obs.columns:
                    hover_fields.append((
                        hf.get("label", _hc),
                        obs[_hc].astype(str).to_numpy(),
                        bool(hf.get("integrated_only", False))))

        # Optional cfg-driven color-mode UI (dropdown of category modes, with a
        # ground-truth/HMoE source sub-toggle for the Subtype mode). Human-DA only.
        color_ui = None
        _cu_spec = adata.uns.get("color_ui")
        if _cu_spec is not None:
            import json as _json2
            color_ui = (_json2.loads(_cu_spec)
                        if isinstance(_cu_spec, (str, bytes)) else _cu_spec)

        return {
            "dataset_switch": dataset_switch,
            "method_switch": method_switch,
            "hover_fields": hover_fields,
            "color_ui": color_ui,
            "adata": adata,
            "X_counts": X_counts,
            "X_csc": X_csc,
            "X_lognorm_csc": X_lognorm_csc,
            "umap_3d": umap_3d,
            "umap_2d": umap_2d,
            "spatial": spatial_xy,
            "palette_by_col": _palette_by_col,
            "umap_3d_orig": umap_3d_orig if umap_3d_orig is not None else umap_3d,
            "umap_2d_orig": umap_2d_orig if umap_2d_orig is not None else umap_2d,
            "obs": obs,
            "gene_names": gene_names,
            "gene_names_lower": {g.lower(): i for i, g in enumerate(gene_names)},
            "gene_means": gene_means,
            "cell_totals": cell_totals,
            "n_cells": adata.shape[0],
            "n_genes": adata.shape[1],
            "subtype_masks": subtype_masks,
            "sample_masks": sample_masks,
            "group_masks": group_masks,
            "filter_columns": {
                "subtype": _filter_subtype_col,
                "sample": _filter_sample_col,
                "group": _filter_group_col,
            },
            "noncanonical_mask": noncanonical_mask,
            # Plain label arrays for categorical color modes
            "nbh_cv": _nbh_v,
            "family_cv": _fam_v,
            "sample_cv": _samp_v,
            "subtype_old_cv": _old_v,
            "subtype_old_cats": _old_cats,
            "cluster_cv": _cluster_v_str,
            "cluster_cats": _cluster_cats,
            "cluster_display": _cluster_display,
            # Pre-computed hex color arrays (one per cell, ready for Plotly)
            "nbh_hex": _nbh_hex,
            "family_hex": _fam_hex,
            "subtype_old_hex": _old_hex,
            "sample_hex": _samp_hex,
            "cluster_hex": _cluster_hex,
            # Integer hover indices (int16) + label lookup tables for JS decoding
            "hover_label_lists": [_yaghmaeian_labels, _gaertner_labels, _leiden_labels],
            "hover_idx_yaghmaeian": _yaghmaeian_idx,
            "hover_idx_gaertner": _gaertner_idx,
            "hover_idx_leiden": _leiden_idx,
            # Pre-extracted numeric arrays (float32)
            "purity_arrays": _purity_arrays,
            "qc_arrays": _qc_arrays,
            # ALRA factors: exact ALRA thresholding + rescaling stored per-gene.
            # Reconstruction: where(U_scaled@Vt[:,j] >= thresh[j], raw*scale[j], 0)
            "alra_U":        _alra_U,
            "alra_Vt":       _alra_Vt,
            "alra_thresh":   _alra_thresh,
            "alra_scale":    _alra_scale,
            "alra_offset":   _alra_offset,
            "alra_gene_idx": _alra_gene_idx,
            "has_alra":      _has_alra,
        }

    # LRU cache for gene expression vectors (avoids repeated sparse->dense)
    # X_csc is pre-computed in load_data() — no lazy conversion needed.
    @lru_cache(maxsize=128)
    def _get_gene_expr_cached(gene_lower):
        d = load_data()
        idx = d["gene_names_lower"].get(gene_lower)
        if idx is None:
            return None
        X = d["X_csc"]
        col = X[:, idx]
        if scipy.sparse.issparse(col):
            return np.asarray(col.todense()).flatten().astype(np.float32)
        return np.asarray(col).flatten().astype(np.float32)

    def get_gene_expression(gene_name):
        """Extract expression vector for a gene from the sparse matrix."""
        return _get_gene_expr_cached(gene_name.lower())

    def _lognorm_col(d, idx):
        """Original lognorm expression for gene `idx` (the values ALRA was fit
        on) — for the zero-preserve step. Uses the lognorm layer if present,
        else computes log1p(count/total*1e4) from raw counts."""
        X_ln = d.get("X_lognorm_csc")
        if X_ln is not None:
            col = X_ln[:, idx]
            arr = (np.asarray(col.todense()).ravel()
                   if scipy.sparse.issparse(col) else np.asarray(col).ravel())
            return arr.astype(np.float32)
        X, ct = d.get("X_csc"), d.get("cell_totals")
        if X is None or ct is None:
            return None
        col = X[:, idx]
        raw = (np.asarray(col.todense()).ravel()
               if scipy.sparse.issparse(col) else np.asarray(col).ravel())
        return np.log1p(raw.astype(np.float32) / ct * 1e4).astype(np.float32)

    # ALRA-imputed expression via pre-computed SVD factors. Canonical ALRA
    # (KlugerLab/ALRA): rank-k recon → per-gene |min| threshold → affine
    # rescale (scale·x + offset) → clamp negatives → zero-preserve (restore the
    # original lognorm value where ALRA zeroed an originally-detected cell).
    @lru_cache(maxsize=128)
    def _get_alra_expr_cached(gene_lower):
        d = load_data()
        if not d["has_alra"]:
            return None
        idx = d["alra_gene_idx"].get(gene_lower)
        if idx is None:
            return None
        raw    = d["alra_U"] @ d["alra_Vt"][:, idx]           # rank-k recon
        thresh = float(d["alra_thresh"][idx])
        scale  = float(d["alra_scale"][idx])
        offset = float(d["alra_offset"][idx]) if d["alra_offset"] is not None else 0.0
        col    = np.where(raw > thresh, raw * scale + offset, 0.0)
        np.clip(col, 0.0, None, out=col)                      # ALRA clamps < 0
        # Zero-preserve: cells originally expressing this gene that ALRA zeroed
        # are restored to their original lognorm value.
        orig = _lognorm_col(d, idx)
        if orig is not None:
            restore = (orig > 0) & (col == 0.0)
            col[restore] = orig[restore]
        return col.astype(np.float32)

    def get_alra_expression(gene_name):
        """Extract ALRA-imputed expression vector for a gene."""
        return _get_alra_expr_cached(gene_name.lower())

    def load_marker_node_options():
        """Build list of hierarchy nodes that have marker genes."""
        if not meta_path.exists():
            return {}
        with open(meta_path) as f:
            meta = json.load(f)
        options = {}
        for gate_id in meta.get("gate_nodes", []):
            parts = gate_id.split("|")
            display = " > ".join(parts[1:])
            options[display] = gate_id
        return options

    def load_marker_genes(gate_id):
        """Load marker genes for a given gate node."""
        dir_name = gate_id.replace("|", "__")
        marker_dir = markers_dir / dir_name
        if not marker_dir.exists():
            return pd.DataFrame(columns=["child", "rank", "gene"])

        rows = []
        for gf in sorted(marker_dir.glob("*_genes.json")):
            with open(gf) as f:
                gdata = json.load(f)
            child_name = gf.stem.replace("_genes", "")
            child_display = (
                child_name.split("__")[-1] if "__" in child_name else child_name
            )
            for i, gene in enumerate(gdata.get("genes", [])):
                rows.append({"child": child_display, "rank": i + 1, "gene": gene})
        return pd.DataFrame(rows)

    return load_data, get_gene_expression, get_alra_expression, load_marker_node_options, load_marker_genes
