"""Read deployment-ready spectral arrays without scientific I/O dependencies."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


ARRAY_NAMES = tuple(
    f"{mode}_{source}"
    for mode in ("normalized", "fnu", "flambda")
    for source in ("synthe", "korg", "korg_official")
)

FluxSeries = tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
]


def load_prepared_catalog(
    root: Path,
    spectrum_configs: dict,
    flux_modes: dict,
) -> dict[str, tuple[np.ndarray, dict[str, FluxSeries]]]:
    """Load memory-mapped prepared arrays and calculate inexpensive ratios."""
    root = Path(root)
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Prepared-data manifest not found at {manifest_path}. Run prepare_data.py first."
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format_version") != 2:
        raise ValueError(f"Unsupported prepared-data format: {manifest.get('format_version')}")

    catalog = {}
    for spectrum_key in spectrum_configs:
        if spectrum_key not in manifest.get("spectra", {}):
            raise ValueError(f"Spectrum {spectrum_key!r} is absent from {manifest_path}")
        directory = root / spectrum_key
        metadata_path = directory / "metadata.json"
        if not metadata_path.is_file():
            raise FileNotFoundError(f"Missing prepared spectrum: {metadata_path}")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("spectrum_key") != spectrum_key:
            raise ValueError(f"Prepared metadata key mismatch in {metadata_path}")
        if metadata.get("fingerprint") != manifest["spectra"][spectrum_key]:
            raise ValueError(f"Prepared fingerprint mismatch for {spectrum_key}")

        wave = np.load(directory / "wave.npy", mmap_mode="r")
        modes = {}
        for mode_key in flux_modes:
            synthe = np.load(directory / f"{mode_key}_synthe.npy", mmap_mode="r")
            korg = np.load(directory / f"{mode_key}_korg.npy", mmap_mode="r")
            korg_official = np.load(
                directory / f"{mode_key}_korg_official.npy", mmap_mode="r"
            )
            if (
                synthe.shape != wave.shape
                or korg.shape != wave.shape
                or korg_official.shape != wave.shape
            ):
                raise ValueError(f"Array shape mismatch for {spectrum_key}/{mode_key}")
            modes[mode_key] = (
                synthe,
                korg,
                korg_official,
                synthe / korg,
                synthe / korg_official,
            )
        catalog[spectrum_key] = (wave, modes)
    return catalog
