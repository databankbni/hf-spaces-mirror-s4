"""Cluster-grouping control contract.

Guards three decisions that are easy to silently undo:

1. Wide button groups lay out as a wrapping grid, not one clipped row.
2. `consensus_subtype` and `integrated_leiden` are the SAME partition
   (ARI = 1.0 on the shipped browser object), so the app offers it once,
   named "Integrated subtype".
3. scDRS Stratified does not stratify by `family_anxa1`.
"""

from pathlib import Path
import sys

import yaml

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

CONFIG = Path(__file__).resolve().parents[1] / "human_da_atlas.yaml"


def _groupings():
    return yaml.safe_load(CONFIG.read_text())["cluster_groupings"]


def test_grid_columns_keep_wide_groups_to_two_rows():
    from exploreseq.button_group import _auto_cols

    # Up to four options stay on one row; more wrap rather than overflowing.
    assert [_auto_cols(n) for n in (1, 2, 3, 4)] == [1, 2, 3, 4]
    # Eight groupings -> 4 x 2, not a single 8-wide row that clips.
    assert _auto_cols(8) == 4
    assert _auto_cols(7) == 4
    for n in range(5, 13):
        rows = -(-n // _auto_cols(n))
        assert rows <= 3, f"{n} options would wrap onto {rows} rows"


def test_grid_recuts_when_a_caller_narrows_the_options():
    """scdrs_heatmap.py drops Disease and Dataset after construction (6 -> 4).

    A stylesheet cut for 6 options gives 3 columns, so 4 buttons render 3 + 1
    and one option is stranded alone on a second row. That is what shipped.
    """
    from exploreseq.button_group import grid_css, wide_radio_group

    six = {f"opt{i}": f"v{i}" for i in range(6)}
    widget = wide_radio_group(options=six, value="v0")
    assert grid_css(3) in widget.stylesheets      # 6 options -> 3 x 2

    widget.options = {k: v for k, v in list(six.items())[:4]}
    assert grid_css(4) in widget.stylesheets      # 4 options -> one row
    assert grid_css(3) not in widget.stylesheets

    # An explicit ncols is a caller decision and must not be overridden.
    pinned = wide_radio_group(options=six, value="v0", ncols=2)
    pinned.options = {k: v for k, v in list(six.items())[:4]}
    assert grid_css(2) in pinned.stylesheets


def test_grid_css_restores_per_button_borders():
    from exploreseq.button_group import grid_css

    css = grid_css(4)
    # Bokeh collapses adjacent borders in a row; once wrapped each button needs
    # its own box back or the second row reads as a broken strip.
    assert "repeat(4, minmax(0, 1fr))" in css
    assert "border-radius: 6px" in css
    assert "flex-wrap" not in css, "grid layout, not a wrapping flex row"


def test_integrated_subtype_is_offered_once_and_named_for_the_integration():
    names = [g["display_name"] for g in _groupings()]
    columns = [g["obs_column"] for g in _groupings()]

    # consensus_subtype == integrated_leiden (ARI 1.0, perfect 17<->17 bijection
    # on human_da_browser_slim.h5ad), so offering both was the same partition twice.
    assert "integrated_leiden" not in columns
    assert "Integrated clusters" not in names
    assert "Consensus subtype" not in names
    assert "Integrated subtype" in names
    assert columns.count("consensus_subtype") == 1


def _scdrs_fixture():
    import pandas as pd

    from exploreseq.config.schema import ClusterGrouping

    groupings = [
        ClusterGrouping(key="family", display_name="Family", obs_column="family"),
        ClusterGrouping(key="family_anxa1", display_name="Family + Anxa1",
                        obs_column="family_anxa1"),
        ClusterGrouping(key="hmoe", display_name="HMoE subtype",
                        obs_column="hmoe_subtype"),
    ]

    class _Cfg:
        cluster_groupings = groupings

    obs = pd.DataFrame({c: ["a"] for c in
                        ("family", "family_anxa1", "hmoe_subtype")})
    return {"obs": obs}, _Cfg()


def test_scdrs_stratified_does_not_offer_family_anxa1():
    from exploreseq.htabs import scdrs_disease

    data, cfg = _scdrs_fixture()
    specs = scdrs_disease._grouping_specs(data, cfg)

    assert [c for _, c in specs] == ["family", "hmoe_subtype"]
    # HMoE stays the mandated default after the exclusion.
    assert scdrs_disease._default_grouping_display(specs) == "HMoE subtype"


def test_scdrs_radar_does_not_offer_family_anxa1():
    from exploreseq.htabs import radar

    data, cfg = _scdrs_fixture()
    opts = radar._grouping_options(data, cfg)

    assert "family_anxa1" not in opts.values()
    assert "hmoe_subtype" in opts.values()


def test_duplicate_partition_dropped_only_when_the_named_one_is_present():
    from exploreseq.constants import drop_duplicate_groupings

    both = {"Integrated subtype": "consensus_subtype",
            "Integrated Leiden": "integrated_leiden",
            "HMoE subtype": "hmoe_subtype"}
    assert drop_duplicate_groupings(both) == {
        "Integrated subtype": "consensus_subtype", "HMoE subtype": "hmoe_subtype"}

    # Cross-dataset mediates through the numeric clustering and never offers the
    # named one, so it must keep it.
    alone = {"Integrated Leiden": "integrated_leiden",
             "Kamath subtype": "kamath_subtype"}
    assert drop_duplicate_groupings(alone) == alone


def test_colour_menu_offers_the_integration_once_and_names_it():
    from exploreseq.explorer import _normalise_integrated_colour_modes

    data = {"color_ui": {"default": "Subtype", "modes": [
        {"label": "Subtype", "sources": [
            {"label": "Consensus", "col": "consensus_subtype"},
            {"label": "Ground truth", "col": "orig_subtype"},
            {"label": "HMoE", "col": "hmoe_subtype"}]},
        {"label": "Family", "col": "family"},
        {"label": "Integrated clusters", "col": "integrated_leiden"},
        {"label": "Dataset", "col": "study"}]}}

    _normalise_integrated_colour_modes(data)
    modes = data["color_ui"]["modes"]

    assert [m.get("col") for m in modes] == [None, "family", "study"]
    sources = modes[0]["sources"]
    assert [s["label"] for s in sources] == ["Integrated", "Ground truth", "HMoE"]
    assert sources[0]["col"] == "consensus_subtype"


def test_colour_menu_keeps_the_numeric_clustering_when_it_is_the_only_one():
    from exploreseq.explorer import _normalise_integrated_colour_modes

    data = {"color_ui": {"modes": [
        {"label": "Integrated clusters", "col": "integrated_leiden"}]}}
    _normalise_integrated_colour_modes(data)

    assert data["color_ui"]["modes"] == [
        {"label": "Integrated clusters", "col": "integrated_leiden"}]


def test_scdrs_exclusion_is_one_shared_constant():
    """All three scDRS views must read the same list, or the Heatmap keeps
    offering what Stratified drops (which is exactly how this was first missed).
    """
    from exploreseq import constants

    assert "family_anxa1" in constants.SCDRS_EXCLUDED_GROUPING_COLS

    layout_src = (APP / "exploreseq" / "layout.py").read_text()
    # The scDRS heatmap must build its grouping through the excluding wrapper,
    # not the shared _make_tab_grouping the Expression tab uses.
    assert '"_make_tab_grouping": _scdrs_tab_grouping' in layout_src
    assert "exclude_cols=SCDRS_EXCLUDED_GROUPING_COLS" in layout_src

    for module in ("htabs/radar.py", "htabs/scdrs_disease.py"):
        src = (APP / "exploreseq" / module).read_text()
        assert "SCDRS_EXCLUDED_GROUPING_COLS" in src, module
        assert '"family_anxa1"' not in src, f"{module} hardcodes the exclusion"
