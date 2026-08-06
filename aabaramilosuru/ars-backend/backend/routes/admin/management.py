"""
ARS Nepal Admin Panel - Admin Management Routes
Admin accounts management (super_admin only)
"""

from flask import Blueprint, request
from datetime import datetime
import uuid
import bcrypt

from config.admin_auth import require_admin_auth, get_admin_by_id
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors


def hash_password(password):
    """Hash a password using bcrypt with salt rounds 12"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode(
        "utf-8"
    )


# Create blueprint
admin_mgmt_bp = Blueprint("admin_mgmt", __name__)


@admin_mgmt_bp.route("", methods=["GET"])
@require_admin_auth
@handle_errors
def get_admins():
    """Get all admins (super_admin only)"""
    # Check if super_admin
    if request.admin.get("role") != "super_admin":
        return error("Access denied. Super admin only.", 403)

    result = (
        supabase.table("admins")
        .select("*")
        .order("created_at", desc=True)
        .execute()
    )

    # Remove password field
    admins = []
    for admin in result.data or []:
        admin.pop("password", None)
        admins.append(admin)

    return success(admins)


@admin_mgmt_bp.route("", methods=["POST"])
@require_admin_auth
@handle_errors
def create_admin():
    """Create a new admin (super_admin only)"""
    # Check if super_admin
    if request.admin.get("role") != "super_admin":
        return error("Access denied. Super admin only.", 403)

    data = request.get_json()

    if not data.get("name"):
        return error("Name is required", 400)
    if not data.get("email"):
        return error("Email is required", 400)
    if not data.get("password"):
        return error("Password is required", 400)

    # Check if email already exists
    existing = (
        supabase.table("admins")
        .select("id")
        .eq("email", data.get("email"))
        .execute()
    )
    if existing.data:
        return error("Email already exists", 400)

    admin_data = {
        "name": data.get("name"),
        "email": data.get("email").lower(),
        "password": hash_password(data.get("password")),  # Always hash with bcrypt
        "role": data.get("role", "admin"),
        "avatar_url": data.get("avatar_url"),
        "is_active": data.get("is_active", True),
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }

    result = supabase.table("admins").insert(admin_data).execute()

    if result.data:
        result.data[0].pop("password", None)
        return success(result.data[0], message="Admin created successfully")
    else:
        return error("Failed to create admin", 500)


@admin_mgmt_bp.route("/<admin_id>", methods=["PUT"])
@require_admin_auth
@handle_errors
def update_admin(admin_id):
    """Update an admin"""
    data = request.get_json()

    update_data = {
        "updated_at": datetime.utcnow().isoformat(),
    }

    if data.get("name"):
        update_data["name"] = data["name"]
    if data.get("role"):
        update_data["role"] = data["role"]
    if data.get("avatar_url") is not None:
        update_data["avatar_url"] = data["avatar_url"]
    if "is_active" in data:
        update_data["is_active"] = data["is_active"]
    if data.get("password"):
        update_data["password"] = hash_password(
            data["password"]
        )  # Always hash with bcrypt

    result = (
        supabase.table("admins").update(update_data).eq("id", admin_id).execute()
    )

    if result.data:
        result.data[0].pop("password", None)
        return success(result.data[0], message="Admin updated successfully")
    else:
        return error("Admin not found", 404)


@admin_mgmt_bp.route("/<admin_id>", methods=["DELETE"])
@require_admin_auth
@handle_errors
def delete_admin(admin_id):
    """Delete an admin (super_admin only)"""
    # Check if super_admin
    if request.admin.get("role") != "super_admin":
        return error("Access denied. Super admin only.", 403)

    # Prevent self-deletion
    if admin_id == request.admin_id:
        return error("Cannot delete your own account", 400)

    result = supabase.table("admins").delete().eq("id", admin_id).execute()

    if result.data:
        return success(message="Admin deleted successfully")
    else:
        return error("Admin not found", 404)


@admin_mgmt_bp.route("/<admin_id>/toggle", methods=["POST"])
@require_admin_auth
@handle_errors
def toggle_admin(admin_id):
    """Toggle admin active status"""
    data = request.get_json()
    is_active = data.get("is_active", True)

    # Prevent self-deactivation
    if admin_id == request.admin_id and not is_active:
        return error("Cannot disable your own account", 400)

    result = (
        supabase.table("admins")
        .update(
            {
                "is_active": is_active,
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", admin_id)
        .execute()
    )

    if result.data:
        return success(
            message=f"Admin {'activated' if is_active else 'deactivated'}"
        )
    else:
        return error("Admin not found", 404)


@admin_mgmt_bp.route("/<admin_id>/reset-password", methods=["POST"])
@require_admin_auth
@handle_errors
def reset_password(admin_id):
    """Reset admin password (sends new password)"""
    import random
    import string

    # Generate random password
    new_password = "".join(
        random.choices(string.ascii_letters + string.digits, k=12)
    )

    result = (
        supabase.table("admins")
        .update(
            {
                "password": hash_password(new_password),  # Always hash with bcrypt
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", admin_id)
        .execute()
    )

    if result.data:
        return success(message="Password reset successfully")
    else:
        return error("Admin not found", 404)
