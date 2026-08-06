"""
ARS Nepal Admin Panel - Livestream Routes
Live streams management endpoints
"""

from flask import Blueprint, request
from datetime import datetime, timedelta

from config.admin_auth import require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprint
livestream_bp = Blueprint("livestreams", __name__)


@livestream_bp.route("/active", methods=["GET"])
@require_admin_auth
@handle_errors
def get_active_streams():
    """Get currently active live streams"""
    result = (
        supabase.table("live_streams").select("*").eq("status", "live").execute()
    )

    # Get creator details
    user_ids = list(
        set([s.get("user_id") for s in result.data or [] if s.get("user_id")])
    )
    users_data = {}
    if user_ids:
        users_result = (
            supabase.table("users")
            .select("id,username,avatar_url")
            .in_("id", user_ids)
            .execute()
        )
        for user in users_result.data or []:
            users_data[user["id"]] = user

    formatted = []
    for s in result.data or []:
        user = users_data.get(s.get("user_id"), {})
        # Calculate duration
        started_at = s.get("started_at")
        duration = "0m"
        if started_at:
            try:
                start_time = datetime.fromisoformat(
                    started_at.replace("Z", "+00:00")
                )
                duration_seconds = (
                    datetime.utcnow() - start_time.replace(tzinfo=None)
                ).seconds
                hours = duration_seconds // 3600
                minutes = (duration_seconds % 3600) // 60
                duration = f"{hours}h {minutes}m" if hours > 0 else f"{minutes}m"
            except:
                pass

        formatted.append(
            {
                "id": s.get("id"),
                "user_id": s.get("user_id"),
                "username": user.get("username", "Unknown"),
                "avatar_url": user.get("avatar_url"),
                "title": s.get("title"),
                "viewer_count": s.get("viewer_count", 0),
                "coins_earned": s.get("coins_earned", 0),
                "started_at": s.get("started_at"),
                "duration": duration,
            }
        )

    return success(formatted)


@livestream_bp.route("/history", methods=["GET"])
@require_admin_auth
@handle_errors
def get_stream_history():
    """Get stream history with pagination"""
    page, per_page, offset = get_pagination_params()

    per_page = min(per_page, 100)

    query = supabase.table("live_streams").select("*", count="exact")
    query = query.order("ended_at", desc=True).range(offset, offset + per_page - 1)

    result = query.execute()
    streams = result.data or []
    total = result.count or 0

    # Get creator details
    user_ids = list(set([s.get("user_id") for s in streams if s.get("user_id")]))
    users_data = {}
    if user_ids:
        users_result = (
            supabase.table("users")
            .select("id,username,avatar_url")
            .in_("id", user_ids)
            .execute()
        )
        for user in users_result.data or []:
            users_data[user["id"]] = user

    formatted = []
    for s in streams:
        user = users_data.get(s.get("user_id"), {})
        formatted.append(
            {
                "id": s.get("id"),
                "user_id": s.get("user_id"),
                "username": user.get("username", "Unknown"),
                "avatar_url": user.get("avatar_url"),
                "title": s.get("title"),
                "duration": s.get("duration", "0m"),
                "max_viewers": s.get("max_viewers", 0),
                "total_viewers": s.get("total_viewers", 0),
                "coins_earned": s.get("coins_earned", 0),
                "status": s.get("status"),
                "started_at": s.get("started_at"),
                "ended_at": s.get("ended_at"),
            }
        )

    return paginated(formatted, total, page, per_page, key="streams")


@livestream_bp.route("/<stream_id>/force-stop", methods=["POST"])
@require_admin_auth
@handle_errors
def force_stop_stream(stream_id):
    """Force stop a live stream"""
    result = (
        supabase.table("live_streams")
        .update(
            {
                "status": "stopped",
                "ended_at": datetime.utcnow().isoformat(),
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", stream_id)
        .execute()
    )

    if result.data:
        return success(message="Stream stopped successfully")
    else:
        return error("Stream not found", 404)


@livestream_bp.route("/<stream_id>/details", methods=["GET"])
@require_admin_auth
@handle_errors
def get_stream_details(stream_id):
    """Get detailed info about a stream"""
    result = (
        supabase.table("live_streams").select("*").eq("id", stream_id).execute()
    )

    if not result.data:
        return error("Stream not found", 404)

    stream = result.data[0]

    # Get creator info
    user_result = (
        supabase.table("users")
        .select("id,username,avatar_url,email")
        .eq("id", stream.get("user_id"))
        .execute()
    )
    user = user_result.data[0] if user_result.data else {}

    return success({
        "stream": stream,
        "creator": user,
    })


@livestream_bp.route("/stats", methods=["GET"])
@require_admin_auth
@handle_errors
def get_stream_stats():
    """Get livestream statistics"""
    # Currently live
    live_result = (
        supabase.table("live_streams")
        .select("id", count="exact")
        .eq("status", "live")
        .execute()
    )
    currently_live = live_result.count or 0

    # Streams today
    today = datetime.utcnow().date().isoformat()
    streams_today = (
        supabase.table("live_streams")
        .select("id", count="exact")
        .gte("created_at", today)
        .execute()
    )
    total_streams_today = streams_today.count or 0

    # Total viewers now
    viewers_result = (
        supabase.table("live_streams")
        .select("viewer_count")
        .eq("status", "live")
        .execute()
    )
    total_viewers_now = sum(
        r.get("viewer_count", 0) for r in viewers_result.data or []
    )

    # Coins earned today
    coins_result = supabase.table("live_streams").select("coins_earned").execute()
    coins_today = sum(r.get("coins_earned", 0) for r in coins_result.data or [])

    return success({
        "currently_live": currently_live,
        "streams_today": total_streams_today,
        "viewers_now": total_viewers_now,
        "coins_earned_today": coins_today,
    })
