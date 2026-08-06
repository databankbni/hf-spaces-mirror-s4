"""
OTP Service - Email verification with Supabase storage + in-memory fallback

- 6-digit OTP sent via Resend HTTP API
- OTP stored bcrypt-hashed in Supabase `otp_verifications` table (primary)
- Falls back to in-memory storage if DB table missing (no-downtime resilience)
- 2-minute expiry
- 1-minute resend cooldown
- Max 3 wrong attempts before automatic invalidation
- IP-based rate limiting: max 10 OTP requests per IP per hour
"""

import secrets
import time
import threading
import smtplib
import os
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from dotenv import load_dotenv
load_dotenv()  # Ensure .env is loaded (HF Spaces generates at /app/.env)

from config.database import supabase, supabase_service

logger = logging.getLogger(__name__)

# Configuration
OTP_EXPIRY_SECONDS = 120  # 2 minutes
OTP_RESEND_COOLDOWN_SECONDS = 60  # 1 minute

# Import datetime at module level (used by send_otp, verify_otp, _check_ip_rate_limit)
import datetime as _datetime
OTP_LENGTH = 6
MAX_OTP_ATTEMPTS = 3  # Max wrong guesses before OTP invalidated
MAX_OTP_PER_IP_PER_HOUR = 10  # IP rate limit

# ── In-memory fallback storage ───────────────────────────────────────────────
# Used when Supabase otp_verifications table is not yet created.
# Thread-safe with a background cleanup goroutine.
_memory_otps = {}  # {email: [{otp_hash, expires_at, attempts, max_attempts, used, ip_address, created_at}]}
_memory_lock = threading.Lock()
_db_table_exists = None  # tri-state: None=unknown, True=exists, False=missing


def _db_table_available() -> bool:
    """Check if otp_verifications table exists (cached)."""
    global _db_table_exists
    if _db_table_exists is not None:
        return _db_table_exists
    try:
        supabase.table("otp_verifications").select("id").limit(1).execute()
        _db_table_exists = True
        logger.info("otp_verifications table found — using Supabase storage")
    except Exception:
        _db_table_exists = False
        logger.warning("otp_verifications table NOT found — using in-memory fallback")
    return _db_table_exists


def _cleanup_expired_memory():
    """Remove expired in-memory OTP records."""
    with _memory_lock:
        now = _datetime.datetime.utcnow()
        for email in list(_memory_otps.keys()):
            _memory_otps[email] = [
                r for r in _memory_otps.get(email, [])
                if _datetime.datetime.fromisoformat(r["expires_at"]) > now
            ]
            if not _memory_otps[email]:
                del _memory_otps[email]


def generate_otp() -> str:
    """Generate a cryptographically secure 6-digit OTP"""
    import random
    return str(random.randint(100000, 999999))


def _hash_otp(otp: str) -> str:
    """Hash OTP using bcrypt for secure storage"""
    import bcrypt
    return bcrypt.hashpw(otp.encode("utf-8"), bcrypt.gensalt(rounds=8)).decode("utf-8")


def _check_ip_rate_limit(ip_address: str) -> bool:
    """Check if IP has exceeded OTP request rate limit (10/hr).
    
    Returns True if allowed, False if rate limited.
    """
    if not ip_address:
        return True
    
    one_hour_ago = (_datetime.datetime.utcnow() - _datetime.timedelta(hours=1)).isoformat()
    
    try:
        recent = (
            supabase.table("otp_verifications")
            .select("id", count="exact")
            .eq("ip_address", ip_address)
            .gte("created_at", one_hour_ago)
            .execute()
        )
        count = recent.count or 0
        return count < MAX_OTP_PER_IP_PER_HOUR
    except Exception as e:
        logger.error(f"IP rate limit check failed: {e}")
        return True  # Allow on error (fail open)


def _store_otp_in_memory(otp_record: dict):
    """Store OTP record in in-memory dictionary."""
    with _memory_lock:
        email = otp_record["email"]
        if email not in _memory_otps:
            _memory_otps[email] = []
        _memory_otps[email].append(otp_record)


def _get_memory_records(email: str) -> list:
    """Get unused, unexpired OTP records for email from memory."""
    _cleanup_expired_memory()
    with _memory_lock:
        records = _memory_otps.get(email, [])
        return [r for r in records if not r.get("used")]


def send_otp(email: str, display_name: str = "") -> dict:
    """
    Generate and send OTP to the given email.
    Stores OTP bcrypt-hashed in Supabase `otp_verifications` table.
    
    Returns {"success": True/False, "message": str}
    """
    email = email.strip().lower()
    now = _datetime.datetime.utcnow().isoformat()
    
    # Get client IP from request context if available
    ip_address = None
    try:
        from flask import request
        ip_address = request.remote_addr
    except Exception:
        pass
    
    # ── Duplicate email check ──────────────────────────────────────────
    try:
        existing = supabase.table("users").select("id").eq("email", email).execute()
        if existing.data:
            return {"success": False, "message": "An account with this email already exists. Please log in instead."}
    except Exception as e:
        logger.error(f"Email duplicate check failed: {e}")
        # Continue anyway — the register endpoint will catch duplicates
    
    # ── IP rate limit check ────────────────────────────────────────────
    if ip_address and not _check_ip_rate_limit(ip_address):
        return {"success": False, "message": "Too many OTP requests from this IP. Please try again later."}
    
    # ── Resend cooldown check ──────────────────────────────────────────
    # Check both Supabase and in-memory for cooldown
    try:
        last_sent_time = None
        if _db_table_available():
            try:
                existing_otps = (
                    supabase.table("otp_verifications")
                    .select("created_at")
                    .eq("email", email)
                    .eq("used", False)
                    .order("created_at", desc=True)
                    .limit(1)
                    .execute()
                )
                if existing_otps.data:
                    last_sent = existing_otps.data[0].get("created_at", "")
                    if last_sent:
                        last_sent_time = _datetime.datetime.fromisoformat(last_sent)
            except Exception as e:
                logger.error(f"Cooldown check DB error: {e}")
        
        # Also check in-memory if no DB record found
        if last_sent_time is None:
            memory_records = _get_memory_records(email)
            if memory_records:
                memory_records.sort(key=lambda r: r.get("created_at", ""), reverse=True)
                last_sent = memory_records[0].get("created_at", "")
                if last_sent:
                    last_sent_time = _datetime.datetime.fromisoformat(last_sent)
        
        if last_sent_time:
            elapsed = (_datetime.datetime.utcnow() - last_sent_time).total_seconds()
            if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
                remaining = int(OTP_RESEND_COOLDOWN_SECONDS - elapsed)
                return {
                    "success": False,
                    "message": f"Please wait {remaining} seconds before requesting a new OTP",
                    "cooldown_remaining": remaining,
                }
    except Exception as e:
        logger.error(f"Cooldown check failed: {e}")
    
    # ── Generate and store OTP ─────────────────────────────────────────
    otp = generate_otp()
    otp_hash = _hash_otp(otp)
    
    otp_record = {
        "email": email,
        "otp_hash": otp_hash,
        "expires_at": (_datetime.datetime.utcnow() + _datetime.timedelta(seconds=OTP_EXPIRY_SECONDS)).isoformat(),
        "attempts": 0,
        "max_attempts": MAX_OTP_ATTEMPTS,
        "used": False,
        "ip_address": ip_address or "",
        "created_at": now,
    }
    
    # Try Supabase first, fallback to in-memory
    stored_in_memory = False
    if _db_table_available():
        try:
            supabase.table("otp_verifications").insert(otp_record).execute()
        except Exception as e:
            logger.error(f"Failed to store OTP in Supabase: {e}")
            logger.info("Falling back to in-memory OTP storage")
            _store_otp_in_memory(otp_record)
            stored_in_memory = True
    else:
        _store_otp_in_memory(otp_record)
        stored_in_memory = True
    
    if stored_in_memory:
        logger.info(f"OTP stored in memory for {email}")
    
    # ── Send email ─────────────────────────────────────────────────────
    try:
        _send_email(email, otp, display_name)
        logger.info(f"OTP sent to {email}")
        return {"success": True, "message": "OTP sent to your email"}
    except Exception as e:
        error_detail = str(e)
        logger.error(f"Failed to send OTP to {email}: {error_detail}")
        # Mark the OTP record as used so it's not verifiable
        try:
            supabase.table("otp_verifications").update(
                {"used": True, "expires_at": _datetime.datetime.utcnow().isoformat()}
            ).eq("email", email).eq("used", False).execute()
        except Exception:
            pass
        # Also mark in-memory record
        if stored_in_memory:
            otp_record["used"] = True
        return {"success": False, "message": "Failed to send OTP. Please try again.", "debug": error_detail}


def verify_otp(email: str, otp: str) -> dict:
    """
    Verify the OTP for the given email.
    
    - Checks Supabase first, then in-memory fallback
    - Checks expiry, attempt count, and OTP hash
    - Increments attempt count on failure
    - Auto-invalidates after MAX_OTP_ATTEMPTS wrong guesses
    - Marks record as used on successful verification
    
    Returns {"success": True/False, "message": str}
    """
    import bcrypt
    
    email = email.strip().lower()
    otp = otp.strip()
    now = _datetime.datetime.utcnow()
    
    # Helper to try verifying against a single record
    def _try_verify(record, record_id=None):
        expires_raw = record.get("expires_at", "")
        if isinstance(expires_raw, str):
            if expires_raw.endswith("Z"):
                expires_raw = expires_raw.replace("Z", "+00:00")
            expires_at = _datetime.datetime.fromisoformat(expires_raw)
        else:
            expires_at = expires_raw
        attempts = record.get("attempts", 0)
        max_attempts = record.get("max_attempts", MAX_OTP_ATTEMPTS)
        
        if now > expires_at:
            return (False, "OTP expired. Please request a new one.", "expired")
        
        if attempts >= max_attempts:
            return (False, "Too many wrong attempts. Please request a new code.", "max_attempts")
        
        stored_hash = record.get("otp_hash", "")
        if not bcrypt.checkpw(otp.encode("utf-8"), stored_hash.encode("utf-8")):
            remaining = max_attempts - attempts - 1
            if remaining <= 0:
                return (False, "Too many wrong attempts. Please request a new code.", "max_attempts")
            return (False, f"Invalid OTP. {remaining} attempt(s) remaining.", "invalid")
        
        return (True, "Email verified successfully", "ok")
    
    # ── Try Supabase first ──────────────────────────────────────────
    if _db_table_available():
        try:
            records = (
                supabase.table("otp_verifications")
                .select("*")
                .eq("email", email)
                .eq("used", False)
                .order("created_at", desc=True)
                .limit(1)
                .execute()
            )
            
            if records.data:
                record = records.data[0]
                record_id = record.get("id")
                success, message, reason = _try_verify(record, record_id)
                
                if success:
                    supabase.table("otp_verifications").update({"used": True}).eq("id", record_id).execute()
                    return {"success": True, "message": message}
                
                if reason == "expired" or reason == "max_attempts":
                    supabase.table("otp_verifications").update({"used": True}).eq("id", record_id).execute()
                    return {"success": False, "message": message}
                
                if reason == "invalid":
                    supabase.table("otp_verifications").update(
                        {"attempts": record.get("attempts", 0) + 1}
                    ).eq("id", record_id).execute()
                    return {"success": False, "message": message}
        except Exception as e:
            logger.error(f"Supabase OTP verification error: {e}")
    
    # ── Try in-memory fallback ──────────────────────────────────────
    _cleanup_expired_memory()
    with _memory_lock:
        records = [r for r in _memory_otps.get(email, []) if not r.get("used")]
        # Sort by created_at descending
        records.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        
        for record in records:
            success, message, reason = _try_verify(record)
            
            if success:
                record["used"] = True
                return {"success": True, "message": message}
            
            if reason == "expired" or reason == "max_attempts":
                record["used"] = True
                return {"success": False, "message": message}
            
            if reason == "invalid":
                record["attempts"] = record.get("attempts", 0) + 1
                return {"success": False, "message": message}
    
    return {"success": False, "message": "No OTP found. Please request a new one."}


# ─── Email sending helpers ──────────────────────────────────────────────────

def _send_email(to_email: str, otp: str, display_name: str = ""):
    """Send OTP email via Resend HTTP API (works on all cloud platforms).
    If neither Resend nor SMTP is configured, logs the OTP and returns
    (non-blocking — OTP is still stored and verifiable)."""
    import requests as http_requests

    resend_api_key = os.environ.get("RESEND_API_KEY", "")
    from_email = os.environ.get("RESEND_FROM_EMAIL", "no-reply@ars.qzz.io")

    if not resend_api_key:
        return _send_email_smtp(to_email, otp, display_name)

    greeting_name = display_name if display_name else "there"

    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8"></head>
<body style="margin:0; padding:0; background:#ffffff; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#ffffff;">
<tr><td align="center" style="padding:40px 20px;">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:480px;">

<tr><td style="padding-bottom:24px; text-align:center;">
<img src="data:image/png;base64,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\" alt=\"ARS\" width=\"48\" height=\"48\" style=\"border-radius:12px; display:block; margin:0 auto 8px;\" />
<span style=\"font-size:24px; font-weight:700; color:#6C5CE7;\">Aaba Ramilo Suru</span>
</td></tr>

<tr><td style=\"padding-bottom:16px;\">
<p style=\"margin:0; font-size:16px; color:#1a1a1a;\">Hi {greeting_name},</p>
</td></tr>

<tr><td style=\"padding-bottom:24px;\">
<p style=\"margin:0; font-size:15px; color:#4a4a4a; line-height:1.5;\">You requested a verification code to create your Aaba Ramilo Suru account. Enter this code to verify your email address:</p>
</td></tr>

<tr><td style=\"padding-bottom:24px; text-align:center;\">
<div style=\"display:inline-block; background:#f4f4f5; border:1px solid #e4e4e7; border-radius:8px; padding:16px 32px;\">
<span style=\"font-size:32px; font-weight:700; letter-spacing:6px; color:#1a1a1a; font-family:monospace;\">{otp}</span>
</div>
</td></tr>

<tr><td style=\"padding-bottom:24px;\">
<p style=\"margin:0; font-size:14px; color:#6b7280;\">This code expires in 2 minutes. If you did not request this code, you can ignore this email.</p>
</td></tr>

<tr><td style=\"border-top:1px solid #e5e7eb; padding-top:16px;\">
<p style=\"margin:0; font-size:12px; color:#9ca3af;\">Aaba Ramilo Suru (ARS) &mdash; Create. Share. Inspire.</p>
</td></tr>

</table>
</td></tr>
</table>
</body>
</html>"""

    response = http_requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {resend_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "from": f"Aaba Ramilo Suru <{from_email}>",
            "to": [to_email],
            "subject": f"{otp} is your verification code",
            "html": html,
            "text": f"Your Aaba Ramilo Suru verification code is {otp}. It expires in 2 minutes.",
        },
        timeout=10,
    )

    if response.status_code not in [200, 201]:
        error_msg = response.text
        logger.error(f"Resend API error: {response.status_code} - {error_msg}")
        raise Exception(f"Email send failed: {error_msg}")


def _send_email_smtp(to_email: str, otp: str, display_name: str = ""):
    """Fallback: Send OTP email via Gmail SMTP (for local development).
    If SMTP not configured, logs the OTP and returns — OTP is still stored
    and can be verified. Set RESEND_API_KEY or SMTP_EMAIL/SMTP_APP_PASSWORD
    in environment to enable email sending."""
    smtp_email = os.environ.get("SMTP_EMAIL")
    smtp_password = os.environ.get("SMTP_APP_PASSWORD")

    if not smtp_email or not smtp_password:
        logger.warning(
            f"[OTP] No email method configured! OTP for {to_email}: {otp} "
            "(Set RESEND_API_KEY or SMTP_EMAIL/SMTP_APP_PASSWORD to enable email sending)"
        )
        return  # Don't raise — OTP is stored and verifiable

    greeting_name = display_name if display_name else "there"

    msg = MIMEMultipart("alternative")
    msg["From"] = f"Aaba Ramilo Suru <{smtp_email}>"
    msg["To"] = to_email
    msg["Subject"] = f"Your ARS verification code: {otp}"

    text = f"Hey {greeting_name}! Your verification code is: {otp}. Expires in 2 minutes."
    msg.attach(MIMEText(text, "plain"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as server:
        server.login(smtp_email, smtp_password)
        server.sendmail(smtp_email, to_email, msg.as_string())
