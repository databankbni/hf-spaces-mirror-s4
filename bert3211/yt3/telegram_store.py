"""
Persistent JSON storage for audio entries + in-memory 1-hour cache.

Storage schema (audio_storage.json):
{
  "<youtube_video_id>": {
    "title": "...",
    "artist": "...",
    "duration": "...",
    "file_id": "<telegram_file_id>"
  },
  ...
}
"""

import json
import os
import threading
import time

STORAGE_FILE = os.path.join(os.path.dirname(__file__), "audio_storage.json")

_store: dict = {}
_cache: dict = {}   # video_id -> {"data": {...}, "expires_at": float}
_lock = threading.Lock()

CACHE_TTL = 3600  # 1 hour


# ── persistence ───────────────────────────────────────────────────────────────

def _load() -> None:
    global _store
    if os.path.exists(STORAGE_FILE):
        try:
            with open(STORAGE_FILE, "r", encoding="utf-8") as f:
                _store = json.load(f)
        except Exception:
            _store = {}


def _save() -> None:
    with open(STORAGE_FILE, "w", encoding="utf-8") as f:
        json.dump(_store, f, indent=2, ensure_ascii=False)


_load()


# ── persistent store API ──────────────────────────────────────────────────────

def get(video_id: str) -> dict | None:
    """Return stored entry for video_id, or None if not found."""
    with _lock:
        return _store.get(video_id)


def add(video_id: str, data: dict) -> None:
    """Persist a new entry (title, artist, duration, file_id)."""
    with _lock:
        _store[video_id] = data
        _save()


# ── in-memory cache API ───────────────────────────────────────────────────────

def get_cached(video_id: str) -> dict | None:
    """Return in-memory cached response if still valid, else None."""
    with _lock:
        entry = _cache.get(video_id)
        if entry and time.time() < entry["expires_at"]:
            return entry["data"]
        if entry:
            del _cache[video_id]
        return None


def set_cached(video_id: str, data: dict) -> None:
    """Store response in memory with 1-hour TTL."""
    with _lock:
        _cache[video_id] = {
            "data": data,
            "expires_at": time.time() + CACHE_TTL,
        }


# ── admin/introspection API ─────────────────────────────────────────────────

def stats() -> dict:
    """Return storage counts for the admin panel (no raw data exposed)."""
    with _lock:
        return {
            "stored_tracks": len(_store),
            "cache_entries": len(_cache),
        }
