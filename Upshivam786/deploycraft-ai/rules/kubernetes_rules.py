"""
rules/kubernetes_rules.py
-----------------------------
Kubernetes-specific deployment decisions, layered on top of
rules/service_catalog.py's ComposeSpec — the SAME source of truth Docker
Compose generation uses for images/ports/env vars/volumes, so a given
InfraConfig produces mutually consistent containers across both targets.

This module decides:
    - namespace naming
    - replica count / HPA sizing (traffic tier + HA requirement)
    - which env vars are ConfigMap data vs. Secret data
    - which volumes need a PersistentVolumeClaim

It contains NO YAML rendering — that's generator/targets/kubernetes/*'s
job. Each resource generator there reads a KubernetesContext built here
and only decides how to format it, never what it should contain.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from utils.config import InfraConfig
from rules.service_catalog import ComposeSpec, build_compose_spec

# Env var name fragments that mark a value as sensitive -> Secret, not ConfigMap.
_SECRET_KEY_HINTS = ("PASSWORD", "SECRET", "KEY", "_URL", "TOKEN")

_HIGH_TRAFFIC_TIERS = ("10,000-100,000/day", "100,000+/day")


def sanitize_dns_label(name: str) -> str:
    """
    Kubernetes object names must be lowercase RFC 1123 labels: only
    `[a-z0-9-]`, starting/ending with an alphanumeric character. Service
    names specifically are capped at 63 characters total, and this
    namespace slug gets combined with suffixes elsewhere (e.g.
    "<namespace>-postgres-hpa"), so it's capped well under 63 to leave
    headroom rather than risking a still-too-long combined name. Also
    reused by Cloud Run (Knative has the same naming constraint) and
    GitHub Actions (as a readable image-tag prefix).
    """
    slug = re.sub(r"[^a-z0-9-]", "-", name.lower()).strip("-")
    slug = slug[:40].strip("-")
    return slug or "app"


def split_env(environment: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """Split a service's environment vars into (configmap_data, secret_data)."""
    configmap_data: dict[str, str] = {}
    secret_data: dict[str, str] = {}
    for key, value in environment.items():
        if any(hint in key.upper() for hint in _SECRET_KEY_HINTS):
            secret_data[key] = value
        else:
            configmap_data[key] = value
    return configmap_data, secret_data


@dataclass(frozen=True)
class ReplicaPlan:
    replicas: int
    enable_hpa: bool
    min_replicas: int
    max_replicas: int
    target_cpu_percent: int = 70


def build_replica_plan(config: InfraConfig) -> ReplicaPlan:
    """
    Decide the app's replica count / HPA sizing from traffic tier + the HA
    requirement. Single source of truth so the Deployment and HPA
    generators can never disagree on replica counts.
    """
    high_traffic = config.num_users in _HIGH_TRAFFIC_TIERS
    if config.high_availability or high_traffic:
        base = 3 if high_traffic else 2
        return ReplicaPlan(replicas=base, enable_hpa=True, min_replicas=base, max_replicas=base * 4)
    return ReplicaPlan(replicas=1, enable_hpa=False, min_replicas=1, max_replicas=1)


@dataclass(frozen=True)
class VolumeMount:
    name: str
    mount_path: str
    size: str = "5Gi"


@dataclass(frozen=True)
class KubernetesServiceView:
    """
    Everything a Kubernetes resource generator needs to know about one
    container (the app itself, or one of its active data-service
    dependencies), pre-computed so no resource generator has to re-derive
    image names, port numbers, or the ConfigMap/Secret split itself.
    """

    name: str
    image: str
    is_app: bool
    container_ports: list[int] = field(default_factory=list)
    configmap_data: dict[str, str] = field(default_factory=dict)
    secret_data: dict[str, str] = field(default_factory=dict)
    volume_mounts: list[VolumeMount] = field(default_factory=list)
    replicas: int = 1
    cpu_request: str = "100m"
    cpu_limit: str = "500m"
    memory_request: str = "128Mi"
    memory_limit: str = "512Mi"

    @property
    def has_configmap(self) -> bool:
        return bool(self.configmap_data)

    @property
    def has_secret(self) -> bool:
        return bool(self.secret_data)


def _build_service_views(
    compose_spec: ComposeSpec, namespace: str, replica_plan: ReplicaPlan
) -> list[KubernetesServiceView]:
    views: list[KubernetesServiceView] = []
    for svc in compose_spec.services:
        container_ports = [int(p.split(":")[1]) for p in svc.ports] if svc.ports else []
        configmap_data, secret_data = split_env(svc.environment)
        volume_mounts = [
            VolumeMount(name=vol.split(":", 1)[0], mount_path=vol.split(":", 1)[1]) for vol in svc.volumes
        ]
        is_app = svc.build_local
        image = (
            f"REPLACE_WITH_YOUR_IMAGE/{namespace}-{svc.name}:latest  # built by CI/CD, see github-actions.yml"
            if is_app
            else svc.image
        )
        views.append(
            KubernetesServiceView(
                name=svc.name,
                image=image,
                is_app=is_app,
                container_ports=container_ports,
                configmap_data=configmap_data,
                secret_data=secret_data,
                volume_mounts=volume_mounts,
                replicas=replica_plan.replicas if is_app else 1,
            )
        )
    return views


@dataclass(frozen=True)
class KubernetesContext:
    """Everything the Kubernetes resource generators need, decided once and shared."""

    config: InfraConfig
    namespace: str
    labels: dict[str, str]
    service_views: list[KubernetesServiceView]
    replica_plan: ReplicaPlan
    enable_ingress: bool
    ingress_host: str

    @property
    def app_service(self) -> KubernetesServiceView:
        return next(sv for sv in self.service_views if sv.is_app)


def build_kubernetes_context(config: InfraConfig) -> KubernetesContext:
    """Translate an InfraConfig into a full KubernetesContext."""
    namespace = sanitize_dns_label(config.project_name)
    labels = {
        "app.kubernetes.io/name": namespace,
        "app.kubernetes.io/managed-by": "ai-mlops-architecture-designer",
    }
    compose_spec = build_compose_spec(config)
    replica_plan = build_replica_plan(config)
    service_views = _build_service_views(compose_spec, namespace, replica_plan)

    return KubernetesContext(
        config=config,
        namespace=namespace,
        labels=labels,
        service_views=service_views,
        replica_plan=replica_plan,
        enable_ingress=True,
        ingress_host=f"{namespace}.example.com",
    )
