#!/usr/bin/env python3
"""Build a compact, standalone-data Plotly page for the CWC comparison."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path

import numpy as np
from astropy.table import Table, vstack


DEFAULT_PLOTLY_URL = "https://cdn.plot.ly/plotly-3.7.0.min.js"


def convolve_to_R(
    wave: np.ndarray,
    flux: np.ndarray,
    R: float = 250.0,
    *,
    oversample: int = 4,
    pad_sigma: float = 8.0,
) -> np.ndarray:
    """Convolve a spectrum to constant resolving power in log-wavelength."""
    wave = np.asarray(wave, dtype=float)
    flux = np.asarray(flux, dtype=float)
    if wave.ndim != 1 or flux.ndim != 1 or wave.size != flux.size:
        raise ValueError("wave and flux must be 1D arrays of the same length")
    if not np.all(np.isfinite(wave)) or not np.all(np.isfinite(flux)):
        raise ValueError("wave and flux must be finite")
    if not np.all(np.diff(wave) > 0):
        raise ValueError("wave must be strictly increasing")
    if R <= 0:
        raise ValueError("R must be positive")

    x = np.log(wave)
    sigma_x = 1.0 / (R * 2.0 * np.sqrt(2.0 * np.log(2.0)))
    dx = sigma_x / float(oversample)
    x_uniform = np.arange(
        x[0] - pad_sigma * sigma_x,
        x[-1] + pad_sigma * sigma_x + dx,
        dx,
    )
    flux_uniform = np.interp(x_uniform, x, flux)
    half_width = int(np.ceil(pad_sigma * sigma_x / dx))
    kernel_x = np.arange(-half_width, half_width + 1) * dx
    kernel = np.exp(-0.5 * (kernel_x / sigma_x) ** 2)
    kernel /= kernel.sum()
    convolved = np.convolve(flux_uniform, kernel, mode="same")
    return np.interp(x, x_uniform, convolved)


def encoded_array(values: np.ndarray, *, float64: bool) -> str:
    dtype = "<f8" if float64 else "<f4"
    contiguous = np.ascontiguousarray(values, dtype=dtype)
    return base64.b64encode(contiguous.tobytes()).decode("ascii")


def load_korg_modes(
    root: Path,
    names: tuple[str, ...],
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    table = vstack([Table.read(root / name, format="fits") for name in names])
    wave = np.asarray(table["wave"]).reshape(-1)
    continuum = np.asarray(table["cont"]).reshape(-1)
    input_flux = np.asarray(table["flux"]).reshape(-1)
    # In the source script the Korg flux is first multiplied by its continuum.
    # Both are then converted by the same units factor and divided again for
    # plotting, so the normalized result is the original Korg `flux` column.
    conversion = 2.998e18 / wave**2
    fnu = input_flux * continuum / (4.0 * np.pi) / conversion
    return wave, {
        "normalized": input_flux,
        "fnu": fnu,
        "flambda": fnu * conversion,
    }


def load_flux_modes(
    root: Path,
    cwc_files: tuple[str, ...] | None = None,
    officialmain_files: tuple[str, ...] | None = None,
    synthe_file: str | None = None,
    synthe_root: Path | None = None,
) -> tuple[
    np.ndarray,
    dict[str, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]],
]:
    """Load SYNTHE, current Korg, official-main Korg, and ratios."""
    names = cwc_files or (
        "grid/spec/synthe2025_5750_vmic2.00_3000.0_6800.0_v0.fits",
        "grid/spec/synthe2025_5750_vmic2.00_6800.0_10000.0_v0.fits",
        "grid/spec/synthe2025_5750_vmic2.00_10000.0_20000.0_v0.fits",
    )
    official_names = officialmain_files or names
    wave, korg_modes = load_korg_modes(root, names)
    official_wave, official_modes = load_korg_modes(root, official_names)
    if wave.shape != official_wave.shape or not np.allclose(
        wave, official_wave, rtol=0.0, atol=1e-8
    ):
        raise ValueError("Current and official-main Korg wavelength grids differ")

    if synthe_file is None:
        synthe_file = (
            "at12_v2026_feh+0.00_afe+0.0_t05750g4.50.spec"
            if synthe_root is not None
            else "synthe2025_exp/at12_feh+0.00_afe+0.0_t05750g4.50.spec"
        )
    synthe_base = Path(synthe_root) if synthe_root is not None else root
    synthe = Table.read(
        synthe_base / synthe_file,
        format="ascii",
        names=["wave", "flux", "cont"],
    )
    synthe_wave = np.asarray(synthe["wave"])
    # Match the original workflow exactly. F_nu and F_lambda are convolved
    # independently; normalized SYNTHE is broadened F_nu divided by the
    # original continuum.
    synthe_input_flux = np.asarray(synthe["flux"])
    synthe_fnu = convolve_to_R(synthe_wave, synthe_input_flux, R=100_000.0)
    synthe_flambda_input = synthe_input_flux * (2.998e18 / synthe_wave**2)
    synthe_flambda = convolve_to_R(synthe_wave, synthe_flambda_input, R=100_000.0)
    synthe_normalized = synthe_fnu / np.asarray(synthe["cont"])

    modes = {}
    for key, synthe_native in (
        ("normalized", synthe_normalized),
        ("fnu", synthe_fnu),
        ("flambda", synthe_flambda),
    ):
        synthe_on_korg_grid = np.interp(wave, synthe_wave, synthe_native)
        korg = korg_modes[key]
        korg_official = official_modes[key]
        modes[key] = (
            synthe_on_korg_grid,
            korg,
            korg_official,
            synthe_on_korg_grid / korg,
            synthe_on_korg_grid / korg_official,
        )
    return wave / 10_000.0, modes


def load_series(
    root: Path,
    synthe_root: Path | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Backward-compatible normalized-series loader."""
    wave, modes = load_flux_modes(root, synthe_root=synthe_root)
    normalized = modes["normalized"]
    return wave, normalized[0], normalized[1], normalized[3]


def make_html(arrays: list[str], *, float64: bool, plotly_url: str) -> str:
    # JSON quoting is used even for fixed strings so custom URLs cannot break the page.
    dtype = "Float64Array" if float64 else "Float32Array"
    encoded = json.dumps(arrays, separators=(",", ":"))
    src = json.dumps(plotly_url)
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Spectrum comparison</title>
<script src={src}></script>
<style>html,body,#plot{{width:100%;height:100%;margin:0}} body{{min-height:600px}}</style>
</head><body><div id="plot"></div><script>
const encoded = {encoded};
function decode(s) {{
  const raw = atob(s), bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i);
  return new {dtype}(bytes.buffer);
}}
const [wave, synthe, korg, ratio] = encoded.map(decode);
const data = [
  {{x:wave,y:synthe,type:'scattergl',mode:'lines',name:'SYNTHE',opacity:0.6,
    line:{{color:'rgb(0,0,0)',width:1}},xaxis:'x',yaxis:'y'}},
  {{x:wave,y:korg,type:'scattergl',mode:'lines',name:'Korg',opacity:0.6,
    line:{{color:'rgb(255,0,0)',width:1}},xaxis:'x',yaxis:'y'}},
  {{x:wave,y:ratio,type:'scattergl',mode:'lines',showlegend:false,
    line:{{color:'black',width:1}},xaxis:'x2',yaxis:'y2'}}
];
const layout = {{template:'plotly_white',height:600,dragmode:'zoom',
  margin:{{l:70,r:25,t:25,b:55}},
  xaxis:{{domain:[0,1],anchor:'y',matches:'x2',showticklabels:false}},
  yaxis:{{domain:[0.44,1],title:'Normalized flux'}},
  xaxis2:{{domain:[0,1],anchor:'y2',title:'Wavelength'}},
  yaxis2:{{domain:[0,0.36],title:'SYNTHE / Korg'}}}};
Plotly.newPlot('plot', data, layout, {{responsive:true,scrollZoom:true}});
</script></body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=Path("."))
    parser.add_argument("--synthe-root", type=Path)
    parser.add_argument("--output", type=Path, default=Path("shared-spectrum.html"))
    parser.add_argument("--float64", action="store_true", help="Preserve 64-bit plot arrays")
    parser.add_argument("--plotly-url", default=DEFAULT_PLOTLY_URL)
    args = parser.parse_args()

    series = load_series(args.data_root, args.synthe_root)
    arrays = [encoded_array(values, float64=args.float64) for values in series]
    args.output.write_text(
        make_html(arrays, float64=args.float64, plotly_url=args.plotly_url),
        encoding="utf-8",
    )
    print(f"Wrote {args.output} ({args.output.stat().st_size / 1_000_000:.1f} MB)")


if __name__ == "__main__":
    main()
