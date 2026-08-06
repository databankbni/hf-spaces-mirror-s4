"""
Logo & Watermark Cache
======================
Caches the Xentra logo and watermark as base64 strings in memory.
Refreshed every LOGO_CACHE_TTL seconds (default 2 hours).

On startup, ``warm_cache()`` fetches both images from the backend.
Getter functions return the cached value directly — they never block
the async event loop with synchronous refreshes.
"""

import base64
import logging
import time

import aiohttp

from config import BACKEND_URL, LOGO_CACHE_TTL

logger = logging.getLogger("pdf_service.cache")

# ── In-memory cache ─────────────────────────────────────────────────────
_logo_b64: str = ""
_watermark_b64: str = ""
_last_refresh: float = 0.0


def get_logo_b64() -> str:
    """Return the cached logo base64 string.  Empty string if not warmed yet."""
    return _logo_b64


def get_watermark_b64() -> str:
    """Return the cached watermark base64 string.  Empty string if not warmed yet."""
    return _watermark_b64


def is_cache_valid() -> bool:
    """Check if the cache is still fresh."""
    return (
        bool(_logo_b64 and _watermark_b64)
        and (time.time() - _last_refresh) <= LOGO_CACHE_TTL
    )


async def warm_cache() -> None:
    """
    Fetch logo and watermark from the backend and store as base64.
    Called on startup and whenever the cache is expired.

    This is a coroutine — safe to call from async contexts.
    """
    global _logo_b64, _watermark_b64, _last_refresh

    resources = [
        ("xentra_logo", "_logo_b64"),
        ("xentra_watermark", "_watermark_b64"),
    ]

    async with aiohttp.ClientSession() as session:
        for name, attr in resources:
            # BACKEND_URL already ends with /api/v1/ — resources are at
            # /api/v1/resources/<name>/image/
            url = f"{BACKEND_URL}resources/{name}/image/"

            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        raw_bytes = await resp.read()
                        b64 = base64.b64encode(raw_bytes).decode("ascii")
                        globals()[attr] = b64
                        logger.info(
                            "Cached %s (%d bytes, %d base64 chars)",
                            name, len(raw_bytes), len(b64),
                        )
                    else:
                        logger.warning(
                            "Failed to fetch %s: HTTP %d", name, resp.status
                        )
            except Exception:
                logger.exception("Error fetching %s from backend", name)

    if _logo_b64 and _watermark_b64:
        _last_refresh = time.time()
        logger.info("Logo/watermark cache refreshed at %.0f", _last_refresh)
    else:
        logger.warning(
            "Cache warm-up incomplete — logo=%s, watermark=%s",
            bool(_logo_b64), bool(_watermark_b64),
        )


async def refresh_if_expired() -> None:
    """Refresh the cache if it has expired.  Safe to call from async context."""
    if not is_cache_valid():
        logger.info("Cache expired, refreshing...")
        await warm_cache()
