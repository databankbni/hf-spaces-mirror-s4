from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_weekly_refresh_is_clinical_only_and_explicitly_scheduled():
    workflow = (
        ROOT / ".github" / "workflows" / "weekly-clinical-refresh.yml"
    ).read_text()
    runner = (
        ROOT / "fda_atlas_v2" / "scripts" / "run_weekly_clinical_refresh.py"
    ).read_text()

    assert 'cron: "17 8 * * 1"' in workflow
    assert "--registry-only" in runner
    assert "INPUT_TABLES" in runner
    assert "OUTPUT_FILES" in runner
    assert "parent_commit=revision" in runner
    assert '"integration"' in runner
    assert '"scdrs"' in runner
    assert '"conservation"' in runner
    assert "build_human" not in workflow
    assert "build_rhesus_conservation" not in workflow
    assert "build_cross_species_conservation" not in workflow
