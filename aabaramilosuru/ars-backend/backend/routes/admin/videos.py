"""
ARS Nepal Admin Panel - Admin Video Management Routes
Video CRUD, status updates, trending, featured, delete, stats
"""

from flask import Blueprint, request

from config.admin_auth import log_admin_action, require_admin_auth
from config.database import supabase, supabase_service
from utils.response import success, error, paginated, get_pagination_params, handle_errors

# Create blueprint
admin_video_mgmt_bp = Blueprint("admin_video_management", __name__)


@admin_video_mgmt_bp.route("")
@require_admin_auth
@handle_errors
def get_videos():
    page, per_page, offset = get_pagination_params(default_per_page=12)
    search = request.args.get("search", "")
    status = request.args.get("status", "all")

    query = supabase.table("videos").select("*", count="exact")

    if search:
        query = query.or_(f"title.ilike.%{search}%,description.ilike.%{search}%")

    if status == "pending":
        query = query.eq("status", "pending")
    elif status == "approved":
        query = query.eq("status", "approved")
    elif status == "rejected":
        query = query.eq("status", "rejected")
    elif status == "trending":
        query = query.eq("is_trending", True)

    total = query.execute().count or 0
    videos_data = (
        query.range(offset, offset + per_page - 1)
        .order("created_at", desc=True)
        .execute()
    )

    log_admin_action(request.admin_id, "view_videos", details={"page": page})

    return paginated(videos_data.data or [], total, page, per_page, key="videos")


@admin_video_mgmt_bp.route("/<video_id>")
@require_admin_auth
@handle_errors
def get_video(video_id):
    video_data = supabase.table("videos").select("*").eq("id", video_id).execute()

    if not video_data.data:
        return error("Video not found", 404)

    # Get creator info
    user_data = (
        supabase.table("users")
        .select("*")
        .eq("id", video_data.data[0].get("user_id"))
        .execute()
    )

    log_admin_action(request.admin_id, "view_video", details={"video_id": video_id})

    return success({
        "video": video_data.data[0],
        "creator": user_data.data[0] if user_data.data else None,
    })


@admin_video_mgmt_bp.route("/<video_id>", methods=["PUT"])
@require_admin_auth
@handle_errors
def update_video(video_id):
    """Update editable video fields (title, description, hashtags, category)."""
    data = request.get_json(silent=True) or {}

    video_res = (
        supabase.table("videos")
        .select("id, title, description, hashtags, category")
        .eq("id", video_id)
        .execute()
    )
    if not video_res.data:
        return error("Video not found", 404)

    update_data = {}
    if "title" in data:
        title = (data.get("title") or "").strip()
        if not title:
            return error("Title cannot be empty", 400)
        update_data["title"] = title
    if "description" in data:
        update_data["description"] = data.get("description")
    if "hashtags" in data:
        update_data["hashtags"] = data.get("hashtags")
    if "category" in data:
        update_data["category"] = data.get("category")

    if not update_data:
        return error("No editable fields provided", 400)

    supabase.table("videos").update(update_data).eq("id", video_id).execute()

    log_admin_action(
        request.admin_id,
        "update_video",
        target_id=video_id,
        target_type="video",
        details={"fields": list(update_data.keys())},
    )

    return success(message="Video updated successfully")


@admin_video_mgmt_bp.route("/<video_id>/status", methods=["PUT"])
@require_admin_auth
@handle_errors
def update_video_status(video_id):
    data = request.get_json()
    status_val = data.get("status", "")
    reason = data.get("reason", "")

    update_data = {"status": status_val}
    if reason:
        update_data["rejection_reason"] = reason

    supabase.table("videos").update(update_data).eq("id", video_id).execute()

    log_admin_action(
        request.admin_id,
        "update_video_status",
        target_id=video_id,
        target_type="video",
        details={"status": status_val, "reason": reason},
    )

    return success(message=f"Video {status_val} successfully")


@admin_video_mgmt_bp.route("/<video_id>/trending", methods=["POST"])
@require_admin_auth
@handle_errors
def set_video_trending(video_id):
    supabase.table("videos").update({"is_trending": True}).eq(
        "id", video_id
    ).execute()

    log_admin_action(
        request.admin_id,
        "set_video_trending",
        target_id=video_id,
        target_type="video",
    )

    return success(message="Video set as trending")


@admin_video_mgmt_bp.route("/<video_id>/trending", methods=["DELETE"])
@require_admin_auth
@handle_errors
def remove_video_trending(video_id):
    supabase.table("videos").update({"is_trending": False}).eq(
        "id", video_id
    ).execute()

    log_admin_action(
        request.admin_id,
        "remove_video_trending",
        target_id=video_id,
        target_type="video",
    )

    return success(message="Video removed from trending")


@admin_video_mgmt_bp.route("/<video_id>/featured", methods=["POST"])
@require_admin_auth
@handle_errors
def set_video_featured(video_id):
    supabase.table("videos").update({"is_featured": True}).eq(
        "id", video_id
    ).execute()

    log_admin_action(
        request.admin_id,
        "set_video_featured",
        target_id=video_id,
        target_type="video",
    )

    return success(message="Video set as featured")


@admin_video_mgmt_bp.route("/<video_id>/featured", methods=["DELETE"])
@require_admin_auth
@handle_errors
def remove_video_featured(video_id):
    supabase.table("videos").update({"is_featured": False}).eq(
        "id", video_id
    ).execute()

    log_admin_action(
        request.admin_id,
        "remove_video_featured",
        target_id=video_id,
        target_type="video",
    )

    return success(message="Video removed from featured")


@admin_video_mgmt_bp.route("/<video_id>", methods=["DELETE"])
@require_admin_auth
@handle_errors
def delete_video(video_id):
    import logging
    logger = logging.getLogger(__name__)

    # 1. Get video info (need user_id for R2 paths)
    video_res = supabase_service.table("videos").select("id, user_id, video_url, thumbnail_url, sound_id").eq("id", video_id).execute()
    
    if not video_res.data:
        return error("Video not found", 404)
    
    video = video_res.data[0]
    user_id = video.get("user_id")

    # 2. Delete R2 storage files (HLS, thumbnail, original, then entire folder)
    # Do NOT delete the associated sound record — sounds are shared resources
    try:
        from services.r2_service import R2Service
        from utils.r2_path_helper import R2PathHelper
        r2 = R2Service()

        # Delete HLS files (segments + playlists)
        try:
            hls_folder = R2PathHelper.hls_folder_path(user_id, video_id)
            r2.delete_folder(hls_folder)
            logger.info(f"Deleted HLS folder for video {video_id}: {hls_folder}")
        except Exception as e:
            logger.error(f"Failed to delete HLS folder for video {video_id}: {e}")

        # Delete thumbnail
        try:
            thumbnail_path = R2PathHelper.video_thumbnail_path(user_id, video_id)
            r2.delete_file(thumbnail_path)
            logger.info(f"Deleted thumbnail for video {video_id}: {thumbnail_path}")
        except Exception as e:
            logger.error(f"Failed to delete thumbnail for video {video_id}: {e}")

        # Delete original video file
        try:
            video_path = R2PathHelper.video_path(user_id, video_id)
            r2.delete_file(video_path)
            logger.info(f"Deleted original video file for video {video_id}: {video_path}")
        except Exception as e:
            logger.error(f"Failed to delete original video for video {video_id}: {e}")

        # Delete the entire video folder (catches any remaining files)
        try:
            folder_path = R2PathHelper.video_folder_path(user_id, video_id)
            r2.delete_folder(folder_path)
            logger.info(f"Deleted video folder for video {video_id}: {folder_path}")
        except Exception as e:
            logger.error(f"Failed to delete video folder for video {video_id}: {e}")

    except Exception as e:
        # Log but don't fail the delete if R2 cleanup fails entirely
        logger.error(f"R2 cleanup failed for video {video_id}: {e}")

    # 3. Clean up child rows that reference the video (FK safety net).
    #    Some tables may lack ON DELETE CASCADE, so delete dependents first.
    for table in ["video_likes", "video_shares", "video_views", "video_hashtags",
                  "comments", "comment_likes", "saved_videos", "trending_videos",
                  "reports", "notifications"]:
        try:
            supabase_service.table(table).delete().eq("video_id", video_id).execute()
        except Exception as e:
            logger.warning(f"Cleanup {table} for video {video_id}: {e}")

    # 4. Hard delete the video record from database (sound record is preserved)
    supabase_service.table("videos").delete().eq("id", video_id).execute()

    log_admin_action(
        request.admin_id, "delete_video", target_id=video_id, target_type="video"
    )

    return success(message="Video deleted successfully")


@admin_video_mgmt_bp.route("/<video_id>/reprocess", methods=["POST"])
@require_admin_auth
@handle_errors
def reprocess_video(video_id):
    """Re-enqueue a video for background processing (HLS + audio)."""
    import logging

    logger = logging.getLogger(__name__)

    video_res = (
        supabase_service.table("videos")
        .select("id, user_id, title, processing_status")
        .eq("id", video_id)
        .execute()
    )
    if not video_res.data:
        return error("Video not found", 404)

    video = video_res.data[0]
    user_id = video.get("user_id")

    # Reset status so the UI reflects the queued state, and clear any stale
    # HLS manifest so the app doesn't serve a broken playlist while processing.
    supabase_service.table("videos").update(
        {"processing_status": "pending", "hls_manifest_url": None}
    ).eq("id", video_id).execute()

    from jobs.job_queue import job_queue

    job_queue.enqueue_video_fast_process(
        video_id, user_id, video.get("title") or "Untitled"
    )

    log_admin_action(
        request.admin_id, "reprocess_video", target_id=video_id, target_type="video"
    )
    logger.info(f"Re-enqueued video {video_id} for processing")
    return success(message="Video re-enqueued for processing")


@admin_video_mgmt_bp.route("/stats")
@require_admin_auth
@handle_errors
def get_videos_stats():
    total = len(
        supabase.table("videos").select("id", count="exact").execute().data or []
    )
    pending = len(
        supabase.table("videos")
        .select("id", count="exact")
        .eq("status", "pending")
        .execute()
        .data
        or []
    )
    approved = len(
        supabase.table("videos")
        .select("id", count="exact")
        .eq("status", "approved")
        .execute()
        .data
        or []
    )
    rejected = len(
        supabase.table("videos")
        .select("id", count="exact")
        .eq("status", "rejected")
        .execute()
        .data
        or []
    )

    return success({
        "total": total,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
    })
