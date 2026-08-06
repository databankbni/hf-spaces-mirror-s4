"""Shared heatmap color-range policy."""

from __future__ import annotations

import numpy as np


def percentile_color_limits(values, *, diverging: bool = False) -> tuple[float, float]:
    """Return finite p05 and p95 limits for a heatmap color scale.

    ``diverging=True`` forces the range symmetric about zero. A diverging scale
    (RdBu_r and friends) puts its neutral colour at the MIDPOINT of the range, so
    asymmetric p05/p95 limits move that neutral point off zero: on a correlation
    matrix whose values are mostly positive, p05=+0.2 / p95=+0.9 centres white at
    +0.55 and paints a genuine +0.3 correlation blue, i.e. as anticorrelated.
    Symmetric limits keep zero at the midpoint while still clipping outliers.
    """
    array = np.asarray(values, dtype=float).ravel()
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        return (-1.0, 1.0) if diverging else (0.0, 1.0)
    low, high = np.percentile(finite, [5, 95])
    low, high = float(low), float(high)
    if diverging:
        limit = max(abs(low), abs(high))
        if limit <= 0 or not np.isfinite(limit):
            limit = 1e-9
        return -limit, limit
    if low < high:
        return low, high
    center = low
    padding = max(abs(center) * 0.01, 1e-9)
    return center - padding, center + padding


def fraction_color_limits(values) -> tuple[float, float]:
    """Full-range limits for a bounded, non-negative fraction scale.

    Percentile clipping exists for long-tailed continuous data. A row- or
    column-normalized crosstab is neither: every value is a share in [0, 1] and
    the large values ARE the signal the panel exists to show. Clipping at p95
    measurably destroyed it -- on the concordance tab's default pair, p95 was
    0.235 against a data max of 0.677, pushing 10 of 11 row maxima above zmax so
    they all painted the same colour and the strongest correspondences became
    indistinguishable from mediocre ones.
    """
    array = np.asarray(values, dtype=float).ravel()
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        return 0.0, 1.0
    high = float(finite.max())
    if not np.isfinite(high) or high <= 0:
        return 0.0, 1.0
    return 0.0, high
