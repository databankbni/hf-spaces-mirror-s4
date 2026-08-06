---
title: Interactive Spectral Comparisons
emoji: 🔭
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 7860
suggested_hardware: cpu-basic
pinned: false
license: mit
short_description: Interactive Viewer for Synthetic Spectra
---

# Interactive spectra: practical options

## Rebuild and deployment workflow

Scientific preprocessing and web serving are separate. When model files are
added or updated, rebuild the prepared data with:

```bash
.venv/bin/python prepare_data.py \
  --data-root /Users/pcargile/Astro/cwc \
  --synthe-root /Users/pcargile/Astro/atlas12/atlas12f90/grid/modcomp/grid_v2026 \
  --output data/prepared
```

The command hashes every source file and rebuilds only spectra whose inputs or
processing version changed. Use `--only cool-giant` while iterating on one
catalog entry, or `--force` to intentionally regenerate selected products.
Each prepared entry contains source hashes, processing-version provenance, and
atomic NumPy array files. `manifest.json` is written only after a successful
run.

The deployed application has no Astropy dependency and never reads the raw
FITS or ASCII models. Run it locally from prepared data with:

```bash
.venv/bin/python app.py --prepared-data data/prepared
```

Build and test the same single-worker image used by Hugging Face:

```bash
docker build -t interactive-spectra .
docker run --rm -p 7860:7860 interactive-spectra
```

Open <http://127.0.0.1:7860>; the health endpoint is
<http://127.0.0.1:7860/healthz>. The Docker image runs one Gunicorn worker with
four request threads. Hugging Face reads the metadata at the top of this file
and exposes the same port.

## Dynamic local viewer (recommended)

The Plotly-Resampler application keeps the full arrays in Python and sends at
most 4,000 samples per trace to the browser for the current wavelength range.
As the user zooms or pans, Dash requests a newly aggregated view. Once a view
contains fewer than 4,000 original samples, those original samples are shown.
Zooming is restricted to wavelength; both y-axis ranges are recalculated from
the full-resolution data in the visible interval after every zoom or pan.

The displayed wavelength unit is microns. The latest SYNTHE spectrum is convolved to
`R=100,000` before continuum normalization, matching `mkinteractive.py`.
The residual panel compares SYNTHE against both Korg variants and uses nested
tolerance bands around unity: green for ±1%, amber for ±5%, and red for ±10%.
The official-main Korg pair starts hidden. Each Korg legend item toggles its
spectrum and matching residual line together.

The navigation toolbar includes browser-session Back and Forward history, a
full-spectrum reset, common spectral-feature shortcuts, and a dropdown with
the complete feature catalog. Manual and preset zooms share one history.

A session-persistent three-way control switches among normalized flux,
`F_nu`, and `F_lambda`. Each representation has independently prepared
full-resolution SYNTHE, current Korg, official-main Korg, and ratio arrays;
switching modes does not alter the wavelength zoom history.

The spectrum catalog contains seven dwarf and giant comparisons spanning
3000–10250 K and metallicities of 0.0 and −2.0. The selector keeps the current
wavelength range and flux representation when changing spectra.

Create the isolated environment once:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Run the viewer locally:

```bash
.venv/bin/python app.py --prepared-data data/prepared
```

Then open <http://127.0.0.1:8050>. Stop it with `Ctrl-C`. Use
`--max-samples 2000` for lighter browser updates or `--max-samples 8000` for
more initially displayed detail. Override the annotation with `--title` when
generating another comparison. The default host accepts connections only from
this computer; a later deployment can bind to another interface.

The original Plotly page is large because it contains 1,340,317 samples and
serializes the wavelength coordinate once for every trace.  In
`testplot.html`, six 64-bit arrays occupy 100.5 MB.  Loading Plotly from its CDN
is already enabled, so changing `include_plotlyjs` cannot materially improve
the file size.

## Recommended first experiment

`make_shared_plotly.py` produces the same two-panel plot while:

- embedding the wavelength array only once and sharing it among the traces;
- converting plot data to 32-bit floats (adequate at this wavelength sampling);
- using WebGL traces for smoother interaction with a million-plus points; and
- omitting all intermediate convolved arrays, which the original plot never
  displays.

The scaling matches the original workflow: the SYNTHE spectrum is
continuum-normalized as `flux / cont`, while Korg's input `flux` column is
already normalized and is plotted directly.

Run it from the directory containing the original data:

```bash
python /Users/pcargile/Astro/ai/codex/interactivespectra/make_shared_plotly.py \
  --data-root /Users/pcargile/Astro/cwc \
  --synthe-root /Users/pcargile/Astro/atlas12/atlas12f90/grid/modcomp/grid_v2026 \
  --output shared-spectrum.html
```

The result is a single shareable HTML file. It loads the Plotly JavaScript
library from the internet; pass `--plotly-url` to pin another hosted copy.

Float32 wavelength precision at 2 microns corresponds to about 0.001 Angstrom.
That is smaller than the sampling in these files, but verify this choice if a
future dataset has materially finer sampling. Use `--float64` when exact
64-bit coordinates are important; it will roughly double the embedded data.

## Alternatives and their tradeoffs

| Approach | Small download | Fully standalone | Full-resolution zoom | Notes |
|---|---:|---:|---:|---|
| Shared-array Plotly (this prototype) | Moderate | Yes* | Yes | Least change from the current workflow |
| Pre-downsampled Plotly/uPlot | Excellent | Yes* | No | Best if collaborators do not need line-level detail |
| Plotly-Resampler or Datashader/Bokeh server | Excellent initially | No | Yes | Fetches only the points needed for the current viewport; best scalable design |
| Static HTML plus tiled binary data | Excellent initially | No (a folder/site) | Yes | Most engineering, but deploys to any static web host |

\* The data and application are in one HTML file, but the default JavaScript
library is fetched from Plotly's CDN. It can be vendored for offline use.

Changing only the plotting library does not solve the fundamental payload
problem: Bokeh, Vega, and similar standalone documents must still ship the
underlying samples. The major choices are therefore to encode the same data
more efficiently, reduce it, or serve it progressively as the user zooms.
