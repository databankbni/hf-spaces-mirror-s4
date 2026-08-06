"""
generator/targets/azure_container_apps_target.py
-------------------------------------------------------
Deployment target: "Azure Container Apps". Will emit an ACA configuration
(containerapp.yaml, deployable via `az containerapp create --yaml`) using
a Jinja2 template under templates/azure_container_apps/. Not yet implemented.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.deployment_artifact import DeploymentArtifact
from generator.targets.base import DeploymentTargetGenerator


class AzureContainerAppsTargetGenerator(DeploymentTargetGenerator):
    """Generates ACA configuration for the 'Azure Container Apps' deployment target."""

    target_id = "Azure Container Apps"
    display_name = "Azure Container Apps"
    tab_label = "🔷 Azure Container Apps"

    def generate(self, config: InfraConfig) -> DeploymentArtifact:
        raise NotImplementedError("AzureContainerAppsTargetGenerator is not yet implemented.")
