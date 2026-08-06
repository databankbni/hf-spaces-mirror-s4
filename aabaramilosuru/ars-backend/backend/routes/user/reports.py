"""
ARS Nepal Admin Panel - Report Routes
Report management endpoints for content moderation
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from datetime import datetime

from models.report import Report
from models.user import User
from models.video import Video
from utils.response import success, error, paginated, get_pagination_params, handle_errors
from config.database import db_session

# Create blueprint
report_bp = Blueprint("reports", __name__)


@report_bp.route("", methods=["GET"])
@jwt_required()
@handle_errors
def get_reports():
    """Get all reports with pagination and filters"""
    page, per_page, offset = get_pagination_params()
    status = request.args.get(
        "status", "all"
    )  # all, pending, reviewing, resolved, dismissed
    report_type = request.args.get("type", "all")  # all, video, user, comment

    per_page = min(per_page, 100)

    query = db_session.query(Report)

    if status != "all":
        query = query.filter(Report.status == status)

    if report_type != "all":
        query = query.filter(Report.report_type == report_type)

    query = query.order_by(Report.created_at.desc())

    total = query.count()

    offset = (page - 1) * per_page
    reports = query.offset(offset).limit(per_page).all()

    return paginated(
        items=[report.to_dict() for report in reports],
        total=total,
        page=page,
        per_page=per_page,
        key="reports",
    )


@report_bp.route("/<int:report_id>", methods=["GET"])
@jwt_required()
@handle_errors
def get_report(report_id):
    """Get report by ID"""
    report = db_session.query(Report).get(report_id)

    if not report:
        return error("Report not found", 404)

    return success(report.to_dict(include_details=True))


@report_bp.route("/<int:report_id>/resolve", methods=["POST"])
@jwt_required()
@handle_errors
def resolve_report(report_id):
    """Resolve a report"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    report = db_session.query(Report).get(report_id)

    if not report:
        return error("Report not found", 404)

    data = request.get_json()
    resolution = data.get(
        "resolution"
    )  # content_removed, user_banned, warning_issued, dismissed
    notes = data.get("notes", "")

    if resolution not in [
        "content_removed",
        "user_banned",
        "warning_issued",
        "dismissed",
    ]:
        return error("Invalid resolution", 400)

    report.status = "resolved"
    report.resolution = resolution
    report.resolution_notes = notes
    report.resolved_by = int(get_jwt_identity())
    report.resolved_at = datetime.utcnow()

    # Execute resolution actions
    if resolution == "content_removed" and report.reported_video_id:
        video = db_session.query(Video).get(report.reported_video_id)
        if video:
            video.status = "removed"
            video.deleted_at = datetime.utcnow()

    elif resolution == "user_banned" and report.reported_user_id:
        user = db_session.query(User).get(report.reported_user_id)
        if user:
            user.is_banned = True
            user.ban_reason = f"Banned via report #{report.id}: {report.reason}"
            user.banned_at = datetime.utcnow()
            user.banned_by = int(get_jwt_identity())

    elif resolution == "warning_issued" and report.reported_user_id:
        user = db_session.query(User).get(report.reported_user_id)
        if user:
            # Log warning (in production, would send notification)
            pass

    db_session.commit()

    return success({"message": "Report resolved successfully", "report": report.to_dict()})


@report_bp.route("/<int:report_id>/assign", methods=["POST"])
@jwt_required()
@handle_errors
def assign_report(report_id):
    """Assign report to moderator"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    report = db_session.query(Report).get(report_id)

    if not report:
        return error("Report not found", 404)

    data = request.get_json()
    moderator_id = data.get("moderator_id")

    if not moderator_id:
        return error("Moderator ID required", 400)

    moderator = db_session.query(User).get(moderator_id)
    if not moderator or moderator.role not in ["admin", "super_admin"]:
        return error("Invalid moderator", 400)

    report.assigned_moderator_id = moderator_id
    report.status = "reviewing"

    db_session.commit()

    return success({"message": "Report assigned successfully", "report": report.to_dict()})


@report_bp.route("/stats", methods=["GET"])
@jwt_required()
@handle_errors
def get_report_stats():
    """Get report statistics"""
    total = db_session.query(Report).count()
    pending = db_session.query(Report).filter(Report.status == "pending").count()
    reviewing = (
        db_session.query(Report).filter(Report.status == "reviewing").count()
    )
    resolved = db_session.query(Report).filter(Report.status == "resolved").count()
    dismissed = (
        db_session.query(Report).filter(Report.status == "dismissed").count()
    )

    # By type
    video_reports = (
        db_session.query(Report).filter(Report.report_type == "video").count()
    )
    user_reports = (
        db_session.query(Report).filter(Report.report_type == "user").count()
    )
    comment_reports = (
        db_session.query(Report).filter(Report.report_type == "comment").count()
    )

    return success({
        "total": total,
        "pending": pending,
        "reviewing": reviewing,
        "resolved": resolved,
        "dismissed": dismissed,
        "by_type": {
            "video": video_reports,
            "user": user_reports,
            "comment": comment_reports,
        },
    })
