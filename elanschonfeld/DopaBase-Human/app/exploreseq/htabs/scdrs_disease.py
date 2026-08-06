"""scDRS x disease convergence tab.

Tests whether polygenic disease risk (per-cell scDRS norm score) concentrates
in the cells / genes that change between control and disease. Kamath-only
(the disease_status axis Ctrl/PD/LBD exists only in the Kamath study; Siletti
cells carry no case/control label).

Two views, toggled at the top:

  (a) "Risk by disease status" — for a chosen subtype, per-cell scDRS-PD split
      into Ctrl vs PD violins (via analysis.build_violin_figure). Answers: does
      the same subtype carry MORE polygenic risk in PD donors than control
      donors? (a within-subtype shift would hint that the risk score itself is
      disease-state sensitive, not just cell-type intrinsic).

  (b) "Convergence" — within a chosen subtype, run disease DE (PD vs Ctrl) and
      scatter each gene's disease log2 fold-change (x) against that gene's
      Pearson correlation to the per-cell scDRS norm score (y). The upper-right
      / lower-left quadrants are the convergent genes: up in disease AND
      positively risk-associated (or down AND negatively). A 2x2 quadrant count
      summary tallies the four classes among the DE-significant genes.

Contract: build_scdrs_disease_tab(data, widgets, callbacks, cfg=None) -> pn.Column,
matching the (data, widgets, callbacks) shape used by v3_tabs.py with cfg added
so the trait list + cluster groupings come from config (the closure resolvers in
callbacks.py are not exported). Grouping defaults to HMoE per the global rule.
"""
from __future__ import annotations

import html

import numpy as np
import pandas as pd
import panel as pn
import plotly.graph_objects as go
import scipy.sparse as sp

from ..analysis import (build_violin_figure, cp10k_gene_means,
                        sparse_wilcoxon_de)
from ..button_group import wide_radio_group
from ..constants import SCDRS_EXCLUDED_GROUPING_COLS

PLOTLY_FONT = "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"

# Disease-status label normalization. The Kamath axis is Ctrl/PD/LBD; we test
# PD vs the control group and accept the common control spellings.
_CTRL_LABELS = {"ctrl", "control", "hc", "healthy"}
_PD_LABELS = {"pd", "parkinson", "parkinsons", "parkinson's disease"}


# --------------------------------------------------------------------------
# Grouping / trait resolution (self-contained; the callbacks.py closures that
# do this are not exported).
# --------------------------------------------------------------------------
def _grouping_specs(data, cfg):
    """[(display_name, obs_column)] for cluster groupings present in obs."""
    obs = data["obs"]
    out = []
    if cfg is not None and getattr(cfg, "cluster_groupings", None):
        for g in cfg.cluster_groupings:
            if g.obs_column in obs.columns \
                    and g.obs_column not in SCDRS_EXCLUDED_GROUPING_COLS:
                out.append((g.display_name, g.obs_column))
    if not out:
        # Fallback: any obs column that looks like a subtype/cluster label.
        for col in ("hmoe_subtype", "orig_subtype", "consensus_subtype"):
            if col in obs.columns:
                out.append((col, col))
    return out


def _default_grouping_display(specs):
    """HMoE grouping is the mandated default; else first available."""
    for disp, col in specs:
        if "hmoe" in disp.lower() or "hmoe" in col.lower():
            return disp
    return specs[0][0] if specs else None


def _obs_col_for_display(specs, display):
    for disp, col in specs:
        if disp == display:
            return col
    return specs[0][1] if specs else None


def _palette_for_col(data, obs_column):
    pbc = data.get("palette_by_col") or {}
    return pbc.get(obs_column, {}) or {}


def _trait_options(cfg):
    """{display_name: trait_id} from cfg.scdrs.traits; default to pd."""
    opts = {}
    if cfg is not None and getattr(cfg, "scdrs", None) is not None:
        for t in getattr(cfg.scdrs, "traits", []) or []:
            opts[f"{t.display_name} ({t.trait_id})"] = t.trait_id
    if not opts:
        opts = {"Parkinson's Disease (pd)": "pd"}
    return opts


def _kamath_mask(obs):
    """Boolean mask of Kamath cells (the only study with disease_status)."""
    if "study" in obs.columns:
        s = obs["study"].astype(str).str.lower().to_numpy()
        m = s == "kamath"
        if m.any():
            return m
    # No study column or no Kamath label: fall back to rows with a non-null
    # disease_status (Siletti cells carry no case/control label).
    if "disease_status" in obs.columns:
        ds = obs["disease_status"].astype(str).str.lower().to_numpy()
        return ~np.isin(ds, ("nan", "none", "", "unknown"))
    return np.ones(len(obs), dtype=bool)


def _disease_class(obs):
    """Per-cell normalized disease class: 'ctrl' / 'pd' / 'other' / 'na'."""
    if "disease_status" not in obs.columns:
        return np.full(len(obs), "na", dtype=object)
    raw = obs["disease_status"].astype(str).str.strip().str.lower().to_numpy()
    out = np.full(len(raw), "other", dtype=object)
    out[np.isin(raw, list(_CTRL_LABELS))] = "ctrl"
    out[np.isin(raw, list(_PD_LABELS))] = "pd"
    out[np.isin(raw, ("nan", "none", "", "unknown"))] = "na"
    return out


# --------------------------------------------------------------------------
# Tab builder
# --------------------------------------------------------------------------
def build_scdrs_disease_tab(data, widgets, callbacks, cfg=None):
    obs = data["obs"]
    specs = _grouping_specs(data, cfg)

    # Hard requirements: a disease_status axis and at least one scdrs score.
    has_disease = "disease_status" in obs.columns
    scdrs_cols = [c for c in obs.columns
                  if c.startswith("scdrs_") and c.endswith("_norm_score")]
    if not has_disease or not scdrs_cols or not specs:
        missing = []
        if not has_disease:
            missing.append("obs['disease_status']")
        if not scdrs_cols:
            missing.append("scdrs_*_norm_score columns")
        if not specs:
            missing.append("cluster groupings")
        return pn.Column(pn.pane.Markdown(
            "### scDRS x disease convergence — unavailable\n"
            "This tab needs " + ", ".join(missing) + "."))

    kam_mask = _kamath_mask(obs)
    dclass = _disease_class(obs)
    # Kamath cells with a usable Ctrl or PD label.
    usable = kam_mask & np.isin(dclass, ("ctrl", "pd"))

    grp_default = _default_grouping_display(specs)

    # ---- controls ----
    trait_opts = _trait_options(cfg)
    trait_default = "pd" if "pd" in trait_opts.values() else next(iter(trait_opts.values()))
    trait_default_disp = next(k for k, v in trait_opts.items() if v == trait_default)
    trait_select = pn.widgets.Select(
        name="Trait", options=trait_opts, value=trait_default_disp,
        width=260)

    grouping_select = wide_radio_group(
        name="Cluster grouping",
        options={d: d for d, _ in specs}, value=grp_default)

    subtype_select = pn.widgets.Select(name="Subtype", options=[], width=320)

    view_toggle = pn.widgets.RadioButtonGroup(
        name="View",
        options=["Risk by disease status", "Convergence"],
        value="Risk by disease status",
        button_type="primary", button_style="outline", width=420)

    run_btn = pn.widgets.Button(
        name="Run DE x risk", button_type="primary", width=150,
        visible=False)

    n_chip = pn.pane.HTML("", sizing_mode="stretch_width",
                          margin=(0, 0, 6, 2))
    plot_pane = pn.pane.Plotly(height=480, sizing_mode="stretch_width",
                               config={"displayModeBar": False})
    quad_pane = pn.pane.HTML("", sizing_mode="stretch_width")

    # ---- subtype population per grouping ----
    def _current_col():
        return _obs_col_for_display(specs, grouping_select.value)

    def _populate_subtypes(*_e):
        col = _current_col()
        labels = obs[col].astype(str).to_numpy()
        # Only subtypes that actually have usable (Ctrl/PD, Kamath) cells.
        sub = labels[usable]
        uniq = sorted(pd.unique(sub).tolist())
        prev = subtype_select.value
        subtype_select.options = uniq
        if uniq:
            subtype_select.value = prev if prev in uniq else uniq[0]

    # ---- (a) violin view ----
    def _render_violin():
        quad_pane.object = ""
        col = _current_col()
        labels = obs[col].astype(str).to_numpy()
        sub = subtype_select.value
        trait = trait_select.value
        score_col = f"scdrs_{trait}_norm_score"
        if score_col not in obs.columns:
            n_chip.object = _warn(f"no scDRS column {score_col}")
            plot_pane.object = _empty_fig()
            return
        cell_mask = usable & (labels == sub)
        n = int(cell_mask.sum())
        if n == 0:
            n_chip.object = _warn(f"no Kamath Ctrl/PD cells in {sub}")
            plot_pane.object = _empty_fig()
            return
        scores = np.asarray(obs[score_col].to_numpy(), dtype=float)[cell_mask]
        groups = dclass[cell_mask].astype(str)
        # Pretty labels + a fixed Ctrl/PD palette.
        disp = np.where(groups == "ctrl", "Control", "PD")
        n_ctrl = int((groups == "ctrl").sum())
        n_pd = int((groups == "pd").sum())
        pal = {"Control": "#9e9e9e", "PD": "#d62728"}
        fig = build_violin_figure(
            scores, disp, f"scDRS {trait.upper()}",
            log_xform=False, scale_label="norm score", color_map=pal)
        if fig is None:
            plot_pane.object = _empty_fig()
        else:
            fig.update_layout(
                title=dict(
                    text=f"{sub}: per-cell scDRS {trait.upper()} risk, "
                         f"Control vs PD (Kamath)",
                    font=dict(size=13)),
                font=dict(family=PLOTLY_FONT),
                margin=dict(l=60, r=20, t=46, b=40))
            plot_pane.object = fig
        # Mann-Whitney U on the two groups for a quantitative shift readout.
        # Drop NaN scores before the test.
        p_txt = ""
        try:
            from scipy.stats import mannwhitneyu
            s_pd = scores[groups == "pd"]
            s_ctrl = scores[groups == "ctrl"]
            s_pd = s_pd[~np.isnan(s_pd)]
            s_ctrl = s_ctrl[~np.isnan(s_ctrl)]
            if s_pd.size > 1 and s_ctrl.size > 1:
                _, p = mannwhitneyu(
                    s_pd, s_ctrl, alternative="two-sided")
                p_txt = f" &middot; Mann-Whitney p = {p:.2g}"
        except Exception:
            p_txt = ""
        n_chip.object = _info(
            f"n = {n} cells ({n_ctrl} Control, {n_pd} PD) in "
            f"<b>{html.escape(str(sub))}</b>{p_txt}")

    # ---- (b) convergence view ----
    def _render_convergence(*_e):
        col = _current_col()
        labels = obs[col].astype(str).to_numpy()
        sub = subtype_select.value
        trait = trait_select.value
        score_col = f"scdrs_{trait}_norm_score"
        if score_col not in obs.columns:
            n_chip.object = _warn(f"no scDRS column {score_col}")
            plot_pane.object = _empty_fig()
            quad_pane.object = ""
            return
        sub_mask = usable & (labels == sub)
        idx = np.where(sub_mask)[0]
        groups = dclass[idx]
        idx_pd = idx[groups == "pd"]
        idx_ctrl = idx[groups == "ctrl"]
        n_pd, n_ctrl = len(idx_pd), len(idx_ctrl)
        if n_pd < 3 or n_ctrl < 3:
            n_chip.object = _warn(
                f"{sub}: need >=3 cells per group (PD={n_pd}, Ctrl={n_ctrl})")
            plot_pane.object = _empty_fig()
            quad_pane.object = ""
            return

        X = data["X_csc"]  # raw counts (cells x genes)
        gene_names = np.asarray(data["gene_names"])
        n_genes = X.shape[1]

        # Restrict to genes expressed in either group (>=3 cells) to avoid
        # testing all-zero genes (faster + cleaner volcano-style result).
        Xa = sp.csr_matrix(X[idx_pd])
        Xb = sp.csr_matrix(X[idx_ctrl])
        det_a = np.asarray((Xa > 0).sum(axis=0)).ravel()
        det_b = np.asarray((Xb > 0).sum(axis=0)).ravel()
        keep = np.where((det_a >= 3) | (det_b >= 3))[0]
        if keep.size == 0:
            n_chip.object = _warn(f"{sub}: no detectably expressed genes")
            plot_pane.object = _empty_fig()
            quad_pane.object = ""
            return

        # Disease DE: PD (A) vs Ctrl (B). log2FC on raw mean counts with a +1
        # pseudocount (matches disease.py so detection-filtered genes don't
        # explode the fold-change).
        mean_a, mean_b, pvals = sparse_wilcoxon_de(Xa, Xb, keep)
        # CP10K-normalised means; raw means would report a depth difference
        # between PD and Ctrl cells as a fold change. Xa/Xb are full-gene.
        log2fc = np.log2((cp10k_gene_means(Xa)[keep] + 1.0)
                         / (cp10k_gene_means(Xb)[keep] + 1.0))

        # Gene correlation to per-cell scDRS norm score, computed within the
        # subtype on LOGNORM expression (so the correlation reflects relative
        # expression, not library-size). Pearson r per kept gene.
        Xln = data.get("X_lognorm_csc")
        if Xln is None:
            Xln = X
        Xsub = sp.csr_matrix(Xln[idx])[:, keep]
        scores = np.asarray(obs[score_col].to_numpy(), dtype=float)[idx]
        r = _columnwise_pearson(Xsub, scores)

        # Significance for the quadrant tally: BH-FDR on the DE pvals.
        sig = _bh_fdr(pvals) < 0.05
        # Risk-association cutoff: |r| above a small floor so we don't count
        # near-zero noise correlations.
        r_floor = 0.05
        risk = np.abs(r) >= r_floor

        df = pd.DataFrame({
            "gene": gene_names[keep],
            "log2fc": log2fc,
            "r": r,
            "pval": pvals,
            "sig": sig,
        })

        _render_scatter(df, sub, trait)
        _render_quadrants(df, sig, risk, r_floor)
        n_chip.object = _info(
            f"{sub}: PD={n_pd} vs Ctrl={n_ctrl} cells &middot; "
            f"{keep.size} genes tested &middot; trait {trait.upper()} "
            f"&middot; DE = PD/Ctrl log2FC, y = Pearson r(expr, scDRS) within "
            f"subtype")

    def _render_scatter(df, sub, trait):
        sigm = df["sig"].to_numpy()
        x = df["log2fc"].to_numpy()
        y = df["r"].to_numpy()
        fig = go.Figure()
        # Non-significant points: faint grey.
        fig.add_trace(go.Scattergl(
            x=x[~sigm], y=y[~sigm], mode="markers",
            marker=dict(size=4, color="#cbd5e1", opacity=0.5),
            name="ns", hoverinfo="skip"))
        # Significant DE points: colored by convergence sign (x*y > 0).
        conv = (x * y) > 0
        smask = sigm & conv
        omask = sigm & ~conv
        fig.add_trace(go.Scattergl(
            x=x[smask], y=y[smask], mode="markers",
            marker=dict(size=6, color="#d62728", opacity=0.8,
                        line=dict(width=0)),
            name="convergent (DE-sig)",
            text=df["gene"].to_numpy()[smask],
            hovertemplate="<b>%{text}</b><br>log2FC=%{x:.2f}<br>"
                          "r=%{y:.2f}<extra></extra>"))
        fig.add_trace(go.Scattergl(
            x=x[omask], y=y[omask], mode="markers",
            marker=dict(size=6, color="#1f77b4", opacity=0.7),
            name="divergent (DE-sig)",
            text=df["gene"].to_numpy()[omask],
            hovertemplate="<b>%{text}</b><br>log2FC=%{x:.2f}<br>"
                          "r=%{y:.2f}<extra></extra>"))
        fig.add_hline(y=0, line=dict(color="#94a3b8", width=1))
        fig.add_vline(x=0, line=dict(color="#94a3b8", width=1))
        fig.update_layout(
            title=dict(
                text=f"{sub}: disease DE (PD/Ctrl) vs scDRS {trait.upper()} "
                     f"risk association",
                font=dict(size=13)),
            xaxis_title="disease log2 fold-change (PD / Ctrl)",
            yaxis_title=f"Pearson r (gene expr, scDRS {trait.upper()})",
            font=dict(family=PLOTLY_FONT, size=12),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            margin=dict(l=64, r=20, t=46, b=48),
            legend=dict(orientation="h", yanchor="bottom", y=1.02,
                        xanchor="right", x=1))
        fig.update_xaxes(gridcolor="#eef2f7", zeroline=False)
        fig.update_yaxes(gridcolor="#eef2f7", zeroline=False)
        plot_pane.object = fig

    def _render_quadrants(df, sig, risk, r_floor):
        x = df["log2fc"].to_numpy()
        y = df["r"].to_numpy()
        m = sig & risk
        up_pos = int(np.sum(m & (x > 0) & (y > 0)))
        up_neg = int(np.sum(m & (x > 0) & (y < 0)))
        dn_pos = int(np.sum(m & (x < 0) & (y > 0)))
        dn_neg = int(np.sum(m & (x < 0) & (y < 0)))
        conv = up_pos + dn_neg
        div = up_neg + dn_pos
        quad_pane.object = _quad_table(
            up_pos, up_neg, dn_pos, dn_neg, conv, div, r_floor)

    # ---- view switching ----
    def _render(*_e):
        if view_toggle.value == "Risk by disease status":
            run_btn.visible = False
            _render_violin()
        else:
            run_btn.visible = True
            quad_pane.object = (
                "<span style='color:#94a3b8;font-size:13px;'>"
                "Pick a subtype and click <b>Run DE x risk</b> to compute the "
                "disease DE x risk-association scatter.</span>")
            plot_pane.object = _empty_fig()
            n_chip.object = ""

    def _on_grouping(*_e):
        _populate_subtypes()
        _render()

    grouping_select.param.watch(_on_grouping, "value")
    subtype_select.param.watch(_render, "value")
    trait_select.param.watch(_render, "value")
    view_toggle.param.watch(_render, "value")
    run_btn.on_click(_render_convergence)

    _populate_subtypes()
    _render()

    # ---- layout ----
    header = pn.pane.HTML(
        "<div style=\"font-family:'Inter',-apple-system,sans-serif;\">"
        "<div style='font-size:15px;font-weight:800;color:#1e293b;'>"
        "scDRS &times; disease convergence</div>"
        "<div style='font-size:12px;color:#64748b;margin-top:2px;'>"
        "Does polygenic disease risk concentrate in the cells &amp; genes that "
        "change between control and disease? Kamath-only "
        "(disease_status Ctrl/PD/LBD).</div></div>",
        sizing_mode="stretch_width", margin=(2, 0, 8, 2))

    controls = pn.Column(
        pn.Row(view_toggle, run_btn, sizing_mode="stretch_width",
               styles={"gap": "14px"}, margin=(0, 0, 6, 0)),
        _ctrl_label("Cluster grouping"),
        grouping_select,
        pn.Row(
            pn.Column(_ctrl_label("Trait"), trait_select, width=270),
            pn.Column(_ctrl_label("Subtype"), subtype_select, width=330),
            sizing_mode="stretch_width", styles={"gap": "16px"},
            margin=(4, 0, 6, 0)),
        sizing_mode="stretch_width")

    return pn.Column(
        header, controls, n_chip, plot_pane, quad_pane,
        sizing_mode="stretch_width")


# --------------------------------------------------------------------------
# small numeric + html helpers
# --------------------------------------------------------------------------
def _columnwise_pearson(X_sparse, y):
    """Pearson r between each column of a sparse cells x genes matrix and y.

    Vectorized: r = cov(x, y) / (std(x) std(y)). Undefined correlations
    (zero-variance columns, all-NaN / degenerate y) -> NaN rather than 0/inf.
    """
    Xc = sp.csc_matrix(X_sparse).astype(np.float64)
    n = Xc.shape[0]
    y = np.asarray(y, dtype=np.float64)
    # All-NaN or degenerate y: correlation is undefined for every gene.
    if n < 3 or not np.isfinite(y).any():
        return np.full(Xc.shape[1], np.nan, dtype=np.float64)
    y = y - y.mean()
    y_std = y.std()
    if not np.isfinite(y_std) or y_std == 0:
        return np.full(Xc.shape[1], np.nan, dtype=np.float64)
    sum_x = np.asarray(Xc.sum(axis=0)).ravel()
    mean_x = sum_x / n
    sum_x2 = np.asarray(Xc.multiply(Xc).sum(axis=0)).ravel()
    var_x = sum_x2 / n - mean_x ** 2
    var_x[var_x < 0] = 0.0
    std_x = np.sqrt(var_x)
    # cov(x, y) = E[x*y] - E[x]E[y]; E[y]=0 after centering so = (X^T y)/n.
    xty = np.asarray(Xc.T.dot(y)).ravel() / n
    denom = std_x * y_std
    # Zero-variance columns -> NaN (undefined), not 0.
    r = np.full(Xc.shape[1], np.nan, dtype=np.float64)
    nz = denom > 0
    r[nz] = np.clip(xty[nz] / denom[nz], -1.0, 1.0)
    return r


def _bh_fdr(pvals):
    """Benjamini-Hochberg adjusted p-values."""
    p = np.asarray(pvals, dtype=float)
    n = p.size
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n, dtype=float)
    out[order] = np.clip(ranked, 0, 1)
    return out


def _ctrl_label(label):
    return pn.pane.HTML(
        "<span style='font-size:11px;color:#64748b;font-weight:600;"
        "text-transform:uppercase;letter-spacing:0.06em;'>"
        f"{html.escape(label)}</span>",
        height=20, margin=(0, 0, 4, 0))


def _info(msg):
    return (
        "<div style='font-size:12.5px;color:#334155;background:#f1f5f9;"
        "border-left:3px solid #2563eb;padding:6px 10px;border-radius:4px;'>"
        f"{msg}</div>")


def _warn(msg):
    return (
        "<div style='font-size:12.5px;color:#92400e;background:#fef3c7;"
        "border-left:3px solid #f59e0b;padding:6px 10px;border-radius:4px;'>"
        f"{html.escape(msg)}</div>")


def _empty_fig():
    fig = go.Figure()
    fig.update_layout(
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=10, b=10))
    return fig


def _quad_table(up_pos, up_neg, dn_pos, dn_neg, conv, div, r_floor):
    """2x2 quadrant summary of DE-significant, risk-associated genes."""
    def cell(label, val, accent):
        return (
            f"<td style='padding:10px 14px;border:1px solid #e2e8f0;"
            f"text-align:center;'>"
            f"<div style='font-size:11px;color:#64748b;'>{label}</div>"
            f"<div style='font-size:20px;font-weight:800;color:{accent};'>"
            f"{val}</div></td>")
    return (
        "<div style=\"font-family:'Inter',-apple-system,sans-serif;"
        "margin-top:10px;\">"
        "<div style='font-size:11px;font-weight:800;color:#718096;"
        "text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;'>"
        "Quadrant summary &middot; DE-significant &amp; risk-associated genes "
        f"(FDR&lt;0.05, |r|&ge;{r_floor})</div>"
        "<table style='border-collapse:collapse;'>"
        "<tr>"
        "<td style='padding:6px 10px;font-size:11px;color:#64748b;'></td>"
        "<td style='padding:6px 10px;font-size:11px;color:#64748b;"
        "text-align:center;'>risk + (r&gt;0)</td>"
        "<td style='padding:6px 10px;font-size:11px;color:#64748b;"
        "text-align:center;'>risk - (r&lt;0)</td></tr>"
        "<tr>"
        "<td style='padding:6px 10px;font-size:11px;color:#64748b;'>"
        "up in PD</td>"
        f"{cell('convergent', up_pos, '#d62728')}"
        f"{cell('divergent', up_neg, '#1f77b4')}</tr>"
        "<tr>"
        "<td style='padding:6px 10px;font-size:11px;color:#64748b;'>"
        "down in PD</td>"
        f"{cell('divergent', dn_pos, '#1f77b4')}"
        f"{cell('convergent', dn_neg, '#d62728')}</tr>"
        "</table>"
        "<div style='font-size:12px;color:#334155;margin-top:8px;'>"
        f"<b style='color:#d62728;'>{conv}</b> convergent "
        "(disease change aligned with risk association) &middot; "
        f"<b style='color:#1f77b4;'>{div}</b> divergent.</div>"
        "</div>")
