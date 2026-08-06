"""Static description of the multicontrol_cookbook_grid on the HF dataset.

Mirrors run_multicontrol_cookbook_grid.py:
    multicontrol_cookbook_grid/<input>/<row>/<recipe>/<input>_<row>_<recipe>.mp4  (output)
    multicontrol_cookbook_grid/<input>/<row>/<recipe>/<...>_control_edge.mp4      (edge used)
    multicontrol_cookbook_grid/<input>/<row>/<recipe>/<...>_control_seg.mp4       (seg, masked rows)
    multicontrol_cookbook_grid/<input>/<row>/<recipe>/<...>_control_vis.mp4       (vis, some recipes)
    multicontrol_cookbook_grid/_edges/<input>_edge.mp4                            (edge, per input)
    multicontrol_cookbook_grid/_masks/<input>/background_mask.mp4                 (mask, masked rows)
    cosmos_test/_inputs/<input>_rgb.mp4                                           (rgb input, reused)

MULTI-control grid: one recipe column per row, following the cosmos cookbook's
per-edit control weights (guidance = 3):
    weather    -> Lighting   (recipe "lighting")  : edge 1.0 + vis 0.2
    background -> Background  (recipe "background") : edge 1.0 + seg 0.4 (mask) + vis 0.6
    Building   -> Color       (recipe "color")     : edge 1.0
    car color  -> Color       (recipe "color")     : edge 1.0

Unlike the edge-type comparison grid, each row here has a SINGLE column (the
recipe the cookbook prescribes for that edit), and the path segment for that
column changes by row. The app iterates a fixed COLUMNS list and passes the
column slug through to the *_url helpers, so we expose one logical column
("recipe") and resolve the real path segment per row via _recipe(row).
"""

GRID = "cookbook"                    # note-id namespace + route key
TITLE = "Multi-control cookbook recipes"
ROOT = "multicontrol_cookbook_grid"

DATASET = "Divyanshudiv/SceneDriveBench"
BASE = f"https://huggingface.co/datasets/{DATASET}/resolve/main"

INPUTS = ["sunny", "rainy"]          # runner ran both
ROWS = ["weather", "background", "Building", "car color"]

# row -> (recipe path segment, human recipe label).
_RECIPE = {
    "weather":    ("lighting",   "Lighting · edge 1.0 + vis 0.2"),
    "background": ("background",  "Background · edge 1.0 + seg 0.4 (mask) + vis 0.6"),
    "Building":   ("color",       "Color · edge 1.0"),
    "car color":  ("color",       "Color · edge 1.0"),
}
# Only the background recipe uses a mask.
_MASKED_ROWS = {"background"}

# A single logical column (the per-row recipe). The app iterates COLUMNS and
# threads the slug to the *_url helpers; here the slug is a sentinel ("recipe")
# and the real path segment is resolved per row via _recipe(row).
#   (slug, label, model, steps, masked)
COLUMNS = [
    ("recipe", "Cookbook recipe", "2b", 35, False),
]

ROW_LABEL = {
    "weather": "Weather", "background": "Background",
    "Building": "Building", "car color": "Car colour",
}


def _recipe(row: str) -> str:
    return _RECIPE.get(row, ("color", ""))[0]


def _row_seg(row: str) -> str:
    """Path segment for the row (underscored to match the on-disk layout)."""
    return row.replace(" ", "_")


def is_masked(row: str) -> bool:
    return row in _MASKED_ROWS


def cell_name(inp: str, row: str, slug: str) -> str:
    # e.g. sunny_weather_lighting  (matches the runner's cell name)
    return f"{inp}_{_row_seg(row)}_{_recipe(row)}"


def cell_id(inp: str, row: str, slug: str) -> str:
    return f"{inp}/{row}/{_recipe(row)}"


def output_url(inp: str, row: str, slug: str) -> str:
    n = cell_name(inp, row, slug)
    return f"{BASE}/{ROOT}/{inp}/{_row_seg(row)}/{_recipe(row)}/{n}.mp4"


def edge_url(inp: str, row: str, slug: str) -> str:
    # The edge is per input, shared across rows.
    return f"{BASE}/{ROOT}/_edges/{inp}_edge.mp4"


def rgb_url(inp: str) -> str:
    return f"{BASE}/cosmos_test/_inputs/{inp}_rgb.mp4"


def mask_url(inp: str, row: str) -> str:
    return f"{BASE}/{ROOT}/_masks/{inp}/{_row_seg(row)}_mask.mp4"


# ── prompts: reuse the same per-(input/row) prompts as the cosmos_test grid ──
import grid as _base  # noqa: E402


def _key(inp: str, row: str) -> str:
    # grid.PROMPTS_BY_ROW keys use underscores ("car_color"); our ROWS use spaces.
    return f"{inp}/{row.replace(' ', '_')}"


def prompt_for(inp: str, row: str) -> str:
    base = _base.PROMPTS_BY_ROW.get(_key(inp, row), "")
    recipe = _RECIPE.get(row, ("", ""))[1]
    return (base + (f"\n\n[recipe] {recipe}" if recipe else "")) if base else recipe


def negative_for(inp: str, row: str) -> str:
    return _base.NEGATIVES_BY_ROW.get(_key(inp, row), "")
