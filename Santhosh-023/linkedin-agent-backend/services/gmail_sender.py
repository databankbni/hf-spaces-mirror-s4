import os
import smtplib
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / ".env")

GMAIL_SENDER   = os.getenv("GMAIL_SENDER", "")
GMAIL_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "")

if not GMAIL_SENDER or not GMAIL_PASSWORD:
    print("[gmail] WARNING: GMAIL_SENDER or GMAIL_APP_PASSWORD not set — emails will fail")


def send_single(to_email: str, subject: str, body: str) -> dict:
    """Send one email via Gmail SMTP SSL."""
    try:
        msg = MIMEMultipart()
        msg["From"]    = GMAIL_SENDER
        msg["To"]      = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
            smtp.login(GMAIL_SENDER, GMAIL_PASSWORD)
            smtp.send_message(msg)

        print(f"[gmail] sent -> {to_email}")
        return {"status": "sent", "error": None}

    except Exception as e:
        print(f"[gmail] failed -> {to_email}: {e}")
        return {"status": "failed", "error": str(e)}
