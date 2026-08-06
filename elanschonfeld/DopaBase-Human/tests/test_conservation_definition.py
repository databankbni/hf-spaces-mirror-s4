"""The app has exactly ONE conservation definition, and it matches the manuscript.

Conservation = a target that is already a viable CANDIDATE in each species,
agreeing in direction. NOT a significance-only replication test: that ordering
let a broadly expressed gene win on statistics before the access-window rule
ran, which is how KCNQ3 (detection difference +0.03 human / +0.05 mouse) was
called conserved in Anxa1 while CACNA1G, the only target clearing >=10% in both
species, was demoted to "candidate".
"""

from pathlib import Path
import sys

import pandas as pd
import pytest

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.htabs import fda_atlas_analysis as A  # noqa: E402

RELEASE = Path(__file__).resolve().parents[2] / "fda_atlas_v2/release/development"
SELECTIVITY = RELEASE / "target_population_selectivity.parquet"


def _selectivity():
    if not SELECTIVITY.is_file():
        pytest.skip("release table not available")
    return pd.read_parquet(SELECTIVITY)


def test_conservation_requires_a_candidate_on_both_sides():
    calls = A.cross_species_conservation(
        _selectivity(), trait="pd", population="Anxa1",
        comparator_species="mouse")

    # The two positive tiers mirror the within-species vocabulary. Nothing in
    # Anxa1 is selective in BOTH species, so nothing is "conserved"; CACNA1G is
    # candidate-level on both sides (human q=0.084) and must be labelled as such.
    assert sorted(calls.index[calls["status"].eq(A.CONSERVED)]) == []
    candidates = sorted(calls.index[calls["status"].eq(A.CONSERVED_CANDIDATE)])
    assert candidates == ["CACNA1G"], candidates

    # The genes the retired significance-only rule promoted must NOT be
    # conserved: both fail the access-window requirement in at least one species.
    for gene in ("KCNQ3", "CDK6"):
        assert calls.loc[gene, "status"] not in (A.CONSERVED, A.CONSERVED_CANDIDATE)

    row = calls.loc["CACNA1G"]
    assert row["human_detdiff"] >= 0.10 and row["comparator_detdiff"] >= 0.10
    assert row["human_effect"] > 0 and row["comparator_effect"] > 0


def test_conserved_requires_selective_on_both_sides_not_merely_candidate():
    """The 0.05 bar must not be quietly relaxed to 0.10 under the name 'conserved'."""
    calls = A.cross_species_conservation(
        _selectivity(), trait="pd", population="Anxa1",
        comparator_species="mouse")
    strict = calls[calls["status"].eq(A.CONSERVED)]
    assert (strict["human_q"] < A.QVAL_MAX).all()
    assert (strict["comparator_q"] < A.QVAL_MAX).all()
    loose = calls[calls["status"].eq(A.CONSERVED_CANDIDATE)]
    assert (loose["human_q"] < A.CANDIDATE_Q_MAX).all()
    assert (loose["comparator_q"] < A.CANDIDATE_Q_MAX).all()
    # and at least one side is NOT selective, else it would be `conserved`
    assert (~(loose["human_selective"] & loose["comparator_selective"])).all()


def test_opposite_direction_is_never_conserved():
    calls = A.cross_species_conservation(
        _selectivity(), trait="pd", population="Anxa1",
        comparator_species="mouse")
    opposed = calls[(calls["human_effect"] > 0) & (calls["comparator_effect"] < 0)]
    assert not opposed["status"].isin([A.CONSERVED, A.CONSERVED_CANDIDATE]).any()


def test_macaque_uses_the_same_definition():
    """Rhesus is the same call against a different comparator, not a second rule."""
    calls = A.cross_species_conservation(
        _selectivity(), trait="pd", population="Anxa1",
        comparator_species="macaque")
    assert set(calls["status"]) <= {
        A.CONSERVED, A.CONSERVED_CANDIDATE, A.DIVERGENT, A.HUMAN_ONLY,
        A.COMPARATOR_ONLY, A.NOT_CANDIDATE, A.NOT_EVALUABLE}
    # Macaque Anxa1 is underpowered (CACNA1G q=0.68), so it is human-only here.
    assert calls.loc["CACNA1G", "status"] == A.HUMAN_ONLY


def test_the_retired_label_is_not_read_anywhere_in_the_tab():
    """No second definition may survive in the UI."""
    source = (APP / "exploreseq" / "htabs" / "fda_atlas_redesign.py").read_text()
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue                      # comments may explain the retirement
        assert "conservation_label" not in line, line


def test_paralog_pooled_divergence_is_not_reported_as_unevaluable():
    """AGTR1 maps to Agtr1a+Agtr1b, so the per-species table marks it ineligible.

    A pooled estimate exists and IS the finding: pooled mouse -1.96
    [-3.12, -0.80] against human +2.35, i.e. the model inverts the human
    relationship. Reporting that as "not evaluable" would hide it.
    """
    selectivity = _selectivity()
    pooled_path = RELEASE / "crossspecies_conservation.parquet"
    if not pooled_path.is_file():
        pytest.skip("conservation table not available")
    pooled = pd.read_parquet(pooled_path)

    without = A.cross_species_conservation(
        selectivity, trait="pd", population="Anxa1", comparator_species="mouse")
    assert without.loc["AGTR1", "status"] == A.NOT_EVALUABLE

    with_pool = A.cross_species_conservation(
        selectivity, trait="pd", population="Anxa1", comparator_species="mouse",
        paralog_pooled=pooled)
    assert with_pool.loc["AGTR1", "status"] == A.DIVERGENT
    assert float(with_pool.loc["AGTR1", "comparator_effect"]) < 0

    # Pooling may establish divergence but must never certify a candidate:
    # it loses the per-paralog access window the candidate tiers require.
    pooled_genes = ["AGTR1", "C1S", "C5", "HBA1", "HSD3B2", "IL11RA", "MMP1"]
    present = [g for g in pooled_genes if g in with_pool.index]
    assert not with_pool.loc[present, "status"].isin(
        [A.CONSERVED, A.CONSERVED_CANDIDATE]).any()


def test_pooled_calls_disclose_their_provenance():
    """A composite must be distinguishable from a clean 1:1 measurement.

    The asymmetry is deliberate: pooled evidence may REFUTE conservation (the
    mouse counterparts collectively move the other way) but may never certify a
    candidate, because a compound targeting the human gene need not engage every
    paralog. That is only defensible if the reader can see which calls rest on
    pooling.
    """
    pooled_path = RELEASE / "crossspecies_conservation.parquet"
    if not pooled_path.is_file():
        pytest.skip("conservation table not available")
    calls = A.cross_species_conservation(
        _selectivity(), trait="pd", population="Anxa1",
        comparator_species="mouse",
        paralog_pooled=pd.read_parquet(pooled_path))

    assert "Agtr1a" in str(calls.loc["AGTR1", "pooled_paralogs"])
    # A clean 1:1 target carries no pooling note.
    assert calls.loc["CACNA1G", "pooled_paralogs"] in (None, "")

    # Every pooled call must be a refutation, never a positive tier.
    pooled = calls[calls["pooled_paralogs"].notna()
                   & calls["pooled_paralogs"].astype(str).ne("")]
    assert not pooled["status"].isin([A.CONSERVED, A.CONSERVED_CANDIDATE]).any()

    source = (APP / "exploreseq" / "htabs" / "fda_atlas_redesign.py").read_text()
    assert '" (pooled)"' in source            # the chip says so
