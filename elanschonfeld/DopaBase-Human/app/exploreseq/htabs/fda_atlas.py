"""FDA-scDRS disease atlas tab for the DopaBase Human explorer."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import panel as pn
import plotly.graph_objects as go

from ..pages.atlas import (
    AtlasState,
    _CSS as _FULL_ATLAS_CSS,
    _drug_dossier,
    _macaque_dataset_status,
    _resolve_target_id,
    _search_panel,
    _target_dossier,
)
from ..pages.atlas_data import AtlasRelease
from ..heatmap import percentile_color_limits


TRAITS = {
    "adhd": "ADHD",
    "anxiety_any": "Anxiety",
    "bipolar": "Bipolar disorder",
    "chronic_pain": "Chronic pain",
    "mdd": "Major depressive disorder",
    "nicotine_dep": "Nicotine dependence",
    "ocd": "Obsessive-compulsive disorder",
    "oud": "Opioid use disorder",
    "pd": "Parkinson's disease",
    "scz": "Schizophrenia",
}
PRIMARY_MECHANISM_TIERS = {"T1", "T2"}

_CSS = """
<style>
.fda-atlas {font-family:Aptos,Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#17212b;width:100%;max-width:1480px;min-width:0;margin:0 auto;overflow-x:clip;box-sizing:border-box}
.fda-atlas .fda-card,.fda-atlas .fda-workspace,.fda-atlas .fda-context-strip {width:100%;max-width:100%;min-width:0;box-sizing:border-box}
.fda-atlas .js-plotly-plot,.fda-atlas .plot-container,.fda-atlas .svg-container {max-width:100%!important;min-width:0!important}
.fda-atlas .bk-input-group label {font-size:11px!important;font-weight:650!important;color:#586574!important}
.fda-kicker {font-size:10px;font-weight:750;letter-spacing:.1em;text-transform:uppercase;color:#087f5b}
.fda-control-label {font-size:11px;font-weight:650;color:#35424d;margin:0 0 3px 1px}
.fda-title {font-size:20px;line-height:1.15;font-weight:720;letter-spacing:-.02em;margin:2px 0}
.fda-section {font-size:14px;font-weight:720;color:#26343f;border-bottom:1px solid #e5eaec;padding-bottom:7px;margin:3px 0 8px}
.fda-card {background:#fff;border:1px solid #dfe5e8;border-radius:12px;padding:12px 14px;box-shadow:0 1px 2px rgba(23,33,43,.04)}
.fda-status {background:#edf9f4;border:1px solid #bde8d7;border-radius:9px;padding:7px 10px;color:#126247;font-size:12px}
.fda-drug-name {font-size:22px;font-weight:720;letter-spacing:-.01em;margin-bottom:2px}
.fda-muted {font-size:12px;color:#6b7782;line-height:1.4}
.fda-pill {display:inline-block;background:#eef3f5;border-radius:999px;padding:3px 8px;margin:2px 4px 2px 0;font-size:11px;color:#3e4a55}
.fda-context-strip {border:0;background:transparent;padding:5px 0;min-height:28px;box-sizing:border-box}
.fda-context-line {display:flex;align-items:center;gap:7px;flex-wrap:wrap;min-height:34px}
.fda-context-node {font-size:12px;font-weight:700;color:#26343f}
.fda-context-arrow {color:#8b9892;font-size:12px}
.fda-context-detail {font-size:11px;color:#66727d}
.fda-context-umap {font-size:12px;color:#126247;white-space:nowrap}
.fda-target-hero {background:linear-gradient(135deg,#102a24,#174a3d);color:#fff;border-radius:14px;padding:16px 18px;margin-bottom:10px}
.fda-target-hero .eyebrow {font-size:10px;font-weight:750;letter-spacing:.1em;text-transform:uppercase;color:#8ee0bf}
.fda-target-hero .gene {font-size:29px;font-weight:760;letter-spacing:-.03em;line-height:1.05;margin:3px 0 8px}
.fda-target-stats {display:flex;flex-wrap:wrap;gap:7px}
.fda-target-stat {background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.16);border-radius:8px;padding:5px 8px;font-size:11px}
.fda-drug-grid {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.fda-drug-card {border:1px solid #dfe5e8;border-radius:10px;padding:10px 11px;background:#fff;min-width:0}
.fda-drug-card .name {font-size:13px;font-weight:720;color:#17212b;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fda-drug-card .meta {font-size:10px;color:#6b7782;margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fda-workspace {display:flex;flex-wrap:wrap;gap:12px;align-items:stretch}
.fda-workspace-main {flex:3 1 680px;min-width:0}
.fda-workspace-side {flex:0 1 390px;min-width:310px}
.fda-master-rail {flex:0 1 350px;min-width:300px;background:#f8faf9;border:1px solid #e1e7e4;border-radius:10px;padding:12px;box-sizing:border-box}
.fda-master-rail .fda-target-hero {padding:12px 13px;border-radius:10px;margin:0}
.fda-master-rail .fda-target-hero .gene {font-size:24px}
.fda-master-rail .fda-target-stat {font-size:10px;padding:4px 6px}
.fda-master-rail .fda-drug-grid {grid-template-columns:1fr}
.fda-evidence-grid {display:grid;grid-template-columns:repeat(3,minmax(180px,1fr));gap:8px;margin:8px 0}
.fda-evidence-card {border:1px solid #dfe6e2;border-radius:9px;background:#f8faf9;padding:10px 11px}
.fda-evidence-card .label {font-size:9px;font-weight:750;letter-spacing:.07em;text-transform:uppercase;color:#718078}
.fda-evidence-card .value {font-size:14px;font-weight:720;color:#1c2b33;margin:3px 0}
.fda-evidence-card .note {font-size:10px;color:#66727d;line-height:1.35}
.fda-question {font-size:10px;font-weight:760;letter-spacing:.07em;text-transform:uppercase;color:#087f5b;margin-bottom:3px}
.fda-answer {font-size:18px;font-weight:740;letter-spacing:-.015em;color:#17212b;line-height:1.2;margin-bottom:5px}
.fda-explain {font-size:11px;color:#65717b;line-height:1.45}
.fda-mechanism-list {display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px;margin-top:9px}
.fda-mechanism {border:1px solid #dfe6e2;border-radius:9px;padding:9px 10px;background:#f8faf9}
.fda-mechanism .drug {font-size:13px;font-weight:730;color:#18362f}
.fda-mechanism .edge {font-size:10px;color:#66727d;line-height:1.35;margin-top:3px}
.fda-coverage-strip {display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1px;background:#dfe6e2;border:1px solid #dfe6e2;border-radius:10px;overflow:hidden;margin:8px 0 12px}
.fda-coverage-item {background:#f8faf9;padding:9px 11px;min-width:0}
.fda-coverage-item .number {font-size:16px;font-weight:740;color:#123a30}
.fda-coverage-item .label {font-size:9px;line-height:1.3;color:#65736c;text-transform:uppercase;letter-spacing:.05em;margin-top:2px}
@media(max-width:900px){.fda-workspace-side,.fda-master-rail,.fda-workspace-main{flex-basis:100%;width:100%;max-width:100%}}
@media(max-width:700px){.fda-evidence-grid{grid-template-columns:1fr}.fda-coverage-strip{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>
"""

_COMPONENT_CSS = _CSS.replace("<style>", "").replace("</style>", "")
_CARD_STYLES = {
    "background": "#ffffff",
    "border": "1px solid #dfe5e8",
    "border-radius": "12px",
    "padding": "12px 14px",
    "box-shadow": "0 1px 2px rgba(23,33,43,.04)",
    "box-sizing": "border-box",
}


def _release_dir(cfg=None) -> Path | None:
    explicit = os.environ.get("FDA_ATLAS_V2_DIR") or os.environ.get("FDA_ATLAS_DIR")
    candidates = [Path(explicit).expanduser()] if explicit else []
    candidates.append(Path("/tmp/data/fda_atlas_v2"))
    if cfg is not None and getattr(cfg, "h5ad_path", None):
        candidates.append(Path(cfg.h5ad_path).parent / "fda_atlas_v2")
    candidates.append(
        Path(__file__).resolve().parents[4]
        / "fda_atlas_v2" / "release" / "development"
    )
    for candidate in candidates:
        if (candidate / "target_population_selectivity.parquet").is_file():
            return candidate
    return None


def _read(release: AtlasRelease, name: str, columns=None) -> pd.DataFrame:
    if name not in release.inspection.available_tables:
        return pd.DataFrame()
    return release.read_table(name, columns=columns).to_pandas()


def _empty_plot(message: str, height: int = 390) -> go.Figure:
    figure = go.Figure()
    figure.add_annotation(
        text=message, showarrow=False, font={"size": 13, "color": "#6b7782"}
    )
    figure.update_layout(
        height=height, template="plotly_white",
        margin={"l": 35, "r": 20, "t": 25, "b": 35},
    )
    return figure


def _disease_landscape_figure(
    effects: pd.DataFrame,
    species: str,
    hierarchy: str,
    selected_trait: str,
    selected_population: str,
) -> go.Figure:
    frame = effects[
        effects["species"].eq(species)
        & effects["hierarchy_level"].eq(hierarchy)
        & effects["analysis_role"].eq("primary")
        & effects["is_primary_cohort"].eq(True)
    ].copy()
    if frame.empty:
        return _empty_plot("No donor-aware population effects are available")
    populations = sorted(frame["population_id"].dropna().astype(str).unique())
    trait_ids = list(TRAITS)
    index = pd.MultiIndex.from_product(
        [populations, trait_ids], names=["population_id", "trait_id"]
    )
    grid = frame.drop_duplicates(["population_id", "trait_id"]).set_index(
        ["population_id", "trait_id"]
    ).reindex(index).reset_index()
    shape = (len(populations), len(trait_ids))
    z = pd.to_numeric(grid["effect"], errors="coerce").to_numpy().reshape(shape)
    custom = np.empty((*shape, 6), dtype=object)
    custom[:, :, 0] = grid["trait_id"].to_numpy().reshape(shape)
    custom[:, :, 1] = grid["population_id"].to_numpy().reshape(shape)
    custom[:, :, 2] = grid["ci_low"].to_numpy().reshape(shape)
    custom[:, :, 3] = grid["ci_high"].to_numpy().reshape(shape)
    custom[:, :, 4] = grid["n_donors"].to_numpy().reshape(shape)
    custom[:, :, 5] = grid["n_cells"].to_numpy().reshape(shape)
    zmin, zmax = percentile_color_limits(z, diverging=True)
    figure = go.Figure(go.Heatmap(
        z=z,
        x=[TRAITS[value] for value in trait_ids],
        y=populations,
        customdata=custom,
        zmid=0, zmin=zmin, zmax=zmax, colorscale="RdBu_r",
        colorbar={"title": "scDRS<br>effect", "thickness": 12},
        hovertemplate=(
            "<b>%{x}</b> · %{y}<br>donor-aware effect: %{z:.3f}<br>"
            "95% CI: %{customdata[2]:.3f} to %{customdata[3]:.3f}<br>"
            "donors: %{customdata[4]:.0f}<br>cells: %{customdata[5]:,.0f}"
            "<extra></extra>"
        ),
    ))
    if selected_population in populations and selected_trait in TRAITS:
        figure.add_trace(go.Scatter(
            x=[TRAITS[selected_trait]], y=[selected_population], mode="markers",
            marker={
                "symbol": "square-open", "size": 30, "color": "#111827",
                "line": {"width": 2.5},
            },
            customdata=[[selected_trait, selected_population]],
            hovertemplate="Selected: <b>%{x}</b> · %{y}<extra></extra>",
            showlegend=False,
        ))
    figure.update_layout(
        height=max(330, 55 * len(populations) + 115),
        template="plotly_white", showlegend=False,
        margin={"l": 95, "r": 20, "t": 18, "b": 105},
        xaxis={"title": None, "tickangle": -38},
        yaxis={"title": None, "autorange": "reversed"},
    )
    return figure


def _population_risk_figure(
    effects: pd.DataFrame,
    species: str,
    hierarchy: str,
    selected_trait: str,
    selected_population: str,
) -> go.Figure:
    frame = effects[
        effects["species"].eq(species)
        & effects["hierarchy_level"].eq(hierarchy)
        & effects["trait_id"].eq(selected_trait)
        & effects["analysis_role"].eq("primary")
        & effects["is_primary_cohort"].eq(True)
    ].drop_duplicates("population_id").copy()
    frame = frame.sort_values(["effect", "population_id"], kind="stable")
    if frame.empty:
        return _empty_plot("No donor-aware population effects are available", 240)
    effect = pd.to_numeric(frame["effect"], errors="coerce")
    low = pd.to_numeric(frame["ci_low"], errors="coerce")
    high = pd.to_numeric(frame["ci_high"], errors="coerce")
    selected = frame["population_id"].astype(str).eq(str(selected_population))
    figure = go.Figure(go.Scatter(
        x=effect,
        y=frame["population_id"].astype(str),
        mode="markers",
        customdata=frame[["trait_id", "population_id", "n_donors", "n_cells"]],
        error_x={
            "type": "data", "symmetric": False,
            "array": (high - effect).clip(lower=0),
            "arrayminus": (effect - low).clip(lower=0),
            "color": "#72808a", "thickness": 1.4, "width": 4,
        },
        marker={
            "size": np.where(selected, 14, 10),
            "color": np.where(selected, "#087f5b", "#8fa9bd"),
            "line": {"color": "#26343f", "width": np.where(selected, 2, .6)},
        },
        hovertemplate=(
            "<b>%{customdata[1]}</b><br>scDRS effect: %{x:.3f}<br>"
            "donors: %{customdata[2]:.0f}<br>cells: %{customdata[3]:,.0f}"
            "<extra>click to select</extra>"
        ),
    ))
    figure.update_layout(
        height=min(420, max(240, 38 * len(frame) + 105)),
        template="plotly_white", margin={"l": 58, "r": 18, "t": 14, "b": 42},
        xaxis={"title": "scDRS effect", "gridcolor": "#edf0f2"},
        yaxis={"title": None}, showlegend=False,
        plot_bgcolor="#fbfcfc", paper_bgcolor="#ffffff",
    )
    figure.add_vline(x=0, line={"color": "#98a3ab", "dash": "dot", "width": 1})
    return figure


def _selectivity_figure(frame: pd.DataFrame, selected_gene: str) -> go.Figure:
    measured = frame[
        pd.to_numeric(frame["within_da_effect"], errors="coerce").notna()
        & pd.to_numeric(frame["brainwide_effect"], errors="coerce").notna()
    ].copy()
    if measured.empty:
        return _empty_plot("Whole-brain comparison is not available for this selection", 460)
    ranked = measured["rank_status"].eq("ranked")
    figure = go.Figure()
    x_min = float(pd.to_numeric(measured["within_da_effect"], errors="coerce").min())
    x_max = float(pd.to_numeric(measured["within_da_effect"], errors="coerce").max())
    y_min = float(pd.to_numeric(measured["brainwide_effect"], errors="coerce").min())
    y_max = float(pd.to_numeric(measured["brainwide_effect"], errors="coerce").max())
    for x0, x1, y0, y1, color in (
        (0, x_max, 0, y_max, "rgba(8,127,91,.055)"),
        (0, x_max, y_min, 0, "rgba(76,120,168,.035)"),
        (x_min, 0, 0, y_max, "rgba(217,119,6,.03)"),
    ):
        figure.add_shape(
            type="rect", x0=x0, x1=x1, y0=y0, y1=y1,
            fillcolor=color, line={"width": 0}, layer="below",
        )
    figure.add_trace(go.Scatter(
        x=measured.loc[~ranked, "within_da_effect"],
        y=measured.loc[~ranked, "brainwide_effect"],
        mode="markers", name="Measured, not jointly positive",
        customdata=measured.loc[~ranked, ["human_gene", "rank_status"]],
        marker={"size": 7, "color": "#c2cbd0", "opacity": .58},
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>within DA: %{x:.3f}<br>"
            "whole brain excluding DA: %{y:.3f}<br>%{customdata[1]}<extra></extra>"
        ),
    ))
    points = measured.loc[ranked].copy()
    outline = np.where(points["human_gene"].eq(selected_gene), 2.4, .6)
    interval_width = (
        pd.to_numeric(points["within_da_ci_high"], errors="coerce")
        - pd.to_numeric(points["within_da_ci_low"], errors="coerce")
        + pd.to_numeric(points["brainwide_ci_high"], errors="coerce")
        - pd.to_numeric(points["brainwide_ci_low"], errors="coerce")
    )
    precision = 1 / interval_width.replace(0, np.nan)
    if precision.notna().any() and precision.max() > precision.min():
        size = 8 + 8 * (precision - precision.min()) / (precision.max() - precision.min())
    else:
        size = pd.Series(10.0, index=points.index)
    size = np.where(points["human_gene"].eq(selected_gene), np.maximum(size, 16), size)
    donors = pd.to_numeric(points["focal_n_donors"], errors="coerce")
    if donors.notna().any() and donors.max() > donors.min():
        opacity = .55 + .4 * (donors - donors.min()) / (donors.max() - donors.min())
    else:
        opacity = pd.Series(.82, index=points.index)
    figure.add_trace(go.Scatter(
        x=points["within_da_effect"], y=points["brainwide_effect"],
        mode="markers", name="Dual-selective",
        customdata=points[[
            "human_gene", "dual_selectivity_rank", "dual_selectivity_score",
            "within_da_percentile", "brainwide_percentile",
        ]],
        marker={
            "size": size, "color": points["dual_selectivity_score"],
            "colorscale": [[0, "#b7e4d2"], [1, "#087f5b"]], "cmin": 0, "cmax": 1,
            "colorbar": {"title": "Joint<br>percentile", "thickness": 12},
            "line": {"color": "#17212b", "width": outline}, "opacity": opacity,
        },
        hovertemplate=(
            "<b>%{customdata[0]}</b> · rank %{customdata[1]}<br>"
            "within DA: %{x:.3f} (%{customdata[3]:.1%})<br>"
            "whole brain excluding DA: %{y:.3f} (%{customdata[4]:.1%})<br>"
            "joint percentile: %{customdata[2]:.1%}<extra></extra>"
        ),
    ))
    labels = points.sort_values("dual_selectivity_rank", kind="stable").head(8)
    offsets = [
        (38, -8), (20, -34), (-30, -28), (-38, 22),
        (28, 36), (0, -46), (46, 18), (-46, -4),
    ]
    for row, (offset_x, offset_y) in zip(labels.itertuples(index=False), offsets):
        figure.add_annotation(
            x=row.within_da_effect, y=row.brainwide_effect,
            text=row.human_gene, showarrow=True, arrowhead=0,
            arrowwidth=0.7, arrowcolor="#7b8790", ax=offset_x, ay=offset_y,
            bgcolor="rgba(255,255,255,0.82)", borderpad=1,
            font={"size": 10, "color": "#26343f"},
        )
    figure.add_vline(x=0, line={"color": "#98a3ab", "dash": "dot", "width": 1})
    figure.add_hline(y=0, line={"color": "#98a3ab", "dash": "dot", "width": 1})
    for x, y, text, anchor in (
        (.99, .97, "Selective on both axes", "right"),
        (.99, .03, "DA-selective only", "right"),
        (.01, .97, "Brain-selective only", "left"),
        (.01, .03, "Not selective", "left"),
    ):
        figure.add_annotation(
            x=x, y=y, xref="paper", yref="paper", text=text,
            showarrow=False, xanchor=anchor,
            font={"size": 10, "color": "#66727d"},
            bgcolor="rgba(255,255,255,.74)",
        )
    figure.update_layout(
        height=460, template="plotly_white",
        margin={"l": 62, "r": 25, "t": 35, "b": 62},
        legend={"orientation": "h", "y": 1.08, "x": 0},
        xaxis={"title": "Selectivity within vulnerable DA population →"},
        yaxis={"title": "Selectivity vs DA-excluded whole brain →"},
    )
    return figure


def _portfolio_figure(
    frame: pd.DataFrame, context: pd.DataFrame, selected_gene: str
) -> go.Figure:
    """Show both selectivity axes for every target in one drug portfolio."""
    if frame.empty:
        return _empty_plot("Select an FDA active moiety", 360)
    targets = frame[["human_gene", "action_consensus"]].drop_duplicates("human_gene")
    scores = context[[
        "human_gene", "within_da_effect", "brainwide_effect",
        "within_da_percentile", "brainwide_percentile",
        "dual_selectivity_score", "dual_selectivity_rank", "rank_status",
    ]].drop_duplicates("human_gene")
    targets = targets.merge(scores, on="human_gene", how="left")
    targets["joint"] = pd.to_numeric(targets["dual_selectivity_score"], errors="coerce")
    targets = targets.sort_values(
        ["joint", "human_gene"], ascending=[True, True], na_position="first",
        kind="stable",
    ).reset_index(drop=True)
    figure = go.Figure()
    for row in targets.itertuples(index=False):
        within = pd.to_numeric(pd.Series([row.within_da_percentile]), errors="coerce").iloc[0]
        brain = pd.to_numeric(pd.Series([row.brainwide_percentile]), errors="coerce").iloc[0]
        if pd.notna(within) and pd.notna(brain):
            figure.add_trace(go.Scatter(
                x=[within, brain], y=[row.human_gene, row.human_gene], mode="lines",
                line={"color": "#c7d1d6", "width": 3}, showlegend=False,
                hoverinfo="skip",
            ))
    custom = targets[[
        "human_gene", "action_consensus", "rank_status",
        "within_da_effect", "brainwide_effect",
    ]]
    figure.add_trace(go.Scatter(
        x=targets["within_da_percentile"], y=targets["human_gene"],
        mode="markers", name="Within DA", customdata=custom,
        marker={"size": 11, "color": "#087f5b", "symbol": "circle"},
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>within-DA percentile: %{x:.1%}<br>"
            "within-DA effect: %{customdata[3]:.3f}<br>"
            "action: %{customdata[1]}<br>%{customdata[2]}<extra></extra>"
        ),
    ))
    outline = np.where(targets["human_gene"].eq(selected_gene), 2.6, .5)
    sizes = np.where(targets["human_gene"].eq(selected_gene), 15, 11)
    figure.add_trace(go.Scatter(
        x=targets["brainwide_percentile"], y=targets["human_gene"],
        mode="markers", name="Whole brain, DA excluded", customdata=custom,
        marker={
            "size": sizes, "color": "#4c78a8", "symbol": "diamond",
            "line": {"color": "#17212b", "width": outline},
        },
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>whole-brain percentile: %{x:.1%}<br>"
            "whole-brain effect: %{customdata[4]:.3f}<br>"
            "action: %{customdata[1]}<br>%{customdata[2]}<extra></extra>"
        ),
    ))
    unavailable = targets[
        pd.to_numeric(targets["within_da_percentile"], errors="coerce").isna()
        | pd.to_numeric(targets["brainwide_percentile"], errors="coerce").isna()
    ]
    if not unavailable.empty:
        figure.add_trace(go.Scatter(
            x=[0.0] * len(unavailable), y=unavailable["human_gene"],
            mode="markers", name="Axis unavailable",
            customdata=unavailable[[
                "human_gene", "action_consensus", "rank_status"
            ]],
            marker={"size": 9, "color": "#c2cbd0", "symbol": "x"},
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>selectivity axis unavailable<br>"
                "action: %{customdata[1]}<br>%{customdata[2]}<extra></extra>"
            ),
        ))
    figure.update_layout(
        height=max(340, 42 * len(targets) + 120), template="plotly_white",
        margin={"l": 70, "r": 25, "t": 35, "b": 52},
        legend={"orientation": "h", "y": 1.08, "x": 0},
        xaxis={
            "title": "Within-species selectivity percentile", "gridcolor": "#edf0f2",
            "range": [0, 1.02], "tickformat": ".0%",
        },
        yaxis={"title": None},
    )
    return figure


def _drug_network_figure(
    frame: pd.DataFrame,
    context: pd.DataFrame,
    drug_name: str,
    selected_gene: str,
) -> go.Figure:
    """Render every resolved drug-target edge as an interactive portfolio map."""
    if frame.empty:
        return _empty_plot("Select an FDA active moiety", 390)
    targets = frame[["human_gene", "action_consensus"]].drop_duplicates("human_gene")
    scores = context[["human_gene", "dual_selectivity_score", "rank_status"]].drop_duplicates(
        "human_gene"
    )
    targets = targets.merge(scores, on="human_gene", how="left").sort_values(
        ["dual_selectivity_score", "human_gene"], ascending=[False, True],
        na_position="last", kind="stable",
    ).reset_index(drop=True)
    count = len(targets)
    y_positions = np.linspace(max(count - 1, 1), 0, count)
    action_colors = {
        "activation": "#d97706", "agonist": "#d97706",
        "inhibition": "#4c78a8", "antagonist": "#4c78a8",
        "conflicting": "#b4537a", "mixed": "#b4537a",
        "unspecified": "#9aa4ad", "unknown": "#9aa4ad",
    }
    figure = go.Figure()
    center_y = float(np.mean(y_positions)) if count else 0.0
    for row, y_value in zip(targets.itertuples(index=False), y_positions):
        action = str(row.action_consensus or "unspecified").lower()
        color = next(
            (value for key, value in action_colors.items() if key in action),
            action_colors["unspecified"],
        )
        figure.add_trace(go.Scatter(
            x=[0.08, 0.88], y=[center_y, y_value], mode="lines",
            line={"color": color, "width": 2.5}, opacity=.72,
            hoverinfo="skip", showlegend=False,
        ))
    joint = pd.to_numeric(targets["dual_selectivity_score"], errors="coerce")
    target_colors = joint.fillna(-.05)
    sizes = np.where(targets["human_gene"].eq(selected_gene), 23, 16)
    outlines = np.where(targets["human_gene"].eq(selected_gene), 3, .8)
    figure.add_trace(go.Scatter(
        x=[.88] * count, y=y_positions, mode="markers+text",
        text=targets["human_gene"], textposition="middle right",
        customdata=targets[["human_gene", "action_consensus", "dual_selectivity_score", "rank_status"]],
        marker={
            "size": sizes, "color": target_colors,
            "colorscale": [[0, "#d9e0e3"], [.05, "#d9e0e3"], [1, "#087f5b"]],
            "cmin": -.05, "cmax": 1, "line": {"color": "#17212b", "width": outlines},
            "colorbar": {"title": "Joint<br>percentile", "thickness": 12},
        },
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>action: %{customdata[1]}<br>"
            "joint percentile: %{customdata[2]}<br>%{customdata[3]}<extra></extra>"
        ),
        showlegend=False,
    ))
    figure.add_trace(go.Scatter(
        x=[.08], y=[center_y], mode="markers+text", text=[drug_name],
        textposition="middle left",
        marker={"size": 34, "color": "#102a24", "line": {"color": "#087f5b", "width": 3}},
        hovertemplate=f"<b>{drug_name}</b><br>{count} resolved targets<extra></extra>",
        showlegend=False,
    ))
    figure.update_layout(
        height=max(390, 46 * count + 105), template="plotly_white",
        margin={"l": 115, "r": 95, "t": 24, "b": 30},
        xaxis={"visible": False, "range": [-.05, 1.12]},
        yaxis={"visible": False, "range": [-1, max(count, 2)]},
        plot_bgcolor="#fbfcfc", paper_bgcolor="#ffffff",
    )
    return figure


def _ranked_target_figure(frame: pd.DataFrame, selected_gene: str) -> go.Figure:
    ranked = frame[frame["rank_status"].eq("ranked")].sort_values(
        ["dual_selectivity_rank", "human_gene"], kind="stable"
    ).head(8).iloc[::-1].copy()
    if ranked.empty:
        return _empty_plot("No targets are positive on both selectivity axes", 250)
    figure = go.Figure()
    for row in ranked.itertuples(index=False):
        figure.add_trace(go.Scatter(
            x=[row.within_da_percentile, row.brainwide_percentile],
            y=[row.human_gene, row.human_gene], mode="lines",
            line={"color": "#d4ddda", "width": 3}, showlegend=False,
            hoverinfo="skip",
        ))
    custom = ranked[["human_gene", "dual_selectivity_rank", "dual_selectivity_score"]]
    figure.add_trace(go.Scatter(
        x=ranked["within_da_percentile"], y=ranked["human_gene"],
        customdata=custom, mode="markers", name="Within DA",
        marker={"size": 9, "color": "#087f5b"},
        hovertemplate=(
            "<b>%{customdata[0]}</b> · rank %{customdata[1]}<br>"
            "within-DA percentile: %{x:.1%}<extra></extra>"
        ),
    ))
    selected = ranked["human_gene"].eq(selected_gene)
    figure.add_trace(go.Scatter(
        x=ranked["brainwide_percentile"], y=ranked["human_gene"],
        customdata=custom, mode="markers", name="Whole brain, DA excluded",
        marker={
            "size": np.where(selected, 14, 9), "color": "#4c78a8",
            "symbol": "diamond",
            "line": {"color": "#17212b", "width": np.where(selected, 2.4, .4)},
        },
        hovertemplate=(
            "<b>%{customdata[0]}</b> · rank %{customdata[1]}<br>"
            "brain-wide percentile: %{x:.1%}<br>"
            "joint percentile: %{customdata[2]:.1%}<extra></extra>"
        ),
    ))
    figure.update_layout(
        height=max(250, 30 * len(ranked) + 90), template="plotly_white",
        margin={"l": 62, "r": 18, "t": 32, "b": 42},
        legend={"orientation": "h", "y": 1.1, "x": 0},
        xaxis={"title": "Selectivity percentile", "range": [0, 1.02], "tickformat": ".0%"},
        yaxis={"title": None}, showlegend=True,
        plot_bgcolor="#fbfcfc", paper_bgcolor="#ffffff",
    )
    return figure


def _cross_species_percentile_figure(frame: pd.DataFrame, gene: str) -> go.Figure:
    if frame.empty:
        return _empty_plot("No cross-species rows are available", 330)
    frame = frame.copy()
    frame["label"] = frame["species"].str.title() + " · " + frame["population_id"].astype(str)
    figure = go.Figure()
    for row in frame.itertuples(index=False):
        within = pd.to_numeric(pd.Series([row.within_da_percentile]), errors="coerce").iloc[0]
        brain = pd.to_numeric(pd.Series([row.brainwide_percentile]), errors="coerce").iloc[0]
        if pd.notna(within) and pd.notna(brain):
            figure.add_trace(go.Scatter(
                x=[within, brain], y=[row.label, row.label], mode="lines",
                line={"color": "#d4ddda", "width": 4}, showlegend=False,
                hoverinfo="skip",
            ))
    figure.add_trace(go.Scatter(
        x=frame["within_da_percentile"], y=frame["label"],
        customdata=frame[["species", "population_id", "within_da_effect", "within_da_status"]],
        mode="markers", name="Within DA",
        marker={"size": 12, "color": "#087f5b"},
        hovertemplate=(
            "<b>%{customdata[0]} · %{customdata[1]}</b><br>"
            "within-DA percentile: %{x:.1%}<br>raw effect: %{customdata[2]:.3f}<br>"
            "%{customdata[3]}<extra></extra>"
        ),
    ))
    figure.add_trace(go.Scatter(
        x=frame["brainwide_percentile"], y=frame["label"],
        customdata=frame[["species", "population_id", "brainwide_effect", "brainwide_status"]],
        mode="markers", name="Whole brain, DA excluded",
        marker={"size": 12, "color": "#4c78a8", "symbol": "diamond"},
        hovertemplate=(
            "<b>%{customdata[0]} · %{customdata[1]}</b><br>"
            "brain-wide percentile: %{x:.1%}<br>raw effect: %{customdata[2]:.3f}<br>"
            "%{customdata[3]}<extra></extra>"
        ),
    ))
    figure.update_layout(
        height=max(300, 70 * len(frame) + 100), template="plotly_white",
        margin={"l": 135, "r": 24, "t": 40, "b": 48},
        legend={"orientation": "h", "y": 1.12, "x": 0},
        xaxis={"title": "Within-species selectivity percentile", "range": [0, 1.02], "tickformat": ".0%"},
        yaxis={"title": None},
        plot_bgcolor="#fbfcfc", paper_bgcolor="#ffffff",
        title={"text": f"{gene} across trait-relevant DA populations", "x": 0.01, "font": {"size": 15}},
    )
    return figure


def _target_trait_coupling_figure(frame: pd.DataFrame, gene: str) -> go.Figure:
    """Show chromosome-leaveout target-risk coupling across available traits."""
    frame = frame[
        frame["method"].eq("leave_chromosome_out")
        & frame["analysis_role"].eq("primary")
        & frame["status"].eq("estimated")
    ].drop_duplicates("trait_id").copy()
    if frame.empty:
        return _empty_plot("No non-circular target-risk coupling estimate is available", 300)
    frame["trait_label"] = frame["trait_id"].map(TRAITS).fillna(frame["trait_id"])
    frame = frame.sort_values("estimate", kind="stable")
    estimate = pd.to_numeric(frame["estimate"], errors="coerce")
    low = pd.to_numeric(frame["ci_low"], errors="coerce")
    high = pd.to_numeric(frame["ci_high"], errors="coerce")
    stable = frame["stability_status"].astype(str).eq("stable_sign")
    figure = go.Figure(go.Scatter(
        x=estimate, y=frame["trait_label"], mode="markers",
        error_x={
            "type": "data", "symmetric": False,
            "array": (high - estimate).clip(lower=0),
            "arrayminus": (estimate - low).clip(lower=0),
            "color": "#7b8790", "thickness": 1.2, "width": 3,
        },
        customdata=frame[[
            "q_value", "n_donors", "n_cells", "positive_donor_fraction",
            "loo_estimate_min", "loo_estimate_max", "stability_status",
        ]],
        marker={
            "size": 11, "color": np.where(stable, "#087f5b", "#9aa4ad"),
            "line": {"color": "#26343f", "width": .5},
        },
        hovertemplate=(
            "<b>%{y}</b><br>coupling estimate: %{x:.3f}<br>"
            "q value: %{customdata[0]:.3g}<br>donors: %{customdata[1]:.0f} · cells: %{customdata[2]:,.0f}<br>"
            "positive donors: %{customdata[3]:.0%}<br>leave-one-donor-out: "
            "%{customdata[4]:.3f} to %{customdata[5]:.3f}<br>%{customdata[6]}<extra></extra>"
        ),
    ))
    figure.add_vline(x=0, line={"color": "#98a3ab", "dash": "dot", "width": 1})
    figure.update_layout(
        height=max(300, 42 * len(frame) + 100), template="plotly_white",
        margin={"l": 130, "r": 24, "t": 32, "b": 50},
        xaxis={"title": "Target expression–scDRS coupling (95% CI)"},
        yaxis={"title": None}, showlegend=False,
        title={"text": f"{gene}: disease coupling after removing its chromosome from scDRS", "x": .01, "font": {"size": 14}},
        plot_bgcolor="#fbfcfc", paper_bgcolor="#ffffff",
    )
    return figure


def _single_target_selectivity_figure(frame: pd.DataFrame, gene: str) -> go.Figure:
    row = frame[frame["human_gene"].eq(gene)]
    if row.empty:
        return _empty_plot("Selectivity evidence is unavailable", 220)
    row = row.iloc[0]
    values = pd.to_numeric(pd.Series([
        row.get("within_da_percentile"), row.get("brainwide_percentile")
    ]), errors="coerce")
    labels = ["Within vulnerable DA population", "Versus DA-excluded whole brain"]
    colors = ["#087f5b", "#4c78a8"]
    figure = go.Figure()
    for label, value, color in zip(labels, values, colors):
        if pd.notna(value):
            figure.add_trace(go.Bar(
                x=[value], y=[label], orientation="h", marker_color=color,
                text=[f"{value:.1%}"], textposition="inside",
                insidetextanchor="end", showlegend=False,
                hovertemplate=f"<b>{label}</b><br>selectivity percentile: %{{x:.1%}}<extra></extra>",
            ))
    figure.update_layout(
        height=220, template="plotly_white", bargap=.42,
        margin={"l": 170, "r": 18, "t": 24, "b": 42},
        xaxis={"title": "Selectivity percentile", "range": [0, 1], "tickformat": ".0%"},
        yaxis={"title": None, "autorange": "reversed"},
        plot_bgcolor="#fbfcfc", paper_bgcolor="#ffffff",
    )
    return figure


def _primary_mechanism_html(
    frame: pd.DataFrame, moieties: pd.DataFrame, gene: str
) -> str:
    rows = frame[frame["human_gene"].eq(gene)].copy()
    if rows.empty:
        return (
            '<div class="fda-question">Which approved drugs act through it?</div>'
            '<div class="fda-answer">No unambiguous active-moiety assignment</div>'
            '<div class="fda-explain">The target can remain rank-eligible through exact regulatory-substance evidence without forcing an ambiguous drug-to-moiety assignment.</div>'
        )
    names = moieties[["moiety_id", "preferred_name"]].drop_duplicates("moiety_id")
    rows = rows.merge(names, on="moiety_id", how="left")
    rows["preferred_name"] = rows["preferred_name"].fillna(rows["source_drug_name"])
    rows = rows.sort_values(["evidence_tier", "preferred_name", "source_database"], kind="stable")
    cards = []
    for name, block in rows.groupby("preferred_name", sort=False):
        actions = sorted(set(block["action_type"].fillna("unspecified").astype(str)))
        specified_actions = [value for value in actions if value.lower() != "unspecified"]
        if specified_actions:
            actions = specified_actions
        sources = sorted(set(block["source_database"].astype(str)))
        tiers = sorted(set(block["evidence_tier"].astype(str)))
        cards.append(
            '<div class="fda-mechanism">'
            f'<div class="drug">{name}</div>'
            f'<div class="edge">{" / ".join(actions)} · {" / ".join(tiers)}<br>{", ".join(sources)}</div>'
            '</div>'
        )
    more = max(rows["preferred_name"].nunique() - 6, 0)
    suffix = f'<div class="fda-explain" style="margin-top:8px">+ {more} additional established-mechanism moieties in the drug workspace.</div>' if more else ""
    return (
        '<div class="fda-question">Which approved drugs act through it?</div>'
        f'<div class="fda-answer">{rows["preferred_name"].nunique():,} established-mechanism active moieties</div>'
        '<div class="fda-explain">Only curated T1/T2 primary-target mechanisms are shown here.</div>'
        '<div class="fda-mechanism-list">' + ''.join(cards[:6]) + '</div>' + suffix
    )


def _cross_species_summary_html(frame: pd.DataFrame, gene: str) -> str:
    if frame.empty:
        return (
            '<div class="fda-question">Is the signal conserved across species?</div>'
            '<div class="fda-answer">No comparable species evidence</div>'
            '<div class="fda-explain">Missing evidence is not imputed.</div>'
        )
    rows = []
    order = {"human": 0, "mouse": 1, "macaque": 2}
    frame = frame.assign(_order=frame["species"].map(order).fillna(9)).sort_values(
        ["_order", "population_id"], kind="stable"
    )
    for row in frame.itertuples(index=False):
        within = pd.to_numeric(pd.Series([row.within_da_percentile]), errors="coerce").iloc[0]
        brain = pd.to_numeric(pd.Series([row.brainwide_percentile]), errors="coerce").iloc[0]
        within_text = f"{within:.0%}" if pd.notna(within) else "not available"
        brain_text = f"{brain:.0%}" if pd.notna(brain) else "not available"
        rows.append(
            '<div class="fda-mechanism">'
            f'<div class="drug">{str(row.species).title()} · {row.population_id}</div>'
            f'<div class="edge">Within DA: {within_text}<br>Whole brain: {brain_text}</div>'
            '</div>'
        )
    return (
        '<div class="fda-question">Is the signal conserved across species?</div>'
        f'<div class="fda-answer">{gene} in species-specific DA populations</div>'
        '<div class="fda-explain">Percentiles are computed within each species. Population labels are not asserted to be one-to-one homologs.</div>'
        '<div class="fda-mechanism-list">' + ''.join(rows) + '</div>'
    )


def _selected_trait_coupling_html(
    frame: pd.DataFrame, trait_id: str, gene: str
) -> str:
    row = frame[
        frame["trait_id"].eq(trait_id)
        & frame["method"].eq("leave_chromosome_out")
        & frame["status"].eq("estimated")
    ]
    if row.empty:
        return (
            '<div class="fda-question">Independent disease relationship</div>'
            '<div class="fda-answer">Not estimable for this target–trait pair</div>'
            '<div class="fda-explain">This is missing evidence, not negative evidence.</div>'
        )
    row = row.iloc[0]
    estimate = float(row["estimate"])
    low = float(row["ci_low"])
    high = float(row["ci_high"])
    donors = int(row["n_donors"])
    direction = "positive" if estimate > 0 else "negative"
    return (
        '<div class="fda-question">Independent disease relationship</div>'
        f'<div class="fda-answer">{direction.title()} target expression–scDRS coupling</div>'
        f'<div class="fda-explain">Estimate {estimate:.2f}; 95% CI {low:.2f} to {high:.2f}; {donors} donors. '
        'The target chromosome was removed from the scDRS gene set to avoid circularity. This evidence never changes the selectivity rank.</div>'
    )


def _source_evidence_figure(frame: pd.DataFrame, gene: str) -> go.Figure:
    if frame.empty:
        return _empty_plot("No resolved FDA target evidence is available", 280)
    counts = (
        frame.groupby(["source_database", "evidence_tier"], dropna=False)
        .size().rename("rows").reset_index()
    )
    tiers = sorted(counts["evidence_tier"].dropna().astype(str).unique())
    colors = ["#0b6e4f", "#3b9676", "#74b99f", "#a9d7c6", "#d4e8e0"]
    figure = go.Figure()
    for tier, color in zip(tiers, colors):
        block = counts[counts["evidence_tier"].astype(str).eq(tier)]
        figure.add_trace(go.Bar(
            x=block["source_database"], y=block["rows"], name=tier,
            marker_color=color,
            hovertemplate="<b>%{x}</b><br>source rows: %{y:,}<br>tier: " + tier + "<extra></extra>",
        ))
    figure.update_layout(
        height=280, template="plotly_white", barmode="stack",
        margin={"l": 46, "r": 18, "t": 32, "b": 65},
        xaxis={"title": None, "tickangle": -20}, yaxis={"title": "Evidence rows"},
        legend={"orientation": "h", "y": 1.12, "x": 0, "title": None},
        title={"text": f"{gene}: resolved pharmacology by source and evidence tier", "x": .01, "font": {"size": 14}},
        plot_bgcolor="#fbfcfc", paper_bgcolor="#ffffff",
    )
    return figure


def _cross_species_risk_figure(frame: pd.DataFrame, trait_label: str) -> go.Figure:
    """Rank trait-vulnerable populations within each species without mixing scales."""
    if frame.empty:
        return _empty_plot("No cross-species disease-risk populations are available", 320)
    blocks = []
    for species_name, group in frame.groupby("species", sort=False):
        group = group.drop_duplicates("population_id").copy()
        group["risk_percentile"] = group["effect"].rank(method="average", pct=True)
        blocks.append(group.nlargest(min(5, len(group)), "risk_percentile"))
    shown = pd.concat(blocks, ignore_index=True)
    shown["label"] = shown["species"].str.title() + " · " + shown["population_id"].astype(str)
    shown = shown.sort_values(["species", "risk_percentile"], kind="stable")
    colors = {"human": "#087f5b", "mouse": "#4c78a8", "macaque": "#d97706"}
    figure = go.Figure(go.Bar(
        x=shown["risk_percentile"], y=shown["label"], orientation="h",
        marker_color=[colors.get(value, "#9aa4ad") for value in shown["species"]],
        customdata=shown[["effect", "ci_low", "ci_high", "n_donors", "n_cells", "species"]],
        hovertemplate=(
            "<b>%{y}</b><br>within-species risk percentile: %{x:.0%}<br>"
            "donor-aware effect: %{customdata[0]:.3f}<br>95% CI: %{customdata[1]:.3f} to %{customdata[2]:.3f}<br>"
            "donors: %{customdata[3]:.0f} · cells: %{customdata[4]:,.0f}<extra></extra>"
        ),
    ))
    figure.update_layout(
        height=max(330, 31 * len(shown) + 95), template="plotly_white",
        margin={"l": 145, "r": 20, "t": 36, "b": 50},
        xaxis={"title": "Risk percentile within species", "range": [0, 1.02], "tickformat": ".0%"},
        yaxis={"title": None}, showlegend=False,
        title={"text": f"{trait_label}: trait-leading DA populations within each species", "x": .01, "font": {"size": 14}},
        plot_bgcolor="#fbfcfc", paper_bgcolor="#ffffff",
    )
    return figure


def _drug_disease_landscape_figure(frame: pd.DataFrame, drug_name: str) -> go.Figure:
    """Show joint selectivity of every resolved drug target across all traits."""
    if frame.empty:
        return _empty_plot("No scored targets are available for this drug", 330)
    frame = frame.drop_duplicates(["human_gene", "trait_id"]).copy()
    frame["landscape_score"] = pd.to_numeric(
        frame["dual_selectivity_score"], errors="coerce"
    )
    fallback = frame[["within_da_percentile", "brainwide_percentile"]].apply(
        pd.to_numeric, errors="coerce"
    ).min(axis=1, skipna=False)
    frame["landscape_score"] = frame["landscape_score"].fillna(fallback)
    genes = sorted(frame["human_gene"].dropna().astype(str).unique())
    traits = list(TRAITS)
    index = pd.MultiIndex.from_product([genes, traits], names=["human_gene", "trait_id"])
    grid = frame.set_index(["human_gene", "trait_id"]).reindex(index).reset_index()
    z = pd.to_numeric(grid["landscape_score"], errors="coerce").to_numpy().reshape(len(genes), len(traits))
    status = grid["rank_status"].fillna("unavailable").to_numpy().reshape(len(genes), len(traits))
    custom = np.empty((len(genes), len(traits), 2), dtype=object)
    custom[:, :, 0] = status
    custom[:, :, 1] = grid["population_id"].fillna("unavailable").to_numpy().reshape(len(genes), len(traits))
    zmin, zmax = percentile_color_limits(z)
    figure = go.Figure(go.Heatmap(
        z=z, x=[TRAITS[t] for t in traits], y=genes, customdata=custom,
        zmin=zmin, zmax=zmax,
        colorscale=[[0, "#edf2f0"], [.55, "#a8d5c4"], [1, "#087f5b"]],
        colorbar={"title": "Joint<br>percentile", "tickformat": ".0%", "thickness": 12},
        hovertemplate=(
            "<b>%{y}</b> · %{x}<br>joint selectivity: %{z:.1%}<br>"
            "population: %{customdata[1]}<br>%{customdata[0]}<extra></extra>"
        ),
    ))
    figure.update_layout(
        height=max(330, 34 * len(genes) + 130), template="plotly_white",
        margin={"l": 80, "r": 25, "t": 36, "b": 105},
        xaxis={"title": None, "tickangle": -35}, yaxis={"title": None, "autorange": "reversed"},
        title={"text": f"{drug_name}: target portfolio across all ten disease landscapes", "x": .01, "font": {"size": 14}},
    )
    return figure


def _linked_drug_cards(frame: pd.DataFrame) -> str:
    if frame.empty:
        return '<div class="fda-muted">No resolved FDA active moiety is linked to this target.</div>'
    cards = []
    for row in frame.head(8).itertuples(index=False):
        name = str(getattr(row, "preferred_name", ""))
        action = str(getattr(row, "action_type", "unspecified")).replace("_", " ")
        tier = str(getattr(row, "evidence_tier", ""))
        source = str(getattr(row, "source_database", ""))
        cards.append(
            '<div class="fda-drug-card">'
            f'<div class="name">{name}</div>'
            f'<div class="meta">{action} · {tier} · {source}</div></div>'
        )
    more = len(frame) - len(cards)
    suffix = f'<div class="fda-muted" style="margin-top:8px">+ {more} additional resolved edges in the drug dossier.</div>' if more > 0 else ""
    return '<div class="fda-drug-grid">' + "".join(cards) + "</div>" + suffix


def _section(text: str) -> pn.pane.HTML:
    return pn.pane.HTML(
        f'<div class="fda-section">{text}</div>', stylesheets=[_COMPONENT_CSS]
    )


def build_fda_atlas_tab(data, widgets=None, callbacks=None, cfg=None):
    """Build the atlas inside the explorer so it shares the existing UMAP."""
    directory = _release_dir(cfg)
    if directory is None:
        return pn.Column(
            pn.pane.HTML(_CSS),
            pn.pane.Markdown(
                "### FDA-scDRS atlas data are unavailable\n"
                "Set `FDA_ATLAS_V2_DIR` to the versioned release directory."
            ),
        )

    w = widgets or {}
    release = AtlasRelease(directory)
    atlas_state = AtlasState(hierarchy="family")
    required_tables = {
        "target_population_selectivity", "scdrs_population_effects",
        "trait_population_leads", "drug_target_edges", "active_moieties",
        "drug_polypharmacology_summary", "drug_target_action_summary",
    }
    missing_tables = sorted(
        required_tables - set(release.inspection.available_tables)
    )
    if missing_tables:
        errors = "; ".join(release.inspection.errors) or "manifest validation incomplete"
        return pn.Column(
            pn.pane.HTML(_CSS),
            pn.pane.HTML(
                '<div class="atlas-warning" role="alert" aria-live="assertive">'
                '<b>The FDA atlas release failed closed.</b> Required validated tables '
                f'are unavailable: {", ".join(missing_tables)}.</div>'
            ),
            pn.pane.Markdown(f"Release validation: `{errors}`"),
            sizing_mode="stretch_width",
        )
    selectivity = _read(release, "target_population_selectivity")
    effects = _read(release, "scdrs_population_effects")
    leads = _read(release, "trait_population_leads")
    edges = _read(release, "drug_target_edges")
    primary_edges = edges[
        edges["evidence_tier"].astype(str).isin(PRIMARY_MECHANISM_TIERS)
        & edges["primary_target_annotation"].astype(bool)
        & edges["evidence_kind"].astype(str).eq("direct_mechanism")
    ].copy()
    moieties = _read(release, "active_moieties")
    portfolios = _read(release, "drug_polypharmacology_summary")
    actions = _read(release, "drug_target_action_summary")
    causal = _read(release, "causal_genetics_evidence")
    coupling = _read(release, "target_trait_coupling")
    moiety_coverage = _read(release, "active_moiety_target_coverage")
    dataset_registry = _read(release, "dataset_registry")
    partition_audit = _read(release, "cell_partition_audit")

    species_values = [
        value for value in ("human", "mouse", "macaque")
        if value in set(selectivity["species"].astype(str))
    ]
    input_css = [
        ":host .bk-input{height:36px!important;border:1px solid #cfd8d3!important;"
        "border-radius:7px!important;background:#fff!important;box-shadow:none!important;}"
        ":host .bk-input:focus{border-color:#39a979!important;box-shadow:0 0 0 1px #39a979!important;}"
    ]
    segment_css = [
        ":host .bk-btn-group{height:36px!important;}"
        ":host .bk-btn{height:36px!important;border-color:#cfd8d3!important;"
        "background:#fff!important;color:#4b5963!important;box-shadow:none!important;}"
        ":host .bk-btn.bk-active{background:#e8f5ef!important;color:#087f5b!important;"
        "border-color:#79c5a9!important;font-weight:700!important;}"
    ]
    species = pn.widgets.RadioButtonGroup(
        name="Species", options={value.title(): value for value in species_values}, value="human",
        button_type="default", button_style="outline", width=160,
        stylesheets=segment_css,
    )
    trait = pn.widgets.Select(
        name="Disease trait", options={label: key for key, label in TRAITS.items()},
        value="pd", width=160, stylesheets=input_css,
    )
    hierarchy = pn.widgets.RadioButtonGroup(
        name="Resolution", options={"Family": "family", "Branch": "branch", "Subtype": "leaf"},
        value="family", button_type="default", button_style="outline", width=170,
        stylesheets=segment_css,
    )
    population = pn.widgets.Select(name="Vulnerable DA population", options=[], width=210)
    target = pn.widgets.AutocompleteInput(
        name="FDA-linked target / receptor", options=[], case_sensitive=False,
        restrict=True, placeholder="Select a target", width=185,
    )
    drug_names = (
        portfolios.loc[portfolios["entity_type"].eq("active_moiety"), "preferred_name"]
        .dropna().astype(str).sort_values(key=lambda s: s.str.casefold()).unique().tolist()
    )
    drug = pn.widgets.AutocompleteInput(
        name="FDA active moiety", options=drug_names, case_sensitive=False,
        restrict=True,
        value="RASAGILINE" if "RASAGILINE" in drug_names else (drug_names[0] if drug_names else ""),
        placeholder="Search every FDA active moiety", width=310, stylesheets=input_css,
    )
    drug_target = pn.widgets.Select(
        name="Color UMAP by drug target", options=[], width=255, stylesheets=input_css
    )
    query = pn.widgets.TextInput(
        name="Search the complete atlas",
        placeholder="Gene, generic, brand, UNII, or FDA application",
        width=260, stylesheets=input_css,
    )
    view = pn.widgets.RadioButtonGroup(
        name="Atlas view",
        options=["Discover", "Evidence", "Compare", "Drugs"],
        value="Discover", button_type="default", button_style="outline",
        width=418,
        stylesheets=[
            ":host .bk-btn-group {display:flex;flex-wrap:wrap;gap:6px;width:auto;}"
            ":host .bk-btn {flex:0 0 96px;min-height:32px;white-space:normal;"
            "border:1px solid #d8e0dc!important;border-radius:7px!important;"
            "background:#fff!important;color:#52606d!important;}"
            ":host .bk-btn.bk-active {color:#087f5b!important;"
            "border-color:#7bc5aa!important;background:#eaf7f1!important;"
            "font-weight:700!important;}"
        ],
    )
    open_evidence = pn.widgets.Button(
        name="Open complete evidence", button_type="success", sizing_mode="stretch_width",
    )
    open_drugs = pn.widgets.Button(
        name="Explore linked drugs", button_type="default", sizing_mode="stretch_width",
    )

    risk_plot = pn.pane.Plotly(
        _empty_plot("Choose a disease", 240),
        config={"displaylogo": False, "responsive": True}, sizing_mode="stretch_width",
    )
    target_plot = pn.pane.Plotly(
        _empty_plot("Choose a population", 460),
        config={"displaylogo": False, "responsive": True}, sizing_mode="stretch_width",
    )
    rank_plot = pn.pane.Plotly(
        _empty_plot("Choose a population", 250),
        config={"displaylogo": False, "responsive": True}, sizing_mode="stretch_width",
    )
    linked_drugs = pn.widgets.Tabulator(
        pd.DataFrame(), selectable=1, disabled=False, pagination="local", page_size=8,
        height=300, sizing_mode="stretch_width",
    )
    portfolio_table = pn.widgets.Tabulator(
        pd.DataFrame(), selectable=1, disabled=False, pagination="local", page_size=10,
        height=340, sizing_mode="stretch_width",
    )
    portfolio_plot = pn.pane.Plotly(
        _empty_plot("Select an FDA active moiety", 360),
        config={"displaylogo": False, "responsive": True},
        sizing_mode="stretch_width",
    )
    drug_network = pn.pane.Plotly(
        _empty_plot("Select an FDA active moiety", 390),
        config={"displaylogo": False, "responsive": True},
        sizing_mode="stretch_width",
    )
    drug_summary = pn.pane.HTML(
        '<div class="fda-muted">Select a drug to see its complete resolved target portfolio.</div>',
        stylesheets=[_COMPONENT_CSS],
    )
    context_summary = pn.pane.HTML(
        "", sizing_mode="stretch_width", stylesheets=[_COMPONENT_CSS]
    )
    target_summary = pn.pane.HTML(
        "", sizing_mode="stretch_width", stylesheets=[_COMPONENT_CSS]
    )
    linked_drug_cards = pn.pane.HTML(
        '<div class="fda-muted">Select a target to inspect its FDA drug portfolio.</div>',
        sizing_mode="stretch_width", stylesheets=[_COMPONENT_CSS],
    )
    state = {
        "context": pd.DataFrame(), "suppress_target": False,
        "drug_rows": pd.DataFrame(), "drug_all_rows": pd.DataFrame(), "syncing": False,
        "umap_label": "follows atlas selection",
    }

    def send_scdrs():
        if species.value != "human":
            state["umap_label"] = "human cells only"
            update_context_summary()
            return
        if "scdrs_trait" in w:
            w["scdrs_trait"].value = trait.value
        if "color_mode" in w:
            w["color_mode"].value = "scDRS"
        state["umap_label"] = f'<b>{TRAITS[trait.value]} scDRS</b>'
        update_context_summary()

    def send_gene(gene: str, source: str = "selected target"):
        gene = str(gene or "").strip().upper()
        if not gene or species.value != "human":
            return
        if "gene_input" in w:
            w["gene_input"].value = gene
        if "color_mode" in w:
            w["color_mode"].value = "Gene"
        state["umap_label"] = f'<b>{gene}</b> expression'
        update_context_summary()

    view_to_state = {
        "Discover": "landscape",
        "Evidence": "matrix",
        "Compare": "species",
        "Drugs": "drug",
    }
    state_to_view = {
        **{value: key for key, value in view_to_state.items()},
        "target": "Evidence",
        "targets": "Discover",
    }

    def selected_target_id() -> str:
        if not target.value:
            return ""
        resolved, _ = _resolve_target_id(release, str(target.value))
        return str(resolved or "")

    def target_gene(target_id: str) -> str:
        target_id = str(target_id or "")
        if not target_id:
            return ""
        rows = release.read_table(
            "entity_search",
            columns=["entity_id", "display_name"],
            filters=[
                ("entity_type", "==", "target"),
                ("entity_id", "==", target_id),
            ],
        ).to_pandas().drop_duplicates("entity_id")
        if not rows.empty:
            return str(rows.iloc[0]["display_name"]).upper()
        _, label = _resolve_target_id(release, target_id)
        return str(label or "").upper()

    def selected_drug_id() -> str:
        name = str(drug.value or "").casefold()
        rows = portfolios[
            portfolios["entity_type"].eq("active_moiety")
            & portfolios["preferred_name"].astype(str).str.casefold().eq(name)
        ]
        return str(rows.iloc[0]["entity_id"]) if not rows.empty else ""

    def sync_widgets_to_state(*_):
        if state["syncing"]:
            return
        state["syncing"] = True
        try:
            atlas_state.trait = trait.value
            atlas_state.species = species.value
            atlas_state.hierarchy = hierarchy.value
            atlas_state.population = str(population.value or "")
            atlas_state.target = selected_target_id()
            atlas_state.drug = selected_drug_id()
            atlas_state.query = str(query.value or "")
            atlas_state.view = view_to_state[view.value]
        finally:
            state["syncing"] = False

    def sync_state_to_widgets(*_):
        if state["syncing"]:
            return
        state["syncing"] = True
        try:
            if atlas_state.trait in TRAITS:
                trait.value = atlas_state.trait
            if atlas_state.species in set(species.options.values()):
                species.value = atlas_state.species
            if atlas_state.hierarchy in set(hierarchy.options.values()):
                hierarchy.value = atlas_state.hierarchy
            if atlas_state.population in population.options:
                population.value = atlas_state.population
            if atlas_state.target:
                label = target_gene(atlas_state.target)
                if label in target.options:
                    target.value = label
                    send_gene(label, "atlas evidence selection")
            if atlas_state.drug:
                rows = portfolios[
                    portfolios["entity_type"].eq("active_moiety")
                    & portfolios["entity_id"].astype(str).eq(atlas_state.drug)
                ]
                if not rows.empty:
                    drug.value = str(rows.iloc[0]["preferred_name"])
            if atlas_state.query != query.value:
                query.value = atlas_state.query
            desired_view = state_to_view.get(atlas_state.view)
            if desired_view in view.options:
                view.value = desired_view
        finally:
            state["syncing"] = False

    def population_options(*_):
        block = effects[
            effects["species"].eq(species.value)
            & effects["trait_id"].eq(trait.value)
            & effects["hierarchy_level"].eq(hierarchy.value)
            & effects["analysis_role"].eq("primary")
            & effects["is_primary_cohort"].eq(True)
        ].copy()
        block = block.sort_values(["effect", "population_id"], ascending=[False, True])
        options = block["population_id"].dropna().astype(str).unique().tolist()
        preferred = None
        lead = leads[
            leads["species"].eq(species.value)
            & leads["trait_id"].eq(trait.value)
            & leads["hierarchy_level"].eq(hierarchy.value)
            & leads["lead_status"].eq("leader")
            & leads["analysis_role"].eq("primary")
        ]
        if not lead.empty:
            preferred = str(lead.iloc[0]["population_id"])
        if preferred not in options and options:
            preferred = str(block.sort_values("effect", ascending=False).iloc[0]["population_id"])
        population.options = options
        if preferred is not None:
            population.value = preferred
        risk_plot.object = _population_risk_figure(
            effects, species.value, hierarchy.value, trait.value, population.value
        )

    def update_context_summary():
        block = state["context"]
        ranked = block[block["rank_status"].eq("ranked")]
        row = block[block["human_gene"].eq(str(target.value or "").upper())]
        rank = "not ranked"
        score = ""
        if not row.empty and pd.notna(row.iloc[0].get("dual_selectivity_rank")):
            rank = f'rank {int(row.iloc[0]["dual_selectivity_rank"]):,}'
            score = f' · {float(row.iloc[0]["dual_selectivity_score"]):.1%} joint percentile'
        n_drugs = int(primary_edges.loc[
            primary_edges["human_gene"].eq(str(target.value or "").upper()), "moiety_id"
        ].nunique())
        moiety_label = "FDA moiety" if n_drugs == 1 else "FDA moieties"
        context_summary.object = (
            '<div class="fda-context-strip"><div class="fda-context-line" '
            'role="status" aria-live="polite">'
            f'<span class="fda-context-node">{TRAITS[trait.value]}</span>'
            '<span class="fda-context-arrow">→</span>'
            f'<span class="fda-context-node">{species.value.title()} · {population.value}</span>'
            '<span class="fda-context-arrow">→</span>'
            f'<span class="fda-context-node">{len(ranked):,} dual-selective targets</span>'
            '<span class="fda-context-arrow">→</span>'
            f'<span class="fda-context-node">{target.value or "No target"}</span>'
            f'<span class="fda-context-detail">{rank}{score} · {n_drugs:,} {moiety_label}</span>'
            '<span class="fda-context-arrow">|</span>'
            f'<span class="fda-context-umap">UMAP · {state["umap_label"]}</span>'
            '</div></div>'
        )

    def evidence_overview() -> pn.pane.HTML:
        gene = str(target.value or "").upper()
        rows = state["context"][state["context"]["human_gene"].eq(gene)]
        if rows.empty:
            return pn.pane.HTML(
                '<div class="fda-muted">No evidence profile is available for this target.</div>',
                stylesheets=[_COMPONENT_CSS],
            )
        row = rows.iloc[0]
        def number(name, fmt=".2f"):
            value = pd.to_numeric(pd.Series([row.get(name)]), errors="coerce").iloc[0]
            return format(float(value), fmt) if pd.notna(value) else "unavailable"
        def integer(name):
            value = pd.to_numeric(pd.Series([row.get(name)]), errors="coerce").iloc[0]
            return int(value) if pd.notna(value) else 0
        gene_edges = primary_edges[primary_edges["human_gene"].eq(gene)]
        gene_causal = causal[
            causal["human_gene"].eq(gene) & causal["trait_id"].eq(trait.value)
        ] if not causal.empty else pd.DataFrame()
        other_species = selectivity[
            selectivity["human_gene"].eq(gene)
            & selectivity["trait_id"].eq(trait.value)
            & ~selectivity["species"].eq(species.value)
        ]
        species_available = other_species.loc[
            other_species["within_da_status"].astype(str).str.contains("estimated|descriptive", case=False, regex=True),
            "species",
        ].nunique()
        cards = [
            (
                "Rank-driving selectivity",
                f'{number("dual_selectivity_score", ".1%")} joint percentile',
                f'Within DA {number("within_da_percentile", ".1%")}; whole brain {number("brainwide_percentile", ".1%")}.'
            ),
            (
                "Effect and uncertainty",
                f'{number("within_da_effect")} within DA · {number("brainwide_effect")} brain-wide',
                f'Within-DA 95% CI {number("within_da_ci_low")} to {number("within_da_ci_high")}; brain-wide {number("brainwide_ci_low")} to {number("brainwide_ci_high")}.'
            ),
            (
                "Cell and donor support",
                f'{integer("focal_n_cells"):,} focal cells',
                f'{integer("focal_n_donors"):,} donors; expression detected in {number("expression_support", ".1%")} of focal cells.'
            ),
            (
                "FDA target evidence",
                f'{gene_edges["moiety_id"].nunique():,} established-mechanism moieties',
                f'{len(gene_edges):,} T1/T2 rows across {gene_edges["source_database"].nunique():,} curated databases.'
            ),
            (
                "Disease genetics",
                f'{len(gene_causal):,} supporting rows',
                "Independent supporting evidence; never changes the selectivity rank."
            ),
            (
                "Cross-species availability",
                f'{species_available:,} additional species',
                "Species-specific effects remain separate; rhesus brain-wide evidence uses the DA-excluded Chiou cross-cohort reference."
            ),
        ]
        html = ''.join(
            '<div class="fda-evidence-card">'
            f'<div class="label">{label}</div><div class="value">{value}</div>'
            f'<div class="note">{note}</div></div>'
            for label, value, note in cards
        )
        return pn.pane.HTML(
            '<div class="fda-evidence-grid">' + html + '</div>',
            sizing_mode="stretch_width", stylesheets=[_COMPONENT_CSS],
        )

    def regulatory_coverage_strip() -> pn.pane.HTML:
        total = int(moiety_coverage["moiety_id"].nunique()) if not moiety_coverage.empty else int(moieties["moiety_id"].nunique())
        resolved = int(primary_edges["moiety_id"].nunique())
        unresolved = max(total - resolved, 0)
        targets = int(primary_edges["human_gene"].nunique())
        screened_targets = int(selectivity.loc[
            selectivity["species"].eq("human"), "target_id"
        ].nunique())
        source_rows = len(primary_edges)
        items = (
            (f"{total:,}", "All explicit FDA active moieties retained"),
            (f"{resolved:,}", "Moieties with ≥1 established primary target"),
            (f"{unresolved:,}", "Moieties retained without an established primary target"),
            (f"{targets:,}", f"Unambiguously linked primary targets across {source_rows:,} T1/T2 rows"),
            (f"{screened_targets:,}", "Primary targets ranked, including exact-substance evidence"),
        )
        html = ''.join(
            '<div class="fda-coverage-item">'
            f'<div class="number">{number}</div><div class="label">{label}</div></div>'
            for number, label in items
        )
        return pn.pane.HTML(
            '<div class="fda-coverage-strip">' + html + '</div>',
            sizing_mode="stretch_width", stylesheets=[_COMPONENT_CSS],
        )

    def analysis_coverage_strip(selected_species: str) -> pn.pane.HTML:
        registry = dataset_registry[dataset_registry["species"].eq(selected_species)]
        focal = registry[registry["dataset_role"].eq("integrated_da_atlas")]
        whole = registry[registry["dataset_role"].eq("whole_brain_comparator")]
        if focal.empty:
            return pn.pane.HTML(
                '<div class="fda-status">No focal cell registry is available.</div>',
                stylesheets=[_COMPONENT_CSS],
            )
        focal_row = focal.iloc[0]
        items = [
            (f'{int(focal_row["n_cells"]):,}', "All focal DA cells scored and available"),
            (f'{int(focal_row["rank_cohort_n_cells"]):,}', "Cells in the primary rank cohort"),
            (f'{int(focal_row["rank_cohort_n_donors"]):,}', "Donors in the primary rank cohort"),
        ]
        if not whole.empty:
            whole_row = whole.iloc[0]
            audit = partition_audit[
                partition_audit["dataset_id"].eq(whole_row["dataset_id"])
            ]
            nonda = int(pd.to_numeric(audit["nonda_n"], errors="coerce").sum())
            items.extend([
                (f'{int(whole_row["n_cells"]):,}', "Whole-brain parent cells"),
                (f'{nonda:,}', "DA-excluded whole-brain comparator cells"),
            ])
        else:
            items.append(("Pending", "Whole-brain comparator"))
        html = ''.join(
            '<div class="fda-coverage-item">'
            f'<div class="number">{number}</div><div class="label">{label}</div></div>'
            for number, label in items
        )
        return pn.pane.HTML(
            '<div class="fda-coverage-strip">' + html + '</div>',
            sizing_mode="stretch_width", stylesheets=[_COMPONENT_CSS],
        )

    def refresh_context(*_):
        block = selectivity[
            selectivity["species"].eq(species.value)
            & selectivity["trait_id"].eq(trait.value)
            & selectivity["population_id"].eq(population.value)
        ].copy()
        state["context"] = block
        genes = sorted(block["human_gene"].dropna().astype(str).unique())
        state["suppress_target"] = True
        target.options = genes
        ranked = block[block["rank_status"].eq("ranked")].sort_values(
            ["dual_selectivity_rank", "human_gene"], kind="stable"
        )
        if not ranked.empty:
            target.value = str(ranked.iloc[0]["human_gene"])
        elif genes:
            target.value = genes[0]
        state["suppress_target"] = False
        target_plot.object = _selectivity_figure(block, target.value)
        rank_plot.object = _ranked_target_figure(block, target.value)
        refresh_target_details()
        update_context_summary()
        send_scdrs()

    def refresh_population_highlight(*_):
        risk_plot.object = _population_risk_figure(
            effects, species.value, hierarchy.value, trait.value, population.value
        )
        refresh_context()

    def refresh_target_details(*_):
        gene = str(target.value or "").upper()
        if state["context"].empty or not gene:
            linked_drugs.value = pd.DataFrame()
            return
        target_plot.object = _selectivity_figure(state["context"], gene)
        rank_plot.object = _ranked_target_figure(state["context"], gene)
        target_edges = primary_edges[primary_edges["human_gene"].eq(gene)].copy()
        names = moieties[["moiety_id", "preferred_name"]].drop_duplicates("moiety_id")
        target_edges = target_edges.merge(names, on="moiety_id", how="left")
        target_edges["preferred_name"] = target_edges["preferred_name"].fillna(
            target_edges["source_drug_name"]
        )
        display = target_edges[[
            "preferred_name", "action_type", "evidence_tier", "source_database",
            "moiety_id",
        ]].drop_duplicates().sort_values(
            ["evidence_tier", "preferred_name"], kind="stable"
        )
        linked_drugs.value = display.rename(columns={
            "preferred_name": "FDA active moiety", "action_type": "Action",
            "evidence_tier": "Evidence", "source_database": "Source",
        })
        linked_drug_cards.object = _linked_drug_cards(display)
        linked_names = display["preferred_name"].dropna().astype(str).unique().tolist()
        if linked_names and str(drug.value or "").casefold() not in {
            name.casefold() for name in linked_names
        }:
            drug.value = linked_names[0]
        selected = state["context"][state["context"]["human_gene"].eq(gene)]
        if not selected.empty:
            item = selected.iloc[0]
            rank_value = item.get("dual_selectivity_rank")
            rank_label = f'Rank {int(rank_value):,}' if pd.notna(rank_value) else "Not jointly ranked"
            joint = item.get("dual_selectivity_score")
            joint_label = f'{float(joint):.1%} joint percentile' if pd.notna(joint) else "joint score unavailable"
            target_summary.object = (
                '<div class="fda-target-hero">'
                '<div class="eyebrow">Selected FDA-linked target</div>'
                f'<div class="gene">{gene}</div><div class="fda-target-stats">'
                f'<span class="fda-target-stat">{rank_label}</span>'
                f'<span class="fda-target-stat">{joint_label}</span>'
                f'<span class="fda-target-stat">Within DA {float(item.get("within_da_percentile")):.1%}</span>'
                f'<span class="fda-target-stat">Brain-wide {float(item.get("brainwide_percentile")):.1%}</span>'
                f'<span class="fda-target-stat">{display["moiety_id"].nunique():,} established FDA moieties</span>'
                '</div></div>'
            )
        if not state["suppress_target"]:
            send_gene(gene)
        update_context_summary()

    def refresh_drug(*_):
        name = str(drug.value or "").strip()
        row = portfolios[
            portfolios["entity_type"].eq("active_moiety")
            & portfolios["preferred_name"].astype(str).str.casefold().eq(name.casefold())
        ]
        if row.empty:
            state["drug_rows"] = pd.DataFrame()
            state["drug_all_rows"] = pd.DataFrame()
            portfolio_table.value = pd.DataFrame()
            portfolio_plot.object = _empty_plot("Select an FDA active moiety", 360)
            drug_network.object = _empty_plot("Select an FDA active moiety", 390)
            drug_target.options = []
            drug_summary.object = '<div class="fda-muted">Select a drug to inspect it.</div>'
            return
        summary = row.iloc[0]
        moiety_id = str(summary["entity_id"])
        all_block = edges[edges["moiety_id"].eq(moiety_id)].copy()
        block = primary_edges[primary_edges["moiety_id"].eq(moiety_id)].copy()
        action_block = actions[
            actions["entity_type"].eq("active_moiety")
            & actions["entity_id"].eq(moiety_id)
        ].copy()
        action_cols = [
            c for c in ("target_id", "action_consensus", "conflict_evidence_status")
            if c in action_block
        ]
        if action_cols:
            action_lookup = action_block[action_cols].drop_duplicates("target_id")
            block = block.merge(action_lookup, on="target_id", how="left")
            all_block = all_block.merge(action_lookup, on="target_id", how="left")
        cols = [
            c for c in (
                "human_gene", "action_consensus", "action_type", "evidence_tier",
                "source_target_name", "source_database", "conflict_evidence_status",
                "target_id",
            ) if c in block
        ]
        display = block[cols].drop_duplicates().sort_values(
            ["human_gene", "evidence_tier"], kind="stable"
        ) if cols else pd.DataFrame()
        all_cols = [c for c in cols if c in all_block]
        all_display = all_block[all_cols].drop_duplicates().sort_values(
            ["human_gene", "evidence_tier"], kind="stable"
        ) if all_cols else pd.DataFrame()
        state["drug_rows"] = display
        state["drug_all_rows"] = all_display
        portfolio_table.value = all_display.rename(columns={
            "human_gene": "Target", "action_consensus": "Action consensus",
            "action_type": "Source action", "evidence_tier": "Evidence",
            "source_target_name": "Target name", "source_database": "Source",
        })
        portfolio_plot.object = _portfolio_figure(
            display, state["context"], drug_target.value
        )
        drug_network.object = _drug_network_figure(
            display, state["context"], name, drug_target.value
        )
        genes = display["human_gene"].dropna().astype(str).unique().tolist() if not display.empty else []
        drug_target.options = genes
        if genes:
            selected_gene = str(target.value or "").upper()
            drug_target.value = selected_gene if selected_gene in genes else genes[0]
        drug_summary.object = (
            f'<div class="fda-drug-name">{name}</div>'
            f'<span class="fda-pill">{display["human_gene"].nunique() if not display.empty else 0} established primary targets</span>'
            f'<span class="fda-pill">{len(display):,} T1/T2 source rows</span>'
            f'<span class="fda-pill">{max((all_display["human_gene"].nunique() if not all_display.empty else 0) - (display["human_gene"].nunique() if not display.empty else 0), 0)} supporting-only targets</span>'
            '<div class="fda-muted" style="margin-top:7px">'
            '<span style="color:#4c78a8;font-weight:700">● inhibition</span> · '
            '<span style="color:#d97706;font-weight:700">● activation</span> · '
            '<span style="color:#b4537a;font-weight:700">● conflict</span> · '
            '<span style="color:#9aa4ad;font-weight:700">● unspecified</span></div>'
            '<div class="fda-muted" style="margin-top:4px">The selected resolved target, '
            'not a synthetic drug-expression score, colors the UMAP.</div>'
        )

    def choose_target_from_plot(event):
        click = event.new
        if not click or not click.get("points"):
            return
        custom = click["points"][0].get("customdata")
        if custom:
            target.value = str(custom[0])

    def choose_population(event):
        click = event.new
        if not click or not click.get("points"):
            return
        custom = click["points"][0].get("customdata")
        if custom and len(custom) >= 2 and str(custom[1]) in population.options:
            population.value = str(custom[1])

    def choose_drug_from_table(event):
        if not event.new:
            return
        value = linked_drugs.value.iloc[int(event.new[0])]["FDA active moiety"]
        if pd.notna(value):
            drug.value = str(value)

    def choose_portfolio_target(event):
        if not event.new or portfolio_table.value.empty:
            return
        value = portfolio_table.value.iloc[int(event.new[0])]["Target"]
        if pd.notna(value):
            drug_target.value = str(value)

    def choose_portfolio_target_from_plot(event):
        click = event.new
        if not click or not click.get("points"):
            return
        custom = click["points"][0].get("customdata")
        if custom and str(custom[0]) in drug_target.options:
            drug_target.value = str(custom[0])

    def color_drug_target(*_):
        if drug_target.value:
            send_gene(drug_target.value, f"{drug.value} portfolio target")
            portfolio_plot.object = _portfolio_figure(
                state["drug_rows"], state["context"], drug_target.value
            )
            drug_network.object = _drug_network_figure(
                state["drug_rows"], state["context"], drug.value, drug_target.value
            )

    def show_evidence(_event):
        view.value = "Evidence"

    def show_drugs(_event):
        if not linked_drugs.value.empty:
            selected_name = linked_drugs.value.iloc[0].get("FDA active moiety")
            if pd.notna(selected_name):
                drug.value = str(selected_name)
        view.value = "Drugs"

    def align_drug_to_target(event):
        if event.new != "Drugs" or linked_drugs.value.empty:
            return
        available = linked_drugs.value["FDA active moiety"].dropna().astype(str).tolist()
        current = str(drug.value or "").casefold()
        if available and current not in {value.casefold() for value in available}:
            drug.value = available[0]

    open_evidence.on_click(show_evidence)
    open_drugs.on_click(show_drugs)

    species.param.watch(population_options, "value")
    trait.param.watch(population_options, "value")
    hierarchy.param.watch(population_options, "value")
    population.param.watch(refresh_population_highlight, "value")
    target.param.watch(refresh_target_details, "value")
    drug.param.watch(refresh_drug, "value")
    drug_target.param.watch(color_drug_target, "value")
    target_plot.param.watch(choose_target_from_plot, "click_data")
    rank_plot.param.watch(choose_target_from_plot, "click_data")
    risk_plot.param.watch(choose_population, "click_data")
    portfolio_plot.param.watch(choose_portfolio_target_from_plot, "click_data")
    drug_network.param.watch(choose_portfolio_target_from_plot, "click_data")
    linked_drugs.param.watch(choose_drug_from_table, "selection")
    portfolio_table.param.watch(choose_portfolio_target, "selection")
    view.param.watch(align_drug_to_target, "value")
    for control in (species, trait, hierarchy, population, target, drug, query, view):
        control.param.watch(sync_widgets_to_state, "value")
    atlas_state.param.watch(
        sync_state_to_widgets,
        ["trait", "species", "hierarchy", "population", "target", "drug", "query", "view"],
    )

    if pn.state.location is not None:
        pn.state.location.sync(
            atlas_state,
            {
                "trait": "fda_trait", "species": "fda_species",
                "hierarchy": "fda_resolution", "population": "fda_population",
                "target": "fda_target", "drug": "fda_drug",
                "query": "fda_query", "view": "fda_view",
            },
        )

    population_options()
    if population.value:
        refresh_context()
    if drug.value:
        refresh_drug()
    sync_state_to_widgets()
    sync_widgets_to_state()
    send_scdrs()

    header = pn.pane.HTML(
        _CSS
        + "<style>" + _FULL_ATLAS_CSS + "</style>"
        + '<div class="fda-atlas" role="region" aria-label="FDA drug target atlas">'
        '<div><div class="fda-kicker">DopaBase Human · FDA atlas</div>'
        '<div class="fda-title">FDA targets across disease-vulnerable dopamine neurons</div>'
        '</div></div>', sizing_mode="stretch_width",
    )
    species_control = pn.Column(
        pn.pane.HTML('<div class="fda-control-label">Species</div>', stylesheets=[_COMPONENT_CSS]),
        species, styles={"gap": "0"}, width=165,
    )
    hierarchy_control = pn.Column(
        pn.pane.HTML('<div class="fda-control-label">DA population detail</div>', stylesheets=[_COMPONENT_CSS]),
        hierarchy, styles={"gap": "0"}, width=175,
    )
    controls = pn.FlexBox(
        trait, species_control, hierarchy_control, query,
        sizing_mode="stretch_width",
        styles={
            "gap": "8px 10px", "flex-wrap": "wrap",
            "align-items": "flex-end", "width": "100%",
        },
    )
    header_shell = pn.Column(
        header,
        sizing_mode="stretch_width", css_classes=["fda-card"],
        styles={**_CARD_STYLES, "padding": "10px 12px 8px"},
    )
    selectivity_card = pn.Column(
        _section("Target selectivity landscape"),
        pn.pane.HTML(
            '<div class="fda-muted">Within the selected DA population versus the DA-excluded whole brain. Click a target to inspect it.</div>',
            stylesheets=[_COMPONENT_CSS],
        ),
        target_plot,
        _section("Top targets across both selectivity axes"),
        rank_plot,
        css_classes=["fda-workspace-main"],
        styles={"flex": "3 1 680px", "min-width": "0"},
    )
    drug_card = pn.Column(
        _section("Which approved drug do you want to inspect?"),
        pn.FlexBox(
            drug, drug_target, sizing_mode="stretch_width",
            styles={"gap": "10px", "align-items": "flex-end", "flex-wrap": "wrap"},
        ),
        drug_summary,
        _section("Are its established primary targets selective in this disease context?"),
        portfolio_plot,
        pn.Accordion(
            ("Target-action network", drug_network),
            ("Supporting T3–T5 pharmacology and exact source rows", portfolio_table),
            active=[], sizing_mode="stretch_width",
        ),
        sizing_mode="stretch_width", css_classes=["fda-card"], styles=_CARD_STYLES,
    )
    def view_content(
        selected_view, selected_trait, selected_species, selected_hierarchy,
        selected_population, selected_target, selected_drug, selected_state_drug,
    ):
        if selected_view == "Drugs":
            selected_name = str(selected_drug or drug.value or "")
            drug_genes = (
                state["drug_rows"]["human_gene"].dropna().astype(str).unique().tolist()
                if not state["drug_rows"].empty else []
            )
            lead_populations = leads[
                leads["species"].eq(selected_species)
                & leads["hierarchy_level"].eq(selected_hierarchy)
                & leads["lead_status"].eq("leader")
                & leads["analysis_role"].eq("primary")
                & leads["is_primary_cohort"].eq(True)
            ][["trait_id", "population_id"]].drop_duplicates()
            disease_landscape = selectivity[
                selectivity["species"].eq(selected_species)
                & selectivity["human_gene"].isin(drug_genes)
            ].merge(lead_populations, on=["trait_id", "population_id"], how="inner")
            dossier_drug_id = str(selected_state_drug or selected_drug_id())
            dossier_body = pn.Column(
                pn.pane.HTML(
                    '<div class="fda-muted">Open to load the complete regulatory dossier.</div>',
                    stylesheets=[_COMPONENT_CSS],
                ),
                sizing_mode="stretch_width",
            )
            dossier_accordion = pn.Accordion(
                ("Complete regulatory and source dossier", dossier_body),
                active=[], sizing_mode="stretch_width",
                styles={
                    "width": "calc(100% - 6px)",
                    "max-width": "calc(100% - 6px)",
                    "box-sizing": "border-box",
                },
            )

            def load_dossier(event):
                if 0 not in event.new:
                    return
                dossier_body[:] = [
                    _drug_dossier(release, dossier_drug_id, atlas_state)
                    if dossier_drug_id
                    else pn.pane.HTML('<div class="fda-muted">Select an active moiety.</div>')
                ]

            dossier_accordion.param.watch(load_dossier, "active")
            return pn.Column(
                drug_card,
                pn.Column(
                    _section("Across which disease landscapes are its primary targets selective?"),
                    pn.pane.HTML(
                        '<div class="fda-muted">Every resolved target for the selected active moiety is shown at each disease’s trait-leading DA population. '
                        'Blank cells mean unavailable or non-rankable evidence, not zero selectivity.</div>',
                        stylesheets=[_COMPONENT_CSS],
                    ),
                    pn.pane.Plotly(
                        _drug_disease_landscape_figure(disease_landscape, selected_name),
                        config={"displaylogo": False, "responsive": True},
                        sizing_mode="stretch_width",
                    ),
                    sizing_mode="stretch_width", css_classes=["fda-card"], styles=_CARD_STYLES,
                ),
                dossier_accordion,
                pn.Accordion(
                    ("Atlas-wide FDA coverage and definitions", regulatory_coverage_strip()),
                    active=[], sizing_mode="stretch_width",
                ),
                sizing_mode="stretch_width",
            )
        if selected_view == "Evidence":
            resolved_target = selected_target_id()
            if not resolved_target:
                return pn.Column(
                    _section("Why should I believe this target?"),
                    pn.pane.HTML(
                        '<div class="fda-status">Choose a ranked target in Discover to inspect its evidence.</div>',
                        stylesheets=[_COMPONENT_CSS],
                    ),
                    css_classes=["fda-card"], styles=_CARD_STYLES,
                )
            gene = str(selected_target or target.value or "").upper()
            target_rows = state["context"][state["context"]["human_gene"].eq(gene)]
            target_id = str(target_rows.iloc[0]["target_id"]) if not target_rows.empty else ""
            coupling_rows = coupling[
                coupling["species"].eq(selected_species)
                & coupling["population_id"].eq(selected_population)
                & coupling["target_id"].eq(target_id)
            ] if target_id and not coupling.empty else pd.DataFrame()
            estimated_coupling = coupling_rows[
                coupling_rows["method"].eq("leave_chromosome_out")
                & coupling_rows["status"].eq("estimated")
            ] if not coupling_rows.empty else pd.DataFrame()
            selected_row = target_rows.iloc[0] if not target_rows.empty else pd.Series(dtype=object)
            rank_value = selected_row.get("dual_selectivity_rank")
            if pd.notna(rank_value):
                claim = (
                    f'<div class="fda-question">What is the main finding?</div>'
                    f'<div class="fda-answer">{gene} is rank {int(rank_value):,} for {TRAITS[selected_trait]} in {selected_population}</div>'
                    '<div class="fda-explain">The rank is driven only by selectivity within the vulnerable DA population and against the DA-excluded whole brain.</div>'
                )
            else:
                claim = (
                    f'<div class="fda-question">What is the main finding?</div>'
                    f'<div class="fda-answer">{gene} is not jointly selective in this context</div>'
                    '<div class="fda-explain">The target remains inspectable, but it is not positive on both rank-driving selectivity axes.</div>'
                )
            coupling_content = (
                pn.pane.Plotly(
                    _target_trait_coupling_figure(coupling_rows, gene),
                    config={"displaylogo": False, "responsive": True},
                    sizing_mode="stretch_width",
                )
                if not estimated_coupling.empty
                else pn.pane.HTML(
                    '<div class="fda-question">Does target expression track genetic risk?</div>'
                    '<div class="fda-answer">No independent coupling estimate is available</div>'
                    '<div class="fda-explain">This is reported as missing evidence, not as evidence against the target.</div>',
                    stylesheets=[_COMPONENT_CSS],
                )
            )
            dossier_body = pn.Column(
                pn.pane.HTML(
                    '<div class="fda-muted">Open this drawer only when exact source rows are needed.</div>',
                    stylesheets=[_COMPONENT_CSS],
                ), sizing_mode="stretch_width",
            )
            dossier_accordion = pn.Accordion(
                ("Underlying source records and provenance", dossier_body),
                active=[], sizing_mode="stretch_width",
            )

            def load_target_dossier(event):
                if 0 not in event.new:
                    return
                dossier_body[:] = [_target_dossier(
                    release, atlas_state, target=resolved_target,
                    trait=selected_trait, species=selected_species,
                    population=selected_population,
                )]

            dossier_accordion.param.watch(load_target_dossier, "active")
            return pn.Column(
                _section("Why should I believe this target?"),
                pn.pane.HTML(claim, stylesheets=[_COMPONENT_CSS]),
                target_summary,
                pn.FlexBox(
                    pn.Column(
                        pn.pane.HTML(
                            '<div class="fda-question">Is it selective where it matters?</div>'
                            '<div class="fda-answer">Two independent selectivity axes</div>'
                            '<div class="fda-explain">Higher percentiles indicate stronger specificity relative to competing DA populations and the rest of the brain.</div>',
                            stylesheets=[_COMPONENT_CSS],
                        ),
                        pn.pane.Plotly(
                            _single_target_selectivity_figure(state["context"], gene),
                            config={"displaylogo": False, "responsive": True},
                            sizing_mode="stretch_width",
                        ),
                        sizing_mode="stretch_width",
                        css_classes=["fda-card"], styles={**_CARD_STYLES, "flex": "1 1 560px"},
                    ),
                    pn.Column(
                        pn.pane.HTML(
                            _primary_mechanism_html(primary_edges, moieties, gene),
                            stylesheets=[_COMPONENT_CSS],
                        ),
                        sizing_mode="stretch_width",
                        css_classes=["fda-card"], styles={**_CARD_STYLES, "flex": "1 1 440px"},
                    ),
                    sizing_mode="stretch_width",
                    styles={"gap": "10px", "align-items": "flex-start", "flex-wrap": "wrap"},
                ),
                pn.Column(
                    coupling_content,
                    pn.pane.HTML(
                        '<div class="fda-status">Target–risk coupling is independent supporting evidence and never changes the selectivity rank.</div>',
                        stylesheets=[_COMPONENT_CSS],
                    ),
                    sizing_mode="stretch_width", css_classes=["fda-card"], styles=_CARD_STYLES,
                ),
                pn.Accordion(
                    ("Dataset coverage and exact estimates", pn.Column(
                        analysis_coverage_strip(selected_species), evidence_overview(),
                        sizing_mode="stretch_width",
                    )),
                    active=[], sizing_mode="stretch_width",
                ),
                dossier_accordion,
                sizing_mode="stretch_width", css_classes=["fda-card"], styles=_CARD_STYLES,
            )
        if selected_view == "Compare":
            gene = str(selected_target or target.value or "").upper()
            comparison = selectivity[
                selectivity["trait_id"].eq(selected_trait)
                & selectivity["human_gene"].eq(gene)
            ].copy()
            comparison = comparison[
                ~comparison["species"].eq(selected_species)
                | comparison["population_id"].eq(selected_population)
            ].drop_duplicates(["species", "population_id"])
            exact_columns = [
                "species", "population_id", "within_da_effect", "within_da_ci_low",
                "within_da_ci_high", "within_da_percentile", "within_da_status",
                "brainwide_effect", "brainwide_ci_low", "brainwide_ci_high",
                "brainwide_percentile", "brainwide_status", "rank_status",
            ]
            exact = comparison[[c for c in exact_columns if c in comparison]].copy()
            exact_table = pn.widgets.Tabulator(
                exact, disabled=True, pagination=None, height=170, sizing_mode="stretch_width",
            )
            risk_comparison = effects[
                effects["trait_id"].eq(selected_trait)
                & effects["hierarchy_level"].eq(selected_hierarchy)
                & effects["analysis_role"].eq("primary")
                & effects["is_primary_cohort"].eq(True)
            ].copy()
            return pn.Column(
                _section("Is this target selective across species?"),
                pn.pane.HTML(
                    '<div class="fda-muted">Percentiles are comparable within each species. '
                    'Rows use each species’ trait-leading DA population and do not claim '
                    'one-to-one subtype homology. Raw effects remain available below.</div>',
                    stylesheets=[_COMPONENT_CSS],
                ),
                pn.pane.Plotly(
                    _cross_species_percentile_figure(comparison, gene),
                    config={"displaylogo": False, "responsive": True},
                    sizing_mode="stretch_width",
                ),
                _section("Which DA populations carry the disease signal in each species?"),
                pn.pane.HTML(
                    '<div class="fda-muted">Population risk is ranked within each species, so sequencing depth and raw scDRS effect scales are never mixed. '
                    'These are trait-leading populations, not asserted one-to-one homologs.</div>',
                    stylesheets=[_COMPONENT_CSS],
                ),
                pn.pane.Plotly(
                    _cross_species_risk_figure(risk_comparison, TRAITS[selected_trait]),
                    config={"displaylogo": False, "responsive": True},
                    sizing_mode="stretch_width",
                ),
                pn.Accordion(
                    ("Exact species-specific effects, intervals, and availability", exact_table),
                    active=[], sizing_mode="stretch_width",
                ),
                sizing_mode="stretch_width", css_classes=["fda-card"], styles=_CARD_STYLES,
            )
        master_rail = pn.Column(
            _section("Vulnerable DA population"),
            pn.pane.HTML(
                '<div class="fda-muted">Donor-aware effect and 95% confidence interval. Click a population.</div>',
                stylesheets=[_COMPONENT_CSS],
            ),
            risk_plot,
            _section("Selected FDA-linked target"),
            target_summary,
            _section("FDA drug portfolio"),
            linked_drug_cards,
            pn.Column(open_evidence, open_drugs, sizing_mode="stretch_width"),
            css_classes=["fda-master-rail"],
            styles={"flex": "1 1 350px", "min-width": "300px"},
        )
        target_summary.styles = {"width": "100%", "min-width": "0"}
        return pn.Column(
            pn.FlexBox(
                master_rail, selectivity_card,
                sizing_mode="stretch_width", css_classes=["fda-workspace"],
                styles={"align-items": "flex-start"},
            ),
            sizing_mode="stretch_width", css_classes=["fda-card"], styles=_CARD_STYLES,
        )

    def workspace_content(
        selected_trait, selected_species, selected_hierarchy,
        selected_population, selected_target, selected_drug,
    ):
        gene = str(selected_target or target.value or "").upper()
        target_rows = state["context"][state["context"]["human_gene"].eq(gene)]
        selected_row = target_rows.iloc[0] if not target_rows.empty else pd.Series(dtype=object)
        rank_value = selected_row.get("dual_selectivity_rank")
        rank_text = f"rank {int(rank_value):,}" if pd.notna(rank_value) else "not jointly ranked"
        comparison = selectivity[
            selectivity["trait_id"].eq(selected_trait)
            & selectivity["human_gene"].eq(gene)
        ].copy()
        comparison = comparison[
            ~comparison["species"].eq(selected_species)
            | comparison["population_id"].eq(selected_population)
        ].drop_duplicates(["species", "population_id"])
        target_id = str(selected_row.get("target_id", ""))
        coupling_rows = coupling[
            coupling["species"].eq(selected_species)
            & coupling["population_id"].eq(selected_population)
            & coupling["target_id"].eq(target_id)
        ] if target_id and not coupling.empty else pd.DataFrame()
        lead_populations = leads[
            leads["species"].eq(selected_species)
            & leads["hierarchy_level"].eq(selected_hierarchy)
            & leads["lead_status"].eq("leader")
            & leads["analysis_role"].eq("primary")
            & leads["is_primary_cohort"].eq(True)
        ][["trait_id", "population_id"]].drop_duplicates()
        drug_genes = (
            state["drug_rows"]["human_gene"].dropna().astype(str).unique().tolist()
            if not state["drug_rows"].empty else []
        )
        drug_landscape = selectivity[
            selectivity["species"].eq(selected_species)
            & selectivity["human_gene"].isin(drug_genes)
        ].merge(lead_populations, on=["trait_id", "population_id"], how="inner")
        target_dossier_body = pn.Column(
            pn.pane.HTML(
                '<div class="fda-muted">Open to load exact target-level source records.</div>',
                stylesheets=[_COMPONENT_CSS],
            ), sizing_mode="stretch_width",
        )
        exact_drawer = pn.Accordion(
            ("Target source records", target_dossier_body),
            ("Selected drug supporting pharmacology", portfolio_table),
            ("Dataset coverage and definitions", pn.Column(
                analysis_coverage_strip(selected_species), regulatory_coverage_strip(),
                sizing_mode="stretch_width",
            )),
            active=[], sizing_mode="stretch_width",
        )

        def load_workspace_dossier(event):
            if 0 not in event.new or not target_id:
                return
            target_dossier_body[:] = [_target_dossier(
                release, atlas_state, target=target_id, trait=selected_trait,
                species=selected_species, population=selected_population,
            )]

        exact_drawer.param.watch(load_workspace_dossier, "active")
        navigator = pn.Column(
            pn.pane.HTML(
                '<div class="fda-question">Research question</div>'
                '<div class="fda-answer">Find an established FDA target for a vulnerable DA population</div>',
                stylesheets=[_COMPONENT_CSS],
            ),
            trait, species_control, hierarchy_control, query,
            context_summary,
            _section("Vulnerable DA populations"),
            pn.pane.HTML(
                '<div class="fda-explain">Click a population to change the focal DA group.</div>',
                stylesheets=[_COMPONENT_CSS],
            ),
            risk_plot,
            _section("Highest-selectivity FDA targets"),
            pn.pane.HTML(
                '<div class="fda-explain">Click a target to update the entire atlas and the UMAP above.</div>',
                stylesheets=[_COMPONENT_CSS],
            ),
            rank_plot,
            sizing_mode="stretch_width", css_classes=["fda-master-rail"],
            styles={"flex": "0 0 285px", "min-width": "270px", "max-width": "285px"},
        )
        target_story = pn.Column(
            _section("Selected target profile"),
            pn.pane.HTML(
                f'<div class="fda-question">Current biological claim</div>'
                f'<div class="fda-answer">{gene} is {rank_text} for {TRAITS[selected_trait]} in {selected_population}</div>'
                '<div class="fda-explain">The selected point is evaluated against every established primary FDA target measured in this context.</div>',
                stylesheets=[_COMPONENT_CSS],
            ),
            target_summary,
            _section("Where does this target sit in the selectivity landscape?"),
            target_plot,
            pn.FlexBox(
                pn.Column(
                    pn.pane.HTML(
                        _selected_trait_coupling_html(coupling_rows, selected_trait, gene),
                        stylesheets=[_COMPONENT_CSS],
                    ),
                    styles={"flex": "1 1 310px", "min-width": "0"},
                ),
                pn.Column(
                    pn.pane.HTML(
                        _primary_mechanism_html(primary_edges, moieties, gene),
                        stylesheets=[_COMPONENT_CSS],
                    ),
                    styles={"flex": "1 1 310px", "min-width": "0"},
                ),
                pn.Column(
                    pn.pane.HTML(
                        _cross_species_summary_html(comparison, gene),
                        stylesheets=[_COMPONENT_CSS],
                    ),
                    styles={"flex": "1 1 310px", "min-width": "0"},
                ),
                sizing_mode="stretch_width",
                styles={"gap": "14px", "align-items": "flex-start", "flex-wrap": "wrap"},
            ),
            sizing_mode="stretch_width", css_classes=["fda-card"], styles=_CARD_STYLES,
        )
        drug_story = pn.Column(
            _section("Approved-drug portfolio for this target"),
            pn.FlexBox(
                drug, drug_target, sizing_mode="stretch_width",
                styles={"gap": "10px", "align-items": "flex-end", "flex-wrap": "wrap"},
            ),
            drug_summary,
            pn.Accordion(
                ("Primary-target selectivity for the selected drug", portfolio_plot),
                ("Across all ten disease landscapes", pn.pane.Plotly(
                    _drug_disease_landscape_figure(drug_landscape, str(selected_drug or drug.value or "")),
                    config={"displaylogo": False, "responsive": True},
                    sizing_mode="stretch_width",
                )),
                ("Target-action network", drug_network),
                active=[], sizing_mode="stretch_width",
            ),
            sizing_mode="stretch_width", css_classes=["fda-card"], styles=_CARD_STYLES,
        )
        return pn.Column(
            pn.FlexBox(
                navigator,
                pn.Column(
                    target_story, drug_story,
                    _section("Inspect exact source data"), exact_drawer,
                    sizing_mode="stretch_width",
                    styles={"flex": "1 1 580px", "min-width": "0"},
                ),
                sizing_mode="stretch_width",
                styles={"gap": "14px", "align-items": "flex-start", "flex-wrap": "wrap"},
            ),
            sizing_mode="stretch_width",
        )

    search_results = pn.bind(_search_panel, release, atlas_state, query)
    def safe_view_content(*args):
        try:
            return view_content(*args)
        except Exception as exc:
            return pn.Column(
                pn.pane.HTML(
                    '<div class="atlas-warning" role="alert" aria-live="assertive">'
                    '<b>This atlas view could not be loaded.</b> No release data were '
                    'changed. Inspect the exact evidence tables for availability details.'
                    '</div>'
                ),
                pn.pane.Markdown(f"Technical status: `{type(exc).__name__}`"),
                sizing_mode="stretch_width",
            )

    content = pn.bind(
        workspace_content,
        trait, species, hierarchy, population, target, drug,
    )
    macaque_state = _macaque_dataset_status(release)
    macaque_notice = pn.pane.HTML(
        f'<div class="{macaque_state["notice_class"]}" role="status" '
        'aria-live="polite"><b>'
        f'{macaque_state["notice_title"]}</b> {macaque_state["notice_body"]}</div>',
        visible=pn.bind(lambda value: value == "macaque", species),
        sizing_mode="stretch_width",
    )
    scientific_footer = pn.pane.HTML(
        '<div class="fda-muted" style="border-top:1px solid #dfe5e8;padding-top:9px">'
        'Rank is determined only by within-DA and DA-excluded brain-wide selectivity. '
        'FDA approval applies to products, not genes; the atlas does not infer treatment '
        'direction, efficacy, or safety.</div>',
        stylesheets=[_COMPONENT_CSS],
    )

    return pn.Column(
        header_shell, search_results, macaque_notice, content, scientific_footer,
        sizing_mode="stretch_width", css_classes=["fda-atlas"],
        styles={
            "width": "100%", "max-width": "1480px", "min-width": "0",
            "margin": "0 auto",
            "overflow-x": "clip", "box-sizing": "border-box",
        },
    )
