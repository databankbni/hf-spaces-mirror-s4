"""
ARS Nepal Admin Panel - Admin Settings Routes
App settings, banned words, app version management

Blueprint registered at: /api/admin/settings (for settings + banned words)
App version blueprint registered at: /api/admin (for app-version routes)
"""

from flask import Blueprint, request

from config.admin_auth import log_admin_action, require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprints
admin_settings_bp = Blueprint("admin_settings", __name__)
admin_app_version_bp = Blueprint("admin_app_version", __name__)


@admin_settings_bp.route("")
@require_admin_auth
@handle_errors
def get_settings():
    settings_data = supabase.table("settings").select("*").execute()

    settings_dict = {}
    for s in settings_data.data or []:
        key = s.get("key", "")
        value = s.get("value", "")
        # Parse JSON values
        if value in ("true", "false"):
            settings_dict[key] = value == "true"
        elif value.isdigit():
            settings_dict[key] = int(value)
        else:
            settings_dict[key] = value

    # Get banned words
    banned_words_data = supabase.table("banned_words").select("*").execute()

    # Get app version
    app_version_data = (
        supabase.table("app_versions")
        .select("*")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    log_admin_action(request.admin_id, "view_settings")

    return success({
        "settings": settings_dict,
        "banned_words": banned_words_data.data or [],
        "app_version": app_version_data.data[0]
        if app_version_data.data
        else None,
    })


@admin_settings_bp.route("", methods=["PUT"])
@require_admin_auth
@handle_errors
def update_settings():
    data = request.get_json()

    for key, value in data.items():
        # Check if setting exists
        existing = supabase.table("settings").select("id").eq("key", key).execute()

        if existing.data:
            supabase.table("settings").update({"value": str(value)}).eq(
                "key", key
            ).execute()
        else:
            supabase.table("settings").insert(
                {"key": key, "value": str(value)}
            ).execute()

    log_admin_action(
        request.admin_id, "update_settings", details={"keys": list(data.keys())}
    )

    return success(message="Settings saved successfully")


@admin_settings_bp.route("/banned-words", methods=["POST"])
@require_admin_auth
@handle_errors
def add_banned_word():
    data = request.get_json()
    word = data.get("word", "")
    category = data.get("category", "inappropriate")
    severity = data.get("severity", "medium")

    supabase.table("banned_words").insert(
        {
            "word": word,
            "category": category,
            "severity": severity,
            "created_by": request.admin_id,
        }
    ).execute()

    log_admin_action(request.admin_id, "add_banned_word", details={"word": word})

    return success(message="Banned word added")


@admin_settings_bp.route("/banned-words/<word_id>", methods=["DELETE"])
@require_admin_auth
@handle_errors
def delete_banned_word(word_id):
    supabase.table("banned_words").delete().eq("id", word_id).execute()

    log_admin_action(request.admin_id, "delete_banned_word", target_id=word_id)

    return success(message="Banned word removed")


# ===================== APP VERSION =====================


@admin_app_version_bp.route("")
@require_admin_auth
@handle_errors
def get_app_version():
    version_data = (
        supabase.table("app_versions")
        .select("*")
        .order("created_at", desc=True)
        .limit(1)
        .execute()
    )

    return success(
        version_data.data[0]
        if version_data.data
        else {
            "ios_version": "1.0.0",
            "android_version": "1.0.0",
            "ios_min_version": "1.0.0",
            "android_min_version": "1.0.0",
            "force_update": False,
        }
    )


@admin_app_version_bp.route("", methods=["PUT"])
@require_admin_auth
@handle_errors
def update_app_version():
    data = request.get_json()

    # Check if version exists
    existing = supabase.table("app_versions").select("id").execute()

    if existing.data:
        supabase.table("app_versions").update(data).execute()
    else:
        supabase.table("app_versions").insert(data).execute()

    log_admin_action(request.admin_id, "update_app_version")

    return success(message="App version updated")


@admin_app_version_bp.route("/history")
@require_admin_auth
@handle_errors
def get_version_history():
    history_data = (
        supabase.table("app_versions")
        .select("*")
        .order("created_at", desc=True)
        .limit(20)
        .execute()
    )

    return success(history_data.data or [])
