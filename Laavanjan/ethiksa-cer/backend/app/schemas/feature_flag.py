"""Pydantic schemas for feature flags and admin project views."""

from datetime import datetime

from pydantic import BaseModel


class FeatureFlagRead(BaseModel):
    name: str
    label: str
    description: str | None
    enabled_for_free: bool
    enabled_for_pro: bool
    updated_at: datetime | None = None
    model_config = {"from_attributes": True}


class FeatureFlagPatch(BaseModel):
    enabled_for_free: bool | None = None
    enabled_for_pro: bool | None = None


class AdminProjectRead(BaseModel):
    id: str
    name: str
    github_url: str | None = None
    plan: str
    created_at: str
    owner_email: str | None = None
    scan_count: int = 0
    latest_scan_status: str | None = None


class PlanPatch(BaseModel):
    plan: str
