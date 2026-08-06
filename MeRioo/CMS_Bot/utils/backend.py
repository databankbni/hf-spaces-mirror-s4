"""
Backend HTTP Client
===================
Handles all communication between the PDF Generator and the Xentra backend.
Uses HMAC-signed requests for authentication.
"""

import logging

import aiohttp

from config import BACKEND_URL
from models.schemas import PDFTaskData, PDFTaskDetail
from utils.signing import sign_request

logger = logging.getLogger("pdf_service.backend")

# Module-level session (managed by FastAPI lifespan in production)
_session: aiohttp.ClientSession | None = None


async def get_session() -> aiohttp.ClientSession:
    """Return the shared aiohttp session, creating one if needed."""
    global _session
    if _session is None or _session.closed:
        _session = aiohttp.ClientSession()
    return _session


async def close_session() -> None:
    """Close the shared aiohttp session on shutdown."""
    global _session
    if _session and not _session.closed:
        await _session.close()
        _session = None


async def _signed_get(path: str, params: dict | None = None) -> dict | None:
    """Perform a signed GET request to the backend. Returns parsed JSON or None."""
    session = await get_session()
    url = f"{BACKEND_URL.rstrip('/')}{path}"
    body = b""
    headers = sign_request("GET", path, body)

    try:
        async with session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status == 200:
                return await resp.json()
            logger.warning("Backend GET %s returned HTTP %d", path, resp.status)
            return None
    except Exception:
        logger.exception("Backend GET %s failed", path)
        return None


async def _signed_patch(path: str, json_data: dict) -> dict | None:
    """Perform a signed PATCH request to the backend. Returns parsed JSON or None."""
    session = await get_session()
    url = f"{BACKEND_URL.rstrip('/')}{path}"
    import json as json_mod
    body = json_mod.dumps(json_data).encode("utf-8")
    headers = sign_request("PATCH", path, body)
    headers["Content-Type"] = "application/json"

    try:
        async with session.patch(url, data=body, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status in (200, 204):
                try:
                    return await resp.json()
                except Exception:
                    return {"status": "ok"}
            logger.warning("Backend PATCH %s returned HTTP %d", path, resp.status)
            return None
    except Exception:
        logger.exception("Backend PATCH %s failed", path)
        return None


# ── Public API ──────────────────────────────────────────────────────────

async def fetch_task_data(task_id: str) -> PDFTaskData | None:
    """
    Fetch rendering data for a PDF Task from the backend.

    The backend endpoint ``/pdf-tasks/bot/{task_id}/data/`` returns all
    information needed to render the PDF: messages, names, avatars,
    logos, watermarks, agreement payloads, etc.

    The fetch is viewer-agnostic and performed once per task; viewer-specific
    rendering (self/other bubble layout) is handled inside the PDF service.
    """
    data = await _signed_get(f"/pdf-tasks/bot/{task_id}/data/")
    if data is None:
        return None

    try:
        return PDFTaskData(**data)
    except Exception:
        logger.exception("Failed to parse task data for %s", task_id)
        return None


async def fetch_task_detail(task_id: str) -> PDFTaskDetail | None:
    """
    Fetch full task details (including parts with recipient info)
    from the backend.
    """
    data = await _signed_get(f"/pdf-tasks/bot/{task_id}/")
    if data is None:
        return None

    try:
        return PDFTaskDetail(**data)
    except Exception:
        logger.exception("Failed to parse task detail for %s", task_id)
        return None


async def update_task_status(
    task_id: str,
    status: str,
    error_message: str = "",
    results: list[dict] | None = None,
) -> bool:
    """
    Update the status of a PDF Task on the backend.

    When ``status == "generated"`` and ``results`` is provided, the generated
    PDFs are stored on the task record (``results`` JSON) for the bot to fetch
    during delivery.

    Returns True if the update succeeded.
    """
    payload = {"status": status}
    if error_message:
        payload["error_message"] = error_message
    if results is not None:
        payload["results"] = results

    result = await _signed_patch(f"/pdf-tasks/bot/{task_id}/status/", payload)
    return result is not None
