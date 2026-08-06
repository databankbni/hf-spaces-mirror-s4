"""YAML <-> DatasetConfig round-trip."""
from __future__ import annotations

from pathlib import Path

import yaml

from .schema import DatasetConfig, RegistryConfig


def load_config(path: str | Path) -> DatasetConfig | RegistryConfig:
    """Load YAML into a DatasetConfig (single) or RegistryConfig (multi).

    Distinguishes by the presence of a ``datasets`` top-level key.
    """
    path = Path(path)
    data = yaml.safe_load(path.read_text())
    if data is None:
        raise ValueError(f"Empty config file: {path}")
    if "datasets" in data:
        return RegistryConfig.model_validate(data)
    return DatasetConfig.model_validate(data)


def dump_config(cfg: DatasetConfig | RegistryConfig, path: str | Path) -> None:
    """Write a config back to YAML. Round-trips cleanly through load_config."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # mode="json" stringifies Path objects so PyYAML doesn't error
    data = cfg.model_dump(mode="json", exclude_none=True)
    path.write_text(yaml.safe_dump(data, sort_keys=False, default_flow_style=False))
