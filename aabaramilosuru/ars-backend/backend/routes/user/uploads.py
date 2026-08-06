"""
Upload Routes - Optimized File upload endpoints for ARS Nepal app
Handles avatar, cover, video, sound, and gift uploads to R2 storage
With multi-quality video transcoding and multi-size image processing

FIXED: Now uses get_jwt_identity() to get user ID from JWT 'sub' claim
"""

import os
import uuid
import hashlib
import tempfile
import logging
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from functools import wraps

# Import optimized services
from services.r2_service import r2_service
from services.image_processor_service import image_processor
from services.video_processor_service import video_processor
from utils.file_validator import file_validator

# Import utilities
from utils.temp_cleaner import save_temp_file, delete_temp_file, cleanup_temp_files
from utils.rate_limiter import upload_limiter as upload_rate_limit
from services.storage_monitor import storage_monitor

logger = logging.getLogger(__name__)

# Create Blueprint
upload_bp = Blueprint("upload", __name__)


# ============================================================================
# Avatar Upload - FIXED with proper JWT
# ============================================================================


@upload_bp.route("/avatar", methods=["POST"])
@jwt_required()
@upload_rate_limit
def upload_avatar():
    """
    Upload user avatar with multiple sizes
    POST /api/upload/avatar
    Auth required (JWT)
    Accept: jpg, png, webp
    Max: 10MB
    Generates: small (50x50), medium (150x150), large (400x400)
    """
    temp_files = []

    try:
        # Get user_id from JWT using get_jwt_identity() - this gets 'sub' claim
        user_id = get_jwt_identity()

        if not user_id:
            return jsonify(
                {"success": False, "message": "Invalid token - user not found"}
            ), 401

        # Check if file is present
        if "file" not in request.files:
            return jsonify({"success": False, "message": "No file provided"}), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({"success": False, "message": "No file selected"}), 400

        # Validate file type
        allowed_extensions = {"jpg", "jpeg", "png", "webp"}
        file_ext = (
            file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        )

        if file_ext not in allowed_extensions:
            return jsonify(
                {
                    "success": False,
                    "message": "Invalid file type. Allowed: jpg, png, webp",
                }
            ), 400

        # Read file data
        file_data = file.read()

        # Check file size (max 10MB)
        file_size_mb = len(file_data) / (1024 * 1024)
        if file_size_mb > 10:
            return jsonify(
                {
                    "success": False,
                    "message": f"File too large: {file_size_mb:.2f}MB (max: 10MB)",
                }
            ), 400

        # Validate image
        validation = file_validator.validate_image(file_data, file.filename)
        if not validation.get("valid", False):
            return jsonify(
                {"success": False, "message": validation.get("error", "Invalid image")}
            ), 400

        # Process image to all 3 sizes
        processed_images = image_processor.process_avatar(file_data)

        if "error" in processed_images:
            return jsonify(
                {"success": False, "message": processed_images["error"]}
            ), 500

        # Get R2 paths for all sizes using user_id
        avatar_paths = r2_service.get_avatar_paths(user_id)

        # Delete old avatars if they exist
        for size, path in avatar_paths.items():
            if r2_service.file_exists(path):
                r2_service.delete_file(path)
                logger.info(f"Deleted old avatar: {path}")

        # Upload all sizes to R2
        uploaded_urls = {}
        for size, image_data in processed_images.items():
            path = avatar_paths[size]
            result = r2_service.upload_file(image_data, path, content_type="image/jpeg")
            if result.get("success"):
                uploaded_urls[size] = result.get("url")

        if not uploaded_urls:
            return jsonify(
                {"success": False, "message": "Failed to upload avatars"}
            ), 500

        # Update user avatar URLs in database
        from config.database import supabase

        supabase.table("users").update(
            {
                "avatar_small_url": uploaded_urls.get("small"),
                "avatar_medium_url": uploaded_urls.get("medium"),
                "avatar_large_url": uploaded_urls.get("large"),
                "profile_pic": uploaded_urls.get("medium"),
                "updated_at": datetime.utcnow().isoformat(),
            }
        ).eq("id", user_id).execute()

        logger.info(
            f"Avatar uploaded: user={user_id}, sizes={list(uploaded_urls.keys())}"
        )

        return jsonify(
            {
                "success": True,
                "message": "Avatar uploaded successfully",
                "data": {
                    "avatar_small_url": uploaded_urls.get("small"),
                    "avatar_medium_url": uploaded_urls.get("medium"),
                    "avatar_large_url": uploaded_urls.get("large"),
                    "user_id": user_id,
                },
            }
        ), 200

    except Exception as e:
        logger.error(f"Avatar upload error: {str(e)}")
        return jsonify({"success": False, "message": f"Upload failed: {str(e)}"}), 500
    finally:
        # Clean up temp files
        cleanup_temp_files(*temp_files)


# ============================================================================
# Cover Photo Upload - FIXED with proper JWT
# ============================================================================


@upload_bp.route("/cover", methods=["POST"])
@jwt_required()
@upload_rate_limit
def upload_cover():
    """
    Upload user cover photo
    POST /api/upload/cover
    Auth required (JWT)
    Accept: jpg, png, webp
    Max: 10MB
    Resize: 1920x1080
    """
    temp_files = []

    try:
        # Get user_id from JWT
        user_id = get_jwt_identity()

        if not user_id:
            return jsonify(
                {"success": False, "message": "Invalid token - user not found"}
            ), 401

        # Check if file is present
        if "file" not in request.files:
            return jsonify({"success": False, "message": "No file provided"}), 400

        file = request.files["file"]

        if file.filename == "":
            return jsonify({"success": False, "message": "No file selected"}), 400

        # Validate file type
        allowed_extensions = {"jpg", "jpeg", "png", "webp"}
        file_ext = (
            file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        )

        if file_ext not in allowed_extensions:
            return jsonify(
                {
                    "success": False,
                    "message": "Invalid file type. Allowed: jpg, png, webp",
                }
            ), 400

        # Read file data
        file_data = file.read()

        # Check file size
        file_size_mb = len(file_data) / (1024 * 1024)
        if file_size_mb > 10:
            return jsonify(
                {
                    "success": False,
                    "message": f"File too large: {file_size_mb:.2f}MB (max: 10MB)",
                }
            ), 400

        # Process image - resize to cover size
        processed_data = image_processor.process_cover(file_data)

        if not processed_data:
            return jsonify(
                {"success": False, "message": "Image processing failed"}
            ), 500

        # Get R2 path
        r2_path = r2_service.get_cover_path(user_id)

        # Delete old cover if exists
        if r2_service.file_exists(r2_path):
            r2_service.delete_file(r2_path)
            logger.info(f"Deleted old cover: {r2_path}")

        # Upload to R2
        result = r2_service.upload_file(
            processed_data, r2_path, content_type="image/jpeg"
        )

        if not result.get("success"):
            return jsonify(
                {"success": False, "message": result.get("error", "Upload failed")}
            ), 500

        # Update user cover in database
        from config.database import supabase

        supabase.table("users").update(
            {
                "cover_photo": result.get("url"),
                "updated_at": datetime.utcnow().isoformat(),
            }
        ).eq("id", user_id).execute()

        logger.info(f"Cover uploaded: user={user_id}, url={result.get('url')}")

        return jsonify(
            {
                "success": True,
                "message": "Cover photo uploaded successfully",
                "data": {"cover_url": result.get("url"), "user_id": user_id},
            }
        ), 200

    except Exception as e:
        logger.error(f"Cover upload error: {str(e)}")
        return jsonify({"success": False, "message": f"Upload failed: {str(e)}"}), 500
    finally:
        cleanup_temp_files(*temp_files)


# ============================================================================
# Video Upload - FIXED with proper JWT
# ============================================================================


@upload_bp.route("/video", methods=["POST"])
@jwt_required()
@upload_rate_limit
def upload_video():
    """
    Upload user video — async thumbnail generation, storage quota enforced.
    POST /api/upload/video
    Auth required (JWT)
    Accept: mp4, mov, avi
    Max: 500MB
    Thumbnails generated asynchronously via Job A.
    """
    temp_files = []
    temp_video_path = None
    video_uuid = None
    user_id = None
    uploaded_to_r2 = False
    video_paths = None

    try:
        # Get user_id from JWT
        user_id = get_jwt_identity()

        if not user_id:
            return jsonify(
                {"success": False, "message": "Invalid token - user not found"}
            ), 401

        # Check if file is present (supports both 'file' and 'video' field names)
        file = request.files.get("file") or request.files.get("video")
        if not file:
            return jsonify({"success": False, "message": "No video file provided"}), 400

        if file.filename == "":
            return jsonify({"success": False, "message": "No file selected"}), 400

        # Validate file type
        allowed_extensions = {"mp4", "mov", "avi", "mkv", "webm", "m4v"}
        file_ext = (
            file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        )

        if file_ext not in allowed_extensions:
            return jsonify(
                {
                    "success": False,
                    "message": f"Invalid file type '{file_ext}'. Allowed: {', '.join(sorted(allowed_extensions))}",
                }
            ), 400

        # Save to temp file
        temp_video_path = save_temp_file(file)
        temp_files.append(temp_video_path)

        # Check file size
        file_size = os.path.getsize(temp_video_path)
        file_size_mb = file_size / (1024 * 1024)

        if file_size_mb > 500:
            return jsonify(
                {
                    "success": False,
                    "message": f"Video too large: {file_size_mb:.2f}MB (max: 500MB)",
                }
            ), 400

        # Check user storage quota (prevents gas/running out of R2 space)
        storage_check = storage_monitor.check_user_storage_limit(user_id, file_size)
        if not storage_check["within_limit"]:
            logger.warning(
                f"User {user_id} exceeded storage quota: {storage_check}"
            )
            return jsonify(
                {
                    "success": False,
                    "message": f"Storage limit reached ({storage_check['limit_gb']}GB). "
                    f"You've used {storage_check['current_gb']}GB. "
                    "Delete some videos to free up space.",
                    "data": {"storage": storage_check},
                }
            ), 403

        # Get video info
        video_info = video_processor.get_video_info(temp_video_path)

        if "error" in video_info:
            return jsonify(
                {"success": False, "message": f"Invalid video: {video_info['error']}"}
            ), 400

        # Generate video UUID
        video_uuid = str(uuid.uuid4())

        # Get video paths
        video_paths = r2_service.get_video_paths(user_id, video_uuid)

        # Upload original video to R2
        original_result = r2_service.upload_file_from_path(
            temp_video_path, video_paths["original"]
        )

        if not original_result.get("success"):
            return jsonify(
                {
                    "success": False,
                    "message": f"Video upload failed: {original_result.get('error')}",
                }
            ), 500

        uploaded_to_r2 = True

        # Record upload in storage monitor
        storage_monitor.record_upload(user_id, file_size, "video")

        # Insert video record into database (thumbnails will be added async)
        from config.database import supabase

        video_data = {
            "id": video_uuid,
            "user_id": user_id,
            "title": f"Video {datetime.utcnow().strftime('%Y-%m-%d %H:%M')}",
            "description": "",
            "video_url": original_result.get("url"),
            "thumbnail_url": None,
            "thumbnail_small_url": None,
            "duration": video_info.get("duration", 0),
            "width": video_info.get("width", 0),
            "height": video_info.get("height", 0),
            "file_size": file_size,
            "status": "approved",
            "processing_status": "pending",
            "privacy": "public",
            "allow_comments": True,
            "allow_duet": True,
            "allow_stitch": True,
            "allow_download": True,
            "is_deleted": False,
            "language": "ne",
            "is_front_camera": request.form.get('is_front_camera', 'false').lower() in ('true', '1', 'yes'),
            "created_at": datetime.utcnow().isoformat(),
        }

        try:
            supabase.table("videos").insert(video_data).execute()
        except Exception as db_err:
            # DB insert failed — clean up the R2 video we just uploaded
            logger.error(f"DB insert failed for video {video_uuid}: {db_err}")
            try:
                r2_service.delete_file(video_paths["original"])
                uploaded_to_r2 = False
            except Exception:
                pass
            return jsonify({"success": False, "message": "Failed to create video record"}), 500

        # Enqueue async processing (thumbnail gen, HLS, audio extraction)
        from jobs.job_queue import job_queue

        try:
            job_queue.enqueue_video_fast_process(video_uuid, user_id, "Untitled")
            logger.info(f"Enqueued fast processing for direct-upload video {video_uuid}")
        except Exception as e:
            logger.warning(f"Failed to enqueue processing for {video_uuid}: {e}")

        logger.info(f"Video uploaded: video={video_uuid}, user={user_id}")

        return jsonify(
            {
                "success": True,
                "message": "Video uploaded successfully — processing in background",
                "data": {
                    "video_id": video_uuid,
                    "video_url": original_result.get("url"),
                    "thumbnail_url": None,
                    "duration": video_info.get("duration", 0),
                    "width": video_info.get("width", 0),
                    "height": video_info.get("height", 0),
                    "processing_status": "pending",
                },
            }
        ), 201

    except Exception as e:
        logger.error(f"Video upload error: {str(e)}")
        # If we already uploaded to R2, try to clean up (prevents orphaned files/gas)
        if uploaded_to_r2 and user_id and video_uuid:
            try:
                folder_path = r2_service.get_video_folder_path(user_id, video_uuid)
                r2_service.delete_folder(folder_path)
                logger.info(f"Cleaned up R2 artifacts for failed upload {video_uuid}")
            except Exception:
                pass
        return jsonify({"success": False, "message": f"Upload failed: {str(e)}"}), 500
    finally:
        # Clean up temp files
        cleanup_temp_files(*temp_files)


# ============================================================================
# Delete Video
# ============================================================================


@upload_bp.route("/video/<video_uuid>", methods=["DELETE"])
@jwt_required()
def delete_video(video_uuid):
    """Delete user video"""
    try:
        user_id = get_jwt_identity()

        # Get video to check ownership
        from config.database import supabase

        video = supabase.table("videos").select("*").eq("id", video_uuid).execute()

        if not video.data:
            return jsonify({"success": False, "message": "Video not found"}), 404

        if video.data[0].get("user_id") != user_id:
            return jsonify(
                {"success": False, "message": "Not authorized to delete this video"}
            ), 403

        # Get video folder path
        folder_path = r2_service.get_video_folder_path(user_id, video_uuid)

        # Delete folder from R2
        result = r2_service.delete_folder(folder_path)

        if not result.get("success"):
            return jsonify(
                {"success": False, "message": result.get("error", "Delete failed")}
            ), 500

        # Delete from database
        supabase.table("videos").delete().eq("id", video_uuid).execute()

        logger.info(f"Video deleted: video={video_uuid}, user={user_id}")

        return jsonify(
            {
                "success": True,
                "message": "Video deleted successfully",
                "deleted_files": result.get("deleted_count", 0),
            }
        ), 200

    except Exception as e:
        logger.error(f"Video delete error: {str(e)}")
        return jsonify({"success": False, "message": f"Delete failed: {str(e)}"}), 500


# ============================================================================
# Health Check
# ============================================================================


@upload_bp.route("/health", methods=["GET"])
def upload_health():
    """Health check endpoint"""
    return jsonify(
        {
            "success": True,
            "data": {
                "status": "ok",
                "service": "upload",
                "r2_bucket": r2_service.bucket,
            },
        }
    ), 200


# ============================================================================
# Chunked Upload - Initialize
# ============================================================================


CHUNK_SIZE = 5 * 1024 * 1024


@upload_bp.route("/init", methods=["POST"])
@jwt_required()
@upload_rate_limit
def init_chunked_upload():
    """
    Initialize a chunked upload session
    POST /api/upload/init
    Auth required (JWT)
    Rate-limited: 5/min (prevents storage drain / gas)
    """
    try:
        user_id = get_jwt_identity()
        data = request.get_json()

        if not data:
            return jsonify({"success": False, "message": "Request body required"}), 400

        filename = data.get("filename", "").strip()
        file_size = data.get("file_size", 0)
        total_chunks = data.get("total_chunks", 0)
        checksum = data.get("checksum", "")

        if not filename:
            return jsonify({"success": False, "message": "filename is required"}), 400

        if not file_size or file_size <= 0:
            return jsonify(
                {"success": False, "message": "file_size must be positive"}
            ), 400

        if file_size > 500 * 1024 * 1024:
            return jsonify(
                {
                    "success": False,
                    "message": f"File too large: {file_size / (1024 * 1024):.2f}MB (max: 500MB)",
                }
            ), 400

        if not total_chunks or total_chunks < 1:
            return jsonify(
                {"success": False, "message": "total_chunks must be at least 1"}
            ), 400

        if not checksum:
            return jsonify({"success": False, "message": "checksum is required"}), 400

        # Check user storage quota (prevents gas)
        storage_check = storage_monitor.check_user_storage_limit(user_id, file_size)
        if not storage_check["within_limit"]:
            logger.warning(
                f"User {user_id} exceeded storage quota: {storage_check}"
            )
            return jsonify(
                {
                    "success": False,
                    "message": f"Storage limit reached ({storage_check['limit_gb']}GB). "
                    f"You've used {storage_check['current_gb']}GB. "
                    "Delete some videos to free up space.",
                    "data": {"storage": storage_check},
                }
            ), 403

        description = data.get("description", "")
        sound_id = data.get("sound_id")
        privacy = data.get("privacy", "public")
        allow_comments = data.get("allow_comments", True)
        is_front_camera = data.get("is_front_camera", False)

        from services.upload_session_manager import upload_session_manager

        session = upload_session_manager.create_session(
            user_id=user_id,
            filename=filename,
            file_size=file_size,
            total_chunks=total_chunks,
            checksum=checksum,
            description=description,
            sound_id=sound_id,
            privacy=privacy,
            allow_comments=allow_comments,
            is_front_camera=is_front_camera,
        )

        return jsonify(
            {
                "success": True,
                "message": "Upload session initialized",
                "data": {
                    "upload_id": session["id"],
                    "chunk_size": CHUNK_SIZE,
                    "total_chunks": total_chunks,
                    "file_size": file_size,
                    "filename": filename,
                    "expires_at": session["expires_at"],
                },
            }
        ), 201

    except Exception as e:
        logger.error(f"Init chunked upload error: {str(e)}")
        return jsonify({"success": False, "message": str(e)}), 500


# ============================================================================
# Chunked Upload - Upload Chunk
# ============================================================================


@upload_bp.route("/<upload_id>/chunk/<int:chunk_index>", methods=["POST"])
@jwt_required()
def upload_chunk(upload_id, chunk_index):
    """
    Upload a single chunk
    POST /api/upload/<upload_id>/chunk/<chunk_index>
    Auth required (JWT)
    Accept: multipart/form-data with 'chunk' field
    """
    temp_path = None

    try:
        user_id = get_jwt_identity()

        from services.upload_session_manager import (
            upload_session_manager,
            UploadSessionNotFoundError,
            UploadSessionExpiredError,
        )

        session = upload_session_manager.get_session(upload_id)

        if session["user_id"] != user_id:
            return jsonify({"success": False, "message": "Not authorized"}), 403

        if chunk_index < 0 or chunk_index >= session["total_chunks"]:
            return jsonify(
                {
                    "success": False,
                    "message": f"Invalid chunk index: {chunk_index} (0-{session['total_chunks'] - 1})",
                }
            ), 400

        if "chunk" not in request.files:
            return jsonify({"success": False, "message": "No chunk file provided"}), 400

        chunk_file = request.files["chunk"]
        chunk_data = chunk_file.read()

        if len(chunk_data) > CHUNK_SIZE:
            return jsonify(
                {
                    "success": False,
                    "message": f"Chunk too large: {len(chunk_data)} bytes (max: {CHUNK_SIZE})",
                }
            ), 400

        chunk_checksum = hashlib.md5(chunk_data).hexdigest()
        expected_checksum = request.headers.get("X-Chunk-Checksum", "")

        if expected_checksum and chunk_checksum != expected_checksum:
            return jsonify(
                {
                    "success": False,
                    "message": f"Chunk checksum mismatch: got {chunk_checksum}, expected {expected_checksum}",
                }
            ), 400

        from services.r2_service import r2_service

        chunk_r2_path = f"ars/uploads/{upload_id}/chunk_{chunk_index:03d}"
        r2_service.upload_file(chunk_data, chunk_r2_path)

        result = upload_session_manager.mark_chunk_received(
            upload_id, chunk_index, chunk_data
        )

        status_code = 200
        if result.get("duplicate"):
            status_code = 409

        return jsonify(
            {
                "success": True,
                "message": "Chunk uploaded"
                if not result.get("duplicate")
                else "Chunk already received",
                "data": {
                    "upload_id": upload_id,
                    "chunk_index": chunk_index,
                    "received_chunks": result["received_chunks"],
                    "total_chunks": result["total_chunks"],
                    "duplicate": result.get("duplicate", False),
                },
            }
        ), status_code

    except UploadSessionNotFoundError as e:
        return jsonify({"success": False, "message": str(e)}), 404
    except UploadSessionExpiredError as e:
        return jsonify({"success": False, "message": str(e)}), 410
    except Exception as e:
        logger.error(f"Chunk upload error: {str(e)}")
        return jsonify(
            {"success": False, "message": f"Chunk upload failed: {str(e)}"}
        ), 500
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass


# ============================================================================
# Chunked Upload - Session Status
# ============================================================================


@upload_bp.route("/<upload_id>/status", methods=["GET"])
@jwt_required()
def get_upload_status(upload_id):
    """
    Get upload session status (used for resume logic)
    GET /api/upload/<upload_id>/status
    Auth required (JWT)
    """
    try:
        user_id = get_jwt_identity()

        from services.upload_session_manager import (
            upload_session_manager,
            UploadSessionNotFoundError,
            UploadSessionExpiredError,
        )

        session = upload_session_manager.get_session(upload_id)

        if session["user_id"] != user_id:
            return jsonify({"success": False, "message": "Not authorized"}), 403

        from services.upload_session_manager import upload_session_manager as usm

        return jsonify(
            {
                "success": True,
                "data": {
                    "upload_id": session["id"],
                    "filename": session["filename"],
                    "file_size": session["file_size"],
                    "total_chunks": session["total_chunks"],
                    "received_chunks": session.get("received_chunks") or [],
                    "missing_chunks": usm.get_missing_chunks(upload_id),
                    "status": session["status"],
                    "created_at": session["created_at"],
                    "expires_at": session["expires_at"],
                },
            }
        ), 200

    except UploadSessionNotFoundError as e:
        return jsonify({"success": False, "message": str(e)}), 404
    except UploadSessionExpiredError as e:
        return jsonify({"success": False, "message": str(e)}), 410
    except Exception as e:
        logger.error(f"Get upload status error: {str(e)}")
        return jsonify({"success": False, "message": str(e)}), 500


# ============================================================================
# Chunked Upload - Complete
# ============================================================================


@upload_bp.route("/<upload_id>/complete", methods=["POST"])
@jwt_required()
@upload_rate_limit
def complete_chunked_upload(upload_id):
    """
    Complete a chunked upload - reassemble chunks and create video record
    POST /api/upload/<upload_id>/complete
    Auth required (JWT)
    """
    try:
        user_id = get_jwt_identity()

        from services.upload_session_manager import (
            upload_session_manager,
            UploadSessionNotFoundError,
            UploadSessionExpiredError,
        )

        session = upload_session_manager.get_session(upload_id)

        if session["user_id"] != user_id:
            return jsonify({"success": False, "message": "Not authorized"}), 403

        # Re-check storage quota at completion time (race condition: user's
        # quota may have been consumed by other uploads since session init)
        file_size = session.get("file_size", 0)
        storage_check = storage_monitor.check_user_storage_limit(user_id, file_size)
        if not storage_check["within_limit"]:
            logger.warning(
                f"User {user_id} exceeded storage quota at upload complete: {storage_check}"
            )
            return jsonify(
                {
                    "success": False,
                    "message": f"Storage limit reached ({storage_check['limit_gb']}GB). "
                    f"Delete some videos to free up space.",
                }
            ), 403

        missing = upload_session_manager.get_missing_chunks(upload_id)
        if missing:
            return jsonify(
                {
                    "success": False,
                    "message": f"Missing {len(missing)} chunks",
                    "data": {"missing_chunks": missing},
                }
            ), 400

        thumbnail_data = None
        if "thumbnail" in request.files:
            thumbnail_file = request.files["thumbnail"]
            thumbnail_data = thumbnail_file.read()

        description = request.form.get("description") or session.get("description", "")
        sound_id = request.form.get("sound_id") or session.get("sound_id")
        is_front_camera = session.get("is_front_camera", False)

        from services.chunk_reassembly_service import ChunkReassemblyService

        reassembly = ChunkReassemblyService()
        result = reassembly.reassemble(
            upload_id=upload_id,
            user_id=user_id,
            filename=session["filename"],
            description=description,
            sound_id=sound_id,
            privacy=session.get("privacy", "public"),
            allow_comments=session.get("allow_comments", True),
            thumbnail_data=thumbnail_data,
            file_size=session["file_size"],
            is_front_camera=is_front_camera,
        )

        upload_session_manager.mark_completed(upload_id, video_id=result["video_id"])

        # Clean up chunk files from R2 to save storage (prevents gas/running out of space)
        try:
            reassembly.cleanup_chunks(upload_id)
            logger.info(f"Cleaned up chunk files for upload {upload_id}")
        except Exception as e:
            logger.warning(f"Failed to clean up chunks for {upload_id}: {e}")

        from jobs.job_queue import job_queue

        try:
            job_queue.enqueue_video_fast_process(
                result["video_id"],
                user_id,
                description.split("\n")[0][:100] or "Untitled",
            )
        except Exception as e:
            logger.warning(f"Failed to enqueue video processing: {e}")

        return jsonify(
            {
                "success": True,
                "message": "Upload completed successfully",
                "data": {
                    "video_id": result["video_id"],
                    "video_url": result["video_url"],
                    "thumbnail_url": result.get("thumbnail_url"),
                    "processing_status": "pending",
                },
            }
        ), 200

    except UploadSessionNotFoundError as e:
        return jsonify({"success": False, "message": str(e)}), 404
    except UploadSessionExpiredError as e:
        return jsonify({"success": False, "message": str(e)}), 410
    except Exception as e:
        logger.error(f"Complete upload error: {str(e)}")
        return jsonify({"success": False, "message": f"Complete failed: {str(e)}"}), 500


# ============================================================================
# Register Blueprint
# ============================================================================


def register_upload_routes(app):
    """Register upload routes with Flask app"""
    app.register_blueprint(upload_bp, url_prefix="/api/upload")
    logger.info("Upload routes registered")
