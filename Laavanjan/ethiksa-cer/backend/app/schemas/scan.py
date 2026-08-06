"""Pydantic schemas for Scan request/response objects."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class ScanCreate(BaseModel):
    project_id: uuid.UUID
    allow_cache: bool = True  # False → skip incremental reuse; run every control fresh


class ScanRead(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    status: str
    cache_mode: str = "fresh"
    celery_task_id: str | None
    commit_sha: str | None = None
    workspace_hash: str | None = None
    cer_observability_summary: dict | None = None
    # Incremental re-scan diff: [{path, status}] where status is modified/added/deleted.
    # None when this was a full (first) scan.
    changed_files: list | None = None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ScanSummary(BaseModel):
    scan_id: uuid.UUID
    github_url: str | None
    name: str


class SupplementRead(BaseModel):
    id: uuid.UUID
    scan_id: uuid.UUID
    control_id: str
    supplement_prompt: str
    artefact_type_expected: str
    declared_path: str | None
    existence_check_result: str
    status_after_supplement: str
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SupplementPatch(BaseModel):
    declared_path: str | None = None
