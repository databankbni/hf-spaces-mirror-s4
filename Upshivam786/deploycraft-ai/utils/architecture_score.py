"""
utils/architecture_score.py
-------------------------------
Typed representation of the overall Architecture Score: one 0-100
headline number plus five 0-100 category subscores (Security,
Scalability, Reliability, Cost Efficiency, Observability). Computed
deterministically by rules/scoring_rules.py from the InfraConfig and the
already-existing ArchitectureAdvice — no additional LLM calls. This is a
structured summary of decisions already made elsewhere, not a new
reasoning source.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ArchitectureScore:
    overall: int
    security: int
    scalability: int
    reliability: int
    cost_efficiency: int
    observability: int

    def to_markdown(self) -> str:
        # NOTE: deliberately plain headings + bullets, no Markdown table and
        # no inline-code spans containing repeated block-drawing glyphs
        # (█/░). An earlier version used both, which triggered a browser-
        # side layout feedback loop specific to that combination — the
        # column autosizing a monospace code span containing block glyphs
        # produces fractional-pixel width changes across re-measures,
        # which a table column can amplify into a continuous resize loop.
        # Every other Markdown-producing report in this app uses plain
        # prose/bullets (proven stable); this mirrors that.
        return (
            f"## 🏆 Architecture Score\n\n"
            f"**Overall: {self.overall}/100**\n\n"
            f"- **Security:** {self.security}/100\n"
            f"- **Scalability:** {self.scalability}/100\n"
            f"- **Reliability:** {self.reliability}/100\n"
            f"- **Cost Efficiency:** {self.cost_efficiency}/100\n"
            f"- **Observability:** {self.observability}/100\n"
        )
