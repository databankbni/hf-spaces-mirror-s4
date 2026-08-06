"""Lazy, read-only access to the versioned FDA-scDRS atlas release."""

from __future__ import annotations

import json
import hashlib
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

import pyarrow.dataset as ds
import pyarrow.parquet as pq
import pyarrow.compute as pc


def _freeze_filter_value(value):
    if isinstance(value, (list, tuple, set)):
        return tuple(_freeze_filter_value(item) for item in value)
    return value


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(4 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


CORE_TABLES = (
    "source_citations",
    "dataset_registry",
    "trait_registry",
    "population_registry",
    "cell_partition_audit",
    "scdrs_population_effects",
    "cross_species_effects",
    "trait_population_leads",
    "target_population_selectivity",
    "target_trait_coupling",
    "causal_genetics_evidence",
    "causal_genetics_credible_set_variants",
    "active_moieties",
    "active_moiety_target_coverage",
    "drug_target_edges",
    "drug_target_action_summary",
    "drug_target_activity_evidence",
    "drug_polypharmacology_summary",
    "regulatory_substances",
    "regulatory_substance_target_evidence",
    "regulatory_substance_target_coverage",
    "substance_active_moiety_edges",
    "product_ingredients",
    "regulatory_products",
    "regulatory_labels",
    "regulatory_label_entity_edges",
    "regulatory_label_sections",
    "source_row_reconciliation",
    "substance_identity_edges",
    "withheld_moiety_target_attribution",
    "drug_target_trait_contexts",
    "entity_search",
    "data_dictionary",
)

OPTIONAL_TABLES = (
    "cell_membership_registry",
    "open_targets_genetics_evidence_coverage",
    "scdrs_duplicate_corrected_gene_set_changes",
    # tables the FDA-atlas tab reads that were added after the original release set:
    "drug_trial_phase",                    # compatibility summary for disease development stage
    "drug_trial_evidence",                 # unique ClinicalTrials.gov studies per drug x disease
    "drug_clinical_concordance",           # FDA indication, live trial, and outcome badges
    "scdrs_percell_browser",               # unsupervised per-cell scDRS mode
    "brainwide_region_contrasts_fda",      # slim (FDA-gene) brain-region profile
    "open_targets_genetics_trait_coverage",  # per-trait GWAS study / loci captions
    "open_targets_genetics_loci",
    "human_target_gene_registry",          # gene -> target_id for coupling
    "active_moiety_indication_excerpts",   # compact FDA-label dossier evidence
    "active_moiety_cns_summary",            # compact B3DB dossier evidence
    "active_moiety_product_summary",        # marketed product metadata
)


def default_release_directory() -> Path:
    explicit = os.environ.get("FDA_ATLAS_V2_DIR") or os.environ.get("FDA_ATLAS_DIR")
    if explicit:
        return Path(explicit).expanduser()
    return Path("/tmp/data/fda_atlas_v2")


@dataclass(frozen=True)
class ReleaseInspection:
    directory: Path
    release_id: str
    release_status: str
    manifest_path: Path | None
    available_tables: tuple[str, ...]
    missing_core_tables: tuple[str, ...]
    row_counts: dict[str, int]
    errors: tuple[str, ...]
    scientific_blockers: tuple[str, ...]
    all_blockers: tuple[str, ...]

    @property
    def ready(self) -> bool:
        return (
            self.release_status == "released"
            and not self.missing_core_tables
            and not self.errors
            and not self.all_blockers
        )


class AtlasRelease:
    """Inspect metadata eagerly and scan table rows only on demand."""

    def __init__(self, directory: Path | str | None = None):
        self.directory = Path(directory or default_release_directory()).expanduser()
        self.inspection = self._inspect()

    def _manifest(self) -> tuple[Path | None, dict]:
        for name in ("release_manifest.json", "manifest.json"):
            path = self.directory / name
            if path.is_file():
                try:
                    return path, json.loads(path.read_text())
                except (OSError, json.JSONDecodeError):
                    return path, {}
        return None, {}

    def manifest_metadata(self) -> dict:
        """Return a copy of the small release manifest for coverage displays."""

        _, manifest = self._manifest()
        return dict(manifest) if isinstance(manifest, dict) else {}

    def _inspect(self) -> ReleaseInspection:
        files = []
        if self.directory.is_dir():
            for path in sorted(self.directory.glob("*.parquet")):
                stat = path.stat()
                files.append((path.name, stat.st_size, stat.st_mtime_ns))
        manifest_path, _ = self._manifest()
        if manifest_path is not None:
            stat = manifest_path.stat()
            manifest_fingerprint = (
                manifest_path.name, stat.st_size, stat.st_mtime_ns
            )
        else:
            manifest_fingerprint = ("", 0, 0)
        stamp_path = self.directory / ".bootstrap_validation.json"
        stamp_fingerprint = ("", 0, 0)
        if stamp_path.is_file():
            stat = stamp_path.stat()
            stamp_fingerprint = (stamp_path.name, stat.st_size, stat.st_mtime_ns)
        fingerprint = (manifest_fingerprint, stamp_fingerprint, tuple(files))
        return self._inspect_cached(str(self.directory.resolve()), fingerprint)

    @staticmethod
    @lru_cache(maxsize=16)
    def _inspect_cached(directory: str, fingerprint: tuple) -> ReleaseInspection:
        """Hash and validate one immutable release snapshot once per server process."""

        del fingerprint
        release = object.__new__(AtlasRelease)
        release.directory = Path(directory)
        return release._inspect_uncached()

    def _inspect_uncached(self) -> ReleaseInspection:
        manifest_path, manifest = self._manifest()
        bootstrap_verified = self._bootstrap_verified_tables(manifest_path, manifest)
        errors = []
        readable = []
        row_counts = {}
        # Tables whose full SHA-256 we compute in THIS run and which matched the
        # manifest. Persisted below so the next process can skip re-hashing them.
        freshly_hashed: dict[str, dict] = {}
        if self.directory.is_dir():
            for path in sorted(self.directory.glob("*.parquet")):
                name = path.stem
                try:
                    row_counts[name] = pq.ParquetFile(path).metadata.num_rows
                    readable.append(name)
                except Exception as exc:
                    errors.append(f"{name}: {type(exc).__name__}")
        status = str(manifest.get("release_status", "development"))
        release_id = str(manifest.get("release_id", "development"))
        manifest_tables = manifest.get("tables", {}) if isinstance(manifest, dict) else {}
        available = list(readable) if status != "released" else []
        if status == "released":
            known_tables = set(CORE_TABLES) | set(OPTIONAL_TABLES)
            for name in sorted(known_tables & set(readable)):
                table_errors = []
                record = manifest_tables.get(name)
                path = self.directory / f"{name}.parquet"
                if not isinstance(record, dict):
                    # Runtime evidence tables are optional by contract and are
                    # fetched from the same immutable dataset revision after
                    # the core release is materialized. Accept only tables that
                    # identify themselves as belonging to this release. Tables
                    # without a release_id remain outside AtlasRelease and are
                    # read only by their dedicated derived-data loader.
                    try:
                        release_values = set(
                            ds.dataset(path, format="parquet")
                            .to_table(columns=["release_id"])["release_id"]
                            .to_pylist()
                        )
                    except Exception:
                        continue
                    if release_values == {release_id}:
                        available.append(name)
                    else:
                        errors.append(
                            f"{name}: optional table release ID does not match "
                            f"{release_id}"
                        )
                    continue
                if record.get("path") != path.name:
                    table_errors.append(f"{name}: release manifest path mismatch")
                if int(record.get("rows", -1)) != row_counts.get(name):
                    table_errors.append(f"{name}: release manifest row count mismatch")
                if record.get("schema_status") != "valid":
                    table_errors.append(f"{name}: release manifest schema is not valid")
                if name not in bootstrap_verified:
                    observed_sha = _sha256(path)
                    if record.get("sha256") != observed_sha:
                        table_errors.append(f"{name}: release manifest hash mismatch")
                    else:
                        stat = path.stat()
                        freshly_hashed[name] = {
                            "rows": row_counts.get(name),
                            "sha256": observed_sha,
                            "size": stat.st_size,
                            "mtime_ns": stat.st_mtime_ns,
                            # ctime moves on ANY inode change and cannot be set
                            # by a writer the way mtime can, so an in-place edit
                            # that carefully restores size and mtime still
                            # invalidates the stamp.
                            "ctime_ns": stat.st_ctime_ns,
                        }
                    try:
                        release_values = set(
                            ds.dataset(path, format="parquet")
                            .to_table(columns=["release_id"])["release_id"]
                            .to_pylist()
                        )
                        if release_values != {release_id}:
                            table_errors.append(
                                f"{name}: table release ID does not match {release_id}"
                            )
                    except Exception as exc:
                        table_errors.append(
                            f"{name}: release ID validation {type(exc).__name__}"
                        )
                if table_errors:
                    errors.extend(table_errors)
                else:
                    available.append(name)
        if not errors and freshly_hashed and manifest_path is not None:
            self._persist_bootstrap_validation(
                manifest_path, manifest, bootstrap_verified, freshly_hashed)
        readiness = manifest.get("readiness", {}) if isinstance(manifest, dict) else {}
        scientific_blockers = tuple(str(value) for value in readiness.get("scientific_blockers", []))
        all_blockers = tuple(str(value) for value in readiness.get("all_blockers", []))
        if manifest_path is None:
            errors.append("versioned release manifest is missing")
        missing = tuple(sorted(set(CORE_TABLES) - set(available)))
        return ReleaseInspection(
            directory=self.directory,
            release_id=release_id,
            release_status=status,
            manifest_path=manifest_path,
            available_tables=tuple(available),
            missing_core_tables=missing,
            row_counts=row_counts,
            errors=tuple(errors),
            scientific_blockers=scientific_blockers,
            all_blockers=all_blockers,
        )

    def _persist_bootstrap_validation(
        self,
        manifest_path: Path,
        manifest: dict,
        already_verified: set[str],
        freshly_hashed: dict[str, dict],
    ) -> None:
        """Record a clean full validation so the next process can skip re-hashing.

        Writes the SAME stamp the public-release bootstrap emits
        (release_bootstrap.materialize_public_release), and it is read back by
        _bootstrap_verified_tables, which re-checks each table's size and
        mtime_ns against the recorded values. So this is a cache, not a bypass:
        touch a table and it is fully re-hashed on the next start.

        Without it, a release directory that was assembled in place rather than
        materialized by the bootstrap re-hashes every manifest table in every
        server process. Locally that was ~8.8s per start, 7.9s of which was one
        309 MB parquet living on an external drive that no view ever reads.

        Best-effort: a read-only or otherwise unwritable release directory just
        keeps the (correct, slower) full-hash path.
        """
        stamp_path = self.directory / ".bootstrap_validation.json"
        tables = dict(freshly_hashed)
        if stamp_path.is_file() and already_verified:
            # Carry forward entries this run legitimately skipped, so a partial
            # re-hash does not discard the rest of a still-valid stamp.
            try:
                prior = json.loads(stamp_path.read_text()).get("tables", {})
            except (OSError, ValueError, json.JSONDecodeError):
                prior = {}
            for name in already_verified:
                if name not in tables and isinstance(prior.get(name), dict):
                    tables[name] = prior[name]
        stamp = {
            "release_id": str(manifest.get("release_id", "development")),
            "repository_revision": str(manifest.get("repository_revision", "")),
            "manifest_sha256": _sha256(manifest_path),
            "tables": tables,
        }
        try:
            tmp = stamp_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(stamp, indent=2, sort_keys=True) + "\n")
            os.replace(tmp, stamp_path)
        except OSError:
            pass

    def _bootstrap_verified_tables(self, manifest_path: Path | None, manifest: dict) -> set[str]:
        """Return tables already verified by the atomic public-release bootstrap."""

        stamp_path = self.directory / ".bootstrap_validation.json"
        if manifest_path is None or not stamp_path.is_file():
            return set()
        try:
            stamp = json.loads(stamp_path.read_text())
            if stamp.get("release_id") != manifest.get("release_id"):
                return set()
            if stamp.get("manifest_sha256") != _sha256(manifest_path):
                return set()
            verified = set()
            manifest_tables = manifest.get("tables", {})
            for name, record in stamp.get("tables", {}).items():
                table_path = self.directory / f"{name}.parquet"
                table_record = manifest_tables.get(name, {})
                if not table_path.is_file() or not isinstance(record, dict):
                    continue
                stat = table_path.stat()
                if (
                    record.get("sha256") == table_record.get("sha256")
                    and int(record.get("rows", -1)) == int(table_record.get("rows", -2))
                    and int(record.get("size", -1)) == stat.st_size
                    and int(record.get("mtime_ns", -1)) == stat.st_mtime_ns
                    # A stamp written before ctime was recorded is not trusted:
                    # missing means re-hash, never means accept.
                    and int(record.get("ctime_ns", -1)) == stat.st_ctime_ns
                ):
                    verified.add(str(name))
            return verified
        except (OSError, TypeError, ValueError, json.JSONDecodeError):
            return set()

    def table_path(self, table_name: str) -> Path:
        if table_name not in set(CORE_TABLES) | set(OPTIONAL_TABLES):
            raise KeyError(f"unknown atlas table: {table_name}")
        path = self.directory / f"{table_name}.parquet"
        if not path.is_file():
            raise FileNotFoundError(path)
        if (
            self.inspection.release_status == "released"
            and table_name not in self.inspection.available_tables
        ):
            raise ValueError(
                f"released atlas table failed manifest validation: {table_name}"
            )
        return path

    def read_table(
        self,
        table_name: str,
        *,
        columns: Iterable[str] | None = None,
        filters: Iterable[tuple[str, str, object]] | None = None,
    ):
        """Return a filtered Arrow table without loading unrelated row groups."""

        path = self.table_path(table_name)
        stat = path.stat()
        frozen_columns = tuple(columns) if columns else ()
        frozen_filters = tuple(
            (str(column), str(operator), _freeze_filter_value(value))
            for column, operator, value in (filters or ())
        )
        return self._read_table_cached(
            str(path.resolve()),
            stat.st_size,
            stat.st_mtime_ns,
            frozen_columns,
            frozen_filters,
        )

    @staticmethod
    @lru_cache(maxsize=256)
    def _read_table_cached(
        path: str,
        size: int,
        mtime_ns: int,
        columns: tuple,
        filters: tuple,
    ):
        """Cache immutable filtered Arrow tables across views and user sessions."""

        del size, mtime_ns
        dataset = ds.dataset(path, format="parquet")
        expression = None
        for column, operator, value in filters:
            field = ds.field(column)
            if operator == "==":
                clause = field == value
            elif operator == "!=":
                clause = field != value
            elif operator == "in":
                clause = field.isin(value)
            else:
                raise ValueError(f"unsupported filter operator: {operator}")
            expression = clause if expression is None else expression & clause
        return dataset.to_table(
            columns=list(columns) if columns else None,
            filter=expression,
        )

    def search_entities(self, query: str, *, limit: int = 50):
        """Search compact index columns and return one ranked row per entity."""

        query = " ".join(str(query).strip().split())
        if len(query) < 2 or "entity_search" not in self.inspection.available_tables:
            return None
        table = self.read_table(
            "entity_search",
            columns=[
                "entity_type", "entity_id", "display_name", "search_term", "source"
            ],
        )
        mask = pc.match_substring(table["search_term"], query, ignore_case=True)
        frame = table.filter(mask).to_pandas()
        if frame.empty:
            return frame
        lowered = query.casefold()
        terms = frame["search_term"].astype(str).str.casefold()
        frame["match_rank"] = 2
        frame.loc[terms.str.startswith(lowered), "match_rank"] = 1
        frame.loc[terms.eq(lowered), "match_rank"] = 0
        frame = frame.sort_values(
            ["match_rank", "display_name", "entity_type", "entity_id", "search_term"],
            kind="stable",
        ).drop_duplicates(["entity_type", "entity_id"])
        return frame.head(limit).reset_index(drop=True)

    def download_artifacts(self) -> tuple[dict[str, object], ...]:
        """Return only stable HTTPS downloads from a fully validated release."""

        if not self.inspection.ready:
            return ()
        _, manifest = self._manifest()
        outputs = manifest.get("outputs", {}) if isinstance(manifest, dict) else {}
        labels = {
            "full_release_archive": "Complete versioned release",
            "release_checksums": "SHA256 checksums",
        }
        artifacts = []
        for output_id, label in labels.items():
            record = outputs.get(output_id)
            if not isinstance(record, dict):
                continue
            url = record.get("download_url")
            digest = str(record.get("sha256", ""))
            parsed = urlparse(str(url))
            if parsed.scheme != "https" or not parsed.netloc:
                continue
            if len(digest) != 64 or any(value not in "0123456789abcdef" for value in digest):
                continue
            artifacts.append(
                {
                    "output_id": output_id,
                    "label": label,
                    "download_url": str(url),
                    "bytes": int(record.get("bytes", 0)),
                    "sha256": digest,
                }
            )
        return tuple(artifacts)
