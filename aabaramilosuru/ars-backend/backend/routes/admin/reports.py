"""
ARS Nepal Admin Panel - Admin Report Routes
Reports and appeals management

Blueprint registered at: /api/admin/reports (for reports)
Appeals blueprint registered at: /api/admin/appeals (for appeals)
"""

from flask import Blueprint, request
import datetime

from config.admin_auth import log_admin_action, require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprints
admin_report_bp = Blueprint("admin_reports", __name__)
admin_appeals_bp = Blueprint("admin_appeals", __name__)


@admin_report_bp.route("")
@require_admin_auth
@handle_errors
def get_reports():
    page, per_page, offset = get_pagination_params()
    status = request.args.get("status", "all")
    report_type = request.args.get("type", "all")

    query = supabase.table("reports").select("*", count="exact")

    if status == "pending":
        query = query.eq("status", "pending")
    elif status == "resolved":
        query = query.eq("status", "resolved")
    elif status == "dismissed":
        query = query.eq("status", "dismissed")

    if report_type == "video":
        query = query.not_.is_("reported_video_id", "null")
    elif report_type == "user":
        query = query.not_.is_("reported_user_id", "null")

    total = query.execute().count or 0
    reports_data = (
        query.range(offset, offset + per_page - 1)
        .order("created_at", desc=True)
        .execute()
    )

    log_admin_action(request.admin_id, "view_reports", details={"page": page})

    return paginated(reports_data.data or [], total, page, per_page, key="reports")


@admin_report_bp.route("/<report_id>")
@require_admin_auth
@handle_errors
def get_report(report_id):
    report_data = (
        supabase.table("reports").select("*").eq("id", report_id).execute()
    )

    if not report_data.data:
        return error("Report not found", 404)

    return success(report_data.data[0])


@admin_report_bp.route("/<report_id>/resolve", methods=["POST"])
@require_admin_auth
@handle_errors
def resolve_report(report_id):
    data = request.get_json()
    resolution = data.get("resolution", "")  # dismissed, content_removed, warned
    notes = data.get("notes", "")

    supabase.table("reports").update(
        {
            "status": "resolved",
            "resolution": resolution,
            "resolved_notes": notes,
            "resolved_by": request.admin_id,
            "resolved_at": datetime.datetime.now().isoformat(),
        }
    ).eq("id", report_id).execute()

    log_admin_action(
        request.admin_id,
        "resolve_report",
        target_id=report_id,
        target_type="report",
        details={"resolution": resolution, "notes": notes},
    )

    return success(message="Report resolved successfully")


@admin_report_bp.route("/stats")
@require_admin_auth
@handle_errors
def get_reports_stats():
    total = len(
        supabase.table("reports").select("id", count="exact").execute().data or []
    )
    pending = len(
        supabase.table("reports")
        .select("id", count="exact")
        .eq("status", "pending")
        .execute()
        .data
        or []
    )
    resolved = len(
        supabase.table("reports")
        .select("id", count="exact")
        .eq("status", "resolved")
        .execute()
        .data
        or []
    )
    dismissed = len(
        supabase.table("reports")
        .select("id", count="exact")
        .eq("status", "dismissed")
        .execute()
        .data
        or []
    )

    return success({
        "total": total,
        "pending": pending,
        "resolved": resolved,
        "dismissed": dismissed,
    })


# ===================== APPEALS =====================


@admin_appeals_bp.route("")
@require_admin_auth
@handle_errors
def get_appeals():
    page, per_page, offset = get_pagination_params()
    status = request.args.get("status", "all")

    query = supabase.table("user_appeals").select("*", count="exact")

    if status == "pending":
        query = query.eq("status", "pending")
    elif status == "approved":
        query = query.eq("status", "approved")
    elif status == "rejected":
        query = query.eq("status", "rejected")

    total = query.execute().count or 0
    appeals_data = (
        query.range(offset, offset + per_page - 1)
        .order("created_at", desc=True)
        .execute()
    )

    return paginated(appeals_data.data or [], total, page, per_page, key="appeals")


@admin_appeals_bp.route("/<appeal_id>/approve", methods=["POST"])
@require_admin_auth
@handle_errors
def approve_appeal(appeal_id):
    data = request.get_json()
    notes = data.get("notes", "")

    # Get appeal to find user
    appeal_data = (
        supabase.table("user_appeals").select("*").eq("id", appeal_id).execute()
    )
    if not appeal_data.data:
        return error("Appeal not found", 404)

    user_id = appeal_data.data[0].get("user_id")

    # Unban the user
    if user_id:
        supabase.table("users").update(
            {
                "is_banned": False,
                "ban_reason": None,
                "banned_at": None,
                "banned_by": None,
            }
        ).eq("id", user_id).execute()

    # Update appeal status
    supabase.table("user_appeals").update(
        {
            "status": "approved",
            "notes": notes,
            "reviewed_by": request.admin_id,
            "reviewed_at": datetime.datetime.now().isoformat(),
        }
    ).eq("id", appeal_id).execute()

    log_admin_action(
        request.admin_id,
        "approve_appeal",
        target_id=appeal_id,
        target_type="appeal",
        details={"user_id": user_id},
    )

    return success(message="Appeal approved successfully")


@admin_appeals_bp.route("/<appeal_id>/reject", methods=["POST"])
@require_admin_auth
@handle_errors
def reject_appeal(appeal_id):
    data = request.get_json()
    notes = data.get("notes", "")

    supabase.table("user_appeals").update(
        {
            "status": "rejected",
            "notes": notes,
            "reviewed_by": request.admin_id,
            "reviewed_at": datetime.datetime.now().isoformat(),
        }
    ).eq("id", appeal_id).execute()

    log_admin_action(
        request.admin_id, "reject_appeal", target_id=appeal_id, target_type="appeal"
    )

    return success(message="Appeal rejected")
