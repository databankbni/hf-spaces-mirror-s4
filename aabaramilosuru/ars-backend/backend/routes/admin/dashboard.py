"""
ARS Nepal Admin Panel - Admin Dashboard Routes
Dashboard stats, charts, recent activity
"""

from flask import Blueprint, request
import datetime

from config.admin_auth import log_admin_action, require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprint
admin_dashboard_bp = Blueprint("admin_dashboard", __name__)


def get_daily_growth(supabase_client, table, date_col, days=7):
    """
    Helper: Get daily growth data for a table.
    Returns (labels, counts) for the last `days` days.
    Shared between dashboard and analytics routes.
    """
    labels = []
    data = []
    for i in range(days - 1, -1, -1):
        date = (datetime.datetime.now() - datetime.timedelta(days=i)).strftime("%Y-%m-%d")
        labels.append(date)
        count = len(
            supabase_client.table(table)
            .select("id", count="exact")
            .gte(date_col, f"{date}T00:00:00")
            .lt(date_col, f"{date}T23:59:59")
            .execute()
            .data
            or []
        )
        data.append(count)
    return labels, data


@admin_dashboard_bp.route("")
@require_admin_auth
@handle_errors
def get_dashboard():
    period = request.args.get("period", "daily")

    # Get total counts
    total_users = len(
        supabase.table("users").select("id", count="exact").execute().data or []
    )
    total_videos = len(
        supabase.table("videos").select("id", count="exact").execute().data or []
    )
    pending_reports = len(
        supabase.table("reports")
        .select("id", count="exact")
        .eq("status", "pending")
        .execute()
        .data
        or []
    )

    # Get today's new users
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    new_today = len(
        supabase.table("users")
        .select("id", count="exact")
        .gte("created_at", f"{today}T00:00:00")
        .execute()
        .data
        or []
    )

    # Get active users today (users who logged in today)
    active_today = new_today  # Use new_today as approximation

    # Get user growth data (last 7 days)
    user_growth_labels, user_growth_data = get_daily_growth(
        supabase, "users", "created_at", days=7
    )

    # Get video uploads data (last 7 days)
    video_uploads_labels, video_uploads_data = get_daily_growth(
        supabase, "videos", "created_at", days=7
    )

    # Get recent users
    recent_users = (
        supabase.table("users")
        .select("*")
        .order("created_at", desc=True)
        .limit(5)
        .execute()
    )

    # Get top videos - order by created_at to avoid missing views_count column
    top_videos = (
        supabase.table("videos")
        .select("*")
        .order("created_at", desc=True)
        .limit(5)
        .execute()
    )

    # Get pending reports
    pending_reports_list = (
        supabase.table("reports")
        .select("*")
        .eq("status", "pending")
        .limit(5)
        .execute()
    )

    log_admin_action(request.admin_id, "view_dashboard")

    return success({
        "stats": {
            "total_users": total_users,
            "new_today": new_today,
            "active_today": active_today,
            "total_videos": total_videos,
            "pending_reports": pending_reports,
        },
        "chart_data": {
            "user_growth": {
                "labels": user_growth_labels,
                "data": user_growth_data,
            },
            "video_uploads": {
                "labels": video_uploads_labels,
                "data": video_uploads_data,
            },
        },
        "recent_users": recent_users.data or [],
        "top_videos": top_videos.data or [],
        "pending_reports_list": pending_reports_list.data or [],
    })
