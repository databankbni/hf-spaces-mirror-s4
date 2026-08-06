import inspect
import sys
from pathlib import Path

import numpy as np


APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.htabs import concordance, crossspecies
from exploreseq.heatmap import percentile_color_limits


def test_kamath_scope_reports_study_specific_hmoe_gad2_count():
    source = inspect.getsource(concordance.build_concordance_tab)

    assert 'study == "Kamath"' in source
    assert 'family == "Gad2"' in source
    assert "are not included as Kamath populations" in source


def test_cross_dataset_defaults_to_kamath_subtype_by_hmoe_subtype():
    source = inspect.getsource(concordance.build_concordance_tab)

    assert 'row_default = col_to_label.get("kamath_subtype"' in source
    assert 'col_default = col_to_label.get("hmoe_subtype"' in source
    assert 'col_default = col_to_label.get("siletti_subtype"' not in source


def test_cross_dataset_controls_explain_normalization_and_do_not_clip_labels():
    source = inspect.getsource(concordance.build_concordance_tab)

    assert '"Where each row maps": "Row %"' in source
    assert '"What makes each column": "Col %"' in source
    assert "Cell count / mass" not in source
    assert "<b>Where each row maps:</b>" in source
    assert "<b>What makes each column:</b>" in source
    assert '"Robust p95"' not in source
    assert '"Full range"' not in source
    assert "percentile_color_limits(z)" in inspect.getsource(
        concordance._heatmap_figure)
    # Labels are kept intact by the shared grid helper (equal cells, wrapping
    # text) rather than the per-widget `min-width:84px; white-space:nowrap`
    # override this used to carry. That override is what forced the toolbar
    # past its container in the first place.
    assert "min-width:84px" not in source
    assert "wide_radio_group(" in source
    assert "pn.FlexBox(" in source
    # WRAP, never nowrap: the five groups need 1200px + 48px of gaps and the tab
    # is ~1040px, so nowrap cut "Node color" off the right edge entirely.
    assert 'flex_wrap="wrap"' in source
    assert 'flex_wrap="nowrap"' not in source


def test_heatmap_color_range_is_fixed_to_p05_p95():
    matrix = np.array([
        [100.0, 1.0, 2.0],
        [3.0, 4.0, 5.0],
        [6.0, 7.0, 8.0],
    ])
    labels = ["A", "B", "C"]

    figure = concordance._heatmap_figure(
        matrix, matrix, labels, labels, "Rows", "Columns", "Row %")
    expected_low, expected_high = percentile_color_limits(matrix)

    assert figure.data[0].zmin == expected_low
    assert figure.data[0].zmax == expected_high
    assert "p05" in figure.layout.annotations[0].text
    assert "p95" in figure.layout.annotations[0].text


def test_crossspecies_uses_one_recorded_direct_workflow():
    source = inspect.getsource(crossspecies.build_crossspecies_tab)

    assert "Direct equal-donor pseudobulk" in source
    assert "SAMap was not used" in source
    assert "fallback" not in source
    assert crossspecies.SCORES_CSV == (
        "crossspecies_correspondence_scores.csv"
    )


def test_crossspecies_defaults_to_direct_hmoe_estimates():
    source = inspect.getsource(crossspecies.build_crossspecies_tab)

    assert 'value="HMoE subtype" if "HMoE subtype" in options' in source
    assert "_remap_columns" not in inspect.getsource(crossspecies)
