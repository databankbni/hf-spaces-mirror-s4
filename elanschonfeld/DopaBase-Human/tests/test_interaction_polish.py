import ast
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
import sys

import numpy as np
import pandas as pd
import pytest

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.config.schema import ClusterGrouping
from exploreseq.callbacks import (
    PLOTLY_2D_CONFIG,
    PLOTLY_CONFIG,
    _add_neighborhood_lens_layers,
    _apply_2d_axis_ranges,
    _strip_shared_umap_chrome,
    _updated_2d_axis_ranges,
)
from exploreseq.explorer import _inject_family_anxa1


def _lens_js(source):
    """Pull the neighborhood-lens JS out of callbacks.py's jscallback."""
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "jscallback"):
            for kw in node.keywords:
                if (kw.arg == "_render_count"
                        and isinstance(kw.value, ast.Constant)):
                    return kw.value.value
    raise AssertionError("no _render_count jscallback found in callbacks.py")


def test_analysis_tabs_mount_once_and_remain_persistent():
    source = (APP / "exploreseq" / "layout.py").read_text()

    assert "_bottom_tab_slots = [" in source
    assert "_bottom_tab_loaded = set()" in source
    assert "def _mount_bottom_tab(index):" in source
    assert "_bottom_tab_slots[index].objects = [content]" in source
    assert "dynamic=False" in source
    assert "def _sync_bottom_tab_heights(active):" in source
    assert "slot.height = 0" in source
    assert 'slot.styles = {"overflow": "hidden"}' in source


def test_gene_color_guide_drops_global_mean_hmoe_summary():
    source = (APP / "exploreseq" / "callbacks.py").read_text()

    assert "Highest mean HMoE expression" not in source
    assert '"subtype_summary": (' not in source


def test_neighborhood_lens_is_plotly_native_and_hidden_at_rest():
    fig = {
        "data": [{
            "type": "scattergl",
            "x": np.array([0.0, 1.0]),
            "y": np.array([0.0, 1.0]),
            "marker": {"size": 2.0, "opacity": 0.7},
        }],
        "layout": {},
    }
    _add_neighborhood_lens_layers(fig, is_2d=True)

    assert len(fig["data"]) == 2
    assert fig["data"][1]["x"] == []
    assert fig["data"][1]["customdata"] == []
    assert fig["data"][1]["hoverinfo"] == "skip"
    assert fig["data"][1]["marker"]["line"]["width"] == 0
    assert "annotations" not in fig["layout"]

    # Idempotent: a second overlay at index 1 would demote the first to a dead
    # trace the browser-side lens (which addresses index 1) could never clear.
    _add_neighborhood_lens_layers(fig, is_2d=True)
    assert len(fig["data"]) == 2


def test_neighborhood_overlay_stays_pickable_when_the_base_trace_has_hover():
    # Plotly's GPU pick buffer has no per-trace opt-out: an overlay with
    # hoverinfo="skip" still occludes trace 0, so every highlighted cell became
    # a dead zone. Inheriting the base hovertemplate keeps them clickable.
    fig = {
        "data": [{
            "type": "scatter3d",
            "x": np.array([0.0, 1.0]),
            "y": np.array([0.0, 1.0]),
            "z": np.array([0.0, 1.0]),
            "marker": {"size": 2.0, "opacity": 0.7},
            "hovertemplate": "<b>Subtype:</b> %{customdata[0]}<extra></extra>",
        }],
        "layout": {},
    }
    _add_neighborhood_lens_layers(fig, is_2d=False)

    overlay = fig["data"][1]
    assert overlay["hovertemplate"] == fig["data"][0]["hovertemplate"]
    assert "hoverinfo" not in overlay
    assert overlay["z"] == []
    # No `text` on the base trace (categorical mode) -> no text slot needed.
    assert "text" not in overlay


def test_overlay_gets_a_text_slot_when_the_base_trace_uses_it():
    # Gene / Gene Set / scDRS / QC / Co-expression put the hovered VALUE in
    # trace 0's `text` and read it back with %{text}. Inheriting the template
    # without the array would render the overlay's tooltip empty.
    fig = {
        "data": [{
            "type": "scattergl",
            "x": np.array([0.0, 1.0]),
            "y": np.array([0.0, 1.0]),
            "marker": {"size": 2.0},
            "text": np.array(["1.20", "0.03"]),
            "hovertemplate": "<b>SOX6:</b> %{text}<extra></extra>",
        }],
        "layout": {},
    }
    _add_neighborhood_lens_layers(fig, is_2d=True)

    assert fig["data"][1]["text"] == []


def test_lens_overlay_survives_chrome_stripping_and_stays_idempotent():
    # _strip_shared_umap_chrome pops `name` off every surviving trace, so a
    # name-keyed identity check would silently stop recognising the overlay.
    fig = {
        "data": [
            {"type": "scattergl", "x": np.array([0.0, 1.0]),
             "y": np.array([0.0, 1.0]), "marker": {"size": 2.0}},
            # legend stubs, which stripping is supposed to drop
            {"type": "scattergl", "x": [None], "y": [None],
             "marker": {"size": 6}, "name": "Sox6 (1,234)"},
            {"type": "scattergl", "x": [None], "y": [None],
             "marker": {"size": 6}, "name": "Calb1 (567)"},
        ],
        "layout": {},
    }
    _add_neighborhood_lens_layers(fig, is_2d=True)
    assert [t.get("meta") for t in fig["data"]] == [None, "Local neighborhood", None, None]

    stripped = _strip_shared_umap_chrome(fig)
    assert len(stripped["data"]) == 2, "legend stubs dropped, overlay kept"
    assert stripped["data"][1]["meta"] == "Local neighborhood"
    assert "name" not in stripped["data"][1], "stripping pops name, hence the meta key"

    _add_neighborhood_lens_layers(stripped, is_2d=True)
    assert len(stripped["data"]) == 2, "still idempotent after stripping"


def test_lens_overlay_is_attached_in_one_funnel_so_every_mode_gets_it():
    # Every colour mode / dataset / method / embedding / layout builds its
    # figure on a different branch of _do_update_plot. Attaching the overlay
    # per-branch means any new branch silently ships without the lens, so the
    # insertion lives in _show_fig, which they all funnel through.
    source = (APP / "exploreseq" / "callbacks.py").read_text()
    tree = ast.parse(source)

    calls = [n for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "_add_neighborhood_lens_layers"]
    assert len(calls) == 1, "the overlay must be inserted in exactly one place"

    show_fig = next(n for n in ast.walk(tree)
                    if isinstance(n, ast.FunctionDef) and n.name == "_show_fig")
    inside = [n for n in ast.walk(show_fig)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
              and n.func.id == "_add_neighborhood_lens_layers"]
    assert len(inside) == 1, "that one place must be _show_fig"


def test_lens_funnel_skips_figures_that_are_not_cell_scatters():
    from exploreseq.callbacks import _lens_overlay_is_2d

    scatter3d = {"data": [{"type": "scatter3d", "x": np.zeros(5),
                           "y": np.zeros(5), "z": np.zeros(5)}]}
    scattergl = {"data": [{"type": "scattergl", "x": np.zeros(5),
                           "y": np.zeros(5)}]}
    assert _lens_overlay_is_2d(scatter3d) is False
    assert _lens_overlay_is_2d(scattergl) is True

    # Placeholder / message / non-scatter figures must not grow an overlay.
    assert _lens_overlay_is_2d({"data": [{"type": "scattergl", "x": [], "y": []}]}) is None
    assert _lens_overlay_is_2d({"data": [{"type": "bar", "x": [1], "y": [1]}]}) is None
    assert _lens_overlay_is_2d({"data": []}) is None
    assert _lens_overlay_is_2d(None) is None


def test_reset_view_clears_saved_2d_views_on_every_force_cam_path():
    # _force_cam has two consumers: the 2D branch of _do_update_plot and
    # _resolve_3d_camera (which the legend fast path also reaches). Whichever
    # consumes it must clear the saved 2D zoom, or Reset View silently leaves it.
    source = (APP / "exploreseq" / "callbacks.py").read_text()
    lines = source.splitlines()
    consumers = [i for i, ln in enumerate(lines) if "_force_cam = False" in ln]
    assert len(consumers) >= 2, "expected both _force_cam consumers"
    for i in consumers:
        window = "\n".join(lines[max(0, i - 8):i + 8])
        assert "_last_2d_views.clear()" in window, (
            f"_force_cam consumed at line {i + 1} without clearing _last_2d_views")


def test_double_click_resets_the_view_and_the_lens_yields_to_it():
    # Users expect double-click to undo a zoom, and on the 2D embedding it is the
    # only way back. Disabling it made the single-click lens appear to "break"
    # double-click. Both panes reset; the lens clears itself on dblclick so the
    # two gestures do not fight.
    assert PLOTLY_CONFIG["doubleClick"] == "reset+autosize"
    assert PLOTLY_2D_CONFIG["doubleClick"] == "reset+autosize"
    source = (APP / "exploreseq" / "callbacks.py").read_text()
    assert "config=PLOTLY_2D_CONFIG" in source
    js = _lens_js(source)
    assert 'graph.addEventListener("dblclick"' in js
    # and the dblclick handler must clear, not pin
    handler = js[js.index('graph.addEventListener("dblclick"'):]
    assert "clear();" in handler[:400]


def test_neighborhood_lens_never_acts_on_plotly_click():
    # plotly's gl3d has no click gesture: its render loop does
    #   pick.distance < 5 && pick.buttons ? emit("plotly_click") : emit("plotly_hover")
    # so plotly_click means "a button is HELD DOWN near a point". It fires on
    # mousedown and then on every rendered frame while the button is held, and
    # because each restyle re-renders the scene it re-emits -- a feedback loop
    # that froze the tab. plotly events may only RECORD the point under the
    # cursor; a real pointer gesture drives the lens.
    source = (APP / "exploreseq" / "callbacks.py").read_text()
    js = _lens_js(source)

    assert 'graph.on("plotly_click", recordPoint)' in js
    assert "showNeighborhood" not in js
    # The only call sites for show() are the pointer-gesture handler.
    assert js.count("show(candidate)") == 1
    assert "lastGestureWasClick" not in js
    assert 'param.watch(_on_umap_hover, "hover_data")' not in source
    assert "_send_lens_update" not in source


def test_lens_dismisses_on_any_outside_click_and_leaks_no_listeners():
    source = (APP / "exploreseq" / "callbacks.py").read_text()
    js = _lens_js(source)

    # The old handler opened with `if (!eventIsInPanel(event)) return;`, so the
    # one gesture meant to dismiss the lens was the one it ignored.
    assert "eventIsInPanel" not in js
    assert 'view.el.closest(".dopabase-umap-panel")' not in js
    assert "Escape" in js
    # Document listeners are installed ONCE per session, not per pane render.
    assert "registry.installed" in js
    assert js.count('document.addEventListener("click"') == 1
    assert js.count('document.addEventListener("keydown"') == 1
    assert 'document.addEventListener("pointerdown"' not in js
    assert 'document.addEventListener("pointermove"' not in js
    # Drag tracking is attached on pointerdown and detached on release.
    assert 'graph.addEventListener("pointerdown"' in js
    assert 'window.removeEventListener("pointermove", onMove, true)' in js


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_lens_behaviour_under_simulated_gestures(tmp_path):
    """Drive the real lens JS through drag / click / dismiss sequences.

    The three tests this replaced were source greps: they were green while the
    feature pinned on mousedown, re-fired every frame of a drag, and could not
    be dismissed. Behaviour, not substrings.
    """
    source = (APP / "exploreseq" / "callbacks.py").read_text()
    lens = tmp_path / "lens.js"
    lens.write_text(_lens_js(source))

    harness = Path(__file__).resolve().parent / "js" / "lens_harness.mjs"
    proc = subprocess.run(
        ["node", str(harness), str(lens)],
        capture_output=True, text=True, timeout=180,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "ALL PASS" in proc.stdout


def test_hmoe_labels_are_embedded_only_for_the_browser_local_summary():
    source = (APP / "exploreseq" / "callbacks.py").read_text()

    assert "The last customdata column is reserved" in source
    assert "np.column_stack([*hover_columns, hmoe])" in source
    assert "row[row.length - 1]" in source


def test_session_guard_is_nested_without_creating_a_template_card():
    source = (APP / "app.py").read_text()

    assert "_main_column.insert(0, _session_guard)" in source
    assert "_page.main.insert(0, build_session_recovery_guard())" not in source


def test_fda_atlas_is_built_during_server_warmup():
    layout_source = (APP / "exploreseq" / "layout.py").read_text()
    entrypoint_source = (APP.parent / "entrypoint.sh").read_text()

    assert 'os.environ.get("DOPABASE_PREWARM_FDA") == "1"' in layout_source
    assert 'label == "FDA Drug Target Atlas"' in layout_source
    assert "export DOPABASE_PREWARM_FDA=1" in entrypoint_source
    assert "    --warm \\" in entrypoint_source


def test_saved_2d_ranges_are_reapplied_on_figure_replacement():
    view = _updated_2d_axis_ranges(
        {
            "xaxis.range[0]": -2,
            "xaxis.range[1]": 3,
            "yaxis.range": [4, 9],
        }
    )
    layout = {"xaxis": {"gridcolor": "#eee"}, "yaxis": {}}
    _apply_2d_axis_ranges(layout, view)

    assert layout["xaxis"]["range"] == [-2.0, 3.0]
    assert layout["xaxis"]["autorange"] is False
    assert layout["yaxis"]["range"] == [4.0, 9.0]
    assert layout["yaxis"]["autorange"] is False


def test_family_anxa1_grouping_is_registered_for_every_cached_data_session():
    data = {
        "obs": pd.DataFrame(
            {
                "hmoe_subtype": ["Sox6:Tafa1", "Sox6:March3", "Calb1:Chrm2"],
                "family": ["Sox6", "Sox6", "Calb1"],
            }
        ),
        "palette_by_col": {},
        "color_ui": {"modes": [{"label": "Family", "col": "family"}]},
    }

    first_cfg = SimpleNamespace(
        cluster_groupings=[
            ClusterGrouping(
                key="family", display_name="Family", obs_column="family"
            )
        ]
    )
    second_cfg = SimpleNamespace(
        cluster_groupings=[
            ClusterGrouping(
                key="family", display_name="Family", obs_column="family"
            )
        ]
    )

    _inject_family_anxa1(data, first_cfg)
    _inject_family_anxa1(data, second_cfg)

    assert data["obs"]["family_anxa1"].tolist() == ["Anxa1", "Sox6", "Calb1"]
    assert [group.display_name for group in first_cfg.cluster_groupings] == [
        "Family",
        "Family + Anxa1",
    ]
    assert [group.display_name for group in second_cfg.cluster_groupings] == [
        "Family",
        "Family + Anxa1",
    ]


def test_focus_search_matches_substrings_because_its_options_are_prefixed():
    """The gene/drug focus box must use search_strategy="includes".

    Its options are labelled ("GENE · AGTR1", "DRUG · Eprosartan → AGTR1"), so
    bokeh's default "starts_with" matched nothing unless the user literally
    typed "GENE" or "DRUG" first. Measured against the live app before the fix:
    AGTR1 -> 0 suggestions, Eprosartan -> 0, GENE -> 533.
    """
    source = (APP / "exploreseq" / "htabs" / "fda_atlas_redesign.py").read_text()
    tree = ast.parse(source)

    omni = None
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "omni"
                and isinstance(node.value, ast.Call)):
            omni = node.value
    assert omni is not None, "no `omni = pn.widgets.AutocompleteInput(...)` found"

    kwargs = {kw.arg: kw.value for kw in omni.keywords}
    assert "search_strategy" in kwargs, (
        "the focus box needs search_strategy; the bokeh default is starts_with, "
        "which cannot match a prefixed option list")
    assert kwargs["search_strategy"].value == "includes"
    # the prefixed label format is what makes the above necessary
    assert '"GENE · ' in source or "'GENE · " in source or 'f"GENE · ' in source
