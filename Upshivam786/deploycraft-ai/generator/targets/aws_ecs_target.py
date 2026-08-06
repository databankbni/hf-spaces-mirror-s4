"""
generator/targets/aws_ecs_target.py
------------------------------------------
Deployment target: "AWS ECS". Will emit an ECS task definition (JSON,
registrable via `aws ecs register-task-definition`) using a Jinja2
template under templates/aws_ecs/. Not yet implemented.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.deployment_artifact import DeploymentArtifact
from generator.targets.base import DeploymentTargetGenerator


class AwsEcsTargetGenerator(DeploymentTargetGenerator):
    """Generates an ECS task definition for the 'AWS ECS' deployment target."""

    target_id = "AWS ECS"
    display_name = "AWS ECS"
    tab_label = "🟧 AWS ECS"

    def generate(self, config: InfraConfig) -> DeploymentArtifact:
        raise NotImplementedError("AwsEcsTargetGenerator is not yet implemented.")
