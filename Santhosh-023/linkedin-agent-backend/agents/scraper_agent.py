import requests
import time
import re
from bs4 import BeautifulSoup

TIMEOUT = 10
DELAY = 2.0

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

TEAM_PAGE_PATHS = [
    "/about", "/team", "/leadership", "/management",
    "/our-team", "/people", "/contact", "/about-us",
    "/who-we-are", "/meet-the-team",
]

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_PATTERN = re.compile(r"[\+]?[(]?[0-9]{3}[)]?[-\s\.]?[0-9]{3}[-\s\.]?[0-9]{4,6}")


def _get(url: str):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        if resp.status_code == 200:
            return resp.text
    except Exception:
        pass
    return None


def scrape_company_website(domain: str, role_keywords: list) -> list:
    """Try scraping team/leadership pages from company website."""
    people = []
    base_url = f"https://{domain}"

    for path in TEAM_PAGE_PATHS:
        url = f"{base_url}{path}"
        html = _get(url)
        if not html:
            time.sleep(DELAY)
            continue

        extracted = _extract_people(html, domain, role_keywords)
        people.extend(extracted)
        time.sleep(DELAY)

        if len(people) >= 10:
            break

    # Deduplicate by name
    seen = set()
    unique = []
    for p in people:
        if p["name"] not in seen:
            seen.add(p["name"])
            unique.append(p)

    return unique


def _extract_people(html: str, domain: str, role_keywords: list) -> list:
    soup = BeautifulSoup(html, "html.parser")
    people = []

    emails = EMAIL_PATTERN.findall(html)
    emails = [e for e in emails if not e.endswith((".png", ".jpg", ".gif", ".css", ".js"))]
    phones = PHONE_PATTERN.findall(html)

    person_selectors = [
        "[class*='team-member']", "[class*='staff']", "[class*='person']",
        "[class*='leadership']", "[class*='employee']", "[class*='team_member']",
    ]

    found_blocks = []
    for sel in person_selectors:
        blocks = soup.select(sel)
        if blocks:
            found_blocks = blocks[:20]
            break

    for block in found_blocks:
        text = block.get_text(" ", strip=True)
        name = _extract_name(block)
        title = _extract_title(block, role_keywords)

        if not name or len(name) < 4:
            continue

        person_email = None
        name_parts = name.lower().split()
        for email in emails:
            if any(part in email.lower() for part in name_parts if len(part) > 2):
                person_email = email
                break

        people.append({
            "name": name,
            "title": title,
            "email": person_email,
            "email_source": "scraped" if person_email else None,
            "phone": phones[0] if phones else None,
            "source": "website",
            "linkedin_url": None,
            "snippet": text[:200],
        })

    # Fallback: create people from personal emails found on page (skip generic ones)
    GENERIC = {"info", "contact", "hr", "careers", "support", "hello", "team",
               "admin", "sales", "marketing", "enquiry", "inquiry", "noreply",
               "no-reply", "mail", "office", "recruitment", "jobs", "webmaster"}
    if not people and emails:
        for email in emails[:10]:
            local = email.split("@")[0].lower()
            if local in GENERIC:
                continue
            # Must look like a personal email: letters only or first.last pattern
            if not re.match(r'^[a-z]+[\.\-_]?[a-z]+$', local):
                continue
            name = local.replace(".", " ").replace("_", " ").replace("-", " ").title()
            if len(name.split()) < 2:  # need at least first + last
                continue
            people.append({
                "name": name,
                "title": "",
                "email": email,
                "email_source": "scraped",
                "phone": None,
                "source": "website",
                "linkedin_url": None,
                "snippet": f"Email found on {domain}",
            })

    return people


def _extract_name(block) -> str:
    for tag in ["h1", "h2", "h3", "h4", "strong", "b"]:
        el = block.select_one(tag)
        if el:
            text = el.get_text(strip=True)
            if 3 < len(text) < 50 and not any(c.isdigit() for c in text):
                return text
    return ""


def _extract_title(block, role_keywords: list) -> str:
    for tag in ["p", "span"]:
        elements = block.select(tag)
        for el in elements:
            text = el.get_text(strip=True)
            if any(kw.lower() in text.lower() for kw in role_keywords):
                return text[:100]
            if any(word in text.lower() for word in ["manager", "director", "head", "lead", "officer", "engineer"]):
                return text[:100]
    return ""
