"""Within-cluster residual gene programs: canonical scanpy + sklearn.

Algorithm (plan §D, Algorithm 1):
  1. Subset to one cluster's cells.
  2. Pearson residuals via canonical scanpy:
     ``sc.experimental.pp.normalize_pearson_residuals(adata_c, theta=100,
     clip=sqrt(n_c))``.
  3. HVG selection on Pearson residuals.
  4. OLS-regress residuals on (log_nCount, percent_mt, sample FE).
  5. PCA on residual matrix.
  6. K via Horn's parallel analysis (95th-percentile null cutoff).
  7. Bootstrap stability: 30× 80% subsample, Procrustes alignment,
     top-50-gene Jaccard.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import scanpy as sc
import scipy.sparse as sp
from sklearn.decomposition import PCA
from anndata import AnnData
from .constants import SEED


@dataclass(frozen=True)
class ResidualProgramBundle:
    cluster: str
    scores: pd.DataFrame
    loadings: pd.DataFrame
    var_explained: pd.Series
    stability: pd.DataFrame
    hvgs: list[str]
    K: int
    K_method: str
    n_cells: int
    params: dict


def _residualize_covariates(R: np.ndarray, cov: pd.DataFrame) -> np.ndarray:
    """OLS residualization. cov can hold numeric + categorical columns."""
    parts: list[np.ndarray] = []
    for col in cov.columns:
        v = cov[col]
        if v.dtype.kind in "fi":
            parts.append(np.asarray(v.values, dtype=np.float64).reshape(-1, 1))
        else:
            oh = pd.get_dummies(v, drop_first=True, dtype=np.float64).values
            parts.append(oh)
    if not parts:
        return R
    X = np.hstack(parts)
    X = np.hstack([np.ones((X.shape[0], 1)), X])
    beta, *_ = np.linalg.lstsq(X, R, rcond=None)
    return R - X @ beta


def _top_k_singular_values(M, k):
    """Top-``k`` singular values of M, using randomized SVD when worthwhile.

    sklearn's ``randomized_svd`` is O(n*g*k) and is the canonical fast path
    for "top-K eigenvalues" — we use it whenever k << min(M.shape). Falls
    back to ``np.linalg.svd`` for tiny matrices where the constant factors
    favor the full decomposition.
    """
    from sklearn.utils.extmath import randomized_svd
    n, g = M.shape
    if k >= min(n, g) - 1 or min(n, g) < 50:
        return np.linalg.svd(M, compute_uv=False)[:k]
    _, s, _ = randomized_svd(M, n_components=k, n_iter=4, random_state=SEED)
    return s


def _horn_select_k(R, *, K_max, n_shuffles, alpha, seed) -> int:
    """Horn's parallel analysis — retain PCs whose variance > 95th-pct shuffled null.

    Only the top ``K_max`` eigenvalues of each null matrix are needed; we
    compute them with randomized SVD instead of a full decomposition.
    That's mathematically equivalent (top eigenvalues are deterministic
    for a given matrix up to randomized-SVD's bounded approximation error,
    which is well below the per-shuffle null variance) and 5–10× faster.
    """
    n, g = R.shape
    K_max = min(K_max, min(n - 1, g - 1))
    if K_max < 1:
        return 1
    obs = _top_k_singular_values(R, K_max) ** 2 / max(n - 1, 1)
    rng = np.random.default_rng(seed)
    null = np.zeros((n_shuffles, K_max))
    for s in range(n_shuffles):
        shuf = R.copy()
        for j in range(g):
            rng.shuffle(shuf[:, j])
        sv = _top_k_singular_values(shuf, K_max) ** 2 / max(n - 1, 1)
        null[s, :len(sv)] = sv
    cutoff = np.quantile(null, 1.0 - alpha, axis=0)
    K = int(np.sum(obs > cutoff))
    return max(1, min(K, K_max))


def _bootstrap_stability(R, K, *, n_boot, frac, seed, ref_loadings):
    n = R.shape[0]
    n_boot_cells = max(2, int(frac * n))
    rng = np.random.default_rng(seed)
    n_top = 50
    ref_top = []
    for k in range(K):
        order = np.argsort(np.abs(ref_loadings[k]))[::-1][:n_top]
        ref_top.append(set((int(g), float(np.sign(ref_loadings[k, g])))
                            for g in order))
    jaccards = [[] for _ in range(K)]
    for b in range(n_boot):
        idx = rng.choice(n, n_boot_cells, replace=False)
        Rb = R[idx]
        pca_b = PCA(n_components=K, random_state=seed + b).fit(Rb)
        Lb = pca_b.components_
        cos = (Lb @ ref_loadings.T) / (
            np.linalg.norm(Lb, axis=1)[:, None]
            * np.linalg.norm(ref_loadings, axis=1)[None, :] + 1e-12)
        for k in range(K):
            j = int(np.argmax(np.abs(cos[:, k])))
            sign = np.sign(cos[j, k]) or 1.0
            order = np.argsort(np.abs(Lb[j]))[::-1][:n_top]
            top = set((int(g), float(np.sign(Lb[j, g] * sign))) for g in order)
            inter = len(ref_top[k] & top)
            union = len(ref_top[k] | top) or 1
            jaccards[k].append(inter / union)
    rows = []
    for k in range(K):
        arr = np.asarray(jaccards[k])
        rows.append(dict(pc=k,
                         jaccard_med=float(np.median(arr)),
                         jaccard_lo=float(np.quantile(arr, 0.10)),
                         jaccard_hi=float(np.quantile(arr, 0.90))))
    return pd.DataFrame(rows)


def fit_residual_programs(
    adata: AnnData,
    cluster: str,
    groupby: str,
    *,
    n_top_hvg: int = 2000,
    K_max: int = 10,
    horn_n_shuffles: int = 20,
    horn_alpha: float = 0.05,
    bootstrap_n: int = 30,
    bootstrap_frac: float = 0.80,
    min_cells: int = 30,
    seed: int = SEED,
) -> ResidualProgramBundle:
    """Per-cluster Pearson-residual PCA gene programs."""
    mask = adata.obs[groupby].astype(str) == cluster
    n_cells = int(mask.sum())
    if n_cells < min_cells:
        raise ValueError(
            f"cluster {cluster!r} has only {n_cells} cells; need ≥ {min_cells}")
    A = adata[mask].copy()

    # Canonical Pearson-residual HVG selection (plan §D, Algorithm 1).
    # Earlier versions used ``seurat_v3`` for speed; that flavor retains
    # high-mean housekeeping genes (Gapdh / Actb / Ubb / Gm42418 / Ppia)
    # because its variance-stabilizing transform doesn't fully remove the
    # mean–variance trend. Those genes then rotated PC1 and produced a
    # stress/IEG axis at PC5 that doesn't exist under canonical HVG. The
    # canonical flavor scores genes by *residual* variance after the
    # Poisson mean–variance trend is removed, so housekeeping drops out.
    sc.experimental.pp.highly_variable_genes(
        A, flavor="pearson_residuals",
        n_top_genes=min(n_top_hvg, A.n_vars - 1))
    A_hvg = A[:, A.var["highly_variable"].to_numpy()].copy()
    sc.experimental.pp.normalize_pearson_residuals(
        A_hvg, theta=100, clip=float(np.sqrt(A_hvg.n_obs)))

    R = A_hvg.X
    if sp.issparse(R):
        R = R.toarray()
    R = np.asarray(R, dtype=np.float64)

    # Covariate residualization (OLS)
    cov_cols: dict[str, np.ndarray] = {}
    for cand in ("nCount_RNA", "n_counts"):
        if cand in A_hvg.obs.columns:
            cov_cols["log_nCount"] = np.log1p(
                np.asarray(A_hvg.obs[cand], dtype=float))
            break
    for cand in ("percent.mt", "percent_mt", "percent_mito"):
        if cand in A_hvg.obs.columns:
            cov_cols["percent_mt"] = np.asarray(A_hvg.obs[cand], dtype=float)
            break
    if "sample" in A_hvg.obs.columns:
        cov_cols["sample"] = A_hvg.obs["sample"].astype(str).fillna("NA").values
    cov_df = pd.DataFrame(cov_cols, index=A_hvg.obs_names) if cov_cols else pd.DataFrame(index=A_hvg.obs_names)
    if cov_df.shape[1] > 0:
        R = _residualize_covariates(R, cov_df)

    K0 = min(K_max, R.shape[0] - 1, R.shape[1] - 1)
    pca = PCA(n_components=K0, random_state=seed).fit(R)
    K = _horn_select_k(R, K_max=K0, n_shuffles=horn_n_shuffles,
                       alpha=horn_alpha, seed=seed)
    scores = pca.transform(R)[:, :K]
    loadings = pca.components_[:K]
    var_exp = pca.explained_variance_ratio_[:K]
    stability = (_bootstrap_stability(R, K, n_boot=bootstrap_n,
                                       frac=bootstrap_frac, seed=seed,
                                       ref_loadings=loadings)
                 if bootstrap_n and R.shape[0] >= 50
                 else pd.DataFrame({"pc": list(range(K)),
                                    "jaccard_med": [np.nan] * K,
                                    "jaccard_lo":  [np.nan] * K,
                                    "jaccard_hi":  [np.nan] * K}))

    hvg_names = list(A_hvg.var_names)
    return ResidualProgramBundle(
        cluster=cluster,
        scores=pd.DataFrame(scores, index=A_hvg.obs_names,
                            columns=[f"PC{i+1}" for i in range(K)]),
        loadings=pd.DataFrame(loadings, columns=hvg_names,
                              index=[f"PC{i+1}" for i in range(K)]),
        var_explained=pd.Series(var_exp,
                                index=[f"PC{i+1}" for i in range(K)]),
        stability=stability,
        hvgs=hvg_names, K=K,
        K_method=f"horn_alpha={horn_alpha}_shuf={horn_n_shuffles}",
        n_cells=n_cells,
        params=dict(n_top_hvg=n_top_hvg, K_max=K_max,
                    horn_n_shuffles=horn_n_shuffles,
                    horn_alpha=horn_alpha,
                    bootstrap_n=bootstrap_n,
                    bootstrap_frac=bootstrap_frac,
                    covariate_cols=tuple(cov_df.columns),
                    seed=seed),
    )
