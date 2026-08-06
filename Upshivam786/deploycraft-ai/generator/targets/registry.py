"""
generator/targets/registry.py
---------------------------------
Maps a `deployment_target` selection (from the UI dropdown / InfraConfig)
to the DeploymentTargetGenerator responsible for it.

To add a new deployment target:
    1. Implement DeploymentTargetGenerator in a new module here.
    2. Register an instance in _REGISTRY below.
    3. Add its `target_id` string to app.py's DEPLOYMENT_TARGETS list.

Nothing else — Blueprint, BlueprintController, the UI's preview tab —
needs to change.
"""

from __future__ import annotations

from generator.targets.base import DeploymentTargetGenerator
from generator.targets.docker_compose_target import DockerComposeTargetGenerator
from generator.targets.kubernetes_target import KubernetesTargetGenerator
from generator.targets.cloud_run_target import CloudRunTargetGenerator
from generator.targets.azure_container_apps_target import AzureContainerAppsTargetGenerator
from generator.targets.aws_ecs_target import AwsEcsTargetGenerator

_REGISTRY: dict[str, DeploymentTargetGenerator] = {
    gen.target_id: gen
    for gen in (
        DockerComposeTargetGenerator(),
        KubernetesTargetGenerator(),
        CloudRunTargetGenerator(),
        AzureContainerAppsTargetGenerator(),
        AwsEcsTargetGenerator(),
    )
}


def get_target_generator(target_id: str) -> DeploymentTargetGenerator | None:
    """Return the generator registered for `target_id`, or None if unrecognized."""
    return _REGISTRY.get(target_id)


def all_target_ids() -> list[str]:
    """All deployment target ids currently registered — backs the UI dropdown."""
    return list(_REGISTRY.keys())
