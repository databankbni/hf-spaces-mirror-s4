#!/usr/bin/env python3
"""Incrementally prepare full-resolution arrays for the deployed viewer."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from catalog import FLUX_MODES, SPECTRA
from make_shared_plotly import load_flux_modes


FORMAT_VERSION = 2
PROCESSING_VERSION = "2026-07-20-r100000-v1"


def file_digest(path: Path) -> dict[str, str | int]:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    stat = path.stat()
    return {"path": str(path), "size": stat.st_size, "sha256": digest.hexdigest()}


def source_records(
    data_root: Path,
    synthe_root: Path,
    config: dict,
) -> list[dict[str, str | int]]:
    records = []
    for group in ("cwc_files", "officialmain_files"):
        for relative in config[group]:
            path = data_root / relative
            if not path.is_file():
                raise FileNotFoundError(f"Missing source model: {path}")
            record = file_digest(path)
            record["path"] = relative
            records.append(record)
    synthe_path = synthe_root / config["synthe_file"]
    if not synthe_path.is_file():
        raise FileNotFoundError(f"Missing source model: {synthe_path}")
    record = file_digest(synthe_path)
    record["path"] = f"synthe/grid_v2026/{config['synthe_file']}"
    records.append(record)
    return records


def fingerprint(spectrum_key: str, config: dict, sources: list[dict]) -> str:
    payload = {
        "format_version": FORMAT_VERSION,
        "processing_version": PROCESSING_VERSION,
        "spectrum_key": spectrum_key,
        "config": config,
        "sources": sources,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def atomic_save_array(path: Path, values: np.ndarray, dtype: str) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("wb") as stream:
        np.save(stream, np.ascontiguousarray(values, dtype=dtype), allow_pickle=False)
    os.replace(temporary, path)


def atomic_write_json(path: Path, value: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def prepare_spectrum(
    spectrum_key: str,
    config: dict,
    data_root: Path,
    synthe_root: Path,
    output_root: Path,
    *,
    force: bool,
) -> tuple[str, dict]:
    directory = output_root / spectrum_key
    directory.mkdir(parents=True, exist_ok=True)
    metadata_path = directory / "metadata.json"

    print(f"[{spectrum_key}] hashing seven source files", flush=True)
    sources = source_records(data_root, synthe_root, config)
    current_fingerprint = fingerprint(spectrum_key, config, sources)
    if metadata_path.is_file() and not force:
        previous = json.loads(metadata_path.read_text(encoding="utf-8"))
        arrays_exist = (directory / "wave.npy").is_file() and all(
            (directory / f"{mode}_{source}.npy").is_file()
            for mode in FLUX_MODES
            for source in ("synthe", "korg", "korg_official")
        )
        if previous.get("fingerprint") == current_fingerprint and arrays_exist:
            print(f"[{spectrum_key}] unchanged; using prepared arrays", flush=True)
            return "unchanged", previous

    print(f"[{spectrum_key}] reading, converting, and convolving", flush=True)
    wave, modes = load_flux_modes(
        data_root,
        cwc_files=config["cwc_files"],
        officialmain_files=config["officialmain_files"],
        synthe_file=config["synthe_file"],
        synthe_root=synthe_root,
    )
    if not np.all(np.isfinite(wave)) or not np.all(np.diff(wave) > 0):
        raise ValueError(f"Invalid wavelength grid for {spectrum_key}")
    atomic_save_array(directory / "wave.npy", wave, "<f8")

    array_metadata = {"wave": {"dtype": "float64", "samples": int(wave.size)}}
    for mode_key, (synthe, korg, korg_official, _ratio, _official_ratio) in modes.items():
        for source, values in (
            ("synthe", synthe),
            ("korg", korg),
            ("korg_official", korg_official),
        ):
            converted = np.asarray(values, dtype="<f4")
            if not np.all(np.isfinite(converted)):
                raise ValueError(f"Non-finite float32 values for {spectrum_key}/{mode_key}/{source}")
            name = f"{mode_key}_{source}"
            atomic_save_array(directory / f"{name}.npy", converted, "<f4")
            array_metadata[name] = {"dtype": "float32", "samples": int(converted.size)}

    metadata = {
        "format_version": FORMAT_VERSION,
        "processing_version": PROCESSING_VERSION,
        "spectrum_key": spectrum_key,
        "label": config["label"],
        "title": config["title"],
        "fingerprint": current_fingerprint,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": sources,
        "arrays": array_metadata,
    }
    atomic_write_json(metadata_path, metadata)
    print(f"[{spectrum_key}] wrote {wave.size:,} samples", flush=True)
    return "rebuilt", metadata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-root",
        type=Path,
        required=True,
        help="Root containing the Korg grid/spec directory",
    )
    parser.add_argument(
        "--synthe-root",
        type=Path,
        required=True,
        help="Root containing the finalized SYNTHE .spec files",
    )
    parser.add_argument("--output", type=Path, default=Path("data/prepared"))
    parser.add_argument("--force", action="store_true", help="Rebuild even when source hashes match")
    parser.add_argument(
        "--only",
        action="append",
        choices=list(SPECTRA),
        help="Prepare only this catalog key; may be supplied more than once",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output_root = args.output.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    selected = args.only or list(SPECTRA)
    statuses = {}
    for spectrum_key in selected:
        status, _metadata = prepare_spectrum(
            spectrum_key,
            SPECTRA[spectrum_key],
            args.data_root.resolve(),
            args.synthe_root.resolve(),
            output_root,
            force=args.force,
        )
        statuses[spectrum_key] = status
        # Astropy's large ASCII/table intermediates can otherwise remain in the
        # process allocator across catalog entries and inflate peak memory.
        gc.collect()

    available = {}
    for spectrum_key in SPECTRA:
        metadata_path = output_root / spectrum_key / "metadata.json"
        if metadata_path.is_file():
            available[spectrum_key] = json.loads(metadata_path.read_text(encoding="utf-8"))["fingerprint"]
    manifest = {
        "format_version": FORMAT_VERSION,
        "processing_version": PROCESSING_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "spectra": available,
    }
    atomic_write_json(output_root / "manifest.json", manifest)
    print("Prepared data:", ", ".join(f"{key}={value}" for key, value in statuses.items()))


if __name__ == "__main__":
    main()
