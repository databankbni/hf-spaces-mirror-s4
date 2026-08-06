from __future__ import annotations

from app.schemas.analysis import Pattern, RankedPattern


def rank_patterns(patterns: list[Pattern], top_n: int = 8) -> list[RankedPattern]:
    seen_titles: set[str] = set()
    ranked: list[RankedPattern] = []

    for pattern in patterns:
        key = pattern.title.strip().lower()
        if key in seen_titles:
            continue
        seen_titles.add(key)
        score = pattern.strength * pattern.relevance * pattern.impact
        ranked.append(RankedPattern(**pattern.model_dump(), rank_score=round(score, 4)))

    ranked.sort(key=lambda p: p.rank_score, reverse=True)
    return ranked[:top_n]
