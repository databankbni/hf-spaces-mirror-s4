"""
generator/security_generator.py
-----------------------------------
Renders SECURITY.md. The configuration checklist (pass/warn verdicts) is
computed deterministically from InfraConfig; the narrative "why"/
recommendation text is quoted directly from the ArchitectureAdvisor's
existing ArchitectureAdvice (advice.security_recommendations,
advice.risks) — no additional LLM call is made here.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.advice import ArchitectureAdvice
from utils.markdown_helpers import render_bullets

_TLS_CAPABLE_TARGETS = ("Kubernetes", "Cloud Run", "Azure Container Apps", "AWS ECS")


def _checklist(config: InfraConfig) -> list[str]:
    items: list[str] = []

    if config.auth != "None":
        items.append(f"✅ Authentication: **{config.auth}** selected.")
    else:
        items.append("⚠️ Authentication: none selected — add OAuth2/OIDC or API Key auth before production use.")

    if config.deployment_target in _TLS_CAPABLE_TARGETS:
        items.append(f"✅ TLS/HTTPS: managed certificates available via **{config.deployment_target}**.")
    else:
        items.append(f"⚠️ TLS/HTTPS: **{config.deployment_target}** has no built-in TLS termination — front it with a reverse proxy or load balancer.")

    has_data_services = any(x != "None" for x in (config.database, config.cache, config.vector_db))
    if has_data_services:
        items.append("✅ Secrets management: credentials for active data services are isolated into Secret/Secret Manager resources in the generated manifests.")
    else:
        items.append("ℹ️ Secrets management: no data-service credentials to manage for this configuration.")

    if config.cicd != "None":
        items.append(f"✅ CI/CD: **{config.cicd}** selected — a natural place to add image scanning and dependency audits.")
    else:
        items.append("⚠️ CI/CD: none selected — add a pipeline so image scanning/linting can run before every deploy.")

    items.append("ℹ️ RBAC and NetworkPolicy manifests are not yet auto-generated for this project — add them to your cluster config manually.")
    return items


class SecurityReportGenerator:
    """Generates SECURITY.md from an InfraConfig plus the existing ArchitectureAdvice."""

    def generate(self, config: InfraConfig, advice: ArchitectureAdvice | None = None) -> str:
        checklist = _checklist(config)
        ai_recommendations = advice.security_recommendations if advice else []
        risks = advice.risks if advice else []

        return (
            f"# Security Report\n\n"
            f"## Configuration Checklist\n{render_bullets(checklist)}\n\n"
            f"## AI-Identified Recommendations\n{render_bullets(ai_recommendations)}\n\n"
            f"## Potential Risks\n{render_bullets(risks)}\n"
        )
