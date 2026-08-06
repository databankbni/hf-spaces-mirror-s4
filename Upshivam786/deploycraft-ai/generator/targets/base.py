"""
generator/targets/base.py
-----------------------------
Common interface every deployment-target generator implements. The
Blueprint, BlueprintController, and UI only ever talk to this interface
via the registry (generator/targets/registry.py) — none of them know or
care whether the underlying target is Docker Compose, Kubernetes, Cloud
Run, Azure Container Apps, or AWS ECS.

Adding a new deployment target means: implement this interface in one
new module, register it in registry.py, add its label to the UI dropdown.
Nothing else in the app needs to change.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from utils.config import InfraConfig
from utils.deployment_artifact import DeploymentArtifact


class DeploymentTargetGenerator(ABC):
    """
    One implementation per deployment target.

    `target_id` must exactly match the `deployment_target` value the UI
    dropdown produces — the registry looks up generators by this id.
    """

    target_id: str  # e.g. "Docker Compose" — must match the UI dropdown value
    display_name: str  # e.g. "Docker Compose"
    tab_label: str  # e.g. "🐳 Docker Compose" — shown on the UI's single deployment-artifact tab

    @abstractmethod
    def generate(self, config: InfraConfig) -> DeploymentArtifact:
        """Produce the deployment-target-specific artifact(s) for `config`."""
