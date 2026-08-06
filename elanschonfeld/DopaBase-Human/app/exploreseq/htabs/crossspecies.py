"""Recorded mouse-to-human subtype correspondence.

The tab consumes direct donor-pseudobulk correspondence estimates for each
human label system. It does not run SAMap, infer one label system from another,
or silently fall back to a different method.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn
import plotly.graph_objects as go

from ..heatmap import percentile_color_limits


_FONT = "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif"
SCORES_CSV = "crossspecies_correspondence_scores.csv"
LINKS_CSV = "crossspecies_correspondence_links.csv"
METHOD_ID = "ortholog_pseudobulk_profile_v1"


def _ctrl_label(text: str) -> pn.pane.HTML:
    return pn.pane.HTML(
        '<div style="font-size:10px;font-weight:700;color:#718096;'
        'text-transform:uppercase;letter-spacing:1px;margin:0 0 3px 2px;">'
        f"{text}</div>",
        margin=0,
    )


def _csv_dir(data, cfg) -> Path | None:
    if cfg is not None and getattr(cfg, "h5ad_path", None):
        return Path(cfg.h5ad_path).parent
    path = data.get("h5ad_path") if isinstance(data, dict) else None
    return Path(path).parent if path else None


def _load_scores(csv_dir: Path) -> pd.DataFrame | None:
    path = csv_dir / SCORES_CSV
    if not path.exists():
        return None
    frame = pd.read_csv(path)
    required = {
        "method_id",
        "human_grouping",
        "mouse_subtype",
        "human_subtype",
        "score",
        "ci_low",
        "ci_high",
        "n_mouse_donors",
        "n_human_donors",
        "n_genes",
    }
    if not required.issubset(frame.columns):
        return None
    return frame[frame["method_id"].eq(METHOD_ID)].copy()


def _load_links(csv_dir: Path) -> pd.DataFrame | None:
    path = csv_dir / LINKS_CSV
    if not path.exists():
        return None
    frame = pd.read_csv(path)
    return frame[frame.get("method_id", "").eq(METHOD_ID)].copy()


def _grouping_options(scores: pd.DataFrame) -> list[str]:
    preferred = [
        "HMoE subtype",
        "Ground-truth subtype",
        "Kamath subtype",
        "Siletti subtype",
        "Family",
    ]
    available = scores["human_grouping"].dropna().astype(str).unique().tolist()
    return [name for name in preferred if name in available] + [
        name for name in available if name not in preferred
    ]


def _matrix(
    scores: pd.DataFrame,
    grouping: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    block = scores[scores["human_grouping"].eq(grouping)].copy()
    kwargs = {
        "index": "mouse_subtype",
        "columns": "human_subtype",
        "aggfunc": "first",
        "sort": True,
    }
    score = block.pivot_table(values="score", **kwargs)
    low = block.pivot_table(values="ci_low", **kwargs).reindex_like(score)
    high = block.pivot_table(values="ci_high", **kwargs).reindex_like(score)
    return score, low, high


def _ordered(
    score: pd.DataFrame,
    low: pd.DataFrame,
    high: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    values = score.to_numpy(dtype=float)
    row_order = np.argsort(-np.nanmax(values, axis=1))
    col_order = np.argsort(-np.nanmax(values, axis=0))
    rows = score.index[row_order]
    columns = score.columns[col_order]
    return (
        score.loc[rows, columns],
        low.loc[rows, columns],
        high.loc[rows, columns],
    )


def _heatmap_figure(
    score: pd.DataFrame,
    low: pd.DataFrame,
    high: pd.DataFrame,
    human_label: str,
) -> go.Figure:
    score, low, high = _ordered(score, low, high)
    zmin, zmax = percentile_color_limits(score.to_numpy(dtype=float))
    custom = np.stack(
        [low.to_numpy(dtype=float), high.to_numpy(dtype=float)],
        axis=-1,
    )
    figure = go.Figure(
        go.Heatmap(
            z=score.to_numpy(dtype=float),
            x=score.columns.tolist(),
            y=score.index.tolist(),
            customdata=custom,
            colorscale="RdBu",
            reversescale=True,
            zmin=zmin,
            zmax=zmax,
            zmid=0,
            colorbar={
                "title": {"text": "profile r", "side": "right"},
                "thickness": 12,
                "len": 0.85,
            },
            hovertemplate=(
                "<b>Mouse:</b> %{y}<br><b>Human:</b> %{x}"
                "<br><b>Profile r:</b> %{z:.3f}"
                "<br><b>Donor-bootstrap 95% interval:</b> "
                "[%{customdata[0]:.3f}, %{customdata[1]:.3f}]"
                "<extra></extra>"
            ),
        )
    )
    figure.update_layout(
        height=max(520, len(score.index) * 27 + 140),
        margin={"l": 10, "r": 10, "t": 44, "b": 90},
        font={"family": _FONT, "size": 11, "color": "#1e293b"},
        title={
            "text": f"Mouse subtype to human {human_label}",
            "x": 0.01,
            "font": {"size": 13},
        },
        xaxis={
            "tickangle": -45,
            "automargin": True,
            "title": {"text": "Human"},
        },
        yaxis={
            "automargin": True,
            "autorange": "reversed",
            "title": {"text": "Mouse"},
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return figure


def _sankey_figure(
    score: pd.DataFrame,
    human_label: str,
    top_per_mouse: int = 2,
) -> go.Figure:
    rows = score.index.tolist()
    columns = score.columns.tolist()
    values = score.to_numpy(dtype=float)
    positive = values[np.isfinite(values) & (values > 0)]
    floor = float(np.percentile(positive, 40)) if len(positive) else 0
    source, target, width, hover = [], [], [], []
    for row_index, mouse_label in enumerate(rows):
        kept = 0
        for column_index in np.argsort(-values[row_index]):
            value = float(values[row_index, column_index])
            if kept >= top_per_mouse or not np.isfinite(value) or value <= floor:
                break
            source.append(row_index)
            target.append(len(rows) + column_index)
            width.append(value)
            hover.append(
                f"{mouse_label} to {columns[column_index]}: r={value:.3f}"
            )
            kept += 1
    figure = go.Figure(
        go.Sankey(
            arrangement="snap",
            node={
                "label": rows + columns,
                "color": ["#2563eb"] * len(rows)
                + ["#16a34a"] * len(columns),
                "pad": 12,
                "thickness": 14,
                "line": {"color": "#cbd5e1", "width": 0.4},
            },
            link={
                "source": source,
                "target": target,
                "value": width,
                "customdata": hover,
                "hovertemplate": "%{customdata}<extra></extra>",
                "color": "rgba(100,116,139,0.30)",
            },
        )
    )
    figure.update_layout(
        height=max(520, (len(rows) + len(columns)) * 15),
        margin={"l": 10, "r": 10, "t": 40, "b": 10},
        font={"family": _FONT, "size": 11, "color": "#1e293b"},
        title={
            "text": f"Mouse to human {human_label} (top {top_per_mouse})",
            "x": 0.01,
            "font": {"size": 13},
        },
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return figure


def _not_computed_pane(csv_dir: Path | None) -> pn.Column:
    location = (
        str(csv_dir / SCORES_CSV) if csv_dir else "<human h5ad directory>"
    )
    return pn.Column(
        pn.pane.Markdown(
            "### Cross-species correspondence\n"
            "*The recorded correspondence artifact is unavailable.* "
            "Regenerate it with:\n\n"
            "```\n"
            "python human_integration/scripts/"
            "15_build_cross_species_correspondence.py\n"
            "```\n\n"
            f"Expected output: `{location}`.",
            sizing_mode="stretch_width",
        ),
        sizing_mode="stretch_width",
    )


def build_crossspecies_tab(data, widgets=None, callbacks=None, cfg=None):
    """Build the direct mouse-to-human correspondence tab."""
    csv_dir = _csv_dir(data, cfg)
    scores = _load_scores(csv_dir) if csv_dir else None
    if scores is None or scores.empty:
        return _not_computed_pane(csv_dir)
    links = _load_links(csv_dir)
    options = _grouping_options(scores)
    grouping = pn.widgets.Select(
        name="",
        options=options,
        value="HMoE subtype" if "HMoE subtype" in options else options[0],
        sizing_mode="stretch_width",
    )
    view = pn.widgets.RadioButtonGroup(
        name="View",
        options=["Heatmap", "Sankey"],
        value="Heatmap",
        button_type="default",
        button_style="outline",
        sizing_mode="stretch_width",
    )
    plot = pn.pane.Plotly(
        height=560,
        sizing_mode="stretch_width",
        config={"displayModeBar": False},
    )
    note = pn.pane.HTML("", sizing_mode="stretch_width", margin=(2, 4, 6, 4))
    gene_links = pn.pane.HTML(
        "", sizing_mode="stretch_width", margin=(2, 4, 6, 4)
    )

    def _links_html(mouse_subtype, human_subtype):
        if links is None or links.empty:
            return ""
        block = links[
            links["human_grouping"].astype(str).eq(grouping.value)
            & links["mouse_subtype"].astype(str).eq(str(mouse_subtype))
        ]
        exact = block[
            block["human_subtype"].astype(str).eq(str(human_subtype))
        ]
        if not exact.empty:
            block = exact
        if block.empty:
            return (
                '<span style="color:#94a3b8;font-size:12px;">'
                "No saved top-gene contributions for this pair.</span>"
            )
        block = block.sort_values(
            "contribution", ascending=False, kind="stable"
        )
        pairs = [
            f"{row.mouse_gene} / {row.human_gene}"
            for row in block.head(15).itertuples()
        ]
        return (
            '<div style="font-size:12px;color:#334155;">'
            f"Top standardized gene contributions for <b>{mouse_subtype}</b> "
            f"to <b>{human_subtype}</b>: "
            f'<span style="color:#475569;">{", ".join(pairs)}</span></div>'
        )

    def _render(*_events):
        score, low, high = _matrix(scores, grouping.value)
        block = scores[scores["human_grouping"].eq(grouping.value)]
        mouse_n = sorted(
            block["n_mouse_donors"].dropna().astype(int).unique().tolist()
        )
        human_n = sorted(
            block["n_human_donors"].dropna().astype(int).unique().tolist()
        )
        n_genes = int(block["n_genes"].dropna().iloc[0])
        note.object = (
            '<span style="font-size:12px;color:#334155;">'
            f"Mouse subtypes: <b>{score.shape[0]}</b> | Human groups: "
            f"<b>{score.shape[1]}</b> | Orthologs: <b>{n_genes:,}</b>. "
            f"Mouse samples per subtype: {mouse_n}; control-human donors per "
            f"subtype: {human_n}. "
            '<span style="color:#64748b;">Direct equal-donor pseudobulk '
            "profile correlations with seed-42 donor-bootstrap intervals. "
            "Ensembl Compara release 116 one-to-one orthologs. "
            "SAMap was not used.</span></span>"
        )
        plot.object = (
            _sankey_figure(score, grouping.value)
            if view.value == "Sankey"
            else _heatmap_figure(score, low, high, grouping.value)
        )
        top = block.sort_values("score", ascending=False).iloc[0]
        gene_links.object = _links_html(
            top["mouse_subtype"], top["human_subtype"]
        )

    def _on_click(event):
        points = (event.new or {}).get("points") if event.new else None
        if not points:
            return
        point = points[0]
        gene_links.object = _links_html(point.get("y"), point.get("x"))

    plot.param.watch(_on_click, "click_data")
    grouping.param.watch(_render, "value")
    view.param.watch(_render, "value")
    _render()
    controls = pn.Row(
        pn.Column(
            _ctrl_label("Human grouping"),
            grouping,
            sizing_mode="stretch_width",
        ),
        pn.Column(_ctrl_label("View"), view, sizing_mode="stretch_width"),
        sizing_mode="stretch_width",
        margin=(2, 0, 6, 0),
    )
    return pn.Column(
        controls,
        note,
        plot,
        gene_links,
        sizing_mode="stretch_width",
    )
