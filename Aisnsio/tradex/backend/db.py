"""
Shared SQLite data layer for the TradeX trading-SaaS backend.

This is the single source of truth for persistence. Every module that needs the
database imports from here:

    from db import get_conn, LOCK

`get_conn()` returns a process-wide singleton sqlite3.Connection
(check_same_thread=False so FastAPI's threadpool workers can share it). SQLite
serializes writes internally, but to keep multi-statement transactions atomic
across threads, ALWAYS wrap writes in the module-level RLock:

    with LOCK:
        conn = get_conn()
        conn.execute("INSERT ...", (...))
        conn.commit()

Ownership split:
    * db.py (this file) creates the schema for ALL tables and owns `users` /
      `sessions` (auth.py).
    * credits.py owns the `credits` / `ledger` / `subscriptions` tables.

-------------------------------------------------------------------------------
HUGGING FACE SPACE STORAGE IS EPHEMERAL.
The container filesystem resets on every rebuild/restart, so this SQLite file —
and every user, session, and credit balance in it — is WIPED whenever the Space
rebuilds. That is fine for an MVP/demo, but for production you MUST either attach
HF persistent storage (mount a persistent volume and point the DB path at it) or
move to a managed Postgres (Supabase/Neon) before this holds real accounts or
money.
-------------------------------------------------------------------------------
"""
from __future__ import annotations

import os
import pathlib
import sqlite3
import threading

# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
BACKEND_DIR = pathlib.Path(__file__).resolve().parent
# On HF, /data is the persistent-storage mount (survives restarts). Keep the
# accounts/credits/sessions DB there when it exists so a restart doesn't wipe
# every user's login and purchased credits; otherwise fall back to the app dir
# (fine for local/desktop). Override with TRADEX_DB_DIR if needed.
_DB_DIR = pathlib.Path(os.environ.get("TRADEX_DB_DIR") or (
    "/data" if pathlib.Path("/data").is_dir() else str(BACKEND_DIR / "engine_core" / "data")))
DB_PATH = _DB_DIR / "tradex.db"


def _migrate_from_ephemeral() -> None:
    """Carry an existing database onto persistent storage the first time it
    appears.

    Attaching HF persistent storage makes /data exist, so DB_PATH moves there —
    and every account, credit balance and build silently becomes unreachable
    because they are still sitting in the old app-dir file. This copies them
    across once, and only when the destination is genuinely empty, so it can
    never overwrite live data on a later boot."""
    if DB_PATH.exists():
        return
    legacy = BACKEND_DIR / "engine_core" / "data" / "tradex.db"
    if legacy == DB_PATH or not legacy.exists():
        return
    try:
        import shutil

        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(legacy, DB_PATH)
        # WAL companions belong to the old file; copying them alongside a fresh
        # destination corrupts it.
        for suffix in ("-wal", "-shm"):
            stale = pathlib.Path(str(DB_PATH) + suffix)
            if stale.exists():
                stale.unlink()
        print(f"[db] migrated {legacy} -> {DB_PATH}", flush=True)
    except Exception as exc:
        print(f"[db] migration skipped: {exc}", flush=True)


_migrate_from_ephemeral()

# Guard all writes with this lock (exposed as the public write lock). RLock so a
# caller already holding it can re-enter without deadlocking.
LOCK = threading.RLock()

# Internal connection singleton + a lock protecting its lazy creation.
_conn: sqlite3.Connection | None = None
_conn_lock = threading.Lock()


# --------------------------------------------------------------------------- #
# Schema
# --------------------------------------------------------------------------- #
_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id       TEXT PRIMARY KEY,
    email    TEXT UNIQUE,
    pw_hash  TEXT,
    pw_salt  TEXT,
    created  REAL
);

CREATE TABLE IF NOT EXISTS sessions (
    token    TEXT PRIMARY KEY,
    user_id  TEXT,
    created  REAL,
    expires  REAL
);

CREATE TABLE IF NOT EXISTS credits (
    user_id  TEXT PRIMARY KEY,
    balance  INTEGER
);

CREATE TABLE IF NOT EXISTS ledger (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  TEXT,
    delta    INTEGER,
    reason   TEXT,
    balance  INTEGER,
    ts       REAL
);

CREATE TABLE IF NOT EXISTS subscriptions (
    user_id  TEXT PRIMARY KEY,
    plan     TEXT,
    status   TEXT,
    updated  REAL
);
"""


def _init(conn: sqlite3.Connection) -> None:
    """Create schema if absent and apply pragmatic durability settings."""
    with LOCK:
        # WAL improves concurrency but needs shared-memory/mmap the container
        # overlay filesystem (HF Spaces) may not support — fall back silently.
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
        except Exception:
            pass
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.executescript(_SCHEMA)
        conn.commit()


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def get_conn() -> sqlite3.Connection:
    """Return the module-singleton SQLite connection, creating it on first use."""
    global _conn
    if _conn is not None:
        return _conn
    with _conn_lock:
        if _conn is None:
            DB_PATH.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            _init(conn)
            _conn = conn
    return _conn


# Create the DB file + schema at import time so a fresh process is ready to serve
# and downstream modules can assume every table exists.
get_conn()
