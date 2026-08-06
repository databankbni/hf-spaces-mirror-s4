"""Static description of the multicontrol_sweep_grid on the HF dataset.

Mirrors run_multicontrol_sweep_grid.py — the control-WEIGHT sweep (hybrid edge):
    multicontrol_sweep_grid/<input>/<slug>/<input>_<slug>.mp4                (output)
    multicontrol_sweep_grid/<input>/<slug>/<...>_control_{edge,depth,seg,vis}.mp4
    multicontrol_sweep_grid/_edges/<input>_hybrid_edge.mp4                   (hybrid edge)
    multicontrol_sweep_grid/_masks/<input>/weather_mask.mp4                  (mask, masked cells)
    cosmos_test/_inputs/<input>_rgb.mp4                                      (rgb input, reused)

NOTE the layout has NO row segment — a cell is just <input>/<slug>, where slug
encodes the weights (e.g. e1_d0.2_s1_v0.2_g3, +_mask when masked). The app
renders rows x columns, so we use the SWEEP AXIS as the row (edge / depth / seg /
vis / mask / guidance / interaction) and that axis's configs as its columns. Each
row is then exactly one sensitivity curve, which is how an OFAT sweep wants to be
read. The row is a display grouping only: the *_url helpers ignore it.

BASELINE: edge 1.0 + depth 0.2 + seg 1.0 + vis 0.2, guidance 3, no mask.
All weights are <= 1.0 (Cosmos validates control_weight le=1). A weight of 0
omits that control entirely, so those cells legitimately have fewer control
videos — input_videos() reflects that per cell.
"""

GRID = "sweep"                       # note-id namespace + route key
TITLE = "Multicontrol weight sweep (hybrid edge)"
ROOT = "multicontrol_sweep_grid"

DATASET = "Divyanshudiv/SceneDriveBench"
BASE = f"https://huggingface.co/datasets/{DATASET}/resolve/main"

INPUTS = ["sunny", "rainy"]

# The prompt row every cell actually used (for the prompt text + mask path).
PROMPT_ROW = "weather"

BASE_EDGE, BASE_DEPTH, BASE_SEG, BASE_VIS = 1.0, 0.2, 1.0, 0.2
BASE_GUIDANCE = 3


def _slug(e: float, d: float, s: float, v: float, g: int, mask: bool) -> str:
    out = f"e{e:g}_d{d:g}_s{s:g}_v{v:g}_g{g:g}"
    return out + ("_mask" if mask else "")


# (weights) for each config, grouped by the sweep axis that produced it. Mirrors
# run_multicontrol_sweep_grid.build_configs() after de-duplication: a config is
# listed under the FIRST axis that generated it, so the baseline owns itself and
# the edge x vis interaction only lists its genuinely new (edge 0.2) cells.
#   axis -> list of (w_edge, w_depth, w_seg, w_vis, guidance, masked)
_AXES: dict[str, list[tuple]] = {
    "baseline": [
        (1.0, 0.2, 1.0, 0.2, 3, False),
    ],
    "edge": [
        (0.2, 0.2, 1.0, 0.2, 3, False),
        (0.5, 0.2, 1.0, 0.2, 3, False),
        (0.8, 0.2, 1.0, 0.2, 3, False),
    ],
    "depth": [
        (1.0, 0.0, 1.0, 0.2, 3, False),
        (1.0, 0.1, 1.0, 0.2, 3, False),
        (1.0, 0.5, 1.0, 0.2, 3, False),
    ],
    "seg": [
        (1.0, 0.2, 0.0, 0.2, 3, False),
        (1.0, 0.2, 0.4, 0.2, 3, False),
        (1.0, 0.2, 0.7, 0.2, 3, False),
    ],
    "vis": [
        (1.0, 0.2, 1.0, 0.0, 3, False),
        (1.0, 0.2, 1.0, 0.1, 3, False),
        (1.0, 0.2, 1.0, 0.3, 3, False),
    ],
    "guidance": [
        (1.0, 0.2, 1.0, 0.2, 7, False),
    ],
    "mask": [
        (1.0, 0.2, 0.4, 0.2, 3, True),
        (1.0, 0.2, 1.0, 0.2, 3, True),
    ],
    "interaction": [
        (0.2, 0.2, 1.0, 0.0, 3, False),
        (0.2, 0.2, 1.0, 0.1, 3, False),
        (0.2, 0.2, 1.0, 0.3, 3, False),
    ],
}

ROWS = list(_AXES)

ROW_LABEL = {
    "baseline":    "Baseline  (edge 1 · depth 0.2 · seg 1 · vis 0.2 · g3)",
    "edge":        "Edge weight  (0.2 → 1.0)",
    "depth":       "Depth weight  (0 → 0.5)",
    "seg":         "Seg weight  (0 → 1.0)",
    "vis":         "Vis weight  (0 → 0.3;  >0.3 blurs)",
    "guidance":    "Guidance  (3 vs 7)",
    "mask":        "Seg mask  (on, at seg 0.4 and 1.0)",
    "interaction": "Edge × vis  (edge 0.2 × vis 0/0.1/0.3)",
}

# Every config keyed by slug, for the per-cell control lookup.
_BY_SLUG: dict[str, tuple] = {
    _slug(*cfg): cfg for cfgs in _AXES.values() for cfg in cfgs
}

# The app's column tuple: (slug, label, model, steps, masked). COLUMNS is the
# union of every axis's configs; _cols_for_row() narrows it per row.
_ALL = [(slug, cfg) for cfgs in _AXES.values() for cfg in cfgs
        for slug in (_slug(*cfg),)]


def _label(cfg: tuple) -> str:
    e, d, s, v, g, m = cfg
    parts = [f"{n} {w:g}" for n, w in (("edge", e), ("depth", d),
                                       ("seg", s), ("vis", v)) if w > 0]
    if m:
        parts.append("mask")
    return f"{' + '.join(parts)} · g{g:g}"


COLUMNS = [(slug, _label(cfg), "2b", 35, cfg[5]) for slug, cfg in _ALL]

# Which columns belong to which row (axis) — the app renders every column for
# every row by default, so we filter via the columns_for_row() hook.
_ROW_COLS = {axis: [_slug(*cfg) for cfg in cfgs] for axis, cfgs in _AXES.items()}


def columns_for_row(row: str) -> list[tuple]:
    """Only this axis's configs are columns of this row."""
    want = set(_ROW_COLS.get(row, []))
    return [c for c in COLUMNS if c[0] in want]


def is_masked(row: str, slug: str | None = None) -> bool:
    if slug is None:
        return False
    return _BY_SLUG[slug][5]


def cell_id(inp: str, row: str, slug: str) -> str:
    # The row is a display grouping; the cell is identified by input + slug.
    return f"{inp}/{slug}"


def cell_name(inp: str, row: str, slug: str) -> str:
    return f"{inp}_{slug}"


def _cell_dir(inp: str, slug: str) -> str:
    return f"{BASE}/{ROOT}/{inp}/{slug}"


def output_url(inp: str, row: str, slug: str) -> str:
    return f"{_cell_dir(inp, slug)}/{inp}_{slug}.mp4"


def _control_url(inp: str, slug: str, mod: str) -> str:
    return f"{_cell_dir(inp, slug)}/{inp}_{slug}_control_{mod}.mp4"


def edge_url(inp: str, row: str, slug: str) -> str:
    # Interface compatibility; the shared per-input HYBRID edge.
    return f"{BASE}/{ROOT}/_edges/{inp}_hybrid_edge.mp4"


def rgb_url(inp: str) -> str:
    return f"{BASE}/cosmos_test/_inputs/{inp}_rgb.mp4"


def mask_url(inp: str, row: str) -> str:
    return f"{BASE}/{ROOT}/_masks/{inp}/{PROMPT_ROW}_mask.mp4"


def input_videos(inp: str, row: str, slug: str) -> list[tuple[str, str]]:
    """(url, label) for exactly the controls this config used.

    A zero weight omits the control from the spec, so the runner writes no
    control video for it — showing one would misrepresent the cell.
    """
    e, d, s, v, g, masked = _BY_SLUG[slug]
    vids = [(rgb_url(inp), "RGB input")]
    if e > 0:
        vids.append((_control_url(inp, slug, "edge"), f"Edge {e:g}"))
    if d > 0:
        vids.append((_control_url(inp, slug, "depth"), f"Depth {d:g}"))
    if s > 0:
        vids.append((_control_url(inp, slug, "seg"),
                     f"Seg {s:g}" + (" (masked)" if masked else "")))
    if v > 0:
        vids.append((_control_url(inp, slug, "vis"), f"Vis {v:g}"))
    if masked:
        vids.append((mask_url(inp, row), "Mask"))
    return vids


# ── prompts: every cell uses the same (input, weather) prompt ──
import grid as _base  # noqa: E402

_NOTE = ("Control-weight sweep · hybrid edge · baseline "
         "edge 1.0 + depth 0.2 + seg 1.0 + vis 0.2, guidance 3. "
         "One factor varied at a time; a weight of 0 omits that control. "
         "All weights <= 1.0 (Cosmos caps control_weight at 1).")


def prompt_for(inp: str, row: str) -> str:
    base = _base.PROMPTS_BY_ROW.get(f"{inp}/{PROMPT_ROW}", "")
    return (base + f"\n\n[sweep] {_NOTE}") if base else _NOTE


def negative_for(inp: str, row: str) -> str:
    return _base.NEGATIVES_BY_ROW.get(f"{inp}/{PROMPT_ROW}", "")
