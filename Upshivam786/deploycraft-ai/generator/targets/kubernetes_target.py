"""
generator/targets/kubernetes_target.py
-------------------------------------------
Deployment target: "Kubernetes".

This class does ONE thing: build a KubernetesContext (via
rules/kubernetes_rules.py), run every resource generator under
generator/targets/kubernetes/ against it, and assemble the results into
a single DeploymentArtifact. It contains no manifest-rendering logic of
its own — that's each resource generator's job — and no infrastructure
decision logic — that's rules/kubernetes_rules.py's job.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.deployment_artifact import DeploymentArtifact
from rules.kubernetes_rules import build_kubernetes_context
from generator.targets.base import DeploymentTargetGenerator
from generator.targets.kubernetes import (
    KubernetesResourceGenerator,
    NamespaceResourceGenerator,
    ConfigMapResourceGenerator,
    SecretResourceGenerator,
    PersistentVolumeResourceGenerator,
    DeploymentResourceGenerator,
    ServiceResourceGenerator,
    IngressResourceGenerator,
    HpaResourceGenerator,
)


class KubernetesTargetGenerator(DeploymentTargetGenerator):
    """Generates a full set of Kubernetes manifests for the 'Kubernetes' deployment target."""

    target_id = "Kubernetes"
    display_name = "Kubernetes"
    tab_label = "☸️ Kubernetes"

    def __init__(self) -> None:
        # Order here only affects preview/ZIP file ordering, not correctness
        # — dependencies (namespace/configmap/secret/pvc) are listed first
        # purely for a more logical reading order in the exported files.
        self._resource_generators: list[KubernetesResourceGenerator] = [
            NamespaceResourceGenerator(),
            ConfigMapResourceGenerator(),
            SecretResourceGenerator(),
            PersistentVolumeResourceGenerator(),
            DeploymentResourceGenerator(),
            ServiceResourceGenerator(),
            IngressResourceGenerator(),
            HpaResourceGenerator(),
        ]

    def generate(self, config: InfraConfig) -> DeploymentArtifact:
        context = build_kubernetes_context(config)

        files: dict[str, str] = {}
        for resource_gen in self._resource_generators:
            files.update(resource_gen.generate(context))

        # Prefix every manifest under k8s/ so it doesn't collide with other
        # deployment targets' files if multiple runs' outputs are combined.
        prefixed = {f"k8s/{name}": content for name, content in files.items()}
        return DeploymentArtifact(files=prefixed, preview_language="yaml")
