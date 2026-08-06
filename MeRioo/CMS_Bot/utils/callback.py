"""
Bot Webhook Callback
====================
Sends generated PDF results back to the bot via a signed POST request.

The bot endpoint ``POST /webhook/pdf-result`` receives the callback,
matches it to the original task, and delivers DMs to recipients.
"""

import hashlib
import hmac
import json
import logging
import os
import time
import uuid

import aiohttp

from config import BOT_WEBHOOK_URL, PDF_SERVICE_SECRET

logger = logging.getLogger("pdf_service.callback")


def _build_callback_signature(payload_bytes: bytes, timestamp: str, nonce: str) -> str:
    """
    Compute HMAC-SHA256 signature for the callback payload.

    The canonical form matches the bot's verifier:
    ``POST\n/webhook/pdf-result\n{timestamp}\n{nonce}`` + raw body bytes.

    Uses PDF_SERVICE_SECRET (shared between PDF service and bot).
    """
    if not PDF_SERVICE_SECRET:
        logger.warning("PDF_SERVICE_SECRET not set — sending unsigned callback")
        return ""

    secret = PDF_SERVICE_SECRET.encode("utf-8")
    canonical = f"POST\n/webhook/pdf-result\n{timestamp}\n{nonce}".encode("utf-8")
    canonical += payload_bytes
    return hmac.new(secret, canonical, hashlib.sha256).hexdigest()


async def send_callback(task_id: str) -> bool:
    """
    Notify the bot that generated PDFs are ready for a task.

    Sends only the task ID — the bot fetches the full task detail
    (task_type, room_id, parts, results) from the backend itself.

    Parameters
    ----------
    task_id:
        The PDF Task ID (PDF_XXXXXXXX).

    Returns
    -------
    True if the notification was delivered successfully.
    """
    if not BOT_WEBHOOK_URL:
        logger.error("BOT_WEBHOOK_URL not configured — cannot notify bot for %s", task_id)
        return False

    payload = {
        "task_id": task_id,
    }

    payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    timestamp = str(int(time.time()))
    nonce = uuid.uuid4().hex
    signature = _build_callback_signature(payload_bytes, timestamp, nonce)

    headers = {
        "Content-Type": "application/json",
        "X-Timestamp": timestamp,
        "X-Nonce": nonce,
    }
    if signature:
        headers["X-Signature"] = signature

    url = BOT_WEBHOOK_URL.rstrip("/")
    if not url.endswith("/webhook/pdf-result"):
        url = f"{url}/webhook/pdf-result"

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                data=payload_bytes,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status in (200, 204):
                    logger.info("Callback delivered for task %s (HTTP %d)", task_id, resp.status)
                    return True
                body = await resp.text()
                logger.warning(
                    "Callback failed for task %s: HTTP %d — %s",
                    task_id, resp.status, body[:500],
                )
                return False
    except Exception:
        logger.exception("Callback delivery error for task %s", task_id)
        return False
