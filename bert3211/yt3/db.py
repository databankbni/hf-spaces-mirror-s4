"""
CockroachDB connection layer — API key validation & management.

Connection: psycopg2 (postgres-compatible) against the CockroachDB cluster.

CA certificate resolution order (first file that exists wins):
  1. /app/cockroach-ca.crt       — bundled in the Docker image (primary)
  2. /root/.postgresql/root.crt  — libpq default path
  3. System trust store          — fall back to sslmode=require (no cert verify)

All API key data lives exclusively in CockroachDB — there is no local array.
"""
import os
import logging
import threading
import time
import secrets

logger = logging.getLogger("db")

# ── CA certificate path resolution ───────────────────────────────────────────

_CERT_CANDIDATES = [
    "/app/cockroach-ca.crt",          # bundled in Docker image (primary)
    "/root/.postgresql/root.crt",     # libpq default
]

def _find_ca_cert() -> str | None:
    """Return the first cert path that exists on disk, or None."""
    for path in _CERT_CANDIDATES:
        if os.path.isfile(path):
            logger.warning("[db] Using CA cert: %s", path)
            return path
    logger.warning("[db] No CA cert found — will fall back to sslmode=require")
    return None


def _build_dsn() -> str:
    """Build the psycopg2 DSN, wiring in sslrootcert when available."""
    base_dsn = os.environ.get(
        "COCKROACH_DSN",
        "postgresql://musikin:3j76REp8RyLbm8iPyJw0Nw"
        "@musikin-28542.j77.aws-ap-southeast-3.cockroachlabs.cloud:26257"
        "/defaultdb",
    )

    # Strip any existing ssl* params so we can re-inject cleanly
    if "?" in base_dsn:
        base_dsn, _ = base_dsn.split("?", 1)

    cert = _find_ca_cert()
    if cert:
        return f"{base_dsn}?sslmode=verify-full&sslrootcert={cert}"
    else:
        return f"{base_dsn}?sslmode=require"


_COCKROACH_DSN = _build_dsn()

# Thread-local storage: one independent psycopg2 connection per OS thread.
_local      = threading.local()
_init_lock  = threading.Lock()
_table_initialized = False

# In-memory key cache — cuts DB round-trips on hot paths (30-second TTL).
_key_cache      : dict[str, float] = {}   # key → valid-until timestamp
_key_cache_lock = threading.Lock()
_KEY_CACHE_TTL  = 30  # seconds


# ── Low-level connection management ──────────────────────────────────────────

def _get_conn():
    """Return a live psycopg2 connection for the current thread.
    Reconnects automatically if the connection was dropped or closed.
    """
    import psycopg2

    conn = getattr(_local, "conn", None)
    if conn is not None and not conn.closed:
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.close()
            return conn
        except Exception:
            try:
                conn.close()
            except Exception:
                pass

    conn = psycopg2.connect(_COCKROACH_DSN, connect_timeout=10)
    conn.autocommit = True
    _local.conn = conn
    return conn


# ── Table initialisation ──────────────────────────────────────────────────────

def init_db() -> None:
    """Create the api_keys table and reconcile any missing columns.
    Safe to call multiple times — all operations are idempotent.
    """
    global _table_initialized
    with _init_lock:
        if _table_initialized:
            return
        try:
            conn = _get_conn()
            cur  = conn.cursor()

            # Create table with the minimal schema that matches the real DB.
            # "created" is INT (Unix epoch) — this is what the cluster already has.
            cur.execute("""
                CREATE TABLE IF NOT EXISTS api_keys (
                    key     TEXT PRIMARY KEY,
                    created INT  NOT NULL DEFAULT 0
                )
            """)

            # Reconcile: add any column that may be missing in the real table.
            # ADD COLUMN IF NOT EXISTS is idempotent on CockroachDB v21+.
            migrations = [
                "ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS label   TEXT    NOT NULL DEFAULT ''",
                "ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS active  BOOLEAN NOT NULL DEFAULT TRUE",
                "ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS calls   INT     NOT NULL DEFAULT 0",
                "ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS uploads INT     NOT NULL DEFAULT 0",
                "ALTER TABLE api_keys ALTER  COLUMN created SET DEFAULT 0",
            ]
            for sql in migrations:
                try:
                    cur.execute(sql)
                    logger.warning("[db] migration OK: %s", sql[:70])
                except Exception as m_exc:
                    logger.warning("[db] migration skipped (%s): %s", sql[:60], m_exc)

            cur.close()
            _table_initialized = True
            logger.warning("[db] api_keys table ready (DSN ssl=%s)",
                           "verify-full" if "verify-full" in _COCKROACH_DSN else "require")
        except Exception as exc:
            logger.error("[db] init_db failed: %s", exc)
            raise


# ── API key operations ────────────────────────────────────────────────────────

def validate_api_key(key: str) -> bool:
    """Return True if *key* exists and is active.

    Uses a 30-second in-memory cache to reduce DB round-trips on hot paths.
    Revoked keys are evicted immediately by deactivate_key().
    Fail-closed on DB errors (returns False).
    """
    if not key:
        return False

    # Also accept a key pre-seeded via the APIYT3 environment variable.
    env_key = os.environ.get("APIYT3", "").strip()
    if env_key and key == env_key:
        return True

    now = time.time()

    with _key_cache_lock:
        valid_until = _key_cache.get(key)
        if valid_until is not None:
            if now < valid_until:
                return True
            del _key_cache[key]

    try:
        conn = _get_conn()
        cur  = conn.cursor()
        # Try with active filter first; fall back to key-only if active column missing.
        try:
            cur.execute(
                "SELECT 1 FROM api_keys WHERE key = %s AND active = TRUE LIMIT 1",
                (key,),
            )
        except Exception:
            cur.execute(
                "SELECT 1 FROM api_keys WHERE key = %s LIMIT 1",
                (key,),
            )
        row = cur.fetchone()
        cur.close()
        if row:
            with _key_cache_lock:
                _key_cache[key] = now + _KEY_CACHE_TTL
            return True
        return False
    except Exception as exc:
        logger.error("[db] validate_api_key error: %s", exc)
        return False   # fail closed


def list_keys() -> list[dict]:
    """Return all API keys ordered by creation date (for the admin panel)."""
    try:
        conn = _get_conn()
        cur  = conn.cursor()
        # Fetch actual column names so we're resilient to schema differences.
        cur.execute("""
            SELECT key,
                   COALESCE(label,   '')    AS label,
                   COALESCE(active,  TRUE)  AS active,
                   COALESCE(calls,   0)     AS calls,
                   COALESCE(uploads, 0)     AS uploads,
                   created
            FROM api_keys
            ORDER BY created DESC
        """)
        rows = cur.fetchall()
        cur.close()
        return [
            {
                "key":        r[0],
                "label":      r[1],
                "active":     r[2],
                "calls":      r[3],
                "uploads":    r[4],
                "created_at": str(r[5]),
            }
            for r in rows
        ]
    except Exception as exc:
        logger.error("[db] list_keys error: %s", exc)
        return []


def count_active_keys() -> int:
    """Return the number of active API keys."""
    try:
        conn = _get_conn()
        cur  = conn.cursor()
        try:
            cur.execute("SELECT COUNT(*) FROM api_keys WHERE active = TRUE")
        except Exception:
            cur.execute("SELECT COUNT(*) FROM api_keys")
        row = cur.fetchone()
        cur.close()
        return row[0] if row else 0
    except Exception as exc:
        logger.error("[db] count_active_keys error: %s", exc)
        return 0


def create_key(label: str) -> str:
    """Generate a new tg-prefixed API key, persist it, return the key string.

    Raises RuntimeError on failure (caller sees the real DB error message).
    Retries up to 5 times on CockroachDB serialization failures (SQLSTATE 40001).
    """
    import psycopg2

    key = "tg-" + secrets.token_hex(20)
    last_exc: Exception | None = None

    for attempt in range(1, 6):
        try:
            # Ensure the table + columns exist before every write attempt.
            init_db()
            conn = _get_conn()
            cur  = conn.cursor()
            cur.execute(
                "INSERT INTO api_keys (key, label, created) VALUES (%s, %s, %s)",
                (key, label, int(time.time())),
            )
            cur.close()
            logger.warning("[db] created key %s… label=%r (attempt %d)", key[:12], label, attempt)
            return key
        except psycopg2.errors.SerializationFailure as exc:
            # CockroachDB SQLSTATE 40001 — retry with the same key
            last_exc = exc
            logger.warning("[db] create_key serialization failure attempt %d/5: %s", attempt, exc)
            time.sleep(0.05 * attempt)
            continue
        except Exception as exc:
            logger.error("[db] create_key error: %s", exc)
            raise RuntimeError(str(exc)) from exc

    raise RuntimeError(f"create_key: 5 serialization retries exhausted — {last_exc}")


def deactivate_key(key: str) -> bool:
    """Soft-delete (deactivate) an API key. Also evicts its cache entry."""
    try:
        conn = _get_conn()
        cur  = conn.cursor()
        cur.execute("UPDATE api_keys SET active = FALSE WHERE key = %s", (key,))
        cur.close()
        with _key_cache_lock:
            _key_cache.pop(key, None)
        logger.warning("[db] deactivated key %s…", key[:12])
        return True
    except Exception as exc:
        logger.error("[db] deactivate_key error: %s", exc)
        return False


def increment_calls(key: str, is_upload: bool = False) -> None:
    """Increment call counters. Errors are logged only (fire-and-forget)."""
    try:
        conn = _get_conn()
        cur  = conn.cursor()
        if is_upload:
            cur.execute(
                "UPDATE api_keys SET calls = calls + 1, uploads = uploads + 1 WHERE key = %s",
                (key,),
            )
        else:
            cur.execute(
                "UPDATE api_keys SET calls = calls + 1 WHERE key = %s",
                (key,),
            )
        cur.close()
    except Exception as exc:
        logger.warning("[db] increment_calls error: %s", exc)


def ensure_bootstrap_key(admin_pin: str) -> str | None:
    """If no keys exist, auto-create a deterministic bootstrap key from the PIN.
    Returns the key string on creation, or None if keys already exist.
    """
    try:
        if count_active_keys() > 0:
            return None
        import hashlib
        raw = hashlib.sha256(f"bootstrap:{admin_pin}".encode()).hexdigest()
        key = "tg-" + raw[:40]
        conn = _get_conn()
        cur  = conn.cursor()
        cur.execute(
            "INSERT INTO api_keys (key, label, created) VALUES (%s, %s, %s) "
            "ON CONFLICT (key) DO NOTHING",
            (key, "auto-bootstrap", int(time.time())),
        )
        cur.close()
        logger.warning("[db] bootstrap key created: %s…", key[:16])
        return key
    except Exception as exc:
        logger.error("[db] ensure_bootstrap_key error: %s", exc)
        return None


def db_health() -> dict:
    """Return a health dict for diagnostics — used by /api/admin/test-key."""
    try:
        conn = _get_conn()
        cur  = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM api_keys")
        total = cur.fetchone()[0]
        try:
            cur.execute("SELECT COUNT(*) FROM api_keys WHERE active = TRUE")
            active = cur.fetchone()[0]
        except Exception:
            active = total
        cur.close()
        return {
            "connected":   True,
            "ssl_mode":    "verify-full" if "verify-full" in _COCKROACH_DSN else "require",
            "total_keys":  total,
            "active_keys": active,
        }
    except Exception as exc:
        return {"connected": False, "error": str(exc)}
