"""
generator/targets/kubernetes/service_resource.py
-------------------------------------------------------
Generates service-<service>.yaml — one ClusterIP Service per active
service that exposes at least one container port.
"""

from __future__ import annotations

from utils.template_env import get_env
from rules.kubernetes_rules import KubernetesContext
from generator.targets.kubernetes.base import KubernetesResourceGenerator


class ServiceResourceGenerator(KubernetesResourceGenerator):
    TEMPLATE_NAME = "kubernetes/service.yaml.j2"

    def generate(self, context: KubernetesContext) -> dict[str, str]:
        template = get_env().get_template(self.TEMPLATE_NAME)
        files: dict[str, str] = {}
        for service in context.service_views:
            if not service.container_ports:
                continue
            content = template.render(namespace=context.namespace, labels=context.labels, service=service)
            files[f"service-{service.name}.yaml"] = content
        return files
