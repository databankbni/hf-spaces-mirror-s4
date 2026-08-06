"""
generator/targets/kubernetes/namespace_resource.py
---------------------------------------------------------
Generates namespace.yaml. Always applicable — every Kubernetes deployment
target run gets its own namespace, scoped to the project name.
"""

from __future__ import annotations

from utils.template_env import get_env
from rules.kubernetes_rules import KubernetesContext
from generator.targets.kubernetes.base import KubernetesResourceGenerator


class NamespaceResourceGenerator(KubernetesResourceGenerator):
    TEMPLATE_NAME = "kubernetes/namespace.yaml.j2"

    def generate(self, context: KubernetesContext) -> dict[str, str]:
        template = get_env().get_template(self.TEMPLATE_NAME)
        content = template.render(namespace=context.namespace, labels=context.labels)
        return {"namespace.yaml": content}
