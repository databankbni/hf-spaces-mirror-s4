"""
ARS Nepal Admin Panel - Auth Middleware
JWT token validation, authentication middleware, and token blacklisting
"""

from functools import wraps
import threading
import time

from flask import request, jsonify
from flask_jwt_extended import (
    verify_jwt_in_request, get_jwt, get_jwt_identity
)

from models.user import User
from config.database import db_session
from utils.rate_limiter import check_rate_limit, auth_limiter, api_limiter, admin_limiter

# ── Token Blacklist ──────────────────────────────────────────────────────────
# In-memory blacklist (replace with Redis in production)
_blacklisted_tokens = {}  # {jti: expiry_timestamp}
_blacklist_lock = threading.Lock()


def _clean_blacklist():
    """Remove expired entries from blacklist"""
    now = time.time()
    with _blacklist_lock:
        expired = [jti for jti, exp in _blacklisted_tokens.items() if exp < now]
        for jti in expired:
            del _blacklisted_tokens[jti]


def blacklist_token(jti: str, expires_at: float) -> None:
    """Add a token to the blacklist"""
    with _blacklist_lock:
        _blacklisted_tokens[jti] = expires_at
    _clean_blacklist()


def is_token_blacklisted(jti: str) -> bool:
    """Check if a token is blacklisted"""
    _clean_blacklist()
    with _blacklist_lock:
        return jti in _blacklisted_tokens


def setup_auth_middleware(app):
    """Setup authentication middleware with rate limiting and token validation"""

    @app.before_request
    def check_auth_for_protected_routes():
        """Check authentication before protected routes, apply rate limits"""
        # Skip for auth routes, health check, and static files
        if (
            request.path == "/api/health"
            or request.path == "/"
            or request.path.startswith("/static/")
            or request.method == "OPTIONS"
        ):
            return None

        # Apply rate limiting based on route type
        if request.path.startswith("/api/auth"):
            if not check_rate_limit(auth_limiter):
                return jsonify({
                    "success": False,
                    "error": "Too many authentication attempts. Please try again later."
                }), 429

        elif request.path.startswith("/api/admin"):
            if not check_rate_limit(admin_limiter):
                return jsonify({
                    "success": False,
                    "error": "Rate limit exceeded"
                }), 429

        elif request.path.startswith("/api/upload"):
            from utils.rate_limiter import upload_limiter
            if not check_rate_limit(upload_limiter):
                return jsonify({
                    "success": False,
                    "error": "Upload rate limit exceeded. Please wait."
                }), 429

        else:
            if not check_rate_limit(api_limiter):
                return jsonify({
                    "success": False,
                    "error": "Rate limit exceeded"
                }), 429

        # Block banned users early (skip for non-API routes)
        if request.path.startswith("/api/") and not request.path.startswith("/api/auth"):
            try:
                verify_jwt_in_request(optional=True)
                claims = get_jwt()
                if claims:
                    jti = claims.get("jti")
                    if jti and is_token_blacklisted(jti):
                        return jsonify({
                            "success": False,
                            "error": "Token has been revoked. Please login again."
                        }), 401
            except Exception:
                pass

        return None


def register_token_blocklist_handler(jwt_manager):
    """Register the token blocklist checker on a JWTManager instance"""
    @jwt_manager.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        jti = jwt_payload.get("jti")
        return jti is not None and is_token_blacklisted(jti)

    return check_if_token_revoked


def jwt_required_with_role(*allowed_roles):
    """Decorator to require JWT and specific role"""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            try:
                # Verify JWT
                verify_jwt_in_request()

                # Get JWT claims
                claims = get_jwt()

                # Check role
                user_role = claims.get("role")

                if allowed_roles and user_role not in allowed_roles:
                    return jsonify(
                        {
                            "error": "Forbidden",
                            "message": f"Required role: {', '.join(allowed_roles)}",
                        }
                    ), 403

                return fn(*args, **kwargs)

            except Exception as e:
                return jsonify(
                    {"error": "Unauthorized", "message": "Valid token required"}
                ), 401

        return wrapper

    return decorator


def require_admin(fn):
    """Decorator to require admin role"""
    return jwt_required_with_role("admin", "super_admin")(fn)


def require_super_admin(fn):
    """Decorator to require super_admin role"""
    return jwt_required_with_role("super_admin")(fn)


class AuthMiddleware:
    """Authentication middleware class"""

    @staticmethod
    def validate_token(token):
        """Validate JWT token"""
        try:
            from flask_jwt_extended import decode_token

            return decode_token(token)
        except Exception:
            return None

    @staticmethod
    def get_current_user():
        """Get current authenticated user"""
        try:
            identity = get_jwt_identity()
            return db_session.query(User).get(int(identity))
        except Exception:
            return None

    @staticmethod
    def is_admin():
        """Check if current user is admin"""
        try:
            claims = get_jwt()
            return claims.get("role") in ["admin", "super_admin"]
        except Exception:
            return False

    @staticmethod
    def is_super_admin():
        """Check if current user is super admin"""
        try:
            claims = get_jwt()
            return claims.get("role") == "super_admin"
        except Exception:
            return False


# Export
__all__ = [
    "setup_auth_middleware",
    "jwt_required_with_role",
    "require_admin",
    "require_super_admin",
    "AuthMiddleware",
]
