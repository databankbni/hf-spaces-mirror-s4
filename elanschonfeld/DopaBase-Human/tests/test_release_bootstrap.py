import hashlib
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))

from exploreseq.release_bootstrap import materialize_public_release
from exploreseq.pages.atlas_data import AtlasRelease, CORE_TABLES


def fixture_repository(root: Path, *, status="released", ready=True):
    release = root / "fda_atlas_v2"
    release.mkdir(parents=True)
    records = {}
    for name in CORE_TABLES:
        path = release / f"{name}.parquet"
        pd.DataFrame({"release_id": ["r1"], "value": [name]}).to_parquet(
            path, index=False
        )
        records[name] = {
            "path": path.name,
            "rows": 1,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "schema_status": "valid",
        }
    (release / "release_manifest.json").write_text(
        json.dumps(
            {
                "release_id": "r1",
                "release_status": status,
                "readiness": {
                    "ready_for_release": ready,
                    "all_blockers": [] if ready else ["pending"],
                },
                "tables": records,
            }
        )
    )


class FakeApi:
    def repo_info(self, **kwargs):
        return SimpleNamespace(sha="commit-abc")


def fake_downloader(source: Path, revisions: list[str]):
    def download(*, filename, revision, local_dir, **kwargs):
        revisions.append(revision)
        source_path = source / filename
        destination = Path(local_dir) / filename
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination)
        return str(destination)

    return download


def test_public_release_bootstrap_pins_one_commit_and_publishes_atomically(tmp_path):
    source = tmp_path / "source"
    fixture_repository(source)
    revisions = []
    destination = tmp_path / "public/fda_atlas_v2"
    result = materialize_public_release(
        repo_id="owner/data",
        destination=destination,
        api=FakeApi(),
        downloader=fake_downloader(source, revisions),
    )
    assert result["release_id"] == "r1"
    assert result["repository_revision"] == "commit-abc"
    assert set(revisions) == {"commit-abc"}
    assert len(revisions) == len(CORE_TABLES) + 1
    assert destination.is_dir()
    assert (destination / ".bootstrap_validation.json").is_file()
    assert AtlasRelease(destination).inspection.ready
    assert not list(destination.parent.glob("fda-atlas-v2-*"))


def test_unmanifested_optional_table_must_match_the_release_identity(tmp_path):
    source = tmp_path / "source"
    fixture_repository(source)
    release_dir = source / "fda_atlas_v2"
    optional = release_dir / "drug_trial_evidence.parquet"
    pd.DataFrame({"release_id": ["r1"], "nct_id": ["NCT1"]}).to_parquet(
        optional, index=False
    )

    release = AtlasRelease(release_dir)
    assert "drug_trial_evidence" in release.inspection.available_tables
    assert not release.inspection.errors

    pd.DataFrame({"release_id": ["r2"], "nct_id": ["NCT1"]}).to_parquet(
        optional, index=False
    )
    mismatched = AtlasRelease(release_dir)
    assert "drug_trial_evidence" not in mismatched.inspection.available_tables
    assert any(
        "optional table release ID does not match r1" in error
        for error in mismatched.inspection.errors
    )


def test_public_release_bootstrap_rejects_development_or_hash_stale_release(tmp_path):
    source = tmp_path / "source"
    fixture_repository(source, status="development", ready=False)
    destination = tmp_path / "public/fda_atlas_v2"
    with pytest.raises(ValueError, match="release_status=released"):
        materialize_public_release(
            repo_id="owner/data", destination=destination, api=FakeApi(),
            downloader=fake_downloader(source, []),
        )
    assert not destination.exists()

    shutil.rmtree(source)
    fixture_repository(source)
    table = source / "fda_atlas_v2/trait_registry.parquet"
    table.write_bytes(table.read_bytes() + b"stale")
    with pytest.raises(ValueError, match="hash mismatch"):
        materialize_public_release(
            repo_id="owner/data", destination=destination, api=FakeApi(),
            downloader=fake_downloader(source, []),
        )
    assert not destination.exists()


def test_public_release_bootstrap_rejects_missing_core_or_mixed_release_ids(tmp_path):
    source = tmp_path / "source"
    fixture_repository(source)
    manifest_path = source / "fda_atlas_v2/release_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["tables"].pop("target_population_selectivity")
    manifest_path.write_text(json.dumps(manifest))
    destination = tmp_path / "public/fda_atlas_v2"
    with pytest.raises(ValueError, match="lacks core tables"):
        materialize_public_release(
            repo_id="owner/data", destination=destination, api=FakeApi(),
            downloader=fake_downloader(source, []),
        )
    assert not destination.exists()

    shutil.rmtree(source)
    fixture_repository(source)
    table = source / "fda_atlas_v2/target_population_selectivity.parquet"
    changed = pd.read_parquet(table)
    changed["release_id"] = "another-release"
    changed.to_parquet(table, index=False)
    manifest = json.loads(manifest_path.read_text())
    manifest["tables"]["target_population_selectivity"].update(
        {
            "rows": len(changed),
            "sha256": hashlib.sha256(table.read_bytes()).hexdigest(),
        }
    )
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="release_id mismatch"):
        materialize_public_release(
            repo_id="owner/data", destination=destination, api=FakeApi(),
            downloader=fake_downloader(source, []),
        )
    assert not destination.exists()


def test_public_release_bootstrap_restores_previous_release_if_swap_fails(
    tmp_path, monkeypatch
):
    source = tmp_path / "source"
    fixture_repository(source)
    destination = tmp_path / "public/fda_atlas_v2"
    destination.mkdir(parents=True)
    marker = destination / "previous-release.txt"
    marker.write_text("keep")
    real_replace = __import__("os").replace

    def fail_new_release_swap(source_path, destination_path):
        source_path = Path(source_path)
        destination_path = Path(destination_path)
        if source_path.name == "fda_atlas_v2" and destination_path == destination:
            raise OSError("simulated final swap failure")
        return real_replace(source_path, destination_path)

    monkeypatch.setattr(
        "exploreseq.release_bootstrap.os.replace", fail_new_release_swap
    )
    with pytest.raises(OSError, match="simulated final swap failure"):
        materialize_public_release(
            repo_id="owner/data", destination=destination, api=FakeApi(),
            downloader=fake_downloader(source, []),
        )
    assert marker.read_text() == "keep"
    assert not (destination.parent / ".fda_atlas_v2.previous").exists()


def test_in_place_release_stamps_itself_so_later_processes_skip_rehashing(tmp_path):
    """A release assembled in place (not via the bootstrap) must not re-hash forever.

    Every server process was full-SHA256-ing every manifest table because the
    directory had no .bootstrap_validation.json. Locally that meant re-reading
    ~350 MB per start, including a 309 MB parquet on an external drive that no
    view ever reads. A clean validation now persists the same stamp the public
    bootstrap writes.
    """
    release = tmp_path / "fda_atlas_v2"
    fixture_repository(tmp_path)
    stamp = release / ".bootstrap_validation.json"
    assert not stamp.exists()

    first = AtlasRelease(release).inspection
    assert not first.errors
    assert stamp.is_file(), "a clean validation must persist the stamp"

    recorded = json.loads(stamp.read_text())
    assert recorded["release_id"] == "r1"
    assert set(recorded["tables"]) == set(CORE_TABLES)

    # Same answer whether or not the stamp is used.
    second = AtlasRelease(release).inspection
    assert second.available_tables == first.available_tables
    assert second.errors == first.errors


def test_stamp_is_a_cache_not_a_bypass(tmp_path):
    """Any change to a table must drop it back to the full-hash path."""
    release = tmp_path / "fda_atlas_v2"
    fixture_repository(tmp_path)
    rel = AtlasRelease(release)
    manifest_path, manifest = rel._manifest()
    stamp = release / ".bootstrap_validation.json"
    good = json.loads(stamp.read_text())
    accepted = len(rel._bootstrap_verified_tables(manifest_path, manifest))
    assert accepted == len(CORE_TABLES)

    victim = sorted(good["tables"])[0]

    def accepted_with(mutate):
        payload = json.loads(json.dumps(good))
        mutate(payload)
        stamp.write_text(json.dumps(payload))
        return len(rel._bootstrap_verified_tables(manifest_path, manifest))

    # a per-table change drops that one table
    assert accepted_with(lambda s: s["tables"][victim].__setitem__("mtime_ns", 1)) == accepted - 1
    assert accepted_with(lambda s: s["tables"][victim].__setitem__("size", 1)) == accepted - 1
    assert accepted_with(lambda s: s["tables"][victim].__setitem__("sha256", "0" * 64)) == accepted - 1
    # a change to the stamp's own identity discards the whole thing
    assert accepted_with(lambda s: s.__setitem__("manifest_sha256", "0" * 64)) == 0
    assert accepted_with(lambda s: s.__setitem__("release_id", "bogus")) == 0

    # and a genuinely edited table is caught even with a stamp present
    stamp.write_text(json.dumps(good))
    target = release / f"{victim}.parquet"
    target.write_bytes(target.read_bytes() + b"\0")
    assert any(victim in e for e in AtlasRelease(release).inspection.errors)


def test_unwritable_release_directory_still_validates(tmp_path):
    """A read-only release must keep working on the slower full-hash path."""
    release = tmp_path / "fda_atlas_v2"
    fixture_repository(tmp_path)
    release.chmod(0o555)
    try:
        inspection = AtlasRelease(release).inspection
        assert not inspection.errors
        assert set(inspection.available_tables) >= set(CORE_TABLES)
        assert not (release / ".bootstrap_validation.json").exists()
    finally:
        release.chmod(0o755)
