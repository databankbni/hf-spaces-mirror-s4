"""
ARS Nepal Admin Panel - Admin Notification Routes
Send notifications, manage templates, list notifications

Blueprint registered at: /api/admin/notifications (for notifications)
Templates blueprint registered at: /api/admin/notification-templates (for templates)
"""

from flask import Blueprint, request

from config.admin_auth import log_admin_action, require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprints
admin_notification_bp = Blueprint("admin_notifications", __name__)
admin_notif_templates_bp = Blueprint("admin_notification_templates", __name__)


@admin_notification_bp.route("/send", methods=["POST"])
@require_admin_auth
@handle_errors
def send_notification():
    data = request.get_json()

    title = data.get("title", "")
    message = data.get("message", "")
    target_type = data.get("target_type", "all")  # all, specific, group
    target_users = data.get("target_users", [])
    user_group = data.get("user_group", "")
    scheduled_at = data.get("scheduled_at", None)

    # Get total users count
    if target_type == "all":
        users_count = len(
            supabase.table("users").select("id", count="exact").execute().data or []
        )
    elif target_type == "specific":
        users_count = len(target_users)
    elif target_type == "group":
        query = supabase.table("users").select("id", count="exact")
        if user_group == "creators":
            query = query.eq("role", "creator")
        users_count = query.execute().count or 0
    else:
        users_count = 0

    # Create notification
    notification_data = {
        "title": title,
        "message": message,
        "target_type": target_type,
        "target_users": target_users,
        "user_group": user_group,
        "sender_id": request.admin_id,
        "status": "scheduled" if scheduled_at else "sent",
        "sent_count": 0,
        "scheduled_at": scheduled_at,
    }

    result = supabase.table("notifications").insert(notification_data).execute()

    log_admin_action(
        request.admin_id,
        "send_notification",
        details={
            "title": title,
            "target_type": target_type,
            "users_count": users_count,
        },
    )

    return success(message=f"Notification sent to {users_count} users")


@admin_notification_bp.route("")
@require_admin_auth
@handle_errors
def get_notifications():
    page, per_page, offset = get_pagination_params()

    notifications_data = (
        supabase.table("notifications")
        .select("*", count="exact")
        .range(offset, offset + per_page - 1)
        .order("created_at", desc=True)
        .execute()
    )
    total = notifications_data.count or 0

    return paginated(notifications_data.data or [], total, page, per_page, key="notifications")


@admin_notification_bp.route("/<notification_id>")
@require_admin_auth
@handle_errors
def get_notification(notification_id):
    notification_data = (
        supabase.table("notifications")
        .select("*")
        .eq("id", notification_id)
        .execute()
    )

    if not notification_data.data:
        return error("Notification not found", 404)

    return success(notification_data.data[0])


@admin_notification_bp.route("/<notification_id>", methods=["DELETE"])
@require_admin_auth
@handle_errors
def delete_notification(notification_id):
    supabase.table("notifications").delete().eq("id", notification_id).execute()

    log_admin_action(
        request.admin_id,
        "delete_notification",
        target_id=notification_id,
        target_type="notification",
    )

    return success(message="Notification deleted")


# ===================== NOTIFICATION TEMPLATES =====================


@admin_notif_templates_bp.route("")
@require_admin_auth
@handle_errors
def get_notification_templates():
    templates_data = (
        supabase.table("notification_templates")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )

    return success(templates_data.data or [])


@admin_notif_templates_bp.route("", methods=["POST"])
@require_admin_auth
@handle_errors
def create_notification_template():
    data = request.get_json()

    supabase.table("notification_templates").insert(
        {
            "name": data.get("name", ""),
            "title": data.get("title", ""),
            "message": data.get("message", ""),
            "created_by": request.admin_id,
        }
    ).execute()

    return success(message="Template created")


@admin_notif_templates_bp.route("/<template_id>", methods=["PUT"])
@require_admin_auth
@handle_errors
def update_notification_template(template_id):
    data = request.get_json()

    supabase.table("notification_templates").update(
        {
            "name": data.get("name", ""),
            "title": data.get("title", ""),
            "message": data.get("message", ""),
        }
    ).eq("id", template_id).execute()

    return success(message="Template updated")


@admin_notif_templates_bp.route("/<template_id>", methods=["DELETE"])
@require_admin_auth
@handle_errors
def delete_notification_template(template_id):
    supabase.table("notification_templates").delete().eq(
        "id", template_id
    ).execute()

    return success(message="Template deleted")
