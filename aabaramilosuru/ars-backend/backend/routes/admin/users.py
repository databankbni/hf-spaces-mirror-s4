"""
ARS Nepal Admin Panel - Admin User Management Routes
User CRUD, ban, unban, verify, delete, stats
"""

from flask import Blueprint, request
import datetime

from config.admin_auth import log_admin_action, require_admin_auth
from config.database import supabase, supabase_service
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprint
admin_user_mgmt_bp = Blueprint("admin_user_management", __name__)


@admin_user_mgmt_bp.route("")
@require_admin_auth
@handle_errors
def get_users():
    page, per_page, offset = get_pagination_params()
    search = request.args.get("search", "")
    status = request.args.get("status", "all")
    role = request.args.get("role", "all")

    # Build query
    query = supabase.table("users").select("*", count="exact")

    if search:
        query = query.or_(f"username.ilike.%{search}%,email.ilike.%{search}%")

    if status == "active":
        query = query.eq("is_banned", False)
    elif status == "banned":
        query = query.eq("is_banned", True)
    elif status == "verified":
        query = query.eq("is_verified", True)

    if role == "user":
        query = query.eq("role", "user")
    elif role == "creator":
        query = query.eq("role", "creator")
    elif role == "admin":
        query = query.eq("role", "admin")

    # Get total count
    total = query.execute().count or 0

    # Get paginated data
    users_data = (
        query.range(offset, offset + per_page - 1)
        .order("created_at", desc=True)
        .execute()
    )

    # Map database fields to frontend-expected fields
    mapped_users = []
    for u in (users_data.data or []):
        mapped_users.append({
            "id": u.get("id"),
            "name": u.get("display_name") or u.get("username") or "Unknown",
            "username": u.get("username", ""),
            "email": u.get("email", ""),
            "role": u.get("role", "user"),
            "followers": u.get("followers_count", 0),
            "videos": u.get("videos_count", 0),
            "joined": u.get("created_at"),
            "status": "banned" if u.get("is_banned") else ("verified" if u.get("is_verified") else "active"),
            "is_verified": bool(u.get("is_verified", False)),
            "avatar": u.get("avatar_medium_url") or u.get("profile_pic") or u.get("avatar_small_url"),
            "isOnline": False,
            "bio": u.get("bio"),
            "country": u.get("country"),
            "coins_balance": u.get("coins_balance", 0),
            "gold_coins": u.get("gold_coins", 0),
            "silver_coins": u.get("silver_coins", 0),
            "following": u.get("following_count", 0),
            "likes": u.get("likes_count", 0),
        })

    log_admin_action(
        request.admin_id, "view_users", details={"page": page, "search": search}
    )

    return paginated(mapped_users, total, page, per_page, key="users")


@admin_user_mgmt_bp.route("/<user_id>")
@require_admin_auth
@handle_errors
def get_user(user_id):
    user_data = supabase.table("users").select("*").eq("id", user_id).execute()

    if not user_data.data:
        return error("User not found", 404)

    # Get user's videos
    videos_data = (
        supabase.table("videos")
        .select("*")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .limit(20)
        .execute()
    )

    log_admin_action(request.admin_id, "view_user", details={"user_id": user_id})

    return success({
        "user": user_data.data[0],
        "videos": videos_data.data or [],
    })


@admin_user_mgmt_bp.route("/<user_id>", methods=["PUT"])
@require_admin_auth
@handle_errors
def update_user(user_id):
    """Update user"""
    data = request.get_json()

    # Check if user exists
    user_data = supabase.table("users").select("*").eq("id", user_id).execute()

    if not user_data.data:
        return error("User not found", 404)

    # Build update data
    update_data = {}
    allowed_fields = [
        "username",
        "display_name",
        "email",
        "bio",
        "country",
        "phone",
    ]

    for field in allowed_fields:
        if field in data:
            update_data[field] = data[field]

    if not update_data:
        return error("No valid fields to update", 400)

    # Update user in Supabase
    result = supabase.table("users").update(update_data).eq("id", user_id).execute()

    log_admin_action(
        request.admin_id,
        "update_user",
        details={"user_id": user_id, "fields": list(update_data.keys())},
    )

    return success(result.data[0])


@admin_user_mgmt_bp.route("/<user_id>/videos")
@require_admin_auth
@handle_errors
def get_user_videos(user_id):
    page, per_page, offset = get_pagination_params(default_per_page=12)

    videos_data = (
        supabase.table("videos")
        .select("*", count="exact")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .range(offset, offset + per_page - 1)
        .execute()
    )

    total = videos_data.count or 0

    return paginated(videos_data.data or [], total, page, per_page, key="videos")


@admin_user_mgmt_bp.route("/<user_id>/ban", methods=["POST"])
@require_admin_auth
@handle_errors
def ban_user(user_id):
    data = request.get_json()
    reason = data.get("reason", "")
    duration = data.get("duration", "permanent")

    # Calculate ban expiry
    ban_expiry = None
    if duration != "permanent":
        days = int(duration) if duration.isdigit() else 30
        ban_expiry = (
            datetime.datetime.now() + datetime.timedelta(days=days)
        ).isoformat()

    supabase.table("users").update(
        {
            "is_banned": True,
            "ban_reason": reason,
            "ban_duration": duration,
            "ban_expiry": ban_expiry,
            "banned_at": datetime.datetime.now().isoformat(),
            "banned_by": request.admin_id,
        }
    ).eq("id", user_id).execute()

    log_admin_action(
        request.admin_id,
        "ban_user",
        target_id=user_id,
        target_type="user",
        details={"reason": reason},
    )

    return success(message="User banned successfully")


@admin_user_mgmt_bp.route("/<user_id>/unban", methods=["POST"])
@require_admin_auth
@handle_errors
def unban_user(user_id):
    supabase.table("users").update(
        {
            "is_banned": False,
            "ban_reason": None,
            "banned_at": None,
            "banned_by": None,
        }
    ).eq("id", user_id).execute()

    log_admin_action(
        request.admin_id, "unban_user", target_id=user_id, target_type="user"
    )

    return success(message="User unbanned successfully")


@admin_user_mgmt_bp.route("/<user_id>/verify", methods=["POST"])
@require_admin_auth
@handle_errors
def verify_user(user_id):
    supabase.table("users").update(
        {"is_verified": True, "verified_at": datetime.datetime.now().isoformat()}
    ).eq("id", user_id).execute()

    log_admin_action(
        request.admin_id, "verify_user", target_id=user_id, target_type="user"
    )

    return success(message="User verified successfully")


@admin_user_mgmt_bp.route("/<user_id>/unverify", methods=["POST"])
@require_admin_auth
@handle_errors
def unverify_user(user_id):
    supabase.table("users").update({"is_verified": False, "verified_at": None}).eq(
        "id", user_id
    ).execute()

    log_admin_action(
        request.admin_id, "unverify_user", target_id=user_id, target_type="user"
    )

    return success(message="User unverified successfully")


@admin_user_mgmt_bp.route("/<user_id>", methods=["DELETE"])
@require_admin_auth
@handle_errors
def delete_user(user_id):
    # Delete all user files from R2 storage first
    try:
        from services.r2_service import R2Service
        from utils.r2_path_helper import R2PathHelper
        r2 = R2Service()
        # Delete entire user folder (videos, avatars, everything)
        user_base = R2PathHelper.user_base_path(user_id)
        r2.delete_folder(user_base + "/")
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"R2 cleanup failed for user {user_id}: {e}")
    
    # Delete user's videos from database
    supabase_service.table("videos").delete().eq("user_id", user_id).execute()
    
    # Delete user from database using service key (bypasses RLS)
    supabase_service.table("users").delete().eq("id", user_id).execute()

    log_admin_action(
        request.admin_id, "delete_user", target_id=user_id, target_type="user"
    )

    return success(message="User deleted successfully")


@admin_user_mgmt_bp.route("/stats")
@require_admin_auth
@handle_errors
def get_users_stats():
    total = len(
        supabase.table("users").select("id", count="exact").execute().data or []
    )
    active = len(
        supabase.table("users")
        .select("id", count="exact")
        .eq("is_banned", False)
        .execute()
        .data
        or []
    )
    banned = len(
        supabase.table("users")
        .select("id", count="exact")
        .eq("is_banned", True)
        .execute()
        .data
        or []
    )
    verified = len(
        supabase.table("users")
        .select("id", count="exact")
        .eq("is_verified", True)
        .execute()
        .data
        or []
    )

    return success({
        "total": total,
        "active": active,
        "banned": banned,
        "verified": verified,
    })
