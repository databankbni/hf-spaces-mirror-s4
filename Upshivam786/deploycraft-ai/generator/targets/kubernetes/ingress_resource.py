"""
generator/targets/kubernetes/ingress_resource.py
-------------------------------------------------------
Generates ingress.yaml — exposes the app service externally over TLS.
Only applicable when context.enable_ingress is True (currently always,
but kept as a gate so a future "internal-only" deployment option can
skip it without touching this module).
"""

from __future__ import annotations

from utils.template_env import get_env
from rules.kubernetes_rules import KubernetesContext
from generator.targets.kubernetes.base import KubernetesResourceGenerator


class IngressResourceGenerator(KubernetesResourceGenerator):
    TEMPLATE_NAME = "kubernetes/ingress.yaml.j2"

    def generate(self, context: KubernetesContext) -> dict[str, str]:
        if not context.enable_ingress:
            return {}
        app = context.app_service
        if not app.container_ports:
            return {}
        template = get_env().get_template(self.TEMPLATE_NAME)
        content = template.render(
            namespace=context.namespace,
            labels=context.labels,
            host=context.ingress_host,
            app_service_name=app.name,
            app_port=app.container_ports[0],
        )
        return {"ingress.yaml": content}
