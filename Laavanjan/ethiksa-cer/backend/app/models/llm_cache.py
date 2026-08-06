"""LLMCache model — determinism cache for S5/S9 LLM calls (Fix 4 / G-3).

Replaces the previous file-based store under ``.s9_cache``. On ephemeral
hosts (e.g. Hugging Face Spaces) a local directory is wiped on every restart,
so identical re-scans were missing the cache and re-running the LLM — which
drifts slightly even at temperature=0. Persisting the cache in Postgres makes
it survive restarts and be shared across workers.

The row is keyed by the deterministic cache key built in :mod:`app.pipeline.s9_cache`
(``workspace_hash | control_id | plugin_versions | registry_version |
prompt_kind | prompt_version``). For a given key the payload is deterministic,
so rows are written once and never updated.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LLMCache(Base):
    __tablename__ = "llm_cache"

    # SHA-256 hex digest of the deterministic cache key.
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    # The cached payload, e.g. {"prompt_kind": ..., "raw": ...}.
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
