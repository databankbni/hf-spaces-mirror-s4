"""
Chunk Reassembly Service - Reassembles uploaded chunks into the final video file.

Downloads chunks from R2 temp storage in order, concatenates them,
uploads the final video and thumbnail, then cleans up chunk files.
"""

import os
import uuid
import tempfile
import logging
import shutil
from datetime import datetime, timezone

from services.r2_service import r2_service
from config.database import supabase_service

logger = logging.getLogger(__name__)


class ChunkReassemblyError(Exception):
    pass


class ChunkReassemblyService:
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

    def reassemble(
        self,
        upload_id,
        user_id,
        filename,
        description="",
        sound_id=None,
        privacy="public",
        allow_comments=True,
        thumbnail_data=None,
        file_size=0,
        is_front_camera=False,
    ):
        temp_dir = None

        try:
            from services.upload_session_manager import upload_session_manager

            session = upload_session_manager.get_session(upload_id)
            total_chunks = session["total_chunks"]

            temp_dir = tempfile.mkdtemp(prefix=f"reassemble_{upload_id}_")
            output_path = os.path.join(temp_dir, filename)

            logger.info(f"Reassembling {total_chunks} chunks for upload {upload_id}")

            with open(output_path, "wb") as outfile:
                for i in range(total_chunks):
                    chunk_r2_path = f"ars/uploads/{upload_id}/chunk_{i:03d}"
                    chunk_local_path = os.path.join(temp_dir, f"chunk_{i:03d}")

                    try:
                        r2_service.client.download_file(
                            r2_service.bucket, chunk_r2_path, chunk_local_path
                        )
                    except Exception as e:
                        raise ChunkReassemblyError(
                            f"Failed to download chunk {i} from R2: {e}"
                        )

                    with open(chunk_local_path, "rb") as chunk_file:
                        shutil.copyfileobj(chunk_file, outfile)

                    os.remove(chunk_local_path)

            video_id = str(uuid.uuid4())

            video_paths = r2_service.get_video_paths(user_id, video_id)

            upload_result = r2_service.upload_file_from_path(
                output_path, video_paths["original"]
            )
            if not upload_result.get("success"):
                raise ChunkReassemblyError(
                    f"Failed to upload reassembled video: {upload_result.get('error')}"
                )

            video_url = upload_result["url"]
            thumbnail_url = None

            if thumbnail_data:
                thumb_result = r2_service.upload_file(
                    thumbnail_data,
                    video_paths["thumbnail"],
                    content_type="image/jpeg",
                )
                if thumb_result.get("success"):
                    thumbnail_url = thumb_result["url"]

            ext = os.path.splitext(filename)[1].lower()
            video_data = {
                "id": video_id,
                "user_id": user_id,
                "title": description.split("\n")[0][:100]
                if description and description.strip()
                else f"Video {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}",
                "description": description,
                "video_url": video_url,
                "thumbnail_url": thumbnail_url,
                "duration": 0,
                "file_size": file_size,
                "width": 0,
                "height": 0,
                "status": "approved",
                "processing_status": "pending",
                "privacy": privacy,
                "allow_comments": allow_comments,
                "allow_duet": True,
                "allow_stitch": True,
                "allow_download": True,
                "is_deleted": False,
                "language": "ne",
                "is_front_camera": is_front_camera,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }

            if sound_id:
                video_data["sound_id"] = sound_id

            from utils.db_compat import insert_compat

            insert_compat(supabase_service, "videos", video_data)

            logger.info(
                f"Reassembled video {video_id} for user {user_id} from upload {upload_id}"
            )

            return {
                "video_id": video_id,
                "video_url": video_url,
                "thumbnail_url": thumbnail_url,
                "success": True,
            }

        except ChunkReassemblyError:
            raise
        except Exception as e:
            logger.error(f"Reassembly failed for upload {upload_id}: {e}")
            raise ChunkReassemblyError(f"Reassembly failed: {str(e)}")
        finally:
            if temp_dir and os.path.exists(temp_dir):
                try:
                    shutil.rmtree(temp_dir)
                except Exception as e:
                    logger.warning(f"Failed to clean up temp dir {temp_dir}: {e}")

    def cleanup_chunks(self, upload_id):
        try:
            from services.upload_session_manager import upload_session_manager

            session = upload_session_manager.get_session(upload_id)
            total_chunks = session["total_chunks"]

            folder_path = f"ars/uploads/{upload_id}/"
            r2_service.delete_folder(folder_path)

            logger.info(
                f"Cleaned up chunks for upload {upload_id} ({total_chunks} chunks)"
            )
            return True
        except Exception as e:
            logger.error(f"Failed to clean up chunks for {upload_id}: {e}")
            return False
