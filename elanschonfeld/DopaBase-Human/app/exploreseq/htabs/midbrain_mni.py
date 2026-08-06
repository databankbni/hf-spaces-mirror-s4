"""AHBA human-midbrain punch map: the human atlas's spatial view.

Replaces the 3D striatal projection brain. The important difference is not the
geometry, it is the epistemic status of what is drawn: the striatal brain
painted an INFERRED ligand-receptor projection proxy, whereas every point here
is a MEASURED Allen Human Brain Atlas microarray sample.

  6 post-mortem donors x 44 dopaminergic-complex punches (28 SNc, 16 VTA)
  MNI152 coordinates taken from AHBA's own SampleAnnot.csv
  within-donor z across punches, 18,725 named genes

This is the interactive form of panels A-C of
``fig_anxa1_three_group_spatial.png``, and it reads the artifact built by
``scripts/spatial3d/build_ahba_midbrain.py``, which recomputes the family scores
by calling the manuscript figure's own code -- so the browser and the figure
cannot drift.

NO PICKER OF ITS OWN. The map follows the app's existing "Color by" control:
Family and Subtype both mean "which of the three populations is here", so both
paint the family blend; Gene paints that gene from the Gene A box. Modes that
describe single nuclei rather than tissue (Disease, Dataset, scDRS,
Co-expression) have no counterpart in a post-mortem microarray punch, so the map
stays on the families and says so.

DETECTION, NOT COVERAGE, IS WHAT IS MISSING. AHBA is whole-transcriptome, so no
gene needs filling in; 27.5% of (gene, punch) entries simply sit below PACall,
where the array returns background. That is left-censored (MNAR), and the
builder benchmarks six imputers under two masking mechanisms before shipping
GSimp (Wei et al. 2018) with quickpred predictor screening (Van Buuren et al.
1999) -- two standard citations, no invented step.

GSimp is a Gibbs sampler: each below-detection entry is predicted by an
elastic net on the gene's most-correlated neighbours, then drawn from a
normal TRUNCATED at the detection limit. That combination is what this data
needs and what nothing else manages at once -- the covariate model keeps
gene-specific (spatial) structure, the truncation means an estimate can never
exceed what the array would have detected. It dominates every alternative on
all three axes (NRMSE 0.92, r +0.41, bias +0.03), where MinDet is a per-punch
constant with no spatial signal and LLSimpute places its estimates ABOVE the
measured punches. The build script carries the full comparison.

Colour limits come from the DETECTED punches only, and every imputed punch is
ringed, so an estimate cannot be read as a measurement.

ONE CONTROL FOR BOTH PANES. The app's shared "Expression Scale" governs this:
  Raw / Normalized  below-detection punches are drawn HOLLOW -- the viewer sees
                    exactly which punches measured the gene, nothing invented.
  Imputed           those punches are filled with the LLSimpute estimate, still
                    outlined, so an estimate never passes for a measurement.
That option is named "Imputed" rather than "ALRA" precisely because it now means
two different methods: ALRA on the single-nucleus UMAP, LLSimpute here. Naming it
after either one would be wrong on the other pane.

NO ATLAS CONTOURS, deliberately. 0 of 68 AHBA punches land in the correct
Pauli-2017 voxel and no rigid offset fixes it (best offset reaches 13.2%
agreement, permutation p = 0.21). An SNc/VTA outline drawn over these points
would be decorative and would misreport the localisation accuracy, so the only
anatomical reference shown is the T1 slice itself.

Data files ship next to the browser h5ad (downloaded by the HF Space
entrypoint):

- ``ahba_midbrain_punches.parquet``  44 punches x frame + family scores
- ``ahba_midbrain_expr.npz``         18,725 genes x 44: measured z, imputed z,
                                     the PACall mask, the imputer's metrics
- ``ahba_midbrain_t1.npz``           MNI152 T1 coronal slice at y = -23
"""
from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn

from ..constants import ATLAS_PLOT_HEIGHT, resolve_gene_colorscale

# The main viewer clips this pane to ATLAS_PLOT_HEIGHT with overflow:hidden, so
# the plot and the provenance note have to SHARE that budget. Sizing the plot to
# the full height silently ate the note -- including the "near array background"
# warning, which is the one line a viewer colouring by a barely-detected gene
# must not miss.
NOTE_H = 96
PLOT_H = ATLAS_PLOT_HEIGHT - NOTE_H

FAM = ["Anxa1-associated", "Sox6-rest", "Calb1"]
# Family colours are the published figure's (fig_anxa1_three_group_spatial FCOL).
FCOL = {"Anxa1-associated": "#16306b", "Sox6-rest": "#5aa2e6", "Calb1": "#e8802f"}
# Marker per structure. Plotly's 3D symbol set has no triangle, so the DA
# complex reads circle/diamond there and circle/triangle in 2D.
SYM2D = {"SNc": "circle", "VTA": "triangle-up"}
SYM3D = {"SNc": "circle", "VTA": "diamond"}
BLEND_T = 0.12          # softmax temperature of the panel-B colour blend
# 0.5 is not arbitrary: it is `ibf_threshold`, the intensity-based filter that
# abagen (the canonical AHBA toolbox) applies in `filter_probes`. A probe
# detected in under half the samples is DROPPED there. This browser keeps it
# visible -- a viewer who types SOX6 deserves an explanation rather than
# "not on the array" -- but says plainly that it fails the standard filter.
DETECT_MIN = 0.5
# Colour modes that mean "which of the three populations is here". Everything
# else in the picker describes single nuclei, not tissue.
FAMILY_MODES = ("Family", "Subtype")
# Force equal-width RadioButtonGroup buttons (else they size to their text).
_EQ_BTN_CSS = (
    ".bk-input-group{width:100% !important;display:block !important;}"
    ".bk-btn-group{display:flex !important;width:100% !important;"
    "gap:4px !important;box-sizing:border-box !important;}"
    ".bk-btn-group .bk-btn{flex:1 1 0 !important;min-width:0 !important;"
    "width:0 !important;max-width:none !important;}")
_DETECT_BLURB = (
    "<div style='font-size:10px;color:#8a93a5;line-height:1.45;margin-top:8px;'>"
    "Outlined punches are below PACall detection for the gene shown &mdash; the "
    "array returned background. <b>Expression Scale</b> (above) governs them for "
    "both panes: <i>Raw</i>/<i>Normalized</i> leaves them empty here, "
    "<i>Imputed</i> fills them with <b>GSimp</b> (Wei 2018, left-censored "
    "Gibbs sampler with quickpred screening), while the UMAP uses ALRA. "
    "Held-out r {r:+.2f}, NRMSE {nrmse:.2f} vs {base:.2f} for predicting the "
    "gene mean. Imputed punches stay outlined.</div>")

_CACHE = {}


def _data_dir(data, cfg):
    """Directory holding the AHBA artifacts (next to the human h5ad)."""
    if cfg is not None and getattr(cfg, "h5ad_path", None):
        return Path(cfg.h5ad_path).parent
    p = data.get("h5ad_path") if isinstance(data, dict) else None
    return Path(p).parent if p else None


def load_midbrain(d):
    """Load the punch table + expression matrices; None if the artifact is absent.

    Cached per directory: the .npz is ~5 MB and identical for every session.
    """
    if d is None:
        return None
    key = str(d)
    if key in _CACHE:
        return _CACHE[key]
    pq, ez = d / "ahba_midbrain_punches.parquet", d / "ahba_midbrain_expr.npz"
    if not (pq.exists() and ez.exists()):
        return None
    P = pd.read_parquet(pq)
    E = np.load(ez, allow_pickle=False)
    genes = [str(g) for g in E["genes"]]
    # The matrices are stored in the artifact's own punch order; align to the
    # punch table once here so every downstream lookup is a plain row index.
    order = [str(s) for s in E["punches"]]
    pos = [order.index(s) for s in P.index.astype(str)]
    t1p = d / "ahba_midbrain_t1.npz"
    t1 = None
    if t1p.exists():
        _t = np.load(t1p, allow_pickle=False)
        t1 = {"image": _t["image"], "extent": [float(v) for v in _t["extent"]],
              "y_slice": float(_t["y_slice"])}
    met = np.asarray(E["impute_metrics"], dtype=float)
    b = {
        "punches": P,
        "genes": genes,
        "gene_idx": {g: i for i, g in enumerate(genes)},
        "z": np.asarray(E["z"])[:, pos],
        "z_imputed": np.asarray(E["z_imputed"])[:, pos],
        "detected": np.asarray(E["detected"], dtype=bool)[:, pos],
        "detection": np.asarray(E["detection"], dtype=float),
        # NRMSE, r, bias of the shipped imputer, and the baseline NRMSE.
        "impute": {"nrmse": met[0], "r": met[1], "bias": met[2], "base": met[3]},
        "t1": t1,
    }
    _CACHE[key] = b
    return b


def _gene_row(b, gene, imputed=False):
    """(values, per-punch detected mask, detection fraction) for a gene.

    (None, None, None) if the gene is not on the array.
    """
    i = b["gene_idx"].get(str(gene).strip().upper())
    if i is None:
        return None, None, None
    m = b["z_imputed"] if imputed else b["z"]
    return (np.asarray(m[i], dtype=np.float64),
            np.asarray(b["detected"][i], dtype=bool),
            float(b["detection"][i]))


def _blend_colors(scores):
    """Panel-B colour blend: softmax over the 3 family scores, mixed in RGB.

    A blend rather than an argmax label, so a punch that two families claim
    almost equally renders as the mixture it is instead of picking a winner.
    """
    import plotly.colors as pco
    rgb = np.array([pco.hex_to_rgb(FCOL[k]) for k in FAM], dtype=float) / 255.0
    w = np.exp((scores - scores.max(1, keepdims=True)) / BLEND_T)
    w = w / w.sum(1, keepdims=True)
    c = np.clip(w @ rgb, 0, 1)
    return [f"rgb({int(r * 255)},{int(g * 255)},{int(bb * 255)})"
            for r, g, bb in c]


def _swatch_guide(pairs, label):
    """A compact categorical key for the right rail (matches the gradient one)."""
    return {"kind": "swatches", "label": label,
            "items": [{"label": k, "color": v} for k, v in pairs]}


def build_midbrain_panel(data, widgets=None, callbacks=None, cfg=None):
    """AHBA midbrain punches in MNI space: 2D on the T1 slice, or a 3D cloud.

    Returns (sidebar controls, main pane) so the layout can dock the controls in
    a sidebar card and the plot in the main viewer -- same contract as the 3D
    brain it replaces.
    """
    cb = callbacks or {}
    w = widgets or {}
    if cfg is None:
        cfg = cb.get("cfg")
    b = load_midbrain(_data_dir(data, cfg))
    if b is None:
        return None, pn.Column(pn.pane.Markdown(
            "**AHBA midbrain data not found.** Expected "
            "`ahba_midbrain_punches.parquet` + `ahba_midbrain_expr.npz` next to "
            "the browser h5ad."), sizing_mode="stretch_width")

    P = b["punches"]
    struct = P.struct.astype(str).values
    terr = P.terr.astype(str).values

    view = pn.widgets.RadioButtonGroup(
        name="View", options=["2D (T1)", "3D"], value="2D (T1)",
        button_type="default", button_style="outline",
        sizing_mode="stretch_width", stylesheets=[_EQ_BTN_CSS])
    plot = pn.pane.Plotly(sizing_mode="stretch_width", height=PLOT_H,
                          config={"displayModeBar": True})
    note = pn.pane.Markdown(
        "", sizing_mode="stretch_width", margin=(2, 4, 0, 4),
        styles={"font-size": "11px", "line-height": "1.45", "color": "#5a606e"})

    # A transient single-family focus set by the FDA / disease tabs; cleared as
    # soon as the user touches the app's own colour controls.
    _focus = {"family": None}

    def _clear_focus(*_e):
        _focus["family"] = None
        _render()

    def _axis(t):
        return dict(title=t, showspikes=False, showgrid=False,
                    showbackground=False, showticklabels=False, zeroline=False,
                    showline=True, linecolor="rgba(90,92,104,0.55)")

    def _t1_trace():
        """The MNI152 slice as a smoothed heatmap under the punches.

        A heatmap rather than a layout image: it needs no PNG encoder, sits in
        data coordinates exactly, and `zsmooth` reproduces the figure's
        interpolated 1 mm backdrop.
        """
        t1 = b["t1"]
        if t1 is None:
            return None
        img = np.asarray(t1["image"], dtype=float)
        xl, xh, zl, zh = t1["extent"]
        nz, nx = img.shape
        xs = xl + (np.arange(nx) + 0.5) * (xh - xl) / nx
        zs = zl + (np.arange(nz) + 0.5) * (zh - zl) / nz
        return {"type": "heatmap", "x": xs.tolist(), "y": zs.tolist(),
                "z": img.tolist(), "zmin": 0, "zmax": 255,
                "colorscale": [[0.0, "#000000"], [1.0, "#ffffff"]],
                "showscale": False, "hoverinfo": "skip", "zsmooth": "best"}

    def _hover(sel, vlabel, vals, det_mask=None, imputed=False):
        out = []
        for i in np.where(sel)[0]:
            r = P.iloc[i]
            txt = (f"<b>{P.index[i]}</b><br>donor {r.donor}<br>"
                   f"{r.structure}<br>{terr[i]}<br>"
                   f"MNI ({r.mni_x:.0f}, {r.mni_y:.0f}, {r.mni_z:.0f})")
            if vals is not None:
                txt += f"<br>{vlabel} {vals[i]:+.2f}"
                if det_mask is not None and not det_mask[i]:
                    txt += ("<br><i>imputed (below PACall detection)</i>"
                            if imputed else
                            "<br><i>below detection (PACall)</i>")
            out.append(txt)
        return out

    def _mode():
        """What to paint, derived from the app's own "Color by" picker.

        The midbrain map has no picker of its own: the h5ad's colour modes are
        Subtype / Family / Disease / Dataset / Gene / Co-expression / scDRS, and
        only two of those have an AHBA counterpart. Subtype and Family both mean
        "which of the three populations is here", so both paint the family blend.
        Gene paints that gene. Disease, Dataset, scDRS and Co-expression are
        properties of single nuclei that a post-mortem microarray punch simply
        does not carry, so they fall back to the family blend and say so.
        """
        cm = w.get("color_mode")
        val = str(cm.value) if cm is not None else "Family"
        if _focus["family"]:
            return "focus", val
        if val == "Gene":
            return "gene", val
        return "family", val

    def _render(*_e):
        kind, cm_val = _mode()
        is3d = view.value == "3D"

        # ---- resolve the value / colour of every punch -------------------
        vals = None
        vlabel = ""
        guide = None
        cont = None                      # (colorscale, cmin, cmax) if continuous
        point_colors = None              # explicit per-point colours if not
        det_mask = None                  # per-punch PACall, only in gene mode
        show_imputed = False             # paint below-detection punches too
        if kind == "family":
            point_colors = np.array(_blend_colors(P[FAM].values))
            guide = _swatch_guide([(k, FCOL[k]) for k in FAM],
                                  "dominant family (blend)")
            desc = ("Which family dominates each punch, as a continuous colour "
                    "blend of the three signature scores. No interpolation "
                    "between punches.")
            if cm_val not in FAMILY_MODES:
                desc += (f"  \n*Color by “{cm_val}” has no counterpart in a "
                         f"post-mortem microarray punch, so the map stays on the "
                         f"three families.*")
        elif kind == "focus":
            fam = _focus["family"]
            vals = P[fam].values.astype(float)
            vlabel = f"{fam} (z)"
            lim = float(np.nanpercentile(np.abs(vals), 95)) or 1.0
            cont = ("RdBu_r", -lim, lim)
            guide = {"kind": "continuous", "colorscale": "RdBu_r",
                     "cmin": -lim, "cmax": lim, "label": f"{fam} score"}
            desc = (f"Relative **{fam}** signature score per punch (within-donor "
                    f"z, centred across the three families). Driven from another "
                    f"tab; change **Color by** to return to all three.")
        else:                            # gene
            gene = str((w.get("gene_input").value if w.get("gene_input") else "")
                       or "").strip()
            if not gene:
                plot.object = None
                note.object = ("Type a gene in **Gene A** to paint the punches. "
                               "AHBA is whole-transcriptome, so essentially any "
                               "gene works here.")
                cb.get("_brain_publish_guide", lambda *_a, **_k: None)(None)
                return
            # Driven by the app's shared "Expression Scale". One control for
            # both panes: the UMAP imputes with ALRA, this map with LLSimpute.
            _sc = w.get("log_transform")
            imputed = show_imputed = (
                str(_sc.value) == "Imputed" if _sc is not None else False)
            vals, det_mask, det = _gene_row(b, gene, imputed)
            if vals is None:
                plot.object = None
                note.object = (f"**{gene.upper()}** is not on the AHBA "
                               f"microarray (or is never detected in these "
                               f"punches).")
                cb.get("_brain_publish_guide", lambda *_a, **_k: None)(None)
                return
            vlabel = f"{gene.upper()} (z)"
            # Colour limits from the DETECTED punches only. Background readings
            # are not measurements of this gene, so letting them set the scale
            # would compress the range that carries the signal.
            ref = vals[det_mask] if det_mask.any() else vals
            lim = float(np.nanpercentile(np.abs(ref), 95)) or 1.0
            cs = resolve_gene_colorscale(
                w["gene_colorscale"].value if w.get("gene_colorscale") else None)
            cont = (cs, -lim, lim)
            guide = {"kind": "continuous", "colorscale": cs, "cmin": -lim,
                     "cmax": lim, "label": f"{gene.upper()} (within-donor z)"}
            n_det = int(det_mask.sum())
            flag = ("" if det >= DETECT_MIN else
                    f"  \n⚠️ **Fails the standard intensity-based filter** — "
                    f"detected in {det:.0%} of these punches, under the 50% "
                    f"abagen's `ibf_threshold` requires, so a conventional AHBA "
                    f"analysis would drop this probe outright.")
            im = b["impute"]
            how = (f"outlined punches **imputed** (GSimp, left-censored "
                   f"Gibbs sampler; held-out r {im['r']:+.2f}, "
                   f"NRMSE {im['nrmse']:.2f} vs {im['base']:.2f} for the "
                   f"gene mean)"
                   if imputed else
                   "outlined punches were **below detection** and are left empty")
            desc = (f"**{gene.upper()}**, within-donor z across punches. "
                    f"{n_det}/{len(P)} above PACall detection; {how}.{flag}")

        cb.get("_brain_publish_guide", lambda *_a, **_k: None)(guide)

        # ---- traces: one per (structure x detected), so the symbol can differ
        # and below-detection punches can be drawn hollow. Undetected first, so
        # a filled measurement is never hidden underneath a background reading.
        traces = []
        t1t = None if is3d else _t1_trace()
        if t1t is not None:
            traces.append(t1t)
        syms = SYM3D if is3d else SYM2D
        for filled in (False, True):
            for st in ("SNc", "VTA"):
                sel = struct == st
                if det_mask is not None:
                    sel = sel & (det_mask if filled else ~det_mask)
                elif not filled:
                    continue        # no gene shown -> every punch is "filled"
                if not sel.any():
                    continue
                if filled or show_imputed:
                    # Measured punches, and (in Imputed mode) the estimated ones.
                    mk = {"symbol": syms[st], "size": 7 if is3d else 11,
                          "line": {"color": "#111111", "width": 0.9}}
                    if cont is not None:
                        mk.update({"color": vals[sel].tolist(),
                                   "colorscale": cont[0], "cmin": cont[1],
                                   "cmax": cont[2], "showscale": False})
                    else:
                        mk["color"] = point_colors[sel].tolist()
                    if not filled:
                        # An ESTIMATE, not a measurement. Keep the value colour
                        # but ring it so it can never pass for a measured punch.
                        mk["line"] = {"color": "#6b7280", "width": 2.6}
                        mk["opacity"] = 0.9
                else:
                    # Deliberately UNPAINTED. A below-detection punch has no
                    # measurement of this gene, so giving it a colour from the
                    # value scale would render background as expression. A
                    # neutral outline says "sampled here, nothing detected".
                    mk = {"symbol": f"{syms[st]}-open",
                          "size": 7 if is3d else 11, "color": "#9aa3b2",
                          "line": {"color": "#9aa3b2", "width": 1.6}}
                tr = {"mode": "markers", "marker": mk,
                      "name": st if filled else
                      (f"{st} (imputed)" if show_imputed
                       else f"{st} (below detection)"),
                      "text": _hover(sel, vlabel, vals, det_mask, show_imputed),
                      "hovertemplate": "%{text}<extra></extra>"}
                if is3d:
                    tr.update({"type": "scatter3d",
                               "x": P.mni_x.values[sel].tolist(),
                               "y": P.mni_y.values[sel].tolist(),
                               "z": P.mni_z.values[sel].tolist()})
                    if filled:
                        tr["marker"]["line"]["width"] = 0.4
                else:
                    tr.update({"type": "scatter",
                               "x": P.mni_x.values[sel].tolist(),
                               "y": P.mni_z.values[sel].tolist()})
                traces.append(tr)

        if is3d:
            layout = {
                "scene": {"xaxis": _axis("x (ML)"), "yaxis": _axis("y (AP)"),
                          "zaxis": _axis("z (DV)"), "aspectmode": "data",
                          # Posterior-oblique: keeps +x on the viewer's right
                          # (so left/right reads the same as the 2D panel) while
                          # opening the AP axis, which is the only thing 3D adds
                          # over the coronal view.
                          "camera": dict(eye=dict(x=1.35, y=-1.55, z=0.85),
                                         up=dict(x=0, y=0, z=1)),
                          "dragmode": "orbit", "uirevision": "ahba3d"},
                "margin": {"l": 0, "r": 0, "t": 0, "b": 0}, "height": PLOT_H,
                "paper_bgcolor": "rgba(0,0,0,0)", "showlegend": False,
                "uirevision": "ahba3d"}
        else:
            xl, xh, zl, zh = (b["t1"]["extent"] if b["t1"]
                              else [-28.0, 28.0, -32.0, 0.0])
            layout = {
                "xaxis": {"title": {"text": "x (mm, MNI)",
                                    "font": {"size": 11}},
                          "range": [xl, xh], "showgrid": False,
                          "zeroline": False, "constrain": "domain"},
                # constrain=domain on BOTH axes: without it the equal-aspect
                # lock satisfies itself by WIDENING the z range past the T1
                # crop, which letterboxes the slice and pushes the x-axis title
                # out of the pane. Shrinking the domain instead keeps the frame
                # exactly [-28,28] x [-32,0] mm, as in the published panels.
                "yaxis": {"title": {"text": "z (mm, MNI)",
                                    "font": {"size": 11}},
                          "range": [zl, zh], "showgrid": False,
                          "zeroline": False, "constrain": "domain",
                          "scaleanchor": "x", "scaleratio": 1},
                # Midline, as in the published panels.
                "shapes": [{"type": "line", "x0": 0, "x1": 0, "y0": zl, "y1": zh,
                            "line": {"color": "rgba(255,255,255,0.85)",
                                     "width": 1, "dash": "dot"}}],
                "margin": {"l": 52, "r": 8, "t": 6, "b": 40}, "height": PLOT_H,
                "plot_bgcolor": "rgba(0,0,0,0)",
                "paper_bgcolor": "rgba(0,0,0,0)", "showlegend": False,
                "hovermode": "closest", "uirevision": "ahba2d"}
        plot.object = {"data": traces, "layout": layout}

        where = ("in MNI152 space" if is3d or not b["t1"] else
                 f"on the MNI152 T1 coronal slice at "
                 f"y = {b['t1']['y_slice']:.0f} mm")
        note.object = (
            f"{desc}  \n{len(P)} AHBA dopaminergic-complex punches "
            f"({int((struct == 'SNc').sum())} SNc, "
            f"{int((struct == 'VTA').sum())} VTA) {where}; 6 post-mortem donors. "
            + ("Circles SNc, diamonds VTA" if is3d
               else "Circles SNc, triangles VTA")
            + ". Measured Allen Human Brain Atlas microarray, not an inferred "
              "projection.")

    view.param.watch(_render, "value")
    if w.get("log_transform") is not None:
        w["log_transform"].param.watch(_render, "value")
    # The map follows the app's own Color by / Gene A / colourscale controls; it
    # has no picker of its own. Any of them also clears a cross-tab family focus,
    # because the user has just said what they want to see.
    for _key in ("color_mode", "gene_input", "gene_colorscale"):
        _wid = w.get(_key)
        if _wid is not None:
            _wid.param.watch(_clear_focus, "value")

    _render()

    # ---- hooks so the FDA / disease tabs can drive the map ----------------
    # Receptors and diseases resolve to ONE family here, so the old continuous
    # 3-family blend hook collapses to picking that family's score map. It is a
    # transient FOCUS rather than a control, cleared as soon as the user touches
    # Color by / Gene A themselves.
    def _set_family(fam):
        if fam in FAM:
            _focus["family"] = fam
            _render()

    def _set_weights(weights, label="receptor"):
        try:
            wv = {f: float(weights.get(f, 0.0)) for f in FAM}
        except Exception:
            return
        _set_family(max(wv, key=wv.get))
    cb["_brain_set_family"] = _set_family
    cb["_brain_set_weights"] = _set_weights
    cb["_brain_focus_whole"] = lambda: _clear_focus()

    def _lbl(t):
        return pn.pane.HTML(
            f"<div style='font-size:11px;font-weight:700;color:#7e8aa0;"
            f"text-transform:uppercase;letter-spacing:.04em;"
            f"margin:6px 0 3px;'>{t}</div>", margin=0)
    # Only relevant while a gene is shown, so bind visibility at construction --
    # assigning a param reference to .visible after the fact does not resolve.
    _cm = w.get("color_mode")
    _in_gene = (pn.bind(lambda m: m == "Gene", _cm) if _cm is not None else True)
    _im = b["impute"]
    ctrls = pn.Column(
        _lbl("View"), view,
        pn.pane.HTML(
            _DETECT_BLURB.format(nrmse=_im["nrmse"], base=_im["base"],
                                 r=_im["r"]),
            margin=0, visible=_in_gene),
        sizing_mode="stretch_width", margin=(0, 0, 0, 0))
    return ctrls, pn.Column(
        plot,
        pn.Column(note, height=NOTE_H, sizing_mode="stretch_width",
                  styles={"overflow-y": "auto"}, margin=0),
        sizing_mode="stretch_width")
