"""Projections tab: human DA subtype -> striatal-target projection proxies.

Data files ship next to the human browser h5ad (same mechanism as the samap
CSVs; downloaded by the HF Space entrypoint), and are read via
``Path(cfg.h5ad_path).parent``:

- ``projection_broadregion_families.tsv`` : 3 families x 8 broad regions
  (the published fig11 panel-A, already cross-subtype column-z).
- ``projection_broadregion_subtypes.tsv`` : 16 subtypes x 9 regions
  (raw projection fractions; rows sum ~1).
- ``projection_spatial_voxels.parquet``   : 2064 CCF voxels x per-celltype score
  (the locked-bin spatial render of the proxy).
- ``projection_spatial_cells.parquet``    : 410k transferred cells in CCF space
  (per-cell point cloud).

IMPORTANT (data integrity): this is an INFERRED ligand-receptor
(tensor-cell2cell / PARAFAC) projection PROXY, NOT anterograde tracing. The
file naming elsewhere ("tangram"/"rpca") is incidental; panel-A values are
PARAFAC. Column-z values are interpretable WITHIN a region column only.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn

from ..heatmap import percentile_color_limits

# Rostral -> caudal-ish display order across caudate / putamen / NAc / VeP.
_REGION_ORDER = ["CaH", "CaB", "CaT", "PuR", "PuC", "PuPV", "NACc", "NACs", "VeP"]
# Family row order (the DA-vulnerability axis: Sox6 vulnerable -> Calb1 resilient).
_FAMILY_ORDER = ["Sox6", "Calb1", "Anxa1", "Gad2", "Vglut2", "Other"]

_PROXY_NOTE = (
    "Inferred ligand-receptor (tensor-cell2cell / PARAFAC) projection **proxy**, "
    "not anterograde tracing. Column z-scores are comparable *within* a region "
    "column (across subtypes), not across columns.")


def _data_dir(data, cfg):
    """Directory holding the projection data files (next to the human h5ad)."""
    if cfg is not None and getattr(cfg, "h5ad_path", None):
        return Path(cfg.h5ad_path).parent
    p = data.get("h5ad_path") if isinstance(data, dict) else None
    return Path(p).parent if p else None


def _load_tsv(d, name):
    if d is None:
        return None
    f = d / name
    if not f.exists():
        return None
    df = pd.read_csv(f, sep="\t", index_col=0)
    df.index = df.index.astype(str)
    df.columns = df.columns.astype(str)
    return df


def _family_of(label):
    """Family prefix from a subtype/row label ('Calb1:Chrm2' -> 'Calb1',
    'Sox6 family' -> 'Sox6', 'Anxa1-associated' -> 'Anxa1')."""
    s = str(label)
    for sep in (":", " ", "-"):
        if sep in s:
            s = s.split(sep)[0]
            break
    return s


def _order_rows(df):
    """Order rows by family (Sox6 -> Calb1 -> ...), subtypes alphabetical within."""
    fam_rank = {f: i for i, f in enumerate(_FAMILY_ORDER)}
    rows = sorted(df.index,
                  key=lambda r: (fam_rank.get(_family_of(r), 99), str(r)))
    return df.loc[rows]


def _order_cols(df):
    """Order columns by the anatomical region order; keep any extras at the end."""
    cols = [c for c in _REGION_ORDER if c in df.columns]
    cols += [c for c in df.columns if c not in cols]
    return df[cols]


def _column_zscore(df):
    """Cross-row (cross-subtype) z-score within each region column."""
    mu = df.mean(axis=0)
    sd = df.std(axis=0, ddof=0).replace(0, np.nan)
    return (df - mu) / sd


# --------------------------------------------------------------------------- #
# Sub-panel: human broad-region projection heatmap (the DopaBase default)      #
# --------------------------------------------------------------------------- #
def build_broadregion_panel(data, widgets=None, callbacks=None, cfg=None):
    cb = callbacks or {}
    if cfg is None:
        cfg = cb.get("cfg")
    d = _data_dir(data, cfg)
    fam_df = _load_tsv(d, "projection_broadregion_families.tsv")
    sub_df = _load_tsv(d, "projection_broadregion_subtypes.tsv")

    if fam_df is None and sub_df is None:
        return pn.Column(pn.pane.Markdown(
            "**Broad-region projection data not found.** Expected "
            "`projection_broadregion_families.tsv` / "
            "`projection_broadregion_subtypes.tsv` next to the browser h5ad."),
            sizing_mode="stretch_width")

    view = pn.widgets.RadioButtonGroup(
        name="Rows", options=["Family", "Subtype"],
        value="Family" if fam_df is not None else "Subtype",
        sizing_mode="fixed", width=220)
    norm = pn.widgets.RadioButtonGroup(
        name="Values", options=["Column z-score", "Raw fraction"],
        value="Column z-score", sizing_mode="fixed", width=260)
    plot = pn.pane.Plotly(sizing_mode="stretch_width", min_height=360,
                          config={"displayModeBar": False})
    note = pn.pane.Markdown("", sizing_mode="stretch_width")

    def _render(*_e):
        is_family = view.value == "Family"
        raw = norm.value == "Raw fraction"
        # Family + z-score uses the published (already column-z) panel directly;
        # everything else is computed from the raw fractional table.
        if is_family and not raw and fam_df is not None:
            mat = _order_cols(_order_rows(fam_df.copy()))
            zscored = True
        else:
            base = sub_df if sub_df is not None else fam_df
            if base is None:
                plot.object = None
                return
            if is_family:
                # aggregate subtypes -> family by mean fraction
                base = base.copy()
                base.index = [_family_of(r) for r in base.index]
                base = base.groupby(level=0).mean()
            mat = base.copy()
            if not raw:
                mat = _column_zscore(mat)
            mat = _order_cols(_order_rows(mat))
            zscored = not raw

        zmin, zmax = percentile_color_limits(mat.values)
        if zscored:
            colorscale, zmid = "RdBu_r", 0.0
            cbar_title = "column z"
        else:
            colorscale = "Viridis"
            zmid = None
            cbar_title = "fraction"

        # Plotly heatmap as a plain dict (matches the app's dict-figure idiom).
        heat = {
            "type": "heatmap", "x": list(mat.columns), "y": list(mat.index),
            "z": mat.values.tolist(), "colorscale": colorscale,
            "zmin": zmin, "zmax": zmax,
            "colorbar": {"title": {"text": cbar_title, "side": "right"},
                         "thickness": 12, "len": 0.9},
            "hovertemplate": "subtype %{y}<br>region %{x}<br>%{z:.3f}<extra></extra>",
            "xgap": 1, "ygap": 1,
        }
        if zmid is not None:
            heat["zmid"] = zmid
        layout = {
            "margin": {"l": 130, "r": 10, "t": 10, "b": 40},
            "height": max(360, 26 * len(mat.index) + 90),
            "xaxis": {"side": "top", "tickfont": {"size": 11}},
            "yaxis": {"autorange": "reversed", "tickfont": {"size": 11}},
            "plot_bgcolor": "rgba(0,0,0,0)", "paper_bgcolor": "rgba(0,0,0,0)",
        }
        plot.object = {"data": [heat], "layout": layout}
        note.object = (
            f"Human DA subtypes -> 8-9 broad striatal targets. {_PROXY_NOTE}")

    view.param.watch(_render, "value")
    norm.param.watch(_render, "value")
    _render()
    controls = pn.Row(view, pn.Spacer(width=16), norm, sizing_mode="stretch_width")
    return pn.Column(controls, plot, note, sizing_mode="stretch_width")


# A qualitative palette for the striatal cell-type (group_name) anatomy layer.
_BRAIN_BG = "#F3EFE8"  # DopaConnect warm-tone scene walls
# Force equal-width RadioButtonGroup buttons (else they size to their text).
_EQ_BTN_CSS = (
    ".bk-input-group{width:100% !important;display:block !important;}"
    ".bk-btn-group{display:flex !important;width:100% !important;"
    "gap:4px !important;box-sizing:border-box !important;}"
    ".bk-btn-group .bk-btn{flex:1 1 0 !important;min-width:0 !important;"
    "width:0 !important;max-width:none !important;}")
_SHELL_NAME = "brain_shell"
_PAINTED = ["caudate", "putamen", "nac", "vep"]
_FOCUS_CENTER = {"putamen": dict(x=-25, y=-98, z=-117)}  # ML,AP,DV centroid


def _load_brain(d):
    """Load the 5 atlas meshes + projection_brain.npz; None if absent."""
    if d is None or not (d / "projection_brain.npz").exists():
        return None
    import json
    meshes = {}
    for n in _PAINTED + [_SHELL_NAME]:
        f = d / f"{n}_mesh.json"
        if not f.exists():
            return None
        m = json.load(open(f))
        meshes[n] = (np.asarray(m["vertices_mm"], dtype=float),
                     np.asarray(m["faces"], dtype=int))
    npz = dict(np.load(d / "projection_brain.npz", allow_pickle=False))
    return meshes, npz


def _bilateral(v, f):
    """Mirror a left-hemi mesh to BOTH hemispheres: ML (=v[:,2]) -> +/-, with the
    mirrored faces' winding flipped so normals stay outward. Returns plot-coord
    lists (x=ML, y=AP, z=DV) and the combined faces array (2x verts)."""
    n = len(v)
    x = np.concatenate([v[:, 2], -v[:, 2]]).tolist()
    y = np.concatenate([v[:, 0], v[:, 0]]).tolist()
    z = np.concatenate([v[:, 1], v[:, 1]]).tolist()
    faces = np.concatenate([f, f[:, [0, 2, 1]] + n])
    return x, y, z, faces


def build_spatial_panel(data, widgets=None, callbacks=None, cfg=None):
    """Human projections as a 3D striatum inside a translucent brain (ported from
    the mouse DopaConnect): real Allen-atlas geometry, signal painted by region
    label (a smooth PuR->PuC->PuPV gradient on the putamen, etc.). Inferno
    magnitude <-> RdBu column-z toggle."""
    cb = callbacks or {}
    if cfg is None:
        cfg = cb.get("cfg")
    loaded = _load_brain(_data_dir(data, cfg))
    if loaded is None:
        return pn.Column(pn.pane.Markdown(
            "**Brain projection data not found.** Expected `*_mesh.json` + "
            "`projection_brain.npz` next to the browser h5ad."),
            sizing_mode="stretch_width")
    meshes, npz = loaded
    regions = list(npz["regions"])
    fam_groups = list(npz["family_groups"])
    sub_groups = list(npz["subtype_groups"])
    sub_disp = {s.replace("_", ":", 1): s for s in sub_groups}

    # Brain is FAMILY-only (Anxa1/Sox6/Calb1 -- the published extended-figure
    # grouping); per-subtype projections live in the data, not this 3D view.
    group = pn.widgets.Select(name="Projection", options=fam_groups,
                              value="Anxa1", sizing_mode="stretch_width")
    # Signal is always column-z (cross-family enrichment); magnitude was dropped
    # because the 3 family projections are near-collinear in magnitude (all
    # putamen-dominated) -- only z separates them.
    focus = pn.widgets.RadioButtonGroup(
        name="View", options=["Whole brain", "Putamen focus"],
        value="Whole brain", button_type="default", button_style="outline",
        sizing_mode="stretch_width", stylesheets=[_EQ_BTN_CSS])
    plot = pn.pane.Plotly(sizing_mode="stretch_width", min_height=560,
                          config={"displayModeBar": True})
    note = pn.pane.Markdown("", sizing_mode="stretch_width")

    def _vint(mesh_name, region_vals):
        sub = list(npz[f"subregions_{mesh_name}"])
        idx = [regions.index(s) for s in sub]
        return npz[f"weights_{mesh_name}"] @ region_vals[idx]

    # When a receptor (FDA tab) drives the brain it sets a continuous blend of
    # the 3 family projections, weighted by per-cell expression. _blend["w"] =
    # CENTERED weights for the whole-brain cross-family-z space; _blend["w_raw"]
    # = positive weights summing to 1 for the putamen-focus raw projection.
    # None => single-family mode (the dropdown). Picking a family clears it.
    _blend = {"w": None, "w_raw": None, "label": None}
    _pu_idx = [regions.index(s) for s in npz["subregions_putamen"]]

    def _render(*_e):
        putfocus = focus.value == "Putamen focus"
        blending = _blend["w"] is not None
        if blending:
            disp = _blend["label"]
        else:
            gname = group.value
            if gname not in fam_groups:
                return
            gi = fam_groups.index(gname)
            disp = f"**{gname}** family"

        if putfocus:
            # Render ONLY the putamen, z-scored WITHIN the putamen subregions
            # (PuR/PuC/PuPV) so the within-putamen gradient reads -- matches the
            # fig11 extended panel. Uses the RAW projection (positive blend for a
            # receptor) z-scored across the putamen's own subregions.
            raw = npz["raw_family"]
            rv_raw = (raw @ _blend["w_raw"]) if blending else raw[:, gi]
            pv = rv_raw[_pu_idx]
            sd = float(pv.std())
            zz = (pv - pv.mean()) / (sd if sd else 1.0)
            region_vals = np.zeros(len(regions))
            for k, ix in enumerate(_pu_idx):
                region_vals[ix] = zz[k]
            painted, ctitle = ["putamen"], "within-putamen z"
        else:
            # Whole brain: cross-family column-z (which family dominates a region).
            z_fam = npz["z_family"]
            region_vals = (z_fam @ _blend["w"]) if blending else z_fam[:, gi]
            painted, ctitle = list(_PAINTED), "cross-family z"

        vints = {n: _vint(n, region_vals) for n in painted}
        allv = (np.concatenate([vints[n] for n in painted]) if vints
                else np.array([0.0]))
        # Always a diverging z scale, rescaled to the painted region's own range.
        vmax = float(np.nanpercentile(np.abs(allv), 99)) or 1.0
        cs, cmin, cmax = "RdBu_r", -vmax, vmax
        # Publish the projection colour scale as a compact right-rail gradient
        # (replaces the native mesh3d colorbar, which stole horizontal width and
        # compressed the legend). Reuses the gene/scDRS guide renderer so it looks
        # identical. No-op default keeps this robust if no callbacks hook exists.
        cb.get("_brain_publish_guide", lambda *_a, **_k: None)({
            "kind": "continuous", "colorscale": cs, "cmin": cmin, "cmax": cmax,
            "label": f"{ctitle} (brain)"})

        traces = []
        sx, sy, sz, sF = _bilateral(*meshes[_SHELL_NAME])
        traces.append({
            "type": "mesh3d", "x": sx, "y": sy, "z": sz,
            "i": sF[:, 0].tolist(), "j": sF[:, 1].tolist(), "k": sF[:, 2].tolist(),
            "color": "#9fa6b8",
            "opacity": (0.05 if putfocus else 0.10), "hoverinfo": "skip",
            "showscale": False,
            "lighting": {"ambient": 0.55, "diffuse": 0.5, "fresnel": 0.2,
                         "specular": 0.1}})
        for n in painted:
            v, f = meshes[n]
            bx, by, bz, bF = _bilateral(v, f)
            bI = np.concatenate([vints[n], vints[n]]).tolist()
            for F2 in (bF, bF[:, [0, 2, 1]]):
                traces.append({
                    "type": "mesh3d", "x": bx, "y": by, "z": bz,
                    "i": F2[:, 0].tolist(), "j": F2[:, 1].tolist(),
                    "k": F2[:, 2].tolist(), "intensity": bI,
                    "intensitymode": "vertex", "colorscale": cs, "cmin": cmin,
                    "cmax": cmax, "opacity": 0.95, "hoverinfo": "skip",
                    "lighting": {"ambient": 1.0, "diffuse": 0.0, "specular": 0.0},
                    "showscale": False})
        # DopaConnect-style AXES only: clean axis lines + titles, no grid/spikes,
        # NO background walls (transparent, blends with the webapp).
        ax = lambda t: dict(title=t, showspikes=False, showgrid=False,
                            showbackground=False, showticklabels=False,
                            zeroline=False, showline=True,
                            linecolor="rgba(90,92,104,0.55)")
        if putfocus:
            # Zoomed, dorsal-up oblique that reveals the within-putamen rostro-
            # caudal gradient (the within-putamen z), matching the fig11 panel.
            cam = dict(eye=dict(x=0.7, y=1.1, z=0.55), up=dict(x=0, y=0, z=1),
                       center=dict(x=0, y=0, z=0))
        else:
            # Default = facing forward (anterior coronal view): both hemispheres
            # symmetric across ML, dorsal (DV) up, looking down the AP axis.
            cam = dict(eye=dict(x=0.0, y=2.5, z=0.35), up=dict(x=0, y=0, z=1))
        # uirevision per focus: switching whole<->putamen re-applies the camera
        # (so putamen focus actually zooms in); rotation persists within a focus.
        _uirev = "brain_pu" if putfocus else "brain_whole"
        plot.object = {"data": traces, "layout": {
            "scene": {"xaxis": ax("ML"), "yaxis": ax("AP"), "zaxis": ax("DV"),
                      "aspectmode": "data", "camera": cam,
                      "dragmode": "orbit", "uirevision": _uirev},
            "margin": {"l": 0, "r": 0, "t": 0, "b": 0}, "height": 560,
            "spikedistance": -1, "paper_bgcolor": "rgba(0,0,0,0)",
            "showlegend": False, "uirevision": _uirev}}
        _scope = "putamen only" if putfocus else "all regions"
        note.object = (
            f"{disp} projection ({ctitle}, {_scope}) on the human striatum. "
            f"Inferred ligand-receptor PARAFAC proxy, not tracing.")

    def _clear_blend():
        _blend["w"] = None
        _blend["w_raw"] = None
    def _on_group(*_e):
        _clear_blend()              # picking a family from the dropdown exits blend
        _render()
    group.param.watch(_on_group, "value")
    focus.param.watch(_render, "value")     # focus keeps an active blend
    _render()

    # Hooks so the FDA / disease tabs can drive the brain projection.
    def _set_family(fam):
        if fam not in fam_groups:
            return
        _clear_blend()
        if group.value == fam:
            _render()               # value unchanged -> the watcher won't fire
        else:
            group.value = fam       # fires _on_group -> render
    def _set_weights(weights, label="receptor"):
        # weights: {family: weight}, e.g. a receptor's per-family mean expression.
        # Whole brain: a CENTERED (enrichment) blend in cross-family z space -- the
        # 3 raw projections are near-collinear, so only z separates them (Anxa1
        # caudal-putamen vs Calb1 VeP/NAC, anti-correlated). Putamen focus: the
        # positive (sum-1) blend of the RAW projections, z-scored within putamen.
        wv = np.array([float(weights.get(f, 0.0)) for f in fam_groups], float)
        if not np.isfinite(wv).all():
            return
        wc = wv - wv.mean()                  # enrichment relative to the receptor mean
        n = float(np.abs(wc).max())
        _blend["w"] = (wc / n) if n > 0 else np.zeros_like(wc)
        s = float(wv.sum())
        _blend["w_raw"] = (wv / s) if s > 0 else np.full(len(fam_groups),
                                                         1.0 / len(fam_groups))
        _blend["label"] = label
        _render()
    cb["_brain_set_family"] = _set_family
    cb["_brain_set_weights"] = _set_weights
    cb["_brain_focus_whole"] = lambda: setattr(focus, "value", "Whole brain")

    def _lbl(t):
        return pn.pane.HTML(
            f"<div style='font-size:11px;font-weight:700;color:#7e8aa0;"
            f"text-transform:uppercase;letter-spacing:.04em;"
            f"margin:6px 0 3px;'>{t}</div>", margin=0)
    ctrls = pn.Column(
        _lbl("Projection (family)"), group,
        _lbl("View"), focus,
        sizing_mode="stretch_width", margin=(0, 0, 0, 0))
    # Return (sidebar controls, main brain pane) so the layout can dock the
    # controls in a sidebar card and the plot in the main viewer.
    return ctrls, pn.Column(plot, note, sizing_mode="stretch_width")
