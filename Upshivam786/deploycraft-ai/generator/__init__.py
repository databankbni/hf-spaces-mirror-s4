"""
generator package
------------------
Houses all logic responsible for turning a validated InfraConfig into
concrete artifacts. Each module is template-driven (Jinja2) rather than
LLM-driven, per the project's hybrid-architecture design principle:
templates + rules/ produce deterministic infra code; an LLM (Hugging
Face Inference API) is reserved for narrative reasoning/explanation only,
inside advisor/ — never for YAML.

Deployment-target-specific generation (Docker Compose, Kubernetes, Cloud
Run, Azure Container Apps, AWS ECS) lives under generator/targets/, behind
a common DeploymentTargetGenerator interface — see generator/targets/base.py
and generator/targets/registry.py. This module only runs the generator for
whichever target the user actually selected, so the UI never shows or
exports artifacts irrelevant to their chosen deployment target.

Other modules (not deployment-target-specific):
    mermaid_generator.py         - architecture.mmd
    github_actions_generator.py  - github-actions.yml
    security_generator.py        - SECURITY.md
    monitoring_generator.py      - MONITORING.md
    cost_generator.py            - COST_ESTIMATE.md
    zip_generator.py             - project.zip
"""

from generator.mermaid_generator import MermaidGenerator
from generator.github_actions_generator import GitHubActionsGenerator
from generator.security_generator import SecurityReportGenerator
from generator.monitoring_generator import MonitoringReportGenerator
from generator.cost_generator import CostEstimateGenerator
from generator.zip_generator import ZipGenerator

__all__ = [
    "MermaidGenerator",
    "GitHubActionsGenerator",
    "SecurityReportGenerator",
    "MonitoringReportGenerator",
    "CostEstimateGenerator",
    "ZipGenerator",
]


