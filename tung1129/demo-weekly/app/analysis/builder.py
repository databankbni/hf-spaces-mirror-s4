from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analysis.aggregate import build_week_aggregate
from app.analysis.contradictions import detect_contradictions
from app.analysis.correlations import detect_correlations
from app.analysis.normalize import CanonicalMetric, normalize_metrics
from app.db.models import (
    ActivityLog,
    DailySummary,
    EmotionEvent,
    Goal,
    GoalCompletion,
    Habit,
    HabitLog,
    HealthMetric,
    HistoricalAggregate,
    JournalEntry,
    LocationVisit,
    MoodLog,
    QuizAnswer,
    SleepLog,
    User,
)
from app.schemas.analysis import Observation, Pattern, PatternKind, WeekContext


def week_end(week_start: date) -> date:
    return week_start + timedelta(days=6)


class AnalysisBuilder:
    async def build(self, session: AsyncSession, user_id: str, week_start: date) -> WeekContext:
        user = await self._load_user(session, user_id)
        week_end_date = week_end(week_start)
        history_start = week_start - timedelta(weeks=8)

        journals = await self._journals(session, user_id, history_start, week_end_date)
        moods = await self._moods(session, user_id, history_start, week_end_date)
        sleeps = await self._sleeps(session, user_id, history_start, week_end_date)
        activities = await self._activities(session, user_id, history_start, week_end_date)
        health_metrics = await self._health_metrics(session, user_id, history_start, week_end_date)
        emotion_events = await self._emotion_events(session, user_id, history_start, week_end_date)
        daily_summaries = await self._daily_summaries(session, user_id, history_start, week_end_date)
        historical_aggregates = await self._historical_aggregates(session, user_id)
        quiz_answers = await self._quiz_answers(session, user_id, history_start, week_end_date)
        habits = await self._habits(session, user_id, history_start, week_end_date)
        goals = await self._goals(session, user_id)
        goal_completions = await self._goal_completions(session, user_id, history_start, week_end_date)
        location_visits = await self._location_visits(session, user_id, history_start, week_end_date)

        week_journals = [j for j in journals if week_start <= j.timestamp.date() <= week_end_date]
        week_moods = [m for m in moods if week_start <= m.timestamp.date() <= week_end_date]
        week_sleeps = [s for s in sleeps if week_start <= s.date <= week_end_date]
        week_activities = [a for a in activities if week_start <= a.date <= week_end_date]

        prior_sleeps = [s for s in sleeps if s.date < week_start]
        prior_moods = [m for m in moods if m.timestamp.date() < week_start]
        prior_activities = [a for a in activities if a.date < week_start]

        # Normalize multi-source metrics (fixes duplicate sleep interpretations)
        canonical_metrics = normalize_metrics(
            health_metrics,
            quiz_answers=quiz_answers,
            week_start=week_start,
            week_end=week_end_date,
        )

        observations: list[Observation] = []
        patterns: list[Pattern] = []

        sleep_metric = next((m for m in canonical_metrics if m.canonical_name == "sleep_minutes"), None)
        if sleep_metric:
            prior_sleep_vals = [
                s.hours * 60 for s in prior_sleeps if week_start - timedelta(weeks=4) <= s.date < week_start
            ]
            baseline_sleep = mean(prior_sleep_vals) if prior_sleep_vals else sleep_metric.value
            delta = sleep_metric.value - baseline_sleep
            observations.append(
                Observation(
                    domain="sleep",
                    metric="avg_minutes",
                    value=round(sleep_metric.value, 1),
                    baseline=round(baseline_sleep, 1),
                    delta=round(delta, 1),
                    unit="minutes",
                    note=f"Normalized from {sleep_metric.source} (deduplicated)",
                )
            )
            if delta <= -30:
                patterns.append(
                    Pattern(
                        kind=PatternKind.BASELINE,
                        title="Sleep dropped below your usual pattern",
                        explanation=(
                            f"You averaged {sleep_metric.value / 60:.1f}h this week vs your "
                            f"{baseline_sleep / 60:.1f}h baseline ({delta / 60:+.1f}h)."
                        ),
                        evidence=[
                            f"{d.isoformat()}: {v / 60:.1f}h"
                            for d, v in sorted(sleep_metric.daily_values.items())
                        ],
                        strength=min(1.0, abs(delta) / 120),
                        impact=0.85,
                        relevance=0.9,
                        domains=["sleep"],
                    )
                )

        sleep_quality = next((m for m in canonical_metrics if m.canonical_name == "sleep_quality"), None)
        if sleep_quality:
            observations.append(
                Observation(
                    domain="sleep",
                    metric="avg_quality",
                    value=round(sleep_quality.value, 1),
                    unit="percent",
                    note="Single canonical sleep quality metric",
                )
            )

        pulse = next((m for m in canonical_metrics if m.canonical_name == "pulse"), None)
        if pulse:
            observations.append(
                Observation(
                    domain="health",
                    metric="avg_pulse",
                    value=round(pulse.value, 1),
                    unit="bpm",
                )
            )

        calories = next((m for m in canonical_metrics if m.canonical_name == "calories_burned"), None)
        if calories:
            observations.append(
                Observation(
                    domain="activity",
                    metric="avg_calories",
                    value=int(calories.value),
                    unit="kcal",
                )
            )

        if week_moods:
            avg_mood = mean(m.mood_score for m in week_moods)
            baseline_mood = mean(m.mood_score for m in prior_moods) if prior_moods else avg_mood
            delta = avg_mood - baseline_mood
            observations.append(
                Observation(
                    domain="mood",
                    metric="avg_score",
                    value=round(avg_mood, 1),
                    baseline=round(baseline_mood, 1),
                    delta=round(delta, 1),
                    unit="1-10",
                )
            )
            if delta <= -0.8:
                patterns.append(
                    Pattern(
                        kind=PatternKind.TREND,
                        title="Mood trended lower than your baseline",
                        explanation=(
                            f"Average mood was {avg_mood:.1f}/10 vs your usual {baseline_mood:.1f}/10."
                        ),
                        evidence=[f"{m.timestamp.date().isoformat()}: mood {m.mood_score}/10" for m in week_moods],
                        strength=min(1.0, abs(delta) / 3),
                        impact=0.8,
                        relevance=0.85,
                        domains=["mood"],
                    )
                )

        steps_metric = next((m for m in canonical_metrics if m.canonical_name == "steps"), None)
        if steps_metric:
            baseline_steps = mean(a.steps for a in prior_activities) if prior_activities else steps_metric.value
            observations.append(
                Observation(
                    domain="activity",
                    metric="avg_steps",
                    value=int(steps_metric.value),
                    baseline=int(baseline_steps),
                    delta=int(steps_metric.value - baseline_steps),
                    unit="steps",
                )
            )
        elif week_activities:
            avg_steps = mean(a.steps for a in week_activities)
            baseline_steps = mean(a.steps for a in prior_activities) if prior_activities else avg_steps
            observations.append(
                Observation(
                    domain="activity",
                    metric="avg_steps",
                    value=int(avg_steps),
                    baseline=int(baseline_steps),
                    delta=int(avg_steps - baseline_steps),
                    unit="steps",
                )
            )

        if week_activities:
            workouts = sum(a.workouts for a in week_activities)
            observations.append(
                Observation(
                    domain="activity",
                    metric="workouts",
                    value=workouts,
                    unit="sessions",
                )
            )
            avg_steps_val = steps_metric.value if steps_metric else mean(a.steps for a in week_activities)
            baseline_steps_val = (
                mean(a.steps for a in prior_activities) if prior_activities else avg_steps_val
            )
            if avg_steps_val < baseline_steps_val * 0.85:
                patterns.append(
                    Pattern(
                        kind=PatternKind.SETBACK,
                        title="Activity fell below your normal level",
                        explanation=(
                            f"Steps averaged {int(avg_steps_val)} vs baseline {int(baseline_steps_val)}; "
                            f"only {workouts} workouts logged."
                        ),
                        evidence=[
                            f"{a.date.isoformat()}: {a.steps} steps, {a.workouts} workouts"
                            for a in week_activities
                        ],
                        strength=min(1.0, (baseline_steps_val - avg_steps_val) / max(baseline_steps_val, 1)),
                        impact=0.7,
                        relevance=0.75,
                        domains=["activity"],
                    )
                )

        patterns.extend(self._habit_patterns(habits, week_start, week_end_date))
        patterns.extend(self._goal_patterns(goals))
        patterns.extend(detect_correlations(week_sleeps, week_moods, week_journals, week_activities))
        patterns.extend(
            detect_contradictions(goals, week_activities, habits, week_start, week_end_date)
        )
        patterns.extend(self._period_comparison_patterns(historical_aggregates, week_start, canonical_metrics))

        journal_highlights = [j.text for j in week_journals[:5]]
        prior_weeks = max(0, (week_start - history_start).days // 7 - 1)

        week_aggregate = build_week_aggregate(
            user_id=user.id,
            week_start=week_start,
            week_end=week_end_date,
            content_language=user.content_language or "en",
            canonical_metrics=canonical_metrics,
            observations=observations,
            patterns=patterns,
            journals=journals,
            moods=moods,
            emotion_events=emotion_events,
            daily_summaries=daily_summaries,
            goals=goals,
            goal_completions=goal_completions,
            habits=habits,
            location_visits=location_visits,
            historical_aggregates=historical_aggregates,
        )

        return WeekContext(
            user_id=user.id,
            user_name=user.name,
            week_start=week_start,
            week_end=week_end_date,
            observations=observations,
            patterns=patterns,
            journal_highlights=journal_highlights,
            journal_entry_count=len(week_journals),
            prior_weeks_count=prior_weeks,
            week_aggregate=week_aggregate.model_dump(mode="json"),
            week_in_numbers=week_aggregate.week_in_numbers,
            content_language=user.content_language or "en",
        )

    def _period_comparison_patterns(
        self,
        aggregates: list[HistoricalAggregate],
        week_start: date,
        canonical_metrics: list[CanonicalMetric],
    ) -> list[Pattern]:
        patterns: list[Pattern] = []
        prior = max(
            (a for a in aggregates if a.period_end < week_start),
            key=lambda a: a.period_end,
            default=None,
        )
        if not prior:
            return patterns

        current = {m.canonical_name: m.value for m in canonical_metrics}
        for key, prior_val in (prior.metrics or {}).items():
            current_val = current.get(key)
            if current_val is None:
                continue
            delta = current_val - float(prior_val)
            if abs(delta) < 0.05 * max(abs(float(prior_val)), 1):
                continue
            label = key.replace("_", " ")
            direction = "increased" if delta > 0 else "decreased"
            patterns.append(
                Pattern(
                    kind=PatternKind.TREND,
                    title=f"{label.title()} {direction} vs prior period",
                    explanation=(
                        f"{label} averaged {current_val:.1f} this week vs {float(prior_val):.1f} "
                        f"in the prior period ({prior.period_start}–{prior.period_end})."
                    ),
                    evidence=[f"prior={prior_val}", f"current={current_val}", f"delta={delta:+.1f}"],
                    strength=min(1.0, abs(delta) / max(abs(float(prior_val)), 1)),
                    impact=0.7,
                    relevance=0.8,
                    domains=["historical"],
                )
            )
        return patterns

    async def _load_user(self, session: AsyncSession, user_id: str) -> User:
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            raise ValueError(f"User {user_id} not found")
        return user

    async def _journals(self, session: AsyncSession, user_id: str, start: date, end: date) -> list[JournalEntry]:
        result = await session.execute(
            select(JournalEntry)
            .where(JournalEntry.user_id == user_id, JournalEntry.timestamp >= start)
            .order_by(JournalEntry.timestamp)
        )
        return [j for j in result.scalars().all() if j.timestamp.date() <= end]

    async def _moods(self, session: AsyncSession, user_id: str, start: date, end: date) -> list[MoodLog]:
        result = await session.execute(
            select(MoodLog).where(MoodLog.user_id == user_id, MoodLog.timestamp >= start).order_by(MoodLog.timestamp)
        )
        return [m for m in result.scalars().all() if m.timestamp.date() <= end]

    async def _sleeps(self, session: AsyncSession, user_id: str, start: date, end: date) -> list[SleepLog]:
        result = await session.execute(
            select(SleepLog).where(SleepLog.user_id == user_id, SleepLog.date >= start).order_by(SleepLog.date)
        )
        return [s for s in result.scalars().all() if s.date <= end]

    async def _activities(self, session: AsyncSession, user_id: str, start: date, end: date) -> list[ActivityLog]:
        result = await session.execute(
            select(ActivityLog)
            .where(ActivityLog.user_id == user_id, ActivityLog.date >= start)
            .order_by(ActivityLog.date)
        )
        return [a for a in result.scalars().all() if a.date <= end]

    async def _health_metrics(
        self, session: AsyncSession, user_id: str, start: date, end: date
    ) -> list[HealthMetric]:
        result = await session.execute(
            select(HealthMetric)
            .where(HealthMetric.user_id == user_id, HealthMetric.date >= start)
            .order_by(HealthMetric.date)
        )
        return [m for m in result.scalars().all() if m.date <= end]

    async def _emotion_events(
        self, session: AsyncSession, user_id: str, start: date, end: date
    ) -> list[EmotionEvent]:
        result = await session.execute(
            select(EmotionEvent)
            .where(EmotionEvent.user_id == user_id, EmotionEvent.timestamp >= start)
            .order_by(EmotionEvent.timestamp)
        )
        return [e for e in result.scalars().all() if e.timestamp.date() <= end]

    async def _daily_summaries(
        self, session: AsyncSession, user_id: str, start: date, end: date
    ) -> list[DailySummary]:
        result = await session.execute(
            select(DailySummary)
            .where(DailySummary.user_id == user_id, DailySummary.date >= start)
            .order_by(DailySummary.date)
        )
        return [s for s in result.scalars().all() if s.date <= end]

    async def _historical_aggregates(self, session: AsyncSession, user_id: str) -> list[HistoricalAggregate]:
        result = await session.execute(
            select(HistoricalAggregate)
            .where(HistoricalAggregate.user_id == user_id)
            .order_by(HistoricalAggregate.period_start)
        )
        return list(result.scalars().all())

    async def _quiz_answers(
        self, session: AsyncSession, user_id: str, start: date, end: date
    ) -> list[QuizAnswer]:
        result = await session.execute(
            select(QuizAnswer)
            .where(QuizAnswer.user_id == user_id, QuizAnswer.answered_at >= start)
            .order_by(QuizAnswer.answered_at)
        )
        return [q for q in result.scalars().all() if q.answered_at.date() <= end]

    async def _location_visits(
        self, session: AsyncSession, user_id: str, start: date, end: date
    ) -> list[LocationVisit]:
        result = await session.execute(
            select(LocationVisit)
            .where(LocationVisit.user_id == user_id, LocationVisit.timestamp >= start)
            .order_by(LocationVisit.timestamp)
        )
        return [v for v in result.scalars().all() if v.timestamp.date() <= end]

    async def _goal_completions(
        self, session: AsyncSession, user_id: str, start: date, end: date
    ) -> list[GoalCompletion]:
        result = await session.execute(
            select(GoalCompletion)
            .where(GoalCompletion.user_id == user_id, GoalCompletion.date >= start)
            .order_by(GoalCompletion.date)
        )
        return [c for c in result.scalars().all() if c.date <= end]

    async def _habits(
        self, session: AsyncSession, user_id: str, start: date, end: date
    ) -> list[tuple[Habit, list[HabitLog]]]:
        result = await session.execute(
            select(Habit).where(Habit.user_id == user_id).options(selectinload(Habit.logs))
        )
        habits = result.scalars().all()
        filtered: list[tuple[Habit, list[HabitLog]]] = []
        for habit in habits:
            logs = [log for log in habit.logs if start <= log.date <= end]
            filtered.append((habit, logs))
        return filtered

    async def _goals(self, session: AsyncSession, user_id: str) -> list[Goal]:
        result = await session.execute(select(Goal).where(Goal.user_id == user_id))
        return list(result.scalars().all())

    def _habit_patterns(
        self, habits: list[tuple[Habit, list[HabitLog]]], week_start: date, week_end_date: date
    ) -> list[Pattern]:
        patterns: list[Pattern] = []
        for habit, logs in habits:
            week_logs = [log for log in logs if week_start <= log.date <= week_end_date]
            if not week_logs:
                continue
            completed = sum(1 for log in week_logs if log.completed)
            rate = completed / len(week_logs)
            if rate < 0.5:
                patterns.append(
                    Pattern(
                        kind=PatternKind.SETBACK,
                        title=f"Habit slipping: {habit.name}",
                        explanation=f"Completed {completed}/{len(week_logs)} days ({rate:.0%}).",
                        evidence=[
                            f"{log.date.isoformat()}: {'done' if log.completed else 'missed'}" for log in week_logs
                        ],
                        strength=1.0 - rate,
                        impact=0.65,
                        relevance=0.7,
                        domains=["habits"],
                    )
                )
            elif rate >= 0.85:
                patterns.append(
                    Pattern(
                        kind=PatternKind.PROGRESS,
                        title=f"Strong habit consistency: {habit.name}",
                        explanation=f"Completed {completed}/{len(week_logs)} days ({rate:.0%}).",
                        evidence=[
                            f"{log.date.isoformat()}: {'done' if log.completed else 'missed'}" for log in week_logs
                        ],
                        strength=rate,
                        impact=0.6,
                        relevance=0.65,
                        domains=["habits"],
                    )
                )
        return patterns

    def _goal_patterns(self, goals: list[Goal]) -> list[Pattern]:
        patterns: list[Pattern] = []
        for goal in goals:
            if goal.progress >= 0.7:
                patterns.append(
                    Pattern(
                        kind=PatternKind.PROGRESS,
                        title=f"Goal on track: {goal.title}",
                        explanation=f"Progress at {goal.progress:.0%} toward '{goal.target}'.",
                        evidence=[f"status={goal.status}", f"progress={goal.progress:.0%}"],
                        strength=goal.progress,
                        impact=0.55,
                        relevance=0.6,
                        domains=["goals"],
                    )
                )
            elif goal.progress < 0.45:
                patterns.append(
                    Pattern(
                        kind=PatternKind.SETBACK,
                        title=f"Goal lagging: {goal.title}",
                        explanation=f"Only {goal.progress:.0%} progress toward '{goal.target}'.",
                        evidence=[f"status={goal.status}", f"progress={goal.progress:.0%}"],
                        strength=1.0 - goal.progress,
                        impact=0.75,
                        relevance=0.8,
                        domains=["goals"],
                    )
                )
        return patterns
