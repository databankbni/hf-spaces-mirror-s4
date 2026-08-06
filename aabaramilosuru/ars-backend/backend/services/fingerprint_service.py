"""
Fingerprint Service - Audio fingerprinting and deduplication
Uses Chromaprint (fpcalc) for acoustic fingerprint generation and
manages sound deduplication in the ARS Nepal pipeline.
"""

import hashlib
import logging
import os
import subprocess
from uuid import uuid4

from config.database import supabase_service
from services.r2_service import R2Service
from utils.r2_path_helper import R2PathHelper

logger = logging.getLogger(__name__)


class FingerprintService:
    """
    Service for generating acoustic fingerprints and handling
    sound deduplication. Uses fpcalc (Chromaprint) for fingerprinting
    with a fallback to file hashing when fpcalc is unavailable.
    """

    def __init__(self):
        self.r2_service = R2Service()
        self._fpcalc_available = self._check_fpcalc()

    def _check_fpcalc(self):
        """Check if fpcalc (Chromaprint) is available on the system."""
        try:
            subprocess.run(
                ["fpcalc", "-version"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            logger.warning(
                "fpcalc not found. Fingerprinting will use file hash fallback."
            )
            return False

    def _generate_file_hash(self, audio_path):
        """
        Generate a SHA-256 hash of the audio file as a fallback fingerprint.

        Args:
            audio_path: Path to the audio file

        Returns:
            str: Hex digest of the file hash
        """
        sha256 = hashlib.sha256()
        with open(audio_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest()

    def generate_fingerprint(self, audio_path):
        """
        Generate acoustic fingerprint using fpcalc (Chromaprint).
        Falls back to file hash if fpcalc is not installed.

        Args:
            audio_path: Path to audio file (MP3)

        Returns:
            dict: {
                "success": bool,
                "fingerprint": str,
                "duration": float,
                "error": str | None
            }
        """
        if not os.path.exists(audio_path):
            logger.error(f"Audio file not found: {audio_path}")
            return {
                "success": False,
                "fingerprint": "",
                "duration": 0.0,
                "error": f"Audio file not found: {audio_path}",
            }

        if not self._fpcalc_available:
            # Fallback: use file hash as fingerprint
            try:
                file_hash = self._generate_file_hash(audio_path)
                logger.info(
                    f"Using file hash fallback for fingerprint: {audio_path}"
                )
                return {
                    "success": True,
                    "fingerprint": f"hash:{file_hash}",
                    "duration": 0.0,
                    "error": None,
                }
            except Exception as e:
                logger.error(f"File hash fallback failed: {str(e)}")
                return {
                    "success": False,
                    "fingerprint": "",
                    "duration": 0.0,
                    "error": f"File hash fallback failed: {str(e)}",
                }

        try:
            cmd = ["fpcalc", "-raw", audio_path]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                error_msg = result.stderr.strip() if result.stderr else "fpcalc failed"
                logger.error(f"fpcalc error: {error_msg}")
                return {
                    "success": False,
                    "fingerprint": "",
                    "duration": 0.0,
                    "error": f"fpcalc failed: {error_msg}",
                }

            # Parse fpcalc output
            fingerprint = ""
            duration = 0.0

            for line in result.stdout.strip().split("\n"):
                if line.startswith("FINGERPRINT="):
                    fingerprint = line[len("FINGERPRINT="):]
                elif line.startswith("DURATION="):
                    try:
                        duration = float(line[len("DURATION="):])
                    except ValueError:
                        duration = 0.0

            if not fingerprint:
                logger.error(f"fpcalc produced no fingerprint for: {audio_path}")
                return {
                    "success": False,
                    "fingerprint": "",
                    "duration": 0.0,
                    "error": "fpcalc produced no fingerprint output",
                }

            logger.info(
                f"Fingerprint generated for {audio_path} (duration: {duration:.2f}s)"
            )

            return {
                "success": True,
                "fingerprint": fingerprint,
                "duration": duration,
                "error": None,
            }

        except subprocess.TimeoutExpired:
            logger.error(f"fpcalc timeout for: {audio_path}")
            return {
                "success": False,
                "fingerprint": "",
                "duration": 0.0,
                "error": "fpcalc timed out",
            }
        except Exception as e:
            logger.error(f"Fingerprint generation error: {str(e)}")
            return {
                "success": False,
                "fingerprint": "",
                "duration": 0.0,
                "error": str(e),
            }

    def find_match(self, fingerprint):
        """
        Query Supabase sounds table for an existing sound with matching fingerprint.

        Args:
            fingerprint: The fingerprint string to search for

        Returns:
            dict | None: Sound record dict if match found, None otherwise
        """
        if not fingerprint:
            return None

        try:
            response = (
                supabase_service.table("sounds")
                .select("*")
                .eq("fingerprint", fingerprint)
                .execute()
            )

            if response.data and len(response.data) > 0:
                logger.info(f"Fingerprint match found: sound_id={response.data[0]['id']}")
                return response.data[0]

            return None

        except Exception as e:
            logger.error(f"Error querying fingerprint match: {str(e)}")
            return None

    def process_audio(self, audio_path, video_uuid, video_title, creator_id):
        """
        Full deduplication flow:
        1. Generate fingerprint from audio file
        2. Query DB for existing match
        3. If match found: increment used_count, return existing sound_id
        4. If no match: upload audio to R2, create new sound record in DB

        Args:
            audio_path: Path to the extracted audio file (MP3)
            video_uuid: UUID of the video being processed
            video_title: Title of the video (used as default sound title)
            creator_id: UUID of the user who uploaded the video

        Returns:
            dict: {
                "success": bool,
                "sound_id": str,
                "is_new": bool,
                "sound_url": str,
                "error": str | None
            }
        """
        # Step 1: Generate fingerprint
        fp_result = self.generate_fingerprint(audio_path)

        if not fp_result["success"]:
            logger.error(
                f"Fingerprint generation failed for video {video_uuid}: {fp_result['error']}"
            )
            return {
                "success": False,
                "sound_id": "",
                "is_new": False,
                "sound_url": "",
                "error": fp_result["error"],
            }

        fingerprint = fp_result["fingerprint"]
        duration = fp_result["duration"]

        # Step 2: Check for existing match
        existing_sound = self.find_match(fingerprint)

        if existing_sound:
            # Step 3a: Match found — increment used_count and return existing
            sound_id = existing_sound["id"]
            sound_url = existing_sound.get("audio_url", "")
            current_count = existing_sound.get("used_count", 0)

            try:
                supabase_service.table("sounds").update(
                    {"used_count": current_count + 1}
                ).eq("id", sound_id).execute()

                logger.info(
                    f"Reusing existing sound {sound_id} for video {video_uuid} "
                    f"(used_count: {current_count + 1})"
                )
            except Exception as e:
                logger.error(
                    f"Failed to increment used_count for sound {sound_id}: {str(e)}"
                )
                # Still return success — the sound association is valid
                # even if the count update failed

            return {
                "success": True,
                "sound_id": sound_id,
                "is_new": False,
                "sound_url": sound_url,
                "error": None,
            }

        # Step 3b: No match — upload to R2 and create new sound record
        sound_uuid = str(uuid4())
        r2_path = R2PathHelper.sound_audio_path(sound_uuid)

        # Upload audio file to R2
        upload_result = self.r2_service.upload_file_from_path(audio_path, r2_path)

        if not upload_result["success"]:
            logger.error(
                f"R2 upload failed for sound {sound_uuid}: {upload_result['error']}"
            )
            return {
                "success": False,
                "sound_id": "",
                "is_new": False,
                "sound_url": "",
                "error": f"R2 upload failed: {upload_result['error']}",
            }

        sound_url = upload_result["url"]

        # Create new sound record in database
        sound_record = {
            "id": sound_uuid,
            "title": video_title or "Untitled Sound",
            "audio_url": sound_url,
            "fingerprint": fingerprint,
            "duration": duration,
            "used_count": 1,
            "creator_id": creator_id,
            "is_trending": False,
            "is_blocked": False,
            "is_licensed": False,
            "is_original": True,
        }

        try:
            response = (
                supabase_service.table("sounds")
                .insert(sound_record)
                .execute()
            )

            if not response.data or len(response.data) == 0:
                logger.error(f"DB insert returned no data for sound {sound_uuid}")
                return {
                    "success": False,
                    "sound_id": "",
                    "is_new": False,
                    "sound_url": "",
                    "error": "Database insert returned no data",
                }

            logger.info(
                f"New sound created: {sound_uuid} for video {video_uuid} "
                f"(title: '{video_title}', duration: {duration:.2f}s)"
            )

            return {
                "success": True,
                "sound_id": sound_uuid,
                "is_new": True,
                "sound_url": sound_url,
                "error": None,
            }

        except Exception as e:
            logger.error(f"DB insert failed for sound {sound_uuid}: {str(e)}")
            return {
                "success": False,
                "sound_id": "",
                "is_new": False,
                "sound_url": "",
                "error": f"Database insert failed: {str(e)}",
            }


# Singleton instance
fingerprint_service = FingerprintService()
