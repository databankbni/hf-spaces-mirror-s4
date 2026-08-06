"""
generator/targets/kubernetes/base.py
-----------------------------------------
Common interface every Kubernetes resource generator implements.

Each resource generator owns exactly one Kubernetes object kind
(Deployment, Service, Ingress, ConfigMap, Secret, HPA, PVC, Namespace)
and renders it purely from a pre-computed KubernetesContext (see
rules/kubernetes_rules.py) — no decision logic lives here, only
rendering. A resource generator that isn't applicable for a given
context (e.g. no PVCs needed because nothing has volumes) simply
returns an empty dict.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from rules.kubernetes_rules import KubernetesContext


class KubernetesResourceGenerator(ABC):
    """One Kubernetes object kind. Returns {filename: yaml_content}."""

    @abstractmethod
    def generate(self, context: KubernetesContext) -> dict[str, str]:
        """Render this resource kind's manifest(s) for `context`. May return {}."""
