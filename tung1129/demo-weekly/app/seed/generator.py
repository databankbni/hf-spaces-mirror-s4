from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from random import Random

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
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
    Photo,
    QuizAnswer,
    SleepLog,
    User,
    WeeklyReport,
)
from app.memory.rag import MemoryStore

logger = logging.getLogger(__name__)


def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


class SeedGenerator:
    """Generate a synthetic multi-week life story with planted correlations."""

    def __init__(self, seed: int = 42) -> None:
        self.rng = Random(seed)
        self.base_date = date(2026, 3, 2)  # Monday
        self.weeks = 5

    async def run(self, session: AsyncSession, memory: MemoryStore) -> User:
        await self._clear(session, memory)

        user = User(name="Alex Rivera", email="alex.rivera@example.com", content_language="en")
        session.add(user)
        await session.flush()

        habits = [
            Habit(user_id=user.id, name="Morning meditation", description="10 minutes mindfulness"),
            Habit(user_id=user.id, name="Evening walk", description="30 minute walk after dinner"),
            Habit(user_id=user.id, name="Read before bed", description="20 pages non-fiction"),
        ]
        session.add_all(habits)
        await session.flush()

        goals = [
            Goal(
                user_id=user.id,
                title="Run a 10K",
                target="Complete a 10K race by June",
                status="active",
                progress=0.35,
            ),
            Goal(
                user_id=user.id,
                title="Reduce evening screen time",
                target="No screens after 10pm on weekdays",
                status="active",
                progress=0.55,
            ),
            Goal(
                user_id=user.id,
                title="Ship side project MVP",
                target="Launch beta by end of April",
                status="active",
                progress=0.62,
            ),
        ]
        session.add_all(goals)
        await session.flush()

        week_metrics: list[dict[str, float]] = []

        for week_idx in range(self.weeks):
            week_start = self.base_date + timedelta(weeks=week_idx)
            metrics = await self._seed_week(session, user, habits, goals, week_start, week_idx)
            week_metrics.append(metrics)

        # Store historical aggregate for weeks 1–2 (prior period for comparison)
        prior_start = self.base_date
        prior_end = self.base_date + timedelta(days=13)
        prior_avg = self._average_metrics(week_metrics[:2])
        session.add(
            HistoricalAggregate(
                user_id=user.id,
                period_start=prior_start,
                period_end=prior_end,
                metrics=prior_avg,
            )
        )

        await session.commit()
        if get_settings().openai_api_key:
            await memory.index_user_data(session, user.id)
        else:
            logger.warning("OPENAI_API_KEY not set — demo data loaded without memory index")
        return user

    def _average_metrics(self, weeks: list[dict[str, float]]) -> dict[str, float]:
        if not weeks:
            return {}
        keys = weeks[0].keys()
        return {k: round(sum(w[k] for w in weeks) / len(weeks), 1) for k in keys}

    async def _clear(self, session: AsyncSession, memory: MemoryStore) -> None:
        await session.execute(delete(WeeklyReport))
        await session.execute(delete(GoalCompletion))
        await session.execute(delete(HabitLog))
        await session.execute(delete(Habit))
        await session.execute(delete(Goal))
        await session.execute(delete(DailySummary))
        await session.execute(delete(EmotionEvent))
        await session.execute(delete(HealthMetric))
        await session.execute(delete(HistoricalAggregate))
        await session.execute(delete(QuizAnswer))
        await session.execute(delete(JournalEntry))
        await session.execute(delete(MoodLog))
        await session.execute(delete(SleepLog))
        await session.execute(delete(ActivityLog))
        await session.execute(delete(LocationVisit))
        await session.execute(delete(Photo))
        await session.execute(delete(User))
        await session.commit()
        await memory.reset_collection()

    async def _seed_week(
        self,
        session: AsyncSession,
        user: User,
        habits: list[Habit],
        goals: list[Goal],
        week_start: date,
        week_idx: int,
    ) -> dict[str, float]:
        stress_week = week_idx == 2
        recovery_week = week_idx == 3

        week_sleep_minutes: list[float] = []
        week_sleep_quality: list[float] = []
        week_pulse: list[float] = []
        week_calories: list[float] = []
        week_steps: list[float] = []

        for day_offset in range(7):
            current = week_start + timedelta(days=day_offset)
            weekday = current.weekday()
            is_workday = weekday < 5

            workload = 0.3
            if stress_week and is_workday:
                workload = 0.85
            elif recovery_week:
                workload = 0.45

            sleep_hours = 7.5 - workload * 2.2 + self.rng.uniform(-0.3, 0.3)
            sleep_hours = max(4.8, min(8.5, sleep_hours))
            sleep_minutes = sleep_hours * 60
            sleep_quality = max(30, min(95, 85 - workload * 40 + self.rng.uniform(-5, 5)))

            mood = int(max(2, min(9, 7.5 - workload * 3.5 + self.rng.uniform(-1.2, 1.2))))
            energy = int(max(2, min(9, mood + self.rng.uniform(-1, 1))))

            steps = int(8500 - workload * 3500 + self.rng.randint(-800, 800))
            calories = int(1600 + steps * 0.04 + self.rng.randint(-100, 100))
            pulse = int(62 + workload * 8 + self.rng.uniform(-3, 3))

            workouts = 1 if (not stress_week or day_offset >= 5) and self.rng.random() > 0.45 else 0
            if stress_week and is_workday:
                workouts = 0

            week_sleep_minutes.append(sleep_minutes)
            week_sleep_quality.append(sleep_quality)
            week_pulse.append(pulse)
            week_calories.append(calories)
            week_steps.append(steps)

            # Legacy sleep log (backward compatibility)
            session.add(
                SleepLog(
                    user_id=user.id,
                    date=current,
                    hours=round(sleep_hours, 1),
                    quality=int(sleep_quality / 10),
                )
            )

            # Multi-source health metrics — wearable (primary) + manual (secondary, different scale)
            session.add(
                HealthMetric(
                    user_id=user.id,
                    date=current,
                    domain="sleep",
                    metric_name="sleep_minutes",
                    source="wearable",
                    value=round(sleep_minutes, 0),
                    unit="minutes",
                )
            )
            # Manual entry in hours — slightly different value to demonstrate normalization
            manual_hours = sleep_hours + self.rng.uniform(-0.4, 0.4)
            session.add(
                HealthMetric(
                    user_id=user.id,
                    date=current,
                    domain="sleep",
                    metric_name="sleep_hours",
                    source="manual",
                    value=round(manual_hours, 1),
                    unit="hours",
                )
            )
            session.add(
                HealthMetric(
                    user_id=user.id,
                    date=current,
                    domain="sleep",
                    metric_name="sleep_quality",
                    source="wearable",
                    value=round(sleep_quality, 0),
                    unit="percent",
                )
            )
            session.add(
                HealthMetric(
                    user_id=user.id,
                    date=current,
                    domain="health",
                    metric_name="pulse",
                    source="wearable",
                    value=pulse,
                    unit="bpm",
                )
            )
            session.add(
                HealthMetric(
                    user_id=user.id,
                    date=current,
                    domain="activity",
                    metric_name="calories_burned",
                    source="wearable",
                    value=calories,
                    unit="kcal",
                )
            )
            session.add(
                HealthMetric(
                    user_id=user.id,
                    date=current,
                    domain="activity",
                    metric_name="steps",
                    source="activity_log",
                    value=steps,
                    unit="steps",
                )
            )

            ts = datetime.combine(current, datetime.min.time(), tzinfo=timezone.utc).replace(hour=20)
            session.add(
                MoodLog(
                    user_id=user.id,
                    timestamp=ts,
                    mood_score=mood,
                    energy=energy,
                    tags=["work" if workload > 0.6 else "personal"],
                )
            )
            session.add(
                ActivityLog(
                    user_id=user.id,
                    date=current,
                    steps=max(1200, steps),
                    workouts=workouts,
                    minutes_active=max(15, int(steps / 120)),
                )
            )

            if workload > 0.6:
                session.add(
                    EmotionEvent(
                        user_id=user.id,
                        timestamp=datetime.combine(current, datetime.min.time(), tzinfo=timezone.utc).replace(
                            hour=14
                        ),
                        category="stress",
                        count=self.rng.randint(1, 3),
                    )
                )

            meditation_done = self.rng.random() > (0.35 if stress_week else 0.15)
            walk_done = self.rng.random() > (0.55 if stress_week else 0.25)
            read_done = sleep_hours >= 6.5 and self.rng.random() > (0.5 if stress_week else 0.2)

            session.add_all(
                [
                    HabitLog(habit_id=habits[0].id, date=current, completed=meditation_done),
                    HabitLog(habit_id=habits[1].id, date=current, completed=walk_done),
                    HabitLog(habit_id=habits[2].id, date=current, completed=read_done),
                ]
            )

            if is_workday and workload > 0.6:
                session.add(
                    LocationVisit(
                        user_id=user.id,
                        place_name="Downtown Office",
                        category="work",
                        timestamp=datetime.combine(current, datetime.min.time(), tzinfo=timezone.utc).replace(
                            hour=9
                        ),
                    )
                )
            elif day_offset in (5, 6):
                session.add(
                    LocationVisit(
                        user_id=user.id,
                        place_name="Riverside Park",
                        category="outdoors",
                        timestamp=datetime.combine(current, datetime.min.time(), tzinfo=timezone.utc).replace(
                            hour=11
                        ),
                    )
                )

            journal_text, topics = self._journal_for_day(current, workload, mood, sleep_hours, stress_week)
            journal_entry: JournalEntry | None = None
            if journal_text:
                journal_entry = JournalEntry(
                    user_id=user.id,
                    timestamp=datetime.combine(current, datetime.min.time(), tzinfo=timezone.utc).replace(
                        hour=21, minute=30
                    ),
                    text=journal_text,
                    detected_topics=topics,
                )
                session.add(journal_entry)
                await session.flush()

                summary_text = self._daily_summary_for(journal_text, mood, sleep_hours, workload)
                session.add(
                    DailySummary(
                        user_id=user.id,
                        date=current,
                        summary=summary_text,
                        source_entry_id=journal_entry.id,
                    )
                )

            if day_offset in (0, 3, 6) and not stress_week:
                session.add(
                    Photo(
                        user_id=user.id,
                        timestamp=datetime.combine(current, datetime.min.time(), tzinfo=timezone.utc).replace(
                            hour=17
                        ),
                        caption="Sunset walk" if day_offset == 6 else "Coffee and planning",
                        place="Riverside Park" if day_offset == 6 else "Home",
                    )
                )

            # Goal completion events
            if walk_done and goals[0].title.startswith("Run"):
                session.add(
                    GoalCompletion(
                        goal_id=goals[0].id,
                        user_id=user.id,
                        date=current,
                        completed=True,
                    )
                )
            if read_done and goals[1].title.startswith("Reduce"):
                session.add(
                    GoalCompletion(
                        goal_id=goals[1].id,
                        user_id=user.id,
                        date=current,
                        completed=True,
                    )
                )

        # Quiz answers as fallback source (only for one day in stress week — sparse)
        if stress_week:
            session.add(
                QuizAnswer(
                    user_id=user.id,
                    key="sleep_minutes",
                    value=str(int(week_sleep_minutes[0])),
                    answered_at=datetime.combine(
                        week_start, datetime.min.time(), tzinfo=timezone.utc
                    ).replace(hour=8),
                )
            )

        run_goal, screen_goal, project_goal = goals
        run_goal.progress = min(1.0, 0.15 + week_idx * 0.08 - (0.06 if stress_week else 0))
        screen_goal.progress = min(1.0, 0.35 + week_idx * 0.05 - (0.12 if stress_week else 0))
        project_goal.progress = min(1.0, 0.45 + week_idx * 0.06 + (0.04 if stress_week else 0))

        return {
            "sleep_minutes": round(sum(week_sleep_minutes) / 7, 1),
            "sleep_quality": round(sum(week_sleep_quality) / 7, 1),
            "pulse": round(sum(week_pulse) / 7, 1),
            "calories_burned": round(sum(week_calories) / 7, 1),
            "steps": round(sum(week_steps) / 7, 1),
        }

    def _daily_summary_for(self, journal_text: str, mood: int, sleep_hours: float, workload: float) -> str:
        if workload > 0.7:
            return f"High-pressure workday; mood {mood}/10, sleep {sleep_hours:.1f}h. {journal_text[:80]}…"
        if sleep_hours < 6.0:
            return f"Short sleep ({sleep_hours:.1f}h) affected energy; mood {mood}/10."
        return f"Steady day with mood {mood}/10 and {sleep_hours:.1f}h sleep."

    def _journal_for_day(
        self, current: date, workload: float, mood: int, sleep_hours: float, stress_week: bool
    ) -> tuple[str | None, list[str]]:
        if self.rng.random() > 0.72 and workload < 0.5:
            return None, []

        if stress_week and workload > 0.7:
            texts = [
                "Another long day. Deadline pressure kept me at the desk until late. Skipped my walk again.",
                "Meetings stacked back-to-back. Felt wired but exhausted. Hard to wind down for sleep.",
                "Pushed the side project forward but traded sleep for it. Mood feels flat.",
            ]
            return self.rng.choice(texts), ["work", "stress", "deadline"]

        if sleep_hours < 6.0:
            return (
                f"Only got {sleep_hours:.1f} hours of sleep. Felt sluggish and short-tempered most of the day.",
                ["sleep", "fatigue"],
            )

        if mood >= 7:
            return (
                "Good energy today. Morning meditation helped me stay focused without feeling rushed.",
                ["mindfulness", "balance"],
            )

        return (
            "Steady day. Nothing dramatic, but noticed I do better when I protect the evening routine.",
            ["routine"],
        )


async def seed_database(session: AsyncSession, memory: MemoryStore, seed: int = 42) -> User:
    generator = SeedGenerator(seed=seed)
    return await generator.run(session, memory)


async def get_seeded_user(session: AsyncSession) -> User | None:
    result = await session.execute(select(User).options(selectinload(User.habits)).limit(1))
    return result.scalar_one_or_none()


async def ensure_demo_data(session: AsyncSession, memory: MemoryStore) -> User | None:
    """Seed demo data when the database is empty (e.g. on first Space startup)."""
    count = await session.scalar(select(func.count()).select_from(User))
    if count:
        return None

    logger.info("No users found — seeding demo data for Alex Rivera")
    user = await seed_database(session, memory)
    logger.info("Demo data ready for user %s (%s)", user.name, user.id)
    return user
