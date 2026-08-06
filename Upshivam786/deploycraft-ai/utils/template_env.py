"""
utils/template_env.py
----------------------
Single shared Jinja2 Environment, rooted at the project's `templates/`
directory. Every generator module imports `get_env()` from here instead
of constructing its own `jinja2.Environment`, so template loading, auto-
escaping behavior, and trim/lstrip settings stay consistent project-wide.
"""

from __future__ import annotations

from pathlib import Path
from functools import lru_cache

from jinja2 import Environment, FileSystemLoader, StrictUndefined

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


@lru_cache(maxsize=1)
def get_env() -> Environment:
    """
    Return a cached Jinja2 Environment configured for YAML/text templates.

    - `StrictUndefined` so a missing template variable raises immediately
      instead of silently rendering an empty string into infra YAML.
    - `trim_blocks` / `lstrip_blocks` for clean whitespace in generated
      YAML (important since indentation is semantically meaningful there).
    - autoescape is off: these templates render YAML/Markdown/Mermaid,
      not HTML, so HTML-escaping would corrupt the output.
    """
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATES_DIR)),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        autoescape=False,  # noqa: S701 - intentional, output is YAML/Markdown, not HTML
    )
