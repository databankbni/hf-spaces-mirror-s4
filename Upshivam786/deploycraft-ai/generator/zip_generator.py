"""
generator/zip_generator.py
------------------------------
Packages every artifact currently held on a Blueprint (via
`Blueprint.all_files()`) into a single downloadable ZIP under the
project's outputs/ directory, ready to hand to Gradio's File component.
"""

from __future__ import annotations

import uuid
import zipfile
from pathlib import Path

from utils.blueprint import Blueprint

_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"


def _safe_filename(project_name: str) -> str:
    slug = "".join(c if c.isalnum() or c in "-_" else "-" for c in project_name.lower()).strip("-")
    return slug or "blueprint"


class ZipGenerator:
    """Packages a Blueprint's generated files into a downloadable project.zip."""

    def generate(self, blueprint: Blueprint, project_name: str) -> str:
        """
        Write every file in `blueprint.all_files()` into a ZIP under
        outputs/, named after the project. Returns the filesystem path
        (Gradio's gr.File component takes a path, not bytes).

        The filename includes a short random suffix, not just the project
        name: on a multi-user deployment (e.g. a shared HF Space), every
        visitor starts from the same default project name ("my-ai-service"),
        so two concurrent users generating at the same time would otherwise
        write to the exact same path — whoever finishes last would silently
        overwrite the other's file, and a download link already handed to
        the first user's browser could end up serving the second user's
        content. The suffix makes that collision effectively impossible
        without changing the visible/expected filename shape.
        """
        _OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        unique_suffix = uuid.uuid4().hex[:8]
        zip_path = _OUTPUT_DIR / f"{_safe_filename(project_name)}-blueprint-{unique_suffix}.zip"

        files = blueprint.all_files()
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for relative_path, content in files.items():
                zf.writestr(relative_path, content)

        return str(zip_path)
