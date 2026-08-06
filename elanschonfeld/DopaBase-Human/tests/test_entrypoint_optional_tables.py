from pathlib import Path


def test_clinical_tables_are_downloaded_after_atomic_release_materialization():
    entrypoint = (
        Path(__file__).resolve().parents[1] / "entrypoint.sh"
    ).read_text()

    materialize = entrypoint.index("materialize_public_release")
    for filename in (
        "drug_trial_phase.parquet",
        "drug_trial_evidence.parquet",
        "drug_clinical_concordance.parquet",
    ):
        assert entrypoint.index(filename) > materialize
