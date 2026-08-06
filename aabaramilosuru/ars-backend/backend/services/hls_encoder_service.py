"""
HLS Encoder Service - Optimized video encoding and HLS segmentation
Uses single-pass ffmpeg for maximum speed.

Strategy:
1. Try remux (-c copy) first — instant, no re-encoding needed
2. If remux fails (bad keyframes/codec), do single-pass multi-quality encode
3. For TikTok-style short videos: single 720p rendition is sufficient
"""

import os
import glob
import subprocess
import tempfile
import logging

logger = logging.getLogger(__name__)


class HLSEncoderService:
    """
    Optimized HLS encoding service.
    
    For short-form video (< 60s), a single 720p rendition via remux
    is the fastest and most cost-effective approach.
    """

    SEGMENT_DURATION = 4  # seconds

    def __init__(self, temp_dir=None):
        self.temp_dir = temp_dir or tempfile.gettempdir()

    def probe_video(self, input_path):
        """
        Probe video to check codec, keyframe interval, and compatibility.
        Returns dict with codec info to decide remux vs re-encode.
        """
        try:
            cmd = [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=codec_name,width,height,r_frame_rate",
                "-show_entries", "format=duration",
                "-of", "json",
                input_path,
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if result.returncode != 0:
                return {"compatible": False, "error": result.stderr}

            import json
            data = json.loads(result.stdout)
            stream = data.get("streams", [{}])[0] if data.get("streams") else {}
            fmt = data.get("format", {})

            codec = stream.get("codec_name", "")
            width = int(stream.get("width", 0))
            height = int(stream.get("height", 0))
            duration = float(fmt.get("duration", 0))

            # Compatible for remux: H.264 + reasonable resolution
            compatible = codec in ("h264", "avc1") and height <= 1080

            return {
                "compatible": compatible,
                "codec": codec,
                "width": width,
                "height": height,
                "duration": duration,
                "error": None,
            }
        except Exception as e:
            return {"compatible": False, "error": str(e)}

    def remux_to_hls(self, input_path, output_dir):
        """
        Remux video to HLS without re-encoding (-c copy).
        This is near-instant for H.264 content.
        
        Returns:
            {"success": bool, "master_playlist": str, "segment_count": int, "error": str|None}
        """
        os.makedirs(output_dir, exist_ok=True)

        segment_pattern = os.path.join(output_dir, "segment_%d.ts")
        playlist_path = os.path.join(output_dir, "playlist.m3u8")

        cmd = [
            "ffmpeg", "-i", input_path, "-y",
            "-c", "copy",
            "-hls_time", str(self.SEGMENT_DURATION),
            "-hls_playlist_type", "vod",
            "-hls_segment_filename", segment_pattern,
            playlist_path,
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)

            if result.returncode != 0:
                logger.warning(f"Remux failed, will try re-encode: {result.stderr[:200]}")
                return {
                    "success": False,
                    "master_playlist": "",
                    "segment_count": 0,
                    "error": f"Remux failed: {result.stderr[:200]}",
                }

            segments = sorted(glob.glob(os.path.join(output_dir, "segment_*.ts")))

            if not os.path.exists(playlist_path):
                return {
                    "success": False,
                    "master_playlist": "",
                    "segment_count": 0,
                    "error": "Playlist not created",
                }

            # For single-quality remux, the playlist IS the master
            logger.info(f"Remux to HLS complete: {len(segments)} segments (no re-encode)")
            return {
                "success": True,
                "master_playlist": playlist_path,
                "segment_count": len(segments),
                "output_dir": output_dir,
                "qualities_encoded": ["720p"],
                "error": None,
            }

        except subprocess.TimeoutExpired:
            return {"success": False, "master_playlist": "", "segment_count": 0, "error": "Remux timed out"}
        except Exception as e:
            return {"success": False, "master_playlist": "", "segment_count": 0, "error": str(e)}

    def encode_single_quality_hls(self, input_path, output_dir, quality="720p"):
        """
        Fast single-quality encode + HLS in one ffmpeg pass.
        Uses -preset veryfast for speed.
        
        Returns:
            {"success": bool, "master_playlist": str, "segment_count": int, "error": str|None}
        """
        os.makedirs(output_dir, exist_ok=True)

        segment_pattern = os.path.join(output_dir, "segment_%d.ts")
        playlist_path = os.path.join(output_dir, "playlist.m3u8")

        cmd = [
            "ffmpeg", "-i", input_path, "-y",
            "-vf", "scale=-2:720",
            "-c:v", "libx264",
            "-b:v", "1500k",
            "-maxrate", "1650k",
            "-bufsize", "2250k",
            "-preset", "veryfast",
            "-g", "48",
            "-keyint_min", "48",
            "-sc_threshold", "0",
            "-c:a", "aac",
            "-b:a", "128k",
            "-hls_time", str(self.SEGMENT_DURATION),
            "-hls_playlist_type", "vod",
            "-hls_segment_filename", segment_pattern,
            playlist_path,
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

            if result.returncode != 0:
                logger.error(f"HLS encode failed: {result.stderr[:200]}")
                return {
                    "success": False,
                    "master_playlist": "",
                    "segment_count": 0,
                    "error": f"Encode failed: {result.stderr[:200]}",
                }

            segments = sorted(glob.glob(os.path.join(output_dir, "segment_*.ts")))

            if not os.path.exists(playlist_path):
                return {
                    "success": False,
                    "master_playlist": "",
                    "segment_count": 0,
                    "error": "Playlist not created",
                }

            logger.info(f"Single-quality HLS encode complete: {len(segments)} segments")
            return {
                "success": True,
                "master_playlist": playlist_path,
                "segment_count": len(segments),
                "output_dir": output_dir,
                "qualities_encoded": [quality],
                "error": None,
            }

        except subprocess.TimeoutExpired:
            return {"success": False, "master_playlist": "", "segment_count": 0, "error": "Encode timed out"}
        except Exception as e:
            return {"success": False, "master_playlist": "", "segment_count": 0, "error": str(e)}

    def process_video_to_hls(self, input_path, output_dir, video_uuid):
        """
        Optimized HLS pipeline:
        1. Probe video to check compatibility
        2. Try remux (-c copy) first — instant for H.264
        3. If remux fails, do single 720p encode with -preset veryfast
        
        Returns:
            {
                "success": bool,
                "master_playlist": str,
                "output_dir": str,
                "qualities_encoded": list[str],
                "total_segments": int,
                "error": str|None
            }
        """
        hls_output_dir = os.path.join(output_dir, "hls")
        os.makedirs(hls_output_dir, exist_ok=True)

        # Step 1: Probe
        probe = self.probe_video(input_path)
        logger.info(f"Video probe: codec={probe.get('codec')}, compatible={probe.get('compatible')}")

        # Step 2: Try remux first (instant)
        if probe.get("compatible"):
            result = self.remux_to_hls(input_path, hls_output_dir)
            if result["success"]:
                result["output_dir"] = hls_output_dir
                return result

        # Step 3: Fallback to single-quality encode
        logger.info(f"Remux not possible, encoding 720p with veryfast preset")
        result = self.encode_single_quality_hls(input_path, hls_output_dir)
        if result["success"]:
            result["output_dir"] = hls_output_dir
            return result

        return {
            "success": False,
            "master_playlist": "",
            "output_dir": hls_output_dir,
            "qualities_encoded": [],
            "total_segments": 0,
            "error": result.get("error", "All encoding attempts failed"),
        }


# Singleton instance
hls_encoder = HLSEncoderService()
