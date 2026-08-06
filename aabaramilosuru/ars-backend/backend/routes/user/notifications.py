"""
ARS Nepal Admin Panel - Notification Routes (Supabase)
Notification management endpoints for broadcasting and sending notifications

Migrated from SQLAlchemy to Supabase client for consistency.
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from datetime import datetime

from utils.response import success, error, paginated, get_pagination_params, handle_errors
from config.database import supabase

# Create blueprint
notification_bp = Blueprint("notifications", __name__)


@notification_bp.route("/send", methods=["POST"])
@jwt_required()
@handle_errors
def send_notification():
    """Send notification to users"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    data = request.get_json()

    title = data.get("title", "").strip()
    message = data.get("message", "").strip()
    target_type = data.get("target_type", "all")

    if not title or not message:
        return error("Title and message are required", 400)

    if target_type not in ["all", "specific", "group"]:
        return error("Invalid target type", 400)

    admin_id = int(get_jwt_identity())

    schedule = data.get("schedule", False)
    scheduled_at = None
    if schedule:
        scheduled_str = data.get("scheduled_at")
        if scheduled_str:
            try:
                scheduled_at = datetime.fromisoformat(
                    scheduled_str.replace("Z", "+00:00")
                )
            except:
                return error("Invalid scheduled date format", 400)

    # Count target users
    if target_type == "all":
        users_result = (
            supabase.table("users")
            .select("id", count="exact")
            .eq("is_banned", False)
            .execute()
        )
        target_count = users_result.count or 0
    elif target_type == "specific":
        target_count = 1 if data.get("target_user_id") else 0
    else:
        target_group = data.get("target_group", "")
        query = supabase.table("users").select("id", count="exact")
        if target_group == "verified":
            query = query.eq("is_verified", True)
        elif target_group == "creators":
            query = query.eq("role", "creator")
        elif target_group == "admins":
            query = query.in_("role", ["admin", "super_admin"])
        target_count = query.execute().count or 0

    # Create notification in Supabase
    notification_data = {
        "sender_id": admin_id,
        "target_type": target_type,
        "target_user_id": data.get("target_user_id"),
        "target_group": data.get("target_group"),
        "title": title,
        "message": message,
        "image_url": data.get("image_url"),
        "action_url": data.get("action_url"),
        "priority": data.get("priority", "normal"),
        "status": "scheduled" if scheduled_at else "sent",
        "sent_count": target_count if not schedule else 0,
        "scheduled_at": scheduled_at.isoformat() if scheduled_at else None,
        "sent_at": datetime.utcnow().isoformat() if not schedule else None,
    }

    result = supabase.table("notifications").insert(notification_data).execute()

    return success({
        "message": "Notification sent successfully",
        "notification": result.data[0] if result.data else notification_data,
    })


@notification_bp.route("", methods=["GET"])
@jwt_required()
@handle_errors
def get_notifications():
    """Get all notifications with pagination"""
    page, per_page, offset = get_pagination_params()
    per_page = min(per_page, 100)

    result = (
        supabase.table("notifications")
        .select("*", count="exact")
        .order("created_at", desc=True)
        .range(offset, offset + per_page - 1)
        .execute()
    )

    total = result.count or 0
    notifications = result.data or []

    return paginated(notifications, total, page, per_page, key="notifications")


@notification_bp.route("/<notification_id>", methods=["GET"])
@jwt_required()
@handle_errors
def get_notification(notification_id):
    """Get notification by ID"""
    result = (
        supabase.table("notifications")
        .select("*")
        .eq("id", notification_id)
        .execute()
    )

    if not result.data:
        return error("Notification not found", 404)

    return success(result.data[0])


@notification_bp.route("/<notification_id>", methods=["DELETE"])
@jwt_required()
@handle_errors
def delete_notification(notification_id):
    """Delete a notification"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    result = supabase.table("notifications").delete().eq("id", notification_id).execute()

    if not result.data:
        return error("Notification not found", 404)

    return success({"message": "Notification deleted successfully"})


@notification_bp.route("/<notification_id>/resend", methods=["POST"])
@jwt_required()
@handle_errors
def resend_notification(notification_id):
    """Resend a notification"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    result = (
        supabase.table("notifications")
        .update({
            "status": "sent",
            "sent_at": datetime.utcnow().isoformat(),
            "sent_count": 0,
            "failed_count": 0,
        })
        .eq("id", notification_id)
        .execute()
    )

    if not result.data:
        return error("Notification not found", 404)

    return success({
        "message": "Notification resent successfully",
        "notification": result.data[0],
    })


@notification_bp.route("/groups", methods=["GET"])
@jwt_required()
@handle_errors
def get_notification_groups():
    """Get available notification target groups with counts"""
    # Use Supabase for counts too
    total = supabase.table("users").select("id", count="exact").eq("is_banned", False).execute().count or 0
    verified = supabase.table("users").select("id", count="exact").eq("is_verified", True).eq("is_banned", False).execute().count or 0
    creators = supabase.table("users").select("id", count="exact").eq("role", "creator").execute().count or 0
    admins = supabase.table("users").select("id", count="exact").in_("role", ["admin", "super_admin"]).execute().count or 0

    return success({
        "groups": {
            "all": total,
            "verified": verified,
            "creators": creators,
            "admins": admins,
        }
    })
