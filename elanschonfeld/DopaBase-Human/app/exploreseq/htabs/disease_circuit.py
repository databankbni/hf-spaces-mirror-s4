"""Disease-driven circuit: pick a disease (scDRS trait) and the whole app lights
up the chain -- high-risk cells on the UMAP (scDRS z), the high-risk family's
projection on the 3D brain, the druggable receptors enriched in that circuit, and
the FDA drugs that hit it.

Reuses the brain hooks (cb["_brain_set_family"] for the disease's family;
cb["_brain_set_weights"] for a drilled-into receptor's continuous circuit) and the
existing scDRS UMAP colouring. Entry point = disease (per the chosen architecture);
clicking a druggable receptor drills disease -> receptor -> its 3-family blend.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn

_FAMS = ["Anxa1", "Sox6", "Calb1"]          # projection families (no Gad2 signal)
_ANXA1 = ["Sox6:Tafa1", "Sox6:Vcan"]


def _data_dir(data, cfg):
    if cfg is not None and getattr(cfg, "h5ad_path", None):
        return Path(cfg.h5ad_path).parent
    p = data.get("h5ad_path") if isinstance(data, dict) else None
    return Path(p).parent if p else None


def _fam_of(s):
    s = str(s)
    return "Anxa1" if s in _ANXA1 else s.split(":")[0]


def _receptor_family_means(data, genes):
    """Mean lognorm expression of each receptor gene in Anxa1/Sox6/Calb1 (disjoint
    per-cell remap masks: Anxa1 = Sox6:Tafa1+Vcan; Sox6 = the rest of Sox6; Calb1).
    Returns a DataFrame (gene x family) or None if expression isn't available."""
    import scipy.sparse as _sp
    X = data.get("X_lognorm_csc") if isinstance(data, dict) else None
    obs = data.get("obs") if isinstance(data, dict) else None
    gnl = data.get("gene_names_lower", {}) if isinstance(data, dict) else {}
    # This atlas carries no materialised lognorm layer, so X_lognorm_csc is
    # None and this used to bail -- which painted the "Druggable receptors"
    # panel as bare axes under a caption inviting a click that did nothing.
    # Normalise from raw counts instead, exactly as data._lognorm_col does.
    totals = data.get("cell_totals") if isinstance(data, dict) else None
    from_counts = False
    if X is None:
        X = data.get("X_csc") if isinstance(data, dict) else None
        from_counts = X is not None and totals is not None
        if not from_counts:
            X = None
    if X is None or obs is None or "hmoe_subtype" not in obs.columns:
        return None
    hmoe = obs["hmoe_subtype"].astype(str)
    anxa1 = hmoe.isin(_ANXA1).to_numpy()
    sox6 = hmoe.str.startswith("Sox6").to_numpy() & ~anxa1
    calb1 = hmoe.str.startswith("Calb1").to_numpy()
    masks = {"Anxa1": anxa1, "Sox6": sox6, "Calb1": calb1}
    rows = {}
    for g in genes:
        idx = gnl.get(str(g).lower())
        if idx is None:
            continue
        col = X[:, idx]
        expr = (np.asarray(col.todense()).flatten() if _sp.issparse(col)
                else np.asarray(col).flatten())
        if from_counts:
            expr = np.log1p(expr / np.asarray(totals, dtype=float) * 1e4)
        rows[g] = {f: (float(expr[m].mean()) if m.any() else 0.0)
                   for f, m in masks.items()}
    if not rows:
        return None
    return pd.DataFrame(rows).T[_FAMS]


def build_disease_circuit(data, widgets=None, callbacks=None, cfg=None):
    w = widgets or {}
    cb = callbacks or {}
    if cfg is None:
        cfg = cb.get("cfg")
    obs = data.get("obs") if isinstance(data, dict) else None

    # Trait options mirror the UMAP scDRS trait selector so values stay valid.
    trait_w = w.get("scdrs_trait")
    opts = getattr(trait_w, "options", None) if trait_w is not None else None
    if not opts and obs is not None:
        opts = sorted({c[len("scdrs_"):-len("_zscore")] for c in obs.columns
                       if c.startswith("scdrs_") and c.endswith("_zscore")})
    if not opts:
        return pn.Column(pn.pane.Markdown(
            "**No scDRS traits available for the disease circuit.**"),
            sizing_mode="stretch_width")

    disease = pn.widgets.Select(name="Disease (scDRS)", options=opts,
                                sizing_mode="stretch_width")
    note = pn.pane.Markdown("", sizing_mode="stretch_width")

    fam_series = (obs["hmoe_subtype"].astype(str).map(_fam_of)
                  if obs is not None and "hmoe_subtype" in obs.columns else None)
    d = _data_dir(data, cfg)
    occ = (pd.read_csv(d / "fda_occupancy.csv")
           if d and (d / "fda_occupancy.csv").exists() else None)
    rec_df = (pd.read_csv(d / "fda_receptors.csv")
              if d and (d / "fda_receptors.csv").exists() else None)

    # Precompute per-family expression of every FDA receptor gene ONCE.
    rec_means = None
    if rec_df is not None and "human_gene" in rec_df.columns:
        rec_means = _receptor_family_means(data, rec_df["human_gene"].astype(str))
    rec_class = ({str(r["human_gene"]): str(r.get("receptor_class", ""))
                  for _, r in rec_df.iterrows()} if rec_df is not None else {})
    rec_ndrugs = ({str(r["human_gene"]): float(r.get("n_approved_drugs", 0) or 0)
                   for _, r in rec_df.iterrows()} if rec_df is not None else {})

    rec_head = pn.pane.Markdown(
        "**Druggable receptors** enriched in this circuit "
        "<span style='color:#8a93a6'>(click one to trace its blend)</span>",
        sizing_mode="stretch_width", styles={"font-size": "12px"})
    rec_chart = pn.pane.Plotly(sizing_mode="stretch_width", min_height=240,
                               config={"displayModeBar": False})
    drug_head = pn.pane.Markdown(
        "**FDA drugs** ranked for this circuit",
        sizing_mode="stretch_width", styles={"font-size": "12px"})
    chart = pn.pane.Plotly(sizing_mode="stretch_width", min_height=260,
                           config={"displayModeBar": False})

    def _top_family(trait):
        zc = f"scdrs_{trait}_zscore"
        if obs is None or zc not in obs.columns or fam_series is None:
            return None
        z = pd.to_numeric(obs[zc], errors="coerce")
        means = {f: z[fam_series == f].mean() for f in _FAMS}
        means = {f: (m if pd.notna(m) else -1e9) for f, m in means.items()}
        return max(means, key=means.get)

    def _drill_receptor(gene):
        """Disease -> receptor: UMAP shows the receptor; brain shows its blended
        3-family circuit (per-cell weighted)."""
        if "gene_input" in w and "color_mode" in w:
            w["gene_input"].value = gene
            w["color_mode"].value = "Gene"
        if rec_means is not None and gene in rec_means.index \
                and callable(cb.get("_brain_set_weights")):
            cb["_brain_set_weights"]({f: float(rec_means.loc[gene, f])
                                      for f in _FAMS}, label=f"**{gene}** circuit")
        if "merfish_layout" in w:
            w["merfish_layout"].value = "Shared"

    def _on_rec_click(event):
        pts = (event.new or {}).get("points") or []
        if pts:
            cd = pts[0].get("customdata")
            g = (cd[0] if isinstance(cd, (list, tuple)) else cd) if cd else None
            if g:
                _drill_receptor(g)
    rec_chart.param.watch(_on_rec_click, "click_data")

    def _render_receptors(fam):
        if rec_means is None or fam not in rec_means.columns:
            rec_chart.object = None
            return
        enr = rec_means[fam] - rec_means.mean(axis=1)     # enrichment in `fam`
        top = enr.sort_values(ascending=False).head(8)
        genes = top.index[::-1].tolist()
        cd = [[g, rec_class.get(g, ""), rec_ndrugs.get(g, 0.0)] for g in genes]
        rec_chart.object = {"data": [{
            "type": "bar", "orientation": "h",
            "y": genes, "x": top.values[::-1].tolist(),
            "marker": {"color": "#3b6fb6"},
            "customdata": cd,
            "hovertemplate": ("<b>%{y}</b> · %{customdata[1]}<br>"
                              "enrichment in circuit: %{x:.2f}<br>"
                              "approved drugs: %{customdata[2]:.0f}"
                              "<extra>click to trace</extra>")}],
            "layout": {"margin": {"l": 92, "r": 10, "t": 6, "b": 36}, "height": 240,
                       "xaxis": {"title": {"text": "expression enrichment in circuit"},
                                 "zeroline": True, "zerolinecolor": "#dfe3ea"},
                       "yaxis": {"automargin": True, "tickfont": {"size": 11}},
                       "paper_bgcolor": "rgba(0,0,0,0)",
                       "plot_bgcolor": "rgba(0,0,0,0)"}}

    def _render_drugs(fam):
        if occ is None or fam is None or not {"drug", "subtype"} <= set(occ.columns):
            chart.object = None
            return
        if fam == "Anxa1":
            m = occ["subtype"].astype(str).isin(_ANXA1)
        elif "family" in occ.columns:
            m = occ["family"].astype(str) == fam
        else:
            m = occ["subtype"].astype(str).str.startswith(fam)
        sub = occ[m]
        sc = "pharmscore_human" if "pharmscore_human" in sub.columns else None
        if not sc or not len(sub):
            chart.object = None
            return
        rank = sub.groupby("drug")[sc].mean().sort_values(ascending=False).head(8)
        chart.object = {"data": [{
            "type": "bar", "orientation": "h",
            "y": rank.index[::-1].tolist(), "x": rank.values[::-1].tolist(),
            "marker": {"color": "#9467bd"},
            "hovertemplate": "%{y}<br>pharmscore %{x:.2f}<extra></extra>"}],
            "layout": {"margin": {"l": 130, "r": 10, "t": 6, "b": 36}, "height": 260,
                       "xaxis": {"title": {"text": "mean pharmscore (human)"}},
                       "yaxis": {"automargin": True},
                       "paper_bgcolor": "rgba(0,0,0,0)",
                       "plot_bgcolor": "rgba(0,0,0,0)"}}

    def _trace(*_e):
        trait = disease.value
        if "color_mode" in w:          # 1. UMAP: high-risk cells light up (scDRS)
            w["color_mode"].value = "scDRS"
        if trait_w is not None:
            trait_w.value = trait
        fam = _top_family(trait)       # 2. brain: high-risk family's projection
        if fam and callable(cb.get("_brain_set_family")):
            cb["_brain_set_family"](fam)
        if callable(cb.get("_brain_focus_whole")):
            cb["_brain_focus_whole"]()
        if "merfish_layout" in w:      # 3. show UMAP + Brain
            w["merfish_layout"].value = "Shared"
        _render_receptors(fam)         # 4. druggable receptors for this circuit
        _render_drugs(fam)             # 5. FDA drugs ranked for this circuit
        note.object = (
            f"**{str(trait).upper()}**: high-risk family **{fam or '?'}** lit up on "
            f"the UMAP (scDRS z-score) with its striatal projection on the 3D brain. "
            f"Below: the druggable receptors enriched in the {fam or ''} circuit and "
            f"the FDA drugs that hit it. scDRS = preliminary disease-relevance; "
            f"FDA = computational predictions.")

    disease.param.watch(_trace, "value")
    _trace()
    return pn.Column(
        pn.pane.Markdown("Pick a disease to trace its circuit across the UMAP, "
                         "the 3D brain, the druggable receptors, and FDA targets:",
                         sizing_mode="stretch_width"),
        disease, note,
        rec_head, rec_chart,
        drug_head, chart, sizing_mode="stretch_width")
