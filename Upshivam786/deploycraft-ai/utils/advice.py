"""
utils/advice.py
------------------
Typed representation of the ArchitectureAdvisor's reasoning output.

This is the ONLY object LLM-generated content is allowed to populate.
The separation between AI reasoning and infra generation is enforced by
import boundaries, not just convention: `generator/*` modules never
import from `advisor/`, and `advisor/*` modules never import from
`generator/`. Both sides only share `rules/` (decisions) and this file
(the reasoning schema).
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields

from utils.markdown_helpers import render_bullets, render_numbered
from utils.config import InfraConfig


@dataclass
class ArchitectureAdvice:
    """Structured reasoning produced by ArchitectureAdvisor for one InfraConfig."""

    deployment_target_rationale: str = ""
    database_rationale: str = ""
    vector_db_rationale: str = ""
    scalability_recommendations: list[str] = field(default_factory=list)
    high_availability_recommendations: list[str] = field(default_factory=list)
    security_recommendations: list[str] = field(default_factory=list)
    monitoring_recommendations: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)
    alternative_architectures: list[str] = field(default_factory=list)

    # Explainability fields — purely informational. Generators (Docker,
    # Kubernetes, etc.) must never branch on these; they exist only so the
    # UI/report can show the user HOW confident the advisor is and WHY it
    # reached its conclusions.
    confidence: int = 0                              # 0-100
    decision_trace: list[str] = field(default_factory=list)  # ordered reasoning steps

    # Provenance — lets the UI/report be honest about whether this came
    # from a real model call, the offline mock, or a safety-net fallback.
    source: str = "unknown"  # "huggingface" | "mock" | "fallback"

    # Maps the internal `source` value to user-facing wording. Kept here
    # (one place) rather than duplicated wherever `source` is displayed,
    # so the UI never shows raw implementation terms like "mock" or
    # "fallback" — or an env var name — directly to the user.
    _SOURCE_DISPLAY_NAMES = {
        "huggingface": "Hugging Face LLM",
        "mock": "Offline Example Reasoning",
        "fallback": "AI Reasoning Unavailable (baseline guidance shown)",
    }

    @property
    def source_display_name(self) -> str:
        """User-facing label for `source` — never expose internal terms directly."""
        return self._SOURCE_DISPLAY_NAMES.get(self.source, "Unknown Reasoning Source")

    def __post_init__(self) -> None:
        # Defensively clamp/coerce confidence: models occasionally return
        # floats, strings, or out-of-range values for numeric fields.
        try:
            self.confidence = max(0, min(100, int(round(float(self.confidence)))))
        except (TypeError, ValueError):
            self.confidence = 0

    @classmethod
    def from_dict(cls, data: dict) -> "ArchitectureAdvice":
        """Build from parsed JSON, ignoring unknown keys, defaulting missing ones."""
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def to_markdown(self) -> str:
        """
        Render this advice as a Markdown report section. Used both for the
        UI's "AI Insights" tab and as an input the Security/Monitoring/Cost
        generators can quote from in later steps.
        """

        return (
            f"## 🧠 Architecture Advisor Reasoning\n\n"
            f"*AI Reasoning Source: {self.source_display_name} · Confidence: {self.confidence}/100*\n\n"
            f"### Deployment Target\n{self.deployment_target_rationale or '_Not provided._'}\n\n"
            f"### Database Choice\n{self.database_rationale or '_Not provided._'}\n\n"
            f"### Vector Database Choice\n{self.vector_db_rationale or '_Not provided._'}\n\n"
            f"### Scalability Recommendations\n{render_bullets(self.scalability_recommendations)}\n\n"
            f"### High Availability Recommendations\n{render_bullets(self.high_availability_recommendations)}\n\n"
            f"### Security Recommendations\n{render_bullets(self.security_recommendations)}\n\n"
            f"### Monitoring Recommendations\n{render_bullets(self.monitoring_recommendations)}\n\n"
            f"### Potential Risks\n{render_bullets(self.risks)}\n\n"
            f"### Alternative Architectures Considered\n{render_bullets(self.alternative_architectures)}\n\n"
            f"### Decision Trace\n{render_numbered(self.decision_trace)}\n"
        )

    def to_narrative(self, config: InfraConfig) -> str:
        """
        Compose a short, recruiter-friendly paragraph explaining the
        generated architecture in plain English. Built entirely from this
        object's existing fields plus the InfraConfig that produced them —
        no additional LLM call. Powers the UI's "Explain This Architecture"
        button.
        """
        sentences: list[str] = []

        sentences.append(
            f"Your {config.app_framework} application deploys to {config.deployment_target} "
            f"to handle {config.num_users} traffic. {self.deployment_target_rationale}".strip()
        )
        if config.cache != "None":
            sentences.append(
                f"{config.cache} is included to reduce load on the database and speed up repeated reads."
            )
        if config.database != "None":
            sentences.append(f"{config.database} stores transactional data. {self.database_rationale}".strip())
        if config.vector_db != "None":
            sentences.append(
                f"{config.vector_db} powers semantic/vector retrieval. {self.vector_db_rationale}".strip()
            )
        if config.monitoring != "None":
            sentences.append(f"{config.monitoring} provides visibility into how the system behaves in production.")
        if config.cicd != "None":
            sentences.append(f"{config.cicd} automates build, test, and deployment on every change.")
        if config.high_availability and self.high_availability_recommendations:
            sentences.append(f"For high availability: {self.high_availability_recommendations[0]}")
        elif self.scalability_recommendations:
            sentences.append(f"For scale: {self.scalability_recommendations[0]}")

        return " ".join(s for s in sentences if s)
