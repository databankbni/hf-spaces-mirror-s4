"""DatasetConfig schema, YAML loader, and AnnData auto-inference."""
from .schema import (
    DatasetConfig, RegistryConfig, DEParams, GSEAParams,
    ResidualProgramParams, SpatialMeta, ClusterGrouping,
)
from .infer import infer_config
from .loader import load_config, dump_config

__all__ = [
    "DatasetConfig", "RegistryConfig", "DEParams", "GSEAParams",
    "ResidualProgramParams", "SpatialMeta", "ClusterGrouping",
    "infer_config", "load_config", "dump_config",
]
