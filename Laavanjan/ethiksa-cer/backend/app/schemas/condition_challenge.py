"""Pydantic schemas for ConditionChallenge request/response objects."""

import uuid
from datetime import datetime

from pydantic import BaseModel, field_validator


class ConditionChallengeRead(BaseModel):
    id: uuid.UUID
    scan_id: uuid.UUID
    control_id: str
    condition_name: str
    user_email: str
    message: str
    status: str  # pending | accepted | dismissed
    reviewer_note: str | None
    reviewed_by: str | None
    reviewed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConditionChallengeCreate(BaseModel):
    control_id: str
    condition_name: str
    message: str

    @field_validator("message")
    @classmethod
    def message_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Message cannot be empty")
        return v


class ChallengeReview(BaseModel):
    decision: str  # "accepted" | "dismissed"
    note: str | None = None
    # When decision is "accepted", the frontend supplies the flipped scanner value.
    # Not required for "dismissed".
    overridden_present: bool | None = None

    @field_validator("decision")
    @classmethod
    def valid_decision(cls, v: str) -> str:
        if v not in ("accepted", "dismissed"):
            raise ValueError("decision must be 'accepted' or 'dismissed'")
        return v
