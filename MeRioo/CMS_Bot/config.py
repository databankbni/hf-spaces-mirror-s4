"""
Xentra PDF Generator — Configuration
=====================================
Environment variables for the PDF generation service.
"""

import os
import logging

logger = logging.getLogger("pdf_service.config")

# ── Backend connection ──────────────────────────────────────────────────
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000/api/v1/")
if not BACKEND_URL.endswith("/"):
    BACKEND_URL += "/"

# ── HMAC signing (same secret as the bot — used for backend auth) ──────
REQUEST_SIGNING_SECRET = os.getenv("REQUEST_SIGNING_SECRET", "")
if not REQUEST_SIGNING_SECRET:
    logger.warning(
        "REQUEST_SIGNING_SECRET is not set. "
        "Backend requests will not be signed."
    )

# ── Webhook token (same secret as backend's WEBHOOK_SECRET) ────────────
# Sent as X-Webhook-Token header on every request to BotAPIView endpoints.
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
if not WEBHOOK_SECRET:
    logger.warning(
        "WEBHOOK_SECRET is not set. "
        "Backend BotAPIView requests will be rejected."
    )

# ── Bot callback ────────────────────────────────────────────────────────
BOT_WEBHOOK_URL = os.getenv("BOT_WEBHOOK_URL", "")
if not BOT_WEBHOOK_URL:
    logger.warning(
        "BOT_WEBHOOK_URL is not set. "
        "PDF results cannot be delivered to the bot."
    )

PDF_SERVICE_SECRET = os.getenv("PDF_SERVICE_SECRET", "")
if not PDF_SERVICE_SECRET:
    logger.warning(
        "PDF_SERVICE_SECRET is not set. "
        "Callback authentication will be disabled."
    )

# ── Logo / watermark cache TTL (seconds) ───────────────────────────────
LOGO_CACHE_TTL = int(os.getenv("LOGO_CACHE_TTL", 7200))  # 2 hours

# ── Generator settings ─────────────────────────────────────────────────
PDF_GENERATION_TIMEOUT = int(os.getenv("PDF_GENERATION_TIMEOUT", 60))  # seconds
MAX_CONCURRENT_JOBS = int(os.getenv("MAX_CONCURRENT_JOBS", 2))

# ── Service identity ────────────────────────────────────────────────────
SERVICE_VERSION = os.getenv("PDF_SERVICE_VERSION", "1.0.0")
