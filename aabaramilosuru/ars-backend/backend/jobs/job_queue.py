"""
Job Queue - Background job processing for ARS Nepal app
Handles video transcoding, notifications, and cleanup jobs

Architecture (Phase 1 - "720p first, rest later"):
  Job A (video_fast_process): Download → HLS remux/encode → parallel upload → PLAYABLE
  Job B (video_audio_process): Download → audio extract → fingerprint/dedup → COMPLETED
"""

import os
import uuid
import time
import logging
import threading
import queue
import tempfile
import shutil
from datetime import datetime
from functools import wraps
from concurrent.futures import ThreadPoolExecutor, as_completed

logger = logging.getLogger(__name__)


class JobQueue:
    """
    Background job queue using threading
    Handles video processing, notifications, and cleanup
    """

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
        self.job_queue = queue.Queue()
        self.worker_thread = None
        self.running = False
        self.max_workers = int(os.getenv("MAX_JOB_WORKERS", 2))

        # Start worker thread
        self._start_worker()

        # Start scheduled cleanup timer
        self._start_scheduler()

        logger.info(f"Job queue initialized with {self.max_workers} workers")

    def _start_worker(self):
        """Start background worker thread"""
        if self.running:
            return

        self.running = True
        self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
        self.worker_thread.start()

    def _start_scheduler(self):
        """Start scheduled task timer (hourly upload session cleanup)"""

        def scheduler_loop():
            while self.running:
                try:
                    time.sleep(3600)
                    self.enqueue_upload_session_cleanup()
                except Exception:
                    pass

        scheduler_thread = threading.Thread(target=scheduler_loop, daemon=True)
        scheduler_thread.start()

    def _worker_loop(self):
        """Main worker loop"""
        while self.running:
            try:
                job = self.job_queue.get(timeout=1)
                self._process_job(job)
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Worker loop error: {str(e)}")

    def _process_job(self, job):
        """Process a single job"""
        job_type = job.get("type")
        job_id = job.get("id")

        logger.info(f"Processing job: {job_type} ({job_id})")

        try:
            if job_type == "video_transcode":
                self._process_video_transcode(job)
            elif job_type == "video_process_full":
                self._process_video_full(job)
            elif job_type == "video_fast_process":
                self._process_video_fast(job)
            elif job_type == "video_audio_process":
                self._process_video_audio(job)
            elif job_type == "thumbnail_generate":
                self._process_thumbnail(job)
            elif job_type == "notification":
                self._process_notification(job)
            elif job_type == "cleanup":
                self._process_cleanup(job)
            elif job_type == "analytics":
                self._process_analytics(job)
            else:
                logger.warning(f"Unknown job type: {job_type}")

        except Exception as e:
            logger.error(f"Job processing error: {str(e)}")
            self._handle_job_failure(job, str(e))

    def _process_video_transcode(self, job):
        """Process video transcoding job"""
        from services.r2_service import r2_service
        from services.video_processor_service import video_processor

        video_path = job.get("video_path")
        video_uuid = job.get("video_uuid")
        user_uuid = job.get("user_uuid")
        callback_url = job.get("callback_url")

        # Process video
        result = video_processor.process_video(video_path, video_uuid, user_uuid)

        if result["success"]:
            # Upload transcoded versions to R2
            temp_dir = result["temp_dir"]

            # Upload thumbnails
            for thumb_type, thumb_data in result["thumbnails"].items():
                if thumb_data.get("success"):
                    r2_path = r2_service.get_video_paths(user_uuid, video_uuid)[
                        thumb_type
                    ]
                    r2_service.upload_file_from_path(thumb_data["path"], r2_path)

            # Upload transcoded videos
            for quality, trans_data in result["transcodes"].items():
                if trans_data.get("success"):
                    r2_path = r2_service.get_video_paths(user_uuid, video_uuid)[quality]
                    r2_service.upload_file_from_path(trans_data["path"], r2_path)

            # Update database with URLs
            # This would call database update function

            # Clean up temp files
            video_processor.cleanup_temp_files(temp_dir)

            logger.info(f"Video transcode completed: {video_uuid}")
        else:
            logger.error(f"Video transcode failed: {result.get('error')}")

    def _process_video_full(self, job):
        """
        Process full video pipeline job:
        1. Download video from R2 to temp file
        2. Call VideoProcessorService.process_video_full()
        3. Upload all generated artifacts (HLS segments, playlists, thumbnails) to R2
        4. Update video record in Supabase with hls_manifest_url, sound_id, thumbnail_url, processing_status
        5. Clean up temp files
        """
        from services.r2_service import r2_service
        from services.video_processor_service import video_processor
        from utils.r2_path_helper import R2PathHelper
        from config.database import supabase_service

        video_uuid = job.get("video_uuid") or job.get("data", {}).get("video_uuid")
        user_uuid = job.get("user_uuid") or job.get("data", {}).get("user_uuid")
        video_title = job.get("video_title") or job.get("data", {}).get(
            "video_title", "Untitled"
        )

        if not video_uuid or not user_uuid:
            logger.error("video_process_full job missing video_uuid or user_uuid")
            return

        temp_video_path = None
        result = None

        try:
            # Step 1: Update processing status to 'processing'
            try:
                supabase_service.table("videos").update(
                    {"processing_status": "processing"}
                ).eq("id", video_uuid).execute()
            except Exception as e:
                logger.warning(
                    f"Failed to update processing_status to 'processing': {e}"
                )

            # Step 2: Download video from R2 to temp file
            r2_video_path = R2PathHelper.video_path(user_uuid, video_uuid)
            temp_dir = tempfile.mkdtemp(prefix=f"video_full_{video_uuid}_")
            temp_video_path = os.path.join(temp_dir, "video.mp4")

            logger.info(f"Downloading video from R2: {r2_video_path}")
            try:
                r2_service.client.download_file(
                    r2_service.bucket, r2_video_path, temp_video_path
                )
            except Exception as e:
                logger.error(f"Failed to download video from R2: {e}")
                self._update_video_status(supabase_service, video_uuid, "failed")
                return

            # Step 3: Call VideoProcessorService.process_video_full
            logger.info(f"Starting full video processing for: {video_uuid}")
            result = video_processor.process_video_full(
                temp_video_path, video_uuid, user_uuid, video_title
            )

            if not result.get("success"):
                logger.error(
                    f"Video processing failed: {result.get('error', 'Unknown error')}"
                )
                self._update_video_status(supabase_service, video_uuid, "failed")
                return

            # Step 4: Upload artifacts to R2 and collect URLs
            update_data = {"processing_status": "completed"}

            # Upload thumbnail if available
            thumbnail_path = result.get("thumbnail_path")
            if thumbnail_path and os.path.exists(thumbnail_path):
                r2_thumb_path = R2PathHelper.video_thumbnail_path(user_uuid, video_uuid)
                upload_result = r2_service.upload_file_from_path(
                    thumbnail_path, r2_thumb_path
                )
                if upload_result.get("success"):
                    update_data["thumbnail_url"] = upload_result["url"]
                    logger.info(f"Thumbnail uploaded: {upload_result['url']}")
                else:
                    logger.warning(
                        f"Thumbnail upload failed: {upload_result.get('error')}"
                    )

            # Upload HLS files if available
            hls_output_dir = result.get("hls_output_dir")
            if hls_output_dir and os.path.exists(hls_output_dir):
                hls_manifest_url = self._upload_hls_artifacts(
                    r2_service, hls_output_dir, user_uuid, video_uuid
                )
                if hls_manifest_url:
                    update_data["hls_manifest_url"] = hls_manifest_url
                    update_data["video_url"] = hls_manifest_url
                    logger.info(f"HLS manifest uploaded: {hls_manifest_url}")

            # Set sound_id if available
            sound_id = result.get("sound_id")
            if sound_id:
                update_data["sound_id"] = sound_id

            # Step 5: Update video record in Supabase
            try:
                supabase_service.table("videos").update(update_data).eq(
                    "id", video_uuid
                ).execute()
                logger.info(f"Video record updated: {video_uuid}")
            except Exception as e:
                logger.error(f"Failed to update video record: {e}")

            # Log non-fatal errors from processing
            errors = result.get("errors", [])
            if errors:
                logger.warning(
                    f"Video processing completed with non-fatal errors: {errors}"
                )

            logger.info(f"Full video processing completed: {video_uuid}")

        except Exception as e:
            logger.error(f"Critical error in video_process_full: {str(e)}")
            self._update_video_status(supabase_service, video_uuid, "failed")

        finally:
            # Step 6: Clean up temp files
            if temp_video_path:
                temp_dir = os.path.dirname(temp_video_path)
                try:
                    if os.path.exists(temp_dir):
                        import shutil

                        shutil.rmtree(temp_dir)
                        logger.info(f"Cleaned up temp directory: {temp_dir}")
                except Exception as e:
                    logger.warning(f"Failed to clean up temp files: {e}")

            # Also clean up the processor's temp dir if provided
            processor_temp_dir = result.get("temp_dir") if result else None
            if processor_temp_dir and os.path.exists(processor_temp_dir):
                try:
                    import shutil

                    shutil.rmtree(processor_temp_dir)
                except Exception as e:
                    logger.warning(f"Failed to clean up processor temp dir: {e}")

    # ==================== JOB A: FAST PATH (HLS only) ====================

    def _process_video_fast(self, job):
        """
        Job A: Fast-path video processing.
        Goal: Get video PLAYABLE in <5s.

        Pipeline:
        1. Download video from R2 to temp
        2. Set processing_status = "processing"
        3. HLS remux/encode via hls_encoder.process_video_to_hls()
        4. Upload HLS files to R2 in parallel (8 threads)
        5. Update DB: hls_manifest_url, processing_status = "ready"
        6. Enqueue Job B (audio processing)
        7. Clean up temp
        """
        from services.r2_service import r2_service
        from services.hls_encoder_service import hls_encoder
        from utils.r2_path_helper import R2PathHelper
        from config.database import supabase_service

        video_uuid = job.get("video_uuid") or job.get("data", {}).get("video_uuid")
        user_uuid = job.get("user_uuid") or job.get("data", {}).get("user_uuid")
        video_title = job.get("video_title") or job.get("data", {}).get(
            "video_title", "Untitled"
        )

        if not video_uuid or not user_uuid:
            logger.error("[JobA] video_fast_process missing video_uuid or user_uuid")
            return

        temp_dir = None

        try:
            # Step 1: Update status to processing
            logger.info(f"[JobA] Starting fast-path processing for video {video_uuid}")
            try:
                supabase_service.table("videos").update(
                    {"processing_status": "processing"}
                ).eq("id", video_uuid).execute()
            except Exception as e:
                logger.warning(f"[JobA] Failed to set status 'processing': {e}")

            # Step 2: Download video from R2
            r2_video_path = R2PathHelper.video_path(user_uuid, video_uuid)
            temp_dir = tempfile.mkdtemp(prefix=f"video_fast_{video_uuid}_")
            temp_video_path = os.path.join(temp_dir, "video.mp4")

            logger.info(f"[JobA] Downloading video from R2: {r2_video_path}")
            try:
                r2_service.client.download_file(
                    r2_service.bucket, r2_video_path, temp_video_path
                )
            except Exception as e:
                logger.error(f"[JobA] Failed to download video from R2: {e}")
                self._update_video_status(supabase_service, video_uuid, "failed")
                return

            # Step 3: HLS remux/encode (probe → remux → fallback encode)
            logger.info(f"[JobA] Running HLS conversion for {video_uuid}")
            hls_result = hls_encoder.process_video_to_hls(
                temp_video_path, temp_dir, video_uuid
            )

            if not hls_result.get("success"):
                logger.error(f"[JobA] HLS conversion failed: {hls_result.get('error')}")
                self._update_video_status(supabase_service, video_uuid, "failed")
                return

            hls_output_dir = hls_result["output_dir"]
            logger.info(
                f"[JobA] HLS conversion done: {hls_result.get('qualities_encoded')}, "
                f"segments={hls_result.get('segment_count', hls_result.get('total_segments', 0))}"
            )

            # Step 4: Upload HLS files in parallel (8 threads)
            logger.info(f"[JobA] Uploading HLS files in parallel for {video_uuid}")
            master_url = self._upload_hls_parallel(
                r2_service, hls_output_dir, user_uuid, video_uuid
            )

            if not master_url:
                logger.error(
                    f"[JobA] No master playlist URL after upload for {video_uuid}"
                )
                self._update_video_status(supabase_service, video_uuid, "failed")
                return

            # Step 5: Update DB — video is now PLAYABLE
            update_data = {
                "hls_manifest_url": master_url,
                "video_url": master_url,
                "processing_status": "ready",
            }

            try:
                supabase_service.table("videos").update(update_data).eq(
                    "id", video_uuid
                ).execute()
                logger.info(f"[JobA] Video {video_uuid} is now PLAYABLE (status=ready)")
            except Exception as e:
                logger.error(f"[JobA] Failed to update video record: {e}")

            # Step 6: Enqueue Job B for audio processing
            try:
                self.enqueue_video_audio_process(video_uuid, user_uuid, video_title)
                logger.info(
                    f"[JobA] Enqueued Job B (audio processing) for {video_uuid}"
                )
            except Exception as e:
                logger.error(f"[JobA] Failed to enqueue Job B: {e}")

        except Exception as e:
            logger.error(f"[JobA] Critical error in video_fast_process: {str(e)}")
            try:
                from config.database import supabase_service as supa

                self._update_video_status(supa, video_uuid, "failed")
            except Exception:
                pass

        finally:
            # Step 7: Clean up temp files
            if temp_dir and os.path.exists(temp_dir):
                try:
                    shutil.rmtree(temp_dir)
                    logger.info(f"[JobA] Cleaned up temp directory: {temp_dir}")
                except Exception as e:
                    logger.warning(f"[JobA] Failed to clean up temp files: {e}")

    # ==================== JOB B: AUDIO PROCESSING (background) ====================

    def _process_video_audio(self, job):
        """
        Job B: Background audio processing.
        Runs AFTER Job A completes (video is already playable).

        Pipeline:
        1. Download video from R2 to temp
        2. Extract audio (sound_extraction_service)
        3. Fingerprint + dedup (fingerprint_service)
        4. Update DB: sound_id, processing_status = "completed"
        5. Clean up temp
        """
        from services.r2_service import r2_service
        from services.sound_extraction_service import sound_extraction_service
        from services.fingerprint_service import fingerprint_service
        from utils.r2_path_helper import R2PathHelper
        from config.database import supabase_service

        video_uuid = job.get("video_uuid") or job.get("data", {}).get("video_uuid")
        user_uuid = job.get("user_uuid") or job.get("data", {}).get("user_uuid")
        video_title = job.get("video_title") or job.get("data", {}).get(
            "video_title", "Untitled"
        )

        if not video_uuid or not user_uuid:
            logger.error("[JobB] video_audio_process missing video_uuid or user_uuid")
            return

        temp_dir = None

        try:
            logger.info(f"[JobB] Starting audio processing for video {video_uuid}")

            # Step 1: Download video from R2
            r2_video_path = R2PathHelper.video_path(user_uuid, video_uuid)
            temp_dir = tempfile.mkdtemp(prefix=f"video_audio_{video_uuid}_")
            temp_video_path = os.path.join(temp_dir, "video.mp4")

            logger.info(f"[JobB] Downloading video from R2: {r2_video_path}")
            try:
                r2_service.client.download_file(
                    r2_service.bucket, r2_video_path, temp_video_path
                )
            except Exception as e:
                logger.error(f"[JobB] Failed to download video from R2: {e}")
                # Don't set status to failed — video is already playable
                return

            # Step 2: Extract audio
            audio_output_path = os.path.join(temp_dir, "audio.mp3")
            logger.info(f"[JobB] Extracting audio for {video_uuid}")
            audio_result = sound_extraction_service.extract_audio(
                temp_video_path, audio_output_path
            )

            if not audio_result["success"] or not audio_result["has_audio"]:
                if not audio_result["has_audio"]:
                    logger.info(
                        f"[JobB] Video {video_uuid} has no audio stream, marking completed"
                    )
                else:
                    logger.warning(
                        f"[JobB] Audio extraction failed: {audio_result.get('error')}"
                    )

                # Update status to completed even without audio
                try:
                    supabase_service.table("videos").update(
                        {"processing_status": "completed"}
                    ).eq("id", video_uuid).execute()
                except Exception as e:
                    logger.error(f"[JobB] Failed to update status to completed: {e}")
                return

            # Step 3: Fingerprint + dedup
            logger.info(f"[JobB] Running fingerprint/dedup for {video_uuid}")
            fp_result = fingerprint_service.process_audio(
                audio_output_path, video_uuid, video_title, user_uuid
            )

            # Step 4: Update DB with sound_id and mark completed
            update_data = {"processing_status": "completed"}

            if fp_result.get("success") and fp_result.get("sound_id"):
                update_data["sound_id"] = fp_result["sound_id"]
                logger.info(
                    f"[JobB] Sound processed for {video_uuid}: "
                    f"sound_id={fp_result['sound_id']} (new={fp_result.get('is_new')})"
                )
            else:
                logger.warning(
                    f"[JobB] Fingerprint/dedup failed for {video_uuid}: "
                    f"{fp_result.get('error', 'Unknown error')}"
                )

            try:
                supabase_service.table("videos").update(update_data).eq(
                    "id", video_uuid
                ).execute()
                logger.info(f"[JobB] Video {video_uuid} processing fully completed")
            except Exception as e:
                logger.error(f"[JobB] Failed to update video record: {e}")

        except Exception as e:
            logger.error(f"[JobB] Critical error in video_audio_process: {str(e)}")

        finally:
            # Step 5: Clean up temp files
            if temp_dir and os.path.exists(temp_dir):
                try:
                    shutil.rmtree(temp_dir)
                    logger.info(f"[JobB] Cleaned up temp directory: {temp_dir}")
                except Exception as e:
                    logger.warning(f"[JobB] Failed to clean up temp files: {e}")

    def _upload_hls_artifacts(self, r2_service, hls_output_dir, user_uuid, video_uuid):
        """
        Upload all HLS artifacts (playlists and segments) to R2.
        SEQUENTIAL version (used by legacy _process_video_full).

        Returns:
            str: CDN URL of the master playlist, or None on failure
        """
        from utils.r2_path_helper import R2PathHelper

        master_manifest_url = None

        for root, dirs, files in os.walk(hls_output_dir):
            for filename in files:
                local_path = os.path.join(root, filename)
                # Determine relative path within HLS output dir
                rel_path = os.path.relpath(local_path, hls_output_dir)

                # Construct R2 path based on file location
                r2_path = f"{R2PathHelper.user_base_path(user_uuid)}/videos/{video_uuid}/hls/{rel_path}"

                upload_result = r2_service.upload_file_from_path(local_path, r2_path)
                if upload_result.get("success"):
                    # Track master playlist URL
                    if filename == "master.m3u8":
                        master_manifest_url = upload_result["url"]
                else:
                    logger.warning(
                        f"Failed to upload HLS file {rel_path}: {upload_result.get('error')}"
                    )

        return master_manifest_url

    def _upload_hls_parallel(self, r2_service, hls_output_dir, user_uuid, video_uuid):
        """
        Upload all HLS files to R2 in parallel (8 threads).
        Used by the fast-path job for maximum speed.

        Returns:
            str: CDN URL of the master playlist, or None on failure
        """
        from utils.r2_path_helper import R2PathHelper

        files_to_upload = []
        for root, dirs, files in os.walk(hls_output_dir):
            for filename in files:
                local_path = os.path.join(root, filename)
                rel_path = os.path.relpath(local_path, hls_output_dir)
                r2_path = f"{R2PathHelper.user_base_path(user_uuid)}/videos/{video_uuid}/hls/{rel_path}"
                files_to_upload.append((local_path, r2_path))

        if not files_to_upload:
            logger.warning(f"No HLS files found in {hls_output_dir}")
            return None

        master_url = None
        failed_count = 0

        uploaded_count = 0
        total_count = len(files_to_upload)
        _upload_lock = threading.Lock()

        with ThreadPoolExecutor(max_workers=12) as executor:
            futures = {
                executor.submit(r2_service.upload_file_from_path, local, r2): (
                    local,
                    r2,
                )
                for local, r2 in files_to_upload
            }
            for future in as_completed(futures):
                local, r2 = futures[future]
                try:
                    result = future.result()
                    if result.get("success"):
                        with _upload_lock:
                            uploaded_count += 1
                        if "master.m3u8" in r2 or "playlist.m3u8" in r2:
                            # Prefer master.m3u8, fallback to playlist.m3u8
                            if "master.m3u8" in r2 or master_url is None:
                                master_url = result["url"]
                        # Log progress every 10 uploaded segments
                        if uploaded_count % 10 == 0:
                            logger.info(
                                f"HLS upload progress: {uploaded_count}/{total_count} segments uploaded"
                            )
                    else:
                        failed_count += 1
                        logger.warning(
                            f"Failed to upload HLS file {r2}: {result.get('error')}"
                        )
                except Exception as e:
                    failed_count += 1
                    logger.error(f"Exception uploading {local}: {e}")

        logger.info(
            f"Parallel HLS upload complete: {len(files_to_upload)} files, "
            f"{failed_count} failures, master_url={master_url is not None}"
        )
        return master_url

    def _update_video_status(self, supabase_service, video_uuid, status):
        """Helper to update video processing_status in Supabase"""
        try:
            supabase_service.table("videos").update({"processing_status": status}).eq(
                "id", video_uuid
            ).execute()
        except Exception as e:
            logger.error(f"Failed to update video status to '{status}': {e}")

    def _process_thumbnail(self, job):
        """Process thumbnail generation job"""
        from services.r2_service import r2_service
        from services.video_processor_service import video_processor

        video_path = job.get("video_path")
        user_uuid = job.get("user_uuid")
        video_uuid = job.get("video_uuid")

        result = video_processor.generate_thumbnails(video_path, tempfile.gettempdir())

        # Upload thumbnails to R2
        if result["full"].get("success"):
            r2_path = r2_service.get_video_paths(user_uuid, video_uuid)["thumbnail"]
            r2_service.upload_file_from_path(result["full"]["path"], r2_path)

        if result["small"].get("success"):
            r2_path = r2_service.get_video_paths(user_uuid, video_uuid)[
                "thumbnail_small"
            ]
            r2_service.upload_file_from_path(result["small"]["path"], r2_path)

    def _process_notification(self, job):
        """Process notification job"""
        # This would send push notifications
        logger.info(f"Notification job: {job.get('user_id')} - {job.get('message')}")

    def _process_cleanup(self, job):
        """Process cleanup job"""
        from services.cleanup_service import cleanup_service
        from services.r2_service import r2_service

        cleanup_type = job.get("cleanup_type")

        if cleanup_type == "temp_files":
            cleanup_service.cleanup_temp_files()
        elif cleanup_type == "failed_uploads":
            cleanup_service.cleanup_failed_uploads(r2_service)
        elif cleanup_type == "upload_sessions":
            self._process_upload_session_cleanup()

    def _process_upload_session_cleanup(self):
        """Expire stale upload sessions and clean up their chunk files"""
        try:
            from services.upload_session_manager import upload_session_manager
            from services.chunk_reassembly_service import ChunkReassemblyService

            stale_ids = upload_session_manager.expire_stale_sessions()
            if stale_ids:
                reassembly = ChunkReassemblyService()
                for sid in stale_ids:
                    try:
                        reassembly.cleanup_chunks(sid)
                    except Exception as e:
                        logger.warning(f"Failed to clean up chunks for {sid}: {e}")
            logger.info(f"Upload session cleanup: expired {len(stale_ids)} sessions")
        except Exception as e:
            logger.error(f"Upload session cleanup failed: {e}")

    def _process_analytics(self, job):
        """Process analytics update job"""
        # This would update analytics counts
        logger.info(f"Analytics job: {job.get('video_id')}")

    def _handle_job_failure(self, job, error):
        """Handle job failure"""
        job_type = job.get("type")
        job_id = job.get("id")

        logger.error(f"Job failed: {job_type} ({job_id}) - {error}")

        # Could implement retry logic here

    # ==================== PUBLIC METHODS ====================

    def enqueue(self, job_type, job_data):
        """Add job to queue"""
        job = {
            "id": str(uuid.uuid4()),
            "type": job_type,
            "data": job_data,
            "created_at": datetime.now().isoformat(),
            "status": "queued",
        }

        self.job_queue.put(job)
        logger.info(f"Job enqueued: {job_type} ({job['id']})")

        return job["id"]

    def enqueue_video_transcode(
        self, video_path, video_uuid, user_uuid, callback_url=None
    ):
        """Enqueue video transcoding job"""
        return self.enqueue(
            "video_transcode",
            {
                "video_path": video_path,
                "video_uuid": video_uuid,
                "user_uuid": user_uuid,
                "callback_url": callback_url,
            },
        )

    def enqueue_video_process_full(self, video_uuid, user_uuid, video_title="Untitled"):
        """
        Enqueue full video processing pipeline job (LEGACY).
        Downloads video from R2, processes (thumbnail, audio extraction,
        fingerprinting, multi-quality encoding, HLS conversion), uploads
        artifacts, and updates the database.

        NOTE: For new uploads, prefer enqueue_video_fast_process() which
        splits into fast-path (Job A) + background audio (Job B).

        Args:
            video_uuid: UUID of the video to process
            user_uuid: UUID of the video owner
            video_title: Title of the video (used for sound naming)

        Returns:
            str: Job ID
        """
        return self.enqueue(
            "video_process_full",
            {
                "video_uuid": video_uuid,
                "user_uuid": user_uuid,
                "video_title": video_title,
            },
        )

    def enqueue_video_fast_process(self, video_uuid, user_uuid, video_title="Untitled"):
        """
        Enqueue fast-path video processing (Job A).
        Gets video playable ASAP: HLS remux/encode → parallel upload → ready.
        Automatically enqueues Job B (audio) on completion.

        Args:
            video_uuid: UUID of the video to process
            user_uuid: UUID of the video owner
            video_title: Title of the video

        Returns:
            str: Job ID
        """
        return self.enqueue(
            "video_fast_process",
            {
                "video_uuid": video_uuid,
                "user_uuid": user_uuid,
                "video_title": video_title,
            },
        )

    def enqueue_video_audio_process(
        self, video_uuid, user_uuid, video_title="Untitled"
    ):
        """
        Enqueue background audio processing (Job B).
        Extracts audio, fingerprints, deduplicates, and updates sound_id.
        Typically called by Job A after video is playable.

        Args:
            video_uuid: UUID of the video to process
            user_uuid: UUID of the video owner
            video_title: Title of the video

        Returns:
            str: Job ID
        """
        return self.enqueue(
            "video_audio_process",
            {
                "video_uuid": video_uuid,
                "user_uuid": user_uuid,
                "video_title": video_title,
            },
        )

    def enqueue_thumbnail(self, video_path, user_uuid, video_uuid):
        """Enqueue thumbnail generation job"""
        return self.enqueue(
            "thumbnail_generate",
            {
                "video_path": video_path,
                "user_uuid": user_uuid,
                "video_uuid": video_uuid,
            },
        )

    def enqueue_notification(self, user_id, message, notification_type="system"):
        """Enqueue notification job"""
        return self.enqueue(
            "notification",
            {"user_id": user_id, "message": message, "type": notification_type},
        )

    def enqueue_cleanup(self, cleanup_type="temp_files"):
        """Enqueue cleanup job"""
        return self.enqueue("cleanup", {"cleanup_type": cleanup_type})

    def enqueue_upload_session_cleanup(self):
        """Enqueue stale upload session cleanup"""
        return self.enqueue("cleanup", {"cleanup_type": "upload_sessions"})

    def enqueue_analytics_update(self, video_id, action):
        """Enqueue analytics update job"""
        return self.enqueue("analytics", {"video_id": video_id, "action": action})

    def get_queue_size(self):
        """Get current queue size"""
        return self.job_queue.qsize()

    def stop(self):
        """Stop job queue"""
        self.running = False
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
        logger.info("Job queue stopped")


# Singleton instance
job_queue = JobQueue()


# ==================== DECORATOR FOR BACKGROUND JOBS ====================


def run_in_background(queue_instance=None):
    """Decorator to run function as background job"""

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            q = queue_instance or job_queue
            job_id = q.enqueue(f.__name__, {"args": args, "kwargs": kwargs})
            return {"job_id": job_id, "status": "queued"}

        return wrapper

    return decorator
