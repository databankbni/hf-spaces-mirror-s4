"""Spatial gene-gene co-variation via Lee's L over the MERFISH sections.

Per-cell co-expression (Pearson r on snRNA) answers "do two genes fire in the
same cells?". Lee's L answers the *spatial* question — "do two genes occupy the
same tissue territory?" — by correlating each gene's spatially-smoothed
expression over a k-NN graph built within each coronal section (Lee 2001; the
statistic behind geneSCOPE, 2025).

Efficiency: Lee's L between a seed and EVERY gene is

    L(seed, h) = (W x_seed_c) . (W x_h_c) / (||x_seed_c|| ||x_h_c||)
               = x_seed_c^T M x_h_c / (...)      with  M = W^T W

so we precompute M (sparse, block-diagonal across slices) ONCE, then each query
is  v = M @ x_seed_c  followed by a single sparse mat-vec  X^T v  over all genes.
No dense gene x cell matrix is ever materialised.
"""
from __future__ import annotations

import numpy as np
from scipy import sparse
from sklearn.neighbors import NearestNeighbors
from .constants import SEED

# module-level caches (the MERFISH object is a process-wide singleton)
_W_CACHE: dict = {}
_UNI_CACHE: dict = {}
_MODULE_CACHE: dict = {}

_SPATIAL_OBSM = "spatial_aligned_um"   # rigid-aligned coords; KNN is invariant
                                       # to the later CCF transform used for DISPLAY


def _ensure_weights(merfish, k: int = 15):
    """Block-diagonal, row-standardised k-NN weight matrix W (neighbours stay
    within a section) and M = W^T W. Cached by k."""
    key = f"k{k}"
    if key in _W_CACHE:
        return _W_CACHE[key]
    coords = np.asarray(merfish.obsm[_SPATIAL_OBSM], dtype=np.float64)
    samples = merfish.obs["sample"].astype(str).to_numpy()
    n = coords.shape[0]
    rows, cols, vals = [], [], []
    for s in np.unique(samples):
        idx = np.where(samples == s)[0]
        if idx.size < k + 2:
            continue
        nn = NearestNeighbors(n_neighbors=k + 1).fit(coords[idx])
        _, nbr = nn.kneighbors(coords[idx])
        nbr = nbr[:, 1:]                       # drop self
        for a in range(idx.size):
            r = idx[a]
            for b in nbr[a]:
                rows.append(r); cols.append(idx[b]); vals.append(1.0 / k)
    W = sparse.csr_matrix((vals, (rows, cols)), shape=(n, n))
    M = (W.T @ W).tocsr()
    _W_CACHE[key] = (W, M)
    return W, M


def _ensure_universe(merfish, universe: str):
    """Centred-stat ingredients for a gene universe.

    universe='measured' -> the 482 real MERSCOPE panel genes (log1p of the
                           measured counts; the trustworthy spatial signal).
    universe='imputed'  -> all ~21k genes from .X (CCA-imputed lognorm; bigger
                           universe, but spatial pattern partly inherited from
                           the imputation).
    Returns dict with X (csr, cells x genes), gene names, lower-name index,
    column means mu, centred sum-of-squares ss, and a boolean measured mask.
    """
    if universe in _UNI_CACHE:
        return _UNI_CACHE[universe]
    meas_mask = merfish.var["measured_in_merfish"].to_numpy().astype(bool)
    if universe == "measured":
        sel = np.where(meas_mask)[0]
        names = np.asarray(merfish.var_names)[sel]
        is_meas = np.ones(sel.size, bool)
        layer = (merfish.layers.get("measured")
                 if hasattr(merfish, "layers") else None)
        if layer is not None:
            # Raw MERSCOPE panel counts -> log1p (csc has no .log1p).
            X = layer[:, sel].tocsc().astype(np.float64)
            X = X.tocoo(); X.data = np.log1p(X.data); X = X.tocsc()
        else:
            # This MERFISH build ships no raw measured-counts layer; fall back to
            # .X (CCA-imputed lognorm) restricted to the panel genes so the
            # co-expression / spatial-module views still work instead of crashing
            # the whole app. .X is already lognorm, so no log1p.
            X = merfish.X[:, sel].tocsc().astype(np.float64)
    else:
        X = merfish.X.tocsc().astype(np.float64)   # already lognorm
        names = np.asarray(merfish.var_names)
        is_meas = meas_mask
    n = X.shape[0]
    mu = np.asarray(X.mean(axis=0)).ravel()
    sumsq = np.asarray(X.multiply(X).sum(axis=0)).ravel()
    ss = sumsq - n * mu ** 2                       # centred sum of squares
    out = {
        "X": X, "names": names, "mu": mu, "ss": np.maximum(ss, 1e-12),
        "lower": {g.lower(): i for i, g in enumerate(names)},
        "is_measured": is_meas, "n": n,
    }
    _UNI_CACHE[universe] = out
    return out


def lee_l_vs_seed(merfish, seed: str, universe: str = "imputed", k: int = 15):
    """Lee's L spatial co-variation between `seed` and every gene in `universe`.

    Returns (names, leeL, is_measured) aligned arrays, or None if the seed is
    absent. leeL in roughly [-1, 1] (1 = identical spatial territory)."""
    _, M = _ensure_weights(merfish, k)
    U = _ensure_universe(merfish, universe)
    si = U["lower"].get(str(seed).lower())
    if si is None:
        return None
    X, mu, ss = U["X"], U["mu"], U["ss"]
    x_seed = np.asarray(X[:, si].todense()).ravel() - mu[si]
    v = M @ x_seed                                  # (n,)
    # centred (X - mu)^T v  =  X^T v - mu * sum(v)
    num = np.asarray(X.T @ v).ravel() - mu * v.sum()
    leeL = num / (np.sqrt(ss) * np.sqrt(ss[si]) + 1e-12)
    return U["names"], leeL, U["is_measured"]


def gene_modules(merfish, k: int = 15, n_top: int = 90, n_modules: int = 7):
    """geneSCOPE-style spatial gene modules from the measured panel: full
    pairwise Lee's L → keep the most spatially-variable genes → cluster into
    modules → spring layout. Seed-independent, cached (a seed only highlights
    its module at render time). Returns nodes / edges / gene→module."""
    import networkx as nx
    from sklearn.cluster import AgglomerativeClustering
    key = f"k{k}_t{n_top}_m{n_modules}"
    if key in _MODULE_CACHE:
        return _MODULE_CACHE[key]
    _, M = _ensure_weights(merfish, k)
    U = _ensure_universe(merfish, "measured")
    names, mu, ss = U["names"], U["mu"], U["ss"]
    Xc = np.asarray(U["X"].todense()) - mu          # cells x genes (small)
    Num = Xc.T @ (M @ Xc)                            # genes x genes
    L = Num / (np.sqrt(np.outer(ss, ss)) + 1e-12)
    np.fill_diagonal(L, 0.0)
    selfL = np.diag(Num) / (ss + 1e-12)             # spatial autocorrelation
    keep = np.argsort(-selfL)[:n_top]
    gi = names[keep]
    Lk = L[np.ix_(keep, keep)]
    D = 1.0 - (Lk / max(Lk.max(), 1e-6))
    np.fill_diagonal(D, 0.0)
    mod = AgglomerativeClustering(
        n_clusters=n_modules, metric="precomputed",
        linkage="average").fit_predict(D)
    G = nx.Graph()
    for i, g in enumerate(gi):
        G.add_node(g, mod=int(mod[i]))
    thr = float(np.percentile(Lk[Lk > 0], 55)) if (Lk > 0).any() else 0.0
    for i in range(len(gi)):
        for j in np.argsort(-Lk[i])[:4]:
            if j != i and Lk[i, j] > thr:
                G.add_edge(gi[i], gi[j], w=float(Lk[i, j]))
    G.remove_nodes_from(list(nx.isolates(G)))
    pos = nx.spring_layout(G, k=0.9, iterations=240, seed=SEED, weight="w")
    deg = dict(G.degree(weight="w"))
    nodes = [{"gene": n, "mod": int(G.nodes[n]["mod"]),
              "x": float(pos[n][0]), "y": float(pos[n][1]),
              "deg": float(deg.get(n, 0.0))} for n in G.nodes]
    edges = [{"x0": float(pos[u][0]), "y0": float(pos[u][1]),
              "x1": float(pos[v][0]), "y1": float(pos[v][1]),
              "w": float(d["w"])} for u, v, d in G.edges(data=True)]
    out = {
        "nodes": nodes, "edges": edges,
        "gene2mod": {n["gene"]: n["mod"] for n in nodes},
        "maxdeg": max((n["deg"] for n in nodes), default=1.0),
    }
    _MODULE_CACHE[key] = out
    return out
