"""
generator/targets/kubernetes/persistent_volume_resource.py
------------------------------------------------------------------
Generates persistentvolumeclaim-<volume>.yaml — one PVC per volume
declared by any service in the KubernetesContext. Only applicable when
at least one active service needs persistent storage (e.g. Postgres,
Redis, Qdrant); returns {} otherwise.

Deliberately emits only PersistentVolumeClaims, not PersistentVolumes:
most production clusters use dynamic provisioning (a StorageClass
satisfies the PVC automatically), so a hand-authored PV object is
usually unnecessary and would need cluster-specific details (host paths,
cloud disk IDs) this tool has no way to know. The module is still named
for the PV concept per the project's resource taxonomy, and is the
natural place to add a static PersistentVolume template later if a
target environment requires one.
"""

from __future__ import annotations

from utils.template_env import get_env
from rules.kubernetes_rules import KubernetesContext
from generator.targets.kubernetes.base import KubernetesResourceGenerator


class PersistentVolumeResourceGenerator(KubernetesResourceGenerator):
    TEMPLATE_NAME = "kubernetes/persistentvolumeclaim.yaml.j2"

    def generate(self, context: KubernetesContext) -> dict[str, str]:
        template = get_env().get_template(self.TEMPLATE_NAME)
        files: dict[str, str] = {}
        seen_volumes: set[str] = set()
        for service in context.service_views:
            for vm in service.volume_mounts:
                if vm.name in seen_volumes:
                    continue
                seen_volumes.add(vm.name)
                content = template.render(
                    namespace=context.namespace, labels=context.labels,
                    volume_name=vm.name, size=vm.size,
                )
                files[f"persistentvolumeclaim-{vm.name}.yaml"] = content
        return files
