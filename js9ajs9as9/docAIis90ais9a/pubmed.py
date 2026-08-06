"""PubMed retrieval — hardened descendant of ClearVoice's retrieval.py.

Public-release upgrades:
  * NCBI API key support (rate limit 3 -> 10 req/s).
  * Aggressive caching (Redis or in-memory) of esearch/efetch AND the final
    reranked result — popular claims hit PubMed once, then serve instantly.
  * Process-wide rate limiter so the shared Space IP never trips NCBI's 429.
  * Europe PMC fallback (no key, covers all of PubMed) when NCBI is empty/down.
Plus the earlier hardening: graceful reranker degrade + study-type metadata.
"""
import datetime
import re
import threading

import numpy as np
import requests
from Bio import Entrez

import cache
import config
from ratelimit import RateLimiter

Entrez.email = config.NCBI_EMAIL
if config.NCBI_API_KEY:
    Entrez.api_key = config.NCBI_API_KEY

_ncbi_limiter = RateLimiter(config.NCBI_RATE)
_epmc_limiter = RateLimiter(config.EUROPEPMC_RATE)

# ---- Lazy singleton reranker -------------------------------------------------
_model = None
_model_lock = threading.Lock()
_model_failed = False


def _get_model():
    """Load PubMedBERT once. Returns None if unavailable (graceful degrade)."""
    global _model, _model_failed
    if _model is not None or _model_failed or not config.ENABLE_RERANK:
        return _model
    with _model_lock:
        if _model is None and not _model_failed:
            try:
                from sentence_transformers import SentenceTransformer
                _model = SentenceTransformer(config.EMBED_MODEL)
            except Exception as e:  # pragma: no cover
                print(f"[pubmed] reranker unavailable, using native order: {e}")
                _model_failed = True
    return _model


def _cosine(a, b):
    a, b = np.array(a), np.array(b)
    denom = (np.linalg.norm(a) * np.linalg.norm(b)) or 1.0
    return float(np.dot(a, b) / denom)


# ---- Evidence-strength heuristic (study type from title/abstract) ------------
_STUDY_TIERS = [
    (re.compile(r"meta-?analysis|systematic review", re.I), "Meta-analysis / Systematic review", 5),
    (re.compile(r"randomi[sz]ed controlled trial|\brct\b|double-blind", re.I), "Randomized controlled trial", 4),
    (re.compile(r"cohort study|prospective study|case-control", re.I), "Cohort / Case-control", 3),
    (re.compile(r"cross-sectional|observational", re.I), "Observational", 2),
    (re.compile(r"case report|case series", re.I), "Case report", 1),
]


def _study_type(title, abstract):
    text = f"{title} {abstract}"
    for rx, label, tier in _STUDY_TIERS:
        if rx.search(text):
            return label, tier
    return "Other / Unspecified", 0


# ---- NCBI Entrez calls (rate-limited + cached) -------------------------------
def _esearch(query, retmax):
    cache_key = f"{retmax}|{query}"
    cached = cache.get("esearch", cache_key)
    if cached is not None:
        return cached
    try:
        _ncbi_limiter.wait()
        h = Entrez.esearch(db="pubmed", term=query, retmax=retmax, sort="relevance")
        rec = Entrez.read(h)
        h.close()
        ids = rec.get("IdList", [])
        cache.set("esearch", cache_key, ids)
        return ids
    except Exception as e:
        print(f"[pubmed] esearch error: {e}")
        return []


def _efetch(pmids):
    if not pmids:
        return []
    cache_key = ",".join(pmids)
    cached = cache.get("efetch", cache_key)
    if cached is not None:
        return cached
    try:
        _ncbi_limiter.wait()
        h = Entrez.efetch(db="pubmed", id=cache_key, rettype="xml", retmode="xml")
        records = Entrez.read(h)
        h.close()
    except Exception as e:
        print(f"[pubmed] efetch error: {e}")
        return []

    papers = []
    for article in records.get("PubmedArticle", []):
        try:
            medline = article["MedlineCitation"]
            art = medline["Article"]
            pmid = str(medline["PMID"])
            title = str(art.get("ArticleTitle", "")) or "(no title)"
            abstract_parts = art.get("Abstract", {}).get("AbstractText", [""])
            abstract = " ".join(str(a) for a in abstract_parts).strip()
            journal = str(art.get("Journal", {}).get("Title", ""))
            try:
                year = int(art["Journal"]["JournalIssue"]["PubDate"].get("Year", 0) or 0)
            except Exception:
                year = 0
            authors = []
            for a in art.get("AuthorList", []):
                name = f"{a.get('LastName', '')} {a.get('ForeName', '')}".strip()
                if name:
                    authors.append(name)
            if abstract and len(abstract) > 80:
                stype, tier = _study_type(title, abstract)
                papers.append({
                    "pmid": pmid,
                    "title": title,
                    "abstract": abstract,
                    "journal": journal,
                    "year": year,
                    "authors": authors[:6],
                    "study_type": stype,
                    "evidence_tier": tier,
                    "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                    "source": "PubMed",
                })
        except Exception:
            continue
    cache.set("efetch", cache_key, papers)
    return papers


# ---- Europe PMC fallback (no key, rate-limited + cached) ---------------------
def _europepmc_search(query, fetch):
    cache_key = f"{fetch}|{query}"
    cached = cache.get("epmc", cache_key)
    if cached is not None:
        return cached
    try:
        _epmc_limiter.wait()
        r = requests.get(
            "https://www.ebi.ac.uk/europepmc/webservices/rest/search",
            params={"query": query, "format": "json", "pageSize": fetch,
                    "resultType": "core"},  # default sort IS relevance ('relevance' string => 0 hits)
            timeout=20,
        )
        r.raise_for_status()
        results = r.json().get("resultList", {}).get("result", [])
    except Exception as e:
        print(f"[pubmed] Europe PMC error: {e}")
        return []

    papers = []
    for it in results:
        try:
            abstract = (it.get("abstractText") or "").strip()
            if not abstract or len(abstract) <= 80:
                continue
            title = it.get("title", "(no title)")
            pmid = it.get("pmid", "")
            year = int(it.get("pubYear", 0) or 0)
            journal = ((it.get("journalInfo") or {}).get("journal") or {}).get("title", "") \
                or it.get("journalTitle", "")
            authors = [a.strip() for a in (it.get("authorString", "") or "").split(",") if a.strip()]
            if pmid:
                pid, url = pmid, f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
            else:
                pid = f"{it.get('source', 'EPMC')}:{it.get('id', '')}"
                url = f"https://europepmc.org/article/{it.get('source', 'MED')}/{it.get('id', '')}"
            stype, tier = _study_type(title, abstract)
            papers.append({
                "pmid": pid,
                "title": title,
                "abstract": abstract,
                "journal": journal,
                "year": year,
                "authors": authors[:6],
                "study_type": stype,
                "evidence_tier": tier,
                "url": url,
                "source": "Europe PMC",
            })
        except Exception:
            continue
    cache.set("epmc", cache_key, papers)
    return papers


# ---- Recency bonus (mild tie-breaker) ----------------------------------------
def _recency_bonus(year):
    """Exponential-decay bonus in [0,1]: newer papers score higher. A paper this
    year ~1.0, one half-life old ~0.5. Weighted small so evidence quality wins."""
    if not year or year < 1900:
        return 0.0
    now = datetime.datetime.utcnow().year
    age = max(0, now - int(year))
    return float(0.5 ** (age / max(config.RECENCY_HALFLIFE_YEARS, 0.1)))


# ---- Reranking ---------------------------------------------------------------
def _rerank(queries, papers, top_k):
    """Rank papers by their MAX cosine similarity to any query variant (so a
    paper relevant to *any* search angle rises), plus a mild recency bonus so
    that among comparable evidence the newer study is preferred."""
    model = _get_model()
    if model is not None:
        try:
            q_embs = [np.array(e) for e in model.encode(queries, batch_size=16).tolist()]
            abs_embs = model.encode([p["abstract"] for p in papers], batch_size=16).tolist()
            for p, e in zip(papers, abs_embs):
                p["similarity"] = round(max(_cosine(qe, e) for qe in q_embs), 3)
        except Exception as e:
            print(f"[pubmed] rerank failed, native order: {e}")
            for i, p in enumerate(papers):
                p["similarity"] = round(1.0 - i / max(len(papers), 1), 3)
    else:
        for i, p in enumerate(papers):
            p["similarity"] = round(1.0 - i / max(len(papers), 1), 3)

    for p in papers:
        p["recency"] = round(_recency_bonus(p.get("year")), 3)
        p["rank_score"] = round(p["similarity"] + config.RECENCY_WEIGHT * p["recency"], 4)
    papers.sort(key=lambda x: x["rank_score"], reverse=True)
    return papers[:top_k]


# ---- Public API --------------------------------------------------------------
def search_pubmed(query, top_k=None, fetch=None):
    """Combined multi-angle search over PubMed (NCBI + Europe PMC).

    `query` may be a single string or a list of query variants. Candidates from
    every variant (and both sources) are pooled and de-duplicated, then the
    PubMedBERT reranker keeps only the top_k most relevant — wide net in,
    sharp few out. Cached end-to-end so repeated claims skip everything.
    """
    top_k = top_k or config.PUBMED_TOPK
    fetch = fetch or config.PUBMED_FETCH

    queries = [query] if isinstance(query, str) else list(query)
    queries = [q.strip() for q in queries if q and q.strip()][:config.MAX_QUERY_VARIANTS]
    if not queries:
        return []

    final_key = f"{top_k}|{fetch}|" + " || ".join(sorted(queries))
    cached = cache.get("search", final_key)
    if cached is not None:
        return cached

    # Pool candidates across every query variant and both sources, dedup by id.
    pool = {}
    for q in queries:
        papers = _efetch(_esearch(q, fetch))
        # Supplement (not just fall back) with Europe PMC when NCBI is thin.
        if config.EUROPEPMC_ENABLE and len(papers) < top_k:
            papers += _europepmc_search(q, fetch)
        for p in papers:
            pool.setdefault(p["pmid"], p)

    if not pool:
        cache.set("search", final_key, [], ttl=3600)  # brief negative cache
        return []

    result = _rerank(queries, list(pool.values()), top_k)
    cache.set("search", final_key, result)
    return result
