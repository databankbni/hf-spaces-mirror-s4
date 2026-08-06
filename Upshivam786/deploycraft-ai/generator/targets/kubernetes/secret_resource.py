"""
generator/targets/kubernetes/secret_resource.py
-------------------------------------------------------
Generates secret-<service>.yaml — one per service that has sensitive
environment variables (passwords, API keys, connection URLs with
embedded credentials). Which vars count as sensitive is decided once in
rules/kubernetes_rules.py (split_env), not here.
"""

from __future__ import annotations

from utils.template_env import get_env
from rules.kubernetes_rules import KubernetesContext
from generator.targets.kubernetes.base import KubernetesResourceGenerator


class SecretResourceGenerator(KubernetesResourceGenerator):
    TEMPLATE_NAME = "kubernetes/secret.yaml.j2"

    def generate(self, context: KubernetesContext) -> dict[str, str]:
        template = get_env().get_template(self.TEMPLATE_NAME)
        files: dict[str, str] = {}
        for service in context.service_views:
            if not service.has_secret:
                continue
            content = template.render(
                namespace=context.namespace, labels=context.labels,
                service_name=service.name, data=service.secret_data,
            )
            files[f"secret-{service.name}.yaml"] = content
        return files
