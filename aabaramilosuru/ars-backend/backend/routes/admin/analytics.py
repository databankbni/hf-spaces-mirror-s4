"""
ARS Nepal Admin Panel - Admin Analytics Routes
Analytics, demographics, growth data
"""

from flask import Blueprint, request
import datetime

from config.admin_auth import log_admin_action, require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors
from routes.admin.dashboard import get_daily_growth

# Create blueprint
admin_analytics_bp = Blueprint("admin_analytics", __name__)


@admin_analytics_bp.route("")
@require_admin_auth
@handle_errors
def get_analytics():
    period = request.args.get("period", "daily")

    # Get stats
    total_users = len(
        supabase.table("users").select("id", count="exact").execute().data or []
    )
    total_videos = len(
        supabase.table("videos").select("id", count="exact").execute().data or []
    )
    total_views = 0  # Would need to sum from videos

    # Get growth data (shared helper from dashboard)
    days = 7 if period == "daily" else 30 if period == "weekly" else 365
    user_growth_labels, user_growth_data = get_daily_growth(
        supabase, "users", "created_at", days=days
    )

    # Get video uploads
    video_uploads_labels, video_uploads_data = get_daily_growth(
        supabase, "videos", "created_at", days=days
    )

    # Get top videos
    top_videos = (
        supabase.table("videos")
        .select("*")
        .order("views_count", desc=True)
        .limit(5)
        .execute()
    )

    # Get top creators
    top_creators = (
        supabase.table("users")
        .select("*")
        .eq("role", "creator")
        .order("followers_count", desc=True)
        .limit(5)
        .execute()
    )

    log_admin_action(request.admin_id, "view_analytics", details={"period": period})

    return success({
        "stats": {
            "total_users": total_users,
            "total_videos": total_videos,
            "total_views": total_views,
            "active_users": total_users,  # Simplified
        },
        "user_growth": {
            "labels": user_growth_labels,
            "data": user_growth_data,
        },
        "video_uploads": {
            "labels": video_uploads_labels,
            "data": video_uploads_data,
        },
        "top_videos": top_videos.data or [],
        "top_creators": top_creators.data or [],
    })


@admin_analytics_bp.route("/demographics")
@require_admin_auth
@handle_errors
def get_demographics():
    # Get age distribution (simplified)
    age_groups = {"13-17": 0, "18-24": 0, "25-34": 0, "35-44": 0, "45+": 0}

    # Get gender distribution (simplified)
    gender_dist = {"male": 0, "female": 0, "other": 0}

    # Get country distribution
    users_data = supabase.table("users").select("country").execute()
    country_counts = {}
    for user in users_data.data or []:
        country = user.get("country", "Unknown")
        country_counts[country] = country_counts.get(country, 0) + 1

    # Sort by count
    countries = sorted(country_counts.items(), key=lambda x: x[1], reverse=True)[
        :10
    ]

    return success({
        "age_groups": age_groups,
        "gender": gender_dist,
        "countries": [{"country": c[0], "count": c[1]} for c in countries],
    })
