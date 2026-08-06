"""S9 idempotency cache (Fix 4 / G-3).

Identical (workspace_hash, control_id, plugin_versions, registry_version,
prompt_version) must yield bit-identical output. temperature=0 is necessary but
not sufficient — shared inference infrastructure can still drift between calls.
This cache enforces reproducibility at the application layer.

Backend
-------
A Postgres table (``llm_cache``), one row per cache key, via the ORM model
:class:`app.models.llm_cache.LLMCache`. This replaces the previous file-based
store under ``.s9_cache``: on ephemeral hosts (e.g. Hugging Face Spaces) a local
directory is wiped on every restart, so identical re-scans missed the cache and
re-ran the LLM. A database-backed cache survives restarts and is shared across
all workers.

Each ``get`` / ``set`` opens its own short-lived session so callers do not need
to thread a session through the pipeline. The public ``make_key`` / ``get`` /
``set`` API is unchanged. Cache failures must never break a scan — ``get``
returns ``None`` on any error; ``set`` rolls back and surfaces the error to its
caller, which logs and continues.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.core.database import SessionLocal
from app.models.llm_cache import LLMCache

# Bump PROMPT_VERSION whenever any S9 prompt template changes — that invalidates
# every cached entry deterministically without needing a manual purge.
# v3 adds the intake assessment_answers context block to every S5/S9 prompt.
# v4 strengthens REMEDIATE to actively use that context (concrete triggers for
# sensitive data types, vulnerable users, regulated/safety-critical/certification)
# instead of just permitting tone/prioritisation.
PROMPT_VERSION = "v4.remediate-context-triggers.2026-07"


def _plugin_versions_fingerprint(plugin_versions: dict[str, str] | None) -> str:
    if not plugin_versions:
        return "none"
    # Sort keys so equivalent dicts produce identical fingerprints.
    return json.dumps(plugin_versions, sort_keys=True, separators=(",", ":"))


def assessment_fingerprint(assessment_answers: dict[str, Any] | None) -> str:
    """Stable fingerprint of the intake questionnaire answers.

    assessment_answers is now rendered into the S5/S9 prompts (project risk
    context), so it must be part of the cache key: two projects sharing the
    same repository content (same workspace_hash) but different declared
    risk profiles must not silently share a cached LLM response.
    """
    if not assessment_answers:
        return "none"
    return json.dumps(assessment_answers, sort_keys=True, separators=(",", ":"))


def make_key(
    *,
    workspace_hash: str,
    control_id: str,
    plugin_versions: dict[str, str] | None,
    registry_version: str,
    prompt_kind: str,
    prompt_version: str = PROMPT_VERSION,
    assessment_context_fingerprint: str = "none",
) -> str:
    """Build the cache key documented in §6.2 of the spec.

    ``prompt_kind`` is one of: ``classify`` | ``explain`` | ``remediate`` so the
    three S9 calls do not collide on the same key.
    """
    raw = "|".join([
        workspace_hash or "no-hash",
        control_id,
        _plugin_versions_fingerprint(plugin_versions),
        registry_version or "no-registry",
        prompt_kind,
        prompt_version,
        assessment_context_fingerprint,
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get(key: str) -> dict[str, Any] | None:
    """Return the cached payload for ``key``, or None on miss.

    Never raises: §6 says cache failures must never break a scan, so any error
    (DB unreachable, etc.) is treated as a miss and the LLM is called again.
    """
    session = SessionLocal()
    try:
        row = session.get(LLMCache, key)
        return dict(row.payload) if row is not None else None
    except Exception:
        return None
    finally:
        session.close()


def set(key: str, payload: dict[str, Any]) -> None:  # noqa: A001 — match dict-style API
    """Persist ``payload`` for ``key`` (idempotent — payload is deterministic).

    A concurrent worker racing to insert the same key is harmless: the unique
    key constraint rejects the second insert and we treat it as already cached.
    """
    session = SessionLocal()
    try:
        if session.get(LLMCache, key) is not None:
            return
        session.add(LLMCache(key=key, payload=payload))
        session.commit()
    except IntegrityError:
        # Another worker inserted this key first — the value is deterministic,
        # so its row is equivalent to ours. Nothing to do.
        session.rollback()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
