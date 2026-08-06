from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from statistics import mean

from pydantic_ai import Agent, RunContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.models import ActivityLog, MoodLog, SleepLog
from app.memory.rag import MemoryStore
from app.schemas.analysis import MemoryHit, RankedPattern, WeekContext
from app.schemas.report import WeeklyReport

REFLECTION_INSTRUCTIONS = """\
You generate a weekly life report from pre-computed, normalized aggregates and detected patterns.

Your job is structured analysis — NOT a chronological summary of journal entries or a flat metric dump.

The report should feel like:
"Someone analyzed my week carefully and showed me connections I hadn't noticed."

Generate the entire report in the language specified by content_language in the aggregate.

## Input you receive

1. Week aggregate contract — normalized daily facts, week totals, daily summaries, notable excerpts, historical context
2. Pre-computed week_in_numbers — deduplicated canonical metric lines (USE THESE EXACTLY)
3. Ranked patterns — verified cross-domain trends, correlations, contradictions
4. Journal highlights — excerpts from this week
5. Retrieved memory — similar past moments

Use ONLY information present in the provided data.
If you need more detail, use tools (get_metric_history, search_memory) — never guess.

## Critical rules

### Metric deduplication
- Each metric appears EXACTLY ONCE in week_in_numbers.
- Copy the pre-computed week_in_numbers lines verbatim — do not rephrase, recalculate, or add alternate interpretations.
- NEVER mention sleep twice under different scales (hours vs minutes vs quality as a separate sleep section).
- Sleep duration and sleep quality are distinct metrics — include each once only if present in week_in_numbers.

### Structured analysis over summarization
- Do NOT produce a generic GPT-style summary of journal text.
- Connect domains: workload ↔ sleep ↔ mood ↔ activity ↔ habits ↔ goals.
- insights[] must contain 2–4 cross-domain chains when patterns support them.
- Each insight needs: claim (the connection), evidence[] (specific facts), confidence (high/medium/low).

### Period comparison
- When historical_context.comparison_available is true, populate period_comparison[] with 1–3 concrete deltas vs the prior period.
- Use historical_context.correlations and prior_metrics — do not invent comparisons.

### Separation of facts and prose
- week_in_numbers = deterministic facts (pre-computed)
- insights / what_changed / period_comparison = structured analysis grounded in patterns
- week_story = narrative of events from journal highlights and daily summaries
- emotional_pattern = mood/energy trends only, no inferred causes

Never invent: events, emotions, causes, diagnoses, motivations, relationships, unsupported advice.
If information is missing, leave the corresponding field empty.

## Tone
- warm, natural, observant, concise, human
- Avoid: therapist, coach, scientist, productivity guru, AI assistant voice
- Avoid abstract phrases: emotional journey, search for balance, meaningful moments, life lessons

## Output mapping (WeeklyReport JSON)

1. headline — one short concrete line: what kind of week this was

2. week_story — what happened from journal highlights and daily summaries
   - Do NOT put metrics or mood trends here
   - Length by journal entry count: >15 → 2–4 paragraphs; 5–15 → 1–2; <5 → 1 short; <2 → one sentence

3. progress + setbacks — Key Moments split from journal/pattern evidence
   - 0–2 notable events total: leave both empty
   - 3–6: include all; >6: top 5 total

4. week_in_numbers — copy pre-computed lines exactly as provided (list of strings)

5. period_comparison — 1–3 items when comparison_available; empty otherwise

6. insights — 2–4 InsightChain objects when patterns support cross-domain connections
   - Example: {"claim": "Heavy workdays preceded shorter sleep and lower mood", "evidence": ["Mon–Wed journal tagged stress", "Sleep avg 5.2h vs 7.1h baseline"], "confidence": "high"}

7. what_changed — max 2 meaningful changes from Observations or ranked patterns

8. emotional_pattern — 1–3 sentences on mood/energy trends only; empty if no mood data

9. recommendation — max 1 item, only if strong pattern exists; no imperative language

10. contradictions — only from ranked patterns tagged contradiction; empty otherwise

11. memory_connections — only if retrieved memory provided; brief and concrete

The report should answer:
1. What happened this week?
2. What connections exist between my data domains?
3. How does this week compare to before?
4. What stood out?

Not: "This is an AI summary of my notes."
"""


@dataclass
class AgentDeps:
    session: AsyncSession
    memory: MemoryStore
    user_id: str
    week_start: date


def _format_context(context: WeekContext, ranked_patterns: list[RankedPattern], memory_hits: list[MemoryHit]) -> str:
    aggregate = json.dumps(context.week_aggregate or {}, indent=2)
    patterns = json.dumps([p.model_dump() for p in ranked_patterns], indent=2)
    week_numbers = json.dumps(context.week_in_numbers, indent=2)
    journals = json.dumps(context.journal_highlights, indent=2)
    memory = json.dumps([m.model_dump(mode="json") for m in memory_hits], indent=2)
    observations = json.dumps([o.model_dump() for o in context.observations], indent=2)

    return f"""\
User: {context.user_name}
Week: {context.week_start.isoformat()} to {context.week_end.isoformat()}
Content language: {context.content_language}
Journal entries this week: {context.journal_entry_count}
Prior weeks in history: {context.prior_weeks_count}

=== Week aggregate contract (normalized, trustworthy) ===
{aggregate}

=== Pre-computed week_in_numbers (COPY VERBATIM — one line per metric, already deduplicated) ===
{week_numbers}

=== Observations (computed metrics with baselines) ===
{observations}

=== Ranked patterns (primary evidence for insights, what_changed, contradictions) ===
{patterns}

=== Journal highlights this week ===
{journals}

=== Retrieved memory (similar past moments — use only if relevant) ===
{memory}

Write the weekly report following your instructions.
Use pre-computed week_in_numbers exactly — do not recalculate or duplicate metrics.
Build insights from cross-domain patterns, not from re-summarizing journal text.
"""


class ReflectionAgent:
    def __init__(self, memory: MemoryStore) -> None:
        settings = get_settings()
        self.memory = memory
        self.agent: Agent[AgentDeps, WeeklyReport] = Agent(
            f"openai:{settings.openai_model}",
            deps_type=AgentDeps,
            output_type=WeeklyReport,
            instructions=REFLECTION_INSTRUCTIONS,
        )
        self._register_tools()

    def _register_tools(self) -> None:
        @self.agent.tool
        async def get_metric_history(ctx: RunContext[AgentDeps], metric: str, weeks: int = 6) -> str:
            """Fetch historical metric values for sleep, mood, or activity."""
            user_id = ctx.deps.user_id
            end = ctx.deps.week_start - timedelta(days=1)
            start = end - timedelta(weeks=weeks)

            if metric.lower() in {"sleep", "avg_sleep", "sleep_hours"}:
                result = await ctx.deps.session.execute(
                    select(SleepLog)
                    .where(SleepLog.user_id == user_id, SleepLog.date >= start, SleepLog.date <= end)
                    .order_by(SleepLog.date)
                )
                rows = result.scalars().all()
                if not rows:
                    return "No prior sleep data."
                return json.dumps(
                    {
                        "metric": "sleep_hours",
                        "average": round(mean(r.hours for r in rows), 2),
                        "samples": [{"date": r.date.isoformat(), "hours": r.hours, "quality": r.quality} for r in rows],
                    },
                    indent=2,
                )

            if metric.lower() in {"mood", "avg_mood"}:
                result = await ctx.deps.session.execute(
                    select(MoodLog)
                    .where(MoodLog.user_id == user_id, MoodLog.timestamp >= start, MoodLog.timestamp <= end)
                    .order_by(MoodLog.timestamp)
                )
                rows = result.scalars().all()
                if not rows:
                    return "No prior mood data."
                return json.dumps(
                    {
                        "metric": "mood_score",
                        "average": round(mean(r.mood_score for r in rows), 2),
                        "samples": [
                            {"date": r.timestamp.date().isoformat(), "mood": r.mood_score, "energy": r.energy}
                            for r in rows
                        ],
                    },
                    indent=2,
                )

            if metric.lower() in {"activity", "steps", "avg_steps"}:
                result = await ctx.deps.session.execute(
                    select(ActivityLog)
                    .where(ActivityLog.user_id == user_id, ActivityLog.date >= start, ActivityLog.date <= end)
                    .order_by(ActivityLog.date)
                )
                rows = result.scalars().all()
                if not rows:
                    return "No prior activity data."
                return json.dumps(
                    {
                        "metric": "steps",
                        "average": int(mean(r.steps for r in rows)),
                        "samples": [
                            {"date": r.date.isoformat(), "steps": r.steps, "workouts": r.workouts} for r in rows
                        ],
                    },
                    indent=2,
                )

            return f"Unknown metric '{metric}'. Try sleep, mood, or activity."

        @self.agent.tool
        async def search_memory(ctx: RunContext[AgentDeps], query: str, limit: int = 5) -> str:
            """Search semantically similar past journal moments before the current week."""
            hits = await ctx.deps.memory.search_memory(
                user_id=ctx.deps.user_id,
                query=query,
                limit=limit,
                before_date=ctx.deps.week_start,
            )
            if not hits:
                return "No similar past moments found."
            return json.dumps([h.model_dump(mode="json") for h in hits], indent=2)

    async def generate(
        self,
        session: AsyncSession,
        context: WeekContext,
        ranked_patterns: list[RankedPattern],
        memory_hits: list[MemoryHit],
    ) -> WeeklyReport:
        prompt = _format_context(context, ranked_patterns, memory_hits)
        deps = AgentDeps(
            session=session,
            memory=self.memory,
            user_id=context.user_id,
            week_start=context.week_start,
        )
        result = await self.agent.run(prompt, deps=deps)
        report = result.output
        report.week_start = context.week_start
        report.week_end = context.week_end

        # Enforce pre-computed deduplicated metrics regardless of model output
        if context.week_in_numbers:
            report.week_in_numbers = list(context.week_in_numbers)

        return report
