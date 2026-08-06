"""Static description of the edge_threshold_grid on the HF dataset.

Mirrors run_edge_threshold_grid.py:
    edge_threshold_grid/<input>/<row>/<col>/<input>_<row>_<col>.mp4   (output)
    edge_threshold_grid/<input>/<row>/<col>/<...>_control_edge.mp4    (the weighted edge actually used)
    edge_threshold_grid/_edges/<input>/edge_bg<bg>_rm<rm>.mp4         (weighted edge, per bg/rm)
    edge_threshold_grid/_masks/<input>/<row>_mask.mp4                 (mask, if masked)
    cosmos_test/_inputs/<input>_rgb.mp4                               (rgb input, reused)

Hypothesis under test: background edge control can be loose; road markers and
traffic signs must be precise. So each column uses a single edge video whose
intensity = control strength PER semantic region (background = bg threshold,
precise classes = roadmarker threshold).
"""

GRID = "edge"                       # note-id namespace + route
TITLE = "Edge-threshold grid"
ROOT = "edge_threshold_grid"

DATASET = "Divyanshudiv/SceneDriveBench"
BASE = f"https://huggingface.co/datasets/{DATASET}/resolve/main"

INPUTS = ["sunny", "rainy"]
ROWS = ["weather", "Building"]      # background + car_color were skipped

# (bg, rm) threshold pairs, in column order.
_PAIRS = [(0.1, 0.5), (0.1, 1.0), (0.5, 1.0)]


def _fmt(x: float) -> str:
    return f"{x:g}"


def _cols():
    cols = []
    for bg, rm in _PAIRS:
        cols.append((f"distilled_step4_bg{_fmt(bg)}_rm{_fmt(rm)}",
                     f"Distilled · bg={_fmt(bg)} rm={_fmt(rm)}", "distilled", 4, False))
    for bg, rm in _PAIRS:
        cols.append((f"2b_step35_bg{_fmt(bg)}_rm{_fmt(rm)}",
                     f"2B·35 · bg={_fmt(bg)} rm={_fmt(rm)}", "2b", 35, False))
    for bg, rm in _PAIRS:
        cols.append((f"2b_step35_masked_bg{_fmt(bg)}_rm{_fmt(rm)}",
                     f"2B·35 masked · bg={_fmt(bg)} rm={_fmt(rm)}", "2b", 35, True))
    return cols


# (col slug, human label, model, steps, masked)
COLUMNS = _cols()

ROW_LABEL = {"weather": "Weather", "Building": "Building"}


def cell_name(inp: str, row: str, col: str) -> str:
    return f"{inp}_{row}_{col}"


def cell_id(inp: str, row: str, col: str) -> str:
    return f"{inp}/{row}/{col}"


def output_url(inp: str, row: str, col: str) -> str:
    n = cell_name(inp, row, col)
    return f"{BASE}/{ROOT}/{inp}/{row}/{col}/{n}.mp4"


def edge_url(inp: str, row: str, col: str) -> str:
    # The exact weighted edge used by the cell (saved alongside the output).
    n = cell_name(inp, row, col)
    return f"{BASE}/{ROOT}/{inp}/{row}/{col}/{n}_control_edge.mp4"


def rgb_url(inp: str) -> str:
    # RGB input is the same source video; it lives under cosmos_test/_inputs/.
    return f"{BASE}/cosmos_test/_inputs/{inp}_rgb.mp4"


def mask_url(inp: str, row: str) -> str:
    return f"{BASE}/{ROOT}/_masks/{inp}/{row}_mask.mp4"


# ── prompts: reuse the same per-(input/row) prompts as the cosmos_test grid ──
import grid as _base  # noqa: E402


def prompt_for(inp: str, row: str) -> str:
    return _base.PROMPTS_BY_ROW.get(f"{inp}/{row}", "")


def negative_for(inp: str, row: str) -> str:
    return _base.NEGATIVES_BY_ROW.get(f"{inp}/{row}", "")
