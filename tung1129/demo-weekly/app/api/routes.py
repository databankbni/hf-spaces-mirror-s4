from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.engine import get_session
from app.db.models import JournalEntry, User, WeeklyReport
from app.memory.rag import MemoryStore
from app.pipeline.orchestrator import ReportPipeline
from app.schemas.report import (
    GenerateReportRequest,
    UserSummary,
    WeekOption,
    WeeklyReport as WeeklyReportSchema,
    WeeklyReportResponse,
)
from app.seed.generator import seed_database

router = APIRouter()
_pipeline: ReportPipeline | None = None
_memory_store: MemoryStore | None = None


def get_pipeline() -> ReportPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = ReportPipeline()
    return _pipeline


def get_memory_store() -> MemoryStore:
    global _memory_store
    if _memory_store is None:
        _memory_store = MemoryStore()
    return _memory_store


def _week_end(week_start: date) -> date:
    return week_start + timedelta(days=6)


@router.post("/seed")
async def seed(session: AsyncSession = Depends(get_session)) -> dict:
    user = await seed_database(session, get_memory_store())
    return {"message": "Database seeded", "user_id": user.id, "user_name": user.name}


@router.get("/users", response_model=list[UserSummary])
async def list_users(session: AsyncSession = Depends(get_session)) -> list[UserSummary]:
    result = await session.execute(select(User).order_by(User.created_at))
    users = result.scalars().all()
    return [UserSummary(id=u.id, name=u.name, email=u.email) for u in users]


@router.get("/users/{user_id}/weeks", response_model=list[WeekOption])
async def list_weeks(user_id: str, session: AsyncSession = Depends(get_session)) -> list[WeekOption]:
    result = await session.execute(
        select(JournalEntry.timestamp)
        .where(JournalEntry.user_id == user_id)
        .order_by(JournalEntry.timestamp.asc())
    )
    timestamps = result.scalars().all()
    if not timestamps:
        raise HTTPException(status_code=404, detail="No data for user. Run /api/seed first.")

    week_starts: set[date] = set()
    for ts in timestamps:
        d = ts.date() if hasattr(ts, "date") else ts
        week_starts.add(d - timedelta(days=d.weekday()))

    options: list[WeekOption] = []
    for ws in sorted(week_starts):
        we = _week_end(ws)
        options.append(
            WeekOption(
                week_start=ws,
                week_end=we,
                label=f"{ws.strftime('%b %d')} – {we.strftime('%b %d, %Y')}",
            )
        )
    return options


@router.post("/reports/generate", response_model=WeeklyReportResponse)
async def generate_report(
    body: GenerateReportRequest,
    session: AsyncSession = Depends(get_session),
) -> WeeklyReportResponse:
    user_result = await session.execute(select(User).where(User.id == body.user_id))
    if user_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="User not found")

    try:
        result = await get_pipeline().generate(session, body.user_id, body.week_start)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Report generation failed: {exc}") from exc

    return WeeklyReportResponse(
        id=result.report_id,
        user_id=body.user_id,
        week_start=result.report.week_start,
        week_end=result.report.week_end,
        report=result.report,
    )


@router.get("/reports/{report_id}", response_model=WeeklyReportResponse)
async def get_report(report_id: str, session: AsyncSession = Depends(get_session)) -> WeeklyReportResponse:
    result = await session.execute(select(WeeklyReport).where(WeeklyReport.id == report_id))
    stored = result.scalar_one_or_none()
    if stored is None:
        raise HTTPException(status_code=404, detail="Report not found")

    report = WeeklyReportSchema.model_validate(stored.report_data)
    return WeeklyReportResponse(
        id=stored.id,
        user_id=stored.user_id,
        week_start=stored.week_start,
        week_end=stored.week_end,
        report=report,
    )
