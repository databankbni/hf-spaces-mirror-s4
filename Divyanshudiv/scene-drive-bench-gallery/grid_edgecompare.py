"""Static description of the multicontrol_edgecompare_grid on the HF dataset.

Mirrors run_multicontrol_edgecompare_grid.py:
    multicontrol_edgecompare_grid/<input>/<row>/<etype>/<input>_<row>_<etype>.mp4  (output)
    multicontrol_edgecompare_grid/_edges/<input>_<etype>_edge.mp4                  (edge used)
    multicontrol_edgecompare_grid/_masks/<input>/<row>_mask.mp4                    (mask, masked rows)
    cosmos_test/_inputs/<input>_rgb.mp4                                            (rgb input, reused)

Compares the TWO edge types (columns) under the cosmos cookbook's per-edit
control weights (which depend on the ROW, not the column):
    hybrid : Canny + road_line/sign outline
    semseg : full semseg coverage, Canny-thin lines

Per-row cookbook recipe (guidance 3):
    weather    -> Lighting   : edge 1.0 + vis 0.2
    background -> Background  : edge 1.0 + seg 0.4 (mask) + vis 0.6
    Building   -> Color       : edge 1.0
    car color  -> Color       : edge 1.0
"""

GRID = "edgecompare"                 # note-id namespace + route key
TITLE = "Edge-type comparison (cookbook weights)"
ROOT = "multicontrol_edgecompare_grid"

DATASET = "Divyanshudiv/SceneDriveBench"
BASE = f"https://huggingface.co/datasets/{DATASET}/resolve/main"

INPUTS = ["sunny"]                   # runner default; widen if you run more
ROWS = ["weather", "background", "Building", "car color"]

# Per-row cookbook recipe label (shown under the row's prompt).
_RECIPE_LABEL = {
    "weather":    "Lighting · edge 1.0 + vis 0.2",
    "background": "Background · edge 1.0 + seg 0.4 (mask) + vis 0.6",
    "Building":   "Color · edge 1.0",
    "car color":  "Color · edge 1.0",
}
# Only the background recipe uses a mask.
_MASKED_ROWS = {"background"}

# Columns are the two edge types. Tuple shape matches the app:
#   (slug, label, model, steps, masked)  — masked here is overridden per-row via
#   is_masked(); model/steps are display-only (all 2b · 35).
COLUMNS = [
    ("hybrid", "Hybrid edge (Canny + road/sign)", "2b", 35, False),
    ("semseg", "Full-semseg edge (Canny-thin)",   "2b", 35, False),
]

ROW_LABEL = {
    "weather": "Weather", "background": "Background",
    "Building": "Building", "car color": "Car colour",
}


def is_masked(row: str) -> bool:
    return row in _MASKED_ROWS


def cell_name(inp: str, row: str, etype: str) -> str:
    return f"{inp}_{row}_{etype}"


def cell_id(inp: str, row: str, etype: str) -> str:
    return f"{inp}/{row}/{etype}"


def output_url(inp: str, row: str, etype: str) -> str:
    n = cell_name(inp, row, etype)
    return f"{BASE}/{ROOT}/{inp}/{row}/{etype}/{n}.mp4"


def edge_url(inp: str, row: str, etype: str) -> str:
    # The edge is per (input, edge-type), shared across rows.
    return f"{BASE}/{ROOT}/_edges/{inp}_{etype}_edge.mp4"


def rgb_url(inp: str) -> str:
    return f"{BASE}/cosmos_test/_inputs/{inp}_rgb.mp4"


def mask_url(inp: str, row: str) -> str:
    return f"{BASE}/{ROOT}/_masks/{inp}/{row}_mask.mp4"


# ── prompts: reuse the same per-(input/row) prompts as the cosmos_test grid ──
import grid as _base  # noqa: E402


def _key(inp: str, row: str) -> str:
    # grid.PROMPTS_BY_ROW keys use underscores ("car_color"); our ROWS use spaces.
    return f"{inp}/{row.replace(' ', '_')}"


def prompt_for(inp: str, row: str) -> str:
    base = _base.PROMPTS_BY_ROW.get(_key(inp, row), "")
    recipe = _RECIPE_LABEL.get(row, "")
    return (base + (f"\n\n[recipe] {recipe}" if recipe else "")) if base else recipe


def negative_for(inp: str, row: str) -> str:
    return _base.NEGATIVES_BY_ROW.get(_key(inp, row), "")
