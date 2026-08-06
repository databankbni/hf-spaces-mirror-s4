"""
generator/targets/cloud_run_target.py
-------------------------------------------
Deployment target: "Cloud Run". Renders a Knative Service manifest
(deployable via `gcloud run services replace`), covering the app
container only — Cloud Run runs a single container per revision, so any
active cache/database/vector-database dependencies are expected to be
reached as managed services (Cloud SQL, Memorystore, etc.) over the
network, not deployed alongside the app.

rules/service_catalog.py remains the source of truth for the app's port
and environment variables (same catalog Docker Compose and Kubernetes
generation use); rules/kubernetes_rules.split_env() is reused — not
duplicated — to decide which of those variables are sensitive enough to
route through Secret Manager instead of a plain env value.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.deployment_artifact import DeploymentArtifact
from utils.template_env import get_env
from rules.service_catalog import build_compose_spec
from rules.kubernetes_rules import sanitize_dns_label, split_env
from generator.targets.base import DeploymentTargetGenerator

_MAX_SCALE_BY_TRAFFIC = {
    "<100/day": 2,
    "100-1,000/day": 5,
    "1,000-10,000/day": 10,
    "10,000-100,000/day": 50,
    "100,000+/day": 100,
}


class CloudRunTargetGenerator(DeploymentTargetGenerator):
    """Generates a Cloud Run service YAML for the 'Cloud Run' deployment target."""

    target_id = "Cloud Run"
    display_name = "Cloud Run"
    tab_label = "☁️ Cloud Run"

    TEMPLATE_NAME = "cloud_run/service.yaml.j2"

    def generate(self, config: InfraConfig) -> DeploymentArtifact:
        namespace = sanitize_dns_label(config.project_name)
        spec = build_compose_spec(config)
        app = next(svc for svc in spec.services if svc.build_local)

        port = int(app.ports[0].split(":")[1]) if app.ports else 8000
        plain_env, secret_env = split_env(app.environment)

        min_scale = 1 if config.high_availability else 0
        max_scale = _MAX_SCALE_BY_TRAFFIC.get(config.num_users, 10)

        cloudsql_instance = None
        if config.database == "Cloud SQL (PostgreSQL)":
            cloudsql_instance = "YOUR_PROJECT:YOUR_REGION:YOUR_INSTANCE  # replace with your Cloud SQL connection name"

        template = get_env().get_template(self.TEMPLATE_NAME)
        content = template.render(
            namespace=namespace,
            image=f"gcr.io/YOUR_PROJECT_ID/{namespace}-app:latest  # built by CI/CD, see github-actions.yml",
            port=port,
            plain_env=plain_env,
            secret_env=secret_env,
            min_scale=min_scale,
            max_scale=max_scale,
            cloudsql_instance=cloudsql_instance,
        )
        return DeploymentArtifact(files={"cloud-run-service.yaml": content}, preview_language="yaml")
