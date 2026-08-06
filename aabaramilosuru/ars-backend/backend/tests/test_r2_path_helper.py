"""Tests for utils.r2_path_helper — R2 path consistency for video files."""

from utils.r2_path_helper import R2PathHelper


USER = "1061a322-5ccf-4477-a258-ccb013deda3a"
VIDEO = "9e3bd137-23a5-41fd-b5b8-fc1e5d4469e0"


def test_video_path_points_to_original_mp4():
    # Background jobs (HLS + audio) and admin deletion download/delete the
    # file at this path. It must match where uploads actually store it.
    path = R2PathHelper.video_path(USER, VIDEO)
    assert path == (
        f"users/10/61/{USER}/videos/{VIDEO}/original.mp4"
    )
    assert path.endswith("/original.mp4")


def test_video_path_uses_uuid_sharding():
    path = R2PathHelper.video_path(USER, VIDEO)
    assert path.startswith("users/10/61/")


def test_video_thumbnail_path_matches_get_video_paths():
    from services.r2_service import r2_service

    expected = r2_service.get_video_paths(USER, VIDEO)["thumbnail"]
    assert R2PathHelper.video_thumbnail_path(USER, VIDEO) == expected
