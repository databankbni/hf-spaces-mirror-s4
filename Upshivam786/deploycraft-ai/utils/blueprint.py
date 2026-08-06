"""
utils/blueprint.py
-------------------
`Blueprint` is the single shared output object for a generation run.

Each layer of the pipeline populates exactly one part of this object:
    - advisor/architecture_advisor.py  -> advice
    - generator/mermaid_generator.py    -> mermaid
    - generator/targets/*               -> deployment_target_id + deployment_artifact
      (exactly ONE target generator runs per run — whichever the user
      selected — so the Blueprint only ever carries artifacts relevant
      to that choice, never every possible deployment target at once)
    - generator/github_actions_generator.py, security/monitoring/cost -> their fields

Keeping this in one dataclass means:
    - BlueprintController only orchestrates calls and assembles the
      final object; it never builds YAML/Markdown content itself.
    - The Gradio UI has one object to read from when populating the
      preview tabs — and since `deployment_artifact` is target-agnostic,
      the UI only ever shows/exports the artifact for the target the
      user actually selected.
    - zip_generator.py has one object to read from when packaging the
      downloadable ZIP.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from utils.advice import ArchitectureAdvice
from utils.deployment_artifact import DeploymentArtifact
from utils.architecture_score import ArchitectureScore


@dataclass
class Blueprint:
    """Aggregated output of a full blueprint generation run."""

    # AI reasoning layer output (advisor/architecture_advisor.py). Populated
    # BEFORE generation, per the project's pipeline order:
    #   InfraConfig -> rules -> ArchitectureAdvisor -> Blueprint -> generators
    advice: ArchitectureAdvice | None = None

    # Deterministic 0-100 Architecture Score, computed from InfraConfig +
    # the advice above (no additional LLM call) — see rules/scoring_rules.py.
    score: ArchitectureScore | None = None

    # Single-file artifacts
    mermaid: str = ""
    github_actions: str = ""
    security_report: str = ""
    monitoring_report: str = ""
    cost_estimate: str = ""

    # Deployment-target-specific output. Exactly one target generator runs
    # per Blueprint (see generator/targets/registry.py) — whichever
    # `deployment_target_id` the user selected in the form. This is what
    # makes the UI/export "only show artifacts relevant to the selected
    # deployment target" true by construction, not by UI-side filtering.
    deployment_target_id: str = ""
    deployment_tab_label: str = ""  # e.g. "🐳 Docker Compose" — from the target generator
    deployment_artifact: DeploymentArtifact | None = None

    # Catch-all for any other generated file that should end up in the ZIP
    # but doesn't need its own dedicated preview tab (e.g. README.md).
    extra_files: dict[str, str] = field(default_factory=dict)

    @property
    def deployment_preview(self) -> str:
        """Concatenated preview text for the UI's single deployment-artifact tab."""
        return self.deployment_artifact.preview if self.deployment_artifact else ""

    @property
    def deployment_preview_language(self) -> str:
        return self.deployment_artifact.preview_language if self.deployment_artifact else "yaml"

    def all_files(self) -> dict[str, str]:
        """
        Return every generated artifact as a flat {path: content} mapping,
        ready to hand to zip_generator.py.
        """
        files: dict[str, str] = {}
        if self.advice is not None:
            files["ADVISORY.md"] = self.advice.to_markdown()
        if self.score is not None:
            files["ARCHITECTURE_SCORE.md"] = self.score.to_markdown()
        if self.mermaid:
            files["architecture.mmd"] = self.mermaid
            # .mmd alone isn't openable by most users without a Mermaid-
            # aware tool. Wrapping the same source in a fenced ```mermaid
            # block inside a .md file makes it render immediately in
            # GitHub, GitLab, VS Code's Markdown preview, Obsidian, etc.
            files["architecture.md"] = (
                f"# Architecture Diagram\n\n```mermaid\n{self.mermaid}```\n"
            )
        if self.deployment_artifact is not None:
            files.update(self.deployment_artifact.files)
        if self.github_actions:
            files["github-actions.yml"] = self.github_actions
        if self.security_report:
            files["SECURITY.md"] = self.security_report
        if self.monitoring_report:
            files["MONITORING.md"] = self.monitoring_report
        if self.cost_estimate:
            files["COST_ESTIMATE.md"] = self.cost_estimate
        files.update(self.extra_files)
        return files
