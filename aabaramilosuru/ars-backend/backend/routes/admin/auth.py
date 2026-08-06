"""
ARS Nepal Admin Panel - Admin Auth Routes
Login, logout, verify token, profile update, change password
USES ADMINS TABLE (separate from users table)
USES PROPER JWT TOKENS via flask_jwt_extended

Blueprint registered at: /api/admin/auth
Profile route registered separately at: /api/admin
"""

from flask import Blueprint, request
import datetime
import uuid
import bcrypt

from flask_jwt_extended import (
    create_access_token,
    create_refresh_token,
    jwt_required,
    get_jwt_identity,
    get_jwt,
)

from config.admin_auth import (
    get_admin_by_email,
    get_admin_by_id,
    verify_admin_password,
    update_admin_last_login,
    log_admin_action,
    require_admin_auth,
    ADMIN_ROLE_CLAIM,
    ADMIN_EMAIL_CLAIM,
    ADMIN_ID_CLAIM,
)
from config.database import supabase_service
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprints
admin_auth_bp = Blueprint("admin_auth", __name__)
admin_profile_bp = Blueprint("admin_profile", __name__)


# ===================== FIRST-TIME SETUP =====================


@admin_auth_bp.route("/setup", methods=["POST"])
@handle_errors
def admin_setup():
    """Setup endpoint: create first admin OR reset existing admin password.
    Requires a valid setup key. If admins exist, resets the password for the
    given email (useful for recovering lost admin credentials).
    
    Accepts either:
      - 'password': plaintext, will be bcrypt-hashed
      - 'password_hash': pre-hashed bcrypt string (use directly)
    """
    data = request.get_json()
    setup_key = data.get("setup_key", "")
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    password_hash = data.get("password_hash", "")
    name = data.get("name", "Super Admin")

    # Verify setup key from environment
    import os
    expected_key = os.environ.get("ADMIN_SETUP_KEY", "ars-setup-2024")
    if setup_key != expected_key:
        return error("Invalid setup key", 403)

    if not email:
        return error("Email is required", 400)

    # Determine the final hashed password
    if password_hash:
        # Use pre-hashed bcrypt string directly
        hashed = password_hash
    elif password:
        if len(password) < 6:
            return error("Password must be at least 6 characters", 400)
        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("utf-8")
    else:
        return error("Either password or password_hash is required", 400)

    # Check if admins already exist
    try:
        existing = supabase_service.table("admins").select("id", count="exact").limit(1).execute()
        has_admins = existing.count and existing.count > 0
    except Exception:
        has_admins = False

    if has_admins:
        # Reset password for existing admin by email
        admin = get_admin_by_email(email)
        if not admin:
            return error(f"No admin found with email: {email}", 404)

        supabase_service.table("admins").update({
            "password": hashed,
            "updated_at": datetime.datetime.utcnow().isoformat(),
        }).eq("id", admin["id"]).execute()

        return success({
            "message": f"Password updated for {email}. You can now log in."
        })

    # No admins exist — create the first one
    now = datetime.datetime.utcnow().isoformat()
    admin_data = {
        "id": str(uuid.uuid4()),
        "name": name,
        "email": email,
        "password": hashed,
        "role": "super_admin",
        "is_active": True,
        "created_at": now,
        "updated_at": now,
    }

    result = supabase_service.table("admins").insert(admin_data).execute()

    if result.data:
        admin = result.data[0]
        admin.pop("password", None)
        return success({
            "admin": admin,
            "message": "First admin created successfully! You can now log in."
        })

    return error("Failed to create admin. Check Supabase configuration.", 500)


@admin_auth_bp.route("/login", methods=["POST"])
@handle_errors
def admin_login():
    """Admin login - ONLY checks admins table, NOT users table
    
    Generates a proper signed JWT token (not guessable fake token).
    JWT includes admin_role, admin_email, admin_id as additional claims.
    """
    data = request.get_json()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return error("Email and password required", 400)

    # Get admin from admins table (separate from users)
    admin = get_admin_by_email(email)

    if not admin:
        return error("Invalid email or password", 401)

    # Verify password with bcrypt
    if not verify_admin_password(admin, password):
        return error("Invalid email or password", 401)

    # Check if active
    if not admin.get("is_active", True):
        return error("Account disabled", 403)

    # Check role
    role = admin.get("role", "")
    if role not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    # Update last login with IP address
    client_ip = update_admin_last_login(admin.get("id"))

    # Generate REAL JWT tokens with admin claims
    admin_id = admin.get("id")
    additional_claims = {
        ADMIN_ROLE_CLAIM: role,
        ADMIN_EMAIL_CLAIM: admin.get("email"),
        ADMIN_ID_CLAIM: admin_id,
    }

    access_token = create_access_token(
        identity=admin_id,
        additional_claims=additional_claims,
    )
    refresh_token = create_refresh_token(
        identity=admin_id,
        additional_claims=additional_claims,
    )

    # Log the login action
    log_admin_action(
        admin.get("id"), "admin_login", details={"email": email, "role": role}
    )

    return success({
        "access_token": access_token,
        "refresh_token": refresh_token,
        "admin": {
            "id": admin.get("id"),
            "name": admin.get("name"),
            "email": admin.get("email"),
            "role": admin.get("role"),
            "avatar": admin.get("avatar"),
            "is_active": admin.get("is_active"),
            "last_login": admin.get("last_login"),
            "last_login_ip": client_ip,
        },
    })


@admin_auth_bp.route("/refresh", methods=["POST"])
@jwt_required(refresh=True)
@handle_errors
def admin_refresh_token():
    """Refresh admin access token using a valid refresh JWT"""
    from flask import jsonify
    
    try:
        claims = get_jwt()
        identity = get_jwt_identity()
        
        # Check that this is an admin token
        admin_role = claims.get(ADMIN_ROLE_CLAIM)
        if not admin_role:
            return jsonify({"success": False, "error": "Not an admin token"}), 403
        
        admin = get_admin_by_id(identity)
        if not admin or not admin.get("is_active", True):
            return jsonify({"success": False, "error": "Admin not found or disabled"}), 403
        
        new_access_token = create_access_token(
            identity=identity,
            additional_claims={
                ADMIN_ROLE_CLAIM: admin_role,
                ADMIN_EMAIL_CLAIM: admin.get("email"),
                ADMIN_ID_CLAIM: identity,
            },
        )
        
        return jsonify({
            "success": True,
            "access_token": new_access_token,
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 401


@admin_auth_bp.route("/logout", methods=["POST"])
@require_admin_auth
@handle_errors
def admin_logout():
    """Admin logout - log the action and return success"""
    # Log the logout action
    log_admin_action(
        request.admin_id,
        "admin_logout",
        details={"email": request.admin.get("email")},
    )

    return success({"message": "Logout successful"})


@admin_auth_bp.route("/verify", methods=["GET"])
@require_admin_auth
@handle_errors
def admin_verify():
    """Verify admin token is valid"""
    return success({
        "admin": {
            "id": request.admin_id,
            "email": request.admin.get("email"),
            "name": request.admin.get("name"),
            "role": request.admin.get("role"),
        }
    })


@admin_auth_bp.route("/change-password", methods=["POST"])
@require_admin_auth
@handle_errors
def admin_change_password():
    """Admin change their own password"""
    import bcrypt

    data = request.get_json()
    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")

    if not current_password or not new_password:
        return error("Current and new password required", 400)

    if len(new_password) < 8:
        return error("New password must be at least 8 characters", 400)

    # Get current admin
    admin = get_admin_by_id(request.admin_id)
    if not admin:
        return error("Admin not found", 404)

    # Verify current password
    if not verify_admin_password(admin, current_password):
        return error("Current password is incorrect", 400)

    # Hash new password with bcrypt
    hashed_password = bcrypt.hashpw(
        new_password.encode("utf-8"), bcrypt.gensalt(rounds=12)
    ).decode("utf-8")

    # Update password
    supabase_service.table("admins").update(
        {
            "password": hashed_password,
            "updated_at": datetime.datetime.utcnow().isoformat(),
        }
    ).eq("id", request.admin_id).execute()

    # Log the action
    log_admin_action(
        request.admin_id,
        "admin_change_password",
        details={"email": admin.get("email")},
    )

    return success(message="Password changed successfully")


# ===================== ADMIN PROFILE (registered at /api/admin) =====================


@admin_profile_bp.route("/profile", methods=["PUT"])
@require_admin_auth
@handle_errors
def admin_update_profile():
    """Update admin profile"""
    data = request.get_json()
    name = data.get("name")
    avatar = data.get("avatar")

    # Update in database
    result = (
        supabase_service.table("admins")
        .update(
            {
                "name": name,
                "avatar": avatar,
                "updated_at": datetime.datetime.utcnow().isoformat(),
            }
        )
        .eq("id", request.admin_id)
        .execute()
    )

    if result.data:
        return success({"admin": result.data[0]})
    else:
        return error("Failed to update profile", 500)
