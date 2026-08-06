"""Tests for the feed video enrichment helper (attaches creator profile info)."""

from routes.user.app_routes import _enrich_videos_with_users


class _Response:
    def __init__(self, data):
        self.data = data


class _UserQuery:
    def __init__(self, rows):
        self._rows = rows

    def select(self, *args, **kwargs):
        return self

    def in_(self, *args, **kwargs):
        return self

    def execute(self):
        return _Response(self._rows)


class _FakeSupabase:
    """Minimal fake client returning canned users rows for the users table."""

    def __init__(self, users):
        self._users = users

    def table(self, name):
        if name == "users":
            return _UserQuery(self._users)
        return _UserQuery([])


_OWNERS = [
    {
        "id": "u-1",
        "username": "roshan",
        "display_name": "Roshan",
        "profile_pic": "https://cdn/avatar.png",
        "avatar_small_url": None,
        "is_verified": True,
    },
    {
        "id": "u-2",
        "username": "sita",
        "display_name": "Sita",
        "profile_pic": None,
        "avatar_small_url": "https://cdn/avatar-small.png",
        "is_verified": False,
    },
]


def test_enrich_attaches_creator_fields(monkeypatch):
    monkeypatch.setattr(
        "routes.user.app_routes.supabase", _FakeSupabase(_OWNERS)
    )
    videos = [
        {"id": "v-1", "user_id": "u-1", "video_url": "https://cdn/v1.mp4"},
        {"id": "v-2", "user_id": "u-2", "video_url": "https://cdn/v2.mp4"},
    ]

    out = _enrich_videos_with_users(videos)

    assert out[0]["username"] == "roshan"
    assert out[0]["display_name"] == "Roshan"
    assert out[0]["avatar_url"] == "https://cdn/avatar.png"
    assert out[0]["is_verified"] is True
    assert out[0]["user"] == {
        "id": "u-1",
        "username": "roshan",
        "displayName": "Roshan",
        "avatarUrl": "https://cdn/avatar.png",
        "isVerified": True,
    }
    assert out[1]["username"] == "sita"
    # Falls back to avatar_small_url when profile_pic is missing.
    assert out[1]["avatar_url"] == "https://cdn/avatar-small.png"
    assert out[1]["is_verified"] is False


def test_enrich_does_not_mutate_input(monkeypatch):
    monkeypatch.setattr(
        "routes.user.app_routes.supabase", _FakeSupabase(_OWNERS)
    )
    videos = [{"id": "v-1", "user_id": "u-1"}]
    original = dict(videos[0])

    _enrich_videos_with_users(videos)

    assert videos[0] == original
    assert "username" not in videos[0]


def test_enrich_keeps_row_unchanged_when_owner_missing(monkeypatch):
    monkeypatch.setattr(
        "routes.user.app_routes.supabase", _FakeSupabase(_OWNERS)
    )
    videos = [{"id": "v-9", "user_id": "unknown-owner"}]

    out = _enrich_videos_with_users(videos)

    assert out == [{"id": "v-9", "user_id": "unknown-owner"}]


def test_enrich_empty_input_returns_empty(monkeypatch):
    monkeypatch.setattr(
        "routes.user.app_routes.supabase", _FakeSupabase(_OWNERS)
    )
    assert _enrich_videos_with_users([]) == []


def test_enrich_skips_query_when_no_user_ids(monkeypatch):
    supabase = _FakeSupabase(_OWNERS)
    monkeypatch.setattr("routes.user.app_routes.supabase", supabase)
    videos = [{"id": "v-1", "video_url": "https://cdn/v1.mp4"}]

    out = _enrich_videos_with_users(videos)

    assert out == videos
