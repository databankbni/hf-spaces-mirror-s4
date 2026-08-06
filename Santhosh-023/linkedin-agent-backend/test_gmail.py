import smtplib, os
from dotenv import load_dotenv
load_dotenv()

sender   = os.getenv("GMAIL_SENDER", "")
password = os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "")

print(f"Sender:   {sender}")
print(f"Password: {password}")
print(f"Length:   {len(password)}")
print()

# Try port 587 STARTTLS
print("--- Trying port 587 (STARTTLS) ---")
try:
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.ehlo()
        smtp.login(sender, password)
        print("LOGIN OK on port 587!")
except Exception as e:
    print(f"Port 587 failed: {e}")

# Try port 465 SSL
print()
print("--- Trying port 465 (SSL) ---")
try:
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
        smtp.login(sender, password)
        print("LOGIN OK on port 465!")
except Exception as e:
    print(f"Port 465 failed: {e}")
