"""
ARS Nepal - User Sounds API Routes
Sound browsing endpoints for the mobile application
"""

from flask import Blueprint, request
import logging

from config.database import supabase_service
from utils.response import success, error, paginated, get_pagination_params, handle_errors
from utils.rate_limiter import public_api_rate_limit

logger = logging.getLogger(__name__)

# Create blueprint
sounds_user_bp = Blueprint("sounds_user_api", __name__)

# Fields to select from the sounds table
# The migration (task 1.1) defines: creator_id, used_count
# Legacy schema may have: user_id, usage_count
# We select all and normalize in the response
SOUND_SELECT_FIELDS = "id, title, audio_url, duration, creator_id, user_id, used_count, usage_count, is_trending, category"

# Fields to return in the API response
RESPONSE_FIELDS = ("id", "title", "audio_url", "duration", "creator_id", "used_count", "is_trending", "category")


def _normalize_sound(sound: dict) -> dict:
    """Normalize sound record to use consistent field names in the API response."""
    return {
        "id": sound.get("id"),
        "title": sound.get("title"),
        "audio_url": sound.get("audio_url"),
        "duration": sound.get("duration"),
        "creator_id": sound.get("creator_id") or sound.get("user_id"),
        "used_count": sound.get("used_count") or sound.get("usage_count", 0),
        "is_trending": sound.get("is_trending", False),
        "category": sound.get("category"),
    }


@sounds_user_bp.route("", methods=["GET"])
@public_api_rate_limit
@handle_errors
def get_sounds():
    """
    Get paginated list of non-blocked sounds.
    Query params: page (default 1), per_page (default 20), search, category
    """
    page, per_page, offset = get_pagination_params()
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    # Cap per_page to a reasonable limit
    per_page = min(per_page, 100)

    # Build query - only non-blocked sounds
    query = (
        supabase_service.table("sounds")
        .select("*", count="exact")
        .eq("is_blocked", False)
    )

    # Apply category filter
    if category:
        query = query.eq("category", category)

    # Apply search filter (case-insensitive partial match on title)
    if search:
        query = query.ilike("title", f"%{search}%")

    # Execute count query
    count_result = query.execute()
    total = count_result.count or 0

    # Apply pagination and ordering
    sounds_query = (
        supabase_service.table("sounds")
        .select("*")
        .eq("is_blocked", False)
    )

    if category:
        sounds_query = sounds_query.eq("category", category)

    if search:
        sounds_query = sounds_query.ilike("title", f"%{search}%")

    sounds_result = (
        sounds_query
        .order("created_at", desc=True)
        .range(offset, offset + per_page - 1)
        .execute()
    )

    items = [_normalize_sound(s) for s in (sounds_result.data or [])]

    return paginated(
        items=items,
        total=total,
        page=page,
        per_page=per_page,
        key="sounds",
    )


@sounds_user_bp.route("/trending", methods=["GET"])
@public_api_rate_limit
@handle_errors
def get_trending_sounds():
    """
    Get trending sounds ordered by used_count descending.
    Filter: is_trending = true AND is_blocked = false
    """
    sounds_result = (
        supabase_service.table("sounds")
        .select("*")
        .eq("is_trending", True)
        .eq("is_blocked", False)
        .order("usage_count", desc=True)
        .execute()
    )

    items = [_normalize_sound(s) for s in (sounds_result.data or [])]

    return success({"sounds": items})


@sounds_user_bp.route("/<sound_id>", methods=["GET"])
@public_api_rate_limit
@handle_errors
def get_sound(sound_id):
    """
    Get single sound details.
    Returns 404 if sound is blocked or not found.
    """
    sound_result = (
        supabase_service.table("sounds")
        .select("*")
        .eq("id", sound_id)
        .eq("is_blocked", False)
        .execute()
    )

    if not sound_result.data:
        return error("Sound not found", 404)

    return success(_normalize_sound(sound_result.data[0]))
