from datetime import date

from pydantic import BaseModel, Field


class InsightChain(BaseModel):
    claim: str = Field(description="Cross-domain insight connecting two or more data domains")
    evidence: list[str] = Field(default_factory=list, description="Specific facts supporting the claim")
    confidence: str = Field(description="high, medium, or low based on evidence strength")


class WeeklyReport(BaseModel):
    headline: str = Field(description="One short concrete line summarizing what kind of week this was")
    week_start: date
    week_end: date
    week_story: str = Field(
        description=(
            "Week Story: what happened this week from journal highlights and pattern evidence. "
            "Length depends on journal entry count. Do not include metrics or mood trends here."
        )
    )
    progress: list[str] = Field(
        default_factory=list,
        description="Key Moments (positive): completed or positive moments. Empty if fewer than 3 notable events total.",
    )
    setbacks: list[str] = Field(
        default_factory=list,
        description="Key Moments (friction): missed habits, drops, lagging goals. Empty if fewer than 3 notable events total.",
    )
    week_in_numbers: list[str] = Field(
        default_factory=list,
        description=(
            "Week in Numbers: one deduplicated line per canonical metric from pre-computed week_in_numbers. "
            "Never repeat a metric under a different name or scale."
        ),
    )
    period_comparison: list[str] = Field(
        default_factory=list,
        description=(
            "Period-over-period comparison vs prior period when comparison_available is true. "
            "Empty if no historical context."
        ),
    )
    insights: list[InsightChain] = Field(
        default_factory=list,
        description=(
            "Cross-domain insight chains (e.g. workload -> sleep -> mood) with evidence. "
            "2-4 items when patterns support them."
        ),
    )
    what_changed: list[str] = Field(
        default_factory=list,
        description="What Changed: maximum 2 meaningful changes supported by data. Empty if none.",
    )
    emotional_pattern: str = Field(
        description=(
            "Emotional Pattern: 1–3 sentences on mood/energy trends only — no inferred causes. "
            "Empty if mood/energy data is missing."
        )
    )
    recommendation: list[str] = Field(
        default_factory=list,
        description="Recommendation: maximum 1 sentence, no imperative language. Empty if no strong pattern.",
    )
    contradictions: list[str] = Field(
        default_factory=list,
        description="Only contradictions explicitly supported by pattern data. Empty if none.",
    )
    memory_connections: list[str] = Field(
        default_factory=list,
        description="Brief links to similar past moments from retrieved memory. Empty if none provided.",
    )


class WeeklyReportResponse(BaseModel):
    id: str
    user_id: str
    week_start: date
    week_end: date
    report: WeeklyReport


class UserSummary(BaseModel):
    id: str
    name: str
    email: str


class WeekOption(BaseModel):
    week_start: date
    week_end: date
    label: str


class GenerateReportRequest(BaseModel):
    user_id: str
    week_start: date
