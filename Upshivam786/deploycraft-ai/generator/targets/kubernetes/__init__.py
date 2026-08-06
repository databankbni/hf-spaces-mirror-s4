"""
generator/targets/kubernetes package
---------------------------------------
One module per Kubernetes resource kind, each implementing
KubernetesResourceGenerator (base.py). generator/targets/kubernetes_target.py
orchestrates all of them against a single KubernetesContext (built by
rules/kubernetes_rules.py) and assembles their output into one
DeploymentArtifact.

Adding a new resource kind (NetworkPolicy, RBAC Role/RoleBinding,
ServiceMonitor, ...): implement KubernetesResourceGenerator in a new
module here, add a Jinja2 template under templates/kubernetes/, and
register an instance in kubernetes_target.py's generator list. Nothing
else needs to change.
"""

from generator.targets.kubernetes.base import KubernetesResourceGenerator
from generator.targets.kubernetes.namespace_resource import NamespaceResourceGenerator
from generator.targets.kubernetes.deployment_resource import DeploymentResourceGenerator
from generator.targets.kubernetes.service_resource import ServiceResourceGenerator
from generator.targets.kubernetes.ingress_resource import IngressResourceGenerator
from generator.targets.kubernetes.configmap_resource import ConfigMapResourceGenerator
from generator.targets.kubernetes.secret_resource import SecretResourceGenerator
from generator.targets.kubernetes.hpa_resource import HpaResourceGenerator
from generator.targets.kubernetes.persistent_volume_resource import PersistentVolumeResourceGenerator

__all__ = [
    "KubernetesResourceGenerator",
    "NamespaceResourceGenerator",
    "DeploymentResourceGenerator",
    "ServiceResourceGenerator",
    "IngressResourceGenerator",
    "ConfigMapResourceGenerator",
    "SecretResourceGenerator",
    "HpaResourceGenerator",
    "PersistentVolumeResourceGenerator",
]
