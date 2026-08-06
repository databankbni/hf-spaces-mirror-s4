"""In-browser startup configuration page (Panel) — the wizard that replaces the
native Tk dialog.

Flow: the CLI infers a draft DatasetConfig, serves this page first, and the user
confirms metadata mapping, QC filtering (default on), PAGA root, and optional
scDRS traits. On "Run" we write the final YAML, run precompute (with the chosen
filtering/root/scdrs), and drop a sentinel ``done`` file the CLI watches for —
then the CLI tears this server down and serves the explorer.

The selection -> DatasetConfig translation lives in :func:`apply_selections`,
kept pure so it is unit-testable without a browser.
"""
from __future__ import annotations

import json
import threading
import traceback
from pathlib import Path

import numpy as np


# ---------------------------------------------------------------------------
# Pure selection -> config (unit-testable; no Panel)
# ---------------------------------------------------------------------------
def apply_selections(cfg, sel: dict):
    """Fold the wizard's collected widget values (``sel``) onto ``cfg`` and
    return it. Mirrors launcher_dialog's apply step, plus filtering / PAGA root
    / scDRS."""
    from .config.schema import FilterParams, PagaRootParams, ScdrsConfig

    cfg.name = (sel.get("name") or cfg.name).strip() or cfg.name
    if sel.get("species"):
        cfg.species = sel["species"]

    kept = set(sel.get("groupings") or [g.display_name for g in cfg.cluster_groupings])
    groupings = [g for g in cfg.cluster_groupings if g.display_name in kept]
    primary = sel.get("primary")
    if primary:
        groupings.sort(key=lambda g: 0 if g.display_name == primary else 1)
    if groupings:
        cfg.cluster_groupings = groupings

    cfg.continuous_columns = list(sel.get("continuous") or [])
    cfg.sample_columns = list(sel.get("samples") or [])
    cfg.donor_columns = list(cfg.sample_columns)

    fp = cfg.filter_params or FilterParams()
    for k, v in (sel.get("filter") or {}).items():
        setattr(fp, k, v)
    cfg.filter_params = fp

    pr = cfg.paga_root or PagaRootParams()
    proot = sel.get("paga_root") or {}
    if proot.get("mode") == "manual" and proot.get("root_cluster"):
        pr.mode = "manual"
        pr.root_cluster = str(proot["root_cluster"])
        pr.root_grouping_key = cfg.cluster_groupings[0].key if cfg.cluster_groupings else None
    else:
        pr.mode = "unsupervised"
    cfg.paga_root = pr

    sc = cfg.scdrs or ScdrsConfig()
    scsel = sel.get("scdrs") or {}
    sc.enabled = bool(scsel.get("enabled"))
    sc.traits = list(scsel.get("traits") or [])
    cfg.scdrs = sc
    return cfg


# ---------------------------------------------------------------------------
# Panel UI — theme matched to the explorer (layout.py / app.py)
# ---------------------------------------------------------------------------
_FONT = ("'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, "
         "'Helvetica Neue', sans-serif")
_ACCENT = "#27ae60"
_HEADER_BG = "#1a1a2e"

_CARD_CSS = """
:host {
    background: #ffffff;
    border: 1.5px solid #e2e8f0;
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 14px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04);
}
"""
_TITLE_HTML = (
    '<div style="font-family:{font}; font-size:11px; font-weight:800; '
    'color:#718096; text-transform:uppercase; letter-spacing:1.2px; '
    'margin:0 0 14px 0; padding-bottom:8px; border-bottom:2px solid #27ae60;">'
    '{num} &nbsp;·&nbsp; {title}</div>'
)


def _card(num, title, *contents):
    """A white rounded card with a green-underlined section title, matching the
    explorer sidebar cards."""
    import panel as pn
    return pn.Column(
        pn.pane.HTML(_TITLE_HTML.format(font=_FONT, num=num, title=title),
                     margin=(0, 0, 0, 0)),
        *contents,
        stylesheets=[_CARD_CSS], sizing_mode="stretch_width", margin=(0, 0, 0, 0))


def _help(text):
    import panel as pn
    return pn.pane.HTML(
        f'<div style="font-family:{_FONT}; font-size:11.5px; color:#718096; '
        f'margin:2px 0 8px 0;">{text}</div>', margin=(0, 0, 0, 0))


def _qc_violin(values, threshold, label, color):
    """Seurat-style VlnPlot of one QC metric, with the cutoff drawn as a dashed
    red line (cells outside the line are dropped)."""
    import plotly.graph_objects as go
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    fig = go.Figure()
    fig.add_trace(go.Violin(
        y=v, name="", fillcolor=color, line_color=color, opacity=0.55,
        points=False, box_visible=True, meanline_visible=True, width=0.85,
        hoverinfo="y"))
    fig.add_hline(y=threshold, line_color="#e74c3c", line_width=2,
                  line_dash="dash")
    fig.update_layout(
        height=230, margin=dict(l=42, r=10, t=30, b=10),
        title=dict(text=label, font=dict(size=12.5, family=_FONT, color="#2d3748")),
        showlegend=False, plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family=_FONT, size=10, color="#4a5568"))
    fig.update_xaxes(showticklabels=False, showgrid=False, zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#edf2f7", zeroline=False)
    return fig


def build_config_page(cfg, adata, h5ad_path: Path, done_file: Path | None = None,
                      out_root: Path | None = None, on_complete=None):
    """Return the Panel layout for the config wizard.

    Completion handoff: if ``on_complete`` is given (single-process launch), it
    is called with the finalized cfg path on the document thread so the caller
    can swap the explorer into the same page. Otherwise a ``done_file`` sentinel
    is written for a separate CLI process to pick up (legacy two-process mode).
    """
    import panel as pn
    from .precompute import _ensure_qc_metrics

    h5ad_path = Path(h5ad_path)
    _ensure_qc_metrics(adata)
    obs = adata.obs
    ncount = np.asarray(obs.get("nCount_RNA", obs.get("n_counts", np.zeros(adata.n_obs))), float)
    nfeat = np.asarray(obs.get("nFeature_RNA", obs.get("n_genes", np.zeros(adata.n_obs))), float)
    pmito = np.asarray(obs.get("percent_mito", obs.get("percent.mt", np.zeros(adata.n_obs))), float)

    # --- 1. dataset ---
    name_w = pn.widgets.TextInput(name="Dataset name", value=cfg.name, width=320)
    species_w = pn.widgets.Select(name="Species", value=cfg.species,
                                  options=["mouse", "human", "rat", "macaque", "other"], width=160)
    dataset_card = _card(
        "1", "Dataset",
        _help(f"<b>{h5ad_path.name}</b> &nbsp;—&nbsp; {adata.n_obs:,} cells "
              f"× {adata.n_vars:,} genes"),
        pn.Row(name_w, species_w))

    # --- 2. metadata mapping ---
    # Show every configured grouping, including ones precompute will create
    # (e.g. 'leiden' on raw input that has no clusters yet) — filtering by
    # existing obs columns would hide them and block the Run button.
    # label → display_name; groupings precompute will create (not yet in obs,
    # e.g. 'leiden' on raw input) are tagged "(computed)".
    def _glabel(g):
        return (g.display_name if g.obs_column in obs.columns
                else f"{g.display_name}  (computed)")
    grp_optmap = {_glabel(g): g.display_name for g in cfg.cluster_groupings}
    grp_vals = list(grp_optmap.values())
    grp_w = pn.widgets.CheckBoxGroup(name="Cluster groupings to expose",
                                     value=list(grp_vals), options=grp_optmap)
    primary_w = pn.widgets.Select(name="Primary clustering (default + PAGA layout)",
                                  options=grp_optmap or {None: None},
                                  value=grp_vals[0] if grp_vals else None, width=320)
    cont_opts = [c for c in (cfg.continuous_columns or []) if c in obs.columns]
    cont_w = pn.widgets.CheckBoxGroup(name="Continuous columns",
                                      value=list(cont_opts), options=cont_opts)
    samp_opts = [c for c in (cfg.sample_columns or []) if c in obs.columns]
    samp_w = pn.widgets.CheckBoxGroup(name="Donor / sample columns",
                                      value=list(samp_opts), options=samp_opts)
    meta_card = _card(
        "2", "Metadata mapping",
        _help("Which <code>obs</code> columns to surface in the explorer "
              "(pre-filled by auto-inference)."),
        pn.Row(pn.Column(grp_w, cont_w), pn.Column(primary_w, samp_w)))

    # --- 3. QC filtering ---
    fp = cfg.filter_params
    filt_on = pn.widgets.Checkbox(name="Enable QC filtering (recommended)", value=fp.enabled)
    min_genes = pn.widgets.IntInput(name="Min genes / cell", value=fp.min_genes_per_cell, start=0, width=150)
    min_counts = pn.widgets.IntInput(name="Min counts / cell", value=fp.min_counts_per_cell, start=0, width=150)
    max_mito = pn.widgets.FloatInput(name="Max % mito", value=fp.max_percent_mito, start=0, end=100, width=150)
    min_cells = pn.widgets.IntInput(name="Min cells / gene", value=fp.min_cells_per_gene, start=0, width=150)
    scrublet_w = pn.widgets.Checkbox(name="Remove doublets (scrublet)", value=fp.scrublet)
    counter = pn.pane.HTML("")

    def _update_counter(*_):
        if filt_on.value:
            keep = ((ncount >= min_counts.value) & (nfeat >= min_genes.value)
                    & (pmito <= max_mito.value))
            n = int(keep.sum())
            counter.object = (
                f'<div style="font-family:{_FONT}; font-size:13px; color:#2d3748; '
                f'margin:6px 0;"><b style="color:{_ACCENT}; font-size:15px;">{n:,}</b> '
                f'of <b>{adata.n_obs:,}</b> cells pass these thresholds '
                f'<span style="color:#718096;">(scrublet removes a few more)</span></div>')
        else:
            counter.object = (
                f'<div style="font-family:{_FONT}; font-size:13px; color:#718096; '
                f'margin:6px 0;"><i>filtering disabled — all cells kept</i></div>')

    def _violins(*_):
        return pn.Row(
            pn.pane.Plotly(_qc_violin(ncount, min_counts.value, "nCount_RNA", "#3498db")),
            pn.pane.Plotly(_qc_violin(nfeat, min_genes.value, "nFeature_RNA", _ACCENT)),
            pn.pane.Plotly(_qc_violin(pmito, max_mito.value, "percent_mito", "#e67e22")),
            sizing_mode="stretch_width")
    violin_row = pn.bind(_violins, min_counts, min_genes, max_mito)
    for w in (min_genes, min_counts, max_mito, filt_on):
        w.param.watch(_update_counter, "value")
    _update_counter()
    filt_card = _card(
        "3", "QC filtering",
        _help("Cells/genes outside the dashed cutoffs are removed before "
              "PCA &amp; clustering. Your raw file is never modified."),
        filt_on, pn.Row(min_genes, min_counts, max_mito, min_cells),
        scrublet_w, counter, violin_row)

    # --- 4. PAGA root ---
    primary_g = next((g for g in cfg.cluster_groupings
                      if g.display_name == (primary_w.value or "")), None)
    root_cats = []
    if primary_g and primary_g.obs_column in obs.columns:
        root_cats = sorted(map(str, obs[primary_g.obs_column].astype("category").cat.categories))
    root_mode = pn.widgets.RadioButtonGroup(
        name="", options=["Unsupervised", "Choose root cluster"], value="Unsupervised")
    root_sel = pn.widgets.Select(name="Root cluster", options=root_cats or [None],
                                 value=root_cats[0] if root_cats else None, width=220, disabled=True)
    root_mode.param.watch(lambda e: setattr(root_sel, "disabled", e.new != "Choose root cluster"), "value")
    paga_card = _card(
        "4", "PAGA embedding root",
        _help("Anchor the UMAP layout. Unsupervised lets the graph settle "
              "freely; pick a root cluster to grow the embedding from it."),
        pn.Row(root_mode, root_sel))

    # --- 5. scDRS ---
    scdrs_on = pn.widgets.Checkbox(name="Compute scDRS for GWAS trait(s)", value=cfg.scdrs.enabled)
    scdrs_spec = pn.widgets.TextAreaInput(
        name="Traits", height=90, sizing_mode="stretch_width",
        placeholder="pd = GCST009325\nscz = /data/scz_sumstats.tsv.gz")
    scdrs_card = _card(
        "5", "scDRS · GWAS trait scoring (optional)",
        _help("One trait per line: <code>trait_id = GCST_accession</code> "
              "(EBI GWAS Catalog) or <code>trait_id = /path/to/sumstats.tsv</code>. "
              "Runs during precompute (minutes/trait); MAGMA reference auto-resolves."),
        scdrs_on, scdrs_spec)

    # --- 6. advanced ---
    programs_w = pn.widgets.Checkbox(
        name="Compute gene programs (slow: minutes per cluster)", value=False)
    advanced_card = _card("6", "Advanced", programs_w)

    # --- run + progress ---
    import queue
    run_btn = pn.widgets.Button(name="Run precompute & launch explorer",
                                button_type="primary", width=320)
    status = pn.pane.Markdown("")
    progress = pn.indicators.Progress(name="Precompute", active=False, value=-1,
                                      visible=False, sizing_mode="stretch_width")
    log_pane = pn.pane.HTML(
        "", visible=False,
        styles={"max-height": "220px", "overflow-y": "auto", "background": "#0d1117",
                "color": "#c9d1d9", "font-family": "monospace", "font-size": "11px",
                "padding": "8px", "border-radius": "6px", "white-space": "pre-wrap"})
    _log_q: "queue.Queue[str]" = queue.Queue()
    _state = {"phase": "config"}
    _poll = {}

    def _collect() -> dict:
        return {
            "name": name_w.value, "species": species_w.value,
            "groupings": grp_w.value, "primary": primary_w.value,
            "continuous": cont_w.value, "samples": samp_w.value,
            "filter": {
                "enabled": filt_on.value,
                "min_genes_per_cell": int(min_genes.value),
                "min_counts_per_cell": int(min_counts.value),
                "max_percent_mito": float(max_mito.value),
                "min_cells_per_gene": int(min_cells.value),
                "scrublet": bool(scrublet_w.value),
            },
            "paga_root": {"mode": "manual" if root_mode.value == "Choose root cluster"
                          else "unsupervised", "root_cluster": root_sel.value},
            "scdrs": {"enabled": scdrs_on.value, "traits": _parse_traits(scdrs_spec.value)},
        }

    class _QWriter:
        """Tee stdout into both the real terminal and the in-page log queue."""
        def __init__(self, q, real):
            self._q, self._real = q, real

        def write(self, s):
            self._real.write(s)
            if s.strip():
                self._q.put(s)

        def flush(self):
            self._real.flush()

    def _worker(sel):
        import contextlib
        import sys
        from .config.loader import dump_config
        from .precompute import precompute_dataset
        try:
            final = apply_selections(cfg, sel)
            cfg_path = Path.home() / ".exploreseq" / "configs" / f"{final.name}.yaml"
            cfg_path.parent.mkdir(parents=True, exist_ok=True)
            dump_config(final, cfg_path)
            with contextlib.redirect_stdout(_QWriter(_log_q, sys.stdout)):
                precompute_dataset(h5ad_path, cfg=final, out_root=out_root,
                                   filter_params=final.filter_params,
                                   paga_root=final.paga_root,
                                   skip_programs=not programs_w.value,
                                   skip_scdrs=not final.scdrs.enabled)
            _state["cfg_path"] = str(cfg_path)
            _state["phase"] = "done"
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            _state["error"] = str(e)
            _state["phase"] = "error"

    def _stop_poll():
        cb = _poll.pop("cb", None)
        if cb is not None:
            cb.stop()

    def _tick():
        # Runs on the document thread: drain logs, react to worker phase.
        chunks = []
        while not _log_q.empty():
            try:
                chunks.append(_log_q.get_nowait())
            except queue.Empty:
                break
        if chunks:
            import html
            log_pane.object += html.escape("".join(chunks))
        if _state["phase"] == "done":
            _stop_poll()
            progress.active = False
            progress.value = 100
            cfg_path = Path(_state["cfg_path"])
            if on_complete is not None:
                status.object = "✅ Loading explorer…"
                on_complete(cfg_path)
            else:
                if done_file is not None:
                    done_file.write_text(json.dumps(
                        {"cfg_path": str(cfg_path), "status": "ok"}))
                status.object = "✅ Done — launching explorer…"
        elif _state["phase"] == "error":
            _stop_poll()
            progress.active = False
            status.object = f"❌ Precompute failed: {_state.get('error')}"
            run_btn.disabled = False

    def _on_run(event):
        if not grp_w.value:
            status.object = "⚠️ Select at least one cluster grouping."
            return
        run_btn.disabled = True
        progress.visible = True
        progress.active = True
        log_pane.visible = True
        status.object = "⏳ Running precompute…"
        _state["phase"] = "running"
        threading.Thread(target=_worker, args=(_collect(),), daemon=True).start()
        _poll["cb"] = pn.state.add_periodic_callback(_tick, period=500)

    run_btn.on_click(_on_run)

    run_btn.width = 360
    run_card = _card(
        "→", "Run",
        _help("Precompute runs once with the choices above (progress below), "
              "then this page becomes the explorer."),
        run_btn, progress, status, log_pane)

    form = pn.Column(
        dataset_card, meta_card, filt_card, paga_card, scdrs_card,
        advanced_card, run_card,
        sizing_mode="stretch_width", max_width=900, margin=(16, 24))

    def _step(num, label):
        return (
            f'<div style="display:flex;align-items:center;gap:11px;margin:10px 0;">'
            f'<span style="display:inline-flex;align-items:center;justify-content:center;'
            f'min-width:24px;height:24px;border-radius:50%;background:#eafaf1;'
            f'color:{_ACCENT};font-size:11px;font-weight:800;'
            f'border:1.5px solid {_ACCENT};">{num}</span>'
            f'<span style="font-size:12.5px;color:#2d3748;font-weight:600;">{label}</span>'
            f'</div>')

    _lbl = ('font-size:10px;font-weight:800;color:#94a3b8;text-transform:uppercase;'
            'letter-spacing:1.3px;margin-bottom:9px;')
    _div = '<div style="height:1px;background:#e2e8f0;margin:18px 0;"></div>'
    sidebar_md = pn.pane.HTML(
        f'<div style="font-family:{_FONT};">'
        f'<div style="{_lbl}">Dataset</div>'
        f'<div style="font-size:15px;font-weight:700;color:#1a1a2e;'
        f'word-break:break-word;margin-bottom:5px;">{cfg.name}</div>'
        f'<div style="font-size:12px;color:#4a5568;margin-bottom:9px;">'
        f'{adata.n_obs:,} cells &times; {adata.n_vars:,} genes</div>'
        f'<span style="display:inline-block;background:#eef2f7;color:#475569;'
        f'font-size:11px;font-weight:600;padding:3px 11px;border-radius:11px;'
        f'text-transform:capitalize;">{cfg.species}</span>'
        f'{_div}'
        f'<div style="{_lbl}">Steps</div>'
        + _step("1", "Dataset") + _step("2", "Metadata mapping")
        + _step("3", "QC filtering") + _step("4", "PAGA root")
        + _step("5", "scDRS (optional)") + _step("6", "Advanced")
        + f'{_div}'
        f'<div style="font-size:11.5px;color:#718096;line-height:1.6;">'
        f'Defaults are pre-filled — review and click '
        f'<b style="color:{_ACCENT};">Run precompute</b> at the bottom.</div>'
        f'</div>',
        margin=(8, 12), sizing_mode="stretch_width")

    return pn.template.FastListTemplate(
        title=f"exploreSeq · configure {cfg.name}",
        sidebar=[sidebar_md], main=[form],
        accent_base_color=_ACCENT, header_background=_HEADER_BG,
        sidebar_width=258, theme_toggle=False)


def _parse_traits(text: str) -> list:
    """Parse the scDRS textarea into ScdrsTrait objects.
    Lines: ``trait_id = GCST...`` (catalog accession) or ``trait_id = /path``."""
    from .config.schema import ScdrsTrait
    traits = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or "=" not in line:
            continue
        tid, rhs = (s.strip() for s in line.split("=", 1))
        if not tid or not rhs:
            continue
        if rhs.upper().startswith("GCST"):
            traits.append(ScdrsTrait(trait_id=tid, display_name=tid,
                                     source="gwas_catalog", gwas_catalog_accession=rhs))
        else:
            traits.append(ScdrsTrait(trait_id=tid, display_name=tid,
                                     source="gwas_file", gwas_path=rhs))
    return traits
