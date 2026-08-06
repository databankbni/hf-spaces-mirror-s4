"""
generator/targets/kubernetes/configmap_resource.py
---------------------------------------------------------
Generates configmap-<service>.yaml — one per service that has non-
sensitive environment variables. Which vars are "non-sensitive" is
decided once in rules/kubernetes_rules.py (split_env), not here.
"""

from __future__ import annotations

from utils.template_env import get_env
from rules.kubernetes_rules import KubernetesContext
from generator.targets.kubernetes.base import KubernetesResourceGenerator


class ConfigMapResourceGenerator(KubernetesResourceGenerator):
    TEMPLATE_NAME = "kubernetes/configmap.yaml.j2"

    def generate(self, context: KubernetesContext) -> dict[str, str]:
        template = get_env().get_template(self.TEMPLATE_NAME)
        files: dict[str, str] = {}
        for service in context.service_views:
            if not service.has_configmap:
                continue
            content = template.render(
                namespace=context.namespace, labels=context.labels,
                service_name=service.name, data=service.configmap_data,
            )
            files[f"configmap-{service.name}.yaml"] = content
        return files
