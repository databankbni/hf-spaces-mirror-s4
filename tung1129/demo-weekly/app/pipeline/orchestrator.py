from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.reflection import ReflectionAgent
from app.analysis.builder import AnalysisBuilder
from app.db.models import WeeklyReport
from app.memory.rag import MemoryStore
from app.pipeline.ranking import rank_patterns
from app.schemas.analysis import MemoryHit, RankedPattern, WeekContext
from app.schemas.report import WeeklyReport as WeeklyReportSchema


@dataclass
class PipelineResult:
    context: WeekContext
    ranked_patterns: list[RankedPattern]
    memory_hits: list[MemoryHit]
    report: WeeklyReportSchema
    report_id: str


class ReportPipeline:
    def __init__(self) -> None:
        self.analysis = AnalysisBuilder()
        self.memory = MemoryStore()
        self.agent = ReflectionAgent(memory=self.memory)

    async def generate(self, session: AsyncSession, user_id: str, week_start: date) -> PipelineResult:
        context = await self.analysis.build(session, user_id, week_start)
        ranked = rank_patterns(context.patterns)
        memory_hits = await self.memory.retrieve_for_patterns(
            user_id=user_id,
            pattern_titles=[p.title for p in ranked],
            before_date=week_start,
            limit=5,
        )

        report = await self.agent.generate(
            session=session,
            context=context,
            ranked_patterns=ranked,
            memory_hits=memory_hits,
        )

        evidence_snapshot = {
            "week_aggregate": context.week_aggregate,
            "ranked_patterns": [p.model_dump() for p in ranked],
            "observations": [o.model_dump() for o in context.observations],
        }

        stored = WeeklyReport(
            user_id=user_id,
            period_type="weekly",
            week_start=context.week_start,
            week_end=context.week_end,
            plain_text=report.week_story,
            structured=report.model_dump(mode="json"),
            evidence_snapshot=evidence_snapshot,
            review_state="pending",
            report_data=report.model_dump(mode="json"),
        )
        session.add(stored)
        await session.commit()
        await session.refresh(stored)

        return PipelineResult(
            context=context,
            ranked_patterns=ranked,
            memory_hits=memory_hits,
            report=report,
            report_id=stored.id,
        )
