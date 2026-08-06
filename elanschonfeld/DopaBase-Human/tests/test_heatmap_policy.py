from pathlib import Path
import sys

import numpy as np


APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.heatmap import percentile_color_limits


def test_percentile_color_limits_use_finite_p05_p95():
    values = np.array([np.nan, 0, 1, 2, 3, 4, 5, 100], dtype=float)

    low, high = percentile_color_limits(values)

    assert low == np.percentile(values[np.isfinite(values)], 5)
    assert high == np.percentile(values[np.isfinite(values)], 95)


def test_every_quantitative_heatmap_uses_shared_percentile_policy():
    paths = [
        APP / "exploreseq" / "analysis.py",
        APP / "exploreseq" / "htabs" / "projections.py",
        APP / "exploreseq" / "htabs" / "crossspecies.py",
        APP / "exploreseq" / "htabs" / "druggable.py",
        APP / "exploreseq" / "htabs" / "coexpr.py",
        APP / "exploreseq" / "htabs" / "scdrs_heatmap.py",
        APP / "exploreseq" / "htabs" / "concordance.py",
        APP / "exploreseq" / "htabs" / "fda_atlas.py",
        APP / "exploreseq" / "htabs" / "fda_atlas_redesign.py",
        APP / "exploreseq" / "pages" / "atlas.py",
    ]

    for path in paths:
        assert "percentile_color_limits" in path.read_text(), path
