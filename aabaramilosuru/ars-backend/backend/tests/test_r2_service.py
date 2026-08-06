"""Tests for services.r2_service — content types for uploaded files."""

from services.r2_service import R2Service


def test_hls_content_types():
    r2 = R2Service()
    assert r2._get_content_type("hls/playlist.m3u8") == "application/vnd.apple.mpegurl"
    assert r2._get_content_type("hls/segment_0.ts") == "video/mp2t"


def test_common_content_types():
    r2 = R2Service()
    assert r2._get_content_type("video.mp4") == "video/mp4"
    assert r2._get_content_type("thumb.jpg") == "image/jpeg"
    assert r2._get_content_type("unknown.bin") == "application/octet-stream"
