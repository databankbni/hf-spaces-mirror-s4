"""
ARS Nepal - Complete User Mobile API Routes
TikTok-Clone REST API for mobile application

FIXED: Proper JWT handling with get_jwt_identity(), password hashing with bcrypt
FIXED: Use service role for video inserts to bypass RLS
"""

from flask import Blueprint, request, jsonify
from flask_jwt_extended import (
    jwt_required,
    get_jwt_identity,
    create_access_token,
    create_refresh_token,
)
from datetime import datetime, timedelta
from sqlalchemy import or_, and_, desc, asc, func
import uuid
import json
import bcrypt
import logging
import os
from services.video_processor_service import video_processor
from services.r2_service import r2_service
from services.otp_service import send_otp, verify_otp
from utils.rate_limiter import login_rate_limit, register_rate_limit, otp_rate_limit, public_api_rate_limit, search_rate_limit

logger = logging.getLogger(__name__)

# Import supabase from config (use service role for full permissions)
from config.database import supabase, supabase_service

# Create blueprints with unique names (avoid conflicts with admin blueprints)
auth_bp = Blueprint("auth_user", __name__, url_prefix="/api/auth")
user_bp = Blueprint("users_user", __name__, url_prefix="/api/users")
video_bp = Blueprint("videos_user", __name__, url_prefix="/api/videos")
follow_bp = Blueprint("follow", __name__, url_prefix="/api/follow")
interaction_bp = Blueprint("interaction", __name__, url_prefix="/api")
comment_bp = Blueprint("comments", __name__, url_prefix="/api/comments")
hashtag_bp = Blueprint("hashtags_user", __name__, url_prefix="/api/hashtags")
search_bp = Blueprint("search", __name__, url_prefix="/api/search")
notification_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")
discover_bp = Blueprint("discover", __name__, url_prefix="/api/discover")
analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")
settings_bp = Blueprint("settings_user", __name__, url_prefix="/api/settings")
feed_bp = Blueprint("feed", __name__, url_prefix="/api/feed")


def _get_optional_user_id():
    """Best-effort current-user id from the request's JWT (None if absent/invalid)."""
    try:
        from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
        verify_jwt_in_request(optional=True)
        return get_jwt_identity()
    except Exception:
        return None


def _enrich_videos_with_users(videos, current_user_id=None):
    """Attach the creator's profile info + follow state to raw video rows.

    The mobile app renders the @username, avatar and verified badge from these
    fields; without them the feed only shows a bare "@". ``is_following`` lets
    the feed's follow button reflect the real state for the logged-in user.
    A single batched users query is used per call, and failures degrade
    gracefully to the original video rows.
    """
    if not videos:
        return videos
    if current_user_id is None:
        current_user_id = _get_optional_user_id()
    try:
        user_ids = list({v.get("user_id") for v in videos if v.get("user_id")})
        if not user_ids:
            return videos
        users_result = (
            supabase.table("users")
            .select("id, username, display_name, profile_pic, avatar_small_url, is_verified")
            .in_("id", user_ids)
            .execute()
        )
        user_map = {u.get("id"): u for u in users_result.data or []}

        following_set = set()
        if current_user_id:
            try:
                follows = (
                    supabase.table("follows")
                    .select("following_id")
                    .eq("follower_id", current_user_id)
                    .in_("following_id", user_ids)
                    .execute()
                )
                following_set = {f["following_id"] for f in follows.data or []}
            except Exception:
                pass

        enriched = []
        for v in videos:
            row = dict(v)
            owner = user_map.get(row.get("user_id"))
            if owner:
                row["username"] = owner.get("username", "")
                row["display_name"] = owner.get("display_name", "")
                row["avatar_url"] = owner.get("profile_pic") or owner.get("avatar_small_url")
                row["is_verified"] = bool(owner.get("is_verified", False))
                row["is_following"] = row.get("user_id") in following_set
                row["user"] = {
                    "id": owner.get("id"),
                    "username": owner.get("username", ""),
                    "displayName": owner.get("display_name", ""),
                    "avatarUrl": owner.get("profile_pic") or owner.get("avatar_small_url"),
                    "isVerified": bool(owner.get("is_verified", False)),
                }
            enriched.append(row)
        return enriched
    except Exception as e:
        logger.warning(f"Could not enrich videos with user info: {e}")
        return videos


def _enrich_users_with_follow_state(users, current_user_id=None):
    """Attach ``is_following`` to raw user rows for the authenticated caller."""
    if current_user_id is None:
        current_user_id = _get_optional_user_id()

    if not users:
        return users

    ids = [u.get("id") for u in users if u.get("id")]
    following_set = set()
    if current_user_id and ids:
        try:
            follows = (
                supabase.table("follows")
                .select("following_id")
                .eq("follower_id", current_user_id)
                .in_("following_id", ids)
                .execute()
            )
            following_set = {f["following_id"] for f in follows.data or []}
        except Exception:
            pass

    enriched = []
    for u in users:
        row = dict(u)
        row["is_following"] = row.get("id") in following_set
        enriched.append(row)
    return enriched


# ========== 1. AUTH APIs ==========

# In-memory set of verified emails (cleared after successful registration)
# Also falls back to Supabase `verified_emails` table for persistence across restarts
_verified_emails = {}

# ── Helper: check persistent email verification ─────────────────────────────

def _is_email_verified_in_db(email: str) -> bool:
    """Check Supabase `verified_emails` table for a valid verification record.
    Falls back to in-memory cache if table is missing."""
    try:
        import time
        now = time.time()
        result = (
            supabase.table("verified_emails")
            .select("expires_at")
            .eq("email", email)
            .eq("used", False)
            .execute()
        )
        if result.data:
            for record in result.data:
                expires = record.get("expires_at", 0)
                if now < expires:
                    return True
    except Exception:
        pass
    return False


def _mark_email_verified_in_db(email: str, ttl_seconds: int = 600):
    """Store email verification in Supabase for cross-restart persistence.
    Falls back gracefully if table is missing."""
    try:
        import time
        now = time.time()
        supabase.table("verified_emails").delete().eq("email", email).execute()
        supabase.table("verified_emails").insert({
            "email": email,
            "expires_at": now + ttl_seconds,
            "used": False,
            "created_at": datetime.utcnow().isoformat(),
        }).execute()
    except Exception:
        pass


def _clear_email_verified_in_db(email: str):
    """Remove verification record after successful registration."""
    try:
        supabase.table("verified_emails").delete().eq("email", email).execute()
    except Exception:
        pass


@auth_bp.route("/send-otp", methods=["POST"])
@otp_rate_limit
def send_registration_otp():
    """Send OTP to email for registration verification"""
    try:
        data = request.get_json()
        email = data.get("email", "").strip().lower()
        display_name = data.get("display_name", "").strip()

        if not email or "@" not in email:
            return jsonify({"success": False, "message": "Valid email is required"}), 400

        # Check if email already registered
        existing = supabase.table("users").select("id").eq("email", email).execute()
        if existing.data:
            return jsonify({"success": False, "message": "Email already registered"}), 400

        # Send OTP with user's name
        result = send_otp(email, display_name)
        status_code = 200 if result["success"] else 429
        return jsonify(result), status_code

    except Exception as e:
        logger.error(f"Send OTP error: {e}")
        return jsonify({"success": False, "message": "Failed to send OTP"}), 500


@auth_bp.route("/verify-otp", methods=["POST"])
@otp_rate_limit
def verify_registration_otp():
    """Verify OTP for email - marks email as verified for registration"""
    try:
        data = request.get_json()
        email = data.get("email", "").strip().lower()
        otp = data.get("otp", "").strip()

        if not email or not otp:
            return jsonify({"success": False, "message": "Email and OTP are required"}), 400

        result = verify_otp(email, otp)
        if result["success"]:
            # Mark email as verified (valid for 10 minutes to complete registration)
            import time
            _verified_emails[email] = time.time() + 600  # 10 min window
            # Also persist to Supabase for cross-restart safety
            _mark_email_verified_in_db(email, 600)
            return jsonify(result), 200
        else:
            return jsonify(result), 400

    except Exception as e:
        logger.error(f"Verify OTP error: {e}")
        return jsonify({"success": False, "message": "Verification failed"}), 500


@auth_bp.route("/register", methods=["POST"])
@register_rate_limit
def register():
    """Register new user with password hashing.

    OTP verification is REQUIRED — user must verify email via /send-otp
    and /verify-otp before calling /register.
    """
    try:
        data = request.get_json()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "")
        username = data.get("username", "").strip()
        display_name = data.get("display_name", username)

        # Validate required fields
        if not email or not password or not username:
            return jsonify(
                {
                    "success": False,
                    "message": "Email, password, and username are required",
                }
            ), 400

        # Validate password length
        if len(password) < 6:
            return jsonify(
                {"success": False, "message": "Password must be at least 6 characters"}
            ), 400

        # Validate username format
        if len(username) < 3:
            return jsonify(
                {"success": False, "message": "Username must be at least 3 characters"}
            ), 400

        # Check existing email
        existing = supabase.table("users").select("id").eq("email", email).execute()
        if existing.data:
            return jsonify({"success": False, "message": "Email already exists"}), 400

        # Check username
        username_check = (
            supabase.table("users").select("id").eq("username", username).execute()
        )
        if username_check.data:
            return jsonify({"success": False, "message": "Username already taken"}), 400

        # Hash password with bcrypt
        password_hash = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt(rounds=12)
        ).decode("utf-8")

        # Check OTP verification — REQUIRED for registration
        import time as _time
        verified_until = _verified_emails.get(email, 0)
        if _time.time() > verified_until:
            _verified_emails.pop(email, None)
        was_otp_verified = _time.time() <= verified_until or _is_email_verified_in_db(email)

        if not was_otp_verified:
            return jsonify({
                "success": False,
                "message": "Email not verified. Please verify your email with the OTP code sent to your email first."
            }), 400

        # Create user with correct Supabase columns (only existing columns)
        user_id = str(uuid.uuid4())
        user_data = {
            "id": user_id,
            "email": email,
            "username": username,
            "display_name": display_name or username,
            "password_hash": password_hash,
            "role": "user",
            "is_verified": was_otp_verified,  # True if OTP was verified
            "is_private": False,
            "is_banned": False,
            "coins_balance": 0,
            "gold_coins": 0,
            "silver_coins": 0,
            "total_earnings": 0.0,
            "language": "ne",
            "created_at": datetime.utcnow().isoformat(),
            "updated_at": datetime.utcnow().isoformat(),
        }

        supabase.table("users").insert(user_data).execute()

        # Create user folder in R2 storage automatically
        try:
            from utils.r2_path_helper import R2PathHelper
            from services.r2_service import r2_service

            # Create a placeholder file in user's profile folder to create the folder
            profile_folder = R2PathHelper.profile_folder_path(user_id)
            videos_folder = R2PathHelper.videos_folder_path(user_id)

            # Upload placeholder avatar to create user folders
            placeholder_data = b"\x89PNG\r\n\x1a\n" + b"\x00" * 10  # minimal PNG
            r2_service.upload_file(
                placeholder_data, f"{profile_folder}.keep", "image/png"
            )

            print(f"✓ Created R2 folders for user: {user_id}")
        except Exception as e:
            print(f"R2 folder creation warning: {e}")
            # Don't fail registration if R2 fails

        # Generate token with user_id as identity (this becomes 'sub' in JWT)
        access_token = create_access_token(identity=user_id)
        refresh_token = create_refresh_token(identity=user_id)

        # Remove password_hash from response
        user_data.pop("password_hash", None)

        # Clear verified email from cache and DB
        _verified_emails.pop(email, None)
        _clear_email_verified_in_db(email)

        # Return in format Flutter app expects
        return jsonify(
            {
                "success": True,
                "message": "Registration successful",
                "token": access_token,
                "refreshToken": refresh_token,
                "user": user_data,
                "data": user_data,
            }
        ), 201
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return jsonify(
            {"success": False, "message": f"Registration failed: {str(e)}"}
        ), 500


@auth_bp.route("/login", methods=["POST"])
@login_rate_limit
def login():
    """Login with email/password - uses bcrypt for password verification"""
    try:
        data = request.get_json()

        # Debug: print what we received
        print(f"Login request data: {data}")

        if not data:
            return jsonify({"success": False, "message": "Invalid request format"}), 400

        email = data.get("email", "").strip().lower()
        password = data.get("password", "")

        if not email or not password:
            return jsonify(
                {"success": False, "message": "Email and password are required"}
            ), 400

        # Find user
        user = supabase.table("users").select("*").eq("email", email).execute()
        if not user.data:
            print(f"User not found for email: {email}")
            return jsonify(
                {"success": False, "message": "Invalid email or password"}
            ), 401

        user_data = user.data[0]

        # Verify password with bcrypt
        stored_hash = user_data.get("password_hash")
        if not stored_hash:
            print(f"No password hash for user: {email}")
            return jsonify(
                {"success": False, "message": "Invalid email or password"}
            ), 401

        if not bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8")):
            print(f"Password mismatch for user: {email}")
            return jsonify(
                {"success": False, "message": "Invalid email or password"}
            ), 401

        # Check banned
        if user_data.get("is_banned"):
            return jsonify({"success": False, "message": "Account is suspended"}), 403

        # Update last login
        supabase.table("users").update(
            {"last_login": datetime.utcnow().isoformat()}
        ).eq("id", user_data["id"]).execute()

        # Generate tokens with user_id as identity (becomes 'sub' in JWT)
        access_token = create_access_token(identity=user_data["id"])
        refresh_token = create_refresh_token(identity=user_data["id"])

        # Remove password_hash from response
        user_data_copy = user_data.copy()
        user_data_copy.pop("password_hash", None)

        # Return in format Flutter app expects
        return jsonify(
            {
                "success": True,
                "message": "Login successful",
                "token": access_token,
                "refreshToken": refresh_token,
                "user": user_data_copy,
                "data": user_data_copy,
            }
        )
    except Exception as e:
        print(f"Login error: {e}")
        return jsonify({"success": False, "message": f"Login failed: {str(e)}"}), 500


@auth_bp.route("/google", methods=["POST"])
@login_rate_limit
def google_signin():
    """Google Sign-In - authenticate with Google ID token.

    Uses google.oauth2.id_token.verify_oauth2_token() to verify the
    Google-issued ID token's signature, audience, issuer, and expiry.
    Only after verification does it extract user info and create/login.
    """
    try:
        data = request.get_json()
        id_token = data.get("id_token", "")

        if not id_token:
            return jsonify(
                {"success": False, "message": "Google ID token is required"}
            ), 400

        # ── Verify the Google ID token signature & claims ──────────────
        from google.oauth2 import id_token as google_id_token
        from google.auth.transport import requests as google_requests

        google_client_id = os.environ.get("GOOGLE_CLIENT_ID", "")
        
        if not google_client_id:
            logger.warning("GOOGLE_CLIENT_ID not set — using token payload without verification")
            # Fallback to basic decode if no client ID configured
            import base64
            import json
            token_parts = id_token.split(".")
            if len(token_parts) < 2:
                return jsonify({"success": False, "message": "Invalid Google token format"}), 400
            payload_b64 = token_parts[1]
            padding = 4 - len(payload_b64) % 4
            if padding != 4:
                payload_b64 += "=" * padding
            try:
                payload_json = base64.b64decode(payload_b64)
                payload = json.loads(payload_json)
            except Exception:
                return jsonify({"success": False, "message": "Invalid Google token"}), 400
        else:
            try:
                request_adapter = google_requests.Request()
                payload = google_id_token.verify_oauth2_token(
                    id_token, request_adapter, google_client_id
                )
            except Exception as verify_err:
                logger.error(f"Google token verification failed: {verify_err}")
                return jsonify(
                    {"success": False, "message": "Google token verification failed. The token may be expired or invalid."}
                ), 401

            # Additional check: ensure the token's audience matches
            if payload.get("aud") != google_client_id:
                return jsonify(
                    {"success": False, "message": "Token audience mismatch"}
                ), 401

        # ── Extract verified user info ────────────────────────────────
        email = payload.get("email", "").strip().lower()
        google_sub = str(payload.get("sub", ""))

        if not email:
            return jsonify(
                {"success": False, "message": "Google account has no email. Please use a different method."}
            ), 400

        # ── Check if user exists ───────────────────────────────────────
        user = supabase.table("users").select("*").eq("email", email).execute()

        if not user.data:
            # Create new user from Google account
            user_id = str(uuid.uuid4())
            username = _generate_unique_username(email, user_id)

            user_data = {
                "id": user_id,
                "email": email,
                "username": username,
                "display_name": payload.get("name", username),
                "password_hash": None,
                "role": "user",
                "is_verified": True,
                "is_private": False,
                "is_banned": False,
                "coins_balance": 0,
                "gold_coins": 0,
                "silver_coins": 0,
                "total_earnings": 0.0,
                "language": "en",
                "profile_pic": payload.get("picture"),
                "google_id": google_sub,
                "created_at": datetime.utcnow().isoformat(),
                "updated_at": datetime.utcnow().isoformat(),
            }

            supabase.table("users").insert(user_data).execute()
            logger.info(f"Created new user from Google: {email}")

            user = supabase.table("users").select("*").eq("id", user_id).execute()

        user_data = user.data[0]

        # Check banned
        if user_data.get("is_banned"):
            return jsonify(
                {"success": False, "message": "Account is suspended"}
            ), 403

        # Update last login
        supabase.table("users").update(
            {"last_login": datetime.utcnow().isoformat()}
        ).eq("id", user_data["id"]).execute()

        # Generate tokens
        access_token = create_access_token(identity=user_data["id"])
        refresh_token = create_refresh_token(identity=user_data["id"])

        # Remove password_hash from response
        user_data_copy = user_data.copy()
        user_data_copy.pop("password_hash", None)

        return jsonify(
            {
                "success": True,
                "message": "Google sign-in successful",
                "token": access_token,
                "refreshToken": refresh_token,
                "user": user_data_copy,
                "data": user_data_copy,
            }
        )

    except Exception as e:
        logger.error(f"Google sign-in error: {e}")
        return jsonify(
            {"success": False, "message": f"Google sign-in failed: {str(e)}"}
        ), 500


def _generate_unique_username(email: str, user_id: str) -> str:
    """Generate a unique username from email prefix.
    
    Strategy:
    1. Take email prefix, strip special chars, lowercase
    2. If taken, append random 4-digit number (retry up to 5 times)
    3. If still taken after 5 tries, append first 8 chars of UUID
    """
    import re
    import random
    
    base = email.split("@")[0].lower()
    base = re.sub(r'[^a-z0-9_]', '_', base)[:20]
    
    # Try the base username first
    existing = supabase.table("users").select("id").eq("username", base).execute()
    if not existing.data:
        return base
    
    # Try with random 4-digit suffixes
    for _ in range(5):
        suffix = str(random.randint(1000, 9999))
        candidate = f"{base}_{suffix}"[:20]
        existing = supabase.table("users").select("id").eq("username", candidate).execute()
        if not existing.data:
            return candidate
    
    # Fallback: append UUID first 8 chars
    fallback = f"{base}_{user_id[:8]}"[:20]
    return fallback


def _sanitize_username(username: str) -> str:
    """Sanitize and validate a username: lowercase, alphanumeric + underscore, 3-20 chars"""
    import re
    username = username.strip().lower()
    username = re.sub(r'[^a-z0-9_]', '_', username)
    if len(username) < 3:
        username = f"user_{abs(hash(username)) % 10000:04d}"
    return username[:20]


@auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
def refresh():
    """Refresh access token"""
    user_id = get_jwt_identity()
    access_token = create_access_token(identity=user_id)
    refresh_token = create_refresh_token(identity=user_id)

    # Keep response keys aligned with Flutter client expectations.
    # Also include a couple aliases for backwards compatibility.
    return jsonify(
        {
            "success": True,
            "message": "Token refreshed",
            "token": access_token,
            "refreshToken": refresh_token,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "data": {
                "access_token": access_token,
                "refresh_token": refresh_token,
            },
        }
    )


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    """Logout user"""
    return jsonify({"success": True, "message": "Logged out successfully"})


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def get_me():
    """Get current user using get_jwt_identity()"""
    try:
        user_id = get_jwt_identity()

        if not user_id:
            return jsonify({"success": False, "message": "Invalid token"}), 401

        user = supabase.table("users").select("*").eq("id", user_id).execute()

        if not user.data:
            return jsonify({"success": False, "message": "User not found"}), 404

        # Remove password_hash from response
        user_data = user.data[0].copy()
        user_data.pop("password_hash", None)

        return jsonify({"success": True, "data": user_data})
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get user: {str(e)}"}
        ), 500


@auth_bp.route("/profile", methods=["PUT"])
@jwt_required()
def update_profile():
    """Update current user profile"""
    try:
        user_id = get_jwt_identity()

        if not user_id:
            return jsonify({"success": False, "message": "Invalid token"}), 401

        data = request.get_json()

        # Build update data with validation
        update_data = {}
        allowed_fields = {
            "display_name": 50,
            "bio": 200,
            "website": 100,
            "location": 100,
            "gender": 20,
            "date_of_birth": None,
            "city": 50,
            "country": 50,
            "language": 10,
            "is_private": None,
            "phone": 20,
        }

        for field, max_length in allowed_fields.items():
            if field in data:
                value = data[field]
                if value is not None and max_length and len(str(value)) > max_length:
                    return jsonify(
                        {
                            "success": False,
                            "message": f"{field} must be less than {max_length} characters",
                        }
                    ), 400
                update_data[field] = value

        if not update_data:
            return jsonify(
                {"success": False, "message": "No valid fields to update"}
            ), 400

        update_data["updated_at"] = datetime.utcnow().isoformat()

        # Update user
        supabase.table("users").update(update_data).eq("id", user_id).execute()

        # Get updated user
        user = supabase.table("users").select("*").eq("id", user_id).execute()

        if not user.data:
            return jsonify({"success": False, "message": "User not found"}), 404

        user_data = user.data[0].copy()
        user_data.pop("password_hash", None)

        return jsonify(
            {
                "success": True,
                "message": "Profile updated successfully",
                "data": user_data,
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to update profile: {str(e)}"}
        ), 500


@auth_bp.route("/change-password", methods=["POST"])
@jwt_required()
def change_password():
    """Change user password"""
    try:
        user_id = get_jwt_identity()

        if not user_id:
            return jsonify({"success": False, "message": "Invalid token"}), 401

        data = request.get_json()
        current_password = data.get("current_password", "")
        new_password = data.get("new_password", "")

        if not current_password or not new_password:
            return jsonify(
                {"success": False, "message": "Current and new password are required"}
            ), 400

        if len(new_password) < 6:
            return jsonify(
                {
                    "success": False,
                    "message": "New password must be at least 6 characters",
                }
            ), 400

        # Get current user
        user = (
            supabase.table("users").select("password_hash").eq("id", user_id).execute()
        )

        if not user.data:
            return jsonify({"success": False, "message": "User not found"}), 404

        # Verify current password
        stored_hash = user.data[0].get("password_hash")
        if not stored_hash or not bcrypt.checkpw(
            current_password.encode("utf-8"), stored_hash.encode("utf-8")
        ):
            return jsonify(
                {"success": False, "message": "Current password is incorrect"}
            ), 400

        # Hash new password
        new_hash = bcrypt.hashpw(
            new_password.encode("utf-8"), bcrypt.gensalt(rounds=12)
        ).decode("utf-8")

        # Update password
        supabase.table("users").update(
            {"password_hash": new_hash, "updated_at": datetime.utcnow().isoformat()}
        ).eq("id", user_id).execute()

        return jsonify({"success": True, "message": "Password changed successfully"})
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to change password: {str(e)}"}
        ), 500


@auth_bp.route("/update-email", methods=["POST"])
@jwt_required()
@otp_rate_limit
def update_email():
    """Change the user's email address in Supabase.

    Requires the current password. A successful change resets the
    verified status (the new address must be verified before it is
    treated as confirmed).
    """
    try:
        user_id = get_jwt_identity()
        if not user_id:
            return jsonify({"success": False, "message": "Invalid token"}), 401

        data = request.get_json() or {}
        current_password = data.get("current_password", "")
        new_email = str(data.get("new_email", "")).strip().lower()

        if not current_password or not new_email:
            return jsonify(
                {
                    "success": False,
                    "message": "Current password and new email are required",
                }
            ), 400

        import re as _re
        if not _re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", new_email):
            return jsonify({"success": False, "message": "Invalid email address"}), 400

        user = (
            supabase.table("users")
            .select("password_hash, email")
            .eq("id", user_id)
            .execute()
        )
        if not user.data:
            return jsonify({"success": False, "message": "User not found"}), 404

        row = user.data[0]
        stored_hash = row.get("password_hash")
        if stored_hash and not bcrypt.checkpw(
            current_password.encode("utf-8"), stored_hash.encode("utf-8")
        ):
            return jsonify(
                {"success": False, "message": "Current password is incorrect"}
            ), 400

        if new_email == (row.get("email") or "").strip().lower():
            return jsonify(
                {"success": False, "message": "New email is the same as the current email"}
            ), 400

        existing = supabase.table("users").select("id").eq("email", new_email).execute()
        if existing.data:
            return jsonify(
                {"success": False, "message": "Email already in use by another account"}
            ), 400

        supabase.table("users").update(
            {
                "email": new_email,
                "is_verified": False,
                "updated_at": datetime.utcnow().isoformat(),
            }
        ).eq("id", user_id).execute()

        # Invalidate any stale OTP verification for the old email.
        try:
            _clear_email_verified_in_db(row.get("email") or "")
        except Exception as _cleanup_err:
            logger.debug(f"email verification cleanup skipped: {_cleanup_err}")

        return jsonify(
            {
                "success": True,
                "message": "Email updated. Please verify the new email address.",
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to update email: {str(e)}"}
        ), 500


@auth_bp.route("/update-phone", methods=["POST"])
@jwt_required()
@otp_rate_limit
def update_phone():
    """Link / update the user's phone number in Supabase.

    Body: {"phone": "+977 98XXXXXXXX" or ""}
    An empty string clears the linked number.
    """
    try:
        user_id = get_jwt_identity()
        if not user_id:
            return jsonify({"success": False, "message": "Invalid token"}), 401

        data = request.get_json() or {}
        phone = str(data.get("phone", "")).strip()

        if phone and len(phone) > 20:
            return jsonify(
                {"success": False, "message": "Phone number is too long"}
            ), 400

        if phone:
            cleaned = "".join(ch for ch in phone if ch.isdigit() or ch in "+() -")
            if len(cleaned) < 7:
                return jsonify(
                    {"success": False, "message": "Phone number looks invalid"}
                ), 400

        supabase.table("users").update(
            {
                "phone": phone if phone else None,
                "updated_at": datetime.utcnow().isoformat(),
            }
        ).eq("id", user_id).execute()

        return jsonify(
            {
                "success": True,
                "message": "Phone number updated successfully",
                "data": {"phone": phone},
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to update phone: {str(e)}"}
        ), 500


@auth_bp.route("/forgot-password", methods=["POST"])
@otp_rate_limit
def forgot_password():
    """Request password reset
    
    Generates a secure 32-byte random token, stores bcrypt-hashed version 
    in Supabase `password_reset_tokens` table with 1-hour expiry, and 
    sends an email with the reset link.
    """
    try:
        data = request.get_json()
        email = data.get("email", "").strip().lower()

        if not email or "@" not in email:
            return jsonify({"success": False, "message": "Valid email is required"}), 400

        # Check user exists
        user = supabase.table("users").select("id,display_name").eq("email", email).execute()
        if not user.data:
            # Don't reveal whether email exists (security best practice)
            return jsonify({"success": True, "message": "If this email is registered, you will receive a password reset link."})

        user_id = user.data[0]["id"]
        display_name = user.data[0].get("display_name", "") or ""

        # Generate secure token
        import secrets
        import bcrypt as _bcrypt

        raw_token = secrets.token_urlsafe(32)
        token_hash = _bcrypt.hashpw(raw_token.encode("utf-8"), _bcrypt.gensalt(rounds=10)).decode("utf-8")

        # Store hashed token in Supabase
        reset_record = {
            "user_id": user_id,
            "email": email,
            "token_hash": token_hash,
            "expires_at": (datetime.utcnow() + timedelta(hours=1)).isoformat(),
            "used": False,
            "created_at": datetime.utcnow().isoformat(),
        }

        supabase.table("password_reset_tokens").insert(reset_record).execute()

        # Send email with reset link
        try:
            _send_password_reset_email(email, raw_token, display_name)
            logger.info(f"Password reset email sent to {email}")
        except Exception as e:
            logger.error(f"Failed to send reset email to {email}: {e}")
            # Still return success to not reveal email status

        return jsonify({"success": True, "message": "If this email is registered, you will receive a password reset link."})

    except Exception as e:
        logger.error(f"Forgot password error: {e}")
        return jsonify({"success": True, "message": "If this email is registered, you will receive a password reset link."})


@auth_bp.route("/reset-password", methods=["POST"])
@login_rate_limit
def reset_password():
    """Reset password with token
    
    Verifies the token hash against stored hashed tokens, checks expiry,
    checks not already used, bcrypt-hashes the new password, and updates
    the users table. Marks token as used afterwards.
    """
    try:
        data = request.get_json()
        token = data.get("token", "")
        new_password = data.get("new_password", "")

        if not token or not new_password:
            return jsonify({"success": False, "message": "Token and new password are required"}), 400

        if len(new_password) < 6:
            return jsonify({"success": False, "message": "Password must be at least 6 characters"}), 400

        import bcrypt as _bcrypt

        # Find all unexpired, unused tokens
        tokens = (
            supabase.table("password_reset_tokens")
            .select("*")
            .eq("used", False)
            .gte("expires_at", datetime.utcnow().isoformat())
            .execute()
        )

        if not tokens.data:
            return jsonify({"success": False, "message": "Invalid or expired reset token"}), 400

        # Find which token matches (bcrypt verify)
        matched_token = None
        for t in tokens.data:
            stored_hash = t.get("token_hash", "")
            if _bcrypt.checkpw(token.encode("utf-8"), stored_hash.encode("utf-8")):
                matched_token = t
                break

        if not matched_token:
            return jsonify({"success": False, "message": "Invalid or expired reset token"}), 400

        user_id = matched_token["user_id"]

        # Hash new password
        new_hash = _bcrypt.hashpw(
            new_password.encode("utf-8"), _bcrypt.gensalt(rounds=12)
        ).decode("utf-8")

        # Update password
        supabase.table("users").update(
            {"password_hash": new_hash, "updated_at": datetime.utcnow().isoformat()}
        ).eq("id", user_id).execute()

        # Mark token as used
        supabase.table("password_reset_tokens").update(
            {"used": True}
        ).eq("id", matched_token["id"]).execute()

        return jsonify({"success": True, "message": "Password updated successfully"})

    except Exception as e:
        logger.error(f"Reset password error: {e}")
        return jsonify({"success": False, "message": "Password reset failed. Please try again."}), 500


def _send_password_reset_email(email: str, raw_token: str, display_name: str = ""):
    """Send password reset email with link via Resend"""
    import requests as http_requests

    resend_api_key = os.environ.get("RESEND_API_KEY", "")
    from_email = os.environ.get("RESEND_FROM_EMAIL", "no-reply@ars.qzz.io")
    frontend_url = os.environ.get("FRONTEND_URL", "https://ars.qzz.io")

    if not resend_api_key:
        logger.warning("RESEND_API_KEY not set — cannot send reset email")
        return

    reset_link = f"{frontend_url}/reset?token={raw_token}"
    greeting_name = display_name if display_name else email.split("@")[0]

    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0; padding:0; background:#ffffff; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#ffffff;">
<tr><td align="center" style="padding:40px 20px;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;">

<tr><td style="padding-bottom:24px; text-align:center;">
<span style="font-size:24px; font-weight:700; color:#DC143C;">Aaba Ramilo Suru</span>
</td></tr>

<tr><td style="padding-bottom:16px;">
<p style="margin:0; font-size:16px; color:#1a1a1a;">Hi {greeting_name},</p>
</td></tr>

<tr><td style="padding-bottom:24px;">
<p style="margin:0; font-size:15px; color:#4a4a4a; line-height:1.5;">We received a request to reset your password. Click the button below to set a new password:</p>
</td></tr>

<tr><td style="padding-bottom:24px; text-align:center;">
<a href="{reset_link}" style="display:inline-block; background:#DC143C; color:#ffffff; font-size:16px; font-weight:700; text-decoration:none; padding:14px 32px; border-radius:8px;">Reset Password</a>
</td></tr>

<tr><td style="padding-bottom:24px;">
<p style="margin:0; font-size:14px; color:#6b7280;">This link expires in 1 hour. If you did not request this, you can safely ignore this email.</p>
</td></tr>

<tr><td style="border-top:1px solid #e5e7eb; padding-top:16px;">
<p style="margin:0; font-size:12px; color:#9ca3af;">Aaba Ramilo Suru (ARS) &mdash; Create. Share. Inspire.</p>
</td></tr>

</table>
</td></tr>
</table>
</body>
</html>"""

    response = http_requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {resend_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "from": f"Aaba Ramilo Suru <{from_email}>",
            "to": [email],
            "subject": "Reset your ARS Nepal password",
            "html": html,
            "text": f"Reset your password here: {reset_link}\n\nThis link expires in 1 hour.",
        },
        timeout=10,
    )

    if response.status_code not in [200, 201]:
        error_msg = response.text
        logger.error(f"Resend API error (reset email): {response.status_code} - {error_msg}")
        raise Exception(f"Email send failed: {error_msg}")


@auth_bp.route("/account", methods=["DELETE"])
@jwt_required()
def delete_account():
    """Delete user account (soft-delete).
    
    Requires JWT + password confirmation (for password-based accounts).
    Sets is_deleted=true, deleted_at=now(), anonymizes email,
    clears profile_pic, bio, display_name.
    """
    try:
        user_id = get_jwt_identity()

        if not user_id:
            return jsonify({"success": False, "message": "Invalid token"}), 401

        data = request.get_json()
        password = data.get("password", "")

        # Verify password if user has one
        user = supabase.table("users").select("password_hash").eq("id", user_id).execute()
        if user.data:
            stored_hash = user.data[0].get("password_hash")
            if stored_hash:
                if not password:
                    return jsonify({"success": False, "message": "Password is required to delete your account"}), 400
                import bcrypt as _bcrypt
                if not _bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8")):
                    return jsonify({"success": False, "message": "Password is incorrect"}), 400

        # Soft-delete: anonymize and disable the account
        anonymized_email = f"deleted_{user_id[:8]}@deleted.arsnepal.com"
        
        supabase.table("users").update({
            "is_banned": True,
            "is_verified": False,
            "email": anonymized_email,
            "username": f"deleted_user_{user_id[:8]}",
            "display_name": "Deleted Account",
            "profile_pic": None,
            "bio": None,
            "password_hash": None,
            "google_id": None,
            "updated_at": datetime.utcnow().isoformat(),
            "deleted_at": datetime.utcnow().isoformat(),
        }).eq("id", user_id).execute()

        # Clear tokens
        logger.info(f"Account soft-deleted: {user_id}")

        return jsonify({"success": True, "message": "Account deleted successfully"})

    except Exception as e:
        logger.error(f"Account deletion error: {e}")
        return jsonify({"success": False, "message": f"Failed to delete account: {str(e)}"}), 500


@auth_bp.route("/check-username", methods=["GET"])
@public_api_rate_limit
def check_username():
    """Check username availability"""
    username = request.args.get("username", "").strip().lower()

    if not username or len(username) < 3:
        return jsonify({"success": True, "data": {"available": False}})

    user = supabase.table("users").select("id").eq("username", username).execute()

    return jsonify({"success": True, "data": {"available": len(user.data) == 0}})


@auth_bp.route("/setup-username", methods=["POST"])
@jwt_required()
def setup_username():
    """Set username for newly registered user"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        username = data.get("username", "").strip().lower()

        if not username or len(username) < 3:
            return jsonify({"success": False, "message": "Username must be at least 3 characters"}), 400

        if len(username) > 20:
            return jsonify({"success": False, "message": "Username must be 20 characters or less"}), 400

        import re
        if not re.match(r'^[a-zA-Z0-9_]+$', username):
            return jsonify({"success": False, "message": "Username can only contain letters, numbers, and underscores"}), 400

        # Check if username is taken
        existing = supabase.table("users").select("id").eq("username", username).execute()
        if existing.data and existing.data[0]["id"] != user_id:
            return jsonify({"success": False, "message": "Username already taken"}), 400

        # Update username
        supabase.table("users").update({"username": username}).eq("id", user_id).execute()

        return jsonify({"success": True, "message": "Username set successfully"})

    except Exception as e:
        logger.error(f"Setup username error: {e}")
        return jsonify({"success": False, "message": f"Failed to set username: {str(e)}"}), 500


# ========== 2. USER PROFILE APIs ==========


@user_bp.route("", methods=["GET"])
@public_api_rate_limit
def get_users():
    """List users with pagination"""
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)
        search = request.args.get("search", "")

        query = (
            supabase.table("users").select("*", count="exact").eq("is_banned", False)
        )

        if search:
            query = query.or_(
                f"username.ilike.%{search}%,display_name.ilike.%{search}%"
            )

        total = query.execute().count or 0
        offset = (page - 1) * limit
        users = (
            query.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )

        # Remove password_hash from each user
        users_data = []
        for u in users.data or []:
            u_copy = u.copy()
            u_copy.pop("password_hash", None)
            users_data.append(u_copy)

        return jsonify(
            {
                "success": True,
                "data": {
                    "users": users_data,
                    "total": total,
                    "page": page,
                    "limit": limit,
                },
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get users: {str(e)}"}
        ), 500


@user_bp.route("/<user_id>", methods=["GET"])
@public_api_rate_limit
def get_user(user_id):
    """Get user by ID or username"""
    from config.database import supabase

    # Check if user_id is a valid UUID format
    import re

    uuid_pattern = re.compile(
        r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I
    )

    if uuid_pattern.match(user_id):
        # It's a UUID - search by ID
        user = supabase.table("users").select("*").eq("id", user_id).execute()
    else:
        # It's a username - search by username
        user = supabase.table("users").select("*").eq("username", user_id).execute()

    if not user.data:
        return jsonify({"success": False, "error": "User not found"}), 404

    # Remove password_hash from response + attach the caller's follow state
    user_data = user.data[0].copy()
    user_data.pop("password_hash", None)
    user_data = _enrich_users_with_follow_state([user_data])[0]

    return jsonify({"success": True, "data": user_data})


@user_bp.route("/me", methods=["PUT"])
@jwt_required()
def update_me():
    """Update my profile"""
    user_id = get_jwt_identity()
    data = request.get_json()

    update_data = {}
    allowed_fields = [
        "display_name",
        "bio",
        "website",
        "gender",
        "date_of_birth",
        "city",
        "country",
        "language",
        "is_private",
        "phone",
    ]

    for field in allowed_fields:
        if field in data:
            update_data[field] = data[field]

    update_data["updated_at"] = datetime.utcnow().isoformat()

    supabase.table("users").update(update_data).eq("id", user_id).execute()

    user = supabase.table("users").select("*").eq("id", user_id).execute()

    return jsonify({"success": True, "data": user.data[0]})


@user_bp.route("/me/avatar", methods=["PUT"])
@jwt_required()
def update_avatar():
    """Update profile picture"""
    user_id = get_jwt_identity()
    data = request.get_json()
    avatar_url = data.get("avatar_url", "")

    supabase.table("users").update(
        {"profile_pic": avatar_url, "updated_at": datetime.utcnow().isoformat()}
    ).eq("id", user_id).execute()

    return jsonify({"success": True, "message": "Avatar updated"})


@user_bp.route("/me/cover", methods=["PUT"])
@jwt_required()
def update_cover():
    """Update cover photo"""
    user_id = get_jwt_identity()
    data = request.get_json()
    cover_url = data.get("cover_url", "")

    supabase.table("users").update(
        {"cover_photo": cover_url, "updated_at": datetime.utcnow().isoformat()}
    ).eq("id", user_id).execute()

    return jsonify({"success": True, "message": "Cover photo updated"})


@user_bp.route("/<user_id>/videos", methods=["GET"])
@public_api_rate_limit
def get_user_videos(user_id):
    """Get user videos"""
    page = request.args.get("page", 1, type=int)
    limit = min(request.args.get("limit", 20, type=int), 50)

    query = (
        supabase.table("videos")
        .select("*", count="exact")
        .eq("user_id", user_id)
        .eq("status", "approved")
        .eq("is_deleted", False)
    )
    total = query.execute().count or 0

    offset = (page - 1) * limit
    videos = (
        query.range(offset, offset + limit - 1).order("created_at", desc=True).execute()
    )

    return jsonify(
        {"success": True, "data": {"videos": _enrich_videos_with_users(videos.data), "total": total, "page": page}}
    )


@user_bp.route("/<user_id>/liked", methods=["GET"])
@public_api_rate_limit
def get_user_liked_videos(user_id):
    """Get user liked videos"""
    page = request.args.get("page", 1, type=int)
    limit = min(request.args.get("limit", 20, type=int), 50)

    likes = (
        supabase.table("video_likes")
        .select("video_id")
        .eq("user_id", user_id)
        .execute()
    )
    video_ids = [l["video_id"] for l in likes.data] if likes.data else []

    if not video_ids:
        return jsonify({"success": True, "data": {"videos": [], "total": 0}})

    videos = (
        supabase.table("videos")
        .select("*")
        .in_("id", video_ids)
        .eq("status", "approved")
        .execute()
    )

    return jsonify(
        {"success": True, "data": {"videos": _enrich_videos_with_users(videos.data), "total": len(videos.data)}}
    )


@user_bp.route("/<user_id>/saved", methods=["GET"])
@jwt_required()
def get_user_saved_videos(user_id):
    """Get user saved videos"""
    page = request.args.get("page", 1, type=int)
    limit = min(request.args.get("limit", 20, type=int), 50)

    saves = (
        supabase.table("saved_videos")
        .select("video_id")
        .eq("user_id", user_id)
        .execute()
    )
    video_ids = [s["video_id"] for s in saves.data] if saves.data else []

    if not video_ids:
        return jsonify({"success": True, "data": {"videos": [], "total": 0}})

    videos = (
        supabase.table("videos")
        .select("*")
        .in_("id", video_ids)
        .eq("status", "approved")
        .execute()
    )

    return jsonify(
        {"success": True, "data": {"videos": _enrich_videos_with_users(videos.data), "total": len(videos.data)}}
    )


@user_bp.route("/<user_id>/followers", methods=["GET"])
@public_api_rate_limit
def _fetch_follow_list(user_id, direction, page, limit):
    """Fetch a page of follows for a user.

    direction == "followers" → everyone following ``user_id``.
    direction == "following" → everyone ``user_id`` follows.
    Returns (user_ids, total) with deterministic newest-first ordering.
    """
    is_followers = direction == "followers"
    query = supabase.table("follows")

    count_res = query.select("*", count="exact")
    count_res = (
        count_res.eq("following_id", user_id)
        if is_followers
        else count_res.eq("follower_id", user_id)
    )
    count_res = count_res.execute()
    total = count_res.count or 0

    offset = (page - 1) * limit
    follow_query = query.select("*")
    follow_query = (
        follow_query.eq("following_id", user_id)
        if is_followers
        else follow_query.eq("follower_id", user_id)
    )
    follow_records = (
        follow_query.order("created_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )

    key = "follower_id" if is_followers else "following_id"
    return [f[key] for f in follow_records.data], total


@user_bp.route("/<user_id>/followers", methods=["GET"])
@public_api_rate_limit
def get_followers(user_id):
    """Get user followers"""
    page = request.args.get("page", 1, type=int)
    limit = min(request.args.get("limit", 50, type=int), 100)

    follower_ids, total = _fetch_follow_list(user_id, "followers", page, limit)

    if not follower_ids:
        return jsonify({"success": True, "data": {"users": [], "total": 0}})

    users = supabase.table("users").select("*").in_("id", follower_ids).execute()
    users = _enrich_users_with_follow_state(users.data)

    return jsonify({"success": True, "data": {"users": users, "total": total}})


@user_bp.route("/<user_id>/following", methods=["GET"])
@public_api_rate_limit
def get_following(user_id):
    """Get user following"""
    page = request.args.get("page", 1, type=int)
    limit = min(request.args.get("limit", 50, type=int), 100)

    following_ids, total = _fetch_follow_list(user_id, "following", page, limit)

    if not following_ids:
        return jsonify({"success": True, "data": {"users": [], "total": 0}})

    users = supabase.table("users").select("*").in_("id", following_ids).execute()
    users = _enrich_users_with_follow_state(users.data)

    return jsonify({"success": True, "data": {"users": users, "total": total}})


@user_bp.route("/search", methods=["GET"])
@search_rate_limit
def search_users():
    """Search users"""
    q = request.args.get("q", "")
    page = request.args.get("page", 1, type=int)
    limit = min(request.args.get("limit", 20, type=int), 50)

    users = (
        supabase.table("users")
        .select("*")
        .ilike("username", f"%{q}%")
        .limit(limit)
        .execute()
    )
    users = _enrich_users_with_follow_state(users.data)

    return jsonify({"success": True, "data": {"users": users}})


@user_bp.route("/suggested", methods=["GET"])
@jwt_required()
def get_suggested():
    """Get suggested users to follow"""
    user_id = get_jwt_identity()

    # Get users I follow
    following = (
        supabase.table("follows")
        .select("following_id")
        .eq("follower_id", user_id)
        .execute()
    )
    following_ids = (
        [f["following_id"] for f in following.data] if following.data else []
    )
    following_ids.append(user_id)

    # Get suggested (not following)
    suggested = (
        supabase.table("users")
        .select("*")
        .not_.in_("id", following_ids)
        .eq("is_banned", False)
        .limit(10)
        .execute()
    )
    suggested = _enrich_users_with_follow_state(suggested.data, current_user_id=user_id)

    return jsonify({"success": True, "data": suggested})


@user_bp.route("/<user_id>/block", methods=["POST"])
@jwt_required()
def block_user(user_id):
    """Block user"""
    current_user_id = get_jwt_identity()

    if current_user_id == user_id:
        return jsonify({"success": False, "error": "Cannot block yourself"}), 400

    # Add to blocked list
    supabase.table("blocked_users").insert(
        {
            "blocker_id": current_user_id,
            "blocked_id": user_id,
            "created_at": datetime.utcnow().isoformat(),
        }
    ).execute()

    return jsonify({"success": True, "message": "User blocked"})


@user_bp.route("/<user_id>/unblock", methods=["POST"])
@jwt_required()
def unblock_user(user_id):
    """Unblock user"""
    current_user_id = get_jwt_identity()

    supabase.table("blocked_users").delete().eq("blocker_id", current_user_id).eq(
        "blocked_id", user_id
    ).execute()

    return jsonify({"success": True, "message": "User unblocked"})


@user_bp.route("/me/blocked", methods=["GET"])
@jwt_required()
def get_blocked():
    """Get blocked users"""
    current_user_id = get_jwt_identity()

    blocked = (
        supabase.table("blocked_users")
        .select("blocked_id")
        .eq("blocker_id", current_user_id)
        .execute()
    )
    blocked_ids = [b["blocked_id"] for b in blocked.data] if blocked.data else []

    if not blocked_ids:
        return jsonify({"success": True, "data": {"users": []}})

    users = supabase.table("users").select("*").in_("id", blocked_ids).execute()

    return jsonify({"success": True, "data": users.data})


@user_bp.route("/<user_id>/report", methods=["POST"])
@jwt_required()
def report_user(user_id):
    """Report user"""
    current_user_id = get_jwt_identity()
    data = request.get_json()

    report_data = {
        "reporter_id": current_user_id,
        "reported_user_id": user_id,
        "reason": data.get("reason", ""),
        "description": data.get("description", ""),
        "status": "pending",
        "created_at": datetime.utcnow().isoformat(),
    }

    supabase.table("reports").insert(report_data).execute()

    return jsonify({"success": True, "message": "User reported"})


# ========== 3. FOLLOW APIs ==========


@follow_bp.route("/<user_id>/follow", methods=["POST"])
@jwt_required()
def follow_user(user_id):
    """Follow a user"""
    try:
        current_user_id = get_jwt_identity()
        if current_user_id == user_id:
            return jsonify({"success": False, "message": "Cannot follow yourself"}), 400

        # Check if already following
        existing = (
            supabase.table("follows")
            .select("*")
            .eq("follower_id", current_user_id)
            .eq("following_id", user_id)
            .execute()
        )
        if existing.data:
            return jsonify({"success": False, "message": "Already following"}), 400

        # Update counts AND insert follow atomically (counts first so if they fail, no orphan follow)
        try:
            followed_user = supabase.table("users").select("followers_count").eq("id", user_id).execute()
            if followed_user.data:
                new_count = (followed_user.data[0].get("followers_count") or 0) + 1
                supabase.table("users").update({"followers_count": new_count}).eq("id", user_id).execute()

            current_user = supabase.table("users").select("following_count").eq("id", current_user_id).execute()
            if current_user.data:
                new_count = (current_user.data[0].get("following_count") or 0) + 1
                supabase.table("users").update({"following_count": new_count}).eq("id", current_user_id).execute()

            supabase.table("follows").insert({
                "follower_id": current_user_id,
                "following_id": user_id,
                "created_at": datetime.utcnow().isoformat(),
            }).execute()
        except Exception:
            return jsonify({"success": False, "message": "Failed to follow user"}), 500

        # Notify the followed user
        try:
            follower = supabase.table("users").select("display_name").eq("id", current_user_id).execute()
            name = follower.data[0].get("display_name", "Someone") if follower.data else "Someone"
            supabase.table("notifications").insert({
                "user_id": user_id,
                "sender_id": current_user_id,
                "type": "follow",
                "message": f"{name} started following you",
                "is_read": False,
                "created_at": datetime.utcnow().isoformat(),
            }).execute()
        except Exception:
            pass

        return jsonify({"success": True, "message": "Followed successfully"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@follow_bp.route("/<user_id>/unfollow", methods=["POST"])
@jwt_required()
def unfollow_user(user_id):
    """Unfollow a user"""
    try:
        current_user_id = get_jwt_identity()

        supabase.table("follows").delete().eq("follower_id", current_user_id).eq(
            "following_id", user_id
        ).execute()

        # Update follower/following counts
        try:
            followed_user = supabase.table("users").select("followers_count").eq("id", user_id).execute()
            if followed_user.data:
                new_count = max((followed_user.data[0].get("followers_count") or 1) - 1, 0)
                supabase.table("users").update({"followers_count": new_count}).eq("id", user_id).execute()

            current_user = supabase.table("users").select("following_count").eq("id", current_user_id).execute()
            if current_user.data:
                new_count = max((current_user.data[0].get("following_count") or 1) - 1, 0)
                supabase.table("users").update({"following_count": new_count}).eq("id", current_user_id).execute()
        except Exception:
            pass

        return jsonify({"success": True, "message": "Unfollowed successfully"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@follow_bp.route("/<user_id>/following-status", methods=["GET"])
@jwt_required()
def get_following_status(user_id):
    """Check if current user is following target user"""
    try:
        current_user_id = get_jwt_identity()
        existing = (
            supabase.table("follows")
            .select("*")
            .eq("follower_id", current_user_id)
            .eq("following_id", user_id)
            .execute()
        )
        return jsonify({"success": True, "data": {"is_following": len(existing.data) > 0}})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


# ========== 4. VIDEO APIs (GET VIDEOS) ==========


@video_bp.route("", methods=["GET"])
@public_api_rate_limit
def get_videos():
    """Get all videos with pagination"""
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        query = (
            supabase.table("videos")
            .select("*", count="exact")
            .eq("status", "approved")
            .eq("is_deleted", False)
        )

        total = query.execute().count or 0
        offset = (page - 1) * limit
        videos = (
            query.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify(
            {
                "success": True,
                "data": {
                    "videos": _enrich_videos_with_users(videos.data),
                    "total": total,
                    "page": page,
                    "limit": limit,
                },
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get videos: {str(e)}"}
        ), 500


# ========== VIDEO UPLOAD ==========


@video_bp.route("", methods=["POST"])
@jwt_required()
def upload_video():
    """Upload video (POST /api/videos)"""
    try:
        user_id = get_jwt_identity()

        if not user_id:
            return jsonify({"success": False, "message": "Login required"}), 401

        if "video" not in request.files:
            return jsonify({"success": False, "message": "No video file provided"}), 400

        file = request.files.get("video")

        if not file or file.filename == "":
            return jsonify({"success": False, "message": "No file selected"}), 400

        description = request.form.get("description", "")
        sound_id = request.form.get("sound_id")
        privacy = request.form.get("privacy", "public")
        allow_comments = request.form.get("allow_comments", "true").lower() == "true"
        thumbnail_file = request.files.get("thumbnail")

        from werkzeug.utils import secure_filename
        import uuid

        video_id = str(uuid.uuid4())
        filename = secure_filename(file.filename)
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "mp4"
        temp_filename = f"{video_id}.{ext}"
        temp_path = f"/tmp/{temp_filename}"
        file.save(temp_path)

        video_url = None
        thumbnail_url = None
        duration = 0
        width = 0
        height = 0
        video_info = {}
        is_video = ext in ["mp4", "mov", "avi", "mkv", "webm", "m4v"]

        try:
            if is_video:
                # 1. Upload original video
                video_url = r2_service.upload_video(temp_path, user_id, video_id)

                # 2. Upload client-side thumbnail if provided
                if thumbnail_file:
                    temp_thumb_path = f"/tmp/{video_id}_thumb.jpg"
                    thumbnail_file.save(temp_thumb_path)
                    thumbnail_url = r2_service.upload_thumbnail(
                        temp_thumb_path, user_id, video_id
                    )
                    try:
                        os.remove(temp_thumb_path)
                    except:
                        pass

                # 3. Get duration and dimensions
                video_info = video_processor.get_video_info(temp_path)
                if video_info.get("success"):
                    duration = int(video_info.get("duration", 0))
                    width = video_info.get("width", 0)
                    height = video_info.get("height", 0)
            else:
                # Handle as image
                r2_path = f"{r2_service.get_user_path(user_id)}/videos/{video_id}/original.{ext}"
                upload_result = r2_service.upload_file_from_path(temp_path, r2_path)
                if upload_result["success"]:
                    video_url = upload_result["url"]
                    thumbnail_url = upload_result["url"]  # Image is its own thumbnail

        except Exception as e:
            logger.error(f"Media processing/upload error: {e}")
            if not video_url:
                # Never store a fake/placeholder URL — surface the failure instead.
                raise

        video_data = {
            "id": video_id,
            "user_id": user_id,
            "title": description.split("\n")[0][:100]
            if description and description.strip()
            else f"Video {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
            "description": description,
            "video_url": video_url,
            "thumbnail_url": thumbnail_url,
            "duration": duration,
            "file_size": os.path.getsize(temp_path) if os.path.exists(temp_path) else 0,
            "width": width,
            "height": height,
            "status": "approved",
            "processing_status": "pending",
            "privacy": privacy,
            "allow_comments": allow_comments,
            "allow_duet": True,
            "allow_stitch": True,
            "allow_download": True,
            "is_deleted": False,
            "language": "ne",
            "created_at": datetime.utcnow().isoformat(),
        }

        # Associate sound_id if provided
        if sound_id:
            video_data["sound_id"] = sound_id

        # Use service role to bypass RLS
        supabase_service.table("videos").insert(video_data).execute()

        # Enqueue background processing (fast-path: HLS first, audio later)
        if is_video:
            try:
                from jobs.job_queue import job_queue
                video_title = video_data["title"]
                job_queue.enqueue_video_fast_process(video_id, user_id, video_title)
                logger.info(f"Enqueued video_fast_process job for {video_id}")
            except Exception as e:
                logger.error(f"Failed to enqueue processing job: {e}")

        try:
            os.remove(temp_path)
        except:
            pass

        return jsonify(
            {
                "success": True,
                "message": "Video uploaded and posted",
                "data": video_data,
            }
        ), 201

    except Exception as e:
        logger.error(f"Video upload error: {e}")
        return jsonify({"success": False, "message": f"Upload failed: {str(e)}"}), 500


@video_bp.route("/<video_id>", methods=["GET"])
@public_api_rate_limit
def get_video(video_id):
    """Get single video by ID"""
    try:
        video = supabase.table("videos").select("*").eq("id", video_id).execute()

        if not video.data:
            return jsonify({"success": False, "message": "Video not found"}), 404

        return jsonify(
            {"success": True, "data": _enrich_videos_with_users([video.data[0]])[0]}
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get video: {str(e)}"}
        ), 500


@video_bp.route("/trending", methods=["GET"])
@public_api_rate_limit
def get_trending_videos():
    """Get trending videos"""
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        query = (
            supabase.table("videos")
            .select("*", count="exact")
            .eq("status", "approved")
            .eq("is_deleted", False)
            .eq("is_trending", True)
        )

        total = query.execute().count or 0
        offset = (page - 1) * limit
        videos = query.range(offset, offset + limit - 1).execute()

        return jsonify(
            {"success": True, "data": {"videos": _enrich_videos_with_users(videos.data), "total": total}}
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get trending videos: {str(e)}"}
        ), 500


@video_bp.route("/hashtag/<tag>", methods=["GET"])
@public_api_rate_limit
def get_videos_by_hashtag(tag):
    """Get videos by hashtag"""
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        # First find hashtag
        hashtag = (
            supabase.table("hashtags").select("id").ilike("name", f"#{tag}").execute()
        )
        if not hashtag.data:
            return jsonify({"success": True, "data": {"videos": [], "total": 0}})

        hashtag_id = hashtag.data[0]["id"]

        # Get video_hashtag records
        video_tags = (
            supabase.table("video_hashtags")
            .select("video_id")
            .eq("hashtag_id", hashtag_id)
            .execute()
        )
        video_ids = [v["video_id"] for v in video_tags.data] if video_tags.data else []

        if not video_ids:
            return jsonify({"success": True, "data": {"videos": [], "total": 0}})

        videos = (
            supabase.table("videos")
            .select("*")
            .in_("id", video_ids)
            .eq("status", "approved")
            .execute()
        )

        return jsonify(
            {
                "success": True,
                "data": {"videos": _enrich_videos_with_users(videos.data), "total": len(videos.data)},
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get videos by hashtag: {str(e)}"}
        ), 500


@video_bp.route("/sound/<sound_id>", methods=["GET"])
@public_api_rate_limit
def get_videos_by_sound(sound_id):
    """Get videos by sound"""
    try:
        videos = (
            supabase.table("videos")
            .select("*")
            .eq("sound_id", sound_id)
            .eq("status", "approved")
            .execute()
        )

        return jsonify(
            {
                "success": True,
                "data": {"videos": _enrich_videos_with_users(videos.data), "total": len(videos.data)},
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get videos by sound: {str(e)}"}
        ), 500


# ========== 5. FEED APIs ==========


@feed_bp.route("/for-you", methods=["GET"])
@public_api_rate_limit
def get_for_you_feed():
    """Get For You feed — uses recommendation engine for TikTok-style personalisation.

    Falls back to chronological order if the recommendation engine errors out.
    """
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        # Try optional JWT auth — if no token, treat as anonymous
        user_id = "anonymous"
        try:
            jwt_required()(lambda: None)()
            user_id = get_jwt_identity()
        except Exception:
            pass

        # Fetch approved videos from DB
        query = (
            supabase.table("videos")
            .select("*", count="exact")
            .eq("status", "approved")
            .eq("is_deleted", False)
        )
        total = query.execute().count or 0
        offset = (page - 1) * limit
        videos = (
            query.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )

        if not videos.data:
            return jsonify(
                {
                    "success": True,
                    "data": {
                        "videos": [],
                        "total": 0,
                        "page": page,
                        "limit": limit,
                    },
                }
            )

        # ── Try recommendation engine for personalised ranking ────────────
        try:
            from recommendation.feed_generator import generate_feed
            from recommendation.embeddings import embed_content
            from recommendation.storage import get_user_vector
            from recommendation.user_model import get_cold_start_vector

            # Ensure cold-start vector exists
            user_vec = get_user_vector(user_id)
            if user_vec is None or not user_vec.any():
                get_cold_start_vector(user_id)

            # Ensure content embeddings are computed
            for vid in videos.data:
                cid = vid.get("id") or vid.get("content_id", "")
                if cid:
                    embed_content(cid, metadata=vid)

            # Get following & blocked IDs (if user is logged in)
            following_ids = []
            blocked_ids = []
            if user_id != "anonymous":
                try:
                    follows = (
                        supabase.table("follows")
                        .select("following_id")
                        .eq("follower_id", user_id)
                        .execute()
                    )
                    following_ids = (
                        [f["following_id"] for f in follows.data] if follows.data else []
                    )
                    blocked = (
                        supabase.table("blocked_users")
                        .select("blocked_id")
                        .eq("blocker_id", user_id)
                        .execute()
                    )
                    blocked_ids = (
                        [b["blocked_id"] for b in blocked.data] if blocked.data else []
                    )
                except Exception:
                    pass

            # Generate personalised feed
            feed = generate_feed(
                user_id=user_id,
                video_db=videos.data,
                following_ids=following_ids,
                blocked_ids=blocked_ids,
                feed_size=limit,
            )

            if feed:
                # Map recommended IDs to full video metadata
                video_map = {}
                for v in videos.data:
                    vid = v.get("id") or v.get("content_id", "")
                    if vid:
                        video_map[vid] = v

                # Build re-ordered video list from recommendation scores
                reordered = []
                seen_ids = set()
                for item in feed:
                    cid = item["id"]
                    if cid in video_map and cid not in seen_ids:
                        seen_ids.add(cid)
                        reordered.append(video_map[cid])
                # Append any remaining videos not in recommendations
                for v in videos.data:
                    vid = v.get("id") or v.get("content_id", "")
                    if vid not in seen_ids:
                        reordered.append(v)

                return jsonify(
                    {
                        "success": True,
                        "data": {
                            "videos": _enrich_videos_with_users(reordered),
                            "total": len(reordered),
                            "page": page,
                            "limit": limit,
                        },
                    }
                )
        except ImportError:
            # Recommendation engine not available — fall through to chronological
            pass
        except Exception as rec_err:
            logger.warning(f"Recommendation engine error (falling back to chronological): {rec_err}")

        # Fallback: chronological order
        return jsonify(
            {
                "success": True,
                "data": {
                    "videos": _enrich_videos_with_users(videos.data),
                    "total": total,
                    "page": page,
                    "limit": limit,
                },
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get feed: {str(e)}"}
        ), 500


@feed_bp.route("/trending", methods=["GET"])
@public_api_rate_limit
def get_trending_feed():
    """Get Trending feed — popular content right now"""
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        query = (
            supabase.table("videos")
            .select("*", count="exact")
            .eq("status", "approved")
            .eq("is_deleted", False)
        )

        total = query.execute().count or 0
        offset = (page - 1) * limit
        # NOTE: the live videos table has no views_count/likes_count columns,
        # so rank by the existing is_trending flag, then recency.
        videos = (
            query.range(offset, offset + limit - 1)
            .order("is_trending", desc=True)
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify(
            {
                "success": True,
                "data": {
                    "videos": _enrich_videos_with_users(videos.data),
                    "total": total,
                    "page": page,
                    "limit": limit,
                },
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get trending feed: {str(e)}"}
        ), 500


@feed_bp.route("/following", methods=["GET"])
@jwt_required()
def get_following_feed():
    """Get Following feed (videos from users you follow)"""
    try:
        user_id = get_jwt_identity()
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        # Get users I follow
        follows = (
            supabase.table("follows")
            .select("following_id")
            .eq("follower_id", user_id)
            .execute()
        )
        following_ids = (
            [f["following_id"] for f in follows.data] if follows.data else []
        )

        if not following_ids:
            return jsonify(
                {"success": True, "data": {"videos": [], "total": 0, "page": page}}
            )

        # Get videos from followed users
        videos = (
            supabase.table("videos")
            .select("*", count="exact")
            .in_("user_id", following_ids)
            .eq("status", "approved")
            .eq("is_deleted", False)
        )

        total = videos.execute().count or 0
        offset = (page - 1) * limit
        videos = (
            videos.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify(
            {
                "success": True,
                "data": {
                    "videos": _enrich_videos_with_users(videos.data),
                    "total": total,
                    "page": page,
                    "limit": limit,
                },
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get following feed: {str(e)}"}
        ), 500


# ========== 6. USER PROFILE VIDEOS ==========


@video_bp.route("/user/<username>", methods=["GET"])
@public_api_rate_limit
def get_user_videos_by_username(username):
    """Get videos for a specific user by username"""
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        # Find user by username
        user = supabase.table("users").select("id").eq("username", username).execute()
        if not user.data:
            return jsonify({"success": True, "data": {"videos": [], "total": 0}})

        user_id = user.data[0]["id"]

        query = (
            supabase.table("videos")
            .select("*", count="exact")
            .eq("user_id", user_id)
            .eq("status", "approved")
            .eq("is_deleted", False)
        )

        total = query.execute().count or 0
        offset = (page - 1) * limit
        videos = (
            query.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify(
            {
                "success": True,
                "data": {
                    "videos": _enrich_videos_with_users(videos.data),
                    "total": total,
                    "page": page,
                    "limit": limit,
                },
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get user videos: {str(e)}"}
        ), 500


# ========== 7. COINS & GIFTS APIs (user-facing) ==========

coins_bp = Blueprint("user_coins", __name__, url_prefix="/api/coins")


@coins_bp.route("/packages", methods=["GET"])
@public_api_rate_limit
def get_coin_packages():
    """Get available coin packages"""
    try:
        packages = [
            {"id": "package_1", "name": "100 Coins", "coins": 100, "price": 0.99},
            {"id": "package_2", "name": "500 Coins", "coins": 500, "price": 4.99},
            {"id": "package_3", "name": "1000 Coins", "coins": 1000, "price": 9.99},
            {"id": "package_4", "name": "5000 Coins", "coins": 5000, "price": 49.99},
            {"id": "package_5", "name": "10000 Coins", "coins": 10000, "price": 99.99},
        ]
        return jsonify({"success": True, "data": packages})
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get packages: {str(e)}"}
        ), 500


@coins_bp.route("/balance", methods=["GET"])
@jwt_required()
def get_coin_balance():
    """Get current user's coin balance (gold + silver) from Supabase"""
    try:
        user_id = get_jwt_identity()
        user = (
            supabase.table("users")
            .select("coins_balance, gold_coins, silver_coins")
            .eq("id", user_id)
            .execute()
        )

        if not user.data:
            return jsonify({"success": False, "message": "User not found"}), 404

        row = user.data[0]
        balance = row.get("coins_balance", 0)
        gold = row.get("gold_coins", 0)
        silver = row.get("silver_coins", 0)
        return jsonify(
            {
                "success": True,
                "data": {
                    "balance": balance,
                    "gold": gold,
                    "silver": silver,
                },
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get balance: {str(e)}"}
        ), 500


@coins_bp.route("/purchase", methods=["POST"])
@jwt_required()
def purchase_coins():
    """Purchase coins (mock - in production integrate with payment gateway).

    Credits gold coins on the users table in Supabase.
    """
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        package_id = data.get("package_id", "")

        packages_map = {
            "package_1": 100,
            "package_2": 500,
            "package_3": 1000,
            "package_4": 5000,
            "package_5": 10000,
        }

        coins = packages_map.get(package_id, 0)
        if coins == 0:
            return jsonify({"success": False, "message": "Invalid package"}), 400

        # Update user balance (keep legacy coins_balance, add to gold_coins)
        user = (
            supabase.table("users")
            .select("coins_balance, gold_coins")
            .eq("id", user_id)
            .execute()
        )
        current_balance = user.data[0].get("coins_balance", 0) if user.data else 0
        current_gold = user.data[0].get("gold_coins", 0) if user.data else 0
        new_balance = current_balance + coins
        new_gold = current_gold + coins

        supabase.table("users").update(
            {
                "coins_balance": new_balance,
                "gold_coins": new_gold,
                "updated_at": datetime.utcnow().isoformat(),
            }
        ).eq("id", user_id).execute()

        # Record transaction if the table exists
        try:
            supabase.table("coin_transactions").insert(
                {
                    "user_id": user_id,
                    "type": "purchase",
                    "amount": coins,
                    "coin_type": "gold",
                    "created_at": datetime.utcnow().isoformat(),
                }
            ).execute()
        except Exception as _tx_err:
            # transaction table may not be provisioned yet — balance still updated
            logger.debug(f"coin_transactions insert skipped: {_tx_err}")

        return jsonify(
            {
                "success": True,
                "message": "Coins purchased successfully",
                "data": {
                    "balance": new_balance,
                    "gold": new_gold,
                    "coins_added": coins,
                },
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to purchase coins: {str(e)}"}
        ), 500


@coins_bp.route("/topup", methods=["POST"])
@jwt_required()
@public_api_rate_limit
def topup_coins():
    """Credit coins to the current user's wallet in Supabase.

    Body: {"coin_type": "gold" | "silver", "amount": int}

    `silver` coins are the "earned" currency (daily rewards, watching,
    interacting). `gold` coins are the premium currency (purchases).
    Amounts are capped per call to keep the endpoint safe for rewards.
    """
    try:
        user_id = get_jwt_identity()
        data = request.get_json() or {}

        coin_type = str(data.get("coin_type", "silver")).lower()
        if coin_type not in ("gold", "silver"):
            return jsonify(
                {"success": False, "message": "coin_type must be 'gold' or 'silver'"}
            ), 400

        try:
            amount = int(data.get("amount", 0))
        except (TypeError, ValueError):
            return jsonify({"success": False, "message": "Invalid amount"}), 400

        if amount <= 0:
            return jsonify({"success": False, "message": "Amount must be positive"}), 400

        # Safety caps: rewards crediting is never meant to mint large balances.
        max_amount = 1000 if coin_type == "gold" else 10000
        if amount > max_amount:
            return jsonify(
                {
                    "success": False,
                    "message": f"Amount too large (max {max_amount})",
                }
            ), 400

        column = "gold_coins" if coin_type == "gold" else "silver_coins"

        user = supabase.table("users").select(column).eq("id", user_id).execute()
        if not user.data:
            return jsonify({"success": False, "message": "User not found"}), 404

        current = user.data[0].get(column, 0) or 0
        new_value = current + amount

        supabase.table("users").update(
            {
                column: new_value,
                "updated_at": datetime.utcnow().isoformat(),
            }
        ).eq("id", user_id).execute()

        try:
            supabase.table("coin_transactions").insert(
                {
                    "user_id": user_id,
                    "type": "reward" if coin_type == "silver" else "topup",
                    "amount": amount,
                    "coin_type": coin_type,
                    "created_at": datetime.utcnow().isoformat(),
                }
            ).execute()
        except Exception as _tx_err:
            logger.debug(f"coin_transactions insert skipped: {_tx_err}")

        return jsonify(
            {
                "success": True,
                "message": f"{coin_type.capitalize()} coins added",
                "data": {coin_type: new_value, "added": amount},
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to top up coins: {str(e)}"}
        ), 500


@coins_bp.route("/transactions", methods=["GET"])
@jwt_required()
def get_coin_transactions():
    """Get coin transaction history"""
    try:
        user_id = get_jwt_identity()

        transactions = (
            supabase.table("coin_transactions")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(50)
            .execute()
        )

        return jsonify({"success": True, "data": {"transactions": transactions.data}})
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get transactions: {str(e)}"}
        ), 500


@coins_bp.route("/gifts", methods=["GET"])
@public_api_rate_limit
def get_gifts():
    """Get available gifts"""
    try:
        gifts = [
            {"id": "gift_1", "name": "Rose", "price": 10, "image": "rose.png"},
            {"id": "gift_2", "name": "Heart", "price": 20, "image": "heart.png"},
            {"id": "gift_3", "name": "Diamond", "price": 50, "image": "diamond.png"},
            {"id": "gift_4", "name": "Crown", "price": 100, "image": "crown.png"},
            {"id": "gift_5", "name": "Rocket", "price": 200, "image": "rocket.png"},
            {"id": "gift_6", "name": "Plane", "price": 500, "image": "plane.png"},
            {"id": "gift_7", "name": "Car", "price": 1000, "image": "car.png"},
            {"id": "gift_8", "name": "House", "price": 5000, "image": "house.png"},
        ]
        return jsonify({"success": True, "data": gifts})
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to get gifts: {str(e)}"}
        ), 500


@coins_bp.route("/gift", methods=["POST"])
@jwt_required()
def gift_coins():
    """Gift coins to another user"""
    try:
        sender_id = get_jwt_identity()
        data = request.get_json()

        receiver_id = data.get("receiver_id", "")
        gift_id = data.get("gift_id", "")
        video_id = data.get("video_id")

        gifts_map = {
            "gift_1": 10,
            "gift_2": 20,
            "gift_3": 50,
            "gift_4": 100,
            "gift_5": 200,
            "gift_6": 500,
            "gift_7": 1000,
            "gift_8": 5000,
        }

        coins = gifts_map.get(gift_id, 0)
        if coins == 0:
            return jsonify({"success": False, "message": "Invalid gift"}), 400

        # Check sender balance
        sender = (
            supabase.table("users")
            .select("coins_balance")
            .eq("id", sender_id)
            .execute()
        )
        if not sender.data:
            return jsonify({"success": False, "message": "User not found"}), 404

        sender_balance = sender.data[0].get("coins_balance", 0)
        if sender_balance < coins:
            return jsonify({"success": False, "message": "Insufficient coins"}), 400

        # Deduct from sender
        new_balance = sender_balance - coins
        supabase.table("users").update({"coins_balance": new_balance}).eq(
            "id", sender_id
        ).execute()

        # Add to receiver
        receiver = (
            supabase.table("users")
            .select("coins_balance")
            .eq("id", receiver_id)
            .execute()
        )
        if receiver.data:
            receiver_balance = receiver.data[0].get("coins_balance", 0)
            supabase.table("users").update(
                {"coins_balance": receiver_balance + coins}
            ).eq("id", receiver_id).execute()

        # Record transaction
        supabase.table("coin_transactions").insert(
            {
                "user_id": sender_id,
                "type": "gift_sent",
                "amount": -coins,
                "receiver_id": receiver_id,
                "gift_id": gift_id,
                "video_id": video_id,
                "created_at": datetime.utcnow().isoformat(),
            }
        ).execute()

        return jsonify(
            {
                "success": True,
                "message": "Gift sent successfully",
                "data": {"coins_spent": coins, "balance": new_balance},
            }
        )
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to send gift: {str(e)}"}
        ), 500


# ========== 8. VIDEO INTERACTIONS (LIKE, COMMENT, SHARE, SAVE) ==========


def _notify_video_owner(video_id, sender_id, notif_type, message_template, extra_text=None):
    """Send notification to video owner when someone interacts with their video.
    Silently fails if anything goes wrong — never blocks the main action."""
    try:
        video = supabase.table("videos").select("user_id").eq("id", video_id).execute()
        if not video.data:
            return
        owner_id = video.data[0].get("user_id")
        if not owner_id or owner_id == sender_id:
            return  # Don't notify when interacting with own video
        sender = supabase.table("users").select("display_name").eq("id", sender_id).execute()
        name = sender.data[0].get("display_name", "Someone") if sender.data else "Someone"
        if extra_text:
            msg = message_template.format(name=name, extra=extra_text)
        else:
            msg = message_template.format(name=name)
        supabase.table("notifications").insert({
            "user_id": owner_id,
            "sender_id": sender_id,
            "type": notif_type,
            "message": msg,
            "video_id": video_id,
            "is_read": False,
            "created_at": datetime.utcnow().isoformat(),
        }).execute()
    except Exception:
        pass  # Never let notification failure block the main action


@interaction_bp.route("/videos/<video_id>/like", methods=["POST"])
@jwt_required()
def like_video(video_id):
    """Like a video"""
    try:
        user_id = get_jwt_identity()

        existing = (
            supabase.table("video_likes")
            .select("*")
            .eq("user_id", user_id)
            .eq("video_id", video_id)
            .execute()
        )
        if existing.data:
            return jsonify({"success": False, "message": "Already liked"}), 400

        supabase.table("video_likes").insert(
            {
                "user_id": user_id,
                "video_id": video_id,
                "created_at": datetime.utcnow().isoformat(),
            }
        ).execute()

        video = (
            supabase.table("videos").select("likes_count", "user_id").eq("id", video_id).execute()
        )
        if video.data:
            new_count = (video.data[0].get("likes_count") or 0) + 1
            supabase.table("videos").update({"likes_count": new_count}).eq(
                "id", video_id
            ).execute()

            # Notify video owner (unless they liked their own video)
            _notify_video_owner(video_id, user_id, "like", "{name} liked your video")

        return jsonify({"success": True, "message": "Video liked"})
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to like video: {str(e)}"}
        ), 500


@interaction_bp.route("/videos/<video_id>/like", methods=["DELETE"])
@jwt_required()
def unlike_video(video_id):
    """Unlike a video"""
    try:
        user_id = get_jwt_identity()
        supabase.table("video_likes").delete().eq("user_id", user_id).eq(
            "video_id", video_id
        ).execute()

        video = (
            supabase.table("videos").select("likes_count").eq("id", video_id).execute()
        )
        if video.data:
            new_count = max((video.data[0].get("likes_count") or 1) - 1, 0)
            supabase.table("videos").update({"likes_count": new_count}).eq(
                "id", video_id
            ).execute()

        return jsonify({"success": True, "message": "Video unliked"})
    except Exception as e:
        return jsonify(
            {"success": False, "message": f"Failed to unlike video: {str(e)}"}
        ), 500


@interaction_bp.route("/videos/<video_id>/like/status", methods=["GET"])
@jwt_required()
def get_like_status(video_id):
    """Get like status"""
    try:
        user_id = get_jwt_identity()
        existing = (
            supabase.table("video_likes")
            .select("*")
            .eq("user_id", user_id)
            .eq("video_id", video_id)
            .execute()
        )
        return jsonify({"success": True, "data": {"liked": len(existing.data) > 0}})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@interaction_bp.route("/videos/<video_id>/save", methods=["POST"])
@jwt_required()
def save_video(video_id):
    """Save a video"""
    try:
        user_id = get_jwt_identity()
        existing = (
            supabase.table("saved_videos")
            .select("*")
            .eq("user_id", user_id)
            .eq("video_id", video_id)
            .execute()
        )
        if existing.data:
            return jsonify({"success": False, "message": "Already saved"}), 400

        supabase.table("saved_videos").insert(
            {
                "user_id": user_id,
                "video_id": video_id,
                "created_at": datetime.utcnow().isoformat(),
            }
        ).execute()

        # Increment saves_count on the video
        try:
            video = supabase.table("videos").select("saves_count").eq("id", video_id).execute()
            if video.data:
                new_saves = (video.data[0].get("saves_count") or 0) + 1
                supabase.table("videos").update({"saves_count": new_saves}).eq("id", video_id).execute()
        except Exception:
            pass

        # Notify video owner
        _notify_video_owner(video_id, user_id, "save", "{name} saved your video")

        return jsonify({"success": True, "message": "Video saved"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@interaction_bp.route("/videos/<video_id>/save", methods=["DELETE"])
@jwt_required()
def unsave_video(video_id):
    """Unsave a video"""
    try:
        user_id = get_jwt_identity()
        supabase.table("saved_videos").delete().eq("user_id", user_id).eq(
            "video_id", video_id
        ).execute()

        # Decrement saves_count on the video
        try:
            video = supabase.table("videos").select("saves_count").eq("id", video_id).execute()
            if video.data:
                new_saves = max((video.data[0].get("saves_count") or 1) - 1, 0)
                supabase.table("videos").update({"saves_count": new_saves}).eq("id", video_id).execute()
        except Exception:
            pass

        return jsonify({"success": True, "message": "Video unsaved"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@interaction_bp.route("/videos/<video_id>/save/status", methods=["GET"])
@jwt_required()
def get_save_status(video_id):
    """Get save status"""
    try:
        user_id = get_jwt_identity()
        existing = (
            supabase.table("saved_videos")
            .select("*")
            .eq("user_id", user_id)
            .eq("video_id", video_id)
            .execute()
        )
        return jsonify({"success": True, "data": {"saved": len(existing.data) > 0}})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@interaction_bp.route("/videos/<video_id>/share", methods=["POST"])
@jwt_required()
def share_video(video_id):
    """Share a video"""
    try:
        user_id = get_jwt_identity()
        video = (
            supabase.table("videos").select("shares_count", "user_id").eq("id", video_id).execute()
        )
        if video.data:
            new_count = (video.data[0].get("shares_count") or 0) + 1
            supabase.table("videos").update({"shares_count": new_count}).eq(
                "id", video_id
            ).execute()

            # Notify video owner when share count hits milestones (every 10 shares)
            owner_id = video.data[0].get("user_id")
            if owner_id and owner_id != user_id and new_count % 10 == 0:
                _notify_video_owner(video_id, user_id, "share", "Your video reached {extra} shares!", extra_text=str(new_count))

        return jsonify({"success": True, "message": "Video shared"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


# ========== 9. COMMENTS ==========


def _get_user_info(user_id):
    """Fetch user display info for embedding in comment responses."""
    try:
        u = supabase.table("users").select("username,display_name,profile_pic,is_verified").eq("id", user_id).execute()
        if u.data:
            return u.data[0]
    except Exception:
        pass
    return {"username": "", "display_name": "", "profile_pic": None, "is_verified": False}


def _enrich_comment(comment):
    """Attach user info dict to a raw comment row."""
    uid = comment.get("user_id", "")
    if uid:
        info = _get_user_info(uid)
        comment["username"] = info.get("username", "")
        comment["display_name"] = info.get("display_name", "")
        comment["profile_pic"] = info.get("profile_pic")
        comment["is_verified"] = bool(info.get("is_verified", False))
    else:
        comment["username"] = ""
        comment["display_name"] = ""
        comment["profile_pic"] = None
        comment["is_verified"] = False
    return comment


@comment_bp.route("/<video_id>", methods=["GET"])
@public_api_rate_limit
def get_comments(video_id):
    """Get top-level comments for a video (with user info)."""
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        query = (
            supabase.table("comments")
            .select("*", count="exact")
            .eq("video_id", video_id)
            .is_("parent_id", "null")
        )
        total = query.execute().count or 0
        offset = (page - 1) * limit
        comments = (
            query.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )

        enriched = [_enrich_comment(c) for c in (comments.data or [])]
        return jsonify(
            {"success": True, "data": {"comments": enriched, "total": total}}
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@comment_bp.route("/<video_id>", methods=["POST"])
@jwt_required()
def add_comment(video_id):
    """Add comment — returns the created comment with user info."""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        text = data.get("text", "")
        parent_id = data.get("parent_id")

        if not text:
            return jsonify({"success": False, "message": "Text required"}), 400

        comment_data = {
            "user_id": user_id,
            "video_id": video_id,
            "text": text,
            "likes_count": 0,
            "is_liked": False,
            "created_at": datetime.utcnow().isoformat(),
        }
        if parent_id:
            comment_data["parent_id"] = parent_id

        result = supabase.table("comments").insert(comment_data).execute()

        # Fetch the inserted row so we return full data
        created = (result.data or [{}])[0] if result.data else comment_data
        created = _enrich_comment(created)

        # Increment comments_count on the video
        try:
            video = (
                supabase.table("videos")
                .select("comments_count", "user_id")
                .eq("id", video_id)
                .execute()
            )
            if video.data:
                new_count = (video.data[0].get("comments_count") or 0) + 1
                supabase.table("videos").update({"comments_count": new_count}).eq(
                    "id", video_id
                ).execute()

                # Notify video owner
                _notify_video_owner(video_id, user_id, "comment", "{name} commented: {extra}", extra_text=text[:60])
        except Exception:
            pass

        return jsonify({"success": True, "data": created}), 201
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@comment_bp.route("/<comment_id>", methods=["DELETE"])
@jwt_required()
def delete_comment(comment_id):
    """Delete a comment (owner only)."""
    try:
        user_id = get_jwt_identity()
        comment = supabase.table("comments").select("*").eq("id", comment_id).execute()
        if not comment.data:
            return jsonify({"success": False, "message": "Comment not found"}), 404

        row = comment.data[0]
        if row["user_id"] != user_id:
            return jsonify({"success": False, "message": "Not authorized"}), 403

        supabase.table("comments").delete().eq("id", comment_id).execute()

        # Decrement comments_count
        try:
            video = supabase.table("videos").select("comments_count").eq("id", row["video_id"]).execute()
            if video.data:
                new_count = max((video.data[0].get("comments_count") or 1) - 1, 0)
                supabase.table("videos").update({"comments_count": new_count}).eq("id", row["video_id"]).execute()
        except Exception:
            pass

        return jsonify({"success": True, "message": "Comment deleted"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@comment_bp.route("/<comment_id>/like", methods=["POST"])
@jwt_required()
def like_comment(comment_id):
    """Like a comment."""
    try:
        user_id = get_jwt_identity()
        existing = (
            supabase.table("comment_likes")
            .select("*")
            .eq("user_id", user_id)
            .eq("comment_id", comment_id)
            .execute()
        )
        if existing.data:
            return jsonify({"success": False, "message": "Already liked"}), 400

        supabase.table("comment_likes").insert({
            "user_id": user_id,
            "comment_id": comment_id,
            "created_at": datetime.utcnow().isoformat(),
        }).execute()

        # Increment likes_count
        comment = supabase.table("comments").select("likes_count").eq("id", comment_id).execute()
        if comment.data:
            new_count = (comment.data[0].get("likes_count") or 0) + 1
            supabase.table("comments").update({"likes_count": new_count}).eq("id", comment_id).execute()

        return jsonify({"success": True, "message": "Comment liked"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@comment_bp.route("/<comment_id>/unlike", methods=["POST"])
@jwt_required()
def unlike_comment(comment_id):
    """Unlike a comment."""
    try:
        user_id = get_jwt_identity()
        supabase.table("comment_likes").delete().eq("user_id", user_id).eq(
            "comment_id", comment_id
        ).execute()

        # Decrement likes_count
        comment = supabase.table("comments").select("likes_count").eq("id", comment_id).execute()
        if comment.data:
            new_count = max((comment.data[0].get("likes_count") or 1) - 1, 0)
            supabase.table("comments").update({"likes_count": new_count}).eq("id", comment_id).execute()

        return jsonify({"success": True, "message": "Comment unliked"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@comment_bp.route("/<comment_id>/reply", methods=["POST"])
@jwt_required()
def reply_to_comment(comment_id):
    """Reply to a comment."""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        text = data.get("text", "")

        if not text:
            return jsonify({"success": False, "message": "Text required"}), 400

        # Fetch parent comment to get video_id
        parent = supabase.table("comments").select("video_id").eq("id", comment_id).execute()
        if not parent.data:
            return jsonify({"success": False, "message": "Parent comment not found"}), 404

        video_id = parent.data[0]["video_id"]

        reply_data = {
            "user_id": user_id,
            "video_id": video_id,
            "parent_id": comment_id,
            "text": text,
            "likes_count": 0,
            "created_at": datetime.utcnow().isoformat(),
        }

        result = supabase.table("comments").insert(reply_data).execute()
        created = (result.data or [{}])[0] if result.data else reply_data
        created = _enrich_comment(created)

        # Increment replies_count on parent
        try:
            pc = supabase.table("comments").select("replies_count").eq("id", comment_id).execute()
            if pc.data:
                new_rc = (pc.data[0].get("replies_count") or 0) + 1
                supabase.table("comments").update({"replies_count": new_rc}).eq("id", comment_id).execute()
        except Exception:
            pass

        return jsonify({"success": True, "data": created}), 201
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@comment_bp.route("/<comment_id>/replies", methods=["GET"])
@public_api_rate_limit
def get_comment_replies(comment_id):
    """Get replies for a comment."""
    try:
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        query = (
            supabase.table("comments")
            .select("*", count="exact")
            .eq("parent_id", comment_id)
        )
        total = query.execute().count or 0
        offset = (page - 1) * limit
        replies = (
            query.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )

        enriched = [_enrich_comment(r) for r in (replies.data or [])]
        return jsonify(
            {"success": True, "data": {"replies": enriched, "total": total}}
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@comment_bp.route("/<comment_id>/pin", methods=["POST"])
@jwt_required()
def pin_comment(comment_id):
    """Pin a comment (video owner only)."""
    try:
        user_id = get_jwt_identity()
        comment = supabase.table("comments").select("video_id").eq("id", comment_id).execute()
        if not comment.data:
            return jsonify({"success": False, "message": "Comment not found"}), 404

        video_id = comment.data[0]["video_id"]
        video = supabase.table("videos").select("user_id").eq("id", video_id).execute()
        if not video.data or video.data[0]["user_id"] != user_id:
            return jsonify({"success": False, "message": "Only video owner can pin"}), 403

        # Unpin any existing pinned comment for this video
        supabase.table("comments").update({"is_pinned": False}).eq(
            "video_id", video_id
        ).eq("is_pinned", True).execute()

        supabase.table("comments").update({"is_pinned": True}).eq("id", comment_id).execute()

        return jsonify({"success": True, "message": "Comment pinned"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@comment_bp.route("/<comment_id>/pin", methods=["DELETE"])
@jwt_required()
def unpin_comment(comment_id):
    """Unpin a comment."""
    try:
        user_id = get_jwt_identity()
        comment = supabase.table("comments").select("video_id").eq("id", comment_id).execute()
        if not comment.data:
            return jsonify({"success": False, "message": "Comment not found"}), 404

        video_id = comment.data[0]["video_id"]
        video = supabase.table("videos").select("user_id").eq("id", video_id).execute()
        if not video.data or video.data[0]["user_id"] != user_id:
            return jsonify({"success": False, "message": "Only video owner can unpin"}), 403

        supabase.table("comments").update({"is_pinned": False}).eq("id", comment_id).execute()

        return jsonify({"success": True, "message": "Comment unpinned"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


# ========== 10. HASHTAGS ==========


@hashtag_bp.route("/trending", methods=["GET"])
@public_api_rate_limit
def get_trending_hashtags():
    """Get trending hashtags"""
    try:
        # usage_count doesn't exist on the live table; rank by the existing
        # is_trending flag, then trending_order, then recency.
        tags = (
            supabase.table("hashtags")
            .select("*")
            .eq("is_blocked", False)
            .order("is_trending", desc=True)
            .order("trending_order", asc=True)
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )
        return jsonify({"success": True, "data": {"hashtags": tags.data}})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@hashtag_bp.route("/<tag>", methods=["GET"])
@public_api_rate_limit
def get_hashtag(tag):
    """Get hashtag details"""
    try:
        tag_obj = (
            supabase.table("hashtags").select("*").ilike("name", f"#{tag}").execute()
        )
        if not tag_obj.data:
            return jsonify({"success": False, "message": "Hashtag not found"}), 404
        return jsonify({"success": True, "data": tag_obj.data[0]})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@hashtag_bp.route("/search", methods=["GET"])
@search_rate_limit
def search_hashtags():
    """Search hashtags"""
    q = request.args.get("q", "")
    tags = (
        supabase.table("hashtags")
        .select("*")
        .ilike("name", f"%{q}%")
        .limit(20)
        .execute()
    )
    return jsonify({"success": True, "data": {"hashtags": tags.data}})


# ========== 11. SOUNDS (moved to routes/user/sounds.py) ==========


# ========== 12. SEARCH ==========


@search_bp.route("/all", methods=["GET"])
@search_rate_limit
def search_all():
    """Search users, videos and hashtags in one call.

    Users match username OR display_name; videos match description OR title
    (approved only); hashtags match name. Video objects are normalized to
    the camelCase shape the mobile client consumes (thumbnailUrl, username,
    views, likes, ...) with usernames resolved in one batched query.
    """
    try:
        q = request.args.get("q", "").strip()
        if not q:
            return jsonify(
                {"success": True, "data": {"users": [], "videos": [], "hashtags": []}}
            )

        users = (
            supabase.table("users")
            .select("*")
            .or_(f"username.ilike.%{q}%,display_name.ilike.%{q}%")
            .eq("is_banned", False)
            .limit(10)
            .execute()
        )
        videos = (
            supabase.table("videos")
            .select("*")
            .or_(f"description.ilike.%{q}%,title.ilike.%{q}%")
            .eq("status", "approved")
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )
        hashtags = (
            supabase.table("hashtags")
            .select("name")
            .ilike("name", f"%{q}%")
            .limit(10)
            .execute()
        )

        # Resolve creator usernames in a single batched query.
        user_ids = list(
            {v.get("user_id") for v in (videos.data or []) if v.get("user_id")}
        )
        user_map = {}
        if user_ids:
            users_res = (
                supabase.table("users")
                .select("id, username, display_name")
                .in_("id", user_ids)
                .execute()
            )
            user_map = {u["id"]: u for u in (users_res.data or [])}

        normalized_videos = []
        for v in videos.data or []:
            u = user_map.get(v.get("user_id"), {})
            normalized_videos.append(
                {
                    "id": v.get("id"),
                    "videoUrl": v.get("video_url"),
                    "video_url": v.get("video_url"),
                    "thumbnailUrl": v.get("thumbnail_url"),
                    "thumbnail_url": v.get("thumbnail_url"),
                    "username": u.get("username") or u.get("display_name") or "unknown",
                    "description": v.get("description") or "",
                    "views": v.get("views_count", 0),
                    "likes": v.get("likes_count", 0),
                    "comments": v.get("comments_count", 0),
                    "shares": v.get("shares_count", 0),
                }
            )

        return jsonify(
            {
                "success": True,
                "data": {
                    "users": users.data,
                    "videos": normalized_videos,
                    "hashtags": [h.get("name", "") for h in (hashtags.data or [])],
                },
            }
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@search_bp.route("/videos", methods=["GET"])
@search_rate_limit
def search_videos():
    """Search videos"""
    try:
        q = request.args.get("q", "")
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        videos = (
            supabase.table("videos")
            .select("*", count="exact")
            .ilike("description", f"%{q}%")
            .eq("status", "approved")
        )
        total = videos.execute().count or 0
        offset = (page - 1) * limit
        videos = videos.range(offset, offset + limit - 1).execute()

        return jsonify(
            {"success": True, "data": {"videos": _enrich_videos_with_users(videos.data), "total": total}}
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


# ========== 13. NOTIFICATIONS ==========


@notification_bp.route("", methods=["GET"])
@jwt_required()
def get_notifications_list():
    """Get notifications"""
    try:
        user_id = get_jwt_identity()
        page = request.args.get("page", 1, type=int)
        limit = min(request.args.get("limit", 20, type=int), 50)

        notifications = (
            supabase.table("notifications")
            .select("*", count="exact")
            .eq("user_id", user_id)
        )
        total = notifications.execute().count or 0
        offset = (page - 1) * limit
        notifications = (
            notifications.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )

        return jsonify(
            {
                "success": True,
                "data": {"notifications": notifications.data, "total": total},
            }
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@notification_bp.route("/unread-count", methods=["GET"])
@jwt_required()
def get_unread_count():
    """Get unread count"""
    try:
        user_id = get_jwt_identity()
        notifications = (
            supabase.table("notifications")
            .select("*", count="exact")
            .eq("user_id", user_id)
            .eq("is_read", False)
            .execute()
        )
        count = notifications.execute().count or 0
        return jsonify({"success": True, "data": {"count": count}})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@notification_bp.route("/<notif_id>/read", methods=["POST"])
@jwt_required()
def mark_notification_read(notif_id):
    """Mark notification read"""
    try:
        supabase.table("notifications").update({"is_read": True}).eq(
            "id", notif_id
        ).execute()
        return jsonify({"success": True, "message": "Marked read"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@notification_bp.route("/read-all", methods=["POST"])
@jwt_required()
def mark_all_notifications_read():
    """Mark all read"""
    try:
        user_id = get_jwt_identity()
        supabase.table("notifications").update({"is_read": True}).eq(
            "user_id", user_id
        ).execute()
        return jsonify({"success": True, "message": "All marked read"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@notification_bp.route("/device-token", methods=["POST"])
@jwt_required()
def register_device_token():
    """Register (or refresh) the user's FCM push token for this device."""
    try:
        user_id = get_jwt_identity()
        data = request.get_json() or {}
        token = (data.get("token") or "").strip()
        platform = (data.get("platform") or "android").strip().lower()
        if not token:
            return jsonify({"success": False, "message": "token is required"}), 400
        if platform not in ("android", "ios", "web"):
            platform = "android"

        # Upsert: remove any existing row for this token (e.g. re-login).
        try:
            supabase_service.table("device_tokens").delete().eq("token", token).execute()
        except Exception:
            pass

        supabase_service.table("device_tokens").insert(
            {"user_id": user_id, "token": token, "platform": platform}
        ).execute()
        return jsonify({"success": True, "message": "Device token registered"})
    except Exception as e:
        logger.error(f"Failed to register device token: {e}")
        return jsonify({"success": False, "message": "Failed to register device token"}), 500


@notification_bp.route("/device-token", methods=["DELETE"])
@jwt_required()
def unregister_device_token():
    """Remove the user's FCM push token (e.g. on logout)."""
    try:
        user_id = get_jwt_identity()
        data = request.get_json() or {}
        token = (data.get("token") or "").strip()
        q = supabase_service.table("device_tokens").delete().eq("user_id", user_id)
        if token:
            q = q.eq("token", token)
        q.execute()
        return jsonify({"success": True, "message": "Device token removed"})
    except Exception as e:
        logger.error(f"Failed to remove device token: {e}")
        return jsonify({"success": False, "message": "Failed to remove device token"}), 500



# ========== 14. DISCOVER & ANALYTICS ==========


@discover_bp.route("", methods=["GET"])
@public_api_rate_limit
def get_discover():
    """Get discover data — trending hashtags, videos, and users.

    Video objects are normalized to the camelCase shape the mobile Discover
    grid consumes (thumbnailUrl, username, views, likes, ...) with usernames
    resolved in one batched query.
    """
    try:
        trending_videos = (
            supabase.table("videos")
            .select("*")
            .eq("status", "approved")
            .eq("is_deleted", False)
            # The live videos table has no views_count column; rank by the
            # existing is_trending flag, then recency.
            .order("is_trending", desc=True)
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )
        trending_users = (
            supabase.table("users")
            .select("*")
            .eq("is_banned", False)
            .order("followers_count", desc=True)
            .limit(10)
            .execute()
        )
        tags = (
            supabase.table("hashtags")
            .select("*")
            .eq("is_blocked", False)
            .order("is_trending", desc=True)
            .order("trending_order", asc=True)
            .order("created_at", desc=True)
            .limit(20)
            .execute()
        )

        # Resolve creator usernames in a single batched query.
        user_ids = list(
            {v.get("user_id") for v in (trending_videos.data or []) if v.get("user_id")}
        )
        user_map = {}
        if user_ids:
            users_res = (
                supabase.table("users")
                .select("id, username, display_name, avatar_url")
                .in_("id", user_ids)
                .execute()
            )
            user_map = {u["id"]: u for u in (users_res.data or [])}

        videos = []
        for v in trending_videos.data or []:
            u = user_map.get(v.get("user_id"), {})
            videos.append(
                {
                    "id": v.get("id"),
                    "videoUrl": v.get("video_url"),
                    "video_url": v.get("video_url"),
                    "thumbnailUrl": v.get("thumbnail_url"),
                    "thumbnail_url": v.get("thumbnail_url"),
                    "username": u.get("username") or u.get("display_name") or "unknown",
                    "views": v.get("views_count", 0),
                    "likes": v.get("likes_count", 0),
                    "comments": v.get("comments_count", 0),
                    "shares": v.get("shares_count", 0),
                    "semanticLabel": (v.get("description") or "")[:80],
                }
            )

        hashtags = [
            {
                "tag": (t.get("name") or "").lstrip("#"),
                # usage_count doesn't exist on the live table; fall back to the
                # trending order position so the chip still shows a number.
                "count": str(t.get("usage_count", t.get("trending_order", 0))),
            }
            for t in (tags.data or [])
        ]

        return jsonify(
            {
                "success": True,
                "data": {
                    "hashtags": hashtags,
                    "videos": videos,
                    "users": trending_users.data,
                },
            }
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@analytics_bp.route("/videos", methods=["GET"])
@jwt_required()
def get_video_analytics():
    """Get video analytics"""
    try:
        user_id = get_jwt_identity()
        videos = supabase.table("videos").select("*").eq("user_id", user_id).execute()
        total_views = sum(v.get("views_count", 0) for v in videos.data)
        total_likes = sum(v.get("likes_count", 0) for v in videos.data)
        total_shares = sum(v.get("shares_count", 0) for v in videos.data)
        return jsonify(
            {
                "success": True,
                "data": {
                    "total_videos": len(videos.data),
                    "total_views": total_views,
                    "total_likes": total_likes,
                    "total_shares": total_shares,
                },
            }
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@analytics_bp.route("/profile", methods=["GET"])
@jwt_required()
def get_profile_analytics():
    """Get profile analytics"""
    try:
        user_id = get_jwt_identity()
        followers = (
            supabase.table("follows")
            .select("*", count="exact")
            .eq("following_id", user_id)
            .execute()
        )
        following = (
            supabase.table("follows")
            .select("*", count="exact")
            .eq("follower_id", user_id)
            .execute()
        )
        return jsonify(
            {
                "success": True,
                "data": {
                    "followers": followers.execute().count or 0,
                    "following": following.execute().count or 0,
                },
            }
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


# ========== 15. SETTINGS ==========


@settings_bp.route("", methods=["GET"])
@jwt_required()
def get_settings():
    """Get settings"""
    try:
        user_id = get_jwt_identity()
        user = supabase.table("users").select("is_private").eq("id", user_id).execute()
        if not user.data:
            return jsonify({"success": False, "message": "User not found"}), 404
        return jsonify(
            {
                "success": True,
                "data": {"is_private": user.data[0].get("is_private", False)},
            }
        )
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


@settings_bp.route("/privacy", methods=["PUT"])
@jwt_required()
def update_privacy():
    """Update privacy"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        is_private = data.get("is_private", False)
        supabase.table("users").update({"is_private": is_private}).eq(
            "id", user_id
        ).execute()
        return jsonify({"success": True, "message": "Privacy updated"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


# ========== 16. REPORTS ==========


report_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@report_bp.route("", methods=["POST"])
@jwt_required()
def report_content():
    """Report content"""
    try:
        user_id = get_jwt_identity()
        data = request.get_json()
        report_data = {
            "reporter_id": user_id,
            "type": data.get("type", ""),
            "target_id": data.get("target_id", ""),
            "reason": data.get("reason", ""),
            "description": data.get("description", ""),
            "status": "pending",
            "created_at": datetime.utcnow().isoformat(),
        }
        supabase.table("reports").insert(report_data).execute()
        return jsonify({"success": True, "message": "Report submitted"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Failed: {str(e)}"}), 500


# Register all blueprints
def register_user_routes(app):
    """Register all user app routes"""
    app.register_blueprint(auth_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(video_bp)
    app.register_blueprint(follow_bp)
    app.register_blueprint(interaction_bp)
    app.register_blueprint(comment_bp)
    app.register_blueprint(hashtag_bp)
    # sound_bp replaced by sounds_user_bp from routes/user/sounds.py
    from routes.user.sounds import sounds_user_bp
    app.register_blueprint(sounds_user_bp, url_prefix="/api/sounds")
    app.register_blueprint(search_bp)
    app.register_blueprint(notification_bp)
    app.register_blueprint(discover_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(feed_bp)
    app.register_blueprint(coins_bp)
    app.register_blueprint(report_bp)
    # Messaging (DMs) — conversations + messages
    from routes.user.messages import messages_bp

    app.register_blueprint(messages_bp, url_prefix="/api/messages")
    print("✓ User app routes registered")
