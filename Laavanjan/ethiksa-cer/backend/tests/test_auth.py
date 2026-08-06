"""Tests for authentication: crypto primitives and HTTP endpoint integration."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.auth import (
    create_session,
    hash_password,
    normalize_email,
    token_hash,
    verify_password,
)
from app.core.database import Base, get_db
from app.main import app
from app.models.user import User

# ---------------------------------------------------------------------------
# Unit tests — crypto primitives (no database)
# ---------------------------------------------------------------------------


def test_password_hash_round_trip() -> None:
    encoded = hash_password("a-secure-password")
    assert encoded != "a-secure-password"
    assert verify_password("a-secure-password", encoded)
    assert not verify_password("not-the-password", encoded)


def test_password_hash_uses_random_salt() -> None:
    assert hash_password("a-secure-password") != hash_password("a-secure-password")


def test_short_password_rejected() -> None:
    try:
        hash_password("short")
    except ValueError:
        return
    raise AssertionError("short password was accepted")


def test_email_normalization_and_token_hash() -> None:
    assert normalize_email(" Admin@Example.COM ") == "admin@example.com"
    assert token_hash("secret") == token_hash("secret")
    assert token_hash("secret") != token_hash("other")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_admin(client: TestClient, email: str = "admin@test.com") -> tuple[str, dict]:
    """Seed an admin user directly via the DB override and return a bearer token."""
    # Reach into the overridden get_db to grab a session
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        user = User(
            name="Test Admin",
            email=normalize_email(email),
            password_hash=hash_password("adminpassword1"),
            role="admin",
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token, _ = create_session(db, user)
        db.commit()
        return token, {"id": str(user.id), "email": user.email, "role": user.role}
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass


def _make_user(client: TestClient, email: str = "user@test.com", role: str = "user") -> tuple[str, dict]:
    """Seed a regular user and return a bearer token."""
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        user = User(
            name="Test User",
            email=normalize_email(email),
            password_hash=hash_password("userpassword1"),
            role=role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        token, _ = create_session(db, user)
        db.commit()
        return token, {"id": str(user.id), "email": user.email, "role": user.role}
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass


# ---------------------------------------------------------------------------
# Login / logout / me
# ---------------------------------------------------------------------------


def test_login_valid_credentials(client: TestClient) -> None:
    _make_user(client)
    r = client.post("/api/v1/auth/login", json={"email": "user@test.com", "password": "userpassword1"})
    assert r.status_code == 200
    body = r.json()
    assert "access_token" in body
    assert body["user"]["email"] == "user@test.com"


def test_login_wrong_password(client: TestClient) -> None:
    _make_user(client)
    r = client.post("/api/v1/auth/login", json={"email": "user@test.com", "password": "wrongpassword"})
    assert r.status_code == 401


def test_login_unknown_email(client: TestClient) -> None:
    r = client.post("/api/v1/auth/login", json={"email": "nobody@test.com", "password": "password123"})
    assert r.status_code == 401


def test_me_returns_current_user(client: TestClient) -> None:
    token, info = _make_user(client)
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["email"] == info["email"]


def test_me_requires_auth(client: TestClient) -> None:
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401


def test_logout_revokes_session(client: TestClient) -> None:
    token, _ = _make_user(client)
    r = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 204
    r2 = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r2.status_code == 401


# ---------------------------------------------------------------------------
# require_admin guard
# ---------------------------------------------------------------------------


def test_admin_endpoint_requires_admin_role(client: TestClient) -> None:
    token, _ = _make_user(client)
    r = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


def test_admin_endpoint_allows_admin_role(client: TestClient) -> None:
    token, _ = _make_admin(client)
    r = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200


def test_admin_endpoint_requires_auth(client: TestClient) -> None:
    r = client.get("/api/v1/admin/users")
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# Admin — create user
# ---------------------------------------------------------------------------


def test_admin_create_user(client: TestClient) -> None:
    token, _ = _make_admin(client)
    r = client.post(
        "/api/v1/admin/users",
        json={"name": "New User", "email": "new@test.com", "password": "newpassword1", "role": "reviewer"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "new@test.com"
    assert body["role"] == "reviewer"


def test_admin_create_user_duplicate_email(client: TestClient) -> None:
    token, _ = _make_admin(client)
    payload = {"name": "U", "email": "dup@test.com", "password": "duppassword1", "role": "user"}
    client.post("/api/v1/admin/users", json=payload, headers={"Authorization": f"Bearer {token}"})
    r = client.post("/api/v1/admin/users", json=payload, headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 409


def test_admin_create_user_invalid_role(client: TestClient) -> None:
    token, _ = _make_admin(client)
    r = client.post(
        "/api/v1/admin/users",
        json={"name": "U", "email": "bad@test.com", "password": "badpassword1", "role": "superuser"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# Admin — update user
# ---------------------------------------------------------------------------


def test_admin_update_user_role(client: TestClient) -> None:
    admin_token, _ = _make_admin(client)
    _, user_info = _make_user(client)
    r = client.patch(
        f"/api/v1/admin/users/{user_info['id']}",
        json={"role": "reviewer"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert r.status_code == 200
    assert r.json()["role"] == "reviewer"


def test_admin_cannot_demote_own_role(client: TestClient) -> None:
    token, admin_info = _make_admin(client)
    r = client.patch(
        f"/api/v1/admin/users/{admin_info['id']}",
        json={"role": "user"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 400


def test_admin_cannot_disable_self(client: TestClient) -> None:
    token, admin_info = _make_admin(client)
    r = client.patch(
        f"/api/v1/admin/users/{admin_info['id']}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 400


def test_disable_user_revokes_sessions(client: TestClient) -> None:
    admin_token, _ = _make_admin(client)
    user_token, user_info = _make_user(client, email="victim@test.com")

    # User is active before
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {user_token}"}).status_code == 200

    # Admin disables them
    client.patch(
        f"/api/v1/admin/users/{user_info['id']}",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )

    # User's session is now invalid
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {user_token}"}).status_code == 401


# ---------------------------------------------------------------------------
# Register endpoint is admin-only
# ---------------------------------------------------------------------------


def test_register_requires_admin(client: TestClient) -> None:
    r = client.post(
        "/api/v1/auth/register",
        json={"name": "X", "email": "x@test.com", "password": "xpassword123"},
    )
    assert r.status_code == 401


def test_register_allowed_for_admin(client: TestClient) -> None:
    token, _ = _make_admin(client)
    r = client.post(
        "/api/v1/auth/register",
        json={"name": "Registered", "email": "reg@test.com", "password": "regpassword1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r.status_code == 201
    assert r.json()["email"] == "reg@test.com"
