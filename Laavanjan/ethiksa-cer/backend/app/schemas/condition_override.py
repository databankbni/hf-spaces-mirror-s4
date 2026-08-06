"""Pydantic schemas for ConditionOverride request/response objects."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class ConditionOverrideRead(BaseModel):
    id: uuid.UUID
    scan_id: uuid.UUID
    control_id: str
    condition_name: str
    challenge_id: uuid.UUID
    overridden_present: bool
    reviewer_name: str
    note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConditionOverrideCreate(BaseModel):
    overridden_present: bool
    note: str | None = None
