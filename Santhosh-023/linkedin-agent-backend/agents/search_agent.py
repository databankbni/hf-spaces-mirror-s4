import os
import re
import time
import requests
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()

SERPER_KEY = os.getenv("SERPER_API_KEY")
SERPER_URL = "https://google.serper.dev/search"
DELAY      = 1


def _search(query: str, max_results: int = 20) -> list:
    """Search Google via Serper.dev API — returns clean JSON results."""
    try:
        print(f"[serper] searching: {query[:70]}")
        resp = requests.post(
            SERPER_URL,
            headers={"X-API-KEY": SERPER_KEY, "Content-Type": "application/json"},
            json={"q": query, "num": max_results, "hl": "en", "gl": "in"},
            timeout=15,
        )
        print(f"[serper] status={resp.status_code}")
        if resp.status_code != 200:
            print(f"[serper] error body: {resp.text[:200]}")
            return []

        data    = resp.json()
        organic = data.get("organic", [])
        results = [
            {
                "title": r.get("title", ""),
                "href":  r.get("link",  ""),
                "body":  r.get("snippet", ""),
            }
            for r in organic
        ]
        print(f"[serper] found {len(results)} results")
        return results

    except Exception as e:
        print(f"[serper] exception: {e}")
        return []


# ─────────────────────────────────────────
# Public API
# ─────────────────────────────────────────
def search_company(company_name: str) -> dict:
    result = {
        "company_name": company_name,
        "linkedin_url": None,
        "website":      None,
        "industry":     None,
        "description":  None,
    }

    # Use unquoted query — free Serper rejects double-quoted patterns
    items = _search(f'site:linkedin.com/company {company_name}', 5)

    for item in items:
        url = item.get("href", "")
        if "linkedin.com/company/" in url:
            result["linkedin_url"] = _clean_url(url)
            result["description"]  = item.get("body", "")[:500]
            title = item.get("title", "")
            for sep in [" | ", " - ", " – "]:
                if sep in title:
                    result["company_name"] = title.split(sep)[0].strip()
                    break
            break

    time.sleep(DELAY)
    items2 = _search(f'{company_name} official website -linkedin -wikipedia', 5)

    for item in items2:
        url = item.get("href", "")
        if not url:
            continue
        if any(x in url for x in ["linkedin", "wikipedia", "facebook", "twitter", "youtube", "glassdoor"]):
            continue
        domain = urlparse(url).netloc.replace("www.", "")
        if not domain:
            continue
        # For short names (≤4 chars like TCS, HCL), accept first non-social domain
        company_first_word = company_name.lower().split()[0]
        if len(company_first_word) <= 4 or company_first_word in domain.lower():
            result["website"] = domain
            break

    return result


def search_people(company_name: str, role: str) -> list:
    people    = []
    seen_urls = set()
    company_lower = company_name.lower()

    # Use company in quotes for tighter matching
    queries = [
        f'"{company_name}" "{role}" linkedin',
        f'{company_name} {role} linkedin profile',
    ]

    for query in queries:
        time.sleep(DELAY)
        items          = _search(query, 20)
        linkedin_items = [i for i in items if "linkedin.com/in/" in i.get("href", "")]
        print(f"[people] '{query[:70]}' -> {len(linkedin_items)} LinkedIn profiles")

        for item in linkedin_items:
            url       = item.get("href", "")
            clean_url = _clean_url(url)
            if clean_url in seen_urls:
                continue
            seen_urls.add(clean_url)

            title = item.get("title", "")
            body  = item.get("body",  "")

            # Skip results that don't mention the company at all
            # Skip this filter for short names ≤4 chars (e.g. TCS, HCL) — snippets use full name
            combined = (title + " " + body).lower()
            if len(company_lower) > 4:
                if company_lower not in combined and company_lower.split()[0] not in combined:
                    print(f"[people] skip (no company mention): {title[:60]}")
                    continue

            name, job_title = _parse_title(title, company_name)
            if not name:
                name = _name_from_url(clean_url)
            if not name:
                continue

            # Reject if parsed "name" looks like a job title or company description
            if _looks_like_company_text(name):
                print(f"[people] skip (bad name): {name[:50]}")
                continue

            people.append({
                "name":         name,
                "title":        job_title,
                "linkedin_url": clean_url,
                "snippet":      body[:250],
                "source":       "serper",
                "email":        None,
                "email_source": None,
                "phone":        None,
                "location":     _extract_location(body),
            })

    return people


# ─────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────
def _clean_url(url: str) -> str:
    return url.split("?")[0].rstrip("/")


def _name_from_url(url: str) -> str:
    try:
        slug = url.split("/in/")[-1].split("/")[0].split("?")[0]
        slug = re.sub(r"-\d+$", "", slug)
        slug = re.sub(r"[^a-zA-Z\-]", "", slug)
        name = slug.replace("-", " ").strip().title()
        return name if len(name) > 3 else ""
    except Exception:
        return ""


def _parse_title(title: str, company_name: str) -> tuple:
    # Remove "| LinkedIn" or "- LinkedIn" suffix
    title = re.sub(r"\s*[\|\-]\s*LinkedIn.*$", "", title, flags=re.IGNORECASE).strip()

    # LinkedIn Google titles come in two formats:
    # 1. "Name - Job Title - Company | LinkedIn"   → split on " - "
    # 2. "Name | Job Title at Company | LinkedIn"  → split on " | "

    if " - " in title:
        parts     = title.split(" - ")
        name      = parts[0].strip()
        job_title = parts[1].strip() if len(parts) > 1 else ""
        # Remove "at CompanyName" from job title
        job_title = re.sub(
            rf"\bat\b\s+{re.escape(company_name)}.*", "",
            job_title, flags=re.IGNORECASE,
        ).strip()
        return name, job_title

    if " | " in title:
        parts     = title.split(" | ")
        name      = parts[0].strip()
        job_title = parts[1].strip() if len(parts) > 1 else ""
        job_title = re.sub(
            rf"\bat\b\s+{re.escape(company_name)}.*", "",
            job_title, flags=re.IGNORECASE,
        ).strip()
        # If second segment looks like a company name (contains Ltd/Inc/Company + company keyword), clear it
        if _is_company_name(job_title, company_name):
            job_title = ""
        return name, job_title

    return title.strip(), ""


def _is_company_name(text: str, company_name: str) -> bool:
    """Return True if text is a company name, not a job title."""
    t = text.lower()
    company_keywords = company_name.lower().split()
    # Check if company's first keyword appears in the text
    has_company_keyword = any(kw in t for kw in company_keywords if len(kw) > 3)
    # Check if text ends with a company suffix
    company_suffixes = ("ltd", "limited", "inc", "corp", "company", "pvt", "technologies", "solutions")
    has_suffix = any(t.endswith(s) or f" {s} " in t or f" {s}." in t for s in company_suffixes)
    return has_company_keyword and has_suffix


def _looks_like_company_text(name: str) -> bool:
    """Return True if the 'name' is clearly a job description or company name, not a person."""
    name_lower = name.lower()
    # Too long to be a person's name
    if len(name.split()) > 5:
        return True
    # Contains job/company indicator words
    bad_words = {
        "quality", "assurance", "control", "engineer", "manager", "director",
        "analyst", "developer", "officer", "president", "head", "lead",
        "pvt", "ltd", "inc", "corp", "company", "technologies", "solutions",
        "services", "systems", "group", "limited",
    }
    words = set(name_lower.split())
    if len(words & bad_words) >= 2:
        return True
    return False


def _extract_location(text: str) -> str:
    for pat in [
        r"\b(Bangalore|Mumbai|Delhi|Chennai|Hyderabad|Pune|Kolkata|Noida|Gurgaon|Hosur)\b",
        r"\b([A-Z][a-z]+,\s*India)\b",
        r"\b([A-Z][a-z]+,\s*Tamil Nadu)\b",
    ]:
        m = re.search(pat, text)
        if m:
            return m.group(1)
    return ""
# Updated Mon Jul  6 20:28:56 IST 2026
