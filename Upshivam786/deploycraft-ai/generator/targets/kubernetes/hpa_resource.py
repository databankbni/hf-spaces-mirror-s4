"""
generator/targets/kubernetes/hpa_resource.py
-----------------------------------------------
Generates hpa.yaml for the app service — only when
rules/kubernetes_rules.py's ReplicaPlan decided autoscaling is warranted
(high availability requested, or a high-traffic tier selected).
"""

from __future__ import annotations

from utils.template_env import get_env
from rules.kubernetes_rules import KubernetesContext
from generator.targets.kubernetes.base import KubernetesResourceGenerator


class HpaResourceGenerator(KubernetesResourceGenerator):
    TEMPLATE_NAME = "kubernetes/hpa.yaml.j2"

    def generate(self, context: KubernetesContext) -> dict[str, str]:
        if not context.replica_plan.enable_hpa:
            return {}
        template = get_env().get_template(self.TEMPLATE_NAME)
        content = template.render(
            namespace=context.namespace,
            labels=context.labels,
            service_name=context.app_service.name,
            min_replicas=context.replica_plan.min_replicas,
            max_replicas=context.replica_plan.max_replicas,
            target_cpu_percent=context.replica_plan.target_cpu_percent,
        )
        return {"hpa.yaml": content}
