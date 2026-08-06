"""
Upload Session Manager - Manages chunked upload sessions.

Tracks session state, received chunks, and expiration for resumable
chunked uploads. Uses Supabase for persistence and R2 for chunk storage.
"""

import uuid
import hashlib
import logging
from datetime import datetime, timedelta, timezone

from config.database import supabase_service

logger = logging.getLogger(__name__)

UPLOAD_ID_PREFIX = "upl_"
SESSION_TTL_HOURS = 24
MAX_FILE_SIZE_BYTES = 500 * 1024 * 1024


class UploadSessionError(Exception):
    pass


class UploadSessionNotFoundError(UploadSessionError):
    pass


class UploadSessionExpiredError(UploadSessionError):
    pass


class UploadSessionCompleteError(UploadSessionError):
    pass


class UploadSessionManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

    def _generate_upload_id(self):
        return f"{UPLOAD_ID_PREFIX}{uuid.uuid4().hex}"

    def create_session(
        self,
        user_id,
        filename,
        file_size,
        total_chunks,
        checksum,
        description="",
        sound_id=None,
        privacy="public",
        allow_comments=True,
        is_front_camera=False,
    ):
        if file_size > MAX_FILE_SIZE_BYTES:
            raise UploadSessionError(
                f"File too large: {file_size / (1024 * 1024):.2f}MB (max: 500MB)"
            )

        if total_chunks < 1:
            raise UploadSessionError("total_chunks must be at least 1")

        upload_id = self._generate_upload_id()
        expires_at = datetime.now(timezone.utc) + timedelta(hours=SESSION_TTL_HOURS)

        session_data = {
            "id": upload_id,
            "user_id": user_id,
            "filename": filename,
            "file_size": file_size,
            "total_chunks": total_chunks,
            "received_chunks": [],
            "checksum": checksum,
            "description": description,
            "sound_id": sound_id,
            "privacy": privacy,
            "allow_comments": allow_comments,
            "is_front_camera": is_front_camera,
            "status": "in_progress",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": expires_at.isoformat(),
        }

        try:
            from utils.db_compat import insert_compat

            insert_compat(supabase_service, "upload_sessions", session_data)
            logger.info(
                f"Upload session created: {upload_id} for user {user_id}, "
                f"file={filename}, chunks={total_chunks}"
            )
            return session_data
        except Exception as e:
            logger.error(f"Failed to create upload session: {e}")
            raise UploadSessionError(f"Failed to create session: {str(e)}")

    def get_session(self, upload_id):
        try:
            result = (
                supabase_service.table("upload_sessions")
                .select("*")
                .eq("id", upload_id)
                .execute()
            )
            if not result.data:
                raise UploadSessionNotFoundError(f"Session not found: {upload_id}")

            session = result.data[0]
            self._check_expired(session)
            return session
        except UploadSessionNotFoundError:
            raise
        except UploadSessionError:
            raise
        except Exception as e:
            logger.error(f"Failed to get session {upload_id}: {e}")
            raise UploadSessionError(f"Failed to get session: {str(e)}")

    def _check_expired(self, session):
        if session.get("status") == "expired":
            raise UploadSessionExpiredError(
                f"Upload session {session['id']} has expired"
            )

        expires_at = session.get("expires_at")
        if expires_at:
            if isinstance(expires_at, str):
                expires_at = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            if datetime.now(timezone.utc) >= expires_at:
                self._mark_expired(session["id"])
                raise UploadSessionExpiredError(
                    f"Upload session {session['id']} has expired"
                )

    def mark_chunk_received(self, upload_id, chunk_index, chunk_data):
        session = self.get_session(upload_id)

        if session.get("status") != "in_progress":
            raise UploadSessionCompleteError(
                f"Session {upload_id} is not in progress (status: {session.get('status')})"
            )

        received = session.get("received_chunks") or []
        if chunk_index in received:
            logger.info(
                f"Duplicate chunk {chunk_index} for session {upload_id} (treating as success)"
            )
            return {
                "received_chunks": received,
                "total_chunks": session["total_chunks"],
                "duplicate": True,
            }

        chunk_checksum = hashlib.md5(chunk_data).hexdigest()

        new_received = sorted(received + [chunk_index])
        try:
            supabase_service.table("upload_sessions").update(
                {"received_chunks": new_received}
            ).eq("id", upload_id).execute()
            logger.info(
                f"Chunk {chunk_index}/{session['total_chunks']} received for session {upload_id}"
            )
            return {
                "received_chunks": new_received,
                "total_chunks": session["total_chunks"],
                "duplicate": False,
            }
        except Exception as e:
            logger.error(f"Failed to mark chunk {chunk_index} received: {e}")
            raise UploadSessionError(f"Failed to update chunk status: {str(e)}")

    def is_complete(self, upload_id):
        session = self.get_session(upload_id)
        received = session.get("received_chunks") or []
        total = session.get("total_chunks", 0)
        return len(received) == total

    def get_missing_chunks(self, upload_id):
        session = self.get_session(upload_id)
        received = set(session.get("received_chunks") or [])
        total = session.get("total_chunks", 0)
        return sorted([i for i in range(total) if i not in received])

    def mark_completed(self, upload_id, video_id=None):
        update = {
            "status": "completed",
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }
        if video_id:
            update["video_id"] = video_id

        try:
            supabase_service.table("upload_sessions").update(update).eq(
                "id", upload_id
            ).execute()
            logger.info(f"Upload session {upload_id} marked as completed")
        except Exception as e:
            logger.error(f"Failed to mark session {upload_id} as completed: {e}")
            raise UploadSessionError(f"Failed to complete session: {str(e)}")

    def _mark_expired(self, upload_id):
        try:
            supabase_service.table("upload_sessions").update({"status": "expired"}).eq(
                "id", upload_id
            ).execute()
            logger.info(f"Upload session {upload_id} marked as expired")
        except Exception as e:
            logger.error(f"Failed to mark session {upload_id} as expired: {e}")

    def expire_stale_sessions(self):
        try:
            now = datetime.now(timezone.utc).isoformat()
            result = (
                supabase_service.table("upload_sessions")
                .select("id")
                .eq("status", "in_progress")
                .lt("expires_at", now)
                .execute()
            )

            stale_ids = [s["id"] for s in (result.data or [])]
            if not stale_ids:
                logger.info("No stale upload sessions to expire")
                return []

            supabase_service.table("upload_sessions").update({"status": "expired"}).in_(
                "id", stale_ids
            ).execute()

            logger.info(f"Expired {len(stale_ids)} stale upload sessions")
            return stale_ids
        except Exception as e:
            logger.error(f"Failed to expire stale sessions: {e}")
            return []


upload_session_manager = UploadSessionManager()
