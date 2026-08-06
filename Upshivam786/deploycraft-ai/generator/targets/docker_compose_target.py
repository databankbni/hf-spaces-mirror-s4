"""
generator/targets/docker_compose_target.py
-----------------------------------------------
Deployment target: "Docker Compose". Wrapped behind the
DeploymentTargetGenerator interface so it only runs when the user
actually selected Docker Compose as their deployment target — not
unconditionally for every run.

rules/service_catalog.py remains the single source of truth for WHICH
containers/images/env vars are needed; this module only renders that
decision into Compose YAML via Jinja2. No AI involvement — deterministic.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.deployment_artifact import DeploymentArtifact
from utils.template_env import get_env
from rules.service_catalog import build_compose_spec
from generator.targets.base import DeploymentTargetGenerator


class DockerComposeTargetGenerator(DeploymentTargetGenerator):
    """Generates docker-compose.yml for the 'Docker Compose' deployment target."""

    target_id = "Docker Compose"
    display_name = "Docker Compose"
    tab_label = "🐳 Docker Compose"

    TEMPLATE_NAME = "docker/docker-compose.yml.j2"

    def generate(self, config: InfraConfig) -> DeploymentArtifact:
        spec = build_compose_spec(config)
        template = get_env().get_template(self.TEMPLATE_NAME)
        content = template.render(
            project_name=config.project_name,
            services=spec.services,
            named_volumes=spec.named_volumes,
            vector_db_is_managed=spec.vector_db_is_managed,
        )
        return DeploymentArtifact(files={"docker-compose.yml": content}, preview_language="yaml")
