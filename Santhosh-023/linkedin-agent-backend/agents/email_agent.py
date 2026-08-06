import os
import re
import smtplib
import socket
import requests
from dotenv import load_dotenv

load_dotenv()

MAILROOK_KEY = os.getenv("MAILROOK_API_KEY")
SERPER_KEY   = os.getenv("SERPER_API_KEY")

MAILROOK_URL = "https://api.mailrook.com/v1/validate"  # + /{email} path param
SERPER_URL   = "https://google.serper.dev/search"

EMAIL_PATTERNS = [
    "{first}.{last}",
    "{f}{last}",
    "{first}{last}",
    "{first}",
    "{last}.{first}",
    "{first}_{last}",
    "{f}.{last}",
]


# ─────────────────────────────────────────
# STEP 1 — Generate email candidates
# ─────────────────────────────────────────
def generate_patterns(name: str, domain: str) -> list:
    parts = _clean_name(name)
    if not parts:
        return []

    first = parts[0]
    last  = parts[-1] if len(parts) > 1 else ""
    f     = first[0]

    seen    = set()
    results = []

    for pattern in EMAIL_PATTERNS:
        # Skip patterns that need last if we don't have one
        if not last and ("{last}" in pattern or "{f}" in pattern and "last" not in pattern):
            pass
        if not last:
            if "{last}" in pattern:
                continue
        local = pattern.format(first=first, last=last or first, f=f)
        email = f"{local}@{domain}".lower()
        if email not in seen:
            seen.add(email)
            results.append(email)

    return results


# ─────────────────────────────────────────
# STEP 2 — Search web for real email
# ─────────────────────────────────────────
def find_email_on_web(name: str, company: str, domain: str):
    """Search Serper to see if person's email appears anywhere publicly."""
    try:
        # Search for email patterns on the web
        query   = f'"{name}" "{company}" email contact'
        resp    = requests.post(
            SERPER_URL,
            headers={"X-API-KEY": SERPER_KEY, "Content-Type": "application/json"},
            json={"q": query, "num": 5},
            timeout=10,
        )
        if resp.status_code != 200:
            return None

        text = str(resp.json())

        # Extract any email from the results matching the domain
        pattern = rf"[a-zA-Z0-9._%+\-]+@{re.escape(domain)}"
        matches = re.findall(pattern, text, re.IGNORECASE)

        # Filter out generic emails (info@, hr@, careers@)
        generic = {"info", "hr", "careers", "support", "contact", "admin", "sales", "hello", "team"}
        for email in matches:
            local = email.split("@")[0].lower()
            if local not in generic and len(local) > 2:
                return email.lower()

    except Exception as e:
        print(f"[email] web search error: {e}")

    return None


# ─────────────────────────────────────────
# STEP 3 — Verify with MailRook
# ─────────────────────────────────────────
def verify_mailrook(email: str) -> dict:
    """Verify email using MailRook API — email is a path param: /v1/validate/{email}"""
    try:
        url  = f"{MAILROOK_URL}/{email}"
        resp = requests.get(
            url,
            headers={"Authorization": f"Bearer {MAILROOK_KEY}", "Accept": "application/json"},
            timeout=15,
        )
        print(f"[mailrook] {email} -> HTTP {resp.status_code}")

        if resp.status_code == 401:
            return {"status": "unknown", "reason": "Invalid API key"}
        if resp.status_code == 402:
            return {"status": "unknown", "reason": "Daily limit reached"}
        if resp.status_code != 200:
            return {"status": "unknown", "reason": f"HTTP {resp.status_code}"}

        outer = resp.json()
        data  = outer.get("data", outer)  # actual payload is nested under "data" key

        # Map MailRook fields to our status
        deliverable  = data.get("isv_deliverable", False)
        no_catchall  = data.get("isv_nocatchall")   # None means could not determine
        result_field = data.get("result", "")

        if deliverable and no_catchall is True:
            status = "valid"
        elif deliverable and no_catchall is False:
            status = "catch_all"
        elif deliverable and no_catchall is None:
            # Couldn't determine catch-all — treat as risky/guessed
            status = "catch_all"
        elif result_field in ("undeliverable",):
            status = "invalid"
        else:
            status = "unknown"

        return {
            "status":      status,
            "deliverable": deliverable,
            "catch_all":   no_catchall is False,
            "score":       data.get("score", 0),
            "trust_score": data.get("trust_score", 0),
            "reason":      result_field,
            "source":      "mailrook",
        }

    except Exception as e:
        print(f"[mailrook] error: {e}")
        return {"status": "unknown", "reason": str(e)}


# ─────────────────────────────────────────
# STEP 4 — SMTP fallback (unlimited, free)
# ─────────────────────────────────────────
def verify_smtp(email: str) -> dict:
    """Direct SMTP check — free, unlimited."""
    try:
        domain = email.split("@")[1]
        mx     = _get_mx(domain)
        if not mx:
            return {"status": "invalid", "reason": "No MX record", "source": "smtp"}

        with smtplib.SMTP(timeout=10) as smtp:
            smtp.connect(mx, 25)
            smtp.helo("verify.local")
            smtp.mail("check@verify.local")
            code, msg = smtp.rcpt(email)
            smtp.quit()

            if code == 250:
                return {"status": "valid",   "deliverable": True,  "source": "smtp"}
            elif code == 550:
                return {"status": "invalid", "deliverable": False, "source": "smtp"}
            else:
                return {"status": "unknown", "reason": f"Code {code}", "source": "smtp"}

    except smtplib.SMTPConnectError:
        return {"status": "unknown", "reason": "Connection refused", "source": "smtp"}
    except Exception as e:
        return {"status": "unknown", "reason": str(e), "source": "smtp"}


def _get_mx(domain: str):
    try:
        import dns.resolver
        answers = dns.resolver.resolve(domain, "MX")
        return str(sorted(answers, key=lambda r: r.preference)[0].exchange).rstrip(".")
    except Exception:
        pass

    # Fallback: common mail hosts
    try:
        return socket.getaddrinfo(f"mail.{domain}", 25)[0][4][0]
    except Exception:
        return None


# In-memory domain cache: tracks catch-all status to save API credits
# { "infosys.com": True }  → known catch-all, skip MailRook for other employees
_domain_catchall_cache: dict = {}


# ─────────────────────────────────────────
# MAIN — Find + Verify email for a person
# ─────────────────────────────────────────
def find_and_verify_email(name: str, company: str, domain: str) -> dict:
    """
    Full pipeline:
    1. Search web for real email
    2. Domain cache shortcut (skip MailRook if domain already known catch-all)
    3. Try patterns with MailRook (1 call only — catches catch-all on first hit)
    4. SMTP fallback
    5. Return best guess
    """
    empty = {"email": None, "status": "not_found", "deliverable": False, "confidence": 0, "source": None}

    if not domain:
        return empty

    patterns = generate_patterns(name, domain)
    if not patterns:
        return empty

    # Step 1 — Web search for a real email appearing publicly
    found_email = find_email_on_web(name, company, domain)
    if found_email:
        print(f"[email] found on web: {found_email}")
        verification = verify_mailrook(found_email)
        if verification["status"] in ("valid", "catch_all"):
            return {
                "email":       found_email,
                "status":      verification["status"],
                "deliverable": verification.get("deliverable", True),
                "confidence":  95,
                "source":      "web+mailrook",
            }

    # Step 2 — Domain cache shortcut (already know it's catch-all → no API call needed)
    if _domain_catchall_cache.get(domain):
        print(f"[email] domain {domain} is catch-all (cached), skipping MailRook")
        return {
            "email":       patterns[0],
            "status":      "catch_all",
            "deliverable": True,
            "confidence":  60,
            "source":      "pattern+domain-cache",
        }

    # Step 3 — Try ONE MailRook call (conserve 100/day quota)
    print(f"[email] MailRook check: {patterns[0]}")
    verification = verify_mailrook(patterns[0])

    if verification["status"] == "valid":
        return {
            "email":       patterns[0],
            "status":      "valid",
            "deliverable": True,
            "confidence":  90,
            "source":      "pattern+mailrook",
        }
    elif verification["status"] == "catch_all":
        _domain_catchall_cache[domain] = True  # cache so future calls skip MailRook
        return {
            "email":       patterns[0],
            "status":      "catch_all",
            "deliverable": True,
            "confidence":  60,
            "source":      "pattern+mailrook",
        }
    elif verification["status"] == "invalid":
        # First pattern invalid — try second pattern once
        if len(patterns) > 1:
            v2 = verify_mailrook(patterns[1])
            if v2["status"] == "valid":
                return {"email": patterns[1], "status": "valid", "deliverable": True, "confidence": 85, "source": "pattern+mailrook"}
            elif v2["status"] == "catch_all":
                _domain_catchall_cache[domain] = True
                return {"email": patterns[0], "status": "catch_all", "deliverable": True, "confidence": 60, "source": "pattern+mailrook"}

    # Step 4 — SMTP fallback (unlimited, free)
    for email in patterns[:2]:
        smtp_result = verify_smtp(email)
        if smtp_result["status"] == "valid":
            return {"email": email, "status": "valid", "deliverable": True, "confidence": 70, "source": "smtp"}

    # Step 5 — Best guess (unverified)
    if patterns:
        return {"email": patterns[0], "status": "guessed", "deliverable": False, "confidence": 40, "source": "pattern"}

    return empty


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────
def _clean_name(name: str) -> list:
    # Strip everything after | @ - (title/company often appended in search results)
    for sep in ["|", " at ", " - ", "@"]:
        if sep in name:
            name = name.split(sep)[0]
    name  = re.sub(r"[^a-zA-Z\s]", "", name).strip()
    words = name.split()
    # Keep real name words: at least 2 chars, max 20 chars, stop at company words
    stop  = {"company", "limited", "ltd", "pvt", "inc", "corp", "manager", "engineer", "director"}
    parts = []
    for w in words:
        if w.lower() in stop:
            break
        if len(w) >= 2:
            parts.append(w.lower())
        elif len(w) == 1:
            # Single letter = initial — keep it
            parts.append(w.lower())
    # Only first 2 parts (first + last name)
    return parts[:2]
