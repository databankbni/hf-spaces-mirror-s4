"""LLMUsageEvent — one row per LLM call made during S5 or S9.

Captures token counts and model provenance so the admin panel can surface
real-time cost estimates and cache-efficiency metrics per scan.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LLMUsageEvent(Base):
    __tablename__ = "llm_usage_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    scan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("scans.id"), nullable=False, index=True
    )
    control_id: Mapped[str] = mapped_column(String(50), nullable=False)
    # "s5" (bridge scanner) or "s9" (explanation/remediation)
    stage: Mapped[str] = mapped_column(String(10), nullable=False)
    # e.g. explain / remediate / classify / s5_bridge_select / s5_bridge_classify
    prompt_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    # e.g. claude-haiku-4-5-20251001 / claude-sonnet-4-6 / ollama / gemini / cache
    model: Mapped[str] = mapped_column(String(60), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cache_hit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
