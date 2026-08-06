from __future__ import annotations

from statistics import mean

from app.db.models import ActivityLog, JournalEntry, MoodLog, SleepLog
from app.schemas.analysis import Pattern, PatternKind


def detect_correlations(
    sleeps: list[SleepLog],
    moods: list[MoodLog],
    journals: list[JournalEntry],
    activities: list[ActivityLog],
) -> list[Pattern]:
    patterns: list[Pattern] = []
    if not sleeps or not moods:
        return patterns

    sleep_by_date = {s.date: s for s in sleeps}
    mood_by_date = {m.timestamp.date(): m for m in moods}
    shared_dates = sorted(set(sleep_by_date) & set(mood_by_date))
    if len(shared_dates) < 3:
        return patterns

    low_sleep_dates = [d for d in shared_dates if sleep_by_date[d].hours < 6.5]
    if not low_sleep_dates:
        return patterns

    low_sleep_moods = [mood_by_date[d].mood_score for d in low_sleep_dates]
    other_moods = [mood_by_date[d].mood_score for d in shared_dates if d not in low_sleep_dates]
    if not other_moods:
        return patterns

    avg_low = mean(low_sleep_moods)
    avg_other = mean(other_moods)
    if avg_low >= avg_other - 0.5:
        return patterns

    workload_days = [
        j.timestamp.date()
        for j in journals
        if any(k in (j.detected_topics or []) for k in ("work", "stress", "deadline"))
    ]
    overlap = [d for d in low_sleep_dates if d in workload_days]

    evidence = [
        f"{d.isoformat()}: sleep {sleep_by_date[d].hours}h, mood {mood_by_date[d].mood_score}/10"
        for d in low_sleep_dates
    ]
    explanation = (
        f"On {len(low_sleep_dates)} days with under 6.5h sleep, mood averaged {avg_low:.1f}/10 "
        f"vs {avg_other:.1f}/10 on better-sleep days."
    )
    if overlap:
        explanation += f" {len(overlap)} of those low-sleep days also had high-workload journal entries."

    activity_by_date = {a.date: a for a in activities}
    low_sleep_steps = [activity_by_date[d].steps for d in low_sleep_dates if d in activity_by_date]
    if low_sleep_steps:
        explanation += f" Steps on low-sleep days averaged {int(mean(low_sleep_steps))}."

    patterns.append(
        Pattern(
            kind=PatternKind.CORRELATION,
            title="Lower sleep aligned with lower mood",
            explanation=explanation,
            evidence=evidence,
            strength=min(1.0, (avg_other - avg_low) / 4),
            impact=0.9,
            relevance=0.95,
            domains=["sleep", "mood", "journal"],
        )
    )
    return patterns
