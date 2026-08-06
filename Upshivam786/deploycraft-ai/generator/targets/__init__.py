"""
generator/targets package
---------------------------
Deployment-target-specific generators: Docker Compose, Kubernetes, Cloud
Run, Azure Container Apps, AWS ECS. Each implements the common
`DeploymentTargetGenerator` interface (base.py) and is looked up via
`registry.get_target_generator(target_id)` — nothing outside this package
branches on "which deployment target is it" directly.
"""

from generator.targets.base import DeploymentTargetGenerator
from generator.targets.registry import get_target_generator, all_target_ids

__all__ = ["DeploymentTargetGenerator", "get_target_generator", "all_target_ids"]
