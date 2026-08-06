"""
HMAC-SHA256 request signing for PDF Generator → Backend communication.

Mirrors the algorithm in ``backend/apps/common/signing.py`` and
``xentra-bot/utils/request_signing.py`` so that the backend's
``RequestSigningMiddleware`` can validate PDF Generator requests.
"""

import hashlib
import hmac
import logging
import time
import uuid
from typing import Optional

from config import REQUEST_SIGNING_SECRET, WEBHOOK_SECRET

logger = logging.getLogger("pdf_service.signing")


def _get_secret() -> Optional[bytes]:
    """Return the HMAC signing key, or None if not configured."""
    if not REQUEST_SIGNING_SECRET:
        return None
    return REQUEST_SIGNING_SECRET.encode("utf-8")


def _compute_signature(
    method: str,
    path: str,
    body: bytes,
    timestamp: str,
    nonce: str,
    *,
    secret: Optional[bytes] = None,
) -> str:
    """
    Compute HMAC-SHA256 signature, identical algorithm to the backend's
    ``_compute_signature()`` in ``common/signing.py``.

    Canonical form::

        HMAC-SHA256(secret, method | '\\n' | path | '\\n' | body_hash | '\\n' | timestamp | '\\n' | nonce)
    """
    if secret is None:
        secret = _get_secret()
        if secret is None:
            raise RuntimeError(
                "REQUEST_SIGNING_SECRET is not configured. "
                "Set it in the PDF Generator environment."
            )

    body_hash = hashlib.sha256(body).hexdigest()
    canonical = "\n".join([method.upper(), path, body_hash, timestamp, nonce])

    return hmac.new(secret, canonical.encode("utf-8"), hashlib.sha256).hexdigest()


def sign_request(
    method: str,
    path: str,
    body: bytes = b"",
    *,
    secret: Optional[bytes] = None,
) -> dict[str, str]:
    """
    Build HMAC signing headers for an outgoing request.

    Returns a dict with ``X-Timestamp``, ``X-Nonce``, ``X-Signature``,
    and ``X-Bot-Origin`` headers.
    """
    timestamp = str(int(time.time()))
    nonce = uuid.uuid4().hex
    sig = _compute_signature(method, path, body, timestamp, nonce, secret=secret)

    headers = {
        "X-Timestamp": timestamp,
        "X-Nonce": nonce,
        "X-Signature": sig,
    }

    # Include the webhook token so BotAPIView.check_auth() accepts the request.
    if WEBHOOK_SECRET:
        headers["X-Webhook-Token"] = WEBHOOK_SECRET

    return headers


def verify_signature(
    method: str,
    path: str,
    body: bytes,
    timestamp: str,
    nonce: str,
    signature: str,
    *,
    secret: Optional[bytes] = None,
    max_age: int = 300,
) -> bool:
    """
    Verify an incoming HMAC-SHA256 signature.

    Returns True if valid, False otherwise.  Checks timestamp freshness
    within ``max_age`` seconds.
    """
    try:
        ts = int(timestamp)
        if abs(time.time() - ts) > max_age:
            logger.warning("Signature timestamp expired (age=%ds)", abs(time.time() - ts))
            return False
    except (ValueError, TypeError):
        logger.warning("Invalid timestamp in signature: %s", timestamp)
        return False

    expected = _compute_signature(method, path, body, timestamp, nonce, secret=secret)
    return hmac.compare_digest(expected, signature)
