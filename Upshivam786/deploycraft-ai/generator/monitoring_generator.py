"""
generator/monitoring_generator.py
-------------------------------------
Renders MONITORING.md. The healthcheck inventory is read straight from
rules/service_catalog.py — the same catalog Docker Compose and
Kubernetes generation use — so it's guaranteed consistent with what's
actually deployed. Narrative recommendations are quoted from the
ArchitectureAdvisor's existing ArchitectureAdvice — no additional LLM
call is made here.
"""

from __future__ import annotations

from utils.config import InfraConfig
from utils.advice import ArchitectureAdvice
from utils.markdown_helpers import render_bullets
from rules.service_catalog import build_compose_spec


def _healthcheck_inventory(config: InfraConfig) -> list[str]:
    spec = build_compose_spec(config)
    lines: list[str] = []
    for svc in spec.services:
        if svc.healthcheck:
            lines.append(f"✅ `{svc.name}` — `{svc.healthcheck.test}` every {svc.healthcheck.interval}")
        else:
            lines.append(f"ℹ️ `{svc.name}` — no healthcheck defined in the generated manifests")
    return lines


class MonitoringReportGenerator:
    """Generates MONITORING.md from an InfraConfig plus the existing ArchitectureAdvice."""

    def generate(self, config: InfraConfig, advice: ArchitectureAdvice | None = None) -> str:
        if config.monitoring != "None":
            stack_line = f"Selected stack: **{config.monitoring}**."
        else:
            stack_line = "⚠️ No monitoring stack selected — add one before running this in production."

        healthchecks = _healthcheck_inventory(config)
        ai_recommendations = advice.monitoring_recommendations if advice else []

        return (
            f"# Monitoring Report\n\n"
            f"## Stack\n{stack_line}\n\n"
            f"## Healthcheck Inventory\n{render_bullets(healthchecks)}\n\n"
            f"## AI-Identified Recommendations\n{render_bullets(ai_recommendations)}\n"
        )
