"""
Real authentication for the TradeX trading-SaaS backend.

Stdlib-only auth — no external crypto deps. Passwords are hashed with
PBKDF2-HMAC-SHA256 (200k iterations, per-user 16-byte random salt); plaintext is
never stored. Sessions are opaque random tokens kept in the `sessions` table and
carried in an httponly `tx_session` cookie.

Wiring (done by the orchestrator):
    from auth import auth_router, current_identity
    app.include_router(auth_router)

`current_identity(request)` is THE single identity source for the whole app:
returns the logged-in user's id, or the string "guest" for anonymous requests.

Cookie: name `tx_session`, httponly, samesite=lax, path=/, 30-day max-age.
`secure=True` is sent by default; on localhost (no host / 127.0.0.1 / *.local)
it is omitted so the cookie still works over plain HTTP in dev.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import time

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse

from db import get_conn, LOCK

# --------------------------------------------------------------------------- #
# Config
# --------------------------------------------------------------------------- #
COOKIE_NAME = "tx_session"
SESSION_TTL = 30 * 24 * 60 * 60  # 30 days, in seconds
PBKDF2_ITERS = 200_000
STARTER_CREDITS = 25


def _migrate_profile_columns() -> None:
    """Add profile columns to an existing users table. SQLite has no
    ADD COLUMN IF NOT EXISTS, so each is attempted and its duplicate error
    ignored — this must never wipe or recreate a table holding real accounts."""
    with LOCK:
        conn = get_conn()
        for col, decl in (("first_name", "TEXT"), ("last_name", "TEXT"),
                          ("phone", "TEXT"), ("google_sub", "TEXT")):
            try:
                conn.execute(f"ALTER TABLE users ADD COLUMN {col} {decl}")
            except Exception:
                pass
        try:
            conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_phone_idx"
                         " ON users (phone) WHERE phone IS NOT NULL")
        except Exception:
            pass
        conn.commit()


_migrate_profile_columns()


def _norm_phone(raw: str) -> str:
    """Digits and a leading +, so the same number typed with spaces, dashes or
    brackets resolves to one account."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    keep = "".join(ch for ch in raw if ch.isdigit())
    return ("+" + keep) if raw.startswith("+") else keep


def _profile(row) -> dict:
    def g(key):
        try:
            return row[key] or ""
        except Exception:
            return ""
    return {"id": row["id"], "email": g("email"), "first_name": g("first_name"),
            "last_name": g("last_name"), "phone": g("phone")}


def _signup_policy() -> tuple[bool, int]:
    """Whether registration is open, and how many credits a new account starts
    with. Both are admin-controlled; falls back to the constants if the settings
    table is unavailable so signup never hard-fails on a fresh database."""
    try:
        from admin import site
        c = site()
        return bool(c.get("signup_enabled", True)), int(c.get("signup_credits", STARTER_CREDITS))
    except Exception:
        return True, STARTER_CREDITS

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# --------------------------------------------------------------------------- #
# Password hashing (stdlib only)
# --------------------------------------------------------------------------- #
def _hash_pw(password: str, salt: bytes) -> str:
    """PBKDF2-HMAC-SHA256 -> hex digest."""
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERS)
    return dk.hex()


def _verify_pw(password: str, salt_hex: str, expected_hash: str) -> bool:
    try:
        salt = bytes.fromhex(salt_hex)
    except (ValueError, TypeError):
        return False
    candidate = _hash_pw(password, salt)
    return hmac.compare_digest(candidate, expected_hash or "")


# --------------------------------------------------------------------------- #
# Cookie helpers
# --------------------------------------------------------------------------- #
def _is_localhost(request: Request) -> bool:
    host = (request.url.hostname or "").lower()
    return host in ("", "localhost", "127.0.0.1", "::1") or host.endswith(".local")


def _set_session_cookie(request: Request, response: Response, token: str) -> None:
    local = _is_localhost(request)
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL,
        httponly=True,
        # HF Spaces render inside a cross-site iframe; SameSite=None + Secure lets
        # the session cookie flow there. Lax on localhost (plain HTTP, no Secure).
        samesite="lax" if local else "none",
        path="/",
        secure=not local,
    )


def _token_from_request(request: Request):
    """Session token from the Authorization: Bearer header (works even where the
    iframe cookie doesn't) OR the session cookie."""
    authz = request.headers.get("authorization") or request.headers.get("Authorization")
    if authz and authz.lower().startswith("bearer "):
        return authz[7:].strip()
    return request.cookies.get(COOKIE_NAME)


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=COOKIE_NAME, path="/")


# --------------------------------------------------------------------------- #
# Identity — the single source of truth for the rest of the app
# --------------------------------------------------------------------------- #
def current_identity(request: Request) -> str:
    """Resolve the request's user_id from its bearer token or session cookie, else "guest".
    In LOCAL_MODE (the desktop app on the user's own machine) everything runs as a
    single "local" user — no login required."""
    if os.environ.get("LOCAL_MODE") == "1":
        return "local"
    token = _token_from_request(request)
    if not token:
        return "guest"
    row = get_conn().execute(
        "SELECT user_id, expires FROM sessions WHERE token = ?", (token,)
    ).fetchone()
    if row is None:
        return "guest"
    if row["expires"] is not None and row["expires"] < time.time():
        # Expired — clean it up opportunistically and treat as guest.
        with LOCK:
            conn = get_conn()
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
        return "guest"
    return row["user_id"]


def _user_by_id(user_id: str):
    return get_conn().execute(
        "SELECT id, email FROM users WHERE id = ?", (user_id,)
    ).fetchone()


def _create_session(user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    now = time.time()
    with LOCK:
        conn = get_conn()
        conn.execute(
            "INSERT INTO sessions (token, user_id, created, expires) VALUES (?, ?, ?, ?)",
            (token, user_id, now, now + SESSION_TTL),
        )
        conn.commit()
    return token


def _err(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": message})


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #
auth_router = APIRouter(prefix="/api/auth", tags=["auth"])


@auth_router.post("/signup")
async def signup(request: Request):
    try:
        body = await request.json()
    except Exception:
        return _err(400, "Invalid request body.")

    open_signups, starter = _signup_policy()
    if not open_signups:
        return _err(403, "Registration is currently closed.")

    email = (body.get("email") or "").strip().lower()
    phone = _norm_phone(body.get("phone") or "")
    first = (body.get("first_name") or "").strip()[:60]
    last = (body.get("last_name") or "").strip()[:60]
    password = body.get("password") or ""

    # Either contact method can be the account identifier, so a customer with no
    # email is not shut out.
    if not email and not phone:
        return _err(400, "Enter an email address or a phone number.")
    if email and not _EMAIL_RE.match(email):
        return _err(400, "Enter a valid email address.")
    if phone and len(phone.lstrip("+")) < 7:
        return _err(400, "Enter a valid phone number, with country code.")
    if not first:
        return _err(400, "Enter your first name.")
    if len(password) < 8:
        return _err(400, "Password must be at least 8 characters.")

    now = time.time()
    salt = secrets.token_bytes(16)
    pw_hash = _hash_pw(password, salt)
    user_id = secrets.token_hex(8)

    with LOCK:
        conn = get_conn()
        # Reject duplicate email.
        if email and conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            return _err(400, "An account with this email already exists.")
        if phone and conn.execute("SELECT 1 FROM users WHERE phone = ?", (phone,)).fetchone():
            return _err(400, "An account with this phone number already exists.")

        conn.execute(
            "INSERT INTO users (id, email, phone, first_name, last_name, pw_hash, pw_salt,"
            " created) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, email or None, phone or None, first, last, pw_hash, salt.hex(), now),
        )
        # Seed starter credits + a signup_bonus ledger row (credits module owns
        # ongoing logic; we just plant the initial grant so the balance exists).
        conn.execute(
            "INSERT INTO credits (user_id, balance) VALUES (?, ?)",
            (user_id, starter),
        )
        conn.execute(
            "INSERT INTO ledger (user_id, delta, reason, balance, ts) VALUES (?, ?, ?, ?, ?)",
            (user_id, starter, "signup_bonus", starter, now),
        )
        conn.commit()

    token = _create_session(user_id)
    resp = JSONResponse(content={"user": {"id": user_id, "email": email, "phone": phone,
                                          "first_name": first, "last_name": last},
                                 "token": token})
    _set_session_cookie(request, resp, token)
    return resp


@auth_router.post("/login")
async def login(request: Request):
    try:
        body = await request.json()
    except Exception:
        return _err(400, "Invalid request body.")

    ident = (body.get("identifier") or body.get("email") or "").strip()
    password = body.get("password") or ""

    conn = get_conn()
    row = None
    if "@" in ident:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (ident.lower(),)).fetchone()
    else:
        phone = _norm_phone(ident)
        if phone:
            row = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        if row is None:                       # tolerate an email typed without @
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?", (ident.lower(),)).fetchone()

    # Generic error — never leak whether the account exists or which field failed.
    if row is None or not row["pw_hash"] or not _verify_pw(password, row["pw_salt"], row["pw_hash"]):
        return _err(401, "Those details do not match an account.")

    token = _create_session(row["id"])
    resp = JSONResponse(content={"user": _profile(row), "token": token})
    _set_session_cookie(request, resp, token)
    return resp


@auth_router.post("/google")
async def google_login(request: Request):
    """Sign in with Google.

    The browser gets an ID token from Google Identity Services and posts it here;
    we verify it with Google rather than trusting the client, then match on the
    Google subject id or the verified email. Never trust a client-supplied email
    for account matching — that would let anyone claim any account."""
    import json as _json
    import urllib.parse
    import urllib.request

    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    if not client_id:
        return _err(503, "Google sign-in is not configured on this server.")
    try:
        body = await request.json()
    except Exception:
        return _err(400, "Invalid request body.")
    token = (body.get("credential") or body.get("id_token") or "").strip()
    if not token:
        return _err(400, "Missing Google credential.")

    try:
        url = ("https://oauth2.googleapis.com/tokeninfo?"
               + urllib.parse.urlencode({"id_token": token}))
        with urllib.request.urlopen(url, timeout=10) as r:
            info = _json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return _err(502, "Could not verify that Google sign-in. Please try again.")

    if info.get("aud") != client_id:
        return _err(401, "That Google sign-in was issued for a different application.")
    if str(info.get("email_verified")).lower() not in ("true", "1"):
        return _err(401, "Your Google email is not verified.")
    email = (info.get("email") or "").strip().lower()
    sub = info.get("sub") or ""
    if not email or not sub:
        return _err(401, "Google did not return an email address.")

    open_signups, starter = _signup_policy()
    now = time.time()
    with LOCK:
        conn = get_conn()
        row = conn.execute("SELECT * FROM users WHERE google_sub = ?", (sub,)).fetchone()
        if row is None:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            if row is not None:
                # Existing password account — link it rather than creating a second one.
                conn.execute("UPDATE users SET google_sub = ? WHERE id = ?", (sub, row["id"]))
                conn.commit()
        if row is None:
            if not open_signups:
                return _err(403, "Registration is currently closed.")
            user_id = secrets.token_hex(8)
            conn.execute(
                "INSERT INTO users (id, email, first_name, last_name, google_sub, created)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, email, (info.get("given_name") or "").strip()[:60],
                 (info.get("family_name") or "").strip()[:60], sub, now),
            )
            conn.execute("INSERT INTO credits (user_id, balance) VALUES (?, ?)",
                         (user_id, starter))
            conn.execute(
                "INSERT INTO ledger (user_id, delta, reason, balance, ts) VALUES (?,?,?,?,?)",
                (user_id, starter, "signup_bonus", starter, now))
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

    session_token = _create_session(row["id"])
    resp = JSONResponse(content={"user": _profile(row), "token": session_token})
    _set_session_cookie(request, resp, session_token)
    return resp


@auth_router.post("/profile")
async def update_profile(request: Request):
    """Let a signed-in user complete or correct their details."""
    uid = current_identity(request)
    if uid in ("guest", ""):
        return _err(401, "Not signed in.")
    body = await request.json()
    first = (body.get("first_name") or "").strip()[:60]
    last = (body.get("last_name") or "").strip()[:60]
    phone = _norm_phone(body.get("phone") or "")
    with LOCK:
        conn = get_conn()
        if phone:
            clash = conn.execute(
                "SELECT 1 FROM users WHERE phone = ? AND id != ?", (phone, uid)).fetchone()
            if clash:
                return _err(400, "That phone number is already on another account.")
        conn.execute(
            "UPDATE users SET first_name = ?, last_name = ?, phone = ? WHERE id = ?",
            (first, last, phone or None, uid))
        conn.commit()
    row = get_conn().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return {"ok": True, "user": _profile(row)}


@auth_router.post("/logout")
async def logout(request: Request):
    token = request.cookies.get(COOKIE_NAME)
    if token:
        with LOCK:
            conn = get_conn()
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
    resp = JSONResponse(content={"ok": True})
    _clear_session_cookie(resp)
    return resp


@auth_router.get("/me")
async def me(request: Request):
    uid = current_identity(request)
    if uid == "local":  # desktop app — always "signed in" as the local user
        return JSONResponse(content={"user": {"id": "local", "email": "local@desktop"}})
    if uid == "guest":
        return JSONResponse(content={"user": None})
    row = get_conn().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if row is None:
        return JSONResponse(content={"user": None})
    return JSONResponse(content={"user": _profile(row)})
