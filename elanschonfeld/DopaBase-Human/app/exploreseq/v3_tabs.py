"""v3 additions built so snRNA and MERFISH work as linked atlas views.

  - "Binary Tree"       : Seurat::BuildClusterTree renderer. Clicking a node
                          updates a shared selection that the snRNA UMAP +
                          MERFISH panels both react to (cells outside that
                          subtree dim).

  - "Gene Programs"     : Loads precomputed Pearson-residual PCA bundles
                          (parquet, <100 ms). User picks a PC; cell scores
                          are pushed into adata.obs and the main snRNA UMAP
                          recolors via the standard scDRS-style continuous
                          path (no redundant mini-UMAP here).
"""
from __future__ import annotations

import base64
import html
import io
import json
import math
import re
import weakref
from pathlib import Path
from typing import Iterable

import anndata as ad
import numpy as np
import pandas as pd
import panel as pn
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .constants import (ATLAS_PLOT_HEIGHT, SUBTYPE_COLORS, NBH_COLORS,
                        FAMILY_COLORS, GENE_COLORSCALE)

PLOTLY_FONT = "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"


_HELP_TIP_CSS = (
    ".dbhelp{position:relative;display:inline-flex;align-items:center;"
    "justify-content:center;width:16px;height:16px;border-radius:50%;"
    "border:1px solid #cbd5e1;background:#f8fafc;color:#475569;font-size:10px;"
    "font-weight:700;line-height:1;cursor:help;flex:0 0 auto;}"
    ".dbhelp .dbtip{visibility:hidden;opacity:0;position:absolute;z-index:99999;"
    "top:135%;left:0;width:300px;max-width:46vw;background:#1e293b;color:#f1f5f9;"
    "font-size:11px;font-weight:400;line-height:1.45;padding:9px 11px;"
    "border-radius:7px;box-shadow:0 6px 20px rgba(15,23,42,.28);"
    "transition:opacity .12s ease;pointer-events:none;text-transform:none;"
    "letter-spacing:normal;white-space:normal;}"
    ".dbhelp:hover .dbtip,.dbhelp:focus-within .dbtip{visibility:visible;"
    "opacity:1;}")


def _header_help(title_html: str, help_text: str, label: str = "info",
                 gap: int = 7, margin=(0, 0, 0, 0)):
    """A header title with the '?' help chip glued immediately after it, both in
    ONE inline-flex HTML pane. A pn.Row let the title pane stretch and shoved the
    chip to the column's right edge (the floating-icon bug); a single container
    keeps the chip welded to the text regardless of pane width."""
    tip = html.escape(str(help_text), quote=True)
    aria = html.escape(str(label), quote=True)
    return pn.pane.HTML(
        f"<style>{_HELP_TIP_CSS}</style>"
        f"<span style='display:inline-flex;align-items:center;gap:{gap}px;'>"
        f"{title_html}"
        f"<span class='dbhelp' tabindex='0' role='img' aria-label='{aria}'>?"
        f"<span class='dbtip'>{tip}</span></span></span>",
        margin=margin, styles={"overflow": "visible"})


def _divider_help(title: str, help_text: str, label: str = "info"):
    """Full-width green-underlined section divider (matches _section_divider)
    with the '?' chip welded inline right after the title."""
    tip = html.escape(str(help_text), quote=True)
    aria = html.escape(str(label), quote=True)
    return pn.pane.HTML(
        f"<style>{_HELP_TIP_CSS}</style>"
        "<div style=\"font-family:'Inter',-apple-system,sans-serif;"
        "font-size:10px;font-weight:800;color:#718096;text-transform:uppercase;"
        "letter-spacing:1.4px;margin:4px 0 12px 0;padding-bottom:8px;"
        "border-bottom:2px solid #27ae60;display:flex;align-items:center;"
        "gap:8px;\">"
        f"<span>{html.escape(title)}</span>"
        f"<span class='dbhelp' tabindex='0' role='img' aria-label='{aria}'>?"
        f"<span class='dbtip'>{tip}</span></span></div>",
        margin=(4, 5, 4, 5), styles={"overflow": "visible"})


def _ctrl_label(label: str) -> pn.pane.HTML:
    # Plain uppercase control label (no help chip). Help lives only on the two
    # plot headers, not on every control.
    return pn.pane.HTML(
        "<span style='font-size:11px;color:#64748b;font-weight:600;"
        "text-transform:uppercase;letter-spacing:0.06em;'>"
        f"{html.escape(label)}</span>",
        height=20, margin=(0, 0, 4, 0))

APP_DIR = Path(__file__).resolve().parents[1]
# Tree / programs paths overridable via env vars set by app.py when
# EXPLORESEQ_CONFIG points at a generic-wrapper YAML. Default falls back
# to the DopaBase-bundled location under app/data/slim/.
import os as _os
TREE_DIR = Path(_os.environ.get("EXPLORESEQ_TREE_DIR")
                or str(APP_DIR / "data" / "slim" / "cluster_tree"))
PROG_DIR = Path(_os.environ.get("EXPLORESEQ_PROG_DIR")
                or str(APP_DIR / "data" / "slim" / "gene_programs"))
MERFISH_H5AD = APP_DIR / "data" / "gaertner_merfish_da.h5ad"
MERFISH_ATLAS_JSON = APP_DIR / "data" / "slim" / "merfish_atlas_scaffold.json"
MERFISH_PLATE_DIR = APP_DIR / "data" / "slim" / "merfish_plates"
MERFISH_PLATE_MANIFEST = MERFISH_PLATE_DIR / "manifest.json"
MERFISH_DA_DISPLAY_COORDS = MERFISH_PLATE_DIR / "merfish_da_display_coords.csv"
MERFISH_PLATE_POINTS = MERFISH_PLATE_DIR / "merfish_full_plate_points.csv"
# Allen CCF v3 vector contours (one JSON for all kept slices).
ATLAS_PLATE_DIR = APP_DIR / "data" / "slim" / "atlas_plates"
ATLAS_CONTOURS_JSON = ATLAS_PLATE_DIR / "contours.json"
MERFISH_SAMPLE_COLORS = {
    "slicea": "#1f77b4",
    "sliceb": "#2ca02c",
    "slicec": "#ff7f0e",
    "sliced": "#9467bd",
    "slicee": "#d62728",
    "slicef": "#8c564b",
    "sliceg": "#17becf",
}
MERFISH_REGION_COLORS = {
    "CLi": "#d8b4fe",
    "IF": "#f9a8d4",
    "IPN": "#fcd34d",
    "PAG": "#93c5fd",
    "PH": "#c4b5fd",
    "RLi": "#f0abfc",
    "RR": "#fdba74",
    "SNc": "#fca5a5",
    "SNr": "#cbd5e1",
    "SC": "#a7f3d0",
    "VTA": "#86efac",
}
MERFISH_LABEL_ACRONYMS = {"CLi", "IPN", "PAG", "RLi", "RR", "SNc", "SNr", "VTA"}
MERFISH_LABEL_OFFSETS = {
    "CLi": (-0.05, 0.14),
    "IPN": (0.00, -0.16),
    "PAG": (0.00, 0.14),
    "RLi": (0.00, 0.13),
    "RR": (0.16, 0.04),
    "SNc": (-0.10, 0.02),
    "SNr": (0.16, -0.11),
    "VTA": (0.00, 0.14),
}


# ===========================================================================
# Shared selection store (binary tree → snRNA / MERFISH cross-link)
# ===========================================================================
# Subscribers register callables; clicking a tree node fires them all.
class SelectionStore:
    def __init__(self):
        self.subtype_subset: set[str] = set()
        # Subtypes the user has switched OFF via the shared legend. Both the
        # UMAP and the MERFISH view drop these cells.
        self.hidden_subtypes: set[str] = set()
        self.continuous_overlay: pd.Series | None = None
        self.merfish_overlay: pd.Series | None = None
        self.overlay_label: str = ""
        self.focus_label: str = "All DA cells"
        self.layer_source: str = ""
        # Cross-tab cluster basis. Drives label-column selection, palette,
        # and tree/programs/MERFISH coloring. One of: "gaertner",
        # "yaghmaeian", "kmeans".
        self.grouping: str = "gaertner"
        self._subs: list = []

    def subscribe(self, cb):
        if cb not in self._subs:
            self._subs.append(cb)

    def _notify(self):
        for cb in list(self._subs):
            cb()

    def set_subset(self, labels: Iterable[str], label: str | None = None):
        self.subtype_subset = set(labels)
        self.continuous_overlay = None
        self.merfish_overlay = None
        self.overlay_label = ""
        self.layer_source = ""
        self.focus_label = label or (
            f"{len(self.subtype_subset)} selected labels"
            if self.subtype_subset else "All DA cells")
        self._notify()

    def set_overlay(
        self,
        scores: pd.Series,
        label: str,
        merfish_scores: pd.Series | None = None,
        focus_labels: Iterable[str] | None = None,
    ):
        self.continuous_overlay = scores
        self.merfish_overlay = merfish_scores
        self.overlay_label = label
        self.layer_source = label
        if focus_labels is not None:
            self.subtype_subset = set(focus_labels)
            self.focus_label = label
        self._notify()

    def clear(self):
        self.subtype_subset = set()
        self.continuous_overlay = None
        self.merfish_overlay = None
        self.overlay_label = ""
        self.focus_label = "All DA cells"
        self.layer_source = ""
        self._notify()

    def toggle_hidden(self, label: str):
        """Flip a subtype on/off (shared legend click). Notifies so both the
        UMAP and MERFISH re-render with that subtype dropped/restored."""
        label = str(label)
        if label in self.hidden_subtypes:
            self.hidden_subtypes.discard(label)
        else:
            self.hidden_subtypes.add(label)
        self._notify()

    def set_hidden(self, labels: Iterable[str]):
        self.hidden_subtypes = {str(x) for x in labels}
        self._notify()

    def set_grouping(self, grouping: str):
        raw = (grouping or "gaertner").strip()
        key = raw.lower()
        if "yagh" in key:
            key = "yaghmaeian"
        elif "kmean" in key or "k-mean" in key:
            key = "kmeans"
        elif "gaert" in key:
            key = "gaertner"
        else:
            key = raw
        if key == self.grouping:
            return
        self.grouping = key
        self._notify()


_FALLBACK_STORE = SelectionStore()
_DOC_STORES = weakref.WeakKeyDictionary()


def shared_store() -> SelectionStore:
    doc = pn.state.curdoc
    if doc is None:
        return _FALLBACK_STORE
    store = _DOC_STORES.get(doc)
    if store is None:
        store = SelectionStore()
        _DOC_STORES[doc] = store
    return store


# ===========================================================================
# MERFISH loader (cached) + main-view renderer used by both the bottom tab
# and the sidebar "MERFISH (spatial)" mode.
# ===========================================================================
_MERFISH_CACHE: dict = {}


def _load_merfish() -> ad.AnnData | None:
    if "obj" in _MERFISH_CACHE:
        return _MERFISH_CACHE["obj"]
    if not MERFISH_H5AD.exists():
        return None
    a = ad.read_h5ad(MERFISH_H5AD)
    # Build gene-name lookup for autocomplete
    _MERFISH_CACHE["gene_lower_idx"] = {g.lower(): i for i, g in enumerate(a.var_names)}
    _MERFISH_CACHE["obj"] = a
    return a


def _as_dense_vector(x):
    if hasattr(x, "toarray"):
        return x.toarray().ravel()
    return np.asarray(x).ravel()


def _merfish_gene_is_measured(gene: str) -> bool:
    """True if `gene` is one of the real MERSCOPE panel probes (i.e. it has
    an actual measurement, not just a CCA-imputed value)."""
    merfish = _load_merfish()
    if merfish is None or not gene:
        return False
    idx = _MERFISH_CACHE.get("gene_lower_idx", {}).get(gene.lower())
    if idx is None or "measured_in_merfish" not in merfish.var.columns:
        return False
    return bool(merfish.var["measured_in_merfish"].iloc[idx])


def _get_merfish_gene_vector(gene: str, log_xform: bool,
                             source: str = "imputed") -> np.ndarray | None:
    """Per-cell expression for `gene`.

    source='imputed'  -> CCA-imputed lognorm from .X (every gene, but only
                         confident cells carry signal; others are 0). When
                         log_xform is False, expm1 back to a linear view.
    source='measured' -> raw MERSCOPE panel counts from layers['measured'],
                         log1p'd for display when log_xform is True. Returns
                         None for non-panel genes so callers can fall back /
                         disable the toggle.
    """
    merfish = _load_merfish()
    if merfish is None or not gene:
        return None
    cache = _MERFISH_CACHE.setdefault("gene_vectors", {})
    key = f"{source}::{gene.lower()}::{bool(log_xform)}"
    if key in cache:
        return cache[key]
    idx = _MERFISH_CACHE.get("gene_lower_idx", {}).get(gene.lower())
    if idx is None:
        return None
    if source == "measured":
        layer = merfish.layers.get("measured") if hasattr(
            merfish, "layers") else None
        if layer is None or not _merfish_gene_is_measured(gene):
            return None
        counts = _as_dense_vector(layer[:, idx]).astype(np.float32)
        vec = np.log1p(counts) if log_xform else counts
    else:
        vec = _as_dense_vector(merfish.X[:, idx]).astype(np.float32)
        if not log_xform:
            vec = np.clip(np.expm1(vec), 0.0, None).astype(np.float32)
    cache[key] = vec
    return vec


def _get_merfish_gene_set_score(gene_set_text: str, log_xform: bool) -> tuple[np.ndarray | None, list[str]]:
    genes = tuple(g.strip() for g in (gene_set_text or "").split(",") if g.strip())
    if len(genes) < 2:
        return None, []
    cache = _MERFISH_CACHE.setdefault("gene_set_scores", {})
    key = (tuple(g.lower() for g in genes), bool(log_xform))
    if key in cache:
        return cache[key]
    vecs = []
    matched = []
    for gene in genes:
        vec = _get_merfish_gene_vector(gene, log_xform)
        if vec is not None:
            vecs.append(vec)
            matched.append(gene)
    if len(vecs) < 2:
        return None, matched
    score = np.vstack(vecs).mean(axis=0).astype(np.float32)
    cache[key] = (score, matched)
    return score, matched


def _project_program_to_merfish(loadings: pd.DataFrame, pc: str, cache_key: str) -> pd.Series | None:
    merfish = _load_merfish()
    if merfish is None or loadings is None or pc not in loadings.index:
        return None
    cache = _MERFISH_CACHE.setdefault("program_scores", {})
    if cache_key in cache:
        return cache[cache_key]
    weights_all = loadings.loc[pc].dropna().astype(float)
    lookup = _MERFISH_CACHE.get("gene_lower_idx", {})
    keep = [g for g in weights_all.abs().sort_values(ascending=False).index
            if str(g).lower() in lookup][:100]
    if len(keep) < 5:
        return None
    weights = weights_all.loc[keep].to_numpy(dtype=np.float32)
    idxs = [lookup[str(g).lower()] for g in keep]
    X = merfish.X[:, idxs]
    if hasattr(X, "toarray"):
        X = X.toarray()
    X = np.asarray(X, dtype=np.float32)
    mu = X.mean(axis=0, keepdims=True)
    sd = X.std(axis=0, keepdims=True)
    sd[sd == 0] = 1.0
    Z = (X - mu) / sd
    denom = float(np.sum(np.abs(weights))) or 1.0
    score = (Z @ weights / denom).astype(np.float32)
    series = pd.Series(score, index=merfish.obs.index)
    cache[cache_key] = series
    return series


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]", "_", str(name))


def _load_merfish_atlas_scaffold() -> dict | None:
    if "atlas_scaffold" in _MERFISH_CACHE:
        return _MERFISH_CACHE["atlas_scaffold"]
    if not MERFISH_ATLAS_JSON.exists():
        _MERFISH_CACHE["atlas_scaffold"] = None
        return None
    try:
        scaffold = json.loads(MERFISH_ATLAS_JSON.read_text())
    except Exception:
        scaffold = None
    _MERFISH_CACHE["atlas_scaffold"] = scaffold
    return scaffold


def _load_merfish_plate_manifest() -> dict | None:
    if "plate_manifest" in _MERFISH_CACHE:
        return _MERFISH_CACHE["plate_manifest"]
    if not MERFISH_PLATE_MANIFEST.exists():
        _MERFISH_CACHE["plate_manifest"] = None
        return None
    try:
        manifest = json.loads(MERFISH_PLATE_MANIFEST.read_text())
        by_sample = {}
        for item in manifest.get("slices", []):
            by_sample[str(item.get("sample", "")).lower()] = dict(item)
        manifest["by_sample"] = by_sample
    except Exception:
        manifest = None
    _MERFISH_CACHE["plate_manifest"] = manifest
    return manifest


def _plate_for_sample(sample: str) -> dict | None:
    manifest = _load_merfish_plate_manifest()
    if not manifest:
        return None
    return manifest.get("by_sample", {}).get(str(sample).lower())


def _plate_image_source(sample: str) -> str | None:
    cache = _MERFISH_CACHE.setdefault("plate_image_sources", {})
    key = str(sample).lower()
    if key in cache:
        return cache[key]
    plate = _plate_for_sample(sample)
    image_name = plate.get("image") if plate else None
    if not image_name:
        cache[key] = None
        return None
    path = MERFISH_PLATE_DIR / str(image_name)
    if not path.exists():
        cache[key] = None
        return None
    try:
        from PIL import Image
        img = Image.open(path).convert("RGBA")
        arr = np.array(img, copy=True)
        white = (arr[:, :, :3] > 245).all(axis=2)
        tissue = ~white
        arr[white, 3] = 0
        arr[tissue, :3] = np.clip(arr[tissue, :3].astype(np.float32) * 0.45, 0, 255).astype(np.uint8)
        arr[tissue, 3] = np.maximum(arr[tissue, 3], 180)
        buf = io.BytesIO()
        Image.fromarray(arr).save(buf, format="PNG")
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        cache[key] = None
        return None
    cache[key] = f"data:image/png;base64,{encoded}"
    return cache[key]


def _has_vizgen_plate(sample: str) -> bool:
    plate = _plate_for_sample(sample)
    if not plate:
        return False
    return _plate_image_source(sample) is not None


def _load_merfish_display_coords(merfish: ad.AnnData, keep_mask: np.ndarray) -> np.ndarray | None:
    if "display_coords" not in _MERFISH_CACHE:
        if MERFISH_DA_DISPLAY_COORDS.exists():
            try:
                df = pd.read_csv(MERFISH_DA_DISPLAY_COORDS, dtype={"cell": str})
                df = df.set_index("cell")[["x", "y"]]
                _MERFISH_CACHE["display_coords"] = df
            except Exception:
                _MERFISH_CACHE["display_coords"] = None
        else:
            _MERFISH_CACHE["display_coords"] = None
    df = _MERFISH_CACHE.get("display_coords")
    if df is None:
        return None
    coords = df.reindex(merfish.obs.index[keep_mask]).to_numpy(dtype=float)
    if not np.isfinite(coords).all():
        return None
    return coords


def _load_merfish_plate_points() -> pd.DataFrame | None:
    if "plate_points" not in _MERFISH_CACHE:
        if MERFISH_PLATE_POINTS.exists():
            try:
                df = pd.read_csv(MERFISH_PLATE_POINTS)
                df["sample"] = df["sample"].astype(str)
                _MERFISH_CACHE["plate_points"] = df
            except Exception:
                _MERFISH_CACHE["plate_points"] = None
        else:
            _MERFISH_CACHE["plate_points"] = None
    return _MERFISH_CACHE.get("plate_points")


def _plate_points_for_sample(sample: str) -> pd.DataFrame | None:
    df = _load_merfish_plate_points()
    if df is None:
        return None
    sub = df[df["sample"].astype(str) == str(sample)]
    return sub if not sub.empty else None


def _aligned_plate_points(merfish: ad.AnnData, keep_mask: np.ndarray, target_coords: np.ndarray) -> pd.DataFrame | None:
    cache = _MERFISH_CACHE.setdefault("aligned_plate_points", {})
    cache_key = "display_to_aligned"
    if cache_key in cache:
        return cache[cache_key]

    plate_points = _load_merfish_plate_points()
    display_coords = _load_merfish_display_coords(merfish, keep_mask)
    if plate_points is None or plate_points.empty or display_coords is None:
        cache[cache_key] = None
        return None

    obs = merfish.obs.loc[keep_mask].copy()
    target = np.asarray(target_coords, dtype=float)
    if len(obs) != len(display_coords) or len(obs) != len(target):
        cache[cache_key] = None
        return None

    aligned = []
    for sample in sorted(obs["sample"].dropna().astype(str).unique().tolist()):
        da_mask = obs["sample"].astype(str).to_numpy() == sample
        if int(da_mask.sum()) < 6:
            continue
        src = np.asarray(display_coords[da_mask], dtype=float)
        dst = target[da_mask]
        finite = np.isfinite(src).all(axis=1) & np.isfinite(dst).all(axis=1)
        if int(finite.sum()) < 6:
            continue
        design = np.column_stack([
            src[finite, 0],
            src[finite, 1],
            np.ones(int(finite.sum())),
        ])
        try:
            coef, *_ = np.linalg.lstsq(design, dst[finite], rcond=None)
        except np.linalg.LinAlgError:
            continue

        bg = plate_points[plate_points["sample"].astype(str) == sample]
        if bg.empty:
            continue
        bg_xy = bg[["x", "y"]].to_numpy(dtype=float)
        bg_design = np.column_stack([bg_xy[:, 0], bg_xy[:, 1], np.ones(len(bg_xy))])
        mapped = bg_design @ coef
        ok = np.isfinite(mapped).all(axis=1)
        if not np.any(ok):
            continue
        aligned.append(pd.DataFrame({
            "sample": sample,
            "x": mapped[ok, 0],
            "y": mapped[ok, 1],
        }))

    if not aligned:
        cache[cache_key] = None
        return None
    result = pd.concat(aligned, ignore_index=True)
    cache[cache_key] = result
    return result


def _load_atlas_contours() -> dict[str, dict]:
    """Returns {slice_id: slice_contour_doc} from contours.json."""
    if "contours" in _MERFISH_CACHE:
        return _MERFISH_CACHE["contours"]
    contours: dict[str, dict] = {}
    if not ATLAS_CONTOURS_JSON.exists():
        _MERFISH_CACHE["contours"] = contours
        return contours
    try:
        data = json.loads(ATLAS_CONTOURS_JSON.read_text())
        for s in data.get("slices", []):
            contours[s["slice"]] = s
    except Exception:
        contours = {}
    _MERFISH_CACHE["contours"] = contours
    return contours


def _fit_cells_to_ccf(cells_x: np.ndarray, cells_y: np.ndarray,
                       family: np.ndarray,
                       snc_xy: tuple[float, float] | None,
                       vta_xy: tuple[float, float] | None
                       ) -> dict | None:
    """Fit a 2D similarity transform (rotation + uniform scale +
    translation) that maps MERFISH-aligned cells INTO Allen CCF microns,
    using anatomical landmarks (mean Sox6 cells <-> SNc centroid,
    mean Calb1 cells <-> VTA centroid). With two anchor pairs we can
    fit theta + scale + tx + ty, which is strictly better than
    translation-only because it cannot leave the cells DV-flipped
    relative to the atlas. Returns a dict {tx, ty, theta, scale} or
    None when there aren't enough landmarks.
    """
    sox6 = family == "Sox6"
    calb1 = family == "Calb1"
    cell_pts, plate_pts = [], []
    if sox6.sum() >= 5 and snc_xy is not None:
        cell_pts.append((float(cells_x[sox6].mean()),
                          float(cells_y[sox6].mean())))
        plate_pts.append(tuple(map(float, snc_xy)))
    if calb1.sum() >= 5 and vta_xy is not None:
        cell_pts.append((float(cells_x[calb1].mean()),
                          float(cells_y[calb1].mean())))
        plate_pts.append(tuple(map(float, vta_xy)))
    if not cell_pts:
        return None

    # Translation-only fit. Per-slice rotation was attempted earlier but
    # produced different angles for each slice (2-anchor Umeyama with
    # ~200-cell anatomical centroids has too much landmark noise), so we
    # now lock theta=0 and scale=1.0 and only translate.
    cell_mid = (float(np.mean([p[0] for p in cell_pts])),
                float(np.mean([p[1] for p in cell_pts])))
    plate_mid = (float(np.mean([p[0] for p in plate_pts])),
                 float(np.mean([p[1] for p in plate_pts])))
    return {"tx": plate_mid[0] - cell_mid[0],
            "ty": plate_mid[1] - cell_mid[1],
            "theta": 0.0, "scale": 1.0,
            "n_anchors": len(cell_pts)}


def _apply_similarity(xy: np.ndarray, fit: dict) -> np.ndarray:
    """Apply (theta, scale, tx, ty) to an (N, 2) array of points."""
    c = float(np.cos(fit.get("theta", 0.0)))
    s = float(np.sin(fit.get("theta", 0.0)))
    sc = float(fit.get("scale", 1.0))
    tx = float(fit.get("tx", 0.0))
    ty = float(fit.get("ty", 0.0))
    x_in, y_in = xy[:, 0], xy[:, 1]
    x_out = sc * (c * x_in - s * y_in) + tx
    y_out = sc * (s * x_in + c * y_in) + ty
    return np.column_stack([x_out, y_out])


# Allen-Atlas-style region palette. Each midbrain nucleus gets a very pale
# tint that distinguishes it from neighbors without competing with the
# colored DA cells layered on top. Envelope (whole-brain section) gets the
# faintest off-white so the brain reads as a section against the page.
# Envelope alpha=0.65 lets the cellpose backdrop show through subtly inside
# the brain as tissue context (the Allen Atlas plates print on uniform paper,
# but here we want to keep the backdrop visible). Region fills at alpha=0.40
# read as gentle tints without competing with the colored DA cells layered
# on top.
_ATLAS_REGION_STYLE: dict[str, dict] = {
    "MB":  dict(fill="rgba(248,250,252,0.65)", stroke="#475569",  width=0.9),
    "VTA": dict(fill="rgba(252,231,200,0.40)", stroke="#a16207",  width=0.7),
    "SNc": dict(fill="rgba(207,222,243,0.40)", stroke="#1d4ed8",  width=0.7),
    "SNr": dict(fill="rgba(220,212,236,0.40)", stroke="#6d28d9",  width=0.7),
    "PAG": dict(fill="rgba(252,219,210,0.40)", stroke="#b91c1c",  width=0.7),
    "MRN": dict(fill="rgba(200,232,222,0.40)", stroke="#047857",  width=0.7),
    "RN":  dict(fill="rgba(247,210,225,0.40)", stroke="#9d174d",  width=0.7),
    "IPN": dict(fill="rgba(230,222,200,0.40)", stroke="#854d0e",  width=0.7),
}
# Bilateral regions (mirrored across midline). For these, the JSON centroid
# lands in EMPTY midline space between the two hemispheres' polygons. We
# label the LEFT polygon (centroid) instead so the acronym sits on tissue.
_ATLAS_BILATERAL = {"SNc", "SNr", "RN"}

# Small anatomy-driven nudges in CCF microns (after per-poly centroid logic
# above). Purely cosmetic — keeps adjacent labels from kissing.
_ATLAS_LABEL_OFFSETS: dict[str, tuple[float, float]] = {
    "PAG": (0,    150),
    "MRN": (0,    -80),
    "RN":  (-150,   0),
    "VTA": (0,   -120),
    "SNc": (-150, 150),
    "SNr": (-150,-150),
    "IPN": (0,   -100),
}


def _atlas_label_anchor(region: str, info: dict) -> tuple[float, float] | None:
    """Return (cx, cy) for the label anchor of a region.

    For bilateral regions, pick the LEFT polygon's vertex-mean (so the
    acronym sits on tissue, not in the midline gap between hemispheres).
    For unilateral / midline regions, fall back to the JSON centroid."""
    polys = info.get("polys", [])
    if region in _ATLAS_BILATERAL and len(polys) >= 2:
        best = None
        best_xmean = None
        for poly in polys:
            if not poly:
                continue
            xs = [pt[0] for pt in poly]
            xm = sum(xs) / len(xs)
            if best_xmean is None or xm < best_xmean:
                best_xmean = xm
                ys = [pt[1] for pt in poly]
                best = (xm, sum(ys) / len(ys))
        if best is not None:
            return best
    c = info.get("centroid")
    return (float(c[0]), float(c[1])) if c is not None else None
_ATLAS_DEFAULT_STYLE = dict(fill="rgba(241,245,249,0.45)",
                            stroke="#64748b", width=0.6)
# Anatomy convention: nucleus acronyms set in italic; brain-section
# envelope label is omitted (the shape itself is self-evident).
_ATLAS_LABEL_FONT = dict(
    family="'EB Garamond', 'Source Serif Pro', Georgia, serif",
    size=11, color="#0f172a")


def _draw_atlas_regions(fig, entry: dict, *, yflip: float,
                          add_trace=None) -> list[tuple[str, tuple[float, float]]]:
    """Shared inner loop for atlas contour rendering. `add_trace` is a
    callable that accepts a go.Scatter and routes it to the right axes
    (facet vs single-fig). Returns list of (region, (cx, cy)) centroids."""
    region_centers: list[tuple[str, tuple[float, float]]] = []
    regions = entry.get("regions", {})
    # Draw envelope first so nuclei render ABOVE it (later traces sit on top).
    order = (["MB"] if "MB" in regions else []) + [
        r for r in regions if r != "MB"]
    for region in order:
        info = regions[region]
        polys = info.get("polys", [])
        if not polys:
            continue
        all_x, all_y = [], []
        for poly in polys:
            for px, py in poly:
                all_x.append(px); all_y.append(yflip * py)
            all_x.append(None); all_y.append(None)
        style = _ATLAS_REGION_STYLE.get(region, _ATLAS_DEFAULT_STYLE)
        trace = go.Scatter(
            x=all_x, y=all_y, mode="lines",
            line=dict(color=style["stroke"], width=style["width"],
                      shape="spline", smoothing=1.0),
            fill="toself",
            fillcolor=style["fill"],
            hovertemplate=f"{region}<extra></extra>",
            showlegend=False,
        )
        add_trace(trace)
        anchor = _atlas_label_anchor(region, info)
        if anchor is not None:
            cx, cy = anchor
            region_centers.append(
                (region, (cx, yflip * cy)))
    return region_centers


def _draw_atlas_labels(fig, region_centers, *, add_trace,
                         yflip: float = 1.0) -> None:
    """Italic acronym labels at nucleus centroids, with anatomy-driven
    offsets so labels don't pile up inside the small midbrain core."""
    lx, ly, lt = [], [], []
    for region, (cx, cy) in region_centers:
        if region == "MB":
            continue
        dx, dy = _ATLAS_LABEL_OFFSETS.get(region, (0.0, 0.0))
        lx.append(cx + dx); ly.append(cy + yflip * dy)
        # HTML italic tag (Plotly renders the i element in SVG text).
        lt.append(f"<i>{region}</i>")
    if lt:
        add_trace(go.Scatter(
            x=lx, y=ly, mode="text",
            text=lt,
            textfont=_ATLAS_LABEL_FONT,
            hoverinfo="skip", showlegend=False,
        ))


def _add_atlas_contours_to_facet(fig, *, slice_id: str, row: int, col: int,
                                   show_labels: bool = True) -> None:
    """Render the Allen CCF coronal plate for one facet: pale tissue
    envelope + per-nucleus pastel fills with thin strokes + italic
    acronym labels. Replaces the earlier hard-edged cartoon outline."""
    contours = _load_atlas_contours()
    entry = contours.get(slice_id)
    if entry is None:
        return
    yflip = 1.0 * PER_SLICE_DV_FLIP.get(slice_id, 1.0)
    def _add(tr): fig.add_trace(tr, row=row, col=col)
    centers = _draw_atlas_regions(fig, entry, yflip=yflip, add_trace=_add)
    if show_labels:
        _draw_atlas_labels(fig, centers, add_trace=_add, yflip=yflip)


def _add_atlas_contours_to_single_fig(fig, *, slice_id: str,
                                       show_labels: bool = True) -> None:
    """Single-axes variant for the pooled MERFISH view."""
    contours = _load_atlas_contours()
    entry = contours.get(slice_id)
    if entry is None:
        return
    def _add(tr): fig.add_trace(tr)
    centers = _draw_atlas_regions(fig, entry, yflip=1.0, add_trace=_add)
    if show_labels:
        _draw_atlas_labels(fig, centers, add_trace=_add, yflip=1.0)


def _transform_cells_to_ccf_pooled(merfish, keep_mask, return_fits: bool = False):
    """Per-slice cell -> CCF similarity transform (rotation + translation).
    Returns an (n_kept, 2) array of CCF-space cell positions.

    When `return_fits=True`, returns (coords, fits_dict, med_fit) instead
    so callers (e.g. the non-DA backdrop renderer) can replay the same
    per-slice transforms on additional point sets without re-fitting.

    Pipeline per slice:
      1. Apply PER_SLICE_DV_FLIP to the raw MERFISH coords (some slices'
         PCA picked the opposite PC2 sign, so flip before any fit).
      2. Fit translation (SNc/VTA landmark) in the flipped frame.
      3. Translate.
    """
    obs = merfish.obs[keep_mask]
    sp_raw = np.asarray(merfish.obsm["spatial_aligned"])[keep_mask]
    fam = obs["predicted_family"].astype(str).to_numpy()
    samples = obs["sample"].astype(str).to_numpy()
    contours = _load_atlas_contours()

    # Step 1: apply PER_SLICE_DV_FLIP up-front in cell-native coords.
    sp = sp_raw.astype(np.float64).copy()
    for sl, mult in PER_SLICE_DV_FLIP.items():
        m_sl = samples == sl
        if m_sl.any() and mult != 1.0:
            sp[m_sl, 1] *= mult

    out = sp.copy()

    # Step 2: fit translation using the now-flipped coords.
    fits: dict[str, dict] = {}
    for sl in np.unique(samples):
        m = samples == sl
        regs = contours.get(sl, {}).get("regions", {})
        snc = regs.get("SNc", {}).get("centroid")
        vta = regs.get("VTA", {}).get("centroid")
        fit = _fit_cells_to_ccf(
            sp[m, 0], sp[m, 1], fam[m],
            tuple(snc) if snc else None,
            tuple(vta) if vta else None,
        )
        if fit is not None:
            fits[sl] = fit

    # Median fallback for slices without a landmark pair (e.g. sliceg).
    if fits:
        med_fit = {
            "tx": float(np.median([f["tx"] for f in fits.values()])),
            "ty": float(np.median([f["ty"] for f in fits.values()])),
            "theta": float(np.median([f["theta"] for f in fits.values()])),
            "scale": float(np.median([f["scale"] for f in fits.values()])),
        }
    else:
        med_fit = {"tx": 0.0, "ty": 0.0, "theta": 0.0, "scale": 1.0}

    # Step 3: translate into CCF microns.
    for sl in np.unique(samples):
        m = samples == sl
        fit = fits.get(sl, med_fit)
        out[m] = _apply_similarity(sp[m], fit)
    if return_fits:
        return out, fits, med_fit
    return out


# Backdrop rasterization: instead of shipping ~575k Scattergl points in
# the figure data trace on every render (which makes interactions feel
# laggy because Plotly's `react` diff has to re-compare a 2 MB JSON blob
# every time), we render each slice's full-resolution backdrop ONCE to a
# transparent PNG and attach it via `fig.add_layout_image()`. Plotly
# images are part of layout, not data; once shipped, their `source`
# attribute is just a string that the browser/Plotly caches. Subsequent
# renders touch zero backdrop bytes on the wire.
#
# Cost: ~150 ms at module-cold-start to rasterize each slice (one-time).
# Benefit: every per-interaction cost drops from ~2 MB serialize → ~30 B
# string comparison, AND full 575k-point fidelity is preserved.

_BACKDROP_RASTER_CACHE: dict[str, tuple[str, dict]] = {}  # sl -> (data_url, bounds)
_CANONICAL_FITS_CACHE: dict = {}


def _get_canonical_fits(merfish):
    """Per-slice CCF similarity fit derived from ALL bilateral-symmetric
    DA cells (no user filters). Used to position the backdrop raster so
    its alignment doesn't shift when the user toggles subtype / slice
    filters — the anatomical context should be invariant under data
    filtering."""
    if "fits" in _CANONICAL_FITS_CACHE:
        return _CANONICAL_FITS_CACHE
    keep = merfish.obs["slice_keep"].astype(bool).to_numpy()
    _, fits, med_fit = _transform_cells_to_ccf_pooled(
        merfish, keep, return_fits=True,
    )
    _CANONICAL_FITS_CACHE["fits"] = fits
    _CANONICAL_FITS_CACHE["med_fit"] = med_fit
    return _CANONICAL_FITS_CACHE


def _render_backdrop_raster_for_slice(
    sl: str, fit: dict,
) -> tuple[str, dict] | None:
    """Rasterize this slice's full backdrop (~80-130k cells) to a
    transparent PNG, clipped to the brain envelope (MB polygon) so the
    grey haze doesn't extend past the anatomical boundary. Returns
    (data_url, dict(x0, x1, y0, y1)) for Plotly's layout-image positioning.

    The PNG bounds match the MB envelope's bounding box (in CCF microns
    with the slice's per-slice DV flip applied), and the scatter points
    are clipped to the MB polygon — so the backdrop exactly fills the
    brain shape, no jagged halo."""
    import matplotlib
    matplotlib.use("Agg", force=False)
    import matplotlib.pyplot as plt
    from matplotlib.path import Path as MplPath
    from matplotlib.patches import PathPatch
    import io, base64

    bg = _load_merfish_backdrop([sl]).get(sl)
    if bg is None or bg.empty:
        return None
    x = bg["x_aligned_um"].to_numpy(dtype=np.float64)
    y = bg["y_aligned_um"].to_numpy(dtype=np.float64)
    mult = PER_SLICE_DV_FLIP.get(sl, 1.0)
    if mult != 1.0:
        y = y * mult
    xy = np.column_stack([x, y])
    xy_ccf = _apply_similarity(xy, fit)

    # Pull the slice's MB (midbrain envelope) polygon from the atlas
    # contours. CRITICAL: the pooled view's atlas helper uses YFLIP=1.0
    # (i.e., draws the polygon in *raw* atlas y), and the canonical
    # `_transform_cells_to_ccf_pooled` flips cells then translates to
    # the raw atlas frame, so post-fit cell y is also *raw* negative.
    # The backdrop must use the SAME raw atlas frame — NO `mult * py`
    # multiplication on the envelope. (The cells already got `* mult`
    # above, *before* the fit, so the fit handles orientation correctly
    # and the backdrop cells land in raw atlas y. Multiplying the
    # envelope too is double-flipping it into a frame nothing else
    # uses, which is why slicea/b/c/g rasters came out empty.)
    contours = _load_atlas_contours()
    entry = contours.get(sl, {})
    mb_polys = entry.get("regions", {}).get("MB", {}).get("polys", [])

    # PNG bounds = the natural data extent of the backdrop cells (NOT
    # clipped to the brain envelope). The pooled view collapses cells
    # from 5 coronal slices into one frame; each slice's brain envelope
    # sits at a slightly different AP position, so the aggregated cells
    # naturally extend beyond any single reference outline. Clipping to
    # one slice's envelope was making the picture LESS honest.
    # The brain envelope drawn by the Plotly atlas helper acts as a
    # *reference contour*, not a clipper — cells outside it are valid
    # off-brain or other-slice context.
    x0, x1 = float(xy_ccf[:, 0].min()), float(xy_ccf[:, 0].max())
    y0, y1 = float(xy_ccf[:, 1].min()), float(xy_ccf[:, 1].max())

    # NO padding — the PNG's rectangle must equal env_xy EXACTLY in data
    # coords so Plotly's layout-image bounds map 1:1 to pixels. Any
    # padding here would cause the backdrop to drift relative to the
    # atlas + DA cells.

    # Render with the figure aspect ratio matching the data aspect, AND
    # pinning the axes to fill the entire figure (subplots_adjust 0/1)
    # so saved PNG pixels exactly cover [x0,x1]×[y0,y1]. No auto-bbox.
    aspect = (y1 - y0) / max(x1 - x0, 1e-6)
    px_x = 2000
    px_y = max(int(round(px_x * aspect)), 320)
    dpi = 150

    # Plot the INDIVIDUAL cells (so the brain reads as real cells), but first
    # drop the sparse off-tissue MERSCOPE FOV-edge detections that made the
    # boundary jagged. A binary tissue mask — closing fills the inter-FOV gaps
    # into one solid region, fill_holes seals interior dropouts, opening trims
    # stray specks — defines "real tissue"; cells outside it are discarded.
    from scipy.ndimage import (gaussian_filter, binary_closing, binary_opening,
                               binary_fill_holes)
    nbins_x = 360
    nbins_y = max(int(round(nbins_x * aspect)), 90)
    hist, _, _ = np.histogram2d(
        xy_ccf[:, 0], xy_ccf[:, 1], bins=(nbins_x, nbins_y),
        range=[[x0, x1], [y0, y1]])
    mask = hist > 0
    mask = binary_closing(mask, iterations=5)
    mask = binary_fill_holes(mask)
    mask = binary_opening(mask, iterations=3)
    # Smooth the mask boundary (blur + 0.5 contour) so the OUTLINE the cells
    # form is clean — this trims the outermost FOV-tile-step cells while
    # keeping all the cells inside the smooth brain boundary.
    smask = gaussian_filter(mask.astype(np.float32), sigma=5.0) > 0.5

    ix = np.clip(((xy_ccf[:, 0] - x0) / max(x1 - x0, 1e-6) * nbins_x).astype(int),
                 0, nbins_x - 1)
    iy = np.clip(((xy_ccf[:, 1] - y0) / max(y1 - y0, 1e-6) * nbins_y).astype(int),
                 0, nbins_y - 1)
    keep = smask[ix, iy]
    cells = xy_ccf[keep]

    fig = plt.figure(figsize=(px_x / dpi, px_y / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_axis_off()
    ax.scatter(cells[:, 0], cells[:, 1], s=1.8, c="#4a5568", alpha=0.7,
               rasterized=True, linewidths=0)

    fig.patch.set_alpha(0)
    ax.patch.set_alpha(0)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", transparent=True, dpi=dpi)
    plt.close(fig)

    data_url = "data:image/png;base64," + base64.b64encode(
        buf.getvalue()).decode("ascii")
    bounds = {"x0": x0, "x1": x1, "y0": y0, "y1": y1}
    return data_url, bounds


def _get_backdrop_raster(sl: str, merfish) -> tuple[str, dict] | None:
    """Return cached (data_url, bounds) for this slice's backdrop, building
    it on first call. Uses canonical (unfiltered) fits so the raster's
    position is invariant under user filter toggles."""
    if sl in _BACKDROP_RASTER_CACHE:
        return _BACKDROP_RASTER_CACHE[sl]
    cf = _get_canonical_fits(merfish)
    fit = cf["fits"].get(sl, cf["med_fit"])
    result = _render_backdrop_raster_for_slice(sl, fit)
    if result is None:
        return None
    _BACKDROP_RASTER_CACHE[sl] = result
    return result


_SHARED_ENVELOPE_CACHE: dict = {}


def _shared_section_envelope(merfish, slices: list[str]) -> dict | None:
    """Union of every shown slice's backdrop bounds → ONE shared frame for all
    sections. Framing each slice to its own bounds made the brain reframe
    (resize / shift) every time you stepped rostral↔caudal — that was the
    slice-stepping "jump". With a single shared envelope, every section renders
    at exactly the same scale and position; only the tissue/cells change."""
    key = ",".join(sorted(slices))
    if key in _SHARED_ENVELOPE_CACHE:
        return _SHARED_ENVELOPE_CACHE[key]
    xs, ys = [], []
    for sl in slices:
        raster = _get_backdrop_raster(sl, merfish)
        if raster is not None:
            _, bd = raster
            xs += [float(bd["x0"]), float(bd["x1"])]
            ys += [float(bd["y0"]), float(bd["y1"])]
    if not xs:
        return None
    env = {"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys)}
    _SHARED_ENVELOPE_CACHE[key] = env
    return env


# Per-slice DV multiplier. Slice e was the only one whose per-slice PCA
# produced cells in the correct DV orientation; a, b, c, g were rotated
# 180° relative to atlas. Flipping y for those four restores co-registration
# (atlas helpers read the same dict so plate + cells stay aligned).
PER_SLICE_DV_FLIP: dict[str, float] = {
    "slicea": -1.0,
    "sliceb": -1.0,
    "slicec": -1.0,
    "sliceg": -1.0,
}


def _ccf_axis_ranges(contours: dict[str, dict]) -> tuple[tuple[float, float],
                                                           tuple[float, float]]:
    """Shared (x_range, y_range) covering every slice's brain envelope in
    its native CCF micron frame.

    PER_SLICE_DV_FLIP is no longer applied here: _transform_cells_to_ccf_pooled
    now applies the flip BEFORE the fit, so post-fit cells lie in the
    contours' natural (negative-y) frame and the canvas should span only
    that frame.
    """
    xs, ys = [], []
    for entry in contours.values():
        mb = entry.get("regions", {}).get("MB", {})
        for poly in mb.get("polys", []):
            for px, py in poly:
                xs.append(px); ys.append(py)
    if not xs or not ys:
        return (0.0, 11400.0), (-8000.0, 0.0)
    x_lo, x_hi = float(min(xs)), float(max(xs))
    y_lo, y_hi = float(min(ys)), float(max(ys))
    xpad = (x_hi - x_lo) * 0.04
    ypad = (y_hi - y_lo) * 0.06
    return (x_lo - xpad, x_hi + xpad), (y_lo - ypad, y_hi + ypad)


def _atlas_structures_for_ap(ap_ord) -> list[dict]:
    scaffold = _load_merfish_atlas_scaffold()
    if not scaffold:
        return []
    try:
        target = int(ap_ord)
    except Exception:
        return []
    for sl in scaffold.get("slices", []):
        if int(sl.get("ap_ord", -1)) == target:
            return sl.get("structures", [])
    return []


def _hex_to_rgba(hex_color: str, alpha: float) -> str:
    h = str(hex_color or "#888888").strip().lstrip("#")
    if len(h) != 6:
        h = "888888"
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _darken(hex_color: str, factor: float = 0.7) -> str:
    """Darken a hex color by multiplying RGB by factor (0..1).
    Used to derive leaf-border colors from leaf-fill family colors."""
    h = str(hex_color or "#888888").strip().lstrip("#")
    if len(h) != 6:
        h = "888888"
    r = max(0, min(255, int(int(h[0:2], 16) * factor)))
    g = max(0, min(255, int(int(h[2:4], 16) * factor)))
    b = max(0, min(255, int(int(h[4:6], 16) * factor)))
    return f"#{r:02x}{g:02x}{b:02x}"


# Atlas scaffold paths are stored in normalized (DV, ML)-like fractions but
# with axes 90° rotated relative to the MERFISH `spatial_aligned` frame:
# scaffold's x is the DV-ish axis (bilateral structures stack along scaffold
# y), while MERFISH cells live in (ML, DV) microns where bilateral pairs
# split along x. We therefore SWAP (x, y) when projecting scaffold paths
# into the cells' micron coordinate system, then apply a single isotropic
# scale tuned empirically (see /tmp/merfish_alignment_test.py).
# Empirical fit: scale=2000 places SNc/VTA bilateral plates around the
# cell band across all kept slices.
MERFISH_ATLAS_UM_PER_UNIT = 2000.0


def _atlas_display_path(path: np.ndarray) -> np.ndarray:
    """Project scaffold path into the cells' micron frame.

    - Swap (x, y) to rotate the scaffold 90° so bilateral structures split
      along ML (display x) instead of along scaffold y.
    - Flip the resulting y (DV) to match the cell-side display convention
      in `_merfish_display_aligned`, which also flips y.
    - Apply isotropic scale into microns.
    """
    arr = np.asarray(path, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != 2:
        return arr
    return np.column_stack([
        arr[:, 1] * MERFISH_ATLAS_UM_PER_UNIT,
        -arr[:, 0] * MERFISH_ATLAS_UM_PER_UNIT,
    ])


def _merfish_display_aligned(coords: np.ndarray) -> np.ndarray:
    """Flip DV axis for cells, matching _atlas_display_path so cells +
    atlas stay co-registered after the flip."""
    arr = np.asarray(coords, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != 2:
        return arr
    return np.column_stack([arr[:, 0], -arr[:, 1]])


def _add_atlas_scaffold(fig, *, row: int, col: int, ap_ord, show_labels: bool):
    """Add lightweight Allen CCF structure plates behind MERFISH cells."""
    label_centers: dict[str, list[np.ndarray]] = {}
    for item in _atlas_structures_for_ap(ap_ord):
        path = _atlas_display_path(np.asarray(item.get("path", []), dtype=float))
        if path.ndim != 2 or path.shape[0] < 3:
            continue
        acronym = str(item.get("acronym", "region"))
        color = MERFISH_REGION_COLORS.get(acronym, item.get("color", "#6b7280"))
        fig.add_trace(go.Scatter(
            x=path[:, 0],
            y=path[:, 1],
            mode="lines",
            fill="toself",
            fillcolor=_hex_to_rgba(color, 0.28),
            line=dict(color=_hex_to_rgba("#1f2937", 0.70), width=0.75),
            name=acronym,
            hovertemplate=f"{acronym}<extra></extra>",
            showlegend=False,
        ), row=row, col=col)
        label_centers.setdefault(acronym, []).append(np.nanmean(path, axis=0))
    if show_labels:
        for acronym, centers in label_centers.items():
            if acronym not in MERFISH_LABEL_ACRONYMS:
                continue
            center = np.nanmean(np.vstack(centers), axis=0)
            dx, dy = MERFISH_LABEL_OFFSETS.get(acronym, (0.0, 0.0))
            # offsets are authored in pre-swap scaffold (x, y); apply the same
            # (x,y) → (y, -x) swap _atlas_display_path uses, then scale.
            dx_disp = dy * MERFISH_ATLAS_UM_PER_UNIT
            dy_disp = -dx * MERFISH_ATLAS_UM_PER_UNIT
            fig.add_trace(go.Scatter(
                x=[center[0] + dx_disp],
                y=[center[1] + dy_disp],
                mode="text",
                text=[acronym],
                textfont=dict(size=8, color="#111827", family=PLOTLY_FONT),
                hoverinfo="skip",
                showlegend=False,
            ), row=row, col=col)


def _atlas_bounds_for_ap(ap_ord) -> tuple[tuple[float, float], tuple[float, float]] | None:
    paths = []
    for item in _atlas_structures_for_ap(ap_ord):
        path = _atlas_display_path(np.asarray(item.get("path", []), dtype=float))
        if path.ndim == 2 and path.shape[0] >= 3:
            paths.append(path)
    if not paths:
        return None
    pts = np.vstack(paths)
    return (
        (float(np.nanmin(pts[:, 0])), float(np.nanmax(pts[:, 0]))),
        (float(np.nanmin(pts[:, 1])), float(np.nanmax(pts[:, 1]))),
    )


def _companion_axis_ranges(cell_xy: np.ndarray, ap_ord) -> tuple[tuple[float, float], tuple[float, float]]:
    xy = np.asarray(cell_xy, dtype=float)
    xy = xy[np.isfinite(xy).all(axis=1)] if xy.ndim == 2 and xy.shape[1] == 2 else np.empty((0, 2))
    pieces_x = []
    pieces_y = []
    atlas_bounds = _atlas_bounds_for_ap(ap_ord)
    if atlas_bounds is not None:
        pieces_x.extend(atlas_bounds[0])
        pieces_y.extend(atlas_bounds[1])
    if len(xy):
        pieces_x.extend(np.nanpercentile(xy[:, 0], [5, 95]).tolist())
        pieces_y.extend(np.nanpercentile(xy[:, 1], [5, 95]).tolist())
    if not pieces_x or not pieces_y:
        return (-2.5, 2.5), (-1.6, 1.6)
    xlo, xhi = min(pieces_x), max(pieces_x)
    ylo, yhi = min(pieces_y), max(pieces_y)
    xpad = max(0.15, (xhi - xlo) * 0.08)
    ypad = max(0.15, (yhi - ylo) * 0.08)
    return (xlo - xpad, xhi + xpad), (ylo - ypad, yhi + ypad)


def _add_vizgen_plate_image(
    fig, *, row: int | None = None, col: int | None = None,
    sample: str, opacity: float = 1.0,
) -> bool:
    plate = _plate_for_sample(sample)
    source = _plate_image_source(sample)
    if not plate or source is None:
        return False
    x0, x1 = [float(v) for v in plate["x_range"]]
    y0, y1 = [float(v) for v in plate["y_range"]]
    width = float(plate.get("image_width", 620))
    height = float(plate.get("image_height", 450))
    trace = go.Image(
        source=source,
        x0=x0,
        y0=y0,
        dx=(x1 - x0) / width,
        dy=(y1 - y0) / height,
        opacity=opacity,
        hoverinfo="skip",
    )
    if row is None or col is None:
        fig.add_trace(trace)
    else:
        fig.add_trace(trace, row=row, col=col)
    return True


def _add_pooled_atlas_scaffold(fig, ap_orders: Iterable) -> np.ndarray | None:
    paths = []
    label_centers: dict[str, list[np.ndarray]] = {}
    for ap_ord in sorted({int(v) for v in ap_orders if pd.notna(v)}):
        for item in _atlas_structures_for_ap(ap_ord):
            path = _atlas_display_path(np.asarray(item.get("path", []), dtype=float))
            if path.ndim != 2 or path.shape[0] < 3:
                continue
            acronym = str(item.get("acronym", "region"))
            color = MERFISH_REGION_COLORS.get(acronym, item.get("color", "#6b7280"))
            fig.add_trace(go.Scatter(
                x=path[:, 0],
                y=path[:, 1],
                mode="lines",
                fill="toself",
                fillcolor=_hex_to_rgba(color, 0.14),
                line=dict(color=_hex_to_rgba("#1f2937", 0.58), width=0.8),
                name=acronym,
                hovertemplate=f"{acronym}<br>AP order {ap_ord}<extra></extra>",
                showlegend=False,
            ))
            paths.append(path)
            label_centers.setdefault(acronym, []).append(np.nanmean(path, axis=0))

    for acronym, centers in label_centers.items():
        center = np.nanmedian(np.vstack(centers), axis=0)
        dx, dy = MERFISH_LABEL_OFFSETS.get(acronym, (0.0, 0.0))
        # offsets are authored in pre-swap scaffold (x, y); apply the same
        # (x,y) → (y, -x) swap _atlas_display_path uses, then scale.
        dx_disp = dy * MERFISH_ATLAS_UM_PER_UNIT
        dy_disp = -dx * MERFISH_ATLAS_UM_PER_UNIT
        fig.add_trace(go.Scatter(
            x=[center[0] + dx_disp],
            y=[center[1] + dy_disp],
            mode="text",
            text=[acronym],
            textfont=dict(size=10, color="#111827", family=PLOTLY_FONT),
            hoverinfo="skip",
            showlegend=False,
        ))
    if not paths:
        return None
    return np.vstack(paths)


def _aligned_axis_ranges(coords: np.ndarray, ap_orders: Iterable, robust: bool = True):
    """Robust axis range for the aligned-MERFISH frame.

    Auto-scales padding from the data span, so the same code path works
    whether coords are in absolute microns (current) or any rescaled
    frame. Pad is at least 6 % of the data span, with a minimum that
    scales with the absolute span so we always have a visible margin.
    """
    arr = np.asarray(coords, dtype=float)
    if arr.size == 0:
        return (-2500.0, 2500.0), (-2500.0, 2500.0)
    q = [0.5, 99.5] if robust else [0, 100]
    xlo, xhi = np.nanpercentile(arr[:, 0], q)
    ylo, yhi = np.nanpercentile(arr[:, 1], q)
    x_span = max(xhi - xlo, 1.0)
    y_span = max(yhi - ylo, 1.0)
    xpad = max(x_span * 0.06, 0.18, x_span * 0.001)
    ypad = max(y_span * 0.06, 0.18, y_span * 0.001)
    return (float(xlo - xpad), float(xhi + xpad)), (float(ylo - ypad), float(yhi + ypad))


_KMEANS_PALETTE_CACHE: dict[str, str] | None = None


def _kmeans_palette() -> dict[str, str]:
    """Lazy-build a deterministic palette for the K=29 leaves. Pulls family
    colors from the precomputed leaf_definitions.json so K-29 leaves match
    their assigned family on every plot."""
    global _KMEANS_PALETTE_CACHE
    if _KMEANS_PALETTE_CACHE is not None:
        return _KMEANS_PALETTE_CACHE
    palette: dict[str, str] = {}
    try:
        defs = _load_kmeans_leaf_defs()
    except NameError:
        defs = {}
    for cid, info in (defs or {}).items():
        fam = (info or {}).get("family", "")
        ov = (info or {}).get("family_consensus_override", "")
        base = FAMILY_COLORS.get(ov or fam, "#888888")
        palette[str(cid)] = base
    _KMEANS_PALETTE_CACHE = palette
    return palette


# Unified palette: confident_subtype + predicted_subtype share SUBTYPE_COLORS.
def _color_for_label(label: str, color_mode: str) -> str:
    if color_mode == "Family":
        return FAMILY_COLORS.get(label, "#888888")
    if color_mode == "Sample":
        return MERFISH_SAMPLE_COLORS.get(label, "#888888")
    if label in SUBTYPE_COLORS:
        return SUBTYPE_COLORS.get(label, "#888888")
    if label in NBH_COLORS:
        return NBH_COLORS.get(label, "#888888")
    # K-means cluster IDs come through as numeric strings ("1".."29");
    # fall back to the family-derived palette built from leaf_definitions.
    km = _kmeans_palette()
    if label in km:
        return km[label]
    return "#888888"


_BACKDROP_DIR = Path(__file__).resolve().parents[1] / "data/slim/merfish_backdrop"
_BACKDROP_CACHE: dict[str, pd.DataFrame] = {}


def _load_merfish_backdrop(samples: list[str]) -> dict[str, pd.DataFrame]:
    """Lazy-load per-slice backdrop parquets. Built once by
    `scripts/build_merfish_backdrop.py`; missing files are silently
    skipped so the spatial tab still renders when the backdrop
    precompute isn't on disk."""
    out: dict[str, pd.DataFrame] = {}
    for s in samples:
        if s in _BACKDROP_CACHE:
            out[s] = _BACKDROP_CACHE[s]
            continue
        p = _BACKDROP_DIR / f"{s}.parquet"
        if not p.exists():
            continue
        try:
            df = pd.read_parquet(p)
            _BACKDROP_CACHE[s] = df
            out[s] = df
        except Exception:
            continue
    return out


def _merfish_label_col(obs: pd.DataFrame, grouping: str) -> str:
    """Return the MERFISH obs column to use for categorical coloring under
    the active grouping. Falls back to predicted_subtype if the requested
    column doesn't exist yet (the user is providing km29 / predicted_NBH
    via a CSV in a later step; until then the column may be missing)."""
    if grouping == "yaghmaeian" and "predicted_NBH" in obs.columns:
        return "predicted_NBH"
    if grouping == "kmeans" and "km29" in obs.columns:
        return "km29"
    return "predicted_subtype"


def _merfish_subtype_subset_mask(obs: pd.DataFrame,
                                    subset: set[str] | None,
                                    grouping: str) -> np.ndarray | None:
    """Return a boolean mask matching cells whose labels are in `subset`.
    Tries every candidate label column (active-grouping first, then the
    others) so a tree node from any grouping filters MERFISH even if the
    matching column isn't the active one (e.g. user clicked a K-means
    leaf while MERFISH is colored by Gaertner). Returns None if subset
    is empty or no column produced any matches (avoids zeroing out the
    plot when labels don't overlap)."""
    if not subset:
        return None
    subset_s = {str(x) for x in subset}
    cols_in_pref = []
    pref = _merfish_label_col(obs, grouping)
    if pref in obs.columns:
        cols_in_pref.append(pref)
    for c in ("predicted_subtype", "predicted_NBH", "km29",
              "predicted_family"):
        if c in obs.columns and c not in cols_in_pref:
            cols_in_pref.append(c)
    for c in cols_in_pref:
        m = obs[c].astype(str).isin(subset_s).to_numpy()
        if m.any():
            return m
    return None


# Coexpression palette must stay synced with `make_coexpression_colors` in
# plots.py: red = high A only, blue = high B only, magenta = high both.
_COEXPRESS_PALETTE = (
    ("A_high",    "#E60000"),
    ("B_high",    "#0000E6"),
    ("AB_coexpr", "#E600E6"),
)


def _add_coexpression_legend(fig, gene_a: str, gene_b: str) -> None:
    """Add 3 zero-marker traces so the coexpression palette appears in
    the legend. Plotly hides RGB-array scatters from the legend (each
    cell carries its own color), so we expose the channels as explicit
    categorical entries."""
    a = gene_a or "Gene A"
    b = gene_b or "Gene B"
    labels = [f"{a} high", f"{b} high", f"{a} + {b} (coexpr)"]
    for (_key, color), name in zip(_COEXPRESS_PALETTE, labels):
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="markers",
            marker=dict(size=11, color=color,
                        line=dict(width=0.6, color="#1a202c")),
            name=name,
            showlegend=True,
            hoverinfo="skip",
        ))


def render_merfish_main_view(
    *, color_mode: str, gene_a: str, gene_set_text: str,
    point_size: float, opacity: float, log_xform: bool,
    snrna_subtype_filter: list[str],
    use_aligned: bool = True,
    get_gene_expression=None,
    program_overlay: pd.Series | None = None,
    program_label: str = "",
    slice_filter: list[str] | None = None,
    show_backdrop: bool = True,
) -> go.Figure:
    """Spatial scatter, faceted by KEPT slice (slices that passed the
    bilateral-symmetry test). All facets share the PCA-aligned coordinate
    plane (signed_ml × norm_y), so spatial structure is comparable."""
    merfish = _load_merfish()
    if merfish is None:
        return go.Figure().update_layout(
            annotations=[dict(text="MERFISH h5ad not built; run "
                              "scripts/build_merfish_h5ad.py",
                              x=0.5, y=0.5, xref="paper", yref="paper",
                              showarrow=False)],
            template="plotly_white", paper_bgcolor="rgba(0,0,0,0)",
        )

    obs = merfish.obs.copy()
    # Default to PCA-aligned coords (same plane for all slices); fall back
    # to raw if requested.
    obsm_key = "spatial_aligned" if use_aligned else "spatial_raw"
    sp_coords = np.asarray(merfish.obsm[obsm_key])

    # Keep only bilateral-symmetric slices in the main view.
    keep_mask = obs["slice_keep"].astype(bool).to_numpy()
    if keep_mask.sum() == 0:
        keep_mask = np.ones(len(obs), dtype=bool)
    # Sidebar slice filter: intersect with bilateral-symmetry keep mask.
    if slice_filter:
        sl_mask = obs["sample"].astype(str).isin(list(slice_filter)).to_numpy()
        if (keep_mask & sl_mask).sum() > 0:
            keep_mask &= sl_mask

    # Tree-node click → hard filter (mirror the snRNA `mask &= tree_mask`).
    _store = shared_store()
    subset_mask = _merfish_subtype_subset_mask(
        obs, getattr(_store, "subtype_subset", None), _store.grouping,
    )
    if subset_mask is not None:
        combined = keep_mask & subset_mask
        if combined.any():
            keep_mask = combined

    obs_index = obs.index[keep_mask]
    obs = obs[keep_mask].reset_index(drop=True)
    sp_coords = sp_coords[keep_mask]
    slices = sorted(obs["sample"].dropna().unique().tolist(),
                    key=lambda s: obs.loc[obs["sample"] == s, "ap_ord"].iloc[0]
                                  if "ap_ord" in obs.columns else s)

    # Color values — default cluster column follows the cross-tab grouping
    # selector (see SelectionStore.grouping).
    label_col, label_palette_mode = _merfish_label_col(obs, shared_store().grouping), color_mode
    if color_mode == "Family":
        label_col = "predicted_family"
    elif color_mode == "Sample":
        label_col = "sample"

    labels_all = obs[label_col].astype(str).fillna("NA").to_numpy()

    # Continuous overlay (e.g. gene-program score from the Gene Programs
    # tab) takes precedence over the regular color-mode logic so the two
    # views stay synchronized.
    gene_vec = None
    gene_label = None
    gene_kind = None  # 'M' (measured) or 'I' (imputed) or 'P' (program)
    if program_overlay is not None:
        try:
            ov = program_overlay.reindex(obs_index)
        except Exception:
            ov = None
        if ov is not None and ov.notna().any():
            gene_vec = ov.to_numpy(dtype=float)
            gene_label = program_label or "Program score"
            gene_kind = "P"
    elif color_mode == "Gene" and gene_a:
        g = gene_a.strip()
        v = _get_merfish_gene_vector(g, log_xform)
        if v is not None:
            gene_vec = v[keep_mask]
            gene_label = f"{g} (imputed lognorm)"
            gene_kind = "I"  # every gene in the consensus h5ad is CCA-imputed
    elif color_mode == "Gene Set" and gene_set_text:
        v, matched = _get_merfish_gene_set_score(gene_set_text, log_xform)
        if v is not None:
            gene_vec = v[keep_mask]
            gene_label = f"Gene set ({len(matched)})"
            gene_kind = "I"

    link = set(snrna_subtype_filter or [])

    n_cols = min(3, len(slices))
    n_rows = int(np.ceil(len(slices) / n_cols))
    titles = [f"<b>{s}</b>  ·  n={(obs['sample'] == s).sum():,}" for s in slices]
    fig = make_subplots(
        rows=n_rows, cols=n_cols, subplot_titles=titles,
        horizontal_spacing=0.025, vertical_spacing=0.10,
        shared_xaxes=False, shared_yaxes=False,
    )

    showed_legend_for: set[str] = set()
    cbar_kw = None
    if gene_vec is not None:
        cbar_kw = dict(
            cmin=float(np.nanmin(gene_vec)),
            cmax=float(np.nanmax(gene_vec)),
        )

    # Single shared CCF axis range computed once from the brain envelopes of
    # all kept slices (rather than from the MERFISH-aligned cell bounding
    # box). Cells are transformed INTO CCF space per facet below.
    atlas_contours = _load_atlas_contours()
    shared_x_range, shared_y_range = _ccf_axis_ranges(atlas_contours)

    fam_all = obs["predicted_family"].astype(str).to_numpy()

    for i, sl in enumerate(slices):
        r = (i // n_cols) + 1
        c = (i % n_cols) + 1
        m = (obs["sample"] == sl).to_numpy()

        # ------- Atlas vector contours under everything else (per facet)
        _add_atlas_contours_to_facet(fig, slice_id=sl, row=r, col=c,
                                       show_labels=True)

        # ------- Cell -> CCF similarity (rotation + translation) fit
        slice_contour = atlas_contours.get(sl, {})
        regions = slice_contour.get("regions", {})
        snc = regions.get("SNc", {}).get("centroid")
        vta = regions.get("VTA", {}).get("centroid")
        fit = _fit_cells_to_ccf(
            sp_coords[m, 0], sp_coords[m, 1],
            fam_all[m],
            tuple(snc) if snc else None,
            tuple(vta) if vta else None,
        )
        if fit is None:
            # Median per-component fallback when this slice has no
            # landmark pair (e.g. SNc absent at very posterior AP).
            other_fits = []
            for sl2 in slices:
                if sl2 == sl:
                    continue
                m2 = (obs["sample"] == sl2).to_numpy()
                regs2 = atlas_contours.get(sl2, {}).get("regions", {})
                fit2 = _fit_cells_to_ccf(
                    sp_coords[m2, 0], sp_coords[m2, 1],
                    fam_all[m2],
                    tuple(regs2.get("SNc", {}).get("centroid"))
                        if regs2.get("SNc") else None,
                    tuple(regs2.get("VTA", {}).get("centroid"))
                        if regs2.get("VTA") else None,
                )
                if fit2 is not None:
                    other_fits.append(fit2)
            if other_fits:
                fit = {
                    "tx": float(np.median([f["tx"] for f in other_fits])),
                    "ty": float(np.median([f["ty"] for f in other_fits])),
                    "theta": float(np.median([f["theta"] for f in other_fits])),
                    "scale": float(np.median([f["scale"] for f in other_fits])),
                }
            else:
                fit = {"tx": 0.0, "ty": 0.0, "theta": 0.0, "scale": 1.0}
        xy_ccf = _apply_similarity(sp_coords[m], fit)
        x = xy_ccf[:, 0]
        y = xy_ccf[:, 1]
        x_range, y_range = shared_x_range, shared_y_range

        # --- Non-DA backdrop. Attached as a Plotly layout-image (one PNG
        # per slice, cached after first render). See the pooled view for
        # the rationale: avoids re-shipping 80-130k point arrays on every
        # widget change, while preserving full-resolution density.
        if show_backdrop:
            raster = _get_backdrop_raster(sl, merfish)
            if raster is not None:
                data_url, bounds = raster
                # The faceted layout uses paired axes (x1/y1, x2/y2, …);
                # compute the correct subplot axis refs for this facet.
                idx = (r - 1) * n_cols + c
                xref = "x" if idx == 1 else f"x{idx}"
                yref = "y" if idx == 1 else f"y{idx}"
                fig.add_layout_image(dict(
                    source=data_url,
                    xref=xref, yref=yref,
                    x=bounds["x0"], y=bounds["y1"],
                    sizex=bounds["x1"] - bounds["x0"],
                    sizey=bounds["y1"] - bounds["y0"],
                    sizing="stretch",
                    layer="below",
                    opacity=1.0,
                ))

        if gene_vec is not None:
            fig.add_trace(go.Scattergl(
                x=x, y=y, mode="markers",
                marker=dict(size=max(2.0, point_size * 4.0), color=gene_vec[m],
                            colorscale="Viridis",
                            cmin=cbar_kw["cmin"], cmax=cbar_kw["cmax"],
                            showscale=(i == 0),
                            colorbar=dict(title=gene_label, len=0.9, x=1.03,
                                          y=0.5, yanchor="middle",
                                          yref="container")
                                if i == 0 else None,
                            opacity=opacity, line_width=0),
                text=labels_all[m],
                hovertemplate=("expr=%{marker.color:.2f}<br>"
                               "subtype: %{text}<extra></extra>"),
                name=sl, showlegend=False,
            ), row=r, col=c)
        else:
            sub_labels = labels_all[m]
            for lbl in sorted(np.unique(sub_labels).tolist()):
                m2 = sub_labels == lbl
                color = _color_for_label(lbl, color_mode)
                op = opacity
                if link and lbl not in link:
                    op = max(0.07, opacity * 0.13)
                fig.add_trace(go.Scattergl(
                    x=x[m2], y=y[m2], mode="markers",
                    marker=dict(size=max(2.0, point_size * 4.0), color=color, opacity=op,
                                line_width=0),
                    name=lbl, legendgroup=lbl,
                    showlegend=(lbl not in showed_legend_for),
                    hovertemplate=f"<b>{lbl}</b><extra></extra>",
                ), row=r, col=c)
                showed_legend_for.add(lbl)

        # Equal-aspect anatomical view per facet
        fig.update_xaxes(range=x_range, scaleanchor=f"y{i+1}", scaleratio=1, row=r, col=c,
                          showticklabels=False, showgrid=False, zeroline=False)
        fig.update_yaxes(range=y_range, showticklabels=False, showgrid=False, zeroline=False,
                          row=r, col=c)

    badge = ""
    if gene_kind == "P":
        badge = (f"  <span style='background:#7e22ce;color:white;"
                 "padding:2px 8px;border-radius:8px;font-size:11px;"
                 f"font-weight:600;'>GP • {program_label}</span>")
    elif color_mode == "Gene" and gene_a:
        if gene_kind == "M":
            badge = (f"  <span style='background:#27ae60;color:white;"
                     "padding:2px 8px;border-radius:8px;font-size:11px;"
                     f"font-weight:600;'>M • {gene_a} measured</span>")
        elif gene_kind == "I":
            badge = (f"  <span style='background:#3182bd;color:white;"
                     "padding:2px 8px;border-radius:8px;font-size:11px;"
                     f"font-weight:600;'>I • {gene_a} CCA-imputed "
                     "(eLife method)</span>")
        else:
            badge = (f"  <span style='background:#888;color:white;"
                     "padding:2px 8px;border-radius:8px;font-size:11px;"
                     f"font-weight:600;'>{gene_a} not found</span>")

    title = (f"<b>MERFISH</b> (Gaertner+Cameron) · "
             f"{int(keep_mask.sum()):,} confident DA cells · "
             f"{len(slices)} bilateral-symmetric slices · "
             f"Allen CCF v3 coronal · dorsal up · "
             f"color: {color_mode}"
             f"{('  · snRNA filter: ' + ', '.join(sorted(link))) if link else ''}"
             f"{badge}")
    fig.update_layout(
        template="plotly_white",
        font=dict(family=PLOTLY_FONT),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        # Taller per-row + tighter margins so the MERFISH facets fill more
        # of their pane (was 320 + r=180 + t=70 → too much whitespace).
        height=380 * n_rows + 50,
        margin=dict(l=8, r=140, t=55, b=10),
        legend=dict(font=dict(size=10), bgcolor="rgba(255,255,255,0.92)",
                    bordercolor="#e0e0e0", borderwidth=1,
                    itemsizing="constant",
                    x=0.99, xanchor="right", y=0.99, yanchor="top"),
        title=dict(text=title, x=0.01, xanchor="left", font=dict(size=11)),
        # Hash slice set so camera resets when slice filter changes.
        uirevision=f"merfish_main::{','.join(sorted(slices))}",
    )
    return fig


def _robust_range(values):
    vals = np.asarray(values, dtype=float)
    vals = vals[np.isfinite(vals)]
    if len(vals) == 0:
        return 0.0, 1.0
    lo, hi = np.nanpercentile(vals, [2, 98])
    if lo == hi:
        lo, hi = float(np.nanmin(vals)), float(np.nanmax(vals))
    if lo == hi:
        hi = lo + 1.0
    return float(lo), float(hi)


def _raw_slice_ranges(x, y):
    xlo, xhi = _robust_range(x)
    ylo, yhi = _robust_range(y)
    xpad = max(40.0, (xhi - xlo) * 0.08)
    ypad = max(40.0, (yhi - ylo) * 0.08)
    return (xlo - xpad, xhi + xpad), (yhi + ypad, ylo - ypad)


def render_merfish_companion_view(
    *, color_mode: str, gene_a: str, gene_b: str, gene_set_text: str,
    point_size: float, opacity: float, log_xform: bool,
    focus_labels: list[str], store: SelectionStore | None = None,
) -> go.Figure:
    """Compact slice-aware MERFISH companion for the atlas canvas."""
    from .plots import make_coexpression_colors
    store = store or shared_store()

    merfish = _load_merfish()
    if merfish is None:
        fig = go.Figure()
        fig.update_layout(
            annotations=[dict(text="MERFISH unavailable", x=0.5, y=0.5,
                              xref="paper", yref="paper", showarrow=False)],
            template="plotly_white", height=ATLAS_PLOT_HEIGHT,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        return fig

    obs = merfish.obs.copy()
    keep_mask = obs["slice_keep"].astype(bool).to_numpy()
    if keep_mask.sum() == 0:
        keep_mask = np.ones(len(obs), dtype=bool)
    obs = obs[keep_mask]
    slices = sorted(
        obs["sample"].dropna().unique().tolist(),
        key=lambda s: obs.loc[obs["sample"] == s, "ap_ord"].iloc[0]
        if "ap_ord" in obs.columns else s,
    )
    # Companion view always uses Allen CCF vector contours + cells
    # transformed into CCF space via per-slice anatomical landmarks
    # (Sox6 -> SNc, Calb1 -> VTA). The legacy Vizgen-plate PNG path is
    # retired (pixelated, no labels).
    use_vizgen_plates = False
    coords = _transform_cells_to_ccf_pooled(merfish, keep_mask)
    ap_by_slice = {
        s: obs.loc[obs["sample"] == s, "ap_ord"].iloc[0]
        for s in slices
    }

    # Default cluster column follows the cross-tab grouping selector
    # (Gaertner → predicted_subtype, Yaghmaeian → predicted_NBH if present,
    # K-means → km29 if present). Family / Sample modes override.
    label_col = _merfish_label_col(obs, store.grouping)
    palette_mode = color_mode
    if color_mode == "Family":
        label_col = "predicted_family"
    elif color_mode == "Sample":
        label_col = "sample"
    labels = obs[label_col].astype(str).fillna("NA").to_numpy(dtype=str)
    subtype_labels = obs["predicted_subtype"].astype(str).fillna("NA").to_numpy(dtype=str)
    samples = obs["sample"].astype(str).fillna("NA").to_numpy(dtype=str)
    focus = set(focus_labels or [])
    title_suffix = ""

    overlay = store.merfish_overlay
    color_values = None
    rgb_colors = None
    color_label = ""
    colorscale = "Viridis"
    badge = ""

    if overlay is not None:
        try:
            ov = overlay.reindex(obs.index).to_numpy(dtype=float)
        except Exception:
            ov = None
        if ov is not None and np.isfinite(ov).any():
            color_values = ov
            color_label = store.overlay_label or "Program"
            colorscale = "RdBu_r"
            title_suffix = color_label
            badge = "program"

    if color_values is None and rgb_colors is None and color_mode == "Gene" and gene_a:
        vec = _get_merfish_gene_vector(gene_a.strip(), log_xform)
        if vec is not None:
            color_values = vec[keep_mask]
            color_label = f"{gene_a} (imputed lognorm)"
            colorscale = "Viridis"
            title_suffix = color_label
            badge = "gene"

    if color_values is None and rgb_colors is None and color_mode == "Gene Set":
        vec, matched = _get_merfish_gene_set_score(gene_set_text, log_xform)
        if vec is not None:
            color_values = vec[keep_mask]
            color_label = f"Gene set ({len(matched)})"
            colorscale = "RdBu_r"
            title_suffix = color_label
            badge = "gene set"

    if color_values is None and rgb_colors is None and color_mode == "Co-expression":
        va = _get_merfish_gene_vector(gene_a.strip(), False) if gene_a else None
        vb = _get_merfish_gene_vector(gene_b.strip(), False) if gene_b else None
        if va is not None and vb is not None:
            rgb_colors = make_coexpression_colors(
                va[keep_mask], vb[keep_mask], log_xform=False)
            color_label = f"{gene_a} x {gene_b}"
            title_suffix = color_label
            badge = "co-expression"

    titles = [
        f"order {ap_by_slice[s]} · {s} · n={(obs['sample'] == s).sum():,}"
        for s in slices
    ]
    fig = make_subplots(
        rows=len(slices),
        cols=1,
        subplot_titles=titles,
        vertical_spacing=0.035,
        shared_xaxes=False,
        shared_yaxes=False,
    )
    hover = np.char.add(
        np.char.add(np.char.add("subtype: ", subtype_labels),
                    np.char.add("<br>slice: ", samples)),
        np.char.add("<br>AP: ", obs["ap_ord"].astype(str).to_numpy(dtype=str)),
    )

    lo, hi = _robust_range(color_values) if color_values is not None else (None, None)
    # Shared CCF axis range so every per-slice plate is rendered at the
    # same scale (no per-slice zoom artifacts).
    atlas_contours = _load_atlas_contours()
    shared_x_range, shared_y_range = _ccf_axis_ranges(atlas_contours)

    for i, sl in enumerate(slices, start=1):
        m_slice = (samples == sl)
        slice_xy = coords[m_slice]
        ap_ord = ap_by_slice[sl]
        x_range, y_range = shared_x_range, shared_y_range
        _add_atlas_contours_to_facet(fig, slice_id=sl, row=i, col=1,
                                       show_labels=True)

        if color_values is not None:
            fig.add_trace(go.Scattergl(
                x=coords[m_slice, 0], y=coords[m_slice, 1],
                mode="markers",
                marker=dict(
                    size=max(2.0, point_size * 4.0),
                    color=color_values[m_slice],
                    colorscale=colorscale,
                    cmin=lo,
                    cmax=hi,
                    opacity=opacity,
                    line_width=0,
                    showscale=False,
                ),
                text=hover[m_slice],
                hovertemplate="%{text}<br>value: %{marker.color:.3f}<extra></extra>",
                showlegend=False,
            ), row=i, col=1)
        elif rgb_colors is not None:
            fig.add_trace(go.Scattergl(
                x=coords[m_slice, 0], y=coords[m_slice, 1],
                mode="markers",
                marker=dict(size=max(2.0, point_size * 4.0), color=np.asarray(rgb_colors)[m_slice],
                            opacity=opacity, line_width=0),
                text=hover[m_slice],
                hovertemplate="%{text}<extra></extra>",
                showlegend=False,
            ), row=i, col=1)
        else:
            sub_labels = labels[m_slice]
            subtypes = subtype_labels[m_slice]
            for lbl in sorted(np.unique(sub_labels).tolist()):
                m_label = sub_labels == lbl
                op = opacity
                if focus and lbl not in focus and not np.any(np.isin(subtypes[m_label], list(focus))):
                    op = max(0.08, opacity * 0.18)
                xy = coords[m_slice]
                fig.add_trace(go.Scattergl(
                    x=xy[m_label, 0], y=xy[m_label, 1],
                    mode="markers",
                    marker=dict(size=max(2.0, point_size * 4.0),
                                color=_color_for_label(lbl, palette_mode),
                                opacity=op, line_width=0),
                    name=str(lbl),
                    text=hover[m_slice][m_label],
                    hovertemplate="%{text}<extra></extra>",
                    showlegend=False,
                ), row=i, col=1)
            title_suffix = color_mode

        fig.update_xaxes(range=x_range, showgrid=False, zeroline=False,
                         showticklabels=False, row=i, col=1)
        fig.update_yaxes(range=y_range, showgrid=False, zeroline=False,
                         showticklabels=False, row=i, col=1)

    if focus:
        title_suffix = f"{title_suffix} | focus: {', '.join(sorted(focus)[:3])}"
    if badge:
        title_suffix = f"{title_suffix} | {badge}"

    # If coexpression mode is active, add explicit categorical legend
    # entries for the R/B/M palette so users can read which channel is
    # which. Plotly auto-hides RGB-array scatters from the legend.
    if rgb_colors is not None:
        _add_coexpression_legend(fig, gene_a, gene_b)

    fig.update_layout(
        template="plotly_white",
        font=dict(family=PLOTLY_FONT),
        height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=12, r=8, t=50, b=14),
        title=dict(text=f"<b>{'MERFISH Vizgen plates' if use_vizgen_plates else 'MERFISH anatomical plates'}</b> · {title_suffix}",
                   x=0.02, xanchor="left", font=dict(size=12)),
        legend=dict(font=dict(size=9), bgcolor="rgba(255,255,255,0.86)",
                    bordercolor="#e0e0e0", borderwidth=1,
                    orientation="v"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        uirevision="merfish_companion",
    )
    fig.update_annotations(font=dict(size=10), x=0.01, xanchor="left")
    return fig


def render_merfish_pooled_view(
    *, color_mode: str, gene_a: str, gene_b: str, gene_set_text: str,
    point_size: float, opacity: float, log_xform: bool,
    focus_labels: list[str], store: SelectionStore | None = None,
    slice_filter: list[str] | None = None,
    show_backdrop: bool = True,
) -> go.Figure:
    """Single-canvas MERFISH view with all kept slices pooled together."""
    from .plots import make_coexpression_colors
    store = store or shared_store()

    merfish = _load_merfish()
    if merfish is None:
        fig = go.Figure()
        fig.update_layout(
            annotations=[dict(text="MERFISH unavailable", x=0.5, y=0.5,
                              xref="paper", yref="paper", showarrow=False)],
            template="plotly_white", height=ATLAS_PLOT_HEIGHT,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        )
        return fig

    obs = merfish.obs.copy()
    keep_mask = obs["slice_keep"].astype(bool).to_numpy()
    if keep_mask.sum() == 0:
        keep_mask = np.ones(len(obs), dtype=bool)
    # Sidebar slice filter: intersect with bilateral-symmetry keep mask.
    if slice_filter:
        keep_mask &= obs["sample"].astype(str).isin(list(slice_filter)).to_numpy()
        if keep_mask.sum() == 0:
            # Empty selection → fall back to full keep set rather than rendering nothing.
            keep_mask = obs["slice_keep"].astype(bool).to_numpy()
    # Tree-node click → hard filter MERFISH the same way the snRNA UMAP
    # is filtered (snRNA uses `mask &= tree_mask` in callbacks.py).
    subset_mask = _merfish_subtype_subset_mask(
        obs, getattr(store, "subtype_subset", None), store.grouping,
    )
    if subset_mask is not None:
        combined = keep_mask & subset_mask
        if combined.any():
            keep_mask = combined
    obs = obs[keep_mask]
    samples = obs["sample"].astype(str).fillna("NA").to_numpy(dtype=str)
    slices = sorted(
        obs["sample"].dropna().unique().tolist(),
        key=lambda s: obs.loc[obs["sample"] == s, "ap_ord"].iloc[0]
        if "ap_ord" in obs.columns else s,
    )

    # Transform cells INTO Allen CCF microns via per-slice anatomical
    # landmark fit (Sox6 cells <-> SNc centroid, Calb1 cells <-> VTA centroid).
    # `return_fits=True` so we can replay the same per-slice transforms on
    # the non-DA backdrop cells below.
    coords, _ccf_fits, _ccf_med_fit = _transform_cells_to_ccf_pooled(
        merfish, keep_mask, return_fits=True,
    )

    # Default cluster column follows the cross-tab grouping selector.
    label_col = _merfish_label_col(obs, store.grouping)
    palette_mode = color_mode
    if color_mode == "Family":
        label_col = "predicted_family"
    elif color_mode == "Sample":
        label_col = "sample"
    labels = obs[label_col].astype(str).fillna("NA").to_numpy(dtype=str)
    subtype_labels = obs["predicted_subtype"].astype(str).fillna("NA").to_numpy(dtype=str)
    focus = set(focus_labels or [])

    overlay = store.merfish_overlay
    color_values = None
    rgb_colors = None
    color_label = ""
    colorscale = "Viridis"
    badge = ""

    if overlay is not None:
        try:
            ov = overlay.reindex(obs.index).to_numpy(dtype=float)
        except Exception:
            ov = None
        if ov is not None and np.isfinite(ov).any():
            color_values = ov
            color_label = store.overlay_label or "Program"
            colorscale = "RdBu_r"
            badge = "program"

    if color_values is None and rgb_colors is None and color_mode == "Gene" and gene_a:
        vec = _get_merfish_gene_vector(gene_a.strip(), log_xform)
        if vec is not None:
            color_values = vec[keep_mask]
            color_label = f"{gene_a} (imputed lognorm)"
            colorscale = "Viridis"
            badge = "gene"

    if color_values is None and rgb_colors is None and color_mode == "Gene Set":
        vec, matched = _get_merfish_gene_set_score(gene_set_text, log_xform)
        if vec is not None:
            color_values = vec[keep_mask]
            color_label = f"Gene set ({len(matched)})"
            colorscale = "RdBu_r"
            badge = "gene set"

    if color_values is None and rgb_colors is None and color_mode == "Co-expression":
        va = _get_merfish_gene_vector(gene_a.strip(), False) if gene_a else None
        vb = _get_merfish_gene_vector(gene_b.strip(), False) if gene_b else None
        if va is not None and vb is not None:
            rgb_colors = make_coexpression_colors(
                va[keep_mask], vb[keep_mask], log_xform=False)
            color_label = f"{gene_a} x {gene_b}"
            badge = "co-expression"

    fig = go.Figure()
    # Vector atlas contours backdrop. For the pooled view we draw a single
    # representative slice's atlas (the middle AP), since cells from every
    # slice have already been translated into one CCF frame above. Drawing
    # all 5 contour sets stacked produces visual noise without adding info.
    atlas_contours = _load_atlas_contours()
    rep_slice = "slicec" if "slicec" in atlas_contours else next(
        iter(atlas_contours), None)
    if rep_slice is not None:
        _add_atlas_contours_to_single_fig(
            fig, slice_id=rep_slice, show_labels=True)
    x_range, y_range = _ccf_axis_ranges(atlas_contours)

    # Non-DA cellpose backdrop — attached as a Plotly layout-image rather
    # than a data trace. The image is a cached, full-resolution raster
    # (one PNG per slice, ~575k pts total, rasterized once at first
    # render) embedded as a base64 data URL. Subsequent renders re-ship
    # zero backdrop bytes — Plotly's diff compares the data-URL string
    # and skips re-transmit when unchanged. This is what makes
    # interactions feel instant even with full-density context.
    if show_backdrop:
        slices_to_show = sorted(set(samples.tolist()))
        for sl in slices_to_show:
            raster = _get_backdrop_raster(sl, merfish)
            if raster is None:
                continue
            data_url, bounds = raster
            fig.add_layout_image(dict(
                source=data_url,
                xref="x", yref="y",
                x=bounds["x0"], y=bounds["y1"],
                sizex=bounds["x1"] - bounds["x0"],
                sizey=bounds["y1"] - bounds["y0"],
                sizing="stretch",
                layer="below",
                opacity=1.0,
            ))

    hover = np.char.add(
        np.char.add(np.char.add("subtype: ", subtype_labels),
                    np.char.add("<br>slice: ", samples)),
        np.char.add("<br>AP: ", obs["ap_ord"].astype(str).to_numpy(dtype=str)),
    )

    if color_values is not None:
        lo, hi = _robust_range(color_values)
        fig.add_trace(go.Scattergl(
            x=coords[:, 0], y=coords[:, 1],
            mode="markers",
            marker=dict(
                size=max(2.0, point_size * 4.0),
                color=color_values,
                colorscale=colorscale,
                cmin=lo,
                cmax=hi,
                opacity=opacity,
                line_width=0,
                showscale=True,
                colorbar=dict(title=color_label, thickness=12, len=0.78,
                              y=0.5, yanchor="middle",
                              yref="container"),
            ),
            text=hover,
            hovertemplate="%{text}<br>value: %{marker.color:.3f}<extra></extra>",
            name=color_label,
            showlegend=False,
        ))
    elif rgb_colors is not None:
        fig.add_trace(go.Scattergl(
            x=coords[:, 0], y=coords[:, 1],
            mode="markers",
            marker=dict(size=max(2.0, point_size * 4.0),
                        color=np.asarray(rgb_colors), opacity=opacity,
                        line_width=0),
            text=hover,
            hovertemplate="%{text}<extra></extra>",
            name=color_label,
            showlegend=False,
        ))
        _add_coexpression_legend(fig, gene_a, gene_b)
    else:
        for lbl in sorted(np.unique(labels).tolist()):
            m_label = labels == lbl
            op = opacity
            if focus and lbl not in focus and not np.any(np.isin(subtype_labels[m_label], list(focus))):
                op = max(0.08, opacity * 0.18)
            fig.add_trace(go.Scattergl(
                x=coords[m_label, 0], y=coords[m_label, 1],
                mode="markers",
                marker=dict(size=max(2.0, point_size * 4.0),
                            color=_color_for_label(lbl, palette_mode),
                            opacity=op, line_width=0),
                name=f"{lbl} ({int(m_label.sum()):,})",
                text=hover[m_label],
                hovertemplate="%{text}<extra></extra>",
                showlegend=True,
            ))
        color_label = color_mode

    title_bits = [
        "<b>MERFISH pooled view</b>",
        f"{int(len(obs)):,} DA cells",
        f"{len(slices)} slices aligned",
        "Allen CCF regions",
        f"color: {color_label or color_mode}",
    ]
    if focus:
        title_bits.append(f"focus: {', '.join(sorted(focus)[:3])}")
    if badge:
        title_bits.append(badge)

    fig.update_layout(
        template="plotly_white",
        font=dict(family=PLOTLY_FONT),
        height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=12, r=70, t=44, b=12),
        title=dict(text=" · ".join(title_bits), x=0.015, xanchor="left",
                   font=dict(size=13)),
        legend=dict(font=dict(size=9), bgcolor="rgba(255,255,255,0.86)",
                    bordercolor="#e0e0e0", borderwidth=1,
                    itemsizing="constant"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        # Hash the active slice set into uirevision so the camera auto-fits
        # when the user changes the slice filter (zoom stays put for gene
        # / color / grouping swaps because those don't change the data
        # bounds).
        uirevision=f"merfish_pooled_view::{','.join(sorted(slices))}",
    )
    fig.update_xaxes(range=x_range, showgrid=False, zeroline=False,
                     showticklabels=False, scaleanchor="y", scaleratio=1)
    fig.update_yaxes(range=y_range, showgrid=False, zeroline=False,
                     showticklabels=False)
    return fig


def render_legend_figure(entries, hidden=None, title="Cluster"):
    """Clickable vertical legend as a Plotly figure. One row per category
    (swatch + label + count); rows whose label is in `hidden` render greyed
    with a strikethrough. Each row carries its label as customdata so a click
    handler can toggle it. Used as the single shared legend in Shared mode so
    one click hides/shows a subtype in BOTH the UMAP and the MERFISH view."""
    hidden = hidden or set()
    fig = go.Figure()
    n = max(len(entries), 1)
    for i, (lbl, color, count) in enumerate(entries):
        y = n - i
        off = str(lbl) in hidden
        fig.add_trace(go.Scatter(
            x=[0], y=[y], mode="markers",
            marker=dict(size=12, color=("#cfd4da" if off else color),
                        line=dict(width=1, color="white")),
            customdata=[str(lbl)],
            hovertext=[f"{lbl} — click to {'show' if off else 'hide'}"],
            hovertemplate="%{hovertext}<extra></extra>", showlegend=False))
        txt = (f"<span style='color:#b0b0b0'><s>{lbl}</s></span>" if off
               else f"{lbl} <span style='color:#9aa'>({count:,})</span>")
        fig.add_trace(go.Scatter(
            x=[0.18], y=[y], mode="text", text=[txt],
            textposition="middle right", textfont=dict(size=11),
            customdata=[str(lbl)], hoverinfo="skip", showlegend=False))
    fig.update_layout(
        template="plotly_white", height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=8, r=8, t=26, b=8),
        title=dict(text=f"<span style='font-size:10px;color:#718096'>"
                        f"{title.upper()} · click to toggle</span>",
                   x=0.0, xanchor="left"),
        xaxis=dict(visible=False, range=[-0.2, 3.2], fixedrange=True),
        yaxis=dict(visible=False, range=[0.2, n + 1], fixedrange=True),
        # Bordered box around the legend (like the native Plotly legend frame).
        shapes=[dict(type="rect", xref="paper", yref="paper",
                     x0=0, y0=0, x1=1, y1=1,
                     line=dict(color="#e0e0e0", width=1),
                     fillcolor="rgba(255,255,255,0.85)", layer="below")],
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def _merfish_population_mask(obs: pd.DataFrame, population: str) -> np.ndarray:
    """Confident (subtype-labelled) subset vs the full Th+ DA population.
    Falls back gracefully if the h5ad predates the `confident` flag."""
    if population == "Full DA" or "confident" not in obs.columns:
        return np.ones(len(obs), dtype=bool)
    return obs["confident"].astype(bool).to_numpy()


def _canonical_slice_coords(merfish, keep_mask, slice_id) -> np.ndarray:
    """Place a slice's cells in the SAME frame as its grey-tissue backdrop.

    The backdrop raster is positioned with the canonical per-slice fit
    (_get_canonical_fits, derived from all bilaterally-symmetric DA cells).
    Re-fitting on a different cell subset (e.g. the Full-DA population) would
    shift the cells off the tissue, so we reuse that exact fit here. Cells and
    tissue then align by construction — no atlas registration involved."""
    cf = _get_canonical_fits(merfish)
    fit = cf["fits"].get(slice_id, cf["med_fit"])
    sp = np.asarray(merfish.obsm["spatial_aligned"])[keep_mask].astype(np.float64)
    flip = PER_SLICE_DV_FLIP.get(slice_id, 1.0)
    if flip != 1.0:
        sp = sp.copy()
        sp[:, 1] *= flip
    return _apply_similarity(sp, fit)


def _zoom_to_coords(coords: np.ndarray, pad: float = 0.15):
    """Centered-SQUARE axis ranges around the cell cloud (robust 1-99 pct).

    The DA band is wide and short; with equal aspect locked, a tight bbox would
    get vertically back-filled with empty brain. Returning a square centered on
    the cells keeps them in the MIDDLE of the view and fills it horizontally,
    regardless of pane aspect."""
    if coords is None or len(coords) == 0:
        return (0.0, 1.0), (0.0, 1.0)
    x, y = coords[:, 0], coords[:, 1]
    # Full extent (not percentiles) so NO cell gets cropped out of view.
    xlo, xhi = float(x.min()), float(x.max())
    ylo, yhi = float(y.min()), float(y.max())
    cx, cy = (xlo + xhi) / 2.0, (ylo + yhi) / 2.0
    half = 0.5 * max((xhi - xlo), (yhi - ylo), 1.0) * (1.0 + pad)
    return (cx - half, cx + half), (cy - half, cy + half)


def _frame_section(coords, bd_bounds, pad: float = 0.04):
    """Range framing the coronal section. When the backdrop image is present
    (the normal case) the frame is the backdrop envelope ALONE — it is the full
    tissue section and always contains every DA cell, so nothing clips. Crucially
    this makes the frame a pure function of the SLICE: it does NOT depend on which
    DA cells happen to be drawn (Subtype vs Gene mode show different cell sets),
    so switching color mode or gene no longer re-fits the view and makes the
    brain jump vertically. Only when there is no backdrop do we fall back to
    framing the cells themselves. The caller locks equal aspect with scaleanchor,
    which only ever expands the shorter dimension to fill the pane (never clips)."""
    if bd_bounds is not None:
        xlo, xhi = float(bd_bounds["x0"]), float(bd_bounds["x1"])
        ylo, yhi = float(bd_bounds["y0"]), float(bd_bounds["y1"])
    else:
        xlo, xhi = float(coords[:, 0].min()), float(coords[:, 0].max())
        ylo, yhi = float(coords[:, 1].min()), float(coords[:, 1].max())
    xpad = (xhi - xlo) * pad or 1.0
    ypad = (yhi - ylo) * pad or 1.0
    return (xlo - xpad, xhi + xpad), (ylo - ypad, yhi + ypad)


def _section_bounds(coords, bd_bounds=None):
    arr = np.asarray(coords, dtype=float) if coords is not None else np.empty((0, 2))
    bounds = []
    if arr.ndim == 2 and arr.shape[0] and arr.shape[1] >= 2:
        finite = np.isfinite(arr[:, 0]) & np.isfinite(arr[:, 1])
        if finite.any():
            bounds.append((
                float(arr[finite, 0].min()),
                float(arr[finite, 0].max()),
                float(arr[finite, 1].min()),
                float(arr[finite, 1].max()),
            ))
    if bd_bounds is not None:
        bounds.append((
            float(bd_bounds["x0"]),
            float(bd_bounds["x1"]),
            float(bd_bounds["y0"]),
            float(bd_bounds["y1"]),
        ))
    if not bounds:
        return 0.0, 1.0, 0.0, 1.0
    return (
        min(b[0] for b in bounds),
        max(b[1] for b in bounds),
        min(b[2] for b in bounds),
        max(b[3] for b in bounds),
    )


def _square_frame_side(coords, bd_bounds=None, pad: float = 0.04) -> float:
    xlo, xhi, ylo, yhi = _section_bounds(coords, bd_bounds)
    return max(xhi - xlo, yhi - ylo, 1.0) * (1.0 + 2.0 * pad)


def _square_frame_section(coords, bd_bounds=None, pad: float = 0.04,
                          side: float | None = None):
    """Square section frame for compact MERFISH panels.

    Plotly equal-aspect axes can visually shrink rectangular ranges inside
    subplot domains. Supplying square ranges keeps each mini-panel canvas the
    same size while still centering on the drawn slice.
    """
    xlo, xhi, ylo, yhi = _section_bounds(coords, bd_bounds)
    needed = _square_frame_side(coords, bd_bounds, pad=pad)
    side = max(float(side) if side is not None else needed, needed)
    cx, cy = (xlo + xhi) / 2.0, (ylo + yhi) / 2.0
    half = side / 2.0
    return (cx - half, cx + half), (cy - half, cy + half)


def render_merfish_single_slice(
    *, slice_id: str, population: str, color_mode: str,
    gene_a: str, gene_b: str, gene_set_text: str, expr_source: str,
    point_size: float, opacity: float, log_xform: bool,
    focus_labels: list[str], store: SelectionStore | None = None,
    show_backdrop: bool = True, show_legend: bool = True,
    gene_colorscale=None, scdrs_map=None, scdrs_label="",
    legend_sink: list | None = None, hidden_labels=None,
) -> go.Figure:
    """One slice at a time. A single coronal section's DA cells are drawn over
    the real grey-tissue backdrop (all non-DA MERSCOPE cells) in a shared
    frame, zoomed to the cells. No synthetic atlas plate — cells and tissue
    are both real and co-registered by construction. A gene can be shown as
    CCA-imputed (.X) or, for real panel probes, as the measured MERSCOPE
    counts (layers['measured'])."""
    from .plots import make_coexpression_colors
    store = store or shared_store()

    merfish = _load_merfish()
    if merfish is None:
        fig = go.Figure()
        fig.update_layout(
            annotations=[dict(text="MERFISH unavailable", x=0.5, y=0.5,
                              xref="paper", yref="paper", showarrow=False)],
            template="plotly_white", height=ATLAS_PLOT_HEIGHT,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        return fig

    obs_all = merfish.obs
    samples_all = obs_all["sample"].astype(str).to_numpy()
    # Resolve slice: honor the request, else first by AP order.
    avail = sorted(
        np.unique(samples_all).tolist(),
        key=lambda s: obs_all.loc[obs_all["sample"] == s, "ap_ord"].iloc[0]
        if "ap_ord" in obs_all.columns else s)
    if slice_id not in avail:
        slice_id = avail[0] if avail else None

    keep_mask = (samples_all == slice_id)
    keep_mask &= _merfish_population_mask(obs_all, population)
    # Tree-node / DE cross-link hard-filter (same as pooled view).
    subset_mask = _merfish_subtype_subset_mask(
        obs_all, getattr(store, "subtype_subset", None), store.grouping)
    if subset_mask is not None and (keep_mask & subset_mask).any():
        keep_mask = keep_mask & subset_mask

    if keep_mask.sum() == 0:
        fig = go.Figure()
        fig.update_layout(
            annotations=[dict(
                text=f"No cells in {slice_id} for this selection",
                x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)],
            template="plotly_white", height=ATLAS_PLOT_HEIGHT,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        return fig

    obs = obs_all[keep_mask]
    # Same fit as the grey backdrop → cells sit on the tissue exactly.
    coords = _canonical_slice_coords(merfish, keep_mask, slice_id)

    label_col = _merfish_label_col(obs, store.grouping)
    # Does MERFISH carry per-cell labels for this grouping? Gaertner always
    # (predicted_subtype); Yaghmaeian / Consensus only once predicted_NBH / km29
    # are added to the MERFISH obs. When absent, Cluster-mode spatial cells are
    # drawn grey (the snRNA UMAP still colours by it; the legend reflects snRNA).
    grouping_native = (
        store.grouping == "gaertner"
        or (store.grouping == "yaghmaeian" and "predicted_NBH" in obs.columns)
        or (store.grouping == "kmeans" and "km29" in obs.columns))
    palette_mode = color_mode
    if color_mode == "Family":
        label_col = "predicted_family"
    elif color_mode == "Sample":
        label_col = "sample"
    labels = obs[label_col].astype(str).fillna("NA").to_numpy(dtype=str)
    subtype_labels = obs["predicted_subtype"].astype(str).fillna(
        "NA").to_numpy(dtype=str)
    focus = set(focus_labels or [])

    color_values = None
    rgb_colors = None
    color_label = ""
    colorscale = "Viridis"
    badge = ""

    # ---- measured vs imputed resolution for the gene channels ----
    is_panel_a = _merfish_gene_is_measured(gene_a.strip()) if gene_a else False
    use_measured = (expr_source == "Measured")

    def _gene_vec(g, allow_fallback=True):
        """Per-cell vector for gene g honoring the measured/imputed toggle.
        Measured is only available for panel probes. With allow_fallback the
        single-gene plot falls back to imputed so it still renders (the badge
        tells the user). For multi-gene combinations (gene set, co-expression)
        the caller passes allow_fallback=False so non-panel genes return None
        and are dropped rather than mixing measured log1p-counts with imputed
        CCA-lognorm (incompatible units)."""
        src = "measured" if (use_measured and _merfish_gene_is_measured(g)) else "imputed"
        v = _get_merfish_gene_vector(g.strip(), log_xform, source=src)
        if v is None and src == "measured" and allow_fallback:
            v = _get_merfish_gene_vector(g.strip(), log_xform, source="imputed")
        return v

    if color_mode == "Gene" and gene_a:
        vec = _gene_vec(gene_a)
        if vec is not None:
            color_values = vec[keep_mask]
            shown_measured = use_measured and is_panel_a
            color_label = (f"{gene_a} (measured counts, log1p)" if shown_measured
                           else f"{gene_a} (imputed lognorm)")
            # Match the UMAP's (user-chosen) gene colorscale so Shared view
            # reads as one consistent map.
            colorscale = gene_colorscale or GENE_COLORSCALE
            badge = "measured" if shown_measured else "imputed"
    elif color_mode == "Gene Set":
        genes = [g.strip() for g in (gene_set_text or "").split(",") if g.strip()]
        # In measured mode, drop non-panel genes rather than mixing measured
        # log1p-counts with imputed lognorm (incompatible scales).
        vecs = [_gene_vec(g, allow_fallback=not use_measured) for g in genes]
        vecs = [v for v in vecs if v is not None]
        if len(vecs) >= 2:
            color_values = np.vstack(vecs).mean(axis=0)[keep_mask]
            color_label = (f"Gene set ({len(vecs)}/{len(genes)} measured)"
                           if use_measured else f"Gene set ({len(vecs)})")
            colorscale = "RdBu_r"
            badge = "gene set"
    elif color_mode == "Co-expression":
        # In measured mode, if either gene is non-panel, fall back the WHOLE
        # pair to imputed rather than mixing measured + imputed scales.
        pair_measured = use_measured and bool(gene_a) and bool(gene_b) and (
            _merfish_gene_is_measured(gene_a)
            and _merfish_gene_is_measured(gene_b))
        if use_measured and not pair_measured:
            # Mixed/non-panel pair: use imputed for BOTH genes so the channels
            # share one scale.
            va = _get_merfish_gene_vector(gene_a.strip(), log_xform,
                                          source="imputed") if gene_a else None
            vb = _get_merfish_gene_vector(gene_b.strip(), log_xform,
                                          source="imputed") if gene_b else None
        else:
            va = _gene_vec(gene_a) if gene_a else None
            vb = _gene_vec(gene_b) if gene_b else None
        if va is not None and vb is not None:
            rgb_colors = make_coexpression_colors(
                va[keep_mask], vb[keep_mask], log_xform=False)
            color_label = f"{gene_a} x {gene_b}"
            badge = "co-expression"
    elif color_mode == "scDRS" and scdrs_map:
        # MERFISH cells carry no per-cell scDRS score (it's an snRNA-derived
        # disease-relevance metric). So we color each spatial cell by ITS
        # SUBTYPE's mean snRNA scDRS — a spatial trait-enrichment proxy that
        # lets the disease signal be read on the section. Cells whose subtype
        # has no score map to NaN (drawn neutral).
        color_values = np.array(
            [scdrs_map.get(s, np.nan) for s in subtype_labels], dtype=float)
        color_label = scdrs_label or "scDRS (subtype mean)"
        colorscale = "RdBu_r"
        badge = "scDRS · subtype mean (snRNA)"

    fig = go.Figure()
    # Grey tissue backdrop = real non-DA MERSCOPE cells, positioned by the same
    # canonical fit. No synthetic atlas plate (it never registers perfectly and
    # only muddies the read).
    has_backdrop = False
    bd_bounds = None
    if show_backdrop:
        raster = _get_backdrop_raster(slice_id, merfish)
        if raster is not None:
            data_url, bd_bounds = raster
            fig.add_layout_image(dict(
                source=data_url, xref="x", yref="y",
                x=bd_bounds["x0"], y=bd_bounds["y1"],
                sizex=bd_bounds["x1"] - bd_bounds["x0"],
                sizey=bd_bounds["y1"] - bd_bounds["y0"],
                sizing="stretch", layer="below", opacity=0.9))
            has_backdrop = True
    # Frame to the SHARED envelope across all sections (not this slice's own
    # bounds) so stepping rostral↔caudal keeps the brain at exactly the same
    # scale and position — no reframe "jump". Falls back to the per-slice bounds
    # only if the shared envelope can't be built.
    _env = _shared_section_envelope(merfish, avail)
    x_range, y_range = _frame_section(coords, _env if _env is not None else bd_bounds,
                                      pad=0.04)
    msz = max(4.0, point_size * 5.0)

    hover = np.char.add(
        np.char.add("subtype: ", subtype_labels),
        np.char.add("<br>slice: ", obs["sample"].astype(str).to_numpy(dtype=str)))

    if color_values is not None:
        lo, hi = _robust_range(color_values)
        # Short colorbar title (gene only) pinned to the far right so the long
        # "(imputed lognorm)" suffix doesn't shove the colorbar inward. The
        # full label stays in the plot title.
        cbar_title = gene_a.strip() if (color_mode == "Gene" and gene_a) \
            else color_label
        fig.add_trace(go.Scattergl(
            x=coords[:, 0], y=coords[:, 1], mode="markers",
            marker=dict(size=msz, color=color_values,
                        colorscale=colorscale, cmin=lo, cmax=hi, opacity=opacity,
                        line_width=0, showscale=True,
                        colorbar=dict(
                            title=dict(text=cbar_title, side="right"),
                            thickness=12, len=0.78, x=1.0, xanchor="left",
                            xpad=2, y=0.5, yanchor="middle",
                            yref="container")),
            text=hover,
            hovertemplate="%{text}<br>value: %{marker.color:.3f}<extra></extra>",
            showlegend=False))
    elif rgb_colors is not None:
        fig.add_trace(go.Scattergl(
            x=coords[:, 0], y=coords[:, 1], mode="markers",
            marker=dict(size=msz,
                        color=np.asarray(rgb_colors), opacity=opacity, line_width=0),
            text=hover, hovertemplate="%{text}<extra></extra>", showlegend=False))
        # Native Plotly legend stubs remeasure the plot box during Plotly.react.
        # The fixed right rail owns legends here, so keep this canvas trace-stable.
    elif color_mode == "Cluster" and not grouping_native:
        # No MERFISH labels for this grouping yet -> draw all DA cells grey.
        fig.add_trace(go.Scattergl(
            x=coords[:, 0], y=coords[:, 1], mode="markers",
            marker=dict(size=msz, color="#c7ccd4", opacity=opacity,
                        line_width=0),
            text=hover, hovertemplate="%{text}<extra></extra>",
            showlegend=False))
        color_label = color_mode
    else:
        _hidden = set(hidden_labels or ())
        for lbl in sorted(np.unique(labels).tolist()):
            if lbl in _hidden:          # legend click hid this subtype
                continue
            m_label = labels == lbl
            op = opacity
            if focus and lbl not in focus and not np.any(
                    np.isin(subtype_labels[m_label], list(focus))):
                op = max(0.08, opacity * 0.18)
            fig.add_trace(go.Scattergl(
                x=coords[m_label, 0], y=coords[m_label, 1], mode="markers",
                marker=dict(size=msz,
                            color=_color_for_label(lbl, palette_mode),
                            opacity=op, line_width=0),
                name=f"{lbl} ({int(m_label.sum()):,})",
                text=hover[m_label], hovertemplate="%{text}<extra></extra>",
                showlegend=False))   # legend lives OUTSIDE the plot (fixed strip)
        color_label = color_mode

    # Emit the categorical legend OUTSIDE the Plotly figure. Keeping it in the
    # plot's right margin let Plotly's automargin resize the brain whenever the
    # legend width changed (cluster↔gene, or different slices) — the "MERFISH
    # resizes itself" jump. A fixed-width HTML legend strip to the right of the
    # plot (built by the caller from this sink) keeps the plot a constant size,
    # so the brain never moves, and the legend sits cleanly on the right.
    if legend_sink is not None:
        for lbl in sorted(np.unique(labels).tolist()):
            cnt = int((labels == lbl).sum())
            legend_sink.append((str(lbl), _color_for_label(lbl, palette_mode), cnt))

    # No in-plot title (the slice / cell-count live in the scrubber below the
    # section). The only thing we keep INSIDE the plot is a tiny data-provenance
    # tag in the top-left when coloring by a gene — measured vs imputed is a
    # scientific must-have, but it doesn't need a full title bar.
    prov_tag = None
    if color_mode == "Gene" and gene_a:
        if badge == "measured":
            prov_tag = "● measured probe"
        elif is_panel_a:  # imputed shown but a measured version exists
            prov_tag = "● imputed (measured avail.)"
        else:
            prov_tag = "● imputed"

    annotations = []
    if prov_tag:
        annotations.append(dict(
            text=prov_tag, xref="paper", yref="paper", x=0.0, y=1.0,
            xanchor="left", yanchor="top", showarrow=False,
            font=dict(size=10, color="#94a3b8")))

    # The categorical legend is rendered OUTSIDE this figure (see legend_sink),
    # so the plot carries NO Plotly legend — only an optional colorbar in a small
    # constant right margin (r=40). With no in-plot legend there is no automargin
    # to expand the right side, so the brain is the SAME size in every mode and
    # slice (no "MERFISH resizes itself" jump) and fills the pane (no wasted gap).
    fig.update_layout(
        template="plotly_white", font=dict(family=PLOTLY_FONT),
        height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=1, r=40, t=1, b=1, autoexpand=False),
        title=None, annotations=annotations, showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        # Shared frame across slices → uirevision is constant across slices too,
        # so stepping sections never resets zoom/pan (the frame is identical).
        uirevision=f"merfish_single::{population}",
    )
    fig.update_xaxes(range=x_range, showgrid=False, zeroline=False,
                     showticklabels=False, scaleanchor="y", scaleratio=1)
    fig.update_yaxes(range=y_range, showgrid=False, zeroline=False,
                     showticklabels=False)
    return fig


# Note: the per-slice MERFISH companion was removed in favor of a single
# 3-state main-view toggle (UMAP only / Shared / MERFISH only). The pooled
# view is now co-rendered alongside the UMAP and shares the SelectionStore.
# `render_merfish_companion_view` is kept (unreferenced) only so existing
# tests in tests/test_integrated_views.py keep importing cleanly.


def build_spatial_tab(snrna_data, snrna_widgets, snrna_callbacks):
    """Bottom-tab wrapper — renders the main MERFISH view using the SAME
    color/gene/filter widgets as the snRNA UMAP. No duplicate controls."""
    merfish = _load_merfish()
    if merfish is None:
        return pn.Column(pn.pane.Markdown(
            "### MERFISH (Gaertner) — data not found\n"
            "Run `scripts/build_merfish_h5ad.py`."))
    store = shared_store()

    info = pn.pane.Markdown("")
    plot_pane = pn.pane.Plotly(height=820, sizing_mode="stretch_width",
                               config={"displayModeBar": True})
    use_aligned = pn.widgets.Checkbox(
        name="PCA-aligned coordinates (same plane for all slices)",
        value=True)

    def _render(*_evts):
        overlay = store.merfish_overlay
        overlay_label = store.overlay_label
        # Merge sidebar subtype_filter with binary-tree subset from shared store
        subset = list(snrna_widgets["subtype_filter"].value or [])
        if store.subtype_subset:
            subset = list(set(subset) | set(store.subtype_subset)) if subset \
                else list(store.subtype_subset)
        # MERFISH gets its own (smaller-default) point-size slider so the
        # per-slice subplots aren't over-saturated by the UMAP-tuned size.
        merfish_ps = float(
            snrna_widgets.get("merfish_point_size",
                              snrna_widgets["point_size"]).value
        )
        plot_pane.object = render_merfish_main_view(
            color_mode=snrna_widgets["color_mode"].value,
            gene_a=snrna_widgets["gene_input"].value or "",
            gene_set_text=snrna_widgets["gene_set_input"].value or "",
            point_size=merfish_ps,
            opacity=float(snrna_widgets["opacity_slider"].value),
            log_xform=(snrna_widgets["log_transform"].value == "Normalized"),
            snrna_subtype_filter=subset,
            use_aligned=use_aligned.value,
            program_overlay=overlay,
            program_label=overlay_label,
            slice_filter=list(
                snrna_widgets.get("merfish_slice_filter",
                                  pn.widgets.MultiChoice(value=[])).value or []
            ),
            show_backdrop=bool(
                snrna_widgets.get("merfish_show_backdrop",
                                  pn.widgets.Checkbox(value=True)).value
            ),
        )

    for wname in ("color_mode", "gene_input", "log_transform",
                  "subtype_filter", "point_size",
                  "merfish_point_size", "merfish_slice_filter",
                  "merfish_show_backdrop",
                  "opacity_slider"):
        try:
            snrna_widgets[wname].param.watch(_render, "value")
        except Exception:
            pass
    use_aligned.param.watch(_render, "value")
    store.subscribe(_render)
    _render()

    return pn.Column(
        pn.pane.Markdown(
            "### MERFISH (Gaertner + Cameron Oram, 30-Mar-2026)\n"
            "Confident DA cells (Th>0 & Slc6a3>0 in original pipeline; "
            "prediction_score>0.5) with **CCA-imputed expression** for every "
            "snRNA gene (Seurat::TransferData, eLife paper method). Slices "
            "filtered by D'Agostino bilateral-symmetry test (Bonferroni). "
            "PCA-aligned within slice: PC1 = mediolateral, PC2 = dorsoventral."),
        use_aligned,
        plot_pane,
        sizing_mode="stretch_width", min_height=900,
    )


# ===========================================================================
# Binary Tree tab — proper horizontal dendrogram + click-to-color integration
# ===========================================================================
def _init_tree_layout() -> dict:
    return {"node_x": {}, "node_y": {}, "node_label": {}, "node_leaf": {},
            "leaf_count": 0}


def _walk_tree(node, x, depth, x_step, out):
    """Recursive layout helper. ``out`` must be pre-initialized via
    ``_init_tree_layout``; mutated in place."""
    if node["leaf"]:
        nid = node["node_id"]
        out["node_x"][nid] = x
        out["node_y"][nid] = out["leaf_count"]
        out["node_label"][nid] = node["name"]
        out["node_leaf"][nid] = True
        out["leaf_count"] += 1
        return out["leaf_count"] - 1
    child_ys = [_walk_tree(c, x + x_step, depth + 1, x_step, out)
                for c in node["children"]]
    y_mid = (min(child_ys) + max(child_ys)) / 2
    nid = node["node_id"]
    out["node_x"][nid] = x
    out["node_y"][nid] = y_mid
    out["node_label"][nid] = node["name"]
    out["node_leaf"][nid] = False
    return y_mid


def _family_for_label(label: str) -> str | None:
    """Extract family prefix from a leaf label (Sox6:Tafa1 -> Sox6).
    Returns None for labels with no family prefix (kmeans numeric IDs)."""
    s = str(label or "")
    for fam in ("Sox6", "Calb1", "Gad2"):
        if s.startswith(fam + ":") or s.startswith(fam + "_") or s == fam:
            return fam
    return None


def _tree_figure(
    nested,
    leaf_color: dict[str, str],
    leaf_display: dict[str, str],
    leaf_family: dict[str, str] | None = None,
    internal_markers: dict[int, str] | None = None,
    highlight_node: int | None = None,
    leaf_counts: dict[str, int] | None = None,
    show_family_bands: bool = True,
):
    """Render the dendrogram in the published-figure style:
      - family swimlane bands behind each family's leaves (Sox6 / Calb1 /
        Gad2) — soft-tinted backgrounds so each clade is visually scoped
      - branch lines colored by the dominant family in each subtree
        (mixed subtrees fall back to gray)
      - per-leaf UMAP-matched fill color, family-tinted border, leaf circle
        SIZE proportional to log(cells routed) so abundant subtypes pop
      - internal-node DIAMONDS colored by log10(cells routed) on a
        yellow→red colorscale (matches Gaertner panel-1A style); a small
        colorbar legend sits in the top-right
      - small italic gene label next to each internal node, rendered inside
        a white rounded pill so the text reads against busy branch areas
      - family side-labels at the right margin ("Sox6 Family", "Calb1
        Family", "Gad2 Family") spanning each family's leaf span
    """
    layout = _init_tree_layout()
    _walk_tree(nested, x=0.0, depth=0, x_step=1.0, out=layout)
    leaf_xs = [layout["node_x"][nid]
               for nid, lf in layout["node_leaf"].items() if lf]
    n_leaves = len([n for n in layout["node_leaf"].values() if n])
    max_depth = max(leaf_xs) if leaf_xs else 1.0
    fig = go.Figure()

    leaf_family = leaf_family or {}
    leaf_counts = leaf_counts or {}

    # Walk to compute (a) descendant LEAF count per node, (b) descendant
    # CELL count per node (sum of leaf cell-counts; falls back to leaf count
    # when leaf_counts is empty), (c) the SUBTREE FAMILY for each node so
    # the incoming edge is colored by family identity.
    def _count(node):
        if node["leaf"]:
            return 1
        return sum(_count(c) for c in node["children"])
    desc_count: dict[int, int] = {}
    cell_count: dict[int, int] = {}
    subtree_family: dict[int, str | None] = {}

    def _walk_family(node):
        nid = int(node["node_id"])
        if node["leaf"]:
            fam = leaf_family.get(node["name"])
            subtree_family[nid] = fam if fam in ("Sox6", "Calb1", "Gad2") \
                                    else None
            desc_count[nid] = 1
            cell_count[nid] = int(leaf_counts.get(node["name"], 1)) or 1
            return subtree_family[nid]
        seen: set[str | None] = set()
        total_cells = 0
        for c in node["children"]:
            seen.add(_walk_family(c))
            total_cells += cell_count[int(c["node_id"])]
        if len(seen) == 1 and None not in seen:
            subtree_family[nid] = next(iter(seen))
        else:
            subtree_family[nid] = None
        desc_count[nid] = _count(node)
        cell_count[nid] = max(total_cells, 1)
        return subtree_family[nid]
    _walk_family(nested)

    # ---- Family swimlane bands (drawn BELOW edges/markers) ----
    # For each of the 3 families, find the leaf y-range and drop a soft
    # rounded-rect band across the full tree width. This gives each clade
    # a visual scope without competing with the branch colors.
    fam_to_leaf_ys: dict[str, list[float]] = {}
    for nid, is_leaf in layout["node_leaf"].items():
        if not is_leaf:
            continue
        lbl = layout["node_label"][nid]
        display = leaf_display.get(lbl, lbl)
        fam = (_family_for_label(display) or _family_for_label(lbl)
               or leaf_family.get(lbl))
        if fam in ("Sox6", "Calb1", "Gad2"):
            fam_to_leaf_ys.setdefault(fam, []).append(layout["node_y"][nid])

    BAND_BG = {"Sox6":  "rgba(31,119,180,0.05)",
               "Calb1": "rgba(214,39,40,0.05)",
               "Gad2":  "rgba(44,160,44,0.06)",
               "Other": "rgba(148,163,184,0.05)"}
    BAND_EDGE = {"Sox6":  "rgba(31,119,180,0.20)",
                 "Calb1": "rgba(214,39,40,0.20)",
                 "Gad2":  "rgba(44,160,44,0.22)",
                 "Other": "rgba(148,163,184,0.20)"}
    fam_y_range: dict[str, tuple[float, float]] = {}

    def _rounded_rect_path(x0, y0, x1, y1, rx, ry):
        """SVG path for a rounded rectangle in data coords. Uses quadratic
        Bezier corners (Q ctrl_x ctrl_y end_x end_y)."""
        return (
            f"M {x0+rx},{y0} "
            f"L {x1-rx},{y0} "
            f"Q {x1},{y0} {x1},{y0+ry} "
            f"L {x1},{y1-ry} "
            f"Q {x1},{y1} {x1-rx},{y1} "
            f"L {x0+rx},{y1} "
            f"Q {x0},{y1} {x0},{y1-ry} "
            f"L {x0},{y0+ry} "
            f"Q {x0},{y0} {x0+rx},{y0} Z"
        )

    # Compute label-region width in data units so the band covers the
    # text past x=max_depth. Each leaf marker sits at x=max_depth and
    # renders "middle right" text — at 13pt Inter, each char ≈ 0.18
    # data units (calibrated empirically; depends on tree width).
    leaf_label_strs = [
        leaf_display.get(layout["node_label"][nid],
                          layout["node_label"][nid])
        for nid in layout["node_label"]
        if layout["node_leaf"][nid]
    ]
    _max_lbl = max((len(str(s)) for s in leaf_label_strs), default=14)
    _LABEL_PAD = max(3.0, 0.18 * _max_lbl + 0.6)
    band_x0 = -0.35
    band_x1 = max_depth + _LABEL_PAD
    if show_family_bands:
        for fam, ys in fam_to_leaf_ys.items():
            if not ys or len(ys) < 2:
                continue
            ys_sorted = sorted(ys)
            # Draw the band spanning min-to-max of the family's leaves so
            # even when there's a single straggler from another family
            # the band still reads as a family zone.
            y0, y1 = ys_sorted[0] - 0.45, ys_sorted[-1] + 0.45
            fam_y_range[fam] = (y0, y1)
            # Data-coord band: extends past max_depth by `_LABEL_PAD` units
            # so the colored region fully covers each leaf label. xaxis
            # range below is widened to match and the right margin is
            # shrunk so labels render INSIDE the plotting area.
            fig.add_shape(
                type="rect", layer="below",
                xref="x", yref="y",
                x0=band_x0, x1=band_x1,
                y0=y0, y1=y1,
                fillcolor=BAND_BG.get(fam, "rgba(148,163,184,0.05)"),
                line=dict(color=BAND_EDGE.get(fam, "rgba(148,163,184,0.20)"),
                          width=0.6),
            )

    # Edges — color each edge by the CHILD's subtree family (Gaertner only).
    # For K-means / Yaghmaeian (`show_family_bands=False`), use a neutral
    # slate so the tree doesn't lie about family monophyly that the K-means
    # clustering didn't preserve.
    def _draw_edges(node):
        if node["leaf"]:
            return
        px = layout["node_x"][node["node_id"]]
        py = layout["node_y"][node["node_id"]]
        for c in node["children"]:
            cx = layout["node_x"][c["node_id"]]
            cy = layout["node_y"][c["node_id"]]
            if show_family_bands:
                fam = subtree_family.get(int(c["node_id"]))
                if fam:
                    color = FAMILY_COLORS.get(fam, "#475569")
                    width = 3.2
                else:
                    color = "#94a3b8"
                    width = 2.2
            else:
                color = "#64748b"   # neutral slate for non-monophyletic groupings
                width = 2.6
            fig.add_trace(go.Scatter(
                x=[px, px, cx], y=[py, cy, cy],
                mode="lines",
                line=dict(color=color, width=width),
                hoverinfo="skip", showlegend=False,
            ))
            _draw_edges(c)
    _draw_edges(nested)

    leaf_x, leaf_y, leaf_text, leaf_fill, leaf_id, leaf_border, leaf_size = (
        [], [], [], [], [], [], [])
    (inner_x, inner_y, inner_color, inner_id, inner_size,
     inner_marker_text, inner_cells, inner_line_color, inner_line_width) = (
        [], [], [], [], [], [], [], [], [])

    internal_markers = internal_markers or {}

    for nid in layout["node_label"]:
        lbl = layout["node_label"][nid]
        x = layout["node_x"][nid]
        y = layout["node_y"][nid]
        if layout["node_leaf"][nid]:
            leaf_x.append(max_depth); leaf_y.append(y)
            display = leaf_display.get(lbl, lbl)
            leaf_text.append(display)
            fam = _family_for_label(display) or _family_for_label(lbl)
            # Family-colored FILL keeps each leaf visually consistent with
            # its family identity — avoids the "green-filled-red-bordered"
            # mismatch that K-means's random palette produced. Border is a
            # darker shade of the same family color for contrast.
            if fam and fam in FAMILY_COLORS:
                fill_c = FAMILY_COLORS[fam]
                leaf_fill.append(fill_c)
                leaf_border.append(_darken(fill_c, 0.55))
            else:
                fallback = leaf_color.get(lbl, "#888888")
                leaf_fill.append(fallback)
                leaf_border.append("#1a202c")
            leaf_id.append(nid)
            # Leaf circle size scales with log10(cells routed) — abundant
            # subtypes look more prominent. Cap so very-large clusters
            # don't blow up the layout.
            c = max(int(leaf_counts.get(lbl, 1)), 1)
            leaf_size.append(min(28.0, 11.0 + 4.0 * np.log10(c)))
            fig.add_trace(go.Scatter(
                x=[x, max_depth], y=[y, y], mode="lines",
                line=dict(color="rgba(148,163,184,0.45)", width=1.2,
                          dash="dot"),
                hoverinfo="skip", showlegend=False))
        else:
            inner_x.append(x); inner_y.append(y)
            inner_id.append(nid)
            d = max(1, desc_count.get(nid, 1))
            c = max(1, cell_count.get(nid, 1))
            inner_cells.append(c)
            # Diamond size: a touch smaller than the old circles since
            # the diamond shape + color carry more visual weight.
            inner_size.append(13.0 + 1.0 * np.log2(d) +
                              (8.0 if nid == highlight_node else 0.0))
            # Color (numeric) is log10(cells); colormap applied to the
            # whole trace at once.
            inner_color.append(np.log10(c))
            inner_marker_text.append(internal_markers.get(nid, ""))
            # Selected node gets a bright halo border; others stay subtle.
            is_sel = (nid == highlight_node)
            inner_line_color.append("#10b981" if is_sel else "#0f172a")
            inner_line_width.append(3.0 if is_sel else 1.2)

    if inner_x:
        # Internal nodes as diamonds. Color = log10(cells_routed). Mirrors
        # Gaertner panel-1A "Cells Routed (log10)" colorbar style.
        cmin = float(np.log10(max(1, min(cell_count.values()))))
        cmax = float(np.log10(max(1, max(cell_count.values()))))
        fig.add_trace(go.Scatter(
            x=inner_x, y=inner_y, mode="markers",
            marker=dict(
                symbol="diamond",
                size=inner_size,
                color=inner_color,
                colorscale="YlOrRd",
                cmin=cmin, cmax=cmax,
                line=dict(width=inner_line_width, color=inner_line_color),
                colorbar=dict(
                    title=dict(text="Cells routed (log₁₀)",
                               font=dict(size=10, family=PLOTLY_FONT,
                                          color="#475569"),
                               side="top"),
                    orientation="h",
                    thickness=8, len=0.35,
                    x=0.02, y=-0.02,
                    xanchor="left", yanchor="top",
                    tickfont=dict(size=9, family=PLOTLY_FONT,
                                  color="#475569"),
                    outlinewidth=0,
                ),
            ),
            customdata=inner_id,
            hovertemplate=[
                f"<b>node {nid}</b>"
                f"<br>{desc_count.get(nid, 0)} leaves"
                f"<br>{cell_count.get(nid, 0):,} cells routed"
                + (f"<br>top marker: <i>{internal_markers.get(nid)}</i>"
                   if nid in internal_markers else "")
                + "<extra></extra>" for nid in inner_id],
            showlegend=False, name="internal",
        ))
        # Italic gene labels rendered as ANNOTATIONS with pixel-based
        # xshift, so the label always clears the parent circle regardless
        # of zoom or circle size. Each label sits at the midpoint of the
        # parent-to-first-child vertical edge segment (unique y per
        # parent), shifted ~24 px right in pixel coords — guaranteed past
        # the root circle's ~13 px radius.
        first_child_xy: dict[int, tuple[float, float]] = {}

        def _record_first_child(node):
            if node.get("leaf"):
                return
            kids = node.get("children", [])
            if kids:
                first_child_xy[int(node["node_id"])] = (
                    float(layout["node_x"][kids[0]["node_id"]]),
                    float(layout["node_y"][kids[0]["node_id"]]),
                )
                for c in kids:
                    _record_first_child(c)
        _record_first_child(nested)

        # Anchor each gate-gene label on the HORIZONTAL edge segment that
        # leaves the diamond toward its first child (i.e., between the
        # parent's x and the first child's x, at the first child's y).
        # That horizontal stretch is always clear of sibling branches, so
        # labels never collide with the orthogonal branch lines like they
        # did when anchored next to the diamond itself (the old +24-pixel
        # xshift collided with the sibling subtree's incoming branch).
        for nid_, x_, y_, t in zip(inner_id, inner_x, inner_y,
                                     inner_marker_text):
            if not t:
                continue
            c0xy = first_child_xy.get(int(nid_))
            if c0xy is None:
                anchor_x, anchor_y = x_, y_
            else:
                # Midpoint of the horizontal segment leading INTO the
                # first child, slightly biased toward the diamond so the
                # label sits over the branch rather than over the child.
                anchor_x = x_ + 0.40 * (c0xy[0] - x_)
                anchor_y = c0xy[1]
            fig.add_annotation(
                x=anchor_x, y=anchor_y,
                xref="x", yref="y",
                text=f"<i>{t}</i>",
                showarrow=False,
                xshift=0, yshift=-9,  # nudge above the branch line
                xanchor="center", yanchor="bottom",
                font=dict(size=11.5, family=PLOTLY_FONT, color="#1e293b"),
                bgcolor="rgba(255,255,255,0.94)",
                bordercolor="rgba(203,213,225,0.85)",
                borderwidth=1,
                borderpad=2.5,
            )
    if leaf_x:
        fig.add_trace(go.Scatter(
            x=leaf_x, y=leaf_y, mode="markers+text",
            marker=dict(size=leaf_size or 18, color=leaf_fill,
                        line=dict(width=2.5, color=leaf_border)),
            text=leaf_text, textposition="middle right",
            textfont=dict(size=13, family=PLOTLY_FONT, color="#0f172a"),
            customdata=leaf_id,
            cliponaxis=False,
            hovertemplate=[
                f"<b>{t}</b><br>{c:,} cells<extra></extra>"
                for t, c in zip(leaf_text,
                                [max(int(leaf_counts.get(layout["node_label"][n], 0)), 0)
                                 for n in leaf_id])],
            showlegend=False, name="leaf",
        ))

    # NOTE: family side-labels were removed — the colored swimlane bands
    # plus family-colored branches and family-tinted leaf borders already
    # convey family scope; adding rotated text on the margin was visually
    # noisy and overlapped leaf labels at tighter widths.

    fig.update_layout(
        template="plotly_white",
        font=dict(family=PLOTLY_FONT),
        # Right margin shrunk to ~25 px so leaf labels render INSIDE the
        # plotting area (where the colored family bands live in data
        # coords). Previously r=170 placed labels in the margin where
        # the bands couldn't reach.
        margin=dict(l=20, r=25, t=20, b=70),
        height=max(620, 40 * n_leaves + 90),
        autosize=False,
        # Extend xaxis range past max_depth by `_LABEL_PAD` data units so
        # the band's right edge stays inside the visible plot area.
        xaxis=dict(visible=False,
                   range=[-0.45, band_x1 + 0.1]),
        yaxis=dict(visible=False, autorange="reversed"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        uirevision="tree_v4",
        hovermode="closest",
    )
    return fig


_KMEANS_LEAF_DEFS_CACHE: dict | None = None


def _load_kmeans_leaf_defs() -> dict:
    """Cached read of the precomputed K-means leaf-definitions JSON."""
    global _KMEANS_LEAF_DEFS_CACHE
    if _KMEANS_LEAF_DEFS_CACHE is None:
        path = TREE_DIR / "kmeans" / "leaf_definitions.json"
        if path.exists():
            try:
                _KMEANS_LEAF_DEFS_CACHE = json.loads(path.read_text())
            except Exception:
                _KMEANS_LEAF_DEFS_CACHE = {}
        else:
            _KMEANS_LEAF_DEFS_CACHE = {}
    return _KMEANS_LEAF_DEFS_CACHE


def _leaf_maps_for_grouping(grouping: str, data) -> tuple[dict, dict]:
    """Return (leaf_color, leaf_display) for the tree's raw leaf names.

    Keys are the strings that appear in tree.json's leaf "name" field.
    For Gaertner / Yaghmaeian the raw names are already user-readable
    (subtype labels); for K-means they're bare cluster IDs and we look
    up the precomputed family + defining gene to produce a display label
    like "Sox6:Tnr (K-28)".
    """
    if grouping == "yaghmaeian":
        # Yaghmaeian: tree leaves are NBH labels; use NBH_COLORS, no rename.
        leaf_color = dict(NBH_COLORS)
        leaf_display: dict[str, str] = {}  # empty => use raw name
        return leaf_color, leaf_display
    if grouping == "kmeans":
        defs = _load_kmeans_leaf_defs()
        cluster_cats = (data or {}).get("cluster_cats", {}) or {}
        leaf_color: dict[str, str] = {}
        leaf_display: dict[str, str] = {}
        for cid, info in defs.items():
            leaf_color[str(cid)] = cluster_cats.get(str(cid), "#888888")
            leaf_display[str(cid)] = info.get("display") or str(cid)
        return leaf_color, leaf_display
    # Default = Gaertner: tree leaves are subtype labels.
    return dict(SUBTYPE_COLORS), {}


def _compute_internal_node_markers(
    markers: pd.DataFrame,
    min_pct: float = 0.20,
    min_lfc: float = 1.0,
    max_padj: float = 0.05,
    max_bg_pct: float | None = None,
) -> dict[int, str]:
    """For each internal node, pick the top-defining gene. Mirrors the
    Gaertner & Oram eLife per-node-marker procedure (Gaertner Oram RNAseq
    custom code.R, lines 110-126):
      FindMarkers(ident.1 = "clustertree", ident.2 = node_id,
                  min.diff.pct = 0.25, logfc.threshold = 1, min.pct = 0.2)
    then take top 25 positive + top 25 negative by avg_log2FC. The single
    displayed label is the marker with the largest |avg_log2FC| — Gaertner's
    natural selection criterion. Greedy bipartite uniqueness across the
    tree ensures no gene labels two nodes (a duplicate label would mean
    the gene doesn't uniquely distinguish either split, defeating the
    intersectional-genetics use case)."""
    if markers is None or markers.empty or "node_id" not in markers.columns:
        return {}

    candidates: dict[int, list[tuple[str, float]]] = {}
    has_quality = {"pct.1", "avg_log2FC", "p_val_adj"}.issubset(markers.columns)
    for nid, sub in markers.groupby("node_id"):
        try:
            nid_int = int(nid)
        except Exception:
            continue
        f = sub
        if has_quality:
            mask = (
                (sub["pct.1"] >= min_pct)
                & (sub["avg_log2FC"].abs() >= min_lfc)
                & (sub["p_val_adj"] < max_padj)
            )
            if max_bg_pct is not None and "pct.2" in sub.columns:
                mask &= sub["pct.2"] <= max_bg_pct
            f = sub[mask]
        if f.empty:
            f = sub
        # Gaertner ranks by avg_log2FC — pick the strongest split gene.
        score = f["avg_log2FC"].abs()
        ranked = (f.assign(_s=score)
                    .sort_values("_s", ascending=False))
        candidates[nid_int] = [
            (str(g), float(s)) for g, s
            in zip(ranked["gene"].astype(str).tolist(),
                   ranked["_s"].to_numpy())
        ]

    # 2) Greedy bipartite-uniqueness: sort all (spec, node, gene) DESC and
    #    claim each gene for the first node that wants it, skipping already-
    #    claimed nodes and already-used genes.
    triples: list[tuple[float, int, str]] = []
    for nid_int, cand in candidates.items():
        for gene, spec in cand[:50]:  # top-50 per node is plenty
            triples.append((spec, nid_int, gene))
    triples.sort(reverse=True)

    out: dict[int, str] = {}
    used_genes: set[str] = set()
    target = len(candidates)
    for spec, nid_int, gene in triples:
        if nid_int in out or gene in used_genes:
            continue
        out[nid_int] = gene
        used_genes.add(gene)
        if len(out) >= target:
            break

    # 3) Safety net: any node that ran out of unique candidates gets its
    #    top-ranked gene (rare). Lets every node still carry a label.
    for nid_int, cand in candidates.items():
        if nid_int not in out and cand:
            out[nid_int] = cand[0][0]
    return out


def build_tree_tab(data, widgets, callbacks):
    """Binary cluster tree + per-node markers. Clicking an internal node
    splits the snRNA UMAP + MERFISH views by that node's two children.
    Leaves carry UMAP-matched fill, family-tinted border, and (for k-means)
    a precomputed "family:defining_gene (K-id)" display label. Internal
    nodes carry the top distinguishing gene (expression-quality filtered)
    as a small italic label."""
    if not TREE_DIR.exists():
        return pn.Column(pn.pane.Markdown(
            "### Cluster dendrogram &ndash; precompute not found"))
    store = shared_store()
    avail_raw = [g for g in ("gaertner", "yaghmaeian", "kmeans")
                 if (TREE_DIR / g / "tree.json").exists()]
    if not avail_raw:
        return pn.Column(pn.pane.Markdown(
            "### Cluster dendrogram &ndash; no bundles found"))

    GROUPING_LABELS = {"gaertner": "Consensus subtype",
                       "yaghmaeian": "Yaghmaeian",
                       "kmeans": "Consensus"}
    # Uniform 32-px control height across the entire toolbar so widgets
    # share a baseline and don't look misaligned.
    _CTRL_H = 32
    grouping_select = pn.widgets.RadioButtonGroup(
        name="Grouping",
        options={GROUPING_LABELS[g]: g for g in avail_raw},
        value=avail_raw[0],
        button_type="default", button_style="outline",
        width=360, height=_CTRL_H,
    )
    node_select = pn.widgets.Select(name="", options={"(root)": 0}, value=0,
                                     visible=False)
    apply_btn = pn.widgets.Button(
        name="▶ Apply to snRNA + MERFISH",
        button_type="primary", width=240, height=_CTRL_H)
    clear_btn = pn.widgets.Button(
        name="✕ Clear", button_type="light", width=80, height=_CTRL_H)

    # Filter inputs — defaults match Gaertner & Oram eLife thresholds.
    min_pct_input = pn.widgets.FloatInput(
        name="pct.1", value=0.20, start=0.0, end=1.0, step=0.05,
        width=78, height=_CTRL_H)
    min_lfc_input = pn.widgets.FloatInput(
        name="|log2FC|", value=1.0, start=0.0, end=5.0, step=0.1,
        width=90, height=_CTRL_H)
    max_padj_input = pn.widgets.FloatInput(
        name="padj", value=0.05, start=0.0, end=1.0, step=0.01,
        width=78, height=_CTRL_H)
    show_all_toggle = pn.widgets.Checkbox(
        name="Show all (no filter)", value=False, width=140)

    active_header = pn.pane.HTML("", sizing_mode="stretch_width")
    # Pane height matches the actual figure height per grouping (set in
    # _load), so an 18-leaf Gaertner tree doesn't leave 500 px of empty
    # white space at the bottom.
    tree_plot = pn.pane.Plotly(height=800, sizing_mode="stretch_width",
                               config={"displayModeBar": False})
    # Numeric formatting (scientific p_val_adj, 2-decimal lfc/pct) happens
    # in pandas inside _render() before rows are pushed to .value — that
    # bypasses Bokeh's column-binding issue where formatters set at
    # construction don't bind to columns that don't exist yet.
    markers_tab = pn.widgets.Tabulator(
        pd.DataFrame(), pagination="local", page_size=18, height=560,
        sizing_mode="stretch_width", show_index=False,
        theme="simple",
        widths={"gene": 110, "avg_log2FC": 110, "p_val_adj": 110,
                "pct.1": 70},
        configuration={"columnDefaults": {"resizable": True}})
    # Register the table CSS at the document level so it actually takes
    # effect (Tabulator's shadow DOM ignored per-component stylesheets
    # in our earlier attempt). pn.config.raw_css is idempotent for repeated
    # imports of v3_tabs.
    _TABLE_CSS = """
    .pnx-tree-markers .tabulator { border:1px solid #e2e8f0 !important;
        border-radius:6px !important; font-size:12px !important;
        background:#ffffff !important; overflow:hidden !important; }
    .pnx-tree-markers .tabulator-header { background:#f8fafc !important;
        border-bottom:1px solid #e2e8f0 !important; }
    .pnx-tree-markers .tabulator-col,
    .pnx-tree-markers .tabulator-col-title { color:#0f172a !important;
        font-weight:600 !important; font-size:11.5px !important; }
    .pnx-tree-markers .tabulator-row { border-bottom:1px solid #f1f5f9 !important; }
    .pnx-tree-markers .tabulator-row.tabulator-row-odd { background:#fafbfc !important; }
    .pnx-tree-markers .tabulator-row:hover { background:#f1f5f9 !important; }
    .pnx-tree-markers .tabulator-cell { padding:5px 8px !important;
        color:#1e293b !important; }
    """
    if _TABLE_CSS not in pn.config.raw_css:
        pn.config.raw_css.append(_TABLE_CSS)
    markers_tab.css_classes = ["pnx-tree-markers"]

    state = {"nested": None, "node_index": None, "markers": None,
             "leaf_color": {}, "leaf_display": {},
             "internal_markers": {}, "canonical_labels": {},
             "leaves_for": {}, "parent_of": {}}

    # Per-grouping bundle cache. The first switch to each grouping pays
    # the full IO + parse + per-node-marker cost; subsequent switches
    # restore the cached state in microseconds. Critical for snappy
    # back-and-forth toggling between Gaertner / Yaghmaeian / K-means.
    _bundle_cache: dict[str, dict] = {}

    def _load(gk):
        cached = _bundle_cache.get(gk)
        if cached is not None:
            state.update(cached)
            return
        out = TREE_DIR / gk
        state["nested"] = json.loads((out / "tree.json").read_text())
        state["node_index"] = json.loads((out / "node_index.json").read_text())
        if (out / "markers.csv").exists():
            state["markers"] = pd.read_csv(out / "markers.csv")
        else:
            state["markers"] = pd.DataFrame()
        # Canonical Gaertner per-node labels (built from HMoE meta.json's gate
        # genes — these encode the eLife paper's published per-split gene
        # labels) override FindMarkers picks at every internal node whose
        # descendant-leaf-set matches a Gaertner-published gate.
        canon_path = out / "canonical_labels.json"
        state["canonical_labels"] = (json.loads(canon_path.read_text())
                                      if canon_path.exists() else {})

        # Per-leaf cell counts for the active grouping. Used to (a) size
        # leaf circles by log10(cells), (b) color internal-node diamonds
        # by log10(cells routed) per the Gaertner panel-1A style.
        leaf_counts: dict[str, int] = {}
        try:
            if gk == "gaertner" and (data or {}).get("subtype_old_cv") is not None:
                vals, cnts = np.unique(np.asarray(data["subtype_old_cv"]),
                                        return_counts=True)
                leaf_counts = {str(v): int(c) for v, c in zip(vals, cnts)}
            elif gk == "yaghmaeian" and (data or {}).get("nbh_cv") is not None:
                vals, cnts = np.unique(np.asarray(data["nbh_cv"]),
                                        return_counts=True)
                leaf_counts = {str(v): int(c) for v, c in zip(vals, cnts)}
            elif gk == "kmeans" and (data or {}).get("cluster_cv") is not None:
                vals, cnts = np.unique(np.asarray(data["cluster_cv"]),
                                        return_counts=True)
                leaf_counts = {str(v): int(c) for v, c in zip(vals, cnts)}
        except Exception:
            leaf_counts = {}
        state["leaf_counts"] = leaf_counts

        # Resize the Plotly pane to match the actual tree figure height
        # (same formula as _tree_figure). Prevents wasted whitespace below
        # short trees (Gaertner 18 leaves ≈ 800 px) without truncating tall
        # ones (K-means 29 leaves ≈ 1240 px).
        def _walk_count_leaves(node):
            if node.get("leaf"):
                return 1
            return sum(_walk_count_leaves(c) for c in node.get("children", []))
        n_leaves_load = _walk_count_leaves(state["nested"])
        tree_plot.height = max(620, 40 * n_leaves_load + 80)
        state["leaf_color"], state["leaf_display"] = _leaf_maps_for_grouping(
            gk, data)
        # Build leaf_family map for branch coloring: raw leaf name → family.
        # Falls back to checking the display label (handy for K-means whose
        # raw name is a numeric cluster ID but whose display is
        # "Sox6:Aldh1a1 (K-4)" — _family_for_label finds Sox6 there).
        leaf_family: dict[str, str] = {}
        for raw, display in (state["leaf_display"].items()):
            fam = _family_for_label(display) or _family_for_label(raw)
            if fam:
                leaf_family[raw] = fam
        # And any tree-leaf names not in leaf_display (Gaertner/Yaghmaeian).
        def _walk_leaves(node):
            if node.get("leaf"):
                name = node.get("name")
                if name not in leaf_family:
                    fam = _family_for_label(name)
                    if fam:
                        leaf_family[name] = fam
                return
            for c in node.get("children", []):
                _walk_leaves(c)
        _walk_leaves(state["nested"])
        state["leaf_family"] = leaf_family
        state["internal_markers"] = _compute_internal_node_markers(
            state["markers"],
            min_pct=float(min_pct_input.value),
            min_lfc=float(min_lfc_input.value),
            max_padj=float(max_padj_input.value),
        )
        # Apply canonical-label overrides: where our tree's internal node has
        # the same descendant-leaf-set as a Gaertner-published gate (eLife
        # Fig 2 / panel 1A), use that gate's gene as the label instead of the
        # FindMarkers top-pick. Guarantees matched nodes carry the exact
        # Gaertner-paper labels (Gad2+, Ddc-high, Sox6+, Calb1+, Slc44a5+,
        # Vcan+, Il1rapl2+, Tmem132d+, Rmst+, Zfp521+, Eph4a+ etc.).
        # Unmatched nodes keep their FindMarkers picks.
        for nid_str, gene in state["canonical_labels"].items():
            try:
                state["internal_markers"][int(nid_str)] = gene
            except (TypeError, ValueError):
                continue
        leaves: dict[int, list[str]] = {}
        for nid_str, info in state["node_index"].items():
            try:
                nid = int(nid_str)
            except Exception:
                continue
            if isinstance(info, dict):
                leaves[nid] = info.get("leaves", [])
            else:
                leaves[nid] = list(info)
        state["leaves_for"] = leaves
        # Parent map for navigation
        parent: dict[int, int] = {}

        def _walk_parents(node, p=None):
            if p is not None:
                parent[int(node["node_id"])] = int(p)
            if not node.get("leaf"):
                for c in node.get("children", []):
                    _walk_parents(c, node["node_id"])
        _walk_parents(state["nested"])
        state["parent_of"] = parent

        opts = {f"node {nid} ({len(v)} leaves)": nid
                for nid, v in sorted(leaves.items())}
        node_select.options = opts
        node_select.value = list(opts.values())[0] if opts else 0
        # Snapshot the now-fully-built state for instant restoration on
        # subsequent switches back to this grouping.
        _bundle_cache[gk] = {
            "nested": state["nested"],
            "node_index": state["node_index"],
            "markers": state["markers"],
            "canonical_labels": state["canonical_labels"],
            "leaf_color": state.get("leaf_color", {}),
            "leaf_display": state.get("leaf_display", {}),
            "leaf_family": state.get("leaf_family", {}),
            "internal_markers": state.get("internal_markers", {}),
            "leaves_for": state.get("leaves_for", {}),
            "parent_of": state.get("parent_of", {}),
            "leaf_counts": state.get("leaf_counts", {}),
        }

    def _children_leaves(nid: int) -> tuple[list[str], list[str]] | None:
        """Return (left_leaves, right_leaves) for an internal node, by
        walking the nested tree."""
        nested = state.get("nested")
        if nested is None:
            return None
        def _find(node):
            if node.get("leaf"):
                return None
            if int(node.get("node_id", -1)) == nid:
                kids = node.get("children", [])
                if len(kids) >= 2:
                    return kids[0], kids[1]
                return None
            for c in node.get("children", []):
                r = _find(c)
                if r:
                    return r
            return None
        pair = _find(nested)
        if not pair:
            return None
        def _gather(node, out):
            if node.get("leaf"):
                out.append(node.get("name"))
            else:
                for c in node.get("children", []):
                    _gather(c, out)
        L: list[str] = []; R: list[str] = []
        _gather(pair[0], L); _gather(pair[1], R)
        return L, R

    def _filter_markers_df(df: pd.DataFrame) -> pd.DataFrame:
        """Apply expression-quality filters and rerank by specificity."""
        if df is None or df.empty:
            return pd.DataFrame()
        if not show_all_toggle.value and {"pct.1", "avg_log2FC", "p_val_adj"} \
                .issubset(df.columns):
            df = df[
                (df["pct.1"] >= float(min_pct_input.value))
                & (df["avg_log2FC"].abs() >= float(min_lfc_input.value))
                & (df["p_val_adj"] < float(max_padj_input.value))
            ].copy()
        if df.empty:
            return df
        # Composite specificity rank: (pct.1 - pct.2) * |log2FC| if pct.2 present.
        if {"pct.1", "pct.2", "avg_log2FC"}.issubset(df.columns):
            df = df.assign(
                _spec=(df["pct.1"] - df["pct.2"]).clip(lower=0)
                      * df["avg_log2FC"].abs()
            ).sort_values("_spec", ascending=False).drop(columns="_spec")
        return df

    def _label_display(raw_name: str) -> str:
        return state["leaf_display"].get(raw_name, raw_name)

    def _render(*_e):
        if state["nested"] is None:
            _load(grouping_select.value)
        nid = int(node_select.value)
        # Family bands enabled for Gaertner + K-means (after the family-
        # reorder rotation, K-means leaves are contiguous per family).
        # Yaghmaeian's NBH labels (Ebf1_NH1, Otx2_NH2, Pdia5_NH1, ...) are
        # mostly NOT family-coded, so family bands would be misleading.
        tree_plot.object = _tree_figure(
            state["nested"],
            leaf_color=state["leaf_color"],
            leaf_display=state["leaf_display"],
            leaf_family=state.get("leaf_family", {}),
            internal_markers=state["internal_markers"],
            highlight_node=nid,
            leaf_counts=state.get("leaf_counts", {}),
            show_family_bands=(grouping_select.value != "yaghmaeian"),
        )

        pair = _children_leaves(nid)
        L: list[str] = []; R: list[str] = []
        L_top = R_top = ""
        if pair:
            L, R = pair

        # Biological active-node header — replaces "node 30 · 29 descendant".
        leaves = state["leaves_for"].get(nid, [])
        marker_for_nid = state["internal_markers"].get(nid)
        breadcrumb = []
        cursor = nid
        while cursor is not None:
            breadcrumb.append(cursor)
            cursor = state["parent_of"].get(cursor)
        breadcrumb = list(reversed(breadcrumb))
        crumb_str = " → ".join(f"<b>node {b}</b>" if b == nid else f"node {b}"
                                for b in breadcrumb)
        grouping_label = GROUPING_LABELS.get(grouping_select.value,
                                              grouping_select.value)

        def _children_summary(side, side_color):
            if not side:
                return ""
            shown = ", ".join(_label_display(x) for x in side[:4])
            more = f" +{len(side) - 4}" if len(side) > 4 else ""
            return (f"<span style='display:inline-block;background:#fafafa;"
                    f"border:1px solid #e2e8f0;border-left:3px solid "
                    f"{side_color};border-radius:3px;padding:3px 8px;"
                    f"margin-right:6px;font-size:11.5px;color:#0f172a;'>"
                    f"<b>{len(side)}</b> &middot; {shown}{more}</span>")

        # Compact single-line selection chip + crumb. Apply/Clear sit on the
        # right of this bar (see selection_bar in the layout).
        is_root = state["parent_of"].get(nid) is None
        node_label = "Root" if is_root else f"Node {nid}"
        header_html = (
            "<div style='display:flex;align-items:center;flex-wrap:wrap;"
            "gap:6px 12px;padding:8px 12px;background:#f8fafc;"
            "border:1px solid #e2e8f0;border-radius:6px;'>"
            f"<span style='font-size:11px;color:#64748b;font-weight:700;"
            f"text-transform:uppercase;letter-spacing:0.06em;'>"
            f"{grouping_label}</span>"
            f"<span style='font-size:14px;font-weight:700;color:#0f172a;'>"
            f"{node_label}</span>"
            f"<span style='font-size:12px;color:#475569;'>"
            f"&middot; {len(leaves)} leaves</span>"
            + (f"<span style='font-size:12px;color:#475569;'>"
               f"&middot; top marker: <i style='color:#1d4ed8;font-weight:600;'>"
               f"{marker_for_nid}</i></span>" if marker_for_nid else "")
            + "<span style='flex:1 1 auto;'></span>"
            + _children_summary(L, "#b91c1c")
            + _children_summary(R, "#1d4ed8")
            + "</div>"
        )
        active_header.object = header_html

        m = state["markers"]
        if m is not None and not m.empty:
            sub = m[m["node_id"] == nid]
            sub = _filter_markers_df(sub)
            cols = [c for c in ("gene", "avg_log2FC", "p_val_adj", "pct.1")
                    if c in sub.columns]
            view = (sub[cols].head(30).reset_index(drop=True)
                    if not sub.empty else pd.DataFrame())
            # Format numeric columns directly in pandas — Tabulator's
            # column-binding for Bokeh formatters is unreliable when the
            # widget was constructed with an empty DataFrame. Formatting
            # the strings here guarantees scientific p-values and 2-decimal
            # lfc / pct columns regardless of the formatter binding state.
            # Seurat FindMarkers returns p_val_adj=0 literally when the
            # true p-value underflows float64 (~2e-308); render those as
            # "<1e-300" so the cell signals "significant beyond precision"
            # rather than "exactly zero".
            def _fmt_padj(v):
                if pd.isna(v):
                    return ""
                if v <= 0:
                    return "<1e-300"
                return f"{v:.1e}"

            if not view.empty:
                if "avg_log2FC" in view:
                    view["avg_log2FC"] = view["avg_log2FC"].map(
                        lambda v: f"{v:+.2f}" if pd.notna(v) else "")
                if "p_val_adj" in view:
                    view["p_val_adj"] = view["p_val_adj"].map(_fmt_padj)
                if "pct.1" in view:
                    view["pct.1"] = view["pct.1"].map(
                        lambda v: f"{v:.2f}" if pd.notna(v) else "")
            markers_tab.value = view
        else:
            markers_tab.value = pd.DataFrame()

    def _on_apply(_e):
        leaves = state["leaves_for"].get(int(node_select.value), [])
        store.set_subset(
            leaves,
            label=f"{grouping_select.value} node {node_select.value}",
        )

    def _on_clear(_e):
        store.clear()

    def _on_marker_click(event):
        if event.column == "gene" and event.value:
            widgets["gene_input"].value = str(event.value)
            widgets["color_mode"].value = "Gene"

    def _leaf_name_for_id(nid: int) -> str | None:
        """Walk the nested tree to find the leaf whose node_id matches `nid`.
        Returns the leaf's raw `name` (subtype label for Gaertner, cluster
        id for K-means, NBH label for Yaghmaeian) or None if not a leaf."""
        target = [None]

        def _walk(node):
            if target[0] is not None:
                return
            if node.get("leaf"):
                if int(node.get("node_id", -1)) == nid:
                    target[0] = node.get("name")
                return
            for c in node.get("children", []):
                _walk(c)
        _walk(state["nested"] or {})
        return target[0]

    def _on_tree_click(event):
        """Click anywhere on the tree:
          - Internal diamond → push that node's descendant leaves to the
            store (existing behavior).
          - Leaf circle → push JUST that one leaf as a single-subtype
            subset, so the snRNA + MERFISH views filter to that subtype.
        """
        new = event.new or {}
        points = new.get("points", [])
        if not points:
            return
        cd = points[0].get("customdata")
        if isinstance(cd, (list, tuple)) and len(cd) > 0:
            cd = cd[0]
        try:
            nid = int(cd)
        except (TypeError, ValueError):
            return
        if nid in state["leaves_for"]:
            # Internal node → filter to all descendants
            node_select.value = nid
            _on_apply(None)
            return
        # Leaf click → push the single leaf's raw name as a 1-element subset
        leaf_name = _leaf_name_for_id(nid)
        if leaf_name is not None:
            display = state["leaf_display"].get(leaf_name, leaf_name)
            store.set_subset([leaf_name], label=str(display))
            print(f"[tree-click] LEAF '{leaf_name}' "
                  f"(display='{display}')", flush=True)

    # (Hover preview was removed per user feedback. Tree nodes are
    # click-only now — the Plotly native hover tooltip still shows
    # node info on hover, but no inline preview card.)

    def _on_parent(_e):
        cur = int(node_select.value)
        p = state["parent_of"].get(cur)
        if p is not None and p in state["leaves_for"]:
            node_select.value = p
            _on_apply(None)   # propagate the new selection to snRNA + MERFISH

    def _on_root(_e):
        if not state["leaves_for"]:
            return
        root_id = max(state["leaves_for"].items(),
                      key=lambda kv: len(kv[1]))[0]
        node_select.value = root_id
        _on_apply(None)   # filter UMAP back to all descendants of root

    def _on_filter_change(*_e):
        # Recompute internal-node markers (tree labels) + refilter table.
        state["internal_markers"] = _compute_internal_node_markers(
            state["markers"],
            min_pct=float(min_pct_input.value),
            min_lfc=float(min_lfc_input.value),
            max_padj=float(max_padj_input.value),
        )
        # Re-apply canonical Gaertner-label overrides on top of FindMarkers picks.
        for nid_str, gene in state.get("canonical_labels", {}).items():
            try:
                state["internal_markers"][int(nid_str)] = gene
            except (TypeError, ValueError):
                continue
        _render()

    parent_btn = pn.widgets.Button(name="↑ Parent", button_type="light",
                                    width=100, height=32)
    root_btn = pn.widgets.Button(name="↻ Root", button_type="light",
                                  width=90, height=32)
    parent_btn.on_click(_on_parent)
    root_btn.on_click(_on_root)

    def _on_grouping_change(event):
        """Reload the new grouping's bundle and force a tree re-render.
        Resets selection back to the root of the new tree (the previous
        node_id is meaningless under a different tree's numbering)."""
        new_val = event.new if event.new in (
            "gaertner", "yaghmaeian", "kmeans") else grouping_select.value
        # Clear stale state so _render won't render a half-mixed tree.
        state["nested"] = None
        _load(new_val)
        # Methodology byline/tooltip is grouping-specific (Consensus != Seurat).
        _method_header_pane.object = _tree_method_header_html(new_val)
        # Push to the shared store so other tabs follow.
        try:
            shared_store().set_grouping(new_val)
        except Exception:
            pass
        # Force a fresh tree_plot.object — assigning None first ensures
        # Panel sees the param change even if the new figure has the same
        # default selection as the prior one.
        tree_plot.object = None
        _render()

    # Pull initial value from shared store so first render matches the
    # sidebar selector. Then subscribe so future sidebar changes pull
    # this tab into lockstep.
    try:
        _initial_g = shared_store().grouping
        if _initial_g in dict(grouping_select.options).values():
            grouping_select.value = _initial_g
    except Exception:
        pass

    def _on_shared_grouping(*_a):
        gs = shared_store().grouping
        opts = list(dict(grouping_select.options).values())
        if gs in opts and gs != grouping_select.value:
            grouping_select.value = gs
    shared_store().subscribe(_on_shared_grouping)

    grouping_select.param.watch(_on_grouping_change, "value")
    node_select.param.watch(_render, "value")
    apply_btn.on_click(_on_apply)
    clear_btn.on_click(_on_clear)
    markers_tab.on_click(_on_marker_click)
    for w in (min_pct_input, min_lfc_input, max_padj_input, show_all_toggle):
        w.param.watch(_on_filter_change, "value")
    if "click_data" in tree_plot.param:
        tree_plot.param.watch(_on_tree_click, "click_data")
    _render()

    def _caps_label(text):
        return pn.pane.HTML(
            f"<div style='font-size:10px;color:#64748b;font-weight:700;"
            f"text-transform:uppercase;letter-spacing:0.07em;"
            f"margin:0 4px 2px 0;'>{text}</div>")

    # (Markers-table formatters are passed at construction above; the prior
    # post-construction assignment was silently swallowed by a try/except,
    # which is why p_val_adj kept rendering as 0.000.)

    # NOTE: the filter inputs (pct.1 / |log2FC| / padj / show-all) are no
    # longer surfaced in the toolbar — the Gaertner defaults are the right
    # values 99% of the time and the spinners cluttered the bar. The widgets
    # are still constructed so internal markers + the table can read their
    # default values; they're just not packed into the toolbar layout.

    # Document-level CSS for a polished modern look:
    #   - unify button border-radius and remove harsh focus rings
    # css_classes "pnx-tree-toolbar" scopes the rules so they don't leak.
    _TOOLBAR_CSS = """
    .pnx-tree-toolbar .bk-btn { border-radius:6px !important;
        font-size:12px !important; font-weight:600 !important;
        box-shadow:none !important; }
    .pnx-tree-toolbar .bk-btn-group .bk-btn:not(.bk-active) {
        background:#ffffff !important; color:#475569 !important;
        border-color:#cbd5e1 !important; }
    .pnx-tree-toolbar .bk-btn-group .bk-btn.bk-active {
        background:#e2e8f0 !important; color:#0f172a !important;
        border-color:#94a3b8 !important; }
    """
    if _TOOLBAR_CSS not in pn.config.raw_css:
        pn.config.raw_css.append(_TOOLBAR_CSS)

    # ONE clean horizontal toolbar. Grouping | Navigate on the left,
    # Apply/Clear on the right. Filter inputs are NOT shown — defaults
    # are Gaertner's exact thresholds and tweaking them is a power-user
    # operation that doesn't justify dedicated toolbar space.
    nav_group = pn.Row(
        parent_btn, root_btn,
        styles={"gap": "4px", "align-items": "center"},
    )
    action_group = pn.Row(
        apply_btn, clear_btn,
        styles={"gap": "6px", "align-items": "center"},
    )
    toolbar = pn.Row(
        grouping_select, nav_group,
        pn.layout.HSpacer(),
        action_group,
        css_classes=["pnx-tree-toolbar"],
        sizing_mode="stretch_width",
        styles={"gap": "14px", "align-items": "center",
                "padding": "10px 0 12px 0",
                "margin": "0 0 8px 0",
                "border-bottom": "1px solid #e2e8f0"},
    )

    info_band = pn.Column(
        active_header,
        sizing_mode="stretch_width",
        styles={"margin": "0 0 10px 0"},
    )

    right_panel = pn.Column(
        pn.pane.HTML(
            "<div style='font-size:13px;color:#0f172a;font-weight:600;"
            "margin:0 0 4px 0;'>Top markers (this split)</div>"
            "<div style='font-size:11px;color:#94a3b8;margin-bottom:6px;'>"
            "Wilcoxon FindMarkers (Gaertner thresholds: min.diff.pct=0.25, "
            "lfc≥1, min.pct=0.2). Click a gene to color the UMAP.</div>"),
        markers_tab,
        min_width=400, max_width=420,
    )

    # Grouping-aware methodology header: Gaertner & Yaghmaeian trees are real
    # Seurat BuildClusterTree; the Consensus tree is a curated collaborator
    # dendrogram (not BuildClusterTree), so the tooltip/byline must change with
    # the grouping rather than overclaim one method for all three.
    def _tree_method_header_html(gk):
        if gk == "kmeans":
            tip = ("A curated consensus dendrogram contributed by the "
                   "collaborating groups: its topology and per-node markers "
                   "are provided directly, and per-leaf family labels come "
                   "from Mk-model ancestral-state reconstruction over the "
                   "tree. This differs from the Gaertner and Yaghmaeian "
                   "trees, which are built with Seurat BuildClusterTree.")
            byline = "Consensus clusters &middot; curated collaborator dendrogram"
        else:
            tip = ("A cluster dendrogram from Seurat BuildClusterTree: "
                   "hierarchical clustering on each cluster's average "
                   "expression in CCA/PCA space, with per-node Seurat markers.")
            byline = ("Gaertner &amp; Oram (2024) <i>eLife</i> &middot; "
                      "Seurat BuildClusterTree on CCA" if gk == "gaertner"
                      else "Yaghmaeian neighborhoods &middot; "
                           "Seurat BuildClusterTree on CCA")
        tip_e = html.escape(tip, quote=True)
        return (
            f"<style>{_HELP_TIP_CSS}</style>"
            "<div style='display:flex;align-items:center;gap:8px;"
            "flex-wrap:wrap;margin-bottom:2px;'>"
            "<span style='font-size:19px;font-weight:700;color:#0f172a;'>"
            "Cluster dendrogram explorer</span>"
            "<span class='dbhelp' tabindex='0' role='img' "
            f"aria-label='Cluster dendrogram help'>?<span class='dbtip'>{tip_e}"
            "</span></span>"
            f"<span style='font-size:12px;color:#94a3b8;'>{byline}</span></div>")

    _method_header_pane = pn.pane.HTML(
        _tree_method_header_html(grouping_select.value),
        styles={"overflow": "visible"})
    return pn.Column(
        _method_header_pane,
        toolbar,
        info_band,
        pn.Row(
            pn.Column(tree_plot, sizing_mode="stretch_width",
                      styles={"flex": "6 1 0"}),
            right_panel,
            sizing_mode="stretch_width",
            styles={"gap": "16px"},
        ),
        sizing_mode="stretch_width", min_height=780,
    )


# ===========================================================================
# ===========================================================================
# Spatial Companions tab — pick a gene, see (1) its snRNA co-expression
# network and (2) where it lives in the midbrain (MERFISH small-multiples),
# plus which subtypes express it. Replaces the Gene Programs tab.
# ===========================================================================
_COEXPR_CACHE: dict = {}


def _coexpr_precompute(data):
    """One-time: build a log1p submatrix over the top-expressed genes and
    cache per-gene mean/std for fast streaming Pearson correlation. Restricting
    to the top ~6000 genes by mean expression keeps the matvec quick and drops
    uninformative ultra-sparse genes from the partner pool."""
    if "ready" in _COEXPR_CACHE:
        return _COEXPR_CACHE
    import scipy.sparse as sp
    X = data["X_csc"]
    X = X.tocsc() if not sp.isspmatrix_csc(X) else X
    n = X.shape[0]
    means = np.asarray(data.get("gene_means"))
    if means is None or means.shape[0] != X.shape[1]:
        means = np.asarray(X.mean(0)).ravel()
    n_keep = min(6000, X.shape[1])
    cand = np.argsort(-means)[:n_keep]
    cand_sorted = np.sort(cand)
    Xc = X[:, cand_sorted].tocsc().astype(np.float64)
    Xc.data = np.log1p(Xc.data)
    mu = np.asarray(Xc.mean(0)).ravel()
    ex2 = np.asarray(Xc.multiply(Xc).mean(0)).ravel()
    sd = np.sqrt(np.maximum(ex2 - mu**2, 1e-12))
    gene_names = data["gene_names"]
    _COEXPR_CACHE.update(
        ready=True, n=n, cand=cand_sorted, Xc=Xc, mu=mu, sd=sd,
        cand_names=[gene_names[i] for i in cand_sorted],
        lower_idx=data["gene_names_lower"], X=X, gene_names=gene_names)
    return _COEXPR_CACHE


def _coexpr_partners(data, gene, topn=8, min_corr=0.2, negatives=True):
    """Co-expression partners for `gene` (Pearson on log1p snRNA counts).

    Returns up to `topn` genes that travel WITH it (most positive r) and, when
    `negatives`, up to `topn` that travel AGAINST it (most negative r). Each
    dict: {gene, corr (signed), mean_expr, sign in {'with','against'}}."""
    c = _coexpr_precompute(data)
    idx = c["lower_idx"].get(str(gene).lower())
    if idx is None:
        return []
    s = np.asarray(c["X"][:, idx].todense()).ravel().astype(np.float64)
    s = np.log1p(s)
    s_mu, s_sd = s.mean(), s.std()
    if s_sd < 1e-9:
        return []
    dots = (c["Xc"].T @ s) / c["n"]
    corr = (dots - c["mu"] * s_mu) / (c["sd"] * s_sd + 1e-12)
    seed_l = str(gene).lower()

    def _collect(order, sign, keep):
        out = []
        for j in order:
            name = c["cand_names"][j]
            if name.lower() == seed_l:
                continue
            r = float(corr[j])
            if not keep(r):
                break
            out.append({"gene": name, "corr": round(r, 3),
                        "mean_expr": float(c["mu"][j]), "sign": sign})
            if len(out) >= topn:
                break
        return out

    pos = _collect(np.argsort(-corr), "with", lambda r: r >= min_corr)
    neg = _collect(np.argsort(corr), "against",
                   lambda r: r <= -min_corr) if negatives else []
    return pos + neg


def _coexpr_network_figure(seed, partners):
    """Two-sided co-expression network. Seed in the center; genes that travel
    WITH it fan out to the RIGHT (warm), genes that travel AGAINST it fan to
    the LEFT (cool). Distance from center grows with |r| (stronger = closer),
    node size ~ mean expression. Each partner carries its gene name as
    customdata for click-to-reseed."""
    fig = go.Figure()
    if not partners:
        fig.add_annotation(text=f"No co-expression partners for {seed}",
                           x=0.5, y=0.5, xref="paper", yref="paper",
                           showarrow=False)
        fig.update_layout(template="plotly_white", height=ATLAS_PLOT_HEIGHT,
                          margin=dict(l=10, r=10, t=40, b=10),
                          paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)")
        return fig

    withs = [p for p in partners if p.get("sign") == "with"]
    against = [p for p in partners if p.get("sign") == "against"]
    amax = max((abs(p["corr"]) for p in partners), default=1.0) or 1.0
    placed = []

    def _place(group, side_sign):
        """Fan a group into a vertical arc on one side (+1 right, -1 left)."""
        n = len(group)
        if n == 0:
            return
        # vertical angles spread across the side's hemisphere
        if n == 1:
            angs = [0.0]
        else:
            angs = np.linspace(-0.85, 0.85, n) * (np.pi / 2)
        for ang, p in zip(angs, group):
            strength = abs(p["corr"]) / amax            # 0..1
            rad = 1.0 - 0.45 * strength                 # 0.55..1.0
            px = side_sign * rad * np.cos(ang)
            py = rad * np.sin(ang)
            placed.append({**p, "x": px, "y": py})
            col = "#d6604d" if side_sign > 0 else "#4393c3"  # warm vs cool
            sz = 14 + 24 * (p["mean_expr"] /
                            (max(q["mean_expr"] for q in partners) or 1.0))
            fig.add_trace(go.Scatter(
                x=[0, px], y=[0, py], mode="lines",
                line=dict(width=1.5 + 5 * strength,
                          color="rgba(214,96,77,0.35)" if side_sign > 0
                          else "rgba(67,147,195,0.35)"),
                hoverinfo="skip", showlegend=False))
            fig.add_trace(go.Scatter(
                x=[px], y=[py], mode="markers",
                marker=dict(size=sz, color=col,
                            line=dict(width=1.2, color="white")),
                customdata=[p["gene"]],
                hovertext=[f"{p['gene']} · r={p['corr']:+.2f}"],
                hovertemplate="%{hovertext}<extra></extra>", showlegend=False))

    _place(withs, +1)
    _place(against, -1)
    # seed
    fig.add_trace(go.Scatter(
        x=[0], y=[0], mode="markers+text",
        marker=dict(size=34, color="#2c3e50", line=dict(width=2, color="white")),
        text=[f"<b>{seed}</b>"], textposition="middle center",
        textfont=dict(size=12, color="white"), customdata=[seed],
        hovertemplate=f"<b>{seed}</b> (seed)<extra></extra>", showlegend=False))
    labels = sorted(placed, key=lambda p: abs(p["corr"]), reverse=True)[:4]
    if labels:
        fig.add_trace(go.Scatter(
            x=[float(p["x"]) for p in labels],
            y=[float(p["y"]) for p in labels],
            mode="markers+text",
            marker=dict(size=16, color="rgba(255,255,255,0)",
                        line=dict(width=1.5, color="#111827")),
            text=[str(p["gene"]) for p in labels],
            textposition=_coexpr_text_positions(len(labels)),
            textfont=dict(size=10, color="#111827"),
            hoverinfo="skip", showlegend=False))
    # side captions
    fig.add_annotation(x=0.99, y=1.06, xref="paper", yref="paper",
                       text="travels <b>with</b> →", showarrow=False,
                       font=dict(size=11, color="#c0392b"), xanchor="right")
    fig.add_annotation(x=0.01, y=1.06, xref="paper", yref="paper",
                       text="← travels <b>against</b>", showarrow=False,
                       font=dict(size=11, color="#2471a3"), xanchor="left")
    fig.update_layout(
        template="plotly_white", height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=8, r=8, t=52, b=8),
        title=dict(text=f"<b>Co-expression</b> · seed: {seed}",
                   x=0.5, xanchor="center", y=0.98, font=dict(size=13)),
        xaxis=dict(visible=False, range=[-1.55, 1.55]),
        yaxis=dict(visible=False, range=[-1.35, 1.35],
                   scaleanchor="x", scaleratio=1),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def _coexpr_bars_figure(seed, partners):
    """Diverging horizontal bar chart of co-expression. Genes that travel WITH
    the seed extend right (warm); genes that travel AGAINST extend left (cool).
    Sorted by signed r so the strongest partners sit at the extremes. Clean,
    never overlaps, and each bar is clickable (customdata = gene) to reseed."""
    fig = go.Figure()
    if not partners:
        fig.add_annotation(text=f"No co-expression partners for {seed} at this "
                                f"|r| cutoff", x=0.5, y=0.5, xref="paper",
                           yref="paper", showarrow=False, font=dict(size=12))
        fig.update_layout(template="plotly_white", height=ATLAS_PLOT_HEIGHT,
                          margin=dict(l=10, r=10, t=44, b=10),
                          paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)")
        return fig
    # Sort ascending so the most positive ends up at the TOP of a horizontal bar
    ps = sorted(partners, key=lambda p: p["corr"])
    genes = [p["gene"] for p in ps]
    rs = [p["corr"] for p in ps]
    colors = ["#d6604d" if r >= 0 else "#4393c3" for r in rs]
    fig.add_trace(go.Bar(
        x=rs, y=genes, orientation="h", marker_color=colors,
        customdata=genes,
        text=[f"{r:+.2f}" for r in rs], textposition="outside",
        textfont=dict(size=10), cliponaxis=False,
        hovertemplate="%{y}: r=%{x:+.2f}<extra></extra>"))
    rmax = max(abs(min(rs)), abs(max(rs)), 0.1) * 1.18
    fig.add_vline(x=0, line=dict(color="#888", width=1))
    fig.add_annotation(x=rmax * 0.95, y=1.02, xref="x", yref="paper",
                       text="travels <b>with</b> →", showarrow=False,
                       font=dict(size=10, color="#c0392b"), xanchor="right")
    fig.add_annotation(x=-rmax * 0.95, y=1.02, xref="x", yref="paper",
                       text="← travels <b>against</b>", showarrow=False,
                       font=dict(size=10, color="#2471a3"), xanchor="left")
    fig.update_layout(
        template="plotly_white", height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=8, r=10, t=52, b=30),
        title=dict(text=f"<b>Co-expression</b> · {seed}<br>"
                        f"<span style='font-size:10px;color:#777'>Pearson r "
                        f"(snRNA, log1p) · click a bar to reseed</span>",
                   x=0.02, y=0.97, font=dict(size=13)),
        xaxis=dict(title="correlation r", range=[-rmax, rmax],
                   zeroline=False, gridcolor="#eee"),
        yaxis=dict(automargin=True, tickfont=dict(size=11)),
        bargap=0.3, paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)")
    return fig


# Custom high-contrast scale: dark-violet (low) -> magenta -> amber -> yellow.
# Reads clearly over a dimmed grey tissue backdrop where Viridis/Inferno wash out.
_SPATIAL_SCALE = [[0.0, "#3a2060"], [0.22, "#7b2382"], [0.5, "#d6456b"],
                  [0.76, "#f79341"], [1.0, "#fde725"]]
_SPATIAL_PARTNER_ROW_HEIGHT = 250
_SPATIAL_LOCATOR_ROW_HEIGHT = 240
_COEXPR_TEXT_POSITIONS = [
    "top right", "bottom right", "top left", "bottom left",
    "middle right", "middle left",
]


def _coexpr_text_positions(n):
    return [_COEXPR_TEXT_POSITIONS[i % len(_COEXPR_TEXT_POSITIONS)]
            for i in range(n)]


def _two_col_spatial_layout(n_items):
    """Subplot specs/positions for MERFISH grids.

    Keep landscape slices in two columns, but let an odd final panel span the
    full last row so Plotly does not reserve a blank, over-spaced cell."""
    n_items = int(max(0, n_items))
    if n_items <= 0:
        return 1, 1, [[{}]], []
    ncols = min(2, n_items)
    nrows = int(np.ceil(n_items / ncols))
    specs = [[{} for _ in range(ncols)] for _ in range(nrows)]
    positions = []
    for i in range(n_items):
        is_odd_last = (ncols == 2 and n_items % 2 == 1 and i == n_items - 1)
        if is_odd_last:
            specs[-1][0] = {"colspan": 2}
            specs[-1][1] = None
            positions.append((nrows, 1))
        else:
            positions.append((int(i // ncols) + 1, int(i % ncols) + 1))
    return ncols, nrows, specs, positions


def render_spatial_partner_grid(genes_with_stats, ap_slice, *,
                                population="Full DA", expr_source="Imputed"):
    """Row of coronal sections — a seed gene plus its spatial partners — each
    painted by its OWN expression on ONE section (correct CCF orientation, grey
    tissue backdrop). Marker size AND color are driven by expression and high
    cells are drawn last, so sparse signal pops instead of vanishing.

    genes_with_stats : list of (gene, subtitle) tuples (subtitle e.g. "L=.. r=..").
    customdata carries the gene so a click can reseed."""
    from plotly.subplots import make_subplots
    merfish = _load_merfish()
    if merfish is None or not genes_with_stats:
        return go.Figure()
    obs = merfish.obs
    samp = obs["sample"].astype(str).to_numpy()
    pop = _merfish_population_mask(obs, population)
    keep = (samp == str(ap_slice)) & pop
    if keep.sum() == 0:
        return go.Figure()
    coords = _canonical_slice_coords(merfish, keep, str(ap_slice))
    raster = _get_backdrop_raster(str(ap_slice), merfish)
    data_url, bd = raster if raster else (None, None)
    xr, yr = _square_frame_section(coords, None, pad=0.12)
    n = len(genes_with_stats)
    ncols, nrows, specs, positions = _two_col_spatial_layout(n)
    titles = [t for _, t in genes_with_stats]
    fig = make_subplots(rows=nrows, cols=ncols, specs=specs,
                        subplot_titles=titles,
                        horizontal_spacing=0.018 if ncols > 1 else 0.0,
                        vertical_spacing=0.025 if nrows > 1 else 0.0)
    gene_values = []
    for gene, _ in genes_with_stats:
        meas = _merfish_gene_is_measured(gene)
        src = "measured" if (meas and expr_source == "Measured") else "imputed"
        vec = _get_merfish_gene_vector(str(gene).strip(), True, source=src)
        cv = vec[keep] if vec is not None else np.zeros(int(keep.sum()))
        gene_values.append(cv)
    finite_vals = np.concatenate([
        np.asarray(cv)[np.isfinite(cv)] for cv in gene_values
        if np.isfinite(cv).any()
    ]) if gene_values else np.array([])
    positive_vals = finite_vals[finite_vals > 0]
    if positive_vals.size:
        lo, hi = 0.0, float(np.nanpercentile(positive_vals, 99))
    else:
        lo, hi = 0.0, 1.0
    if not np.isfinite(hi) or hi <= lo:
        hi = float(np.nanmax(finite_vals)) if finite_vals.size else 1.0
    if not np.isfinite(hi) or hi <= lo:
        hi = 1.0
    for i, ((gene, _), cv) in enumerate(zip(genes_with_stats, gene_values), start=1):
        row, col = positions[i - 1]
        norm = np.clip((cv - lo) / max(hi - lo, 1e-9), 0, 1)
        expr_mask = np.isfinite(norm) & (norm > 0.015)
        expr_order = np.where(expr_mask)[0]
        expr_order = expr_order[np.argsort(norm[expr_order])]
        xa = "x" if i == 1 else f"x{i}"
        ya = "y" if i == 1 else f"y{i}"
        if data_url:
            fig.add_layout_image(dict(
                source=data_url, xref=xa, yref=ya, x=bd["x0"], y=bd["y1"],
                sizex=bd["x1"] - bd["x0"], sizey=bd["y1"] - bd["y0"],
                sizing="stretch", layer="below", opacity=0.34), row=row, col=col)
        fig.add_trace(go.Scattergl(
            x=coords[:, 0], y=coords[:, 1], mode="markers",
            marker=dict(size=2.1, color="#64748b", opacity=0.16, line_width=0),
            customdata=[gene] * int(coords.shape[0]),
            hovertemplate=f"<b>{gene}</b><extra></extra>",
            showlegend=False), row=row, col=col)
        if expr_order.size:
            fig.add_trace(go.Scattergl(
                x=coords[expr_order, 0], y=coords[expr_order, 1], mode="markers",
                marker=dict(size=2.4 + 8.0 * norm[expr_order],
                            color=norm[expr_order],
                            colorscale=_SPATIAL_SCALE, cmin=0, cmax=1,
                            opacity=0.94, line_width=0, showscale=(i == n),
                            colorbar=dict(title="expr<br>shared scale",
                                          thickness=9, len=0.42,
                                          x=1.0, xanchor="left", xpad=2,
                                          y=0.5, yanchor="middle")),
                customdata=[gene] * int(expr_order.size),
                hovertemplate=f"<b>{gene}</b><extra></extra>",
                showlegend=False), row=row, col=col)
        elif i == n:
            fig.add_trace(go.Scattergl(
                x=[], y=[], mode="markers",
                marker=dict(size=[], color=[], colorscale=_SPATIAL_SCALE,
                            cmin=0, cmax=1, showscale=True,
                            colorbar=dict(title="expr<br>shared scale",
                                          thickness=9, len=0.42,
                                          x=1.0, xanchor="left", xpad=2,
                                          y=0.5, yanchor="middle")),
                hovertemplate=f"<b>{gene}</b><extra></extra>",
                showlegend=False), row=row, col=col)
        fig.update_xaxes(range=xr, showticklabels=False, showgrid=False,
                         zeroline=False, scaleanchor=ya, scaleratio=1,
                         row=row, col=col)
        fig.update_yaxes(range=yr, showticklabels=False, showgrid=False,
                         zeroline=False, row=row, col=col)
    fig.update_layout(template="plotly_white",
                      height=(_SPATIAL_PARTNER_ROW_HEIGHT * nrows),
                      margin=dict(l=2, r=36, t=28, b=0),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    for a in fig.layout.annotations:
        a.font.size = 11
    return fig


def render_merfish_gene_smallmultiples(
    gene, *, expr_source="Imputed", population="Confident",
    point_size=2.2, log_xform=True, show_backdrop=True):
    """Where a gene lives: per-slice MERFISH small-multiples. Each section's DA
    cells (colored by the gene) are drawn over the real grey tissue and zoomed
    to the cells — same approach as the main canvas, no synthetic atlas. One
    shared color scale across slices so intensities are comparable."""
    from plotly.subplots import make_subplots
    merfish = _load_merfish()
    if merfish is None:
        return go.Figure()
    obs_all = merfish.obs
    samples_all = obs_all["sample"].astype(str).to_numpy()
    pop_mask = _merfish_population_mask(obs_all, population)
    # Only slices that have a tissue backdrop (the 5 bilaterally-symmetric ones).
    slices = [s for s in sorted(
        np.unique(samples_all).tolist(),
        key=lambda s: obs_all.loc[obs_all["sample"] == s, "ap_ord"].iloc[0]
        if "ap_ord" in obs_all else 99)
        if (_get_backdrop_raster(s, merfish) is not None)]
    if not slices:
        slices = sorted(np.unique(samples_all).tolist())
    if not slices:
        return go.Figure()

    use_measured = (expr_source == "Measured" and _merfish_gene_is_measured(gene))
    src = "measured" if use_measured else "imputed"
    vec_full = _get_merfish_gene_vector(str(gene).strip(), log_xform, source=src)
    slice_coords = {}
    slice_keeps = {}
    shared_side = 1.0
    for sl in slices:
        keep = (samples_all == sl) & pop_mask
        if keep.sum() == 0:
            continue
        coords = _canonical_slice_coords(merfish, keep, sl)
        slice_coords[sl] = coords
        slice_keeps[sl] = keep
        shared_side = max(shared_side, _square_frame_side(coords, None, pad=0.12))
    slices = [s for s in slices if s in slice_coords]
    if not slices:
        return go.Figure()

    titles = [f"{s} · AP{int(obs_all.loc[obs_all['sample']==s,'ap_ord'].iloc[0])}"
              for s in slices]
    ncols, nrows, specs, positions = _two_col_spatial_layout(len(slices))
    fig = make_subplots(rows=nrows, cols=ncols, specs=specs,
                        subplot_titles=titles,
                        horizontal_spacing=0.018 if ncols > 1 else 0.0,
                        vertical_spacing=0.025 if nrows > 1 else 0.0)
    lo, hi = ((float(np.nanpercentile(vec_full, 2)),
               float(np.nanpercentile(vec_full, 98)))
              if vec_full is not None and np.isfinite(vec_full).any() else (0, 1))
    for i, sl in enumerate(slices, start=1):
        row, col = positions[i - 1]
        keep = slice_keeps[sl]
        coords = slice_coords[sl]
        xa = "x" if i == 1 else f"x{i}"
        ya = "y" if i == 1 else f"y{i}"
        bd_b = None
        if show_backdrop:
            raster = _get_backdrop_raster(sl, merfish)
            if raster is not None:
                data_url, bd_b = raster
                fig.add_layout_image(dict(
                    source=data_url, xref=xa, yref=ya,
                    x=bd_b["x0"], y=bd_b["y1"], sizex=bd_b["x1"] - bd_b["x0"],
                    sizey=bd_b["y1"] - bd_b["y0"], sizing="stretch",
                    layer="below", opacity=0.7), row=row, col=col)
        cvals = vec_full[keep] if vec_full is not None else np.zeros(int(keep.sum()))
        fig.add_trace(go.Scattergl(
            x=coords[:, 0], y=coords[:, 1], mode="markers",
            marker=dict(size=max(3.0, point_size * 3.2), color=cvals,
                        colorscale=("Inferno" if use_measured else "Viridis"),
                        cmin=lo, cmax=hi, opacity=0.92, line_width=0,
                        showscale=(i == len(slices)),
                        colorbar=dict(title=gene, thickness=10,
                                      len=0.42 if nrows > 1 else 0.8,
                                      x=1.0, xanchor="left", xpad=2,
                                      y=0.5, yanchor="middle")),
            hoverinfo="skip", showlegend=False), row=row, col=col)
        xr, yr = _square_frame_section(coords, None, pad=0.12, side=shared_side)
        fig.update_xaxes(range=xr, showticklabels=False, showgrid=False,
                         zeroline=False, row=row, col=col,
                         scaleanchor=ya, scaleratio=1)
        fig.update_yaxes(range=yr, showticklabels=False, showgrid=False,
                         zeroline=False, row=row, col=col)
    src_tag = ("measured panel counts" if use_measured
               else "imputed" + ("" if _merfish_gene_is_measured(gene)
                                 else " · not in panel"))
    fig.update_layout(
        template="plotly_white", height=_SPATIAL_LOCATOR_ROW_HEIGHT * nrows,
        margin=dict(l=2, r=38, t=30, b=0),
        title=dict(text=f"<b>Anatomical locator</b> · {gene} · {src_tag} · "
                        f"{population} cells", x=0.01, font=dict(size=13)),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    for ann in fig.layout.annotations:
        ann.font.size = 11
    return fig


def _subtype_bar_figure(data, gene, grouping="gaertner"):
    """Mean snRNA log1p expression of `gene` per group, sorted descending. The
    gene<->group bridge. `grouping` selects the label column: gaertner subtypes
    (pred_subtype), yaghmaeian neighborhoods (predicted_NBH), or k-means (km29),
    matching the in-tab Cluster grouping selector."""
    obs = data["obs"]
    idx = data["gene_names_lower"].get(str(gene).lower())
    if grouping == "yaghmaeian" and "predicted_NBH" in obs.columns:
        col, grp_label = "predicted_NBH", "neighborhood"
    elif grouping == "kmeans" and "km29" in obs.columns:
        col, grp_label = "km29", "k-means cluster"
    else:
        col = ("pred_subtype" if "pred_subtype" in obs.columns
               else "predicted_cluster_name")
        grp_label = "subtype"
    if idx is None or col not in obs.columns:
        return go.Figure()
    vec = np.log1p(np.asarray(data["X_csc"][:, idx].todense()).ravel())
    df = pd.DataFrame({"sub": obs[col].astype(str).to_numpy(), "v": vec})
    g = df.groupby("sub")["v"].mean().sort_values(ascending=False)
    # Family color when the label is a "Family:Marker" subtype; else neutral.
    fam = [s.split(":")[0] if ":" in s else s for s in g.index]
    fig = go.Figure(go.Bar(
        x=list(g.index), y=g.values,
        marker_color=[FAMILY_COLORS.get(f, "#7d8aa0") for f in fam],
        hovertemplate="%{x}<br>mean log1p=%{y:.2f}<extra></extra>"))
    fig.update_layout(
        template="plotly_white", height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=46, r=10, t=40, b=120),
        title=dict(text=f"<b>{gene}</b> mean expression by {grp_label}<br>"
                        f"<span style='font-size:10px;color:#777'>snRNA</span>",
                   x=0.02, font=dict(size=13)),
        xaxis=dict(tickangle=-55, tickfont=dict(size=9)),
        yaxis=dict(title="mean log1p"),
        bargap=0.18,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def _snrna_corr_map(data, seed):
    """{gene_lower: Pearson r vs seed} over the snRNA co-expression candidate
    pool (log1p). Missing genes (ultra-sparse, outside the pool) are absent."""
    c = _coexpr_precompute(data)
    idx = c["lower_idx"].get(str(seed).lower())
    if idx is None:
        return {}
    s = np.log1p(np.asarray(c["X"][:, idx].todense()).ravel().astype(np.float64))
    s_mu, s_sd = s.mean(), s.std()
    if s_sd < 1e-9:
        return {}
    dots = (c["Xc"].T @ s) / c["n"]
    corr = (dots - c["mu"] * s_mu) / (c["sd"] * s_sd + 1e-12)
    return {c["cand_names"][j].lower(): float(corr[j])
            for j in range(len(corr))}


def _covariation_scatter_figure(seed, df):
    """Clean 2-axis summary: x = snRNA Pearson r, y = spatial Lee's L. Measured
    genes solid (trustworthy spatial signal), imputed faint. Only the strongest
    handful are labelled (no overlap). Click a point to reseed (customdata)."""
    import plotly.graph_objects as go
    fig = go.Figure()
    # Plain python lists/floats only (Plotly.js throws "indexOf is not a
    # function" on pandas Series / some numpy arrays for array attributes).
    # SVG Scatter (not Scattergl) — only a few hundred points, and it avoids
    # WebGL serialisation quirks.
    def _f(s):
        return [float(v) for v in s]

    def _s(s):
        return [str(v) for v in s]
    imp = df[~df["meas"]]
    if len(imp):
        fig.add_trace(go.Scatter(
            x=_f(imp["r"]), y=_f(imp["L"]), mode="markers", name="imputed",
            marker=dict(size=5, color="#d7dbe2", opacity=0.5, line_width=0),
            customdata=_s(imp["gene"]),
            hovertemplate="%{customdata}<extra></extra>"))
    ms = df[df["meas"]]
    fig.add_trace(go.Scatter(
        x=_f(ms["r"]), y=_f(ms["L"]), mode="markers", name="measured panel",
        marker=dict(size=9, color=_f(ms["L"]), colorscale="Plasma",
                    showscale=False, opacity=0.9,
                    line=dict(width=0.6, color="white")),
        customdata=_s(ms["gene"]), hovertemplate="<b>%{customdata}</b><br>"
        "spatial L=%{y:.2f}<br>snRNA r=%{x:.2f}<extra></extra>"))
    coupled = ms[ms["r"] > 0.25].nlargest(3, "L")
    niche = ms[ms["r"] < 0.18].nlargest(3, "L")
    lab = pd.concat([coupled, niche]).drop_duplicates("gene")
    if len(lab):
        # Ring the labelled points, then REPEL each label off its dot with a
        # thin leader line so text never overprints a marker, a neighbour
        # label, or the dashed crosshair. Points right of the r-threshold push
        # their labels rightward, points left push leftward; a small offset
        # cycle staggers near-coincident points (e.g. Chrna6 / Slc6a3).
        fig.add_trace(go.Scatter(
            x=_f(lab["r"]), y=_f(lab["L"]), mode="markers",
            marker=dict(size=12, color="rgba(255,255,255,0)",
                        line=dict(width=1.5, color="#111827")),
            hoverinfo="skip", showlegend=False))
        _right = [(40, -22), (50, 10), (44, -4), (38, -40)]
        _left = [(-42, -22), (-52, 10), (-46, -4), (-40, -40)]
        _ri = _li = 0
        for _, row in lab.iterrows():
            rr = float(row["r"]); LL = float(row["L"]); g = str(row["gene"])
            if rr >= 0.18:
                ax, ay = _right[_ri % len(_right)]; _ri += 1
            else:
                ax, ay = _left[_li % len(_left)]; _li += 1
            fig.add_annotation(
                x=rr, y=LL, text=g, showarrow=True, ax=ax, ay=ay,
                axref="pixel", ayref="pixel", arrowhead=0, arrowwidth=0.8,
                arrowcolor="#9aa3b8", font=dict(size=10, color="#111827"),
                bgcolor="rgba(255,255,255,0.80)", borderpad=1)
    lmed = float(df["L"].quantile(0.6))
    # layer="below" so the dashed reference lines sit under the labelled markers
    # and gene text instead of cutting across them.
    fig.add_hline(y=lmed, line=dict(color="#c2c8d2", width=1, dash="dot"),
                  layer="below")
    fig.add_vline(x=0.18, line=dict(color="#c2c8d2", width=1, dash="dot"),
                  layer="below")
    fig.update_layout(
        template="plotly_white", height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=66, r=12, t=30, b=42),
        xaxis=dict(title="snRNA co-expression (Pearson r)", zeroline=False,
                   gridcolor="#eee"),
        yaxis=dict(title=dict(text="spatial co-variation (Lee's L)",
                              standoff=8), zeroline=False, gridcolor="#eee"),
        showlegend=True, legend=dict(orientation="h", y=1.03, x=1, xanchor="right",
                                     font=dict(size=9)),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


_MODULE_PALETTE = ["#2c7fb8", "#d95f0e", "#31a354", "#756bb1", "#c51b8a",
                   "#e6ab02", "#1b9e77", "#a6761d", "#5e5e5e", "#e7298a"]


def render_module_network(modules, seed):
    """geneSCOPE-style spatial gene-module network. Nodes = genes, edges =
    spatial Lee's L, color = module, size = hubness. The seed's module is lit,
    others dimmed; click a node to reseed. Plain-list attributes only (Plotly.js
    rejects pandas/numpy for these)."""
    import plotly.graph_objects as go
    from collections import defaultdict
    nodes = modules["nodes"]
    edges = modules["edges"]
    g2m = modules["gene2mod"]
    seed_mod = g2m.get(seed)
    maxdeg = modules["maxdeg"] or 1.0
    fig = go.Figure()
    ex, ey = [], []
    for e in edges:
        ex += [e["x0"], e["x1"], None]
        ey += [e["y0"], e["y1"], None]
    fig.add_trace(go.Scatter(x=ex, y=ey, mode="lines",
                  line=dict(color="#dadee5", width=1), hoverinfo="skip",
                  showlegend=False))
    by_mod = defaultdict(list)
    for n in nodes:
        by_mod[n["mod"]].append(n)
    for m, ns in sorted(by_mod.items()):
        col = _MODULE_PALETTE[m % len(_MODULE_PALETTE)]
        op = 0.95 if (seed_mod is None or m == seed_mod) else 0.28
        fig.add_trace(go.Scatter(
            x=[float(n["x"]) for n in ns], y=[float(n["y"]) for n in ns],
            mode="markers",
            marker=dict(size=[8.0 + 20.0 * n["deg"] / maxdeg for n in ns],
                        color=col, opacity=op,
                        line=dict(width=0.6, color="white")),
            customdata=[str(n["gene"]) for n in ns],
            hovertemplate="<b>%{customdata}</b><extra></extra>",
            showlegend=False))
    # "Main nodes": every gene in the seed (lit) module, PLUS the top hub of
    # each other module so each visible cluster is named without crowding.
    if seed_mod is not None:
        lab = [n for n in nodes if n["mod"] == seed_mod]
        other = defaultdict(list)
        for n in nodes:
            if n["mod"] != seed_mod:
                other[n["mod"]].append(n)
        for _m, ns in other.items():
            lab.append(max(ns, key=lambda n: n["deg"]))
    else:
        lab = sorted(nodes, key=lambda n: -n["deg"])[:10]
    labset = {n["gene"] for n in lab} | {seed}
    ln = [n for n in nodes if n["gene"] in labset]
    if ln:
        # Ring each labelled node, then REPEL its label outward from the graph
        # centroid with a thin leader line (fixed pixel offset) so text leaves
        # the dense hub and never overprints a node, an edge, or a neighbour.
        cx = sum(float(n["x"]) for n in nodes) / len(nodes)
        cy = sum(float(n["y"]) for n in nodes) / len(nodes)
        fig.add_trace(go.Scatter(
            x=[float(n["x"]) for n in ln], y=[float(n["y"]) for n in ln],
            mode="markers",
            marker=dict(size=14, color="rgba(255,255,255,0)",
                        line=dict(width=1.3, color="#111827")),
            hoverinfo="skip", showlegend=False))
        for n in ln:
            x = float(n["x"]); y = float(n["y"])
            a = math.atan2(y - cy, x - cx)
            r = math.hypot(x - cx, y - cy) or 1.0
            # longer leader for hub-ish nodes near the centre so they clear it
            R = 24.0 + 14.0 * max(0.0, 1.0 - r / (0.5 + r))
            ax = R * math.cos(a)
            ay = -R * math.sin(a)
            is_main = (seed_mod is None or n["mod"] == seed_mod)
            txt = f"{n['gene']} (seed)" if n["gene"] == seed else str(n["gene"])
            fig.add_annotation(
                x=x, y=y, text=txt, showarrow=True, ax=ax, ay=ay,
                axref="pixel", ayref="pixel", arrowhead=0, arrowwidth=0.7,
                arrowcolor="#cbd5e1", borderpad=1,
                bgcolor="rgba(255,255,255,0.72)",
                font=dict(size=9,
                          color="#111827" if is_main else "#9aa3b2"))
    sn = next((n for n in nodes if n["gene"] == seed), None)
    if sn:
        fig.add_trace(go.Scatter(
            x=[float(sn["x"])], y=[float(sn["y"])], mode="markers",
            marker=dict(size=20, color="rgba(0,0,0,0)",
                        line=dict(width=2.5, color="#111")),
            hoverinfo="skip", showlegend=False))
    # pad the data range ~18% so outward radial labels have room and are not
    # clipped at the figure edge.
    xs = [float(n["x"]) for n in nodes]
    ys = [float(n["y"]) for n in nodes]
    xr = (max(xs) - min(xs)) or 1.0
    yr = (max(ys) - min(ys)) or 1.0
    fig.update_layout(
        template="plotly_white", height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=4, r=4, t=30, b=42),
        xaxis=dict(visible=False,
                   range=[min(xs) - 0.18 * xr, max(xs) + 0.18 * xr]),
        yaxis=dict(visible=False,
                   range=[min(ys) - 0.14 * yr, max(ys) + 0.14 * yr]),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def build_spatial_companions_tab(data, widgets, callbacks):
    """Brain-forward spatial co-variation. Seed a gene → see the genes that share
    its tissue territory (Lee's L over the MERFISH sections) painted on the real
    coronal slices, ranked alongside per-cell co-expression (snRNA Pearson r).
    Clicking a gene reseeds and recolors the main UMAP + MERFISH canvas."""
    from .spatial_covariation import lee_l_vs_seed, gene_modules
    merfish = _load_merfish()
    obs = merfish.obs if merfish is not None else None
    # measured-panel genes are the meaningful, trustworthy spatial seeds
    if merfish is not None:
        meas_names = sorted(np.asarray(merfish.var_names)[
            merfish.var["measured_in_merfish"].to_numpy().astype(bool)].tolist())
    else:
        meas_names = list(data.get("gene_names", []))
    default_seed = "Th" if "Th" in set(meas_names) else (
        meas_names[0] if meas_names else "")

    # backdrop AP slices, rostral→caudal, labelled AP{ord}
    ap_opts = {}
    default_ap = None
    if obs is not None:
        sls = [s for s in sorted(np.unique(obs["sample"].astype(str)).tolist(),
               key=lambda s: obs.loc[obs["sample"] == s, "ap_ord"].iloc[0]
               if "ap_ord" in obs else 99)
               if _get_backdrop_raster(s, merfish) is not None]
        for s in sls:
            ap_opts[f"AP{int(obs.loc[obs['sample']==s,'ap_ord'].iloc[0])}"] = s
        # default = the AP level with the most DA cells
        if sls:
            counts = {s: int((obs["sample"].astype(str) == s).sum()) for s in sls}
            default_ap = max(counts, key=counts.get)

    # name="" on every widget: the uppercase _ctrl_label header is the only
    # label, so all four controls share one baseline (no second label shoving
    # some inputs down, which was the horizontal-misalignment cause).
    seed_input = pn.widgets.AutocompleteInput(
        name="", options=list(meas_names), value=default_seed,
        case_sensitive=False, min_characters=1, search_strategy="includes",
        width=230)
    universe = pn.widgets.RadioButtonGroup(
        name="", options=["Measured", "+ Imputed"], value="Measured", width=190)
    ap_select = pn.widgets.Select(
        name="", options=list(ap_opts.keys()) or ["—"],
        value=(f"AP{int(obs.loc[obs['sample']==default_ap,'ap_ord'].iloc[0])}"
               if default_ap is not None else "—"), width=110)
    npart = pn.widgets.IntSlider(name="", start=3, end=7, value=5,
                                 step=1, width=150)

    grid_pane = pn.pane.Plotly(height=2 * _SPATIAL_PARTNER_ROW_HEIGHT,
                               config={"displayModeBar": False},
                               sizing_mode="stretch_width")
    scatter_pane = pn.pane.Plotly(height=ATLAS_PLOT_HEIGHT,
                                  config={"displayModeBar": False},
                                  sizing_mode="stretch_width")
    locator_pane = pn.pane.Plotly(height=2 * _SPATIAL_LOCATOR_ROW_HEIGHT,
                                  config={"displayModeBar": False},
                                  sizing_mode="stretch_width")
    network_pane = pn.pane.Plotly(height=ATLAS_PLOT_HEIGHT,
                                  config={"displayModeBar": False},
                                  sizing_mode="stretch_width")
    # Compact seed status line that sits directly under the controls (gets
    # rewritten by _render with "Seed X · Measured · N partners").
    status_label = pn.pane.HTML(
        "<div style='font-size:12px;color:#475569;'>Seed</div>",
        margin=(0, 0, 0, 4),
    )
    # Per-plot headers, each placed above the column it labels in analytics_row
    # (left = scatter, right = network) rather than one shared caption band.
    scatter_header = _header_help(
        "<span style='font-size:13px;font-weight:700;color:#0f172a;'>"
        "Co-expression summary</span>",
        "X is per-cell co-expression with the seed (snRNA Pearson r on "
        "log1p counts). Y is spatial co-variation with the seed across "
        "MERFISH sections (Lee's L, a bivariate spatial cross-correlation). "
        "High Y with low X means shared territory, different cells.",
        "Co-expression summary help", margin=(0, 0, 0, 4))
    network_header = _header_help(
        "<span style='font-size:13px;font-weight:700;color:#0f172a;'>"
        "Click genes to reseed</span>",
        "The most spatially variable genes, clustered by pairwise spatial "
        "co-variation (Lee's L, agglomerative) into modules and laid out "
        "force-directed. Node size is connectivity, color is module. Click "
        "any point, bar, or gene node to re-seed the linked views.",
        "Spatial gene modules help", margin=(0, 0, 0, 4))

    def _color_main_views(seed):
        if not seed:
            return
        try:
            widgets["color_mode"].value = "Gene"
            widgets["gene_input"].value = seed
        except Exception:
            pass

    def _render(*_e):
        seed = (seed_input.value or default_seed).strip()
        uni = "imputed" if str(universe.value).startswith("+") else "measured"
        disp = "Measured" if uni == "measured" else "Imputed"
        res = lee_l_vs_seed(merfish, seed, universe=uni) if merfish is not None else None
        if res is None:
            grid_pane.height = 300
            grid_pane.object = go.Figure().update_layout(
                annotations=[dict(text=f"'{seed}' has no MERFISH signal",
                                  x=0.5, y=0.5, xref="paper", yref="paper",
                                  showarrow=False)])
            return
        names, L, ism = res
        cmap = _snrna_corr_map(data, seed)
        df = pd.DataFrame({"gene": names, "L": L, "meas": ism})
        df["r"] = [cmap.get(g.lower(), np.nan) for g in df["gene"]]
        df = df[df["gene"] != seed]
        part = df.sort_values("L", ascending=False).head(int(npart.value))
        items = [(seed, f"{seed} · seed")]
        for _, row in part.iterrows():
            rr = "" if np.isnan(row["r"]) else f" · r={row['r']:+.2f}"
            items.append((row["gene"], f"{row['gene']} · L={row['L']:.2f}{rr}"))
        ap_slice = ap_opts.get(ap_select.value, default_ap)
        grid_fig = render_spatial_partner_grid(
            items, ap_slice, population="Full DA", expr_source=disp)
        grid_pane.height = int(grid_fig.layout.height or 340)
        grid_pane.object = grid_fig
        scatter_pane.object = _covariation_scatter_figure(seed, df.dropna(subset=["r"]))
        try:
            network_pane.object = render_module_network(
                gene_modules(merfish), seed)
        except Exception:
            pass
        try:
            locator_fig = render_merfish_gene_smallmultiples(
                seed, expr_source=disp, population="Full DA", point_size=1.9)
            locator_pane.height = int(locator_fig.layout.height or 320)
            locator_pane.object = locator_fig
        except Exception:
            pass
        status_label.object = (
            "<div style='font-size:12px;color:#475569;'>"
            f"Seed <b style='color:#0f172a'>{html.escape(seed)}</b> · "
            f"{disp} · {int(npart.value)} partners</div>")

    def _on_seed(*_e):
        _render()
        _color_main_views((seed_input.value or "").strip())

    def _grid_click(_evt):
        cd = grid_pane.click_data
        if cd and cd.get("points"):
            g = cd["points"][0].get("customdata")
            if g and g != seed_input.value:
                seed_input.value = str(g)

    def _pt_click(pane):
        def _h(_evt):
            cd = pane.click_data
            if cd and cd.get("points"):
                g = cd["points"][0].get("customdata")
                if g and g != seed_input.value:
                    seed_input.value = str(g)
        return _h

    seed_input.param.watch(_on_seed, "value")
    universe.param.watch(_render, "value")
    ap_select.param.watch(_render, "value")
    npart.param.watch(_render, "value")
    grid_pane.param.watch(_grid_click, "click_data")
    scatter_pane.param.watch(_pt_click(scatter_pane), "click_data")
    network_pane.param.watch(_pt_click(network_pane), "click_data")
    _render()

    controls = pn.Row(
        pn.Column(_ctrl_label("Seed gene"), seed_input, width=240),
        pn.Column(_ctrl_label("Gene universe"), universe, width=200),
        pn.Column(_ctrl_label("Section"), ap_select, width=120),
        pn.Column(_ctrl_label("Partners"), npart, width=160),
        sizing_mode="stretch_width",
        styles={"align-items": "flex-start", "gap": "16px",
                "flex-wrap": "wrap"},
    )
    _div = lambda: pn.pane.HTML(
        "<div style='border-top:1px solid #eef0f3;margin:5px 0'></div>",
        sizing_mode="stretch_width")
    analytics_row = pn.Row(
        pn.Column(scatter_header, scatter_pane, sizing_mode="stretch_width",
                  styles={"flex": "1 1 0", "min-width": "0"}),
        pn.Column(network_header, network_pane, sizing_mode="stretch_width",
                  styles={"flex": "1 1 0", "min-width": "0"}),
        sizing_mode="stretch_width", styles={"gap": "8px"})
    return pn.Column(
        controls, status_label, _div(), analytics_row, _div(),
        grid_pane, _div(), locator_pane,
        sizing_mode="stretch_width", styles={"gap": "4px"})


# Spatial DE tab — MERINGUE spatially variable genes for MERFISH (DE tab mode)
# ===========================================================================
def _spatial_de_scatter(df):
    """Moran's I vs -log10(p_adj) scatter (volcano-like). Measured panel genes
    solid; imputed faded. Click a point to color the linked views by that gene."""
    import numpy as _np
    meas = df["measured"].to_numpy().astype(bool)
    padj = _np.clip(df["p_adj"].to_numpy().astype(float), 1e-300, 1.0)
    y = -_np.log10(padj)
    x = df["morans_I"].to_numpy().astype(float)
    genes = df["gene"].astype(str).to_numpy()
    fig = go.Figure()
    for mask, name, color, op in (
        (meas, "measured panel", "#7b2d8e", 0.85),
        (~meas, "imputed", "#9aa3b2", 0.45),
    ):
        if not mask.any():
            continue
        fig.add_trace(go.Scattergl(
            x=x[mask], y=y[mask], mode="markers", name=name,
            marker=dict(size=6, color=color, opacity=op,
                        line=dict(width=0)),
            customdata=genes[mask],
            hovertemplate="%{customdata}<br>Moran's I=%{x:.3f}"
                          "<br>-log10 p_adj=%{y:.1f}<extra></extra>"))
    fig.add_vline(x=0, line=dict(color="rgba(0,0,0,0.25)", width=1, dash="dot"))
    fig.add_hline(y=-_np.log10(0.05),
                  line=dict(color="rgba(192,57,43,0.5)", width=1, dash="dash"))
    fig.update_layout(
        title=dict(text="<b>Spatial variability</b> · Moran's I vs significance",
                   font=dict(size=13)),
        xaxis_title="Moran's I (spatial autocorrelation)",
        yaxis_title="-log10(p_adj)",
        template="plotly_white", height=ATLAS_PLOT_HEIGHT,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
        margin=dict(l=60, r=16, t=58, b=48))
    return fig


def build_spatial_de_tab(data, widgets, callbacks):
    """Spatial differential expression for MERFISH via the R MERINGUE package.

    Ranks genes by Moran's I spatial autocorrelation within a coronal section
    (the spatial analog of DE: "which genes are spatially structured here").
    Panel-only = trustworthy measured probes; + Imputed = exploratory (imputed
    genes inherit spatial structure from the imputation). Degrades gracefully
    when the R/rpy2/MERINGUE backend is absent."""
    from . import spatial_de_meringue as M
    merfish = _load_merfish()

    ap_opts, default_label = {}, None
    if merfish is not None and "sample" in merfish.obs.columns:
        obs = merfish.obs
        sls = sorted(
            np.unique(obs["sample"].astype(str)).tolist(),
            key=lambda s: obs.loc[obs["sample"] == s, "ap_ord"].iloc[0]
            if "ap_ord" in obs.columns else 99)
        for s in sls:
            lab = (f"AP{int(obs.loc[obs['sample']==s,'ap_ord'].iloc[0])}"
                   if "ap_ord" in obs.columns else str(s))
            ap_opts[lab] = s
        if sls:
            counts = {s: int((obs["sample"].astype(str) == s).sum()) for s in sls}
            best = max(counts, key=counts.get)
            default_label = next(k for k, v in ap_opts.items() if v == best)

    section_sel = pn.widgets.Select(
        name="Section", options=list(ap_opts.keys()) or ["-"],
        value=default_label or (list(ap_opts.keys())[0] if ap_opts else "-"),
        width=130)
    universe_sel = pn.widgets.RadioButtonGroup(
        name="", options=["Measured", "+ Imputed"], value="Measured", width=210)
    run_btn = pn.widgets.Button(
        name="Run spatial DE", button_type="primary", width=170)
    progress = pn.indicators.Progress(active=False, visible=False,
                                      width=260, bar_color="primary")
    status = pn.pane.Markdown(
        "*Pick a section and gene universe, then Run. Spatial DE ranks genes by "
        "Moran's I spatial autocorrelation (MERINGUE, Delaunay graph) within the "
        "section. Click a gene to color the linked snRNA + MERFISH views.*",
        styles={"color": "#475569", "font-size": "12.5px"})
    warn = pn.pane.HTML("", sizing_mode="stretch_width")
    table_box = pn.Column(sizing_mode="stretch_width")
    plot_box = pn.Column(sizing_mode="stretch_width")

    def _color_views(gene):
        try:
            widgets["color_mode"].value = "Gene"
            widgets["gene_input"].value = str(gene)
        except Exception:
            pass

    def _render(_e=None):
        if merfish is None:
            status.object = "**MERFISH data unavailable for spatial DE.**"
            return
        section = ap_opts.get(section_sel.value)
        if section is None:
            status.object = "**Pick a section.**"
            return
        uni = "imputed" if str(universe_sel.value).startswith("+") else "measured"
        progress.active = True
        progress.visible = True
        try:
            df = M.compute_svgs(merfish, section, universe=uni)
        except M.MeringueUnavailable as exc:
            status.object = (
                "**Spatial DE backend not installed.** This mode needs the R "
                "`MERINGUE` package and `rpy2`. The rest of the app works "
                f"without it.\n\n<small>{html.escape(str(exc))}</small>")
            table_box.clear()
            plot_box.clear()
            warn.object = ""
            return
        except Exception as exc:  # noqa: BLE001
            status.object = f"**Spatial DE error:** {html.escape(str(exc))}"
            return
        finally:
            progress.active = False
            progress.visible = False

        if uni == "imputed":
            warn.object = (
                "<div style='background:#fffbeb;border:1px solid #fcd34d;"
                "border-radius:6px;padding:6px 10px;font-size:12px;color:#92400e;"
                "margin:2px 0;'>Imputed genes inherit spatial structure partly "
                "from CCA imputation - treat their Moran's I as exploratory, not "
                "measured signal. Measured panel genes are the trustworthy "
                "spatial readout.</div>")
        else:
            warn.object = ""

        nsig = int((df["p_adj"] < 0.05).sum())
        cap = df.attrs.get("capped_note")
        status.object = (
            f"**{section_sel.value} · {universe_sel.value}** - {len(df):,} genes, "
            f"**{nsig:,} spatially variable** (p_adj < 0.05), "
            f"n = {df.attrs.get('n_cells', 0):,} cells"
            + (f" · {cap}" if cap else ""))

        disp = df.head(50).copy()
        disp["Moran's I"] = disp["morans_I"].round(3)
        disp["p_adj"] = disp["p_adj"].map(
            lambda v: f"{v:.1e}" if v == v else "NA")
        disp["% cells"] = (disp["pct_cells"] * 100).round(0).astype("Int64")
        disp["type"] = np.where(disp["measured"], "measured", "imputed")
        disp = disp[["gene", "Moran's I", "p_adj", "% cells", "type"]]
        table_box.clear()
        tab = pn.widgets.Tabulator(
            disp, pagination="local", page_size=15, sizing_mode="stretch_width",
            height=340, show_index=False, disabled=True)

        def _on_click(ev):
            if ev.column == "gene" and ev.value:
                _color_views(ev.value)
        tab.on_click(_on_click)
        table_box.append(tab)

        plot_box.clear()
        scat = pn.pane.Plotly(_spatial_de_scatter(df),
                              sizing_mode="stretch_width", min_height=380,
                              config={"displayModeBar": False})

        def _on_pt(_evt):
            cd = scat.click_data
            if cd and cd.get("points"):
                g = cd["points"][0].get("customdata")
                if g:
                    _color_views(g)
        scat.param.watch(_on_pt, "click_data")
        plot_box.append(scat)

    run_btn.on_click(_render)

    controls = pn.Row(
        pn.Column(_ctrl_label("Section"), section_sel, width=150),
        pn.Column(_ctrl_label("Gene universe"), universe_sel, width=230),
        pn.Column(pn.pane.HTML("<div style='height:18px'></div>"), run_btn,
                  width=185),
        progress,
        sizing_mode="stretch_width",
        styles={"align-items": "flex-end", "gap": "12px", "flex-wrap": "wrap"})

    return pn.Column(
        _header_help(
            '<span style="font-size:13px;color:#334155;font-weight:600;">'
            'Spatially variable genes</span>',
            "Spatially variable genes per section via the R MERINGUE "
            "package: a Delaunay neighbor graph (getSpatialNeighbors), then "
            "per-gene Moran's I (getSpatialPatterns), BH-corrected.",
            "Spatial DE help", margin=(6, 0, 2, 2)),
        controls, warn, status,
        pn.Row(
            pn.Column(table_box, sizing_mode="stretch_width",
                      styles={"flex": "1 1 0", "min-width": "0"}),
            pn.Column(plot_box, sizing_mode="stretch_width",
                      styles={"flex": "1 1 0", "min-width": "0"}),
            sizing_mode="stretch_width", styles={"gap": "10px"}),
        sizing_mode="stretch_width", styles={"gap": "6px"})


# Gene Programs tab — drives main snRNA UMAP coloring (no mini-UMAP)
# ===========================================================================
def build_gene_programs_tab(data, widgets, callbacks):
    """Per-cluster Pearson-residual PCA programs. Top control bar, info chips,
    interactive scree strip, tornado loading bars, on-demand ORA enrichment.
    Clicking a gene bar pushes it into the main UMAP color mode; clicking a
    scree bar switches the active PC."""
    if not PROG_DIR.exists():
        return pn.Column(pn.pane.Markdown(
            "### Gene programs — precompute not found\n"
            "Run `scripts/precompute_gene_programs.py`."))
    store = shared_store()

    avail_raw = [g for g in ("gaertner", "yaghmaeian", "kmeans")
                 if (PROG_DIR / g).exists()]
    if not avail_raw:
        return pn.Column(pn.pane.Markdown(
            "### Gene programs — no bundles found"))

    GROUPING_LABELS = {"gaertner": "Gaertner and Oram",
                       "yaghmaeian": "Yaghmaeian", "kmeans": "Consensus"}
    grouping_select = pn.widgets.RadioButtonGroup(
        name="Grouping",
        options={GROUPING_LABELS[g]: g for g in avail_raw},
        value=avail_raw[0],
        button_type="default", button_style="outline",
        sizing_mode="stretch_width",
    )
    cluster_select = pn.widgets.Select(
        name="", options=[], sizing_mode="stretch_width")
    # PC selection is now driven by the scree strip; we keep this widget as
    # the canonical param-watchable value source but don't add it to the
    # rendered layout.
    pc_select = pn.widgets.Select(name="", options=[], width=120)

    apply_btn = pn.widgets.Button(
        name="Color UMAP + MERFISH by this program",
        button_type="primary", width=340)
    clear_btn = pn.widgets.Button(
        name="✕ Clear overlay", button_type="light", width=160)
    library_select = pn.widgets.Select(
        name="",
        options=["MSigDB_Hallmark_2020", "GO_Biological_Process_2025",
                 "KEGG_2019_Mouse", "Reactome_Pathways_2024",
                 "WikiPathways_2024_Mouse"],
        value="MSigDB_Hallmark_2020", width=240,
    )
    enrich_btn = pn.widgets.Button(
        name="Enrich top loadings", button_type="default", width=190)

    info_chip = pn.pane.HTML(
        "", sizing_mode="stretch_width",
        styles={"background": "transparent"},
    )
    enrich_pane = pn.pane.HTML(
        "<span style='color:#94a3b8;font-size:13px;'>"
        "No enrichment run yet — pick a library and click "
        "<b>Enrich top loadings</b> to run live ORA.</span>",
        sizing_mode="stretch_width",
        styles={"background": "transparent"},
    )
    scree_pane = pn.pane.Plotly(height=130, sizing_mode="stretch_width",
                                config={"displayModeBar": False})
    loading_pane = pn.pane.Plotly(height=580, sizing_mode="stretch_width",
                                  config={"displayModeBar": False})

    state = {"scores": None, "loadings": None, "meta": None}

    def _populate_clusters(*_e):
        gdir = PROG_DIR / grouping_select.value
        cats = sorted([p.name for p in gdir.iterdir() if p.is_dir()])
        cluster_select.options = cats
        if cats and cluster_select.value not in cats:
            cluster_select.value = cats[0]

    # Per-(grouping, cluster) bundle cache so toggling clusters or
    # switching back to a previously-loaded grouping/cluster pair is
    # instant. Each bundle is ~5-10 MB of parquet+JSON; caching 50-60
    # cluster bundles fits well under the Space's memory budget.
    _prog_cache: dict[tuple[str, str], dict] = {}

    def _load_cluster(*_e):
        cache_key = (grouping_select.value, _safe(cluster_select.value))
        cached = _prog_cache.get(cache_key)
        if cached is not None:
            state.update(cached)
            pcs = list(state["scores"].columns)
            pc_select.options = pcs
            if pc_select.value not in pcs:
                pc_select.value = pcs[0]
            _render_all()
            return
        gdir = PROG_DIR / grouping_select.value / _safe(cluster_select.value)
        if not gdir.exists():
            info_chip.object = (
                f"<span style='color:#b91c1c;font-size:13px;'>"
                f"No bundle for {cluster_select.value}</span>")
            return
        state["scores"] = pd.read_parquet(gdir / "scores.parquet")
        state["loadings"] = pd.read_parquet(gdir / "loadings.parquet")
        state["meta"] = json.loads((gdir / "meta.json").read_text())
        _prog_cache[cache_key] = {
            "scores": state["scores"],
            "loadings": state["loadings"],
            "meta": state["meta"],
        }
        pcs = list(state["scores"].columns)
        pc_select.options = pcs
        if pc_select.value not in pcs:
            pc_select.value = pcs[0]
        enrich_pane.object = (
            "<span style='color:#94a3b8;font-size:13px;'>"
            "No enrichment run yet — pick a library and click "
            "<b>Enrich top loadings</b> to run live ORA.</span>")
        _render_all()

    def _render_all(*_e):
        _render_info()
        _render_scree()
        _render_loadings()

    def _render_info():
        meta = state.get("meta")
        if meta is None or not pc_select.value:
            info_chip.object = ""
            return
        pc = pc_select.value
        var_exp = float(meta.get("var_explained", {}).get(pc, float("nan")))
        n_cells = int(meta.get("n_cells", 0))
        K = int(meta.get("K", 0))
        fam = _family_for_label(cluster_select.value) or "—"
        fam_color = FAMILY_COLORS.get(fam, "#374151")

        chip = ("display:inline-block;padding:4px 10px;border-radius:999px;"
                "font-size:12.5px;margin:0 6px 4px 0;background:#f1f5f9;"
                "color:#0f172a;border:1px solid #e2e8f0;font-weight:500;")
        family_chip = (
            f"<span style='{chip}background:{fam_color}1a;"
            f"border-color:{fam_color}55;color:{fam_color};font-weight:600;'>"
            f"● {fam}</span>"
        )
        var_chip = (
            f"<span style='{chip}background:#ecfdf5;border-color:#a7f3d0;"
            f"color:#065f46;font-weight:600;'>"
            f"var explained = {var_exp:.1%}</span>"
        )
        info_chip.object = (
            f"<div style='display:flex;flex-wrap:wrap;align-items:baseline;"
            f"gap:14px;margin:4px 0 0 0;'>"
            f"<div style='font-size:20px;font-weight:700;color:#0f172a;"
            f"letter-spacing:-0.01em;'>{cluster_select.value}</div>"
            f"<div style='display:flex;flex-wrap:wrap;align-items:center;'>"
            f"{family_chip}"
            f"<span style='{chip}'>{pc}</span>"
            f"<span style='{chip}'>K = {K}</span>"
            f"<span style='{chip}'>{n_cells:,} cells</span>"
            f"{var_chip}"
            f"</div></div>"
        )

    def _render_scree():
        meta = state.get("meta")
        scores = state.get("scores")
        if meta is None or scores is None or not pc_select.value:
            scree_pane.object = go.Figure()
            return
        var_map = meta.get("var_explained", {}) or {}
        pcs = list(scores.columns)
        ve = [float(var_map.get(p, 0.0)) * 100 for p in pcs]
        selected = pc_select.value
        fam = _family_for_label(cluster_select.value)
        fam_color = FAMILY_COLORS.get(fam, "#374151") if fam else "#374151"
        colors = [fam_color if p == selected else "#cbd5e1" for p in pcs]
        ticktext = [
            f"<b style='color:#0f172a;'>{p}</b><br>"
            f"<span style='color:{fam_color};font-weight:600;'>"
            f"{var_map.get(p,0)*100:.1f}%</span>"
            if p == selected else
            f"<span style='color:#64748b;'>{p}</span><br>"
            f"<span style='color:#94a3b8;'>"
            f"{var_map.get(p,0)*100:.1f}%</span>"
            for p in pcs
        ]
        fig = go.Figure(go.Bar(
            x=pcs, y=ve,
            marker=dict(color=colors, line=dict(width=0)),
            customdata=pcs,
            hovertemplate=("<b>%{customdata}</b>  var=%{y:.2f}%  "
                           "(click to switch)<extra></extra>"),
            showlegend=False,
        ))
        fig.update_xaxes(tickmode="array", tickvals=pcs, ticktext=ticktext,
                         tickfont=dict(size=11),
                         showgrid=False, zeroline=False, fixedrange=True)
        fig.update_yaxes(visible=False, showgrid=False, zeroline=False,
                         fixedrange=True)
        fig.update_layout(
            template="plotly_white", font=dict(family=PLOTLY_FONT),
            margin=dict(l=8, r=8, t=4, b=4), height=120,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            uirevision="gp_scree", bargap=0.45,
        )
        scree_pane.object = fig

    def _render_loadings():
        loadings = state.get("loadings")
        if loadings is None or not pc_select.value:
            loading_pane.object = go.Figure()
            return
        pc = pc_select.value
        v = loadings.loc[pc].dropna().sort_values()
        bottom = v.head(10)             # 10 most-negative loadings
        top = v.tail(10).iloc[::-1]     # 10 most-positive, biggest first

        # Tornado: positive (red) on the right, negative (blue) on the left;
        # share a single y-axis with a small spacer between the two groups.
        pos_genes = top.index.tolist()[::-1]    # largest at the top
        pos_vals = top.values[::-1]
        neg_genes = bottom.index.tolist()
        neg_vals = bottom.values

        fig = go.Figure()
        if len(neg_vals):
            cmin_neg = float(np.min(neg_vals))
            fig.add_trace(go.Bar(
                y=neg_genes, x=neg_vals, orientation="h",
                marker=dict(
                    color=neg_vals,
                    colorscale=[[0.0, "#1d4ed8"], [1.0, "#dbeafe"]],
                    cmin=cmin_neg, cmax=0.0, line=dict(width=0),
                ),
                customdata=neg_genes,
                hovertemplate=("<b>%{customdata}</b>  loading=%{x:.3f}"
                               "  (click → color UMAP)<extra></extra>"),
                showlegend=False, name="negative",
            ))
        if len(pos_vals):
            cmax_pos = float(np.max(pos_vals))
            fig.add_trace(go.Bar(
                y=pos_genes, x=pos_vals, orientation="h",
                marker=dict(
                    color=pos_vals,
                    colorscale=[[0.0, "#fee2e2"], [1.0, "#b91c1c"]],
                    cmin=0.0, cmax=cmax_pos, line=dict(width=0),
                ),
                customdata=pos_genes,
                hovertemplate=("<b>%{customdata}</b>  loading=%{x:.3f}"
                               "  (click → color UMAP)<extra></extra>"),
                showlegend=False, name="positive",
            ))
        fig.add_annotation(
            text="<b>NEGATIVE loadings</b>", xref="paper", yref="paper",
            x=0.0, y=1.05, xanchor="left", showarrow=False,
            font=dict(size=11.5, color="#1d4ed8"),
        )
        fig.add_annotation(
            text="<b>POSITIVE loadings</b>", xref="paper", yref="paper",
            x=1.0, y=1.05, xanchor="right", showarrow=False,
            font=dict(size=11.5, color="#b91c1c"),
        )
        fig.add_annotation(
            text=("<span style='color:#94a3b8;font-size:11px;'>"
                  "click any bar → color the main UMAP by that gene</span>"),
            xref="paper", yref="paper", x=0.5, y=-0.13, xanchor="center",
            showarrow=False,
        )
        fig.update_xaxes(title_text=f"loading on {pc}", zeroline=True,
                         zerolinecolor="#475569", zerolinewidth=1.2,
                         tickfont=dict(size=11, color="#475569"),
                         showgrid=True, gridcolor="#e2e8f0")
        all_genes = neg_genes + pos_genes
        fig.update_yaxes(type="category",
                         categoryorder="array",
                         categoryarray=all_genes,
                         tickmode="array",
                         tickvals=all_genes, ticktext=all_genes,
                         tickfont=dict(size=12.5, color="#0f172a"),
                         dtick=1,
                         showgrid=False, automargin=True)
        fig.update_layout(
            template="plotly_white", font=dict(family=PLOTLY_FONT),
            margin=dict(l=8, r=8, t=42, b=60),
            height=560, barmode="overlay", bargap=0.32,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            uirevision="gp_loadings",
        )
        loading_pane.object = fig

    def _on_apply(_e):
        scores = state.get("scores")
        if scores is None or not pc_select.value:
            return
        col = scores[pc_select.value].reindex(data["obs"].index)
        merfish_col = _project_program_to_merfish(
            state.get("loadings"), pc_select.value,
            f"{grouping_select.value}/{cluster_select.value}/{pc_select.value}",
        )
        store.set_overlay(
            col,
            f"GP · {cluster_select.value} · {pc_select.value}",
            merfish_scores=merfish_col,
            focus_labels=[cluster_select.value],
        )

    def _on_clear(_e):
        store.clear()

    def _on_scree_click(event):
        points = (event.new or {}).get("points", [])
        if not points:
            return
        pc = points[0].get("customdata") or points[0].get("x")
        if pc and pc in (pc_select.options or []):
            pc_select.value = pc

    def _on_loading_click(event):
        points = (event.new or {}).get("points", [])
        if not points:
            return
        gene = points[0].get("customdata") or points[0].get("y")
        if not gene or not isinstance(gene, str):
            return
        widgets["gene_input"].value = str(gene)
        widgets["color_mode"].value = "Gene"

    def _on_enrich_click(_e):
        loadings = state.get("loadings")
        if loadings is None or not pc_select.value:
            return
        from . import analysis
        enrich_btn.disabled = True
        enrich_pane.object = (
            "<span style='color:#475569;font-size:13px;'>"
            f"Running ORA against <b>{library_select.value}</b> … "
            "(first call fetches the library; subsequent calls are cached)"
            "</span>")
        pc = pc_select.value
        v = loadings.loc[pc].dropna()
        # Synthesize a DE-shaped frame so we can reuse run_ora_enrichment:
        # rank_score = sign(log2FC)·-log10(padj) → with constant padj this
        # reduces to ranking by signed magnitude (which is what we want).
        de_like = pd.DataFrame({
            "gene": v.index.astype(str),
            "log2FC": v.to_numpy(dtype=float),
            "pval": 0.01,
            "padj": 0.01,
        })
        _org = (widgets["gsea_organism"].value
                if "gsea_organism" in widgets else "Mouse")
        try:
            result = analysis.run_ora_enrichment(
                de_like, library_select.value,
                top_n=80, organism=_org, direction="both")
        except Exception as exc:
            enrich_pane.object = (
                "<span style='color:#b91c1c;font-size:13px;'>"
                f"Enrichment failed: {type(exc).__name__}: {exc}</span>")
            enrich_btn.disabled = False
            return
        finally:
            enrich_btn.disabled = False
        if result is None or result.empty:
            enrich_pane.object = (
                "<span style='color:#94a3b8;font-size:13px;'>"
                "No significant terms (FDR &lt; 0.05) for this program.</span>")
            return
        up = result[result["direction"] == "up"].head(5)
        dn = result[result["direction"] == "down"].head(5)

        def _row(label, color, df_):
            if df_.empty:
                return (f"<div style='color:#94a3b8;font-size:12px;"
                        f"margin-bottom:6px;'>{label}: no significant hits"
                        f"</div>")
            chips = ""
            for _, r in df_.iterrows():
                term = str(r["Term"])
                q = float(r["adj p-val"])
                tag = f"q={q:.1e}" if q < 1e-3 else f"q={q:.2g}"
                chips += (
                    f"<span style='display:inline-block;background:{color}1a;"
                    f"border:1px solid {color}55;color:{color};"
                    f"padding:3px 8px;border-radius:6px;font-size:11.5px;"
                    f"margin:2px 6px 2px 0;font-weight:500;'>"
                    f"{term} <span style='opacity:0.75;font-weight:400;'>"
                    f"({tag})</span></span>")
            return (
                f"<div style='font-size:11px;color:#475569;font-weight:600;"
                f"text-transform:uppercase;letter-spacing:0.06em;"
                f"margin-bottom:4px;'>{label}</div>"
                f"<div style='line-height:1.95;margin-bottom:8px;'>"
                f"{chips}</div>")
        enrich_pane.object = (
            _row("Positive-loading genes enriched in", "#b91c1c", up)
            + _row("Negative-loading genes enriched in", "#1d4ed8", dn)
            + (f"<div style='color:#94a3b8;font-size:11px;'>"
               f"Library: {library_select.value} · Fisher's exact, BH-corrected"
               f"</div>")
        )

    def _on_prog_grouping_change(_e):
        try:
            shared_store().set_grouping(grouping_select.value)
        except Exception:
            pass
        _populate_clusters()
        _load_cluster()

    # Initial pull + subscription so Gene Programs follows the sidebar
    # grouping in lockstep.
    try:
        _init_g = shared_store().grouping
        if _init_g in dict(grouping_select.options).values():
            grouping_select.value = _init_g
    except Exception:
        pass

    def _on_prog_shared_grouping(*_a):
        gs = shared_store().grouping
        opts = list(dict(grouping_select.options).values())
        if gs in opts and gs != grouping_select.value:
            grouping_select.value = gs
    shared_store().subscribe(_on_prog_shared_grouping)

    grouping_select.param.watch(_on_prog_grouping_change, "value")
    cluster_select.param.watch(lambda _e: _load_cluster(), "value")
    pc_select.param.watch(lambda _e: _render_all(), "value")
    apply_btn.on_click(_on_apply)
    clear_btn.on_click(_on_clear)
    enrich_btn.on_click(_on_enrich_click)
    if "click_data" in scree_pane.param:
        scree_pane.param.watch(_on_scree_click, "click_data")
    if "click_data" in loading_pane.param:
        loading_pane.param.watch(_on_loading_click, "click_data")
    _populate_clusters()
    _load_cluster()

    def _label(text):
        return pn.pane.HTML(
            f"<div style='font-size:11px;color:#64748b;font-weight:600;"
            f"text-transform:uppercase;letter-spacing:0.06em;"
            f"margin:0 0 4px 0;'>{text}</div>")

    control_bar = pn.Row(
        pn.Column(_label("Grouping"), grouping_select,
                  sizing_mode="stretch_width"),
        pn.Column(_label("Cluster"), cluster_select,
                  sizing_mode="stretch_width"),
        sizing_mode="stretch_width", styles={"gap": "20px"},
    )

    program_strip = pn.Column(
        _label("Program (click a bar to switch)"),
        scree_pane,
        sizing_mode="stretch_width",
    )

    action_row = pn.Row(
        apply_btn, clear_btn,
        pn.Spacer(width=28),
        pn.pane.HTML(
            "<div style='font-size:12px;color:#64748b;font-weight:600;"
            "padding:8px 6px 0 0;white-space:nowrap;'>Enrich with</div>",
            width=100),
        library_select, enrich_btn,
        sizing_mode="stretch_width",
        styles={"align-items": "flex-end", "gap": "10px",
                "flex-wrap": "wrap"},
    )

    _prog_tip = html.escape(
        "Programs are principal components of Pearson-residual normalized "
        "expression computed within each cluster (number of components set by "
        "Horn's parallel analysis); each program is a data-driven "
        "co-expression module.", quote=True)
    return pn.Column(
        pn.pane.HTML(
            f"<style>{_HELP_TIP_CSS}</style>"
            "<div style='display:flex;align-items:center;gap:8px;'>"
            "<span style='font-size:20px;font-weight:700;color:#0f172a;'>"
            "Gene programs &ndash; within-cluster heterogeneity</span>"
            "<span class='dbhelp' tabindex='0' role='img' "
            f"aria-label='Gene programs help'>?<span class='dbtip'>{_prog_tip}"
            "</span></span></div>"
            "<div style='font-size:13px;color:#475569;margin-top:4px;"
            "max-width:820px;line-height:1.55;'>"
            "Per-cluster Pearson-residual PCA (Horn's parallel-analysis K). "
            "Pick a program to color the main snRNA UMAP and MERFISH spatial "
            "views by per-cell score. Click any gene bar to color the UMAP "
            "by that gene; click <b>Enrich</b> to run live ORA on the top "
            "loadings.</div>",
            styles={"overflow": "visible"}),
        pn.Spacer(height=12),
        control_bar,
        pn.Spacer(height=10),
        info_chip,
        program_strip,
        loading_pane,
        action_row,
        enrich_pane,
        sizing_mode="stretch_width", min_height=760,
    )
