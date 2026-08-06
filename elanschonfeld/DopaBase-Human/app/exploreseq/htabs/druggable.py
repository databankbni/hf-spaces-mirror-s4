"""Druggable tab: FDA-approved drugs vs. the human DA topology axis.

Data files ship next to the human browser h5ad (same mechanism as the
projection CSVs; downloaded by the HF Space entrypoint), and are read via
``Path(cfg.h5ad_path).parent``:

- ``fda_receptors.csv``  : 62 receptors, mouse vs. human topology rho + drug
  annotation (category, receptor_class/family, n_approved_drugs, ...).
- ``fda_drugs.csv``      : 7 FDA-approved drugs, Sox6-vs-Calb1 selectivity,
  topology concordance, clinical status, key concern.
- ``fda_occupancy.csv``  : drug x subtype long format, per-subtype pharmscore
  for mouse and human (they DISAGREE - that is the point).

Three figures (built by the _*_fig helpers, rendered into Panel by the
_build_* wrappers). The figure builders are pure (DataFrame -> plotly dict) so
they can be unit-rendered to PNG offline; the wrappers add the Panel chrome and
the click-to-connect hook.

IMPORTANT (data integrity):

- "Receptor" is used LOOSELY here. Some targets (e.g. TFRC, MTOR) are not
  cell-surface receptors; they are drug targets annotated on the topology axis.
- Receptor occupancy is computed from an ESTIMATED brain Cmax (Cmax_brain_nM),
  not a measured CNS exposure.
- Mouse and human topology rho often DISAGREE (e.g. DRD3). The occupancy panel
  has a species toggle precisely because showing one species silently would be
  misleading - never hide one.
- The occupancy heatmap normalizes EACH drug column to its own range (relative
  engagement). Absolute pharmscore differs ~300x between drugs (receptor
  abundance), so a single global scale buries 6 of 7 drugs; raw pharmscore +
  within-drug rank stay in the hover so nothing is hidden.
- All values are computational predictions / retrodictions. Read every number
  straight from the CSVs; nothing here is hardcoded.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn

from ..heatmap import percentile_color_limits

# --- shared visual language (one palette/typography across all three panels) --
_FONT = "Inter, -apple-system, Helvetica, Arial, sans-serif"
_INK, _MUTE, _GRID, _AXIS = "#1f2933", "#7b8794", "#eceef0", "#cbd2d9"
_CLASS_COLOR = {"GPCR": "#3b6fb6", "Ionotropic": "#e07b39", "RTK": "#5a9367"}
_FAM_BAND = {"Sox6": "#c1432b", "Calb1": "#3b6fb6", "Gad2": "#7b8794"}
# Sequential engagement scale (pale -> deep blue) for the occupancy heatmap.
_ENGAGE_SCALE = [[0.0, "#f7fbfc"], [0.18, "#d6ebef"], [0.38, "#9bd0d8"],
                 [0.58, "#52a9b8"], [0.78, "#2c7a9e"], [1.0, "#1f3a93"]]
_ANXA1 = {"Sox6:Tafa1", "Sox6:Vcan"}

_CAVEAT_MD = (
    "**Caveats (computational predictions/retrodictions).** "
    "*\"Receptor\"* is used loosely - some targets (e.g. TFRC, MTOR) are not "
    "cell-surface receptors. Occupancy is computed from an **estimated** brain "
    "Cmax, not measured CNS exposure. Mouse and human topology often **disagree** "
    "(e.g. DRD3); the species toggle exists because showing one silently is "
    "misleading. Read every value from the shipped CSVs.")


def _data_dir(data, cfg):
    """Directory holding the FDA data files (next to the human h5ad)."""
    if cfg is not None and getattr(cfg, "h5ad_path", None):
        return Path(cfg.h5ad_path).parent
    p = data.get("h5ad_path") if isinstance(data, dict) else None
    return Path(p).parent if p else None


def _load_csv(d, name):
    """Load a shipped CSV (returns None if the dir/file is missing)."""
    if d is None:
        return None
    f = d / name
    if not f.exists():
        return None
    df = pd.read_csv(f)
    df.columns = [str(c) for c in df.columns]
    return df


def _num(df, col):
    """Numeric column coerced with NaNs for non-numeric/missing entries."""
    if col not in df.columns:
        return pd.Series(np.nan, index=df.index)
    return pd.to_numeric(df[col], errors="coerce")


def _family_of(label):
    """Family prefix from a subtype label ('Sox6:Vcan' -> 'Sox6')."""
    s = str(label)
    return s.split(":")[0] if ":" in s else s


def _missing(name):
    return pn.Column(pn.pane.Markdown(
        f"**FDA data not found.** Expected `{name}` next to the browser h5ad."),
        sizing_mode="stretch_width")


# --------------------------------------------------------------------------- #
# Panel A: receptors scatter (mouse vs. human topology rho)                    #
# --------------------------------------------------------------------------- #
def _receptors_fig(df):
    """Mouse-vs-human topology-rho scatter, class-coloured, with the most-drugged
    and most-discordant targets labelled. Returns a plotly figure dict.

    customdata[0] = human_gene on every marker AND every label -> the
    click-to-connect channel still resolves when a labelled point is clicked.
    """
    rho_m = _num(df, "rho_mouse")
    rho_h = _num(df, "rho_human")
    n_drugs = _num(df, "n_approved_drugs").fillna(0.0).clip(lower=0.0)
    cls = df["receptor_class"].astype(str) if "receptor_class" in df \
        else pd.Series("NA", index=df.index)
    gene = df["human_gene"].astype(str) if "human_gene" in df \
        else pd.Series("?", index=df.index)

    keep = rho_m.notna() & rho_h.notna()
    w = pd.DataFrame({
        "gene": gene[keep].to_numpy(), "cls": cls[keep].to_numpy(),
        "rho_m": rho_m[keep].to_numpy(), "rho_h": rho_h[keep].to_numpy(),
        "n": n_drugs[keep].to_numpy(),
    }).reset_index(drop=True)
    if len(w) == 0:
        return {"data": [], "layout": {"annotations": [
            {"text": "No receptors with both mouse and human topology rho.",
             "showarrow": False, "xref": "paper", "yref": "paper",
             "x": 0.5, "y": 0.5}], "paper_bgcolor": "rgba(0,0,0,0)"}}

    # sign-discordant = mouse & human disagree on the sign of topology rho.
    w["disc"] = (np.sign(w["rho_m"]) != np.sign(w["rho_h"]))
    # label the canonical most-drugged six + the 4 most discordant by |gap|.
    must = {"DRD2", "HTR2A", "OPRM1", "CHRM3", "CHRM1", "ADRB1"}
    w["gap"] = (w["rho_m"] - w["rho_h"]).abs()
    disc_lab = set(w[w["disc"]].sort_values("gap", ascending=False)["gene"].head(4))
    label_set = must | disc_lab
    sizes = 9.0 + 4.2 * np.sqrt(w["n"].to_numpy())

    traces = []
    for c in ["GPCR", "Ionotropic", "RTK"]:
        m = (w["cls"] == c).to_numpy()
        if not m.any():
            continue
        sub = w[m]
        cd = np.column_stack([
            sub["gene"].to_numpy(), sub["cls"].to_numpy(),
            sub["rho_m"].to_numpy(), sub["rho_h"].to_numpy(), sub["n"].to_numpy(),
            np.where(sub["disc"].to_numpy(), "discordant", "concordant")])
        line_w = np.where(sub["disc"].to_numpy(), 2.0, 0.6)
        line_c = np.where(sub["disc"].to_numpy(), "#c1432b", "white")
        traces.append({
            "type": "scatter", "mode": "markers", "name": c,
            "x": sub["rho_m"].tolist(), "y": sub["rho_h"].tolist(),
            "marker": {"size": sizes[m].tolist(), "color": _CLASS_COLOR[c],
                       "opacity": 0.86,
                       "line": {"width": line_w.tolist(), "color": line_c.tolist()}},
            "customdata": cd.tolist(),
            "hovertemplate": ("<b>%{customdata[0]}</b> · %{customdata[1]}<br>"
                              "mouse rho %{customdata[2]:.2f}  human rho %{customdata[3]:.2f}<br>"
                              "approved drugs: %{customdata[4]:.0f}<br>"
                              "cross-species: %{customdata[5]}<extra></extra>"),
        })

    lab = w[w["gene"].isin(label_set)].copy()
    pos = ["top center" if y >= 0 else "bottom center" for y in lab["rho_h"]]
    label_trace = {
        "type": "scatter", "mode": "text",
        "x": lab["rho_m"].tolist(), "y": lab["rho_h"].tolist(),
        "text": [f"<b>{g}</b>" for g in lab["gene"]], "textposition": pos,
        "textfont": {"size": 11, "color": _INK},
        "customdata": [[g] for g in lab["gene"]],   # clicking a label resolves
        "hoverinfo": "skip", "showlegend": False,
    }
    ref = {"type": "scatter", "mode": "lines", "x": [-1, 1], "y": [-1, 1],
           "line": {"dash": "dot", "color": "#b8c0c8", "width": 1.2},
           "hoverinfo": "skip", "showlegend": False}
    disc_proxy = {"type": "scatter", "mode": "markers", "x": [None], "y": [None],
                  "name": "sign-discordant",
                  "marker": {"size": 11, "color": "rgba(0,0,0,0)",
                             "line": {"width": 2, "color": "#c1432b"}},
                  "hoverinfo": "skip"}

    n_disc = int(w["disc"].sum())
    layout = {
        "font": {"family": _FONT, "size": 13, "color": _INK},
        "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)",
        "margin": {"l": 70, "r": 24, "t": 64, "b": 56}, "height": 560,
        "title": {"text": ("<b>Cross-species topology of druggable targets</b><br>"
                           f"<span style='font-size:12px;color:{_MUTE}'>colour = "
                           "receptor class · size = approved drugs · red ring = "
                           f"mouse/human sign-discordant ({n_disc}/{len(w)})</span>"),
                  "x": 0.0, "xanchor": "left", "y": 0.97, "yanchor": "top",
                  "font": {"size": 17}},
        "xaxis": {"title": {"text": "mouse topology rho", "font": {"size": 12}},
                  "range": [-1.06, 1.06], "zeroline": True, "zerolinecolor": _AXIS,
                  "zerolinewidth": 1.2, "gridcolor": _GRID, "showline": False,
                  "tickfont": {"size": 11}},
        "yaxis": {"title": {"text": "human topology rho", "font": {"size": 12}},
                  "range": [-1.06, 1.06], "zeroline": True, "zerolinecolor": _AXIS,
                  "zerolinewidth": 1.2, "gridcolor": _GRID, "showline": False,
                  "tickfont": {"size": 11}},
        "legend": {"title": {"text": "receptor class", "font": {"size": 11}},
                   "font": {"size": 11}, "orientation": "v",
                   "x": 1.005, "xanchor": "left", "y": 1.0, "yanchor": "top",
                   "bgcolor": "rgba(255,255,255,0.0)"},
        "shapes": [
            {"type": "rect", "x0": 0, "x1": 1.06, "y0": -1.06, "y1": 0,
             "xref": "x", "yref": "y", "fillcolor": "rgba(193,67,43,0.05)",
             "line": {"width": 0}, "layer": "below"},
            {"type": "rect", "x0": -1.06, "x1": 0, "y0": 0, "y1": 1.06,
             "xref": "x", "yref": "y", "fillcolor": "rgba(193,67,43,0.05)",
             "line": {"width": 0}, "layer": "below"}],
        "annotations": [
            {"x": 0.97, "y": -0.97, "xref": "x", "yref": "y", "text": "discordant",
             "showarrow": False, "font": {"size": 10, "color": "#c1432b"},
             "xanchor": "right"},
            {"x": -0.97, "y": 0.97, "xref": "x", "yref": "y", "text": "discordant",
             "showarrow": False, "font": {"size": 10, "color": "#c1432b"},
             "xanchor": "left"}],
    }
    return {"data": [ref] + traces + [label_trace, disc_proxy], "layout": layout}


def _build_receptors(d, on_pick=None):
    df = _load_csv(d, "fda_receptors.csv")
    if df is None:
        return _missing("fda_receptors.csv")
    pane = pn.pane.Plotly(_receptors_fig(df), sizing_mode="stretch_width",
                          min_height=560, config={"displayModeBar": False})
    if on_pick is not None:
        def _on_click(event):
            pts = (event.new or {}).get("points") or []
            if pts:
                g = pts[0].get("customdata")
                if g:
                    on_pick(g[0] if isinstance(g, (list, tuple)) else g)
        pane.param.watch(_on_click, "click_data")
    note = pn.pane.Markdown(
        "**Click a receptor** to light up its expression on the UMAP and its "
        "aligned family's projection on the 3D brain. Points in the tinted "
        "off-diagonal quadrants (red ring) flip sign between mouse and human.",
        sizing_mode="stretch_width", styles={"font-size": "12px", "color": "#5a6470"})
    return pn.Column(pane, note, sizing_mode="stretch_width")


# --------------------------------------------------------------------------- #
# Panel B: drugs selectivity bar coloured by clinical actionability            #
# --------------------------------------------------------------------------- #
def _drugs_fig(df):
    """Sox6/Calb1 selectivity bars coloured by clinical actionability tier and
    tagged with the real PD-trial outcome (the retrodiction story). Returns a
    plotly figure dict."""
    act_color = {
        "HIGH (validation)": "#1a7a3c", "HIGH": "#52b788", "MODERATE": "#e9b949",
        "LOW (exposure-limited; correct target)": "#e8833a",
        "LOW (anti-selective; resilient population)": "#c1432b",
        "LOW (discordant)": "#8b1e3f"}
    act_tier = {
        "HIGH (validation)": "Validated", "HIGH": "High actionability",
        "MODERATE": "Moderate",
        "LOW (exposure-limited; correct target)": "Trial failed (exposure)",
        "LOW (anti-selective; resilient population)": "Trial failed (wrong cells)",
        "LOW (discordant)": "Trial failed (discordant)"}
    tier_rank = {"HIGH (validation)": 0, "HIGH": 1, "MODERATE": 2,
                 "LOW (exposure-limited; correct target)": 3,
                 "LOW (anti-selective; resilient population)": 4,
                 "LOW (discordant)": 5}

    drug = df["drug"].astype(str)
    sel = _num(df, "selectivity_sox6_vs_calb1_family")
    act = df["topology_actionability"].astype(str) \
        if "topology_actionability" in df else pd.Series("NA", index=df.index)
    mech = df["mechanism"].astype(str) if "mechanism" in df \
        else pd.Series("", index=df.index)
    status = df["clinical_trial_status"].astype(str) \
        if "clinical_trial_status" in df else pd.Series("", index=df.index)
    concern = df["key_concern"].astype(str) if "key_concern" in df \
        else pd.Series("", index=df.index)
    target = df["target"].astype(str) if "target" in df \
        else pd.Series("", index=df.index)
    rho_m, rho_h = _num(df, "rho_mouse_topology"), _num(df, "rho_human_topology")

    w = pd.DataFrame({"drug": drug, "sel": sel, "act": act, "mech": mech,
                      "status": status, "concern": concern, "target": target,
                      "rho_m": rho_m, "rho_h": rho_h})
    w = w[w["sel"].notna()].copy()
    if len(w) == 0:
        return {"data": [], "layout": {"annotations": [
            {"text": "No drugs with a Sox6-vs-Calb1 selectivity value.",
             "showarrow": False, "xref": "paper", "yref": "paper",
             "x": 0.5, "y": 0.5}], "paper_bgcolor": "rgba(0,0,0,0)"}}

    # rank by actionability tier (validated/high on top), then selectivity.
    w["trank"] = w["act"].map(lambda a: tier_rank.get(a, 9))
    w = w.sort_values(["trank", "sel"], ascending=[True, True]).reset_index(drop=True)
    colors = [act_color.get(a, "#9aa5b1") for a in w["act"]]
    tier_tags = [act_tier.get(a, a) for a in w["act"]]

    def short_status(s):
        s = str(s)
        if "FAIRPARK" in s:
            return "FAIRPARK-II: worsened"
        if "STEADY" in s:
            return "STEADY-PD3: negative"
        if "ADAGIO" in s or "disease-modification failed" in s:
            return "ADAGIO: DM failed"
        if "FDA-approved for PD" in s:
            return "FDA-approved (PD)"
        if "Phase 2b positive" in s:
            return "Phase 2b+ (DLB)"
        if "No PD trials" in s:
            return "untested in PD"
        return s
    status_tag = [short_status(s) for s in w["status"]]

    cd = np.column_stack([
        w["target"].to_numpy(), w["mech"].to_numpy(), w["status"].to_numpy(),
        w["concern"].to_numpy(), w["rho_m"].to_numpy(), w["rho_h"].to_numpy(),
        np.array(tier_tags, dtype=object), w["act"].to_numpy()])
    bar = {
        "type": "bar", "orientation": "h",
        "x": w["sel"].tolist(), "y": w["drug"].tolist(),
        "marker": {"color": colors, "line": {"width": 0}},
        "width": 0.62, "showlegend": False, "customdata": cd.tolist(),
        "hovertemplate": ("<b>%{y}</b> · %{customdata[0]}<br>%{customdata[1]}<br>"
                          "Sox6/Calb1 selectivity: <b>%{x:.2f}x</b><br>"
                          "actionability: %{customdata[7]}<br>"
                          "trial: %{customdata[2]}<br>concern: %{customdata[3]}<br>"
                          "rho mouse %{customdata[4]:.2f} · human %{customdata[5]:.2f}<extra></extra>"),
    }
    xmax = float(w["sel"].max())
    annos = [{"x": xv, "y": yv, "xref": "x", "yref": "y", "text": tag,
              "xanchor": "left", "yanchor": "middle", "showarrow": False,
              "xshift": 8, "font": {"size": 10.5, "color": _MUTE}}
             for yv, xv, tag in zip(w["drug"], w["sel"], status_tag)]
    legend_order = ["HIGH (validation)", "HIGH", "MODERATE",
                    "LOW (exposure-limited; correct target)",
                    "LOW (anti-selective; resilient population)",
                    "LOW (discordant)"]
    present = set(w["act"])
    legend_traces = [{"type": "bar", "x": [None], "y": [None], "orientation": "h",
                      "name": act_tier.get(a, a), "marker": {"color": act_color[a]},
                      "showlegend": True, "hoverinfo": "skip"}
                     for a in legend_order if a in present]

    layout = {
        "font": {"family": _FONT, "size": 13, "color": _INK},
        "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)",
        "margin": {"l": 104, "r": 190, "t": 70, "b": 54}, "height": 430,
        "barmode": "overlay",
        "title": {"text": ("<b>Topology actionability retrodicts the clinic</b><br>"
                           f"<span style='font-size:12px;color:{_MUTE}'>bar length = "
                           "Sox6/Calb1 selectivity (>1 = vulnerable-tier selective) "
                           "· colour = clinical actionability tier</span>"),
                  "x": 0.0, "xanchor": "left", "y": 0.97, "yanchor": "top",
                  "font": {"size": 17}},
        "xaxis": {"title": {"text": "Sox6 vs Calb1 family selectivity", "font": {"size": 12}},
                  "range": [0, xmax * 1.55], "zeroline": False, "gridcolor": _GRID,
                  "tickfont": {"size": 11}, "showline": False},
        "yaxis": {"tickfont": {"size": 12.5, "color": _INK}, "showgrid": False,
                  "autorange": "reversed"},
        "shapes": [{"type": "line", "x0": 1.0, "x1": 1.0, "y0": 0, "y1": 1,
                    "xref": "x", "yref": "paper",
                    "line": {"dash": "dash", "color": _AXIS, "width": 1.2}}],
        "annotations": annos + [
            {"x": 1.0, "y": 1.0, "xref": "x", "yref": "paper", "yshift": 8,
             "text": "1x = no family preference", "showarrow": False,
             "font": {"size": 9.5, "color": _MUTE}, "xanchor": "center"}],
        "legend": {"title": {"text": "clinical actionability", "font": {"size": 11}},
                   "font": {"size": 10.5}, "orientation": "v",
                   "x": 1.002, "xanchor": "left", "y": 1.0, "yanchor": "top",
                   "traceorder": "normal", "bgcolor": "rgba(255,255,255,0)"},
        "bargap": 0.4,
    }
    return {"data": [bar] + legend_traces, "layout": layout}


def _build_drugs(d):
    df = _load_csv(d, "fda_drugs.csv")
    if df is None:
        return _missing("fda_drugs.csv")
    pane = pn.pane.Plotly(_drugs_fig(df), sizing_mode="stretch_width",
                          min_height=430, config={"displayModeBar": False})
    note = pn.pane.Markdown(
        "Bar length = Sox6-vs-Calb1 family selectivity; colour = clinical "
        "actionability tier; each bar is tagged with its real PD-trial outcome. "
        "The ordering is the retrodiction: topology-actionable drugs on top, "
        "documented trial failures at the bottom.",
        sizing_mode="stretch_width", styles={"font-size": "12px", "color": "#5a6470"})
    return pn.Column(pane, note, sizing_mode="stretch_width")


# --------------------------------------------------------------------------- #
# Panel C: occupancy heatmap (subtype x drug), per-DRUG normalized             #
# --------------------------------------------------------------------------- #
def _occupancy_fig(df, species="human"):
    """Per-DRUG (per-column) min-max normalized engagement heatmap so every
    drug's subtype-selectivity profile is visible (fixes the single-drug bug).
    Drug columns are ordered most-Sox6-selective -> most-Calb1-selective; a
    white dot marks each drug's top-engaged subtype; raw pharmscore + within-
    drug rank are kept in the hover. species in {human, mouse}."""
    df = df.copy()
    df["drug"] = df["drug"].astype(str)
    df["subtype"] = df["subtype"].astype(str)
    fam = df["family"].astype(str) if "family" in df.columns \
        else df["subtype"].map(_family_of)
    df["__fam"] = fam
    score_col = "pharmscore_human" if species == "human" else "pharmscore_mouse"
    df["__ph"] = _num(df, score_col)
    df["__top3"] = df["is_top3_vulnerable"].astype(str) \
        if "is_top3_vulnerable" in df else ""

    # row order = vulnerability axis: Sox6 (vulnerable) -> Calb1 -> Gad2; within
    # Sox6, canonical Anxa1 subtypes (Sox6:Tafa1, Sox6:Vcan) + top3 float to top.
    fam_rank = {"Sox6": 0, "Calb1": 1, "Gad2": 2}
    sub_fam = (df[["subtype", "__fam"]].drop_duplicates("subtype")
               .set_index("subtype")["__fam"])
    top3_sub = (df.assign(_t=df["__top3"].str.lower().eq("true"))
                .groupby("subtype")["_t"].any())

    def sort_key(s):
        f = sub_fam.get(s, "Sox6")
        return (fam_rank.get(f, 9),
                0 if s in _ANXA1 else (1 if top3_sub.get(s, False) else 2), str(s))
    subtypes = sorted(sub_fam.index, key=sort_key)

    # column order = Sox6/Calb1 selectivity (most Sox6-selective drug first), so
    # the heatmap reads as a vulnerable -> resilient drug gradient left to right.
    csel = {}
    for dn, g in df.groupby("drug"):
        sm = g[g["__fam"] == "Sox6"]["__ph"].mean()
        cm = g[g["__fam"] == "Calb1"]["__ph"].mean()
        csel[dn] = (sm / cm) if (cm and cm > 0) else np.inf
    drugs = sorted(csel, key=lambda dn: -csel[dn])

    n_s, n_d = len(subtypes), len(drugs)
    raw = np.full((n_s, n_d), np.nan)
    rank = np.full((n_s, n_d), np.nan)
    top3 = np.empty((n_s, n_d), dtype=object)
    top3[:] = ""
    ri = {s: i for i, s in enumerate(subtypes)}
    ci = {dn: j for j, dn in enumerate(drugs)}
    for _, row in df.iterrows():
        i, j = ri.get(row["subtype"]), ci.get(row["drug"])
        if i is None or j is None:
            continue
        if pd.notna(row["__ph"]):
            raw[i, j] = float(row["__ph"])
        top3[i, j] = str(row["__top3"])

    # per-column min-max normalization -> relative engagement in [0,1].
    norm = np.full((n_s, n_d), np.nan)
    for j in range(n_d):
        col = raw[:, j]
        fin = np.isfinite(col)
        if fin.sum() == 0:
            continue
        lo, hi = np.nanmin(col), np.nanmax(col)
        norm[fin, j] = (col[fin] - lo) / (hi - lo) if hi > lo else 0.5
        order = (-np.where(fin, col, -np.inf)).argsort()
        r = np.full(n_s, np.nan)
        r[order[:int(fin.sum())]] = np.arange(1, int(fin.sum()) + 1)
        rank[:, j] = r

    n_fin = [int(np.isfinite(raw[:, j]).sum()) for j in range(n_d)]
    cd = [[[subtypes[i], drugs[j],
            None if not np.isfinite(raw[i, j]) else float(raw[i, j]),
            None if not np.isfinite(rank[i, j]) else int(rank[i, j]),
            n_fin[j], top3[i, j]] for j in range(n_d)] for i in range(n_s)]
    zvals = np.where(np.isfinite(norm), norm, None).tolist()
    zmin, zmax = percentile_color_limits(norm)

    heat = {
        "type": "heatmap", "x": drugs, "y": subtypes, "z": zvals,
        "colorscale": _ENGAGE_SCALE, "zmin": zmin, "zmax": zmax,
        "xgap": 2, "ygap": 2,
        "colorbar": {"title": {"text": "relative<br>engagement", "side": "right",
                               "font": {"size": 10.5}}, "thickness": 12, "len": 0.66,
                     "y": 0.5, "yanchor": "middle", "tickvals": [0, 0.5, 1.0],
                     "ticktext": ["min", "mid", "max"], "tickfont": {"size": 10},
                     "outlinewidth": 0},
        "customdata": cd,
        "hovertemplate": ("<b>%{customdata[1]}</b> → %{y}<br>"
                          "relative engagement: %{z:.2f}<br>"
                          "raw pharmscore: %{customdata[2]:.2f}<br>"
                          "rank in drug: #%{customdata[3]} of %{customdata[4]}<br>"
                          "top3-vulnerable subtype: %{customdata[5]}<extra></extra>"),
    }

    # white dot marks each drug's top-engaged (argmax) subtype.
    dot_annos = []
    for j in range(n_d):
        col = raw[:, j]
        if not np.isfinite(col).any():
            continue
        i = int(np.nanargmax(col))
        dot_annos.append({"x": drugs[j], "y": subtypes[i], "text": "●",
                          "showarrow": False, "xanchor": "center",
                          "yanchor": "middle", "opacity": 0.92,
                          "font": {"family": _FONT, "size": 8, "color": "white"}})

    # family group bands + rotated labels in the left gutter.
    fam_of_sub = [sub_fam.get(s, "Sox6") for s in subtypes]
    shapes, fam_annos, start = [], [], 0
    for k in range(1, n_s + 1):
        if k == n_s or fam_of_sub[k] != fam_of_sub[start]:
            f = fam_of_sub[start]
            y0, y1 = start - 0.5, k - 1 + 0.5
            shapes.append({"type": "rect", "xref": "paper", "yref": "y",
                           "x0": -0.205, "x1": -0.188, "y0": y0, "y1": y1,
                           "fillcolor": _FAM_BAND.get(f, "#999"), "line": {"width": 0}})
            fam_annos.append({"xref": "paper", "yref": "y", "x": -0.214,
                              "y": (y0 + y1) / 2.0, "text": f"<b>{f}</b>",
                              "textangle": -90, "showarrow": False,
                              "xanchor": "center", "yanchor": "middle",
                              "font": {"size": 10.5, "color": _FAM_BAND.get(f, "#555")}})
            start = k

    yticktext = [f"<b>{s}</b>" if s in _ANXA1 else s for s in subtypes]
    sp_label = species.capitalize()
    layout = {
        "font": {"family": _FONT, "size": 13, "color": _INK},
        "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)",
        "margin": {"l": 178, "r": 20, "t": 86, "b": 140},
        "height": max(460, 27 * n_s + 200),
        "title": {"text": ("<b>Per-drug target engagement across the vulnerability "
                           f"axis · {sp_label}</b><br>"
                           f"<span style='font-size:12px;color:{_MUTE}'>each column "
                           "normalized 0-1 (relative engagement) · ● = top-engaged "
                           "subtype · drugs ordered Sox6→Calb1 selective · raw "
                           "pharmscore + rank in hover</span>"),
                  "x": 0.0, "xanchor": "left", "y": 0.97, "yanchor": "top",
                  "font": {"size": 17}},
        "xaxis": {"side": "bottom", "tickangle": -35,
                  "tickfont": {"size": 11.5, "color": _INK}, "showgrid": False,
                  "ticks": "", "automargin": False},
        "yaxis": {"autorange": "reversed", "tickmode": "array",
                  "tickvals": list(range(n_s)), "ticktext": yticktext,
                  "tickfont": {"size": 10.5}, "showgrid": False, "ticks": "",
                  "automargin": False},
        "shapes": shapes,
        "annotations": fam_annos + dot_annos + [
            {"xref": "paper", "yref": "paper", "x": 0.0, "y": -0.20,
             "text": ("<b>Sox6</b> = vulnerable ventral tier (red, Anxa1 bold) "
                      "→ <b>Calb1</b> = resilient dorsal tier"),
             "showarrow": False, "xanchor": "left",
             "font": {"size": 10.5, "color": _MUTE}}],
    }
    return {"data": [heat], "layout": layout}


def _build_occupancy(d):
    df = _load_csv(d, "fda_occupancy.csv")
    if df is None:
        return _missing("fda_occupancy.csv")
    for c in ("drug", "subtype"):
        if c not in df.columns:
            return pn.Column(pn.pane.Markdown(
                f"**fda_occupancy.csv missing required column `{c}`.**"),
                sizing_mode="stretch_width")

    species = pn.widgets.RadioButtonGroup(
        name="Species", options=["Human", "Mouse"], value="Human",
        button_type="default", button_style="outline",
        sizing_mode="fixed", width=200)
    pane = pn.pane.Plotly(sizing_mode="stretch_width", min_height=460,
                          config={"displayModeBar": False})
    note = pn.pane.Markdown("", sizing_mode="stretch_width",
                            styles={"font-size": "12px", "color": "#5a6470"})

    def _render(*_e):
        pane.object = _occupancy_fig(df, species.value.lower())
        note.object = (
            f"Each drug column is normalized to its own range (**{species.value.lower()}** "
            "relative engagement), so every drug's subtype-selectivity reads - not "
            "just the highest-abundance one. Raw pharmscore + within-drug rank are "
            "in the hover. Mouse and human disagree; toggle to see both.")

    species.param.watch(_render, "value")
    _render()
    return pn.Column(species, pane, note, sizing_mode="stretch_width")


# --------------------------------------------------------------------------- #
# Public tab builder                                                           #
# --------------------------------------------------------------------------- #
def build_druggable_tab(data, widgets=None, callbacks=None, cfg=None):
    """FDA druggability of the human DA topology axis.

    Three sub-views (RadioButtonGroup + pn.bind dispatch):

    - **Receptors**: per-target mouse-vs-human topology rho scatter, sized by
      number of approved drugs, coloured by receptor class, key targets labelled
      and sign-discordant targets ringed. Click a point to drive UMAP + brain.
    - **Drugs**: FDA drugs ranked by Sox6-vs-Calb1 family selectivity, coloured
      by clinical actionability and tagged with real PD-trial outcomes.
    - **Occupancy**: subtype x drug per-drug-normalized engagement heatmap with a
      Human/Mouse species toggle (the two species disagree - neither is hidden).

    Parameters mirror the htabs build_*_tab contract. Returns a pn.Column.
    """
    cb = callbacks or {}
    w = widgets or {}
    if cfg is None:
        cfg = cb.get("cfg")
    d = _data_dir(data, cfg)

    # ---- FDA connectivity: clicking a receptor drives BOTH the UMAP and brain.
    # receptor expression (UMAP) -> aligned subtypes -> their projection (brain).
    _obs = data.get("obs") if isinstance(data, dict) else None

    def _family_weights(gene):
        """Per-family mean expression of `gene` over the per-cell remap, used to
        blend the 3 family projections into a receptor-specific brain circuit.
        Anxa1 = Sox6:Tafa1+Vcan; Sox6 = the rest of Sox6; Calb1 = Calb1 (disjoint,
        matching the 3 projection groups). Returns {family: weight} or None."""
        import scipy.sparse as _sp
        X = data.get("X_lognorm_csc") if isinstance(data, dict) else None
        gnl = data.get("gene_names_lower", {}) if isinstance(data, dict) else {}
        if X is None or _obs is None or "hmoe_subtype" not in _obs:
            return None
        idx = gnl.get(str(gene).lower())
        if idx is None:
            return None
        col = X[:, idx]
        expr = (np.asarray(col.todense()).flatten() if _sp.issparse(col)
                else np.asarray(col).flatten())
        hmoe = _obs["hmoe_subtype"].astype(str)
        anxa1 = hmoe.isin(["Sox6:Tafa1", "Sox6:Vcan"]).to_numpy()
        sox6 = hmoe.str.startswith("Sox6").to_numpy() & ~anxa1
        calb1 = hmoe.str.startswith("Calb1").to_numpy()
        masks = {"Anxa1": anxa1, "Sox6": sox6, "Calb1": calb1}
        return {f: (float(expr[m].mean()) if m.any() else 0.0)
                for f, m in masks.items()}

    def _trace_connectivity(gene):
        if not gene:
            return
        if "gene_input" in w and "color_mode" in w:   # UMAP: receptor expression
            w["gene_input"].value = gene
            w["color_mode"].value = "Gene"
        wts = _family_weights(gene)                    # brain: receptor-weighted
        if wts and callable(cb.get("_brain_set_weights")):  # blend of 3 families
            cb["_brain_set_weights"](wts, label=f"**{gene}** circuit")
        elif wts and callable(cb.get("_brain_set_family")):  # fallback (old hook)
            cb["_brain_set_family"](max(wts, key=wts.get))
        if callable(cb.get("_brain_focus_whole")):
            cb["_brain_focus_whole"]()
        if "merfish_layout" in w:                      # show UMAP + Brain
            w["merfish_layout"].value = "Shared"

    view = pn.widgets.RadioButtonGroup(
        name="View", options=["Receptors", "Drugs", "Occupancy"],
        value="Receptors", button_type="default", button_style="outline",
        sizing_mode="stretch_width", margin=(2, 0, 6, 0))

    def _panel(v):
        if v == "Drugs":
            return _build_drugs(d)
        if v == "Occupancy":
            return _build_occupancy(d)
        return _build_receptors(d, on_pick=_trace_connectivity)

    caveats = pn.pane.Markdown(
        _CAVEAT_MD, sizing_mode="stretch_width",
        styles={"font-size": "11px", "color": "#718096"})

    return pn.Column(
        view,
        pn.bind(_panel, view),
        caveats,
        sizing_mode="stretch_width",
    )
