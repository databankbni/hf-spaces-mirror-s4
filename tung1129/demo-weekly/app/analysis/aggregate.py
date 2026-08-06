from __future__ import annotations

from datetime import date
from statistics import mean

from pydantic import BaseModel, Field

from app.analysis.normalize import CanonicalMetric, build_week_in_numbers
from app.db.models import (
    DailySummary,
    EmotionEvent,
    Goal,
    GoalCompletion,
    Habit,
    HabitLog,
    HistoricalAggregate,
    JournalEntry,
    LocationVisit,
    MoodLog,
)
from app.schemas.analysis import Observation, Pattern


class DayAggregate(BaseModel):
    date: date
    mood_average: float | None = None
    journal_entry_count: int = 0
    emotion_event_count: int = 0
    goal_progress: list[dict[str, str | int | float]] = Field(default_factory=list)
    place_labels: list[str] = Field(default_factory=list)
    metrics: dict[str, float | int] = Field(default_factory=dict)


class WeekTotals(BaseModel):
    days_with_data: int = 0
    mood_average: float | None = None
    journal_entry_count: int = 0
    emotion_event_count: int = 0


class DailySummaryItem(BaseModel):
    date: date
    summary: str


class NotableExcerpt(BaseModel):
    date: date
    text: str


class HistoricalContext(BaseModel):
    comparison_available: bool = False
    prior_period_start: date | None = None
    prior_period_end: date | None = None
    prior_metrics: dict[str, float] = Field(default_factory=dict)
    correlations: list[str] = Field(default_factory=list)


class WeekAggregate(BaseModel):
    user_id: str
    week_start: date
    week_end: date
    days: list[DayAggregate] = Field(default_factory=list)
    week_totals: WeekTotals = Field(default_factory=WeekTotals)
    daily_summaries: list[DailySummaryItem] = Field(default_factory=list)
    notable_excerpts: list[NotableExcerpt] = Field(default_factory=list)
    observations: list[Observation] = Field(default_factory=list)
    historical_context: HistoricalContext = Field(default_factory=HistoricalContext)
    week_in_numbers: list[str] = Field(default_factory=list)
    content_language: str = "en"


def _find_prior_aggregate(
    aggregates: list[HistoricalAggregate],
    week_start: date,
) -> HistoricalAggregate | None:
    candidates = [a for a in aggregates if a.period_end < week_start]
    if not candidates:
        return None
    return max(candidates, key=lambda a: a.period_end)


def build_week_aggregate(
    *,
    user_id: str,
    week_start: date,
    week_end: date,
    content_language: str,
    canonical_metrics: list[CanonicalMetric],
    observations: list[Observation],
    patterns: list[Pattern],
    journals: list[JournalEntry],
    moods: list[MoodLog],
    emotion_events: list[EmotionEvent],
    daily_summaries: list[DailySummary],
    goals: list[Goal],
    goal_completions: list[GoalCompletion],
    habits: list[tuple[Habit, list[HabitLog]]],
    location_visits: list[LocationVisit],
    historical_aggregates: list[HistoricalAggregate],
) -> WeekAggregate:
    week_journals = [j for j in journals if week_start <= j.timestamp.date() <= week_end]
    week_moods = [m for m in moods if week_start <= m.timestamp.date() <= week_end]
    week_emotions = [e for e in emotion_events if week_start <= e.timestamp.date() <= week_end]
    week_summaries = [s for s in daily_summaries if week_start <= s.date <= week_end]
    week_visits = [v for v in location_visits if week_start <= v.timestamp.date() <= week_end]
    week_completions = [c for c in goal_completions if week_start <= c.date <= week_end]

    days: list[DayAggregate] = []
    current = week_start
    while current <= week_end:
        day_moods = [m for m in week_moods if m.timestamp.date() == current]
        day_journals = [j for j in week_journals if j.timestamp.date() == current]
        day_emotions = [e for e in week_emotions if e.timestamp.date() == current]
        day_places = list({v.place_name for v in week_visits if v.timestamp.date() == current})

        day_metrics: dict[str, float | int] = {}
        for cm in canonical_metrics:
            if current in cm.daily_values:
                if cm.canonical_name == "sleep_minutes":
                    day_metrics["sleep_minutes"] = int(cm.daily_values[current])
                elif cm.canonical_name == "sleep_quality":
                    day_metrics["sleep_quality"] = int(cm.daily_values[current])
                elif cm.canonical_name == "steps":
                    day_metrics["steps"] = int(cm.daily_values[current])
                elif cm.canonical_name == "calories_burned":
                    day_metrics["calories"] = int(cm.daily_values[current])
                elif cm.canonical_name == "pulse":
                    day_metrics["pulse"] = int(cm.daily_values[current])

        goal_progress: list[dict[str, str | int | float]] = []
        for goal in goals:
            day_done = sum(
                1 for c in week_completions if c.goal_id == goal.id and c.date == current and c.completed
            )
            if day_done or goal.status == "active":
                goal_progress.append(
                    {"title": goal.title, "completed": day_done, "expected": 1 if goal.status == "active" else 0}
                )

        days.append(
            DayAggregate(
                date=current,
                mood_average=round(mean(m.mood_score for m in day_moods), 1) if day_moods else None,
                journal_entry_count=len(day_journals),
                emotion_event_count=sum(e.count for e in day_emotions),
                goal_progress=goal_progress,
                place_labels=day_places,
                metrics=day_metrics,
            )
        )
        current = date.fromordinal(current.toordinal() + 1)

    days_with_data = sum(
        1
        for d in days
        if d.mood_average is not None or d.journal_entry_count or d.metrics or d.emotion_event_count
    )

    week_totals = WeekTotals(
        days_with_data=days_with_data,
        mood_average=round(mean(m.mood_score for m in week_moods), 1) if week_moods else None,
        journal_entry_count=len(week_journals),
        emotion_event_count=sum(e.count for e in week_emotions),
    )

    summary_items = [
        DailySummaryItem(date=s.date, summary=s.summary)
        for s in sorted(week_summaries, key=lambda s: s.date)
    ]

    notable = []
    for j in week_journals[:3]:
        excerpt = j.text[:120] + ("…" if len(j.text) > 120 else "")
        notable.append(NotableExcerpt(date=j.timestamp.date(), text=excerpt))

    prior = _find_prior_aggregate(historical_aggregates, week_start)
    historical = HistoricalContext()
    if prior:
        historical.comparison_available = True
        historical.prior_period_start = prior.period_start
        historical.prior_period_end = prior.period_end
        historical.prior_metrics = {k: float(v) for k, v in (prior.metrics or {}).items()}

        current_metrics = {cm.canonical_name: cm.value for cm in canonical_metrics}
        comparisons: list[str] = []
        for key, prior_val in historical.prior_metrics.items():
            current_val = current_metrics.get(key)
            if current_val is None:
                continue
            delta = current_val - prior_val
            pct = (delta / prior_val * 100) if prior_val else 0
            label = key.replace("_", " ")
            direction = "up" if delta > 0 else "down"
            comparisons.append(
                f"{label}: {direction} {abs(delta):.1f} ({abs(pct):.0f}% vs prior period {prior.period_start}–{prior.period_end})"
            )
        historical.correlations = comparisons[:5]

    correlation_notes = [p.explanation for p in patterns if p.kind.value in {"correlation", "contradiction"}]
    historical.correlations.extend(correlation_notes[:3])

    return WeekAggregate(
        user_id=user_id,
        week_start=week_start,
        week_end=week_end,
        days=days,
        week_totals=week_totals,
        daily_summaries=summary_items,
        notable_excerpts=notable,
        observations=observations,
        historical_context=historical,
        week_in_numbers=build_week_in_numbers(canonical_metrics),
        content_language=content_language,
    )
