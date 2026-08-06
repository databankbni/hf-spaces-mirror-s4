"""
utils/markdown_helpers.py
------------------------------
Small, shared Markdown list-rendering helpers. Used by ArchitectureAdvice
and the Security/Monitoring report generators, which all render lists of
strings as either bullet points or a numbered decision trace — factored
out here rather than reimplemented in each place.
"""

from __future__ import annotations


def render_bullets(items: list[str]) -> str:
    """Render a list as Markdown bullet points, or a placeholder if empty."""
    return "\n".join(f"- {item}" for item in items) if items else "- _None._"


def render_numbered(items: list[str]) -> str:
    """Render a list as a Markdown numbered list, or a placeholder if empty."""
    if not items:
        return "_None provided._"
    return "\n".join(f"{i}. {item}" for i, item in enumerate(items, start=1))
