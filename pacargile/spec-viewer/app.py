#!/usr/bin/env python3
"""Serve interactive Korg/SYNTHE comparisons from prepared arrays."""

from __future__ import annotations

import argparse
from pathlib import Path

import dash
import numpy as np
import plotly.graph_objects as go
from dash import ALL, Input, Output, State, ctx, dcc, html
from plotly_resampler import FigureResampler

from catalog import COMMON_FEATURES, FEATURES, FLUX_MODES, SPECTRA, SPECTRUM_SORT_KEYS
from prepared_data import load_prepared_catalog


def make_resampler(
    wave: np.ndarray,
    series: tuple[
        np.ndarray,
        np.ndarray,
        np.ndarray,
        np.ndarray,
        np.ndarray,
    ],
    spectrum_key: str,
    mode_key: str,
    max_samples: int,
    title_override: str | None,
) -> FigureResampler:
    synthe, korg, korg_official, ratio, official_ratio = series
    fig = FigureResampler(
        go.Figure(),
        default_n_shown_samples=max_samples,
        show_mean_aggregation_size=False,
        resampled_trace_prefix_suffix=("", ""),
    )
    fig.add_trace(
        go.Scattergl(
            x=[], y=[], mode="lines", name="SYNTHE", opacity=0.6,
            line={"color": "rgb(0,0,0)", "width": 1},
            hovertemplate="%{x:.6f} μm<br>SYNTHE: %{y:.6g}<extra></extra>",
        ),
        hf_x=wave,
        hf_y=synthe,
    )
    fig.add_trace(
        go.Scattergl(
            x=[], y=[], mode="lines", name="Korg", opacity=0.6,
            line={"color": "rgb(255,0,0)", "width": 1},
            hovertemplate="%{x:.6f} μm<br>Korg: %{y:.6g}<extra></extra>",
            legendgroup="korg",
        ),
        hf_x=wave,
        hf_y=korg,
    )
    fig.add_trace(
        go.Scattergl(
            x=[], y=[], mode="lines", name="Korg (official main)", opacity=0.6,
            line={"color": "rgb(31,119,180)", "width": 1},
            hovertemplate="%{x:.6f} μm<br>Korg (official main): %{y:.6g}<extra></extra>",
            legendgroup="korg-official-main",
            visible="legendonly",
        ),
        hf_x=wave,
        hf_y=korg_official,
    )
    fig.add_trace(
        go.Scattergl(
            x=[], y=[], mode="lines", name="SYNTHE / Korg",
            line={"color": "rgb(255,0,0)", "width": 1},
            hovertemplate="%{x:.6f} μm<br>SYNTHE / Korg: %{y:.6g}<extra></extra>",
            showlegend=False,
            legendgroup="korg",
            yaxis="y2",
        ),
        hf_x=wave,
        hf_y=ratio,
    )
    fig.add_trace(
        go.Scattergl(
            x=[], y=[], mode="lines", name="SYNTHE / Korg (official main)",
            line={"color": "rgb(31,119,180)", "width": 1},
            hovertemplate=(
                "%{x:.6f} μm<br>SYNTHE / Korg (official main): "
                "%{y:.6g}<extra></extra>"
            ),
            showlegend=False,
            legendgroup="korg-official-main",
            visible="legendonly",
            yaxis="y2",
        ),
        hf_x=wave,
        hf_y=official_ratio,
    )
    fig.update_layout(
        template="plotly_white",
        height=700,
        dragmode="zoom",
        hovermode="x unified",
        margin={"l": 75, "r": 30, "t": 35, "b": 60},
        legend={
            "orientation": "h", "yanchor": "bottom", "y": 1.01,
            "groupclick": "togglegroup",
        },
        uirevision="spectrum-view",
        title={
            "text": title_override or SPECTRA[spectrum_key]["title"],
            "x": 0.5,
            "xanchor": "center",
        },
        xaxis={"title": "Wavelength (μm)", "anchor": "y2"},
        yaxis={
            "title": FLUX_MODES[mode_key]["axis"],
            "domain": [0.44, 1.0],
            "fixedrange": True,
        },
        yaxis2={"title": "SYNTHE / Korg", "domain": [0.0, 0.36], "fixedrange": True},
    )
    for lower, upper, color in (
        (0.90, 1.10, "rgba(214, 39, 40, 0.07)"),
        (0.95, 1.05, "rgba(255, 191, 0, 0.11)"),
        (0.99, 1.01, "rgba(44, 160, 44, 0.16)"),
    ):
        fig.add_shape(
            type="rect", x0=0, x1=1, y0=lower, y1=upper,
            xref="paper", yref="y2", fillcolor=color, line_width=0, layer="below",
        )
    fig.add_shape(
        type="line", x0=0, x1=1, y0=1.0, y1=1.0,
        xref="paper", yref="y2",
        line={"color": "rgba(60,60,60,0.65)", "width": 1, "dash": "dot"},
        layer="below",
    )
    fig.add_annotation(
        x=0.995, y=0.35, xref="paper", yref="paper",
        text="<span style='color:#2ca02c'>±1%</span> · "
        "<span style='color:#b8860b'>±5%</span> · "
        "<span style='color:#d62728'>±10%</span>",
        showarrow=False, xanchor="right", yanchor="top",
        font={"size": 11}, bgcolor="rgba(255,255,255,0.72)",
    )
    return fig


def build_viewers(
    prepared_data: Path,
    max_samples: int = 4_000,
    title: str | None = None,
) -> dict[str, dict[str, FigureResampler]]:
    catalog = load_prepared_catalog(prepared_data, SPECTRA, FLUX_MODES)
    return {
        spectrum_key: {
            mode_key: make_resampler(
                wave, modes[mode_key], spectrum_key, mode_key, max_samples, title
            )
            for mode_key in FLUX_MODES
        }
        for spectrum_key, (wave, modes) in catalog.items()
    }


def build_figure(
    prepared_data: Path,
    max_samples: int = 4_000,
    title: str | None = None,
) -> FigureResampler:
    """Return the default view; retained as a convenient testing API."""
    return build_viewers(prepared_data, max_samples, title)["solar-dwarf"]["normalized"]


def padded_range(values: np.ndarray, fraction: float = 0.05) -> list[float]:
    low = float(np.nanmin(values))
    high = float(np.nanmax(values))
    span = high - low
    padding = span * fraction if span > 0 else max(abs(low) * fraction, 1e-6)
    return [low - padding, high + padding]


def visible_slice(wave: np.ndarray, target: list[float]) -> slice:
    left, right = sorted(target)
    start = max(0, int(np.searchsorted(wave, left, side="left")) - 1)
    stop = min(wave.size, int(np.searchsorted(wave, right, side="right")) + 1)
    return slice(start, stop)


def make_dash_app(viewers: dict[str, dict[str, FigureResampler]]) -> dash.Dash:
    app = dash.Dash(__name__)
    default_spectrum = next(iter(SPECTRA))
    sorted_spectra = sorted(SPECTRA, key=SPECTRUM_SORT_KEYS.__getitem__)
    default_mode = next(iter(FLUX_MODES))
    default_figure = viewers[default_spectrum][default_mode]
    wave = np.asarray(default_figure.hf_data[0]["x"])
    full_range = [float(wave[0]), float(wave[-1])]

    button_style = {
        "border": "1px solid #bbb", "borderRadius": "4px", "background": "white",
        "padding": "6px 10px", "cursor": "pointer",
    }
    feature_buttons = [
        html.Button(
            FEATURES[key]["label"], id={"type": "feature-button", "name": key},
            n_clicks=0, style=button_style,
        )
        for key in COMMON_FEATURES
    ]
    toolbar = html.Div(
        [
            html.Button("← Back", id="zoom-back", n_clicks=0, style=button_style),
            html.Button("Forward →", id="zoom-forward", n_clicks=0, style=button_style),
            html.Button("Full spectrum", id="zoom-full", n_clicks=0, style=button_style),
            *feature_buttons,
            dcc.Dropdown(
                id="feature-dropdown",
                options=[{"label": item["label"], "value": key} for key, item in FEATURES.items()],
                placeholder="More features…", clearable=True, style={"width": "190px"},
            ),
        ],
        style={
            "display": "flex", "alignItems": "center", "justifyContent": "center",
            "gap": "7px", "flexWrap": "wrap", "padding": "8px 12px 0",
            "fontFamily": "Arial, sans-serif",
        },
    )
    app.layout = html.Div(
        [
            dcc.Store(id="zoom-history", storage_type="session", data=[]),
            dcc.Store(id="zoom-future", storage_type="session", data=[]),
            dcc.Store(id="zoom-current", storage_type="session", data=full_range),
            toolbar,
            dcc.Dropdown(
                id="spectrum-selector",
                options=[{"label": SPECTRA[key]["label"], "value": key} for key in sorted_spectra],
                value=default_spectrum, clearable=False, persistence="canonical-spectra-v2",
                persistence_type="session",
                style={"width": "360px", "margin": "6px auto 2px", "fontFamily": "Arial, sans-serif"},
            ),
            dcc.RadioItems(
                id="flux-mode",
                options=[{"label": item["label"], "value": key} for key, item in FLUX_MODES.items()],
                value=default_mode, inline=True, persistence=True, persistence_type="session",
                labelStyle={"padding": "5px 12px", "cursor": "pointer"},
                style={
                    "display": "flex", "justifyContent": "center", "gap": "6px",
                    "fontFamily": "Arial, sans-serif", "fontSize": "14px",
                },
            ),
            dcc.Graph(
                id="spectrum-figure", figure=default_figure,
                config={"displaylogo": False, "scrollZoom": True, "responsive": True},
                style={"height": "calc(100vh - 132px)"},
            ),
        ],
        style={"height": "100vh"},
    )

    def patch_for_range(target: list[float], spectrum_key: str, flux_mode: str):
        selected = viewers[spectrum_key][flux_mode]
        selected_wave = np.asarray(selected.hf_data[0]["x"])
        synthe = np.asarray(selected.hf_data[0]["y"])
        korg = np.asarray(selected.hf_data[1]["y"])
        korg_official = np.asarray(selected.hf_data[2]["y"])
        ratio = np.asarray(selected.hf_data[3]["y"])
        official_ratio = np.asarray(selected.hf_data[4]["y"])
        relayout = {"xaxis.range[0]": target[0], "xaxis.range[1]": target[1]}
        patch = selected.construct_update_data_patch(relayout)
        view = visible_slice(selected_wave, target)
        patch["layout"]["xaxis"]["range"] = target
        patch["layout"]["xaxis"]["autorange"] = False
        patch["layout"]["yaxis"]["range"] = padded_range(
            np.concatenate((synthe[view], korg[view], korg_official[view]))
        )
        patch["layout"]["yaxis"]["autorange"] = False
        patch["layout"]["yaxis"]["title"]["text"] = FLUX_MODES[flux_mode]["axis"]
        ratio_range = padded_range(
            np.concatenate((ratio[view], official_ratio[view]))
        )
        patch["layout"]["yaxis2"]["range"] = [
            min(ratio_range[0], 0.90), max(ratio_range[1], 1.10)
        ]
        patch["layout"]["yaxis2"]["autorange"] = False
        patch["layout"]["title"]["text"] = SPECTRA[spectrum_key]["title"]
        return patch

    def ranges_equal(first: list[float], second: list[float]) -> bool:
        return bool(np.allclose(first, second, rtol=0, atol=1e-10))

    @app.callback(
        Output("spectrum-figure", "figure"),
        Output("zoom-history", "data"),
        Output("zoom-future", "data"),
        Output("zoom-current", "data"),
        Output("feature-dropdown", "value"),
        Input("spectrum-figure", "relayoutData"),
        Input("zoom-back", "n_clicks"),
        Input("zoom-forward", "n_clicks"),
        Input("zoom-full", "n_clicks"),
        Input({"type": "feature-button", "name": ALL}, "n_clicks"),
        Input("feature-dropdown", "value"),
        Input("spectrum-selector", "value"),
        Input("flux-mode", "value"),
        State("zoom-history", "data"),
        State("zoom-future", "data"),
        State("zoom-current", "data"),
        prevent_initial_call=True,
    )
    def update_view(
        relayout, _back_clicks, _forward_clicks, _full_clicks, _feature_clicks,
        dropdown_value, spectrum_key, flux_mode, history, future, current,
    ):
        history = list(history or [])
        future = list(future or [])
        current = list(current or full_range)
        trigger = ctx.triggered_id

        if trigger == "spectrum-figure":
            if not relayout:
                return (dash.no_update,) * 5
            if relayout.get("xaxis.autorange"):
                target = full_range
            elif "xaxis.range[0]" in relayout and "xaxis.range[1]" in relayout:
                target = sorted([relayout["xaxis.range[0]"], relayout["xaxis.range[1]"]])
            else:
                return (dash.no_update,) * 5
            if ranges_equal(target, current):
                return (dash.no_update,) * 5
            history.append(current)
            future = []
        elif trigger == "zoom-back":
            if not history:
                return (dash.no_update,) * 5
            target = history.pop()
            future.append(current)
        elif trigger == "zoom-forward":
            if not future:
                return (dash.no_update,) * 5
            target = future.pop()
            history.append(current)
        elif trigger == "zoom-full":
            target = full_range
            if ranges_equal(target, current):
                return (dash.no_update,) * 5
            history.append(current)
            future = []
        elif isinstance(trigger, dict) and trigger.get("type") == "feature-button":
            target = list(FEATURES[trigger["name"]]["range"])
            history.append(current)
            future = []
        elif trigger == "feature-dropdown" and dropdown_value:
            target = list(FEATURES[dropdown_value]["range"])
            history.append(current)
            future = []
        elif trigger in ("flux-mode", "spectrum-selector"):
            target = current
        else:
            return (dash.no_update,) * 5
        return patch_for_range(target, spectrum_key, flux_mode), history, future, target, None

    return app


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared-data", type=Path, default=Path("data/prepared"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8050)
    parser.add_argument("--max-samples", type=int, default=4_000)
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--title", default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    viewers = build_viewers(args.prepared_data, args.max_samples, args.title)
    app = make_dash_app(viewers)
    print(f"Open http://{args.host}:{args.port} in a browser")
    app.run(host=args.host, port=args.port, debug=args.debug)


if __name__ == "__main__":
    main()
