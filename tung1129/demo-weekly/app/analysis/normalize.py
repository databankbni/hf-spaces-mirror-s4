from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from statistics import mean

from app.db.models import HealthMetric, QuizAnswer

# Source priority: lower number = higher priority
SOURCE_PRIORITY: dict[str, int] = {
    "wearable": 1,
    "manual": 2,
    "activity_log": 3,
    "sleep_log": 4,
    "quiz": 5,
}

# Map equivalent metric names to a canonical key
METRIC_ALIASES: dict[str, str] = {
    "sleep_minutes": "sleep_minutes",
    "sleep_hours": "sleep_minutes",
    "sleep_duration": "sleep_minutes",
    "sleep_quality": "sleep_quality",
    "sleep_quality_pct": "sleep_quality",
    "pulse": "pulse",
    "heart_rate": "pulse",
    "resting_pulse": "pulse",
    "calories": "calories_burned",
    "calories_burned": "calories_burned",
    "steps": "steps",
    "workouts": "workouts",
}

# Canonical display metadata
CANONICAL_META: dict[str, dict[str, str]] = {
    "sleep_minutes": {"domain": "sleep", "unit": "minutes", "display": "Sleep"},
    "sleep_quality": {"domain": "sleep", "unit": "percent", "display": "Sleep quality"},
    "pulse": {"domain": "health", "unit": "bpm", "display": "Pulse"},
    "calories_burned": {"domain": "activity", "unit": "kcal", "display": "Calories burned"},
    "steps": {"domain": "activity", "unit": "steps", "display": "Steps"},
    "workouts": {"domain": "activity", "unit": "sessions", "display": "Workouts"},
}


@dataclass
class CanonicalMetric:
    canonical_name: str
    domain: str
    unit: str
    display_name: str
    value: float
    source: str
    date: date | None = None
    daily_values: dict[date, float] = field(default_factory=dict)


@dataclass
class DayExtremes:
    best_day: str | None = None
    worst_day: str | None = None
    best_value: float | None = None
    worst_value: float | None = None


def _canonical_key(metric_name: str) -> str:
    return METRIC_ALIASES.get(metric_name.lower(), metric_name.lower())


def _to_canonical_value(canonical_name: str, value: float, unit: str) -> float:
    """Normalize value to canonical unit."""
    if canonical_name == "sleep_minutes":
        if unit in {"hours", "h"}:
            return value * 60
        return value
    if canonical_name == "sleep_quality":
        if unit in {"1-10", "score"}:
            return value * 10
        return value
    return value


def _format_sleep_minutes(minutes: float) -> str:
    hours = int(minutes // 60)
    mins = int(round(minutes % 60))
    return f"{hours}h {mins}m"


def _day_name(d: date) -> str:
    return d.strftime("%A")


def compute_day_extremes(
    daily_values: dict[date, float],
    *,
    higher_is_better: bool = True,
) -> DayExtremes:
    """Return best/worst day names; never return the same day for both when values differ."""
    if len(daily_values) < 2:
        return DayExtremes()

    items = sorted(daily_values.items(), key=lambda x: x[0])
    values = [v for _, v in items]
    if len(set(values)) == 1:
        return DayExtremes()

    if higher_is_better:
        best_date, best_val = max(items, key=lambda x: x[1])
        worst_date, worst_val = min(items, key=lambda x: x[1])
    else:
        best_date, best_val = min(items, key=lambda x: x[1])
        worst_date, worst_val = max(items, key=lambda x: x[1])

    if best_date == worst_date:
        return DayExtremes()

    return DayExtremes(
        best_day=_day_name(best_date),
        worst_day=_day_name(worst_date),
        best_value=best_val,
        worst_value=worst_val,
    )


def normalize_metrics(
    raw_metrics: list[HealthMetric],
    quiz_answers: list[QuizAnswer] | None = None,
    week_start: date | None = None,
    week_end: date | None = None,
) -> list[CanonicalMetric]:
    """
    Collapse equivalent metric names and scales into one canonical value per metric.
    Primary source wins; quiz answers are fallback only when no primary value exists.
    """
    by_canonical_date: dict[str, dict[date, list[tuple[float, str, str]]]] = defaultdict(
        lambda: defaultdict(list)
    )

    for m in raw_metrics:
        if week_start and week_end and not (week_start <= m.date <= week_end):
            continue
        canonical = _canonical_key(m.metric_name)
        value = _to_canonical_value(canonical, m.value, m.unit)
        by_canonical_date[canonical][m.date].append((value, m.source, m.unit))

    # Quiz fallback for missing dates
    if quiz_answers and week_start and week_end:
        for qa in quiz_answers:
            qa_date = qa.answered_at.date()
            if not (week_start <= qa_date <= week_end):
                continue
            canonical = _canonical_key(qa.key)
            if canonical not in CANONICAL_META:
                continue
            meta = CANONICAL_META[canonical]
            try:
                value = float(qa.value)
            except ValueError:
                continue
            value = _to_canonical_value(canonical, value, meta["unit"])
            existing = by_canonical_date[canonical].get(qa_date, [])
            if not existing:
                by_canonical_date[canonical][qa_date].append((value, "quiz", meta["unit"]))

    results: list[CanonicalMetric] = []
    for canonical, date_map in by_canonical_date.items():
        meta = CANONICAL_META.get(
            canonical,
            {"domain": "health", "unit": "value", "display": canonical.replace("_", " ").title()},
        )
        daily_values: dict[date, float] = {}
        source_used = "unknown"

        for d, candidates in sorted(date_map.items()):
            candidates.sort(key=lambda c: SOURCE_PRIORITY.get(c[1], 99))
            daily_values[d] = candidates[0][0]
            source_used = candidates[0][1]

        if not daily_values:
            continue

        avg_value = mean(daily_values.values())
        results.append(
            CanonicalMetric(
                canonical_name=canonical,
                domain=meta["domain"],
                unit=meta["unit"],
                display_name=meta["display"],
                value=round(avg_value, 1),
                source=source_used,
                daily_values=daily_values,
            )
        )

    return results


def format_metric_line(metric: CanonicalMetric) -> str:
    """Format a single deduplicated metric line for week_in_numbers."""
    extremes = compute_day_extremes(
        metric.daily_values,
        higher_is_better=metric.canonical_name not in {"pulse"},
    )

    if metric.canonical_name == "sleep_minutes":
        avg_str = _format_sleep_minutes(metric.value)
        parts = [f"{metric.display_name}: avg {avg_str}"]
        if extremes.best_day and extremes.worst_day:
            parts.append(f"best night {extremes.best_day} ({_format_sleep_minutes(extremes.best_value or 0)})")
            parts.append(
                f"shortest night {extremes.worst_day} ({_format_sleep_minutes(extremes.worst_value or 0)})"
            )
        return "; ".join(parts)

    if metric.canonical_name == "sleep_quality":
        parts = [f"{metric.display_name}: avg {metric.value:.0f}%"]
        if extremes.best_day and extremes.worst_day:
            parts.append(f"best {extremes.best_day} ({extremes.best_value:.0f}%)")
            parts.append(f"lowest {extremes.worst_day} ({extremes.worst_value:.0f}%)")
        return "; ".join(parts)

    if metric.canonical_name == "pulse":
        parts = [f"{metric.display_name}: avg {metric.value:.0f} bpm"]
        if extremes.best_day and extremes.worst_day:
            parts.append(f"lowest {extremes.best_day} ({extremes.best_value:.0f} bpm)")
            parts.append(f"highest {extremes.worst_day} ({extremes.worst_value:.0f} bpm)")
        return "; ".join(parts)

    if metric.canonical_name == "calories_burned":
        parts = [f"{metric.display_name}: avg {metric.value:,.0f}"]
        if extremes.best_day and extremes.worst_day:
            parts.append(f"most active {extremes.best_day}")
            parts.append(f"quietest {extremes.worst_day}")
        return "; ".join(parts)

    if metric.canonical_name == "steps":
        parts = [f"{metric.display_name}: avg {metric.value:,.0f}"]
        if extremes.best_day and extremes.worst_day:
            parts.append(f"most active {extremes.best_day}")
            parts.append(f"quietest {extremes.worst_day}")
        return "; ".join(parts)

    return f"{metric.display_name}: avg {metric.value} {metric.unit}"


def build_week_in_numbers(canonical_metrics: list[CanonicalMetric]) -> list[str]:
    """Build deduplicated week_in_numbers lines — one line per canonical metric."""
    seen: set[str] = set()
    lines: list[str] = []
    order = ["sleep_minutes", "sleep_quality", "pulse", "calories_burned", "steps", "workouts"]

    by_name = {m.canonical_name: m for m in canonical_metrics}
    for name in order:
        if name in by_name and name not in seen:
            seen.add(name)
            lines.append(format_metric_line(by_name[name]))

    for m in canonical_metrics:
        if m.canonical_name not in seen:
            seen.add(m.canonical_name)
            lines.append(format_metric_line(m))

    return lines
