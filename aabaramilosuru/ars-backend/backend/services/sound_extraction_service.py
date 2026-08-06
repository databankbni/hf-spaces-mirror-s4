"""
Sound Extraction Service - Audio extraction from video files
Extracts audio tracks using ffmpeg for the ARS Nepal sound pipeline
"""

import os
import subprocess
import logging

logger = logging.getLogger(__name__)


class SoundExtractionService:
    """
    Service for extracting audio from video files using ffmpeg.
    Produces MP3 output at 128kbps for the sound deduplication pipeline.
    """

    def __init__(self):
        self._verify_ffmpeg()

    def _verify_ffmpeg(self):
        """Check that ffmpeg and ffprobe are available on the system."""
        try:
            subprocess.run(
                ["ffmpeg", "-version"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            self.ffmpeg_available = True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            self.ffmpeg_available = False
            logger.warning("ffmpeg not found. Audio extraction will not work.")

    def _has_audio_stream(self, video_path):
        """
        Check if a video file contains an audio stream using ffprobe.

        Args:
            video_path: Path to the video file

        Returns:
            True if the video has at least one audio stream, False otherwise
        """
        try:
            cmd = [
                "ffprobe",
                "-v", "error",
                "-select_streams", "a",
                "-show_entries", "stream=codec_type",
                "-of", "csv=p=0",
                video_path,
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )

            # If ffprobe finds audio streams, output will contain "audio"
            return "audio" in result.stdout

        except subprocess.TimeoutExpired:
            logger.error(f"ffprobe timeout checking audio streams: {video_path}")
            return False
        except Exception as e:
            logger.error(f"ffprobe error checking audio streams: {str(e)}")
            return False

    def extract_audio(self, video_path, output_path):
        """
        Extract audio track from video file using ffmpeg.

        Extracts audio as MP3 at 128kbps. Handles the edge case where
        the video has no audio stream by returning has_audio=False.

        Args:
            video_path: Path to input video file
            output_path: Path for output MP3 file

        Returns:
            dict with keys:
                success (bool): Whether extraction succeeded
                path (str): Output file path
                duration (float): Duration in seconds (0.0 if no audio)
                has_audio (bool): Whether the video had an audio stream
                error (str|None): Error message if failed
        """
        if not self.ffmpeg_available:
            logger.error("ffmpeg not available for audio extraction")
            return {
                "success": False,
                "path": output_path,
                "duration": 0.0,
                "has_audio": False,
                "error": "ffmpeg not available",
            }

        if not os.path.exists(video_path):
            logger.error(f"Video file not found: {video_path}")
            return {
                "success": False,
                "path": output_path,
                "duration": 0.0,
                "has_audio": False,
                "error": f"Video file not found: {video_path}",
            }

        # Check if video has an audio stream
        has_audio = self._has_audio_stream(video_path)
        if not has_audio:
            logger.warning(f"Video has no audio stream: {video_path}")
            return {
                "success": True,
                "path": output_path,
                "duration": 0.0,
                "has_audio": False,
                "error": None,
            }

        try:
            # Ensure output directory exists
            os.makedirs(os.path.dirname(output_path), exist_ok=True)

            cmd = [
                "ffmpeg",
                "-i", video_path,
                "-vn",
                "-acodec", "libmp3lame",
                "-ab", "128k",
                "-y",
                output_path,
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
            )

            if result.returncode != 0:
                error_msg = result.stderr.strip().split("\n")[-1] if result.stderr else "Unknown ffmpeg error"
                logger.error(f"ffmpeg audio extraction failed: {error_msg}")
                return {
                    "success": False,
                    "path": output_path,
                    "duration": 0.0,
                    "has_audio": True,
                    "error": f"ffmpeg failed: {error_msg}",
                }

            # Verify output file was created
            if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
                logger.error(f"Audio extraction produced empty or missing file: {output_path}")
                return {
                    "success": False,
                    "path": output_path,
                    "duration": 0.0,
                    "has_audio": True,
                    "error": "Extraction produced empty or missing output file",
                }

            # Get duration of extracted audio
            duration = self.get_audio_duration(output_path)

            logger.info(f"Audio extracted successfully: {output_path} ({duration:.2f}s)")

            return {
                "success": True,
                "path": output_path,
                "duration": duration,
                "has_audio": True,
                "error": None,
            }

        except subprocess.TimeoutExpired:
            logger.error(f"ffmpeg timeout extracting audio from: {video_path}")
            return {
                "success": False,
                "path": output_path,
                "duration": 0.0,
                "has_audio": True,
                "error": "ffmpeg timed out during extraction",
            }
        except Exception as e:
            logger.error(f"Audio extraction error: {str(e)}")
            return {
                "success": False,
                "path": output_path,
                "duration": 0.0,
                "has_audio": True,
                "error": str(e),
            }

    def get_audio_duration(self, audio_path):
        """
        Get duration of an audio file in seconds using ffprobe.

        Args:
            audio_path: Path to audio file (MP3 or other format)

        Returns:
            float: Duration in seconds, or 0.0 if unable to determine
        """
        try:
            cmd = [
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                audio_path,
            ]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )

            if result.returncode != 0:
                logger.error(f"ffprobe failed to get duration: {result.stderr}")
                return 0.0

            duration_str = result.stdout.strip()
            if not duration_str or duration_str == "N/A":
                return 0.0

            return float(duration_str)

        except (ValueError, TypeError) as e:
            logger.error(f"Failed to parse duration value: {str(e)}")
            return 0.0
        except subprocess.TimeoutExpired:
            logger.error(f"ffprobe timeout getting duration: {audio_path}")
            return 0.0
        except Exception as e:
            logger.error(f"ffprobe duration error: {str(e)}")
            return 0.0


# Singleton instance
sound_extraction_service = SoundExtractionService()
