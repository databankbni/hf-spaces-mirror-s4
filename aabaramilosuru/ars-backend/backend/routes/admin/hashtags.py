"""
ARS Nepal Admin Panel - Hashtag Routes
Hashtag management endpoints
"""

from flask import Blueprint, request
from datetime import datetime

from config.admin_auth import require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprint
hashtag_bp = Blueprint("hashtags", __name__)


@hashtag_bp.route("", methods=["GET"])
@require_admin_auth
@handle_errors
def get_hashtags():
    """Get all hashtags with pagination and filters"""
    page, per_page, offset = get_pagination_params()
    search = request.args.get("search", "").strip()
    filter_type = request.args.get("filter", "all")
    sort_by = request.args.get("sort_by", "usage_count")

    per_page = min(per_page, 100)

    query = supabase.table("hashtags").select("*", count="exact")

    # Search filter
    if search:
        query = query.ilike("name", f"%{search}%")

    # Type filter
    if filter_type == "trending":
        query = query.eq("is_trending", True)
    elif filter_type == "featured":
        query = query.eq("is_featured", True)
    elif filter_type == "blocked":
        query = query.eq("is_blocked", True)

    # Sort
    if sort_by == "usage_count":
        query = query.order("usage_count", desc=True)
    elif sort_by == "created_at":
        query = query.order("created_at", desc=True)
    else:
        query = query.order("name", asc=True)

    query = query.range(offset, offset + per_page - 1)

    result = query.execute()
    hashtags = result.data or []
    total = result.count or 0

    return paginated(hashtags, total, page, per_page, key="hashtags")


@hashtag_bp.route("", methods=["POST"])
@require_admin_auth
@handle_errors
def create_hashtag():
    """Create a new hashtag"""
    data = request.get_json()

    if not data.get("name"):
        return error("Hashtag name is required", 400)

    # Add # if not present
    name = data.get("name")
    if not name.startswith("#"):
        name = "#" + name

    hashtag_data = {
        "name": name,
        "is_trending": data.get("is_trending", False),
        "is_featured": data.get("is_featured", False),
        "is_blocked": data.get("is_blocked", False),
        "trending_order": data.get("trending_order", 0),
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }

    result = supabase.table("hashtags").insert(hashtag_data).execute()

    if result.data:
        return success(result.data[0], message="Hashtag created successfully")
    else:
        return error("Failed to create hashtag", 500)


@hashtag_bp.route("/<hashtag_id>", methods=["DELETE"])
@require_admin_auth
@handle_errors
def delete_hashtag(hashtag_id):
    """Delete a hashtag"""
    result = supabase.table("hashtags").delete().eq("id", hashtag_id).execute()

    if result.data:
        return success(message="Hashtag deleted successfully")
    else:
        return error("Hashtag not found", 404)


@hashtag_bp.route("/<hashtag_id>/trending", methods=["POST"])
@require_admin_auth
@handle_errors
def toggle_trending(hashtag_id):
    """Toggle hashtag trending status"""
    data = request.get_json()
    is_trending = data.get("is_trending", True)

    result = (
        supabase.table("hashtags")
        .update(
            {
                "is_trending": is_trending,
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", hashtag_id)
        .execute()
    )

    if result.data:
        return success(
            message=f"Hashtag {'set as' if is_trending else 'removed from'} trending"
        )
    else:
        return error("Hashtag not found", 404)


@hashtag_bp.route("/<hashtag_id>/featured", methods=["POST"])
@require_admin_auth
@handle_errors
def toggle_featured(hashtag_id):
    """Toggle hashtag featured status"""
    data = request.get_json()
    is_featured = data.get("is_featured", True)

    result = (
        supabase.table("hashtags")
        .update(
            {
                "is_featured": is_featured,
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", hashtag_id)
        .execute()
    )

    if result.data:
        return success(
            message=f"Hashtag {'set as' if is_featured else 'removed from'} featured"
        )
    else:
        return error("Hashtag not found", 404)


@hashtag_bp.route("/<hashtag_id>/block", methods=["POST"])
@require_admin_auth
@handle_errors
def toggle_block(hashtag_id):
    """Toggle hashtag block status"""
    data = request.get_json()
    is_blocked = data.get("is_blocked", True)

    result = (
        supabase.table("hashtags")
        .update(
            {
                "is_blocked": is_blocked,
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", hashtag_id)
        .execute()
    )

    if result.data:
        return success(
            message=f"Hashtag {'blocked' if is_blocked else 'unblocked'}"
        )
    else:
        return error("Hashtag not found", 404)


@hashtag_bp.route("/trending-order", methods=["PUT"])
@require_admin_auth
@handle_errors
def update_trending_order():
    """Update trending hashtags order"""
    data = request.get_json()
    order = data.get("order", [])

    for idx, hashtag_id in enumerate(order):
        supabase.table("hashtags").update(
            {
                "trending_order": idx,
                "updated_at": datetime.utcnow().isoformat(),
            }
        ).eq("id", hashtag_id).execute()

    return success(message="Trending order updated")


@hashtag_bp.route("/stats", methods=["GET"])
@require_admin_auth
@handle_errors
def get_hashtag_stats():
    """Get hashtag statistics"""
    # Total hashtags
    total_result = supabase.table("hashtags").select("id", count="exact").execute()
    total_hashtags = total_result.count or 0

    # Trending count
    trending_result = (
        supabase.table("hashtags")
        .select("id", count="exact")
        .eq("is_trending", True)
        .execute()
    )
    trending_count = trending_result.count or 0

    # Blocked count
    blocked_result = (
        supabase.table("hashtags")
        .select("id", count="exact")
        .eq("is_blocked", True)
        .execute()
    )
    blocked_count = blocked_result.count or 0

    # Most used hashtag
    popular_result = (
        supabase.table("hashtags")
        .select("name,usage_count")
        .order("usage_count", desc=True)
        .limit(1)
        .execute()
    )
    most_used = popular_result.data[0] if popular_result.data else None

    return success({
        "total_hashtags": total_hashtags,
        "trending_count": trending_count,
        "blocked_count": blocked_count,
        "most_used": most_used,
    })
