from datetime import date, datetime
from enum import Enum

try:
    from enum import StrEnum
except ImportError:

    class StrEnum(str, Enum):
        pass

from pydantic import BaseModel, Field


class PatternKind(StrEnum):
    BASELINE = "baseline"
    CORRELATION = "correlation"
    CONTRADICTION = "contradiction"
    PROGRESS = "progress"
    SETBACK = "setback"
    TREND = "trend"


class Observation(BaseModel):
    domain: str
    metric: str
    value: float | int | str
    baseline: float | int | None = None
    delta: float | int | None = None
    unit: str | None = None
    note: str | None = None


class Pattern(BaseModel):
    kind: PatternKind
    title: str
    explanation: str
    evidence: list[str] = Field(default_factory=list)
    strength: float = Field(ge=0.0, le=1.0)
    impact: float = Field(ge=0.0, le=1.0)
    relevance: float = Field(default=0.8, ge=0.0, le=1.0)
    domains: list[str] = Field(default_factory=list)


class WeekContext(BaseModel):
    user_id: str
    user_name: str
    week_start: date
    week_end: date
    observations: list[Observation] = Field(default_factory=list)
    patterns: list[Pattern] = Field(default_factory=list)
    journal_highlights: list[str] = Field(default_factory=list)
    journal_entry_count: int = 0
    prior_weeks_count: int = 0
    week_aggregate: dict | None = Field(
        default=None,
        description="Normalized week aggregate contract per weekly-summary-data-flow.md",
    )
    week_in_numbers: list[str] = Field(
        default_factory=list,
        description="Pre-computed deduplicated metric lines for the agent",
    )
    content_language: str = "en"


class MemoryHit(BaseModel):
    text: str
    source_type: str
    source_date: date | datetime | None = None
    score: float = 0.0


class RankedPattern(Pattern):
    rank_score: float = 0.0
