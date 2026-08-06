"""Static description of the multicontrol_sdg_grid on the HF dataset.

Mirrors run_multicontrol_sdg_grid.py (CARLA-SDG augmentation recipe):
    multicontrol_sdg_grid/<input>/<row>/<col>/<input>_<row>_<col>.mp4        (output)
    multicontrol_sdg_grid/<input>/<row>/<col>/<...>_control_edge.mp4         (edge, if used)
    multicontrol_sdg_grid/<input>/<row>/<col>/<...>_control_depth.mp4        (depth, if used)
    multicontrol_sdg_grid/<input>/<row>/<col>/<...>_control_seg.mp4          (seg, if used)
    multicontrol_sdg_grid/<input>/<row>/<col>/<...>_control_vis.mp4          (vis, if used)
    multicontrol_sdg_grid/_edges/<input>_edge.mp4                            (edge, per input)
    multicontrol_sdg_grid/_masks/<input>/<row>_mask.mp4                      (mask, masked cols)
    cosmos_test/_inputs/<input>_rgb.mp4                                      (rgb input, reused)

Compares the control MODALITIES the CARLA-SDG recipe supports — edge / depth /
seg individually, and all three combined (multicontrol) — with and without a
segmentation mask where a mask is meaningful:

    edge        edge 1.0
    depth       depth 1.0
    seg         seg 1.0
    seg_mask    seg 1.0 + mask
    multi       edge 1.0 + depth 0.5 + seg 1.0 + vis 0.5
    multi_mask  same, with the mask on the seg control

Weights come from the cosmos-transfer2.5 repo's own multicontrol defaults
(docs/inference.md); single controls use the CARLA-SDG page's control_weight 1.0.

Unlike the other tabs, columns here use DIFFERENT modalities, so each cell shows
only the controls it actually used (via the app's input_videos() hook) — a
depth-only cell never displays an edge control.
"""

GRID = "sdg"                         # note-id namespace + route key
TITLE = "CARLA-SDG control modalities (edge / depth / seg / multi)"
ROOT = "multicontrol_sdg_grid"

DATASET = "Divyanshudiv/SceneDriveBench"
BASE = f"https://huggingface.co/datasets/{DATASET}/resolve/main"

INPUTS = ["sunny", "rainy"]
ROWS = ["weather"]                   # runner default (the photoreal-SDG intent)

# (slug, label, w_edge, w_depth, w_seg, w_vis, seg_masked) — mirrors
# run_multicontrol_sdg_grid.COLUMNS exactly. Kept as literals (not imported) so
# the Space has no dependency on the scripts/ tree.
_COLS = [
    ("edge",       "Edge 1.0",                  1.0,  None, None, None, False),
    ("depth",      "Depth 1.0",                 None, 1.0,  None, None, False),
    ("seg",        "Seg 1.0",                   None, None, 1.0,  None, False),
    ("seg_mask",   "Seg 1.0 + mask",            None, None, 1.0,  None, True),
    ("multi",      "Multi e1.0 d0.5 s1.0 v0.5", 1.0,  0.5,  1.0,  0.5,  False),
    ("multi_mask", "Multi + seg mask",          1.0,  0.5,  1.0,  0.5,  True),
]

_BY_SLUG = {c[0]: c for c in _COLS}

# The app's column tuple: (slug, label, model, steps, masked). All cells are
# 2b · 35 steps; `masked` is refined per-column by is_masked().
COLUMNS = [(slug, label, "2b", 35, masked)
           for slug, label, _e, _d, _s, _v, masked in _COLS]

ROW_LABEL = {"weather": "Weather", "background": "Background",
             "Building": "Building", "car color": "Car colour"}

# Human-readable recipe line appended to each row's prompt.
_RECIPE_NOTE = ("CARLA-SDG augmentation · single controls at weight 1.0; "
                "multicontrol = edge 1.0 + depth 0.5 + seg 1.0 + vis 0.5 "
                "(cosmos-transfer2.5 docs/inference.md defaults) · guidance 3")


def _row_seg(row: str) -> str:
    """Path segment for the row (underscored, matching the on-disk layout)."""
    return row.replace(" ", "_")


def is_masked(row: str, slug: str | None = None) -> bool:
    """Masking is a property of the COLUMN here, not the row."""
    if slug is None:
        return False
    return _BY_SLUG[slug][6]


def cell_name(inp: str, row: str, slug: str) -> str:
    return f"{inp}_{_row_seg(row)}_{slug}"


def cell_id(inp: str, row: str, slug: str) -> str:
    return f"{inp}/{row}/{slug}"


def _cell_dir(inp: str, row: str, slug: str) -> str:
    return f"{BASE}/{ROOT}/{inp}/{_row_seg(row)}/{slug}"


def output_url(inp: str, row: str, slug: str) -> str:
    return f"{_cell_dir(inp, row, slug)}/{cell_name(inp, row, slug)}.mp4"


def _control_url(inp: str, row: str, slug: str, mod: str) -> str:
    """The exact control video Cosmos consumed, saved beside the output."""
    return f"{_cell_dir(inp, row, slug)}/{cell_name(inp, row, slug)}_control_{mod}.mp4"


def edge_url(inp: str, row: str, slug: str) -> str:
    # Kept for interface compatibility; the shared per-input edge control.
    return f"{BASE}/{ROOT}/_edges/{inp}_edge.mp4"


def rgb_url(inp: str) -> str:
    return f"{BASE}/cosmos_test/_inputs/{inp}_rgb.mp4"


def mask_url(inp: str, row: str) -> str:
    return f"{BASE}/{ROOT}/_masks/{inp}/{_row_seg(row)}_mask.mp4"


def input_videos(inp: str, row: str, slug: str) -> list[tuple[str, str]]:
    """(url, label) for exactly the controls this column used.

    Each cell shows RGB plus only its own modalities, read from the per-cell
    `*_control_<mod>.mp4` the runner saved — so what's displayed is what Cosmos
    actually consumed. `vis` has no control_path (it's derived from the input
    video), so it's shown only when the run wrote one.
    """
    _slug, _label, w_edge, w_depth, w_seg, w_vis, masked = _BY_SLUG[slug]
    vids: list[tuple[str, str]] = [(rgb_url(inp), "RGB input")]
    if w_edge is not None:
        vids.append((_control_url(inp, row, slug, "edge"), f"Edge {w_edge:g}"))
    if w_depth is not None:
        vids.append((_control_url(inp, row, slug, "depth"), f"Depth {w_depth:g}"))
    if w_seg is not None:
        label = f"Seg {w_seg:g}" + (" (masked)" if masked else "")
        vids.append((_control_url(inp, row, slug, "seg"), label))
    if w_vis is not None:
        vids.append((_control_url(inp, row, slug, "vis"), f"Vis {w_vis:g}"))
    if masked:
        vids.append((mask_url(inp, row), "Mask"))
    return vids


# ── prompts: reuse the same per-(input/row) prompts as the cosmos_test grid ──
import grid as _base  # noqa: E402


def _key(inp: str, row: str) -> str:
    # grid.PROMPTS_BY_ROW keys use underscores ("car_color"); our ROWS use spaces.
    return f"{inp}/{row.replace(' ', '_')}"


def prompt_for(inp: str, row: str) -> str:
    base = _base.PROMPTS_BY_ROW.get(_key(inp, row), "")
    return (base + f"\n\n[recipe] {_RECIPE_NOTE}") if base else _RECIPE_NOTE


def negative_for(inp: str, row: str) -> str:
    return _base.NEGATIVES_BY_ROW.get(_key(inp, row), "")
