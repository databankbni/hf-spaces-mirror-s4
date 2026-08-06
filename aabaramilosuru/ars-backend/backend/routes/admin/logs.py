"""
ARS Nepal Admin Panel - Logs Routes
Admin logs / audit trail endpoints
"""

from flask import Blueprint, request
from datetime import datetime, timedelta

from config.admin_auth import require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprint
logs_bp = Blueprint("logs", __name__)


@logs_bp.route("", methods=["GET"])
@require_admin_auth
@handle_errors
def get_logs():
    """Get admin logs with pagination and filters"""
    page, per_page, offset = get_pagination_params()
    action = request.args.get("action", "all")
    admin_id = request.args.get("admin", "")
    search = request.args.get("search", "").strip()

    per_page = min(per_page, 100)

    query = supabase.table("admin_logs").select("*", count="exact")

    # Action filter
    if action != "all" and action != "":
        query = query.eq("action", action)

    # Admin filter
    if admin_id:
        query = query.eq("admin_id", admin_id)

    # Search filter
    if search:
        query = query.or_(f"action.ilike.%{search}%,target.ilike.%{search}%")

    query = query.order("created_at", desc=True).range(
        offset, offset + per_page - 1
    )

    result = query.execute()
    logs = result.data or []
    total = result.count or 0

    # Get admin details
    admin_ids = list(set([l.get("admin_id") for l in logs if l.get("admin_id")]))
    admins_data = {}
    if admin_ids:
        admins_result = (
            supabase.table("admins")
            .select("id,name,avatar_url")
            .in_("id", admin_ids)
            .execute()
        )
        for admin in admins_result.data or []:
            admins_data[admin["id"]] = admin

    formatted = []
    for log in logs:
        admin = admins_data.get(log.get("admin_id"), {})
        formatted.append(
            {
                "id": log.get("id"),
                "admin_id": log.get("admin_id"),
                "admin_name": admin.get("name", "Unknown"),
                "admin_avatar": admin.get("avatar_url"),
                "action": log.get("action"),
                "target": log.get("target"),
                "old_value": log.get("old_value"),
                "new_value": log.get("new_value"),
                "ip_address": log.get("ip_address"),
                "details": log.get("details"),
                "created_at": log.get("created_at"),
            }
        )

    return paginated(formatted, total, page, per_page, key="logs")


@logs_bp.route("/<log_id>/details", methods=["GET"])
@require_admin_auth
@handle_errors
def get_log_details(log_id):
    """Get detailed info about a log entry"""
    result = supabase.table("admin_logs").select("*").eq("id", log_id).execute()

    if not result.data:
        return error("Log not found", 404)

    log = result.data[0]

    # Get admin info
    admin_result = (
        supabase.table("admins")
        .select("id,name,email,avatar_url")
        .eq("id", log.get("admin_id"))
        .execute()
    )
    admin = admin_result.data[0] if admin_result.data else {}

    return success({
        "log": log,
        "admin": admin,
    })


@logs_bp.route("/export", methods=["GET"])
@require_admin_auth
@handle_errors
def export_logs():
    """Export logs as CSV"""
    action = request.args.get("action", "all")
    admin_id = request.args.get("admin", "")

    query = supabase.table("admin_logs").select("*")

    if action != "all" and action != "":
        query = query.eq("action", action)
    if admin_id:
        query = query.eq("admin_id", admin_id)

    query = query.order("created_at", desc=True).limit(1000)
    result = query.execute()

    # Convert to CSV format
    csv_data = "Date,Admin,Action,Target,Old Value,New Value,IP Address\n"
    for log in result.data or []:
        csv_data += f'"{log.get("created_at")}","{log.get("admin_id")}","{log.get("action")}","{log.get("target")}","{log.get("old_value", "")}","{log.get("new_value", "")}","{log.get("ip_address", "")}"\n'

    return success({
        "data": csv_data,
        "filename": f"admin_logs_{datetime.utcnow().date()}.csv",
    })


@logs_bp.route("/stats", methods=["GET"])
@require_admin_auth
@handle_errors
def get_log_stats():
    """Get log statistics"""
    today = datetime.utcnow().date().isoformat()

    # Total actions today
    actions_today = (
        supabase.table("admin_logs")
        .select("id", count="exact")
        .gte("created_at", today)
        .execute()
    )
    total_actions_today = actions_today.count or 0

    # Bans today
    bans_today = (
        supabase.table("admin_logs")
        .select("id", count="exact")
        .gte("created_at", today)
        .eq("action", "ban_user")
        .execute()
    )
    total_bans_today = bans_today.count or 0

    # Deletions today
    deletions_today = (
        supabase.table("admin_logs")
        .select("id", count="exact")
        .gte("created_at", today)
        .eq("action", "delete")
        .execute()
    )
    total_deletions_today = deletions_today.count or 0

    # Settings changes today
    settings_today = (
        supabase.table("admin_logs")
        .select("id", count="exact")
        .gte("created_at", today)
        .eq("action", "update_settings")
        .execute()
    )
    total_settings_today = settings_today.count or 0

    return success({
        "actions_today": total_actions_today,
        "bans_today": total_bans_today,
        "deletions_today": total_deletions_today,
        "settings_today": total_settings_today,
    })
