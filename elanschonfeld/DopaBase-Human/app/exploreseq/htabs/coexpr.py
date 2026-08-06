"""Non-spatial co-expression tab (replaces the dead spatial-companions tab).

A seed gene drives three linked panels, all over the per-cell snRNA matrix (no
MERFISH, no spatial statistics):

  (A) Genome-wide co-expression rank. The seed's per-cell Pearson r against
      every gene in the co-expression candidate pool (log1p counts), shown as a
      lollipop of the strongest partners plus a sortable Tabulator of
      (gene, r, mean expr, % expressing). Clicking a row autofills the partner
      gene for panel B.
  (B) Two-gene co-expression scatter: seed expression (x) vs the partner gene
      (y), one point per cell, colored by the active grouping (default HMoE).
  (C) Co-expression module heatmap: pairwise per-cell Pearson r among the seed
      and its top ~25 positive partners (the local co-expression module).

Build contract matches v3_tabs.py: ``build_coexpr_tab(data, widgets, callbacks)``
-> ``pn.Column``. ``cfg`` is accepted optionally so the grouping menu follows
cfg.cluster_groupings (default HMoE) when wired up; otherwise grouping options
are discovered from the obs columns that are present.

Reuses v3_tabs._coexpr_precompute (candidate gene pool + cached mean/std) and
_snrna_corr_map (seed -> genome-wide per-cell Pearson r), plus the
data["palette_by_col"] per-grouping palettes built by data.py.
"""
from __future__ import annotations

import html

import numpy as np
import pandas as pd
import panel as pn
import plotly.graph_objects as go

from ..v3_tabs import (_coexpr_precompute, _snrna_corr_map, ATLAS_PLOT_HEIGHT)
from ..heatmap import percentile_color_limits

_PLOTLY_FONT = "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"

# Default seed for this atlas; falls back to the first pooled gene if absent.
_DEFAULT_SEED = "TH"

# Grouping menu fallback (obs column -> display label), in menu order. Only
# columns actually present in data["obs"] are surfaced. Used when no cfg is
# supplied; HMoE is preferred as the default selection.
_CANDIDATE_GROUPINGS = [
    ("hmoe_subtype", "HMoE subtype"),
    ("orig_subtype", "Ground truth (orig)"),
    ("consensus_subtype", "Integrated subtype"),
    ("family", "Family"),
    ("kamath_subtype", "Kamath subtype"),
    ("siletti_subtype", "Siletti subtype"),
]

# Cell-scope menu: label -> (obs_column, value) filter. "All" keeps every cell.
# Per-family scopes only added when the family column carries that level.
_SCOPE_STUDY = [
    ("Kamath only", ("study", "Kamath")),
    ("Siletti only", ("study", "Siletti")),
]


def _ctrl_label(text: str) -> pn.pane.HTML:
    return pn.pane.HTML(
        f'<div style="font-size:10px;font-weight:700;color:#718096;'
        f'text-transform:uppercase;letter-spacing:1px;margin:0 0 3px 2px;">'
        f'{text}</div>', margin=(0, 0, 0, 0))


def _grouping_options(data, cfg):
    """{display_label: obs_column} for every available grouping, HMoE first.

    Prefers cfg.cluster_groupings (display_name -> obs_column); then unions in
    the known atlas columns. The returned dict's first key is the default."""
    obs = data["obs"]
    opts: dict[str, str] = {}
    hmoe_label = None
    if cfg is not None and getattr(cfg, "cluster_groupings", None):
        for g in cfg.cluster_groupings:
            if g.obs_column in obs.columns:
                opts[g.display_name] = g.obs_column
                if g.obs_column == "hmoe_subtype" and hmoe_label is None:
                    hmoe_label = g.display_name
    for col, label in _CANDIDATE_GROUPINGS:
        if col in obs.columns and col not in opts.values():
            opts[label] = col
            if col == "hmoe_subtype" and hmoe_label is None:
                hmoe_label = label
    # Reorder so the HMoE grouping is the first (default) option.
    if hmoe_label is not None and hmoe_label in opts:
        opts = {hmoe_label: opts[hmoe_label],
                **{k: v for k, v in opts.items() if k != hmoe_label}}
    return opts


def _scope_options(data):
    """{label: mask_or_None}. 'All' -> None; study + per-family scopes when
    those obs columns / levels are present."""
    obs = data["obs"]
    opts: dict[str, object] = {"All": None}
    if "study" in obs.columns:
        sv = np.asarray(obs["study"].values, dtype=str)
        for label, (col, val) in _SCOPE_STUDY:
            if (sv == val).any():
                opts[label] = (sv == val)
    if "family" in obs.columns:
        fv = np.asarray(obs["family"].values, dtype=str)
        for fam in [f for f in ("Sox6", "Calb1", "Gad2") if (fv == f).any()]:
            opts[f"Family: {fam}"] = (fv == fam)
    return opts


def _grouping_palette(data, obs_column):
    """Per-label hex palette for a grouping column (matches the UMAP colors via
    data['palette_by_col']); empty dict falls back to Plotly defaults."""
    pbc = data.get("palette_by_col") or {}
    return dict(pbc.get(obs_column, {}))


def _expr_vector(data, gene, source, get_alra_expression):
    """Per-cell expression for `gene`. source='Raw' -> integer counts;
    'Normalized' -> canonical depth-normalized lognorm (log1p(raw/cell_totals*1e4));
    'ALRA' -> dropout-imputed via the loader getter (falls back to Normalized if no
    ALRA getter / gene unavailable). Returns float64 array or None."""
    idx = data["gene_names_lower"].get(str(gene).lower())
    if idx is None:
        return None
    if source == "ALRA" and get_alra_expression is not None:
        v = get_alra_expression(gene)
        if v is not None:
            return np.asarray(v, dtype=np.float64)
    col = data["X_csc"][:, idx]
    arr = np.asarray(col.todense()).ravel() if hasattr(col, "todense") \
        else np.asarray(col).ravel()
    arr = arr.astype(np.float64)
    if source == "Raw":
        return arr                                          # true raw counts
    return np.log1p(arr / data["cell_totals"] * 1e4)        # Normalized (and ALRA fallback)


def _scoped_corr_map(data, seed, mask):
    """{gene_lower: Pearson r vs seed} over the co-expression candidate pool,
    computed on the cells selected by `mask` (boolean array over all cells).

    mask=None -> the full-cohort map (canonical _snrna_corr_map). Otherwise the
    cached log1p submatrix Xc and the seed vector are subset to the masked rows
    and mu/sd are recomputed on that subset so every panel honors the scope."""
    if mask is None:
        return _snrna_corr_map(data, seed)
    c = _coexpr_precompute(data)
    idx = c["lower_idx"].get(str(seed).lower())
    if idx is None:
        return {}
    m = np.asarray(mask, dtype=bool)
    nm = int(m.sum())
    if nm < 3:
        return {}
    s = np.log1p(np.asarray(c["X"][:, idx].todense()).ravel().astype(np.float64))
    s = s[m]
    s_mu, s_sd = s.mean(), s.std()
    if s_sd < 1e-9:
        return {}
    Xc = c["Xc"][m, :]                            # masked cells x cand genes
    mu = np.asarray(Xc.mean(0)).ravel()
    ex2 = np.asarray(Xc.multiply(Xc).mean(0)).ravel()
    sd = np.sqrt(np.maximum(ex2 - mu**2, 1e-12))
    dots = (Xc.T @ s) / nm
    corr = (dots - mu * s_mu) / (sd * s_sd + 1e-12)
    return {c["cand_names"][j].lower(): float(corr[j])
            for j in range(len(corr))}


#: {(source, scope-mask): {gene: (mean_expr, pct_expr)}} for the partner pool.
#: Bounded by (3 expression sources x the handful of scopes) entries.
_PARTNER_STATS: dict = {}


def _partner_stats(data, source, mask, get_alra_expression):
    """Per-partner (mean_expr, pct_expr) over the scoped cells, memoized.

    These two summaries depend ONLY on the expression source and the scope
    mask; the seed enters `_rank_table` exclusively through `r`. Yet they were
    recomputed for all ~6000 partners on every call, which meant a dense column
    slice per partner per seed change. Splitting them out is what makes the
    Co-expression view cheap on every call after the first for a given scope.

    Keyed on the mask BYTES, never on a scope label: `_scope_options` hands back
    arrays, and keying on the label would serve all-cell statistics to a
    family-scoped view.
    """
    key = (id(data), str(source),
           mask.tobytes() if mask is not None else None)
    hit = _PARTNER_STATS.get(key)
    if hit is not None:
        return hit
    stats = {}
    for name in _coexpr_precompute(data)["cand_names"]:
        v = _expr_vector(data, name, source, get_alra_expression)
        if v is None:
            continue
        if mask is not None:
            v = v[mask]
        stats[name] = (round(float(v.mean()), 3),
                       round(float((v > 0).mean()) * 100.0, 1))
    _PARTNER_STATS[key] = stats
    return stats


def _rank_table(data, seed, source, get_alra_expression, mask=None):
    """Genome-wide co-expression rank for `seed`: DataFrame(gene, r, mean_expr,
    pct_expr) sorted by descending r over the co-expression candidate pool.

    r is the per-cell Pearson on log1p raw counts (via _scoped_corr_map, the
    canonical co-expression metric, restricted to the scoped cells when `mask`
    is given); mean_expr / pct_expr summarise each partner in the CHOSEN
    expression source over the same scoped cells so the table matches panel B/C."""
    c = _coexpr_precompute(data)
    cmap = _scoped_corr_map(data, seed, mask)     # {gene_lower: r}
    if not cmap:
        return pd.DataFrame(columns=["gene", "r", "mean_expr", "pct_expr"])
    seed_l = str(seed).lower()
    stats = _partner_stats(data, source, mask, get_alra_expression)
    rows = []
    for name in c["cand_names"]:
        nl = name.lower()
        if nl == seed_l or nl not in cmap:
            continue
        stat = stats.get(name)
        if stat is None:
            continue
        rows.append({"gene": name, "r": round(float(cmap[nl]), 3),
                     "mean_expr": stat[0], "pct_expr": stat[1]})
    df = pd.DataFrame(rows)
    if len(df):
        df = df.sort_values("r", ascending=False).reset_index(drop=True)
    return df


def _empty_fig(msg):
    fig = go.Figure()
    fig.add_annotation(text=msg, x=0.5, y=0.5, xref="paper", yref="paper",
                       showarrow=False, font=dict(color="#94a3b8"))
    fig.update_layout(template="plotly_white", height=ATLAS_PLOT_HEIGHT,
                      margin=dict(l=10, r=10, t=30, b=10),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def _lollipop_figure(seed, df, topn=20):
    """Top-`topn` partners by |r| as a horizontal lollipop (warm = travels with,
    cool = travels against). customdata carries the gene name for click-to-pick."""
    if df is None or not len(df):
        return _empty_fig(f"No co-expression partners for {seed}")
    top = df.reindex(df["r"].abs().sort_values(ascending=False).index).head(topn)
    top = top.iloc[::-1]                          # largest at the top
    colors = ["#d6604d" if r >= 0 else "#4393c3" for r in top["r"]]
    fig = go.Figure()
    for g, r, col in zip(top["gene"], top["r"], colors):
        fig.add_trace(go.Scatter(
            x=[0, r], y=[g, g], mode="lines",
            line=dict(color=col, width=2.5), hoverinfo="skip",
            showlegend=False))
    fig.add_trace(go.Scatter(
        x=top["r"], y=top["gene"], mode="markers",
        marker=dict(size=10, color=colors, line=dict(width=1, color="white")),
        customdata=list(top["gene"]),
        hovertemplate="<b>%{customdata}</b><br>r=%{x:+.3f}<extra></extra>",
        showlegend=False))
    fig.add_vline(x=0, line=dict(color="rgba(0,0,0,0.3)", width=1, dash="dot"))
    fig.update_layout(
        template="plotly_white", height=ATLAS_PLOT_HEIGHT,
        margin=dict(l=10, r=14, t=44, b=40), font=dict(family=_PLOTLY_FONT),
        title=dict(text=f"<b>{html.escape(str(seed))}</b> co-expression rank "
                        "<span style='font-size:10px;color:#777'>per-cell "
                        "Pearson r</span>", x=0.02, font=dict(size=13)),
        xaxis=dict(title="Pearson r", zeroline=False),
        yaxis=dict(automargin=True, tickfont=dict(size=10)),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def _module_heatmap(data, seed, df, source, get_alra_expression, topn=25,
                    mask=None):
    """Pairwise per-cell Pearson r among the seed and its top-`topn` positive
    partners (the local co-expression module). Hierarchically grouped by the
    correlation order from the rank table (already r-sorted). When `mask` is
    given the pairwise r is computed over the scoped cells only."""
    if df is None or not len(df):
        return _empty_fig(f"No co-expression module for {seed}")
    partners = df[df["r"] > 0]["gene"].head(topn).tolist()
    genes = [seed] + partners
    cols = []
    keep = []
    for g in genes:
        v = _expr_vector(data, g, source, get_alra_expression)
        if v is None:
            continue
        if mask is not None:
            v = v[mask]
        if v.std() < 1e-9:
            continue
        cols.append(v)
        keep.append(g)
    if len(keep) < 2:
        return _empty_fig(f"Not enough module genes for {seed}")
    M = np.vstack(cols)                            # genes x cells
    R = np.corrcoef(M)                             # genes x genes Pearson
    zmin, zmax = percentile_color_limits(R, diverging=True)
    fig = go.Figure(go.Heatmap(
        z=R, x=keep, y=keep, zmin=zmin, zmax=zmax, colorscale="RdBu_r",
        reversescale=False, colorbar=dict(title="r", thickness=12),
        hovertemplate="%{y} · %{x}<br>r=%{z:.2f}<extra></extra>"))
    fig.update_layout(
        template="plotly_white", height=max(ATLAS_PLOT_HEIGHT, 18 * len(keep) + 120),
        margin=dict(l=90, r=14, t=44, b=90), font=dict(family=_PLOTLY_FONT),
        title=dict(text=f"<b>{html.escape(str(seed))}</b> co-expression module "
                        "<span style='font-size:10px;color:#777'>pairwise "
                        "per-cell r</span>", x=0.02, font=dict(size=13)),
        xaxis=dict(tickangle=-55, tickfont=dict(size=9)),
        yaxis=dict(autorange="reversed", tickfont=dict(size=9)),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    return fig


def build_coexpr_tab(data, widgets=None, callbacks=None, cfg=None,
                     get_alra_expression=None):
    """Non-spatial co-expression explorer. Matches the v3_tabs tab contract:
    returns a pn.Column. ``get_alra_expression`` is the loader getter (used for
    the ALRA source); when not supplied the tab tries data['get_alra_expression']
    and otherwise the ALRA source silently falls back to Raw."""
    if get_alra_expression is None:
        get_alra_expression = data.get("get_alra_expression")

    pool_names = list(_coexpr_precompute(data)["cand_names"])
    gene_set = {g.lower() for g in data["gene_names"]}
    default_seed = (_DEFAULT_SEED if _DEFAULT_SEED.lower() in gene_set
                    else (pool_names[0] if pool_names else ""))

    group_opts = _grouping_options(data, cfg)        # HMoE-first
    scope_opts = _scope_options(data)

    seed_input = pn.widgets.AutocompleteInput(
        name="", options=sorted(data["gene_names"]), value=default_seed,
        case_sensitive=False, min_characters=1, search_strategy="includes",
        width=220)
    source_sel = pn.widgets.RadioButtonGroup(
        name="", options={"Raw": "Raw", "Normalized": "Normalized", "ALRA (Imputed)": "ALRA"},
        value="Normalized", button_type="default", button_style="outline",
        sizing_mode="stretch_width")
    partner_input = pn.widgets.AutocompleteInput(
        name="", options=sorted(data["gene_names"]), value="",
        case_sensitive=False, min_characters=1, search_strategy="includes",
        width=200)
    grouping_sel = pn.widgets.Select(
        name="", options=list(group_opts.keys()),
        value=next(iter(group_opts)) if group_opts else None, width=220)
    scope_sel = pn.widgets.Select(
        name="", options=list(scope_opts.keys()), value="All", width=180)

    lolli_pane = pn.pane.Plotly(height=ATLAS_PLOT_HEIGHT,
                                config={"displayModeBar": False},
                                sizing_mode="stretch_width")
    scatter_pane = pn.pane.Plotly(height=ATLAS_PLOT_HEIGHT,
                                  config={"displayModeBar": False},
                                  sizing_mode="stretch_width")
    heatmap_pane = pn.pane.Plotly(height=ATLAS_PLOT_HEIGHT,
                                  config={"displayModeBar": False},
                                  sizing_mode="stretch_width")
    rank_table = pn.widgets.Tabulator(
        pd.DataFrame(columns=["gene", "r", "mean_expr", "pct_expr"]),
        pagination="local", page_size=14, height=440, show_index=False,
        theme="simple", sizing_mode="stretch_width",
        titles={"gene": "Gene", "r": "Pearson r", "mean_expr": "Mean expr",
                "pct_expr": "% expr"},
        widths={"gene": 130, "r": 100, "mean_expr": 110, "pct_expr": 90},
        configuration={"columnDefaults": {"resizable": True}})
    status = pn.pane.HTML(
        "<div style='font-size:12px;color:#475569;'>Seed</div>",
        margin=(0, 0, 0, 4))

    # Cache the latest rank DataFrame so the row-click handler can read it.
    _state = {"df": pd.DataFrame()}

    def _scope_mask():
        m = scope_opts.get(scope_sel.value)
        return m

    def _group_vals():
        col = group_opts.get(grouping_sel.value)
        if not col or col not in data["obs"].columns:
            return None, {}
        vals = np.asarray(data["obs"][col].values, dtype=str)
        return vals, _grouping_palette(data, col)

    def _render_rank(*_e):
        seed = (seed_input.value or default_seed).strip()
        mask = _scope_mask()
        df = _rank_table(data, seed, source_sel.value, get_alra_expression,
                         mask=mask)
        _state["df"] = df
        lolli_pane.object = _lollipop_figure(seed, df)
        rank_table.value = df
        # Default the partner to the top positive partner when none chosen.
        if not (partner_input.value or "").strip() and len(df):
            pos = df[df["r"] > 0]
            if len(pos):
                partner_input.value = str(pos.iloc[0]["gene"])
        status.object = (
            "<div style='font-size:12px;color:#475569;'>"
            f"Seed <b style='color:#0f172a'>{html.escape(seed)}</b> · "
            f"{source_sel.value} · {len(df)} partners</div>")
        _render_scatter()
        _render_heatmap()

    def _render_scatter(*_e):
        seed = (seed_input.value or default_seed).strip()
        partner = (partner_input.value or "").strip()
        gv, pal = _group_vals()
        mask = _scope_mask()
        if gv is not None and mask is not None:
            gv = gv[mask]
        # Build scatter on the scoped cells only.
        x = _expr_vector(data, seed, source_sel.value, get_alra_expression)
        y = _expr_vector(data, partner, source_sel.value, get_alra_expression) \
            if partner else None
        if x is not None and mask is not None:
            x = x[mask]
        if y is not None and mask is not None:
            y = y[mask]
        scatter_pane.object = _scatter_scoped(seed, partner, x, y, gv, pal,
                                              source_sel.value)

    def _render_heatmap(*_e):
        seed = (seed_input.value or default_seed).strip()
        heatmap_pane.object = _module_heatmap(
            data, seed, _state["df"], source_sel.value, get_alra_expression,
            mask=_scope_mask())

    def _scatter_scoped(seed, partner, x, y, gv, pal, source):
        if not partner:
            return _empty_fig("Click a ranked gene to choose a partner")
        if x is None or y is None:
            return _empty_fig(f"No expression for {seed} / {partner}")
        if gv is None:
            gv = np.full(x.shape[0], "all", dtype=object)
        if x.std() > 1e-9 and y.std() > 1e-9:
            rtxt = f" · r={float(np.corrcoef(x, y)[0, 1]):+.2f}"
        else:
            rtxt = ""
        gvs = np.asarray(gv, dtype=str)
        fig = go.Figure()
        labels = [lab for lab in pal if (gvs == lab).any()] if pal else []
        for lab in sorted(set(gvs.tolist())):
            if lab not in labels:
                labels.append(lab)
        for lab in labels:
            m = gvs == lab
            if not m.any():
                continue
            fig.add_trace(go.Scattergl(
                x=x[m], y=y[m], mode="markers", name=str(lab),
                marker=dict(size=4, opacity=0.55,
                            color=pal.get(lab) if pal else None,
                            line=dict(width=0)),
                hovertemplate=f"{html.escape(str(lab))}<br>"
                              f"{html.escape(str(seed))}=%{{x:.2f}}<br>"
                              f"{html.escape(str(partner))}=%{{y:.2f}}"
                              "<extra></extra>"))
        fig.update_layout(
            template="plotly_white", height=ATLAS_PLOT_HEIGHT,
            margin=dict(l=56, r=14, t=44, b=48), font=dict(family=_PLOTLY_FONT),
            title=dict(text=f"<b>{html.escape(str(seed))}</b> vs "
                            f"<b>{html.escape(str(partner))}</b>{rtxt} "
                            f"<span style='font-size:10px;color:#777'>{source}"
                            "</span>", x=0.02, font=dict(size=13)),
            xaxis=dict(title=f"{seed} expression"),
            yaxis=dict(title=f"{partner} expression"),
            legend=dict(font=dict(size=9), itemsizing="constant"),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        return fig

    def _on_row_click(event):
        df = _state["df"]
        if df is None or not len(df):
            return
        try:
            g = str(df.iloc[event.row]["gene"])
        except Exception:
            return
        if g and g != (partner_input.value or ""):
            partner_input.value = g       # triggers _render_scatter via watch

    seed_input.param.watch(_render_rank, "value")
    source_sel.param.watch(_render_rank, "value")
    partner_input.param.watch(_render_scatter, "value")
    grouping_sel.param.watch(_render_scatter, "value")
    # Scope changes recompute the rank table + heatmap on the scoped cells
    # (which in turn re-renders the scatter), so all three panels stay in sync.
    scope_sel.param.watch(_render_rank, "value")
    rank_table.on_click(_on_row_click)

    _render_rank()

    _div = lambda: pn.pane.HTML(
        "<div style='border-top:1px solid #eef0f3;margin:5px 0'></div>",
        sizing_mode="stretch_width")
    controls = pn.Row(
        pn.Column(_ctrl_label("Seed gene"), seed_input, width=230),
        pn.Column(_ctrl_label("Expression"), source_sel, width=300),
        pn.Column(_ctrl_label("Partner gene"), partner_input, width=210),
        pn.Column(_ctrl_label("Grouping"), grouping_sel, width=230),
        pn.Column(_ctrl_label("Cell scope"), scope_sel, width=190),
        sizing_mode="stretch_width",
        styles={"align-items": "flex-start", "gap": "16px",
                "flex-wrap": "wrap"})

    rank_col = pn.Column(
        pn.pane.HTML("<div style='font-size:13px;font-weight:700;color:#0f172a;'>"
                     "Genome-wide co-expression rank</div>", margin=(0, 0, 2, 4)),
        lolli_pane, rank_table,
        sizing_mode="stretch_width", styles={"flex": "1 1 0", "min-width": "0"})
    scatter_col = pn.Column(
        pn.pane.HTML("<div style='font-size:13px;font-weight:700;color:#0f172a;'>"
                     "Two-gene co-expression</div>", margin=(0, 0, 2, 4)),
        scatter_pane,
        sizing_mode="stretch_width", styles={"flex": "1 1 0", "min-width": "0"})
    top_row = pn.Row(rank_col, scatter_col,
                     sizing_mode="stretch_width", styles={"gap": "8px"})
    heatmap_block = pn.Column(
        pn.pane.HTML("<div style='font-size:13px;font-weight:700;color:#0f172a;'>"
                     "Co-expression module</div>", margin=(0, 0, 2, 4)),
        heatmap_pane, sizing_mode="stretch_width")

    return pn.Column(
        controls, status, _div(), top_row, _div(), heatmap_block,
        sizing_mode="stretch_width", styles={"gap": "4px"})
