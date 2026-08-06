"""
FILE 7 - Live openFDA fallback lookup for drugs missing from the static
knowledge base.

Wraps load_chunks.fetch_single_drug() (already built, previously unused)
with a lightweight drug-name extraction heuristic tuned to this app's
question phrasing, plus an in-memory cache so repeated live lookups for
the same drug don't re-hit the network on every question.

Also consults WHO_EML_TO_FDA (who_eml_loader.py) -- the same INN->FDA name
mapping used to build the WHO-EML-tagged slice of the static knowledge
base -- so a question about a drug by its WHO/India-NLEM international
name (e.g. "paracetamol", "salbutamol", "rifampicin", "glibenclamide")
still resolves against openFDA even when that INN name isn't itself a
recognized FDA generic_name/brand_name. This mirrors how the offline KB
build already handles these names; without it, the live fallback would
silently miss any WHO EML drug not already baked into the static 85.

IMPORTANT -- scope: openFDA is a US FDA database. Even with the WHO EML
alias table, it will not resolve drugs that are only registered outside
the US under a name with no FDA equivalent (e.g. India-only OTC
combination brands like "Combiflame"). A miss here means "not found on
openFDA (directly or via its WHO EML alias)," not a system error -- the
caller should treat an empty result the same way it treats a static-KB
miss (fall through to the existing "not in the provided information"
behavior).

This module is opt-in and imported only by app.py. It is NOT imported by
rag_baseline.py, rag_verify.py, or evaluate.py, so it has zero effect on
the paper's evaluation pipeline or the n=175 reported results.

NOTE: This is a research artifact for measuring hallucination -- NOT a
medical-advice product.
"""
import re
import threading

from load_chunks import fetch_single_drug
from who_eml_loader import WHO_EML_TO_FDA

# -- In-memory cache: drug name -> chunks (avoids re-hitting openFDA for
#    repeat questions about the same missing drug within one app session) --
_cache: dict[str, list[dict]] = {}
_cache_lock = threading.Lock()

# Per-drug lock, created on demand -- serializes concurrent live-fetch
# attempts for the SAME drug. app.py runs Pipeline A and Pipeline B in
# parallel threads (ThreadPoolExecutor in ask_question()); for the same
# question, both independently call retrieve() -> live_lookup() at nearly
# the same moment. Without this lock, that's a real network race: two
# separate openFDA HTTP calls for the same drug can diverge on transient
# hiccups (one succeeds, the other times out or exhausts its retries), so
# Pipeline A gets real chunks while Pipeline B falls through to the
# synthetic "no_data" marker for the exact same drug in the exact same
# question -- or vice versa. That looks like a genuine RAG-quality
# difference between the pipelines but is actually just thread-scheduling
# luck. With the lock, only the first thread to arrive for a given drug
# does the actual fetch; any other thread waiting on it re-checks the
# cache afterward and reuses that single result instead of racing its own
# network call -- so A and B always see identical context for identical
# questions.
_inflight_locks: dict[str, threading.Lock] = {}

# Trailing-phrase patterns matched against this app's question style
# ("What are the side effects of X?", "How should X be dosed...", etc).
# Ordered so the clinical-keyword-anchored pattern (most reliable) is
# tried first.
_TAIL_PATTERNS = [
    r"(?:contraindications?|side effects?|adverse (?:reactions?|effects?)|"
    r"warnings?(?: and precautions?)?|indications?|dosage|dosing|"
    r"mechanism of action|drug interactions?|interactions?)"
    r"\s+(?:for|of|with)\s+(?:the\s+)?([a-zA-Z][a-zA-Z0-9\- ]{2,40})\??$",
    r"(?:does|is|can|should)\s+([a-zA-Z][a-zA-Z0-9\- ]{2,40}?)"
    r"\s+(?:interact|cause|treat|used|help|be dosed|be taken)",
]

# Strip a trailing clause the tail pattern sometimes over-captures
# (e.g. "...ciprofloxacin be dosed in renal impairment" -> "ciprofloxacin").
_TRAILING_CLAUSE = re.compile(
    r"\s+(be dosed.*|used for.*|interact with.*|in renal.*|in .*impairment.*)$",
    re.IGNORECASE,
)


def extract_drug_name(question: str) -> str | None:
    """
    Best-effort extraction of a single drug name from a natural-language
    question, tuned to this app's phrasing (see SAMPLE_QS in app.py).

    Returns None if no confident match is found. Callers must treat None
    as "can't attempt live lookup" -- not as an error.
    """
    q = question.strip().rstrip("?").strip()
    for pat in _TAIL_PATTERNS:
        m = re.search(pat, q, re.IGNORECASE)
        if m:
            candidate = m.group(1).strip()
            candidate = _TRAILING_CLAUSE.sub("", candidate).strip()
            # Guard against grabbing a whole clause instead of a drug name --
            # real drug names here are 1-3 tokens (incl. combination names
            # like "amoxicillin clavulanate").
            words = candidate.split()
            if 0 < len(words) <= 3:
                return candidate.lower()

    # Bare-name fallback: no question framing at all -- the user just typed
    # (or the caller just passed) a drug name on its own, e.g. "Suramin" or
    # "amoxicillin clavulanate". Only trust this when the WHOLE input looks
    # like a name -- short, letters/hyphens/spaces only -- so an actual
    # unmatched sentence doesn't get misread as a drug name.
    if re.fullmatch(r"[a-zA-Z][a-zA-Z\-]{1,30}(?:\s[a-zA-Z][a-zA-Z\-]{1,30}){0,2}", q):
        return q.lower()
    return None


def live_lookup(question: str, drug_hint: str | None = None) -> list[dict]:
    """
    Attempt a live openFDA lookup for the drug named in *question*.

    Parameters
    ----------
    question  : the natural-language question (used for regex extraction
                if drug_hint is not supplied).
    drug_hint : an already-known drug name (e.g. from a UI dropdown) --
                skips the regex heuristic entirely when supplied.

    Returns
    -------
    list[dict] -- chunk dicts in the same shape as the static index
    (chunk_id, drug, section, text, source, score, rerank_score), or an
    empty list if no drug name could be extracted, or openFDA has no
    matching label (including: the drug is real but not US-registered).
    """
    drug = (drug_hint or extract_drug_name(question) or "").strip().lower()
    if not drug:
        return []

    with _cache_lock:
        cached = _cache.get(drug)
        if cached is not None:
            return [dict(c) for c in cached]  # defensive copy per call
        # Get-or-create this drug's dedicated lock while still holding the
        # shared lock, so lock creation itself can't race.
        drug_lock = _inflight_locks.setdefault(drug, threading.Lock())

    # Serialize on the per-drug lock -- see its declaration above for why.
    with drug_lock:
        with _cache_lock:
            cached = _cache.get(drug)
        if cached is not None:
            return [dict(c) for c in cached]  # another thread already fetched it

        print(f"[live_lookup] static KB miss -- attempting live openFDA fetch for '{drug}'...")
        chunks = fetch_single_drug(drug)

        # Raw name didn't resolve -- check whether it's a WHO EML / India NLEM
        # INN name with a known FDA equivalent (e.g. "paracetamol" ->
        # "acetaminophen", "salbutamol" -> "albuterol", "rifampicin" ->
        # "rifampin") and retry openFDA under that name before giving up.
        used_who_eml_alias = False
        fda_alias = WHO_EML_TO_FDA.get(drug)
        if not chunks and fda_alias and fda_alias != drug:
            print(f"[live_lookup] '{drug}' is a WHO EML/India NLEM name -- "
                  f"retrying openFDA as '{fda_alias}'...")
            chunks = fetch_single_drug(fda_alias)
            used_who_eml_alias = bool(chunks)

        if not chunks:
            print(f"[live_lookup] openFDA has no label for '{drug}' "
                  f"(non-US brand, misspelling, or genuinely unlisted -- "
                  f"including via its WHO EML alias, if any).")
            with _cache_lock:
                _cache[drug] = []          # cache the miss too -- avoid repeat network calls
            return []

        for c in chunks:
            c["score"] = 1.0                                  # live fetch is always "on-topic" by construction
            c["rerank_score"] = 1.0
            if used_who_eml_alias:
                c["drug"] = drug           # keep the INN name the user/UI asked about, not the FDA alias
                c["source"] = "WHO_EML_live"
            else:
                c["source"] = f"{c.get('source', 'fda')}_live"

        with _cache_lock:
            _cache[drug] = chunks
        print(f"[live_lookup] found {len(chunks)} chunks for '{drug}' via live openFDA fetch OK")
        return [dict(c) for c in chunks]


# -- Quick smoke-test --------------------------------------------------------
if __name__ == "__main__":
    for q in [
        "What are the side effects of combiflame?",
        "What are the contraindications for aspirin?",
        "How should rosuvastatin be dosed in renal impairment?",
        "What are the side effects of paracetamol?",   # WHO EML alias -> acetaminophen
        "What are the contraindications for salbutamol?",  # WHO EML alias -> albuterol
    ]:
        print(f"\nQuestion: {q}")
        print(f"  extracted drug: {extract_drug_name(q)}")
        result = live_lookup(q)
        print(f"  chunks found  : {len(result)}")
        if result:
            print(f"  sample        : {result[0]['section']} -- {result[0]['text'][:120]}")
