from pathlib import Path
import sys

import pandas as pd


APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.pages.atlas import _macaque_dataset_status
from exploreseq.pages.atlas_data import AtlasRelease


TRAITS = {
    "adhd", "anxiety_any", "bipolar", "chronic_pain", "mdd",
    "nicotine_dep", "ocd", "oud", "pd", "scz",
}


def test_public_release_reports_rhesus_cross_cohort_dual_axis_scope():
    release = Path(__file__).resolve().parents[2] / "fda_atlas_v2/release/development"

    state = _macaque_dataset_status(AtlasRelease(release))

    assert state["status"] == "rhesus_dual_axis_available"
    assert "3,368" in state["notice_body"]
    assert "4 contributing rhesus donors" in state["notice_body"]
    assert "2,580,322" in state["notice_body"]
    assert "3,645" in state["notice_body"]
    assert "not donor-matched" in state["notice_body"]


def test_every_active_population_target_has_exact_ten_disease_coupling_rows():
    release = Path(__file__).resolve().parents[2] / "fda_atlas_v2/release/development"
    selectivity = pd.read_parquet(
        release / "target_population_selectivity.parquet",
        columns=["species", "trait_id", "population_id", "target_id", "within_da_status"],
    )
    selectivity = selectivity[
        ~selectivity["population_id"].astype(str).str.contains("/", regex=False)
    ]
    expected = selectivity[
        ["species", "population_id", "target_id", "trait_id"]
    ].drop_duplicates()

    coupling = pd.read_parquet(
        release / "target_trait_coupling.parquet",
        columns=[
            "species", "trait_id", "population_id", "target_id",
            "is_primary_method", "status",
        ],
    )
    primary = coupling[coupling["is_primary_method"].astype(bool)].copy()

    assert not primary["population_id"].astype(str).str.contains("/", regex=False).any()
    assert set(primary["trait_id"].astype(str)) == TRAITS
    assert set(
        primary.loc[primary["population_id"].astype(str).eq("Anxa1"), "species"]
    ) == {"human", "mouse", "macaque"}
    observed = primary[["species", "population_id", "target_id", "trait_id"]]
    assert not observed.duplicated().any()
    assert set(map(tuple, observed.itertuples(index=False, name=None))) == set(
        map(tuple, expected.itertuples(index=False, name=None))
    )

    for population in ("Anxa1", "Sox6"):
        rows = primary[
            primary["species"].astype(str).eq("human")
            & primary["population_id"].astype(str).eq(population)
        ]
        assert set(rows["trait_id"].astype(str)) == TRAITS
        assert rows.groupby("target_id")["trait_id"].nunique().eq(10).all()


def test_clinical_and_genetics_contexts_cover_the_same_ten_diseases():
    release = Path(__file__).resolve().parents[2] / "fda_atlas_v2/release/development"
    for table in (
        "drug_trial_phase.parquet",
        "drug_target_trait_contexts.parquet",
        "open_targets_genetics_trait_coverage.parquet",
    ):
        traits = pd.read_parquet(release / table, columns=["trait_id"])
        assert set(traits["trait_id"].astype(str)) == TRAITS
