"""Unit tests for deterministic pattern detection and metric normalization (no LLM, no DB)."""

from datetime import date, datetime, timedelta, timezone

from app.analysis.contradictions import detect_contradictions
from app.analysis.correlations import detect_correlations
from app.analysis.normalize import (
    CanonicalMetric,
    build_week_in_numbers,
    compute_day_extremes,
    normalize_metrics,
)
from app.db.models import ActivityLog, Goal, Habit, HealthMetric, JournalEntry, MoodLog, QuizAnswer, SleepLog


def _metric(
    d: date,
    name: str,
    value: float,
    unit: str,
    source: str = "wearable",
    domain: str = "sleep",
) -> HealthMetric:
    return HealthMetric(
        user_id="u1",
        date=d,
        domain=domain,
        metric_name=name,
        source=source,
        value=value,
        unit=unit,
    )


def test_normalize_deduplicates_sleep_from_multiple_sources():
    week_start = date(2026, 3, 16)
    d1 = week_start
    d2 = week_start + timedelta(days=1)

    raw = [
        _metric(d1, "sleep_minutes", 503, "minutes", source="wearable"),
        _metric(d1, "sleep_hours", 8.5, "hours", source="manual"),
        _metric(d2, "sleep_minutes", 420, "minutes", source="wearable"),
        _metric(d2, "sleep_hours", 7.2, "hours", source="manual"),
        _metric(d1, "sleep_quality", 72, "percent", source="wearable"),
    ]

    canonical = normalize_metrics(raw, week_start=week_start, week_end=week_start + timedelta(days=6))

    sleep_names = [m.canonical_name for m in canonical if "sleep" in m.canonical_name]
    assert "sleep_minutes" in sleep_names
    assert "sleep_quality" in sleep_names
    # Only one sleep duration metric, not separate hours + minutes
    duration_metrics = [m for m in canonical if m.canonical_name == "sleep_minutes"]
    assert len(duration_metrics) == 1
    # Wearable source wins over manual
    assert duration_metrics[0].daily_values[d1] == 503


def test_normalize_uses_quiz_fallback_when_primary_missing():
    week_start = date(2026, 3, 16)
    quiz = QuizAnswer(
        user_id="u1",
        key="sleep_minutes",
        value="480",
        answered_at=datetime.combine(week_start, datetime.min.time(), tzinfo=timezone.utc),
    )

    canonical = normalize_metrics([], quiz_answers=[quiz], week_start=week_start, week_end=week_start + timedelta(days=6))

    assert len(canonical) == 1
    assert canonical[0].canonical_name == "sleep_minutes"
    assert canonical[0].source == "quiz"


def test_build_week_in_numbers_has_no_duplicate_metrics():
    week_start = date(2026, 3, 16)
    daily = {week_start + timedelta(days=i): 420 + i * 10 for i in range(7)}

    metrics = [
        CanonicalMetric(
            canonical_name="sleep_minutes",
            domain="sleep",
            unit="minutes",
            display_name="Sleep",
            value=450,
            source="wearable",
            daily_values=daily,
        ),
        CanonicalMetric(
            canonical_name="sleep_quality",
            domain="sleep",
            unit="percent",
            display_name="Sleep quality",
            value=65,
            source="wearable",
            daily_values={week_start + timedelta(days=i): 60 + i for i in range(7)},
        ),
        CanonicalMetric(
            canonical_name="pulse",
            domain="health",
            unit="bpm",
            display_name="Pulse",
            value=65,
            source="wearable",
            daily_values={week_start + timedelta(days=i): 62 + i for i in range(7)},
        ),
    ]

    lines = build_week_in_numbers(metrics)
    assert len(lines) == 3
    sleep_lines = [l for l in lines if l.startswith("Sleep:")]
    assert len(sleep_lines) == 1
    quality_lines = [l for l in lines if l.startswith("Sleep quality:")]
    assert len(quality_lines) == 1


def test_best_and_worst_day_differ_when_values_differ():
    week_start = date(2026, 3, 16)
    daily = {
        week_start: 300,
        week_start + timedelta(days=1): 420,
        week_start + timedelta(days=2): 540,
        week_start + timedelta(days=3): 480,
    }

    extremes = compute_day_extremes(daily, higher_is_better=True)
    assert extremes.best_day is not None
    assert extremes.worst_day is not None
    assert extremes.best_day != extremes.worst_day
    assert extremes.best_value == 540
    assert extremes.worst_value == 300


def test_best_and_worst_day_empty_when_all_values_equal():
    week_start = date(2026, 3, 16)
    daily = {week_start + timedelta(days=i): 420 for i in range(4)}

    extremes = compute_day_extremes(daily)
    assert extremes.best_day is None
    assert extremes.worst_day is None


def test_correlation_detects_low_sleep_low_mood():
    week_start = date(2026, 3, 16)
    sleeps = [
        SleepLog(user_id="u1", date=week_start, hours=5.5, quality=4),
        SleepLog(user_id="u1", date=week_start + timedelta(days=1), hours=5.8, quality=5),
        SleepLog(user_id="u1", date=week_start + timedelta(days=2), hours=7.5, quality=8),
    ]
    mood_scores = [4, 4, 7]
    moods = [
        MoodLog(
            user_id="u1",
            timestamp=datetime.combine(s.date, datetime.min.time(), tzinfo=timezone.utc),
            mood_score=score,
            energy=score,
            tags=[],
        )
        for s, score in zip(sleeps, mood_scores, strict=True)
    ]
    journals = [
        JournalEntry(
            user_id="u1",
            timestamp=datetime.combine(week_start, datetime.min.time(), tzinfo=timezone.utc),
            text="Deadline stress",
            detected_topics=["work", "stress"],
        )
    ]
    activities = [
        ActivityLog(user_id="u1", date=s.date, steps=3000, workouts=0, minutes_active=20) for s in sleeps
    ]
    patterns = detect_correlations(sleeps, moods, journals, activities)
    assert any(p.kind.value == "correlation" for p in patterns)


def test_contradiction_detects_run_goal_mismatch():
    week_start = date(2026, 3, 16)
    week_end = date(2026, 3, 22)
    goals = [Goal(user_id="u1", title="Run a 10K", target="Race in June", status="active", progress=0.3)]
    activities = [
        ActivityLog(user_id="u1", date=week_start, steps=4000, workouts=0, minutes_active=30),
        ActivityLog(user_id="u1", date=week_start + timedelta(days=1), steps=3500, workouts=0, minutes_active=25),
    ]
    habit = Habit(user_id="u1", name="Read before bed", description="")
    habits = [(habit, [])]
    patterns = detect_contradictions(goals, activities, habits, week_start, week_end)
    assert any("Running goal" in p.title for p in patterns)
