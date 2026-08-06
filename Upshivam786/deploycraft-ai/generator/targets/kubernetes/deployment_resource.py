"""
generator/targets/kubernetes/deployment_resource.py
---------------------------------------------------------
Generates deployment-<service>.yaml — one Deployment per active service
in the KubernetesContext (the app itself, plus any cache/database/vector-
database dependency). Container image, ports, env-var wiring, and volume
mounts all come from rules/kubernetes_rules.py's pre-computed
KubernetesServiceView; this module only renders them.
"""

from __future__ import annotations

from utils.template_env import get_env
from rules.kubernetes_rules import KubernetesContext
from generator.targets.kubernetes.base import KubernetesResourceGenerator


class DeploymentResourceGenerator(KubernetesResourceGenerator):
    TEMPLATE_NAME = "kubernetes/deployment.yaml.j2"

    def generate(self, context: KubernetesContext) -> dict[str, str]:
        template = get_env().get_template(self.TEMPLATE_NAME)
        files: dict[str, str] = {}
        for service in context.service_views:
            content = template.render(namespace=context.namespace, labels=context.labels, service=service)
            files[f"deployment-{service.name}.yaml"] = content
        return files
