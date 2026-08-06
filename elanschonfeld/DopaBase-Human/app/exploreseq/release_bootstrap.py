"""Atomically materialize one commit-pinned public atlas release."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

import pyarrow.parquet as pq

from .pages.atlas_data import CORE_TABLES, OPTIONAL_TABLES


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def materialize_public_release(
    *,
    repo_id: str,
    destination: Path,
    api,
    downloader,
) -> dict:
    """Download, validate, and atomically expose one released repository snapshot."""

    destination = Path(destination).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    revision = str(api.repo_info(repo_id=repo_id, repo_type="dataset").sha)
    if not revision:
        raise ValueError("dataset repository returned no immutable revision")
    staging_root = Path(tempfile.mkdtemp(prefix="fda-atlas-v2-", dir=destination.parent))
    staged_release = staging_root / "fda_atlas_v2"
    try:
        manifest_path = Path(
            downloader(
                repo_id=repo_id,
                filename="fda_atlas_v2/release_manifest.json",
                repo_type="dataset",
                revision=revision,
                local_dir=staging_root,
            )
        )
        manifest = json.loads(manifest_path.read_text())
        readiness = manifest.get("readiness", {})
        if manifest.get("release_status") != "released":
            raise ValueError("public deployment requires release_status=released")
        if readiness.get("ready_for_release") is not True:
            raise ValueError("public deployment requires ready_for_release=true")
        if readiness.get("all_blockers"):
            raise ValueError("public deployment manifest still contains blockers")
        records = manifest.get("tables", {})
        if not isinstance(records, dict) or not records:
            raise ValueError("public deployment manifest has no release tables")
        table_names = set(records)
        missing_core = set(CORE_TABLES) - table_names
        if missing_core:
            raise ValueError(
                "public deployment manifest lacks core tables: "
                + ", ".join(sorted(missing_core))
            )
        unknown_tables = table_names - set(CORE_TABLES) - set(OPTIONAL_TABLES)
        if unknown_tables:
            raise ValueError(
                "public deployment manifest contains unknown tables: "
                + ", ".join(sorted(unknown_tables))
            )
        release_id = str(manifest.get("release_id", "")).strip()
        if not release_id:
            raise ValueError("public deployment manifest has no release_id")
        verified = {}
        for table_name, record in sorted(records.items()):
            if not isinstance(record, dict):
                raise ValueError(f"invalid release table record: {table_name}")
            filename = str(record.get("path", ""))
            if filename != Path(filename).name or filename != f"{table_name}.parquet":
                raise ValueError(f"unsafe or mismatched release table path: {table_name}")
            if record.get("schema_status") != "valid":
                raise ValueError(f"release table schema is not valid: {table_name}")
            path = Path(
                downloader(
                    repo_id=repo_id,
                    filename=f"fda_atlas_v2/{filename}",
                    repo_type="dataset",
                    revision=revision,
                    local_dir=staging_root,
                )
            ).resolve()
            expected_path = (staged_release / filename).resolve()
            if path != expected_path:
                raise ValueError(
                    f"downloaded release table path is unexpected: {table_name}"
                )
            observed_hash = _sha256(path)
            if observed_hash != record.get("sha256"):
                raise ValueError(f"release table hash mismatch: {table_name}")
            observed_rows = pq.ParquetFile(path).metadata.num_rows
            if observed_rows != int(record.get("rows", -1)):
                raise ValueError(f"release table row count mismatch: {table_name}")
            try:
                release_ids = set(
                    pq.ParquetFile(path).read(columns=["release_id"])[
                        "release_id"
                    ].to_pylist()
                )
            except Exception as exc:
                raise ValueError(
                    f"release table lacks a valid release_id: {table_name}"
                ) from exc
            if release_ids != {release_id}:
                raise ValueError(
                    f"release table release_id mismatch: {table_name}"
                )
            verified[table_name] = {
                "rows": observed_rows,
                "sha256": observed_hash,
                "size": path.stat().st_size,
                "mtime_ns": path.stat().st_mtime_ns,
            }
        validation_stamp = {
            "release_id": release_id,
            "repository_revision": revision,
            "manifest_sha256": _sha256(manifest_path),
            "tables": verified,
        }
        (staged_release / ".bootstrap_validation.json").write_text(
            json.dumps(validation_stamp, indent=2, sort_keys=True) + "\n"
        )
        previous = destination.parent / f".{destination.name}.previous"
        if previous.exists():
            raise FileExistsError(f"stale release replacement backup exists: {previous}")
        had_previous = destination.exists()
        if had_previous:
            os.replace(destination, previous)
        try:
            os.replace(staged_release, destination)
        except Exception:
            if had_previous:
                os.replace(previous, destination)
            raise
        if had_previous:
            shutil.rmtree(previous)
        return {
            "release_id": release_id,
            "repository_revision": revision,
            "tables": verified,
            "destination": str(destination),
        }
    finally:
        if staging_root.exists():
            shutil.rmtree(staging_root)
