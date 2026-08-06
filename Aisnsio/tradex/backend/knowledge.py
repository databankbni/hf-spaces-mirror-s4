"""
knowledge.py — compliant research Knowledge Base backed by the arXiv API.

arXiv exposes an official, documented API for programmatic access and its papers
are openly licensed — so this is legal to query and link, unlike scraping paywalled
/ ToS-restricted sites. We search the quant-finance (q-fin) categories, which
cover trading strategies, portfolio management, statistical finance and risk.

Endpoints (mounted by main.py):
    POST /api/kb/search {query, limit}  -> matching papers (title, authors, abstract, pdf link)
    GET  /api/kb/health
"""
from __future__ import annotations
import time
import threading
import urllib.request
import urllib.parse
from xml.etree import ElementTree as ET

from fastapi import APIRouter, Body, UploadFile, File
from fastapi.responses import JSONResponse

kb_router = APIRouter()

_PDF_MAX_BYTES = 25 * 1024 * 1024   # 25 MB upload cap
_PDF_MAX_CHARS = 45000              # cap text fed to the model (keeps prompt sane)

_ARXIV = "https://export.arxiv.org/api/query"
_CACHE: dict = {}          # query-key -> (ts, results)
_CACHE_TTL = 900           # 15 min
_LOCK = threading.Lock()
_LAST_CALL = [0.0]         # crude global rate-limit: arXiv asks for <=1 req / 3s
_NS = {"a": "http://www.w3.org/2005/Atom"}
# q-fin categories most relevant to trading strategies.
_QFIN = "cat:q-fin.TR OR cat:q-fin.PM OR cat:q-fin.ST OR cat:q-fin.CP OR cat:q-fin.RM OR cat:q-fin.MF"


def _fetch(url: str, timeout: int = 20) -> bytes:
    # Be polite: arXiv asks for <= 1 request / 3s. Space calls globally.
    with _LOCK:
        wait = 3.0 - (time.time() - _LAST_CALL[0])
        if wait > 0:
            time.sleep(min(wait, 3.0))
        _LAST_CALL[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": "TradeX-KB/1.0 (research aggregator)"})
    return urllib.request.urlopen(req, timeout=timeout).read()


def _search(query: str, limit: int = 12, start: int = 0) -> list:
    q = query.strip()
    key = f"{q.lower()}|{limit}|{start}"
    now = time.time()
    hit = _CACHE.get(key)
    if hit and now - hit[0] < _CACHE_TTL:
        return hit[1]

    search = f"all:{q} AND ({_QFIN})" if q else f"({_QFIN})"
    params = urllib.parse.urlencode({
        "search_query": search,
        "start": start,
        "max_results": limit,
        "sortBy": "relevance" if q else "submittedDate",
        "sortOrder": "descending",
    })
    url = f"{_ARXIV}?{params}"
    xml, last_err = None, None
    for attempt in range(2):
        try:
            xml = _fetch(url, timeout=20)
            break
        except Exception as e:
            last_err = e
            time.sleep(2)
    if xml is None:
        raise RuntimeError(
            f"arXiv is slow or rate-limiting right now — try again in a moment ({last_err})"
        )
    root = ET.fromstring(xml)
    out = []
    for e in root.findall("a:entry", _NS):
        title = (e.findtext("a:title", "", _NS) or "").strip().replace("\n", " ")
        summary = (e.findtext("a:summary", "", _NS) or "").strip().replace("\n", " ")
        published = (e.findtext("a:published", "", _NS) or "")[:10]
        authors = [a.findtext("a:name", "", _NS) for a in e.findall("a:author", _NS)]
        pdf, abs_url = "", (e.findtext("a:id", "", _NS) or "")
        for l in e.findall("a:link", _NS):
            if l.get("title") == "pdf" or l.get("type") == "application/pdf":
                pdf = l.get("href")
        cats = [c.get("term") for c in e.findall("a:category", _NS)]
        out.append({
            "title": title,
            "authors": [a for a in authors if a][:6],
            "summary": summary,
            "published": published,
            "categories": [c for c in cats if c and c.startswith("q-fin")][:3],
            "pdf": pdf,
            "url": abs_url,
        })
    _CACHE[key] = (now, out)
    return out


@kb_router.post("/api/kb/search")
def kb_search(payload: dict = Body(default={})):
    try:
        query = (payload.get("query") or "").strip()
        limit = max(1, min(int(payload.get("limit") or 30), 50))
        start = max(0, min(int(payload.get("start") or 0), 2000))
        results = _search(query, limit, start)
        return {"ok": True, "source": "arXiv q-fin", "results": results,
                "start": start, "limit": limit, "hasMore": len(results) >= limit}
    except Exception as e:
        return JSONResponse(
            {"ok": False, "error": f"arXiv search failed: {e}"}, status_code=200
        )


@kb_router.post("/api/kb/extract_pdf")
async def kb_extract_pdf(file: UploadFile = File(...)):
    """Extract text from a strategy PDF the user uploaded (e.g. one they downloaded
    from SSRN). We only READ a document the user already has — we never fetch or
    scrape it ourselves. The returned text is fed into the Builder to codify it."""
    try:
        raw = await file.read()
        if not raw:
            return JSONResponse({"ok": False, "error": "Empty file."}, status_code=200)
        if len(raw) > _PDF_MAX_BYTES:
            return JSONResponse({"ok": False, "error": "PDF too large (max 25 MB)."}, status_code=200)
        name = (file.filename or "").lower()
        if not (name.endswith(".pdf") or raw[:5] == b"%PDF-"):
            return JSONResponse({"ok": False, "error": "That doesn't look like a PDF."}, status_code=200)

        import io
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        if getattr(reader, "is_encrypted", False):
            try:
                reader.decrypt("")
            except Exception:
                return JSONResponse({"ok": False, "error": "This PDF is password-protected."}, status_code=200)

        parts, pages = [], 0
        for page in reader.pages:
            pages += 1
            try:
                t = page.extract_text() or ""
            except Exception:
                t = ""
            if t.strip():
                parts.append(t)
            if sum(len(p) for p in parts) > _PDF_MAX_CHARS:
                break
        text = "\n".join(parts).strip()[:_PDF_MAX_CHARS]
        if len(text) < 200:
            return JSONResponse(
                {"ok": False, "error": "Couldn't read enough text — this PDF may be scanned images (no text layer)."},
                status_code=200,
            )
        title = (file.filename or "strategy.pdf").rsplit(".", 1)[0][:120]
        return {"ok": True, "title": title, "pages": pages, "chars": len(text), "text": text}
    except Exception as e:
        return JSONResponse({"ok": False, "error": f"PDF extraction failed: {e}"}, status_code=200)


@kb_router.get("/api/kb/health")
def kb_health():
    return {"ok": True, "source": "arXiv q-fin"}
