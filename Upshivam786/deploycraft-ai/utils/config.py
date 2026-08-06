"""
utils/config.py
----------------
Lightweight, typed representation of a user's infrastructure choices.

Lets the Gradio UI and the rest of the pipeline pass a single well-typed
object around instead of a long positional tuple.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class InfraConfig:
    """Typed snapshot of all fields collected from the sidebar form."""

    project_name: str
    app_framework: str
    cloud_provider: str
    deployment_target: str
    database: str
    vector_db: str
    cache: str
    cicd: str
    monitoring: str
    auth: str
    num_users: str
    budget: str
    high_availability: bool

    def as_markdown(self) -> str:
        """Human-readable summary, used for the config preview panel."""
        rows = [
            ("Project Name", self.project_name),
            ("Application Framework", self.app_framework),
            ("Cloud Provider", self.cloud_provider),
            ("Deployment Target", self.deployment_target),
            ("Database", self.database),
            ("Vector Database", self.vector_db),
            ("Cache", self.cache),
            ("CI/CD", self.cicd),
            ("Monitoring", self.monitoring),
            ("Authentication", self.auth),
            ("Number of Users", self.num_users),
            ("Budget", self.budget),
            ("High Availability", "Yes" if self.high_availability else "No"),
        ]
        lines = ["**Selected Configuration:**\n"]
        lines += [f"- **{label}:** {value}" for label, value in rows]
        return "\n".join(lines)
