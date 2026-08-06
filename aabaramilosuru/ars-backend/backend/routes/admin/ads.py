"""
ARS Nepal Admin Panel - Ads Routes
Ads management endpoints
"""

from flask import Blueprint, request
from datetime import datetime

from config.admin_auth import require_admin_auth
from config.database import supabase
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprint
ads_bp = Blueprint("ads", __name__)


@ads_bp.route("", methods=["GET"])
@require_admin_auth
@handle_errors
def get_ads():
    """Get all ads with pagination and filters"""
    page, per_page, offset = get_pagination_params()
    status = request.args.get("status", "all")
    search = request.args.get("search", "").strip()

    per_page = min(per_page, 100)

    query = supabase.table("ads").select("*", count="exact")

    # Status filter
    if status == "active":
        query = query.eq("status", "active")
    elif status == "pending":
        query = query.eq("status", "pending")
    elif status == "rejected":
        query = query.eq("status", "rejected")
    elif status == "expired":
        query = query.eq("status", "expired")
    elif status == "paused":
        query = query.eq("status", "paused")

    # Search filter
    if search:
        query = query.or_(
            f"title.ilike.%{search}%,advertiser_name.ilike.%{search}%"
        )

    query = query.order("created_at", desc=True).range(
        offset, offset + per_page - 1
    )

    result = query.execute()
    ads = result.data or []
    total = result.count or 0

    return paginated(ads, total, page, per_page, key="ads")


@ads_bp.route("/<ad_id>/approve", methods=["POST"])
@require_admin_auth
@handle_errors
def approve_ad(ad_id):
    """Approve an ad"""
    result = (
        supabase.table("ads")
        .update(
            {
                "status": "active",
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", ad_id)
        .execute()
    )

    if result.data:
        return success(message="Ad approved successfully")
    else:
        return error("Ad not found", 404)


@ads_bp.route("/<ad_id>/reject", methods=["POST"])
@require_admin_auth
@handle_errors
def reject_ad(ad_id):
    """Reject an ad"""
    data = request.get_json()
    reason = data.get("reason", "")

    result = (
        supabase.table("ads")
        .update(
            {
                "status": "rejected",
                "reject_reason": reason,
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", ad_id)
        .execute()
    )

    if result.data:
        return success(message="Ad rejected")
    else:
        return error("Ad not found", 404)


@ads_bp.route("/<ad_id>/pause", methods=["POST"])
@require_admin_auth
@handle_errors
def pause_ad(ad_id):
    """Pause an ad"""
    result = (
        supabase.table("ads")
        .update(
            {
                "status": "paused",
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", ad_id)
        .execute()
    )

    if result.data:
        return success(message="Ad paused")
    else:
        return error("Ad not found", 404)


@ads_bp.route("/<ad_id>/resume", methods=["POST"])
@require_admin_auth
@handle_errors
def resume_ad(ad_id):
    """Resume a paused ad"""
    result = (
        supabase.table("ads")
        .update(
            {
                "status": "active",
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        .eq("id", ad_id)
        .execute()
    )

    if result.data:
        return success(message="Ad resumed")
    else:
        return error("Ad not found", 404)


@ads_bp.route("/<ad_id>", methods=["DELETE"])
@require_admin_auth
@handle_errors
def delete_ad(ad_id):
    """Delete an ad"""
    result = supabase.table("ads").delete().eq("id", ad_id).execute()

    if result.data:
        return success(message="Ad deleted successfully")
    else:
        return error("Ad not found", 404)


@ads_bp.route("/<ad_id>/stats", methods=["GET"])
@require_admin_auth
@handle_errors
def get_ad_stats(ad_id):
    """Get detailed stats for an ad"""
    ad_result = supabase.table("ads").select("*").eq("id", ad_id).execute()

    if not ad_result.data:
        return error("Ad not found", 404)

    ad = ad_result.data[0]

    return success({
        "ad": ad,
        "impressions": ad.get("impressions", 0),
        "clicks": ad.get("clicks", 0),
        "ctr": round(
            (ad.get("clicks", 0) / max(ad.get("impressions", 1), 1)) * 100,
            2,
        ),
        "spent": ad.get("spent", 0),
        "budget": ad.get("budget", 0),
    })


@ads_bp.route("/stats", methods=["GET"])
@require_admin_auth
@handle_errors
def get_ads_stats():
    """Get overall ads statistics"""
    # Active ads
    active_result = (
        supabase.table("ads")
        .select("id", count="exact")
        .eq("status", "active")
        .execute()
    )
    total_active = active_result.count or 0

    # Revenue today
    revenue_result = (
        supabase.table("ads").select("spent").eq("status", "active").execute()
    )
    revenue_today = sum(r.get("spent", 0) for r in revenue_result.data or [])

    # Impressions today
    impressions_result = (
        supabase.table("ads").select("impressions").eq("status", "active").execute()
    )
    impressions_today = sum(
        r.get("impressions", 0) for r in impressions_result.data or []
    )

    # Clicks today
    clicks_result = (
        supabase.table("ads").select("clicks").eq("status", "active").execute()
    )
    clicks_today = sum(r.get("clicks", 0) for r in clicks_result.data or [])

    # Average CTR
    avg_ctr = round((clicks_today / max(impressions_today, 1)) * 100, 2)

    return success({
        "total_active": total_active,
        "revenue_today": revenue_today,
        "impressions_today": impressions_today,
        "clicks_today": clicks_today,
        "average_ctr": avg_ctr,
    })
