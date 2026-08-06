from __future__ import annotations

from datetime import date

from app.db.models import ActivityLog, Goal, Habit, HabitLog
from app.schemas.analysis import Pattern, PatternKind


def detect_contradictions(
    goals: list[Goal],
    activities: list[ActivityLog],
    habits: list[tuple[Habit, list[HabitLog]]],
    week_start: date,
    week_end: date,
) -> list[Pattern]:
    patterns: list[Pattern] = []
    week_activities = [a for a in activities if week_start <= a.date <= week_end]

    run_goal = next((g for g in goals if "10K" in g.title or "run" in g.title.lower()), None)
    if run_goal and week_activities:
        workouts = sum(a.workouts for a in week_activities)
        if run_goal.progress < 0.5 and workouts <= 1:
            patterns.append(
                Pattern(
                    kind=PatternKind.CONTRADICTION,
                    title="Running goal vs actual training mismatch",
                    explanation=(
                        f"You are working toward '{run_goal.target}' but logged only {workouts} "
                        f"workout(s) this week while progress sits at {run_goal.progress:.0%}."
                    ),
                    evidence=[f"{a.date.isoformat()}: {a.workouts} workouts, {a.steps} steps" for a in week_activities],
                    strength=0.85,
                    impact=0.8,
                    relevance=0.85,
                    domains=["goals", "activity"],
                )
            )

    screen_goal = next((g for g in goals if "screen" in g.title.lower()), None)
    evening_pair = next(((h, logs) for h, logs in habits if "read" in h.name.lower()), None)
    if screen_goal and evening_pair:
        evening_habit, logs = evening_pair
        week_logs = [log for log in logs if week_start <= log.date <= week_end]
        read_rate = sum(1 for log in week_logs if log.completed) / max(len(week_logs), 1)
        if screen_goal.progress < 0.6 and read_rate < 0.5:
            patterns.append(
                Pattern(
                    kind=PatternKind.CONTRADICTION,
                    title="Evening routine goal not matching behavior",
                    explanation=(
                        f"Goal to reduce screen time is at {screen_goal.progress:.0%}, but "
                        f"'read before bed' was completed only {read_rate:.0%} of days."
                    ),
                    evidence=[
                        f"{log.date.isoformat()}: read {'yes' if log.completed else 'no'}" for log in week_logs
                    ],
                    strength=0.75,
                    impact=0.7,
                    relevance=0.75,
                    domains=["goals", "habits", "sleep"],
                )
            )

    project_goal = next((g for g in goals if "project" in g.title.lower() or "mvp" in g.title.lower()), None)
    if project_goal and project_goal.progress > 0.55:
        low_activity_days = sum(1 for a in week_activities if a.steps < 5000)
        if low_activity_days >= 3:
            patterns.append(
                Pattern(
                    kind=PatternKind.CONTRADICTION,
                    title="Project momentum traded for movement",
                    explanation=(
                        f"Side project progress is strong ({project_goal.progress:.0%}), but "
                        f"{low_activity_days} days had very low step counts — a sign work may be "
                        "crowding out recovery and movement."
                    ),
                    evidence=[f"{a.date.isoformat()}: {a.steps} steps" for a in week_activities if a.steps < 5000],
                    strength=0.7,
                    impact=0.65,
                    relevance=0.7,
                    domains=["goals", "activity"],
                )
            )

    return patterns
