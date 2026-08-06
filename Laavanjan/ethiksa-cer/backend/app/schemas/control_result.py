"""Pydantic schemas for ControlResult request/response objects."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ControlResultRead(BaseModel):
    """Per-control outcome returned as part of a report."""

    id: uuid.UUID
    scan_id: uuid.UUID
    control_id: str
    outcome: str  # evidence_found | partial | missing | not_triggered | not_evaluable
    evidence: dict[str, Any] | None
    explanation: str | None
    remediation: str | None
    student_summary: str | None = None
    what_is_present: str | None = None
    what_is_missing: str | None = None
    deterministic_explanation: str | None = None
    doc_classification: str | None = None
    llm_outcome: str | None = None
    llm_confidence: float | None = None
    llm_evidence: dict[str, Any] | None = None
    llm_reasoning: str | None = None

    # Human-in-the-loop review
    review_status: str = "auto"  # auto | pending_review | confirmed | overridden
    final_outcome: str | None = None
    reviewer: str | None = None
    reviewer_note: str | None = None
    reviewed_at: datetime | None = None

    created_at: datetime

    model_config = {"from_attributes": True}


class ControlHistoryEntry(BaseModel):
    """One completed scan's result for a single control — used to build the version history timeline."""

    version: int                      # 1-based, ordered by completed_at ascending
    scan_id: uuid.UUID
    completed_at: datetime
    commit_sha: str | None
    result: ControlResultRead | None  # None when the control had no result in this scan


class ReviewSubmit(BaseModel):
    """A human reviewer's decision on a flagged control."""

    decision: str  # "confirm" (keep LLM outcome) | "override" (set a new one)
    final_outcome: str | None = None  # required when decision == "override"
    reviewer: str | None = None
    note: str | None = None
