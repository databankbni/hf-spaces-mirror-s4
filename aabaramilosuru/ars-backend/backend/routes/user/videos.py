"""
ARS Nepal Admin Panel - Video Routes
Video management endpoints for listing, approving, rejecting, and trending videos
"""

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
from datetime import datetime
from sqlalchemy import or_, and_

from models.video import Video
from models.user import User
from utils.response import success, error, paginated, get_pagination_params, handle_errors
from config.database import db_session

# Create blueprint
video_bp = Blueprint("videos", __name__)


@video_bp.route("", methods=["GET"])
@jwt_required()
@handle_errors
def get_videos():
    """Get all videos with pagination and filters"""
    page, per_page, offset = get_pagination_params()
    search = request.args.get("search", "").strip()
    status = request.args.get(
        "status", "all"
    )  # all, pending, approved, rejected, trending
    sort_by = request.args.get("sort_by", "created_at")
    order = request.args.get("order", "desc")

    per_page = min(per_page, 100)

    query = db_session.query(Video)

    if search:
        search_pattern = f"%{search}%"
        query = query.filter(
            or_(
                Video.title.ilike(search_pattern),
                Video.description.ilike(search_pattern),
            )
        )

    if status == "pending":
        query = query.filter(Video.status == "pending")
    elif status == "approved":
        query = query.filter(Video.status == "approved")
    elif status == "rejected":
        query = query.filter(Video.status == "rejected")
    elif status == "trending":
        query = query.filter(Video.is_trending == True)
    elif status == "reported":
        query = query.filter(Video.is_reported == True)

    if sort_by == "views":
        query = query.order_by(
            Video.views_count.asc() if order == "asc" else Video.views_count.desc()
        )
    elif sort_by == "likes":
        query = query.order_by(
            Video.likes_count.asc() if order == "asc" else Video.likes_count.desc()
        )
    elif sort_by == "title":
        query = query.order_by(
            Video.title.asc() if order == "asc" else Video.title.desc()
        )
    else:
        query = query.order_by(
            Video.created_at.asc() if order == "asc" else Video.created_at.desc()
        )

    total = query.count()

    offset = (page - 1) * per_page
    videos = query.offset(offset).limit(per_page).all()

    return paginated(
        items=[video.to_dict(include_user=True) for video in videos],
        total=total,
        page=page,
        per_page=per_page,
        key="videos",
    )


@video_bp.route("/<int:video_id>", methods=["GET"])
@jwt_required()
@handle_errors
def get_video(video_id):
    """Get video by ID"""
    video = db_session.query(Video).get(video_id)

    if not video:
        return error("Video not found", 404)

    return success(video.to_dict(include_user=True, include_stats=True))


@video_bp.route("/<int:video_id>/status", methods=["PUT"])
@jwt_required()
@handle_errors
def update_video_status(video_id):
    """Update video status (approve/reject)"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    video = db_session.query(Video).get(video_id)

    if not video:
        return error("Video not found", 404)

    data = request.get_json()
    new_status = data.get("status")
    reason = data.get("reason", "")

    if new_status not in ["pending", "approved", "rejected"]:
        return error("Invalid status", 400)

    video.status = new_status
    video.rejection_reason = reason if new_status == "rejected" else None
    video.moderated_by = int(get_jwt_identity())
    video.moderated_at = datetime.utcnow()

    if new_status == "approved":
        video.approved_at = datetime.utcnow()

    db_session.commit()

    return success({"message": f"Video {new_status} successfully", "video": video.to_dict()})


@video_bp.route("/<int:video_id>/trending", methods=["POST"])
@jwt_required()
@handle_errors
def set_trending(video_id):
    """Set video as trending"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    video = db_session.query(Video).get(video_id)

    if not video:
        return error("Video not found", 404)

    video.is_trending = True

    db_session.commit()

    return success({"message": "Video set as trending", "video": video.to_dict()})


@video_bp.route("/<int:video_id>/trending", methods=["DELETE"])
@jwt_required()
@handle_errors
def remove_trending(video_id):
    """Remove video from trending"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    video = db_session.query(Video).get(video_id)

    if not video:
        return error("Video not found", 404)

    video.is_trending = False

    db_session.commit()

    return success({"message": "Video removed from trending", "video": video.to_dict()})


@video_bp.route("/<int:video_id>/featured", methods=["POST"])
@jwt_required()
@handle_errors
def set_featured(video_id):
    """Set video as featured"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    video = db_session.query(Video).get(video_id)

    if not video:
        return error("Video not found", 404)

    video.is_featured = True

    db_session.commit()

    return success({"message": "Video set as featured", "video": video.to_dict()})


@video_bp.route("/<int:video_id>/featured", methods=["DELETE"])
@jwt_required()
@handle_errors
def remove_featured(video_id):
    """Remove video from featured"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    video = db_session.query(Video).get(video_id)

    if not video:
        return error("Video not found", 404)

    video.is_featured = False

    db_session.commit()

    return success({"message": "Video removed from featured", "video": video.to_dict()})


@video_bp.route("/<int:video_id>", methods=["DELETE"])
@jwt_required()
@handle_errors
def delete_video(video_id):
    """Delete a video"""
    claims = get_jwt()
    if claims.get("role") not in ["admin", "super_admin"]:
        return error("Admin access required", 403)

    video = db_session.query(Video).get(video_id)

    if not video:
        return error("Video not found", 404)

    video.deleted_at = datetime.utcnow()

    db_session.commit()

    return success({"message": "Video deleted successfully"})


@video_bp.route("/stats", methods=["GET"])
@jwt_required()
@handle_errors
def get_video_stats():
    """Get video statistics"""
    total = db_session.query(Video).count()
    pending = db_session.query(Video).filter(Video.status == "pending").count()
    approved = db_session.query(Video).filter(Video.status == "approved").count()
    rejected = db_session.query(Video).filter(Video.status == "rejected").count()
    trending = db_session.query(Video).filter(Video.is_trending == True).count()
    reported = db_session.query(Video).filter(Video.is_reported == True).count()

    return success({
        "total": total,
        "pending": pending,
        "approved": approved,
        "rejected": rejected,
        "trending": trending,
        "reported": reported,
    })
