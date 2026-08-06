"""
utils/deployment_artifact.py
--------------------------------
Common output shape every deployment-target generator (Docker Compose,
Kubernetes, Cloud Run, Azure Container Apps, AWS ECS, ...) returns.

Lives in `utils/` rather than `generator/targets/` so `Blueprint` can hold
one without `utils` depending on `generator` — the same layering already
used for `ArchitectureAdvice` (advisor output) and `Blueprint` itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DeploymentArtifact:
    """
    Output of a single deployment-target generator's `generate()` call.

    `files` holds every generated file as {relative_path: content} — one
    entry for single-file targets like Docker Compose or Cloud Run's
    service YAML, several for multi-manifest targets like Kubernetes.
    `preview` concatenates them for the UI's single deployment-artifact
    tab; `preview_language` tells the UI's code viewer how to highlight it.
    """

    files: dict[str, str] = field(default_factory=dict)
    preview_language: str = "yaml"

    @property
    def preview(self) -> str:
        if not self.files:
            return ""
        if len(self.files) == 1:
            return next(iter(self.files.values()))
        parts = [f"# --- {name} ---\n{content}" for name, content in self.files.items()]
        return "\n---\n".join(parts)
