"""
Admin Authentication - Reads from Supabase admins table
COMPLETELY SEPARATE from users table

USES PROPER JWT TOKENS (via flask_jwt_extended) instead of guessable fake tokens.
Admin JWTs include additional claims:
  - admin_role: "admin" | "super_admin"
  - admin_email: email
  - admin_id: the admin's Supabase ID

The require_admin_auth decorator verifies the JWT signature and checks:
  1. The token is a real signed JWT (cannot be forged)
  2. The JWT contains admin_role claim
  3. The admin exists in the admins table
  4. The admin is active and has the correct role
"""

import logging

import bcrypt
import datetime
from functools import wraps

from flask import request
from flask_jwt_extended import (
    verify_jwt_in_request,
    get_jwt,
    get_jwt_identity,
)
from config.database import supabase_service

logger = logging.getLogger(__name__)


def get_admin_by_email(email):
    """Get admin by email from Supabase admins table"""
    email = email.strip().lower()

    try:
        response = (
            supabase_service.table("admins")
            .select("*")
            .eq("email", email)
            .single()
            .execute()
        )
        if response.data:
            return response.data
    except Exception as e:
        logger.warning(f"Error getting admin: {e}")

    return None


def get_admin_by_id(admin_id):
    """Get admin by ID from Supabase admins table"""
    try:
        response = (
            supabase_service.table("admins")
            .select("*")
            .eq("id", admin_id)
            .single()
            .execute()
        )
        if response.data:
            return response.data
    except:
        pass
    return None


def get_real_ip():
    """Get REAL client IP address"""
    # Cloudflare
    cf_ip = request.headers.get("CF-Connecting-IP")
    if cf_ip:
        return cf_ip.strip()

    # X-Forwarded-For - take FIRST (real public IP)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        ips = [ip.strip() for ip in forwarded.split(",")]
        # Find first non-private IP
        for ip in ips:
            if not ip.startswith(
                ("10.", "192.168.", "172.16.", "127.", "localhost", "::1")
            ):
                return ip
        return ips[0] if ips else "0.0.0.0"

    # X-Real-IP (nginx)
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()

    # Direct connection
    return request.remote_addr or "127.0.0.1"


def verify_admin_password(admin, password):
    """Verify password using bcrypt only (no plain-text fallback for security)"""
    pw = admin.get("password", "")

    if not pw or not password:
        return False

    try:
        return bcrypt.checkpw(password.encode("utf-8"), pw.encode("utf-8"))
    except Exception:
        return False


def update_admin_last_login(admin_id):
    """Update last_login AND IP in admins table"""
    client_ip = get_real_ip()
    now = datetime.datetime.utcnow().isoformat()

    try:
        supabase_service.table("admins").update(
            {"last_login": now, "updated_at": now, "last_login_ip": client_ip}
        ).eq("id", admin_id).execute()
    except Exception as e:
        logger.warning(f"Updating last_login: {e}")

    return client_ip


def log_admin_action(admin_id, action, **kwargs):
    """Log EVERY admin action to admin_logs table"""
    client_ip = get_real_ip()
    user_agent = ""

    try:
        user_agent = request.headers.get("User-Agent", "")[:500] if request else ""
    except:
        pass

    try:
        supabase_service.table("admin_logs").insert(
            {
                "admin_id": admin_id,
                "action": action,
                "ip_address": client_ip,
                "user_agent": user_agent,
                "details": kwargs.get("details"),
                "target_type": kwargs.get("target_type"),
                "target_id": kwargs.get("target_id"),
            }
        ).execute()
    except Exception as e:
        logger.warning(f"Logging action: {e}")


# JWT claim keys for admin auth
ADMIN_ROLE_CLAIM = "admin_role"
ADMIN_EMAIL_CLAIM = "admin_email"
ADMIN_ID_CLAIM = "admin_id"


def require_admin_auth(f):
    """
    Decorator - requires a valid JWT token with admin claims.

    Uses flask_jwt_extended's verify_jwt_in_request() to verify the
    JWT signature, then checks the admin_role claim to confirm the
    token was issued to an admin user (not a regular app user).

    Also checks that the admin exists, is active, and has a valid role.
    """
    from flask import jsonify

    @wraps(f)
    def decorated(*args, **kwargs):
        try:
            # Verify the JWT signature & expiry
            verify_jwt_in_request()
            claims = get_jwt()
            identity = get_jwt_identity()
        except Exception as e:
            return jsonify({
                "success": False,
                "error": "Invalid or expired token",
                "message": "Please log in again"
            }), 401

        # Check that this is an admin JWT (has admin_role claim)
        admin_role = claims.get(ADMIN_ROLE_CLAIM)
        if not admin_role:
            return jsonify({
                "success": False,
                "error": "Not an admin token",
                "message": "Admin access required"
            }), 403

        # Validate admin role
        if admin_role not in ["admin", "super_admin"]:
            return jsonify({
                "success": False,
                "error": "Invalid admin role",
                "message": "Admin access required"
            }), 403

        # Fetch admin from database to check active status
        admin_id = claims.get(ADMIN_ID_CLAIM) or identity
        admin = get_admin_by_id(admin_id)

        if not admin:
            return jsonify({
                "success": False,
                "error": "Admin not found",
                "message": "Admin account does not exist"
            }), 401

        is_active = admin.get("is_active", True)
        if not is_active:
            return jsonify({
                "success": False,
                "error": "Account disabled",
                "message": "Admin account is disabled"
            }), 403

        # Attach admin info to request for downstream use
        request.admin = admin
        request.admin_id = admin_id
        request.admin_role = admin_role

        return f(*args, **kwargs)

    return decorated
