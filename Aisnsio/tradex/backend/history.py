"""Build history — every strategy a user has built, kept server-side.

Builds used to live only in the page's memory, so a reload lost work the customer
had paid credits for. Each build and each later version is now saved against the
user and can be reopened, downloaded, revised or improved.

Wire-up (main.py):

    from history import history_router, ensure_schema as _ensure_history_schema
    _ensure_history_schema()
    app.include_router(history_router)
"""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from db import LOCK, get_conn

_SCHEMA = """
CREATE TABLE IF NOT EXISTS builds (
    id          TEXT PRIMARY KEY,
    user_id     TEXT,
    ts          REAL,
    updated     REAL,
    name        TEXT,
    mode        TEXT,          -- text | link
    source      TEXT,          -- the description or the URL
    targets     TEXT,          -- json list of platform ids
    spec        TEXT,          -- json StrategySpec
    code        TEXT,          -- json {target: code}
    model       TEXT,
    complexity  TEXT,
    credits     INTEGER,
    version     INTEGER,
    versions    TEXT           -- json {target: [code, code, ...]}, oldest first
);
CREATE INDEX IF NOT EXISTS builds_user_idx ON builds (user_id, ts);
"""


def ensure_schema() -> None:
    with LOCK:
        conn = get_conn()
        conn.executescript(_SCHEMA)
        # Added after the table shipped; existing rows keep their data.
        try:
            conn.execute("ALTER TABLE builds ADD COLUMN versions TEXT")
        except Exception:
            pass
        conn.commit()


def _identity(request: Request) -> str:
    from auth import current_identity

    return current_identity(request)


def _loads(raw, fallback):
    try:
        return json.loads(raw) if raw else fallback
    except Exception:
        return fallback


def _name_for(spec: dict, mode: str, source: str) -> str:
    """A recognisable title, so the list is scannable months later."""
    for key in ("name", "strategy_name", "title"):
        if isinstance(spec, dict) and spec.get(key):
            return str(spec[key])[:120]
    if mode == "link" and source:
        return source.replace("https://", "").replace("http://", "")[:120]
    return (source or "Untitled strategy").strip()[:120]


def save_build(user_id: str, *, spec: dict, code: dict, mode: str = "text",
               source: str = "", targets: list | None = None, model: str = "",
               complexity: str = "", credits: int = 0) -> str | None:
    """Record a completed build. Never raises — a history write must not fail a
    build the customer already paid for."""
    if user_id in ("guest", ""):
        return None
    try:
        bid = uuid.uuid4().hex
        now = time.time()
        with LOCK:
            conn = get_conn()
            conn.execute(
                "INSERT INTO builds (id, user_id, ts, updated, name, mode, source,"
                " targets, spec, code, model, complexity, credits, version, versions)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (bid, user_id, now, now, _name_for(spec or {}, mode, source), mode,
                 (source or "")[:500], json.dumps(targets or list((code or {}).keys())),
                 json.dumps(spec or {}), json.dumps(code or {}), model, complexity,
                 int(credits or 0), 1,
                 json.dumps({t: [c] for t, c in (code or {}).items() if c})),
            )
            conn.commit()
        return bid
    except Exception:
        return None


def update_build_code(build_id: str, user_id: str, target: str, code: str) -> bool:
    """Store a new version of one platform's code against the original build.

    Every version is kept rather than overwritten: a revise or improve can make
    the strategy worse, and without the earlier copy there is no way back."""
    try:
        row = get_conn().execute(
            "SELECT code, version, versions FROM builds WHERE id = ? AND user_id = ?",
            (build_id, user_id),
        ).fetchone()
        if row is None:
            return False
        codes = _loads(row["code"], {})
        codes[target] = code
        vers = _loads(row["versions"], None)
        if not isinstance(vers, dict):
            # Pre-versioning row: seed from what it currently holds.
            vers = {t: [c] for t, c in _loads(row["code"], {}).items() if c}
        hist = vers.get(target) or []
        if not hist or hist[-1] != code:        # a no-op save is not a version
            hist.append(code)
        vers[target] = hist[-20:]               # bound it; nobody needs 200 revisions
        with LOCK:
            conn = get_conn()
            conn.execute(
                "UPDATE builds SET code = ?, versions = ?, updated = ?, version = ?"
                " WHERE id = ?",
                (json.dumps(codes), json.dumps(vers), time.time(),
                 (row["version"] or 1) + 1, build_id),
            )
            conn.commit()
        return True
    except Exception:
        return False


history_router = APIRouter(prefix="/api/history", tags=["history"])


@history_router.get("")
def list_builds(request: Request, limit: int = 100):
    """The user's builds, newest first. Code is left out of the list — it can be
    hundreds of kilobytes and is only needed when one is opened."""
    uid = _identity(request)
    if uid in ("guest", ""):
        return {"builds": []}
    rows = get_conn().execute(
        "SELECT id, ts, updated, name, mode, source, targets, model, complexity,"
        " credits, version FROM builds WHERE user_id = ? ORDER BY ts DESC LIMIT ?",
        (uid, max(1, min(limit, 300))),
    ).fetchall()
    return {"builds": [{
        "id": r["id"], "ts": r["ts"], "updated": r["updated"], "name": r["name"],
        "mode": r["mode"], "source": r["source"],
        "targets": _loads(r["targets"], []), "model": r["model"],
        "complexity": r["complexity"], "credits": r["credits"], "version": r["version"],
    } for r in rows]}


@history_router.get("/{bid}")
def get_build(bid: str, request: Request):
    uid = _identity(request)
    r = get_conn().execute(
        "SELECT * FROM builds WHERE id = ? AND user_id = ?", (bid, uid)
    ).fetchone()
    if r is None:
        return JSONResponse({"error": "not found"}, status_code=404)
    return {
        "id": r["id"], "ts": r["ts"], "updated": r["updated"], "name": r["name"],
        "mode": r["mode"], "source": r["source"], "targets": _loads(r["targets"], []),
        "spec": _loads(r["spec"], {}), "code": _loads(r["code"], {}),
        "versions": (_loads(r["versions"], None)
                     or {t: [c] for t, c in _loads(r["code"], {}).items() if c}),
        "model": r["model"], "complexity": r["complexity"],
        "credits": r["credits"], "version": r["version"],
    }


@history_router.post("/{bid}")
async def rename_or_update(bid: str, request: Request):
    """Rename a build, or store an edited version of one of its files."""
    uid = _identity(request)
    body = await request.json()
    row = get_conn().execute(
        "SELECT id FROM builds WHERE id = ? AND user_id = ?", (bid, uid)
    ).fetchone()
    if row is None:
        return JSONResponse({"error": "not found"}, status_code=404)

    if "name" in body:
        name = str(body["name"] or "").strip()[:120]
        if not name:
            return JSONResponse({"error": "name cannot be empty"}, status_code=400)
        with LOCK:
            conn = get_conn()
            conn.execute("UPDATE builds SET name = ?, updated = ? WHERE id = ?",
                         (name, time.time(), bid))
            conn.commit()

    if "target" in body and "code" in body:
        if not update_build_code(bid, uid, str(body["target"]), str(body["code"])):
            return JSONResponse({"error": "could not save the code"}, status_code=400)

    return get_build(bid, request)


@history_router.delete("/{bid}")
def delete_build(bid: str, request: Request):
    uid = _identity(request)
    with LOCK:
        conn = get_conn()
        conn.execute("DELETE FROM builds WHERE id = ? AND user_id = ?", (bid, uid))
        conn.commit()
    return {"ok": True}
