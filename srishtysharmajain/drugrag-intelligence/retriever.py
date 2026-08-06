"""
FILE 3 - Retriever module (SOTA-upgraded: CRAG + Cross-Encoder re-ranking).
Exports: retrieve(question, k=4) -> list of chunk dicts
         Each dict: {chunk_id, drug, section, text, score, rerank_score}

Pipeline:
  1. FAISS ANN search → k * RERANK_FACTOR candidates (over-retrieve)
  2. CRAG confidence gate → drop chunks with cosine-sim < CONF_THRESHOLD
  3. Cross-encoder re-ranking → precise relevance scores on survivors
  4. Return top-k by rerank score (falls back to FAISS score if no re-ranker)

Loads models + index once at first call (module-level cache).

NOTE: This is a research artifact for measuring hallucination — NOT a medical-advice product.

References
----------
- Shi et al. 2024 "CRAG: Comprehensive RAG Benchmark" (confidence gate 0.35)
- Cross-encoder re-ranking: ms-marco-MiniLM-L-6-v2 (sentence-transformers)
"""
import json
import threading
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer

# ── Optional: Cross-Encoder re-ranker (CRAG / SOTA approach) ─────────────────
try:
    from sentence_transformers import CrossEncoder
    _RERANKER_AVAILABLE = True
except ImportError:
    CrossEncoder = None          # type: ignore[assignment,misc]
    _RERANKER_AVAILABLE = False

# ── File paths & model names ──────────────────────────────────────────────────
INDEX_FILE   = "drug.index"
CHUNKS_FILE  = "drug_chunks_indexed.json"
MODEL_NAME   = "all-MiniLM-L6-v2"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

# ── CRAG / re-ranking hyper-parameters ───────────────────────────────────────
RERANK_FACTOR  = 4     # fetch k × RERANK_FACTOR candidates before filtering
CONF_THRESHOLD = 0.35  # cosine-similarity gate; chunks below this are discarded

# ── Live openFDA fallback (opt-in) ───────────────────────────────────────────
# OFF by default so rag_baseline.py / rag_verify.py / evaluate.py — and the
# n=175 paper results — are completely unaffected. app.py flips this on at
# startup for the interactive Gradio app only. See live_lookup.py.
LIVE_FALLBACK_ENABLED = False

# ── Module-level cache — loaded once, reused across calls ────────────────────
_model:         SentenceTransformer | None = None
_reranker:      "CrossEncoder | None"      = None   # noqa: F821  (type-checked above)
_index:         faiss.Index | None = None
_chunks:        list[dict] | None = None
_ready_printed: bool = False           # guard: "Ready" line prints only on first load

# Guards first-call model/index loading against races when retrieve() is
# invoked from multiple threads concurrently (e.g. app.py runs Pipeline A
# and Pipeline B in parallel). Idempotent checks below still short-circuit
# on every call after the first; the lock only serializes the cold start.
_load_lock = threading.Lock()


# ─────────────────────────────────────────────────────────────────────────────
# Internal loaders
# ─────────────────────────────────────────────────────────────────────────────

def _load() -> None:
    """Load embedding model, FAISS index, and chunks into cache (idempotent, thread-safe)."""
    global _model, _index, _chunks, _ready_printed
    if _model is not None and _index is not None and _chunks is not None:
        return  # fast path — no lock needed once warm
    with _load_lock:
        if _model is None:
            print(f"[retriever] Loading embedding model '{MODEL_NAME}'...")
            _model = SentenceTransformer(MODEL_NAME)
        if _index is None:
            print(f"[retriever] Loading FAISS index from '{INDEX_FILE}'...")
            _index = faiss.read_index(INDEX_FILE)
        if _chunks is None:
            print(f"[retriever] Loading chunks from '{CHUNKS_FILE}'...")
            with open(CHUNKS_FILE) as f:
                _chunks = json.load(f)
        if not _ready_printed:
            print(f"[retriever] Ready — {_index.ntotal} vectors, {len(_chunks)} chunks.")
            _ready_printed = True


def _load_reranker() -> None:
    """Lazy-load cross-encoder re-ranker (only if sentence_transformers provides it, thread-safe)."""
    global _reranker
    if not _RERANKER_AVAILABLE:
        return
    if _reranker is not None:
        return  # fast path
    with _load_lock:
        if _reranker is None:
            print(f"[retriever] Loading cross-encoder re-ranker '{RERANK_MODEL}'...")
            _reranker = CrossEncoder(RERANK_MODEL)
            print("[retriever] Re-ranker ready ✓")


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def retrieve(question: str, k: int = 4, drug_hint: str | None = None) -> list[dict]:
    """
    Return the top-k chunks most relevant to *question*.

    Implements a two-stage retrieval pipeline:
      Stage 1 — FAISS ANN: fetch k × RERANK_FACTOR candidates with cosine sim.
      Stage 2 — CRAG gate: discard chunks with cosine-sim < CONF_THRESHOLD.
      Stage 3 — Cross-encoder rerank: precise pointwise scoring on survivors.
      Stage 4 — Trim to top-k.

    If the cross-encoder is unavailable (import error / first import), the
    function transparently falls back to pure FAISS ordering.

    Parameters
    ----------
    question : str
        Natural-language query.
    k : int
        Number of chunks to return (default 4).
    drug_hint : str, optional
        Already-known drug name (e.g. from a UI dropdown). Only used if
        LIVE_FALLBACK_ENABLED is True and the static KB gate finds
        nothing relevant — skips drug-name regex extraction in favor of
        this explicit value. Ignored otherwise; default None preserves
        the exact original call signature for every existing caller.

    Returns
    -------
    list[dict]  — each dict contains:
        chunk_id, drug, section, text  (from the JSON sidecar)
        score        (cosine similarity from FAISS, float)
        rerank_score (cross-encoder logit if available, else == score)
    """
    _load()
    _load_reranker()

    # ── Stage 1: over-retrieve from FAISS ────────────────────────────────────
    n_candidates = k * RERANK_FACTOR
    q_vec = _model.encode([question], convert_to_numpy=True).astype(np.float32)
    faiss.normalize_L2(q_vec)
    scores, ids = _index.search(q_vec, n_candidates)

    candidates: list[dict] = []
    for idx, score in zip(ids[0], scores[0]):
        if idx < 0:          # FAISS returns -1 for padding when index is small
            continue
        chunk = dict(_chunks[idx])   # shallow copy — don't mutate cache
        chunk["score"] = float(score)
        candidates.append(chunk)

    # ── Stage 2: CRAG confidence gate ────────────────────────────────────────
    survivors = [c for c in candidates if c["score"] >= CONF_THRESHOLD]

    # Opt-in only (see module flag) — a no-op for every existing caller
    # (rag_baseline.py, rag_verify.py, evaluate.py) since none of them
    # enable it, so nothing below can affect the published n=175 results.
    if LIVE_FALLBACK_ENABLED:
        from live_lookup import live_lookup, extract_drug_name  # local import — opt-in-only dependency

        asked_drug = (drug_hint or extract_drug_name(question) or "").strip().lower()
        survivor_drugs = {str(c.get("drug", "")).strip().lower() for c in survivors}

        # Two triggers for a live lookup, not just "the gate found nothing":
        #   1. survivors is empty (drug plainly isn't indexed) — the original
        #      condition.
        #   2. We can name a specific drug from the question, but NONE of the
        #      chunks that passed the similarity gate are actually about that
        #      drug. This happens for nonexistent/misspelled drug names —
        #      embedding similarity against an unrelated real drug's chunks
        #      can still clear CONF_THRESHOLD by coincidence (e.g. a made-up
        #      "-mycin" name scoring 0.35-0.47 against real antibiotics),
        #      which used to skip live fallback entirely and hand the LLM
        #      confident-looking context about the WRONG drug — exactly the
        #      kind of answer this app exists to catch, not produce.
        mismatched = bool(asked_drug) and asked_drug not in survivor_drugs
        if not survivors or mismatched:
            live_chunks = live_lookup(question, drug_hint=drug_hint)
            if live_chunks:
                survivors = live_chunks
            else:
                # Neither the static KB gate nor a live openFDA lookup
                # produced anything usable — whether because nothing at all
                # cleared the confidence gate (not survivors) or because
                # what did clear it was coincidentally about a different
                # drug (mismatched). Either way, falling through to the raw
                # low-confidence FAISS candidates below would hand the LLM
                # noisy, irrelevant context (near-random matches under the
                # 0.35 gate) — which is what causes hallucination instead
                # of a clean refusal (observed live: a bare drug-name
                # question for a drug absent from both the KB and openFDA
                # pulled in unrelated low-similarity chunks, and both
                # pipelines confidently answered from them anyway). Show an
                # explicit "no data" marker instead, so the pipelines'
                # existing "answer only from the provided context"
                # instruction correctly produces "not in the provided
                # information".
                label = asked_drug or "the requested drug"
                survivors = [{
                    "chunk_id": f"{label}__no_data__0",
                    "drug": label,
                    "section": "not_found",
                    "text": (f"No information is available for '{label}' in the "
                             f"knowledge base or via live FDA lookup."),
                    "score": 0.0,
                    "source": "no_data",
                }]

    # If the gate removed everything and nothing above replaced it either
    # (live fallback disabled, no drug name extracted, etc.), fall back to
    # the best-effort low-confidence candidates as before.
    if not survivors:
        survivors = candidates

    # ── Stage 3: Cross-encoder re-ranking ────────────────────────────────────
    if _reranker is not None and survivors:
        pairs = [(question, c["text"]) for c in survivors]
        try:
            re_scores = _reranker.predict(pairs).tolist()
            for chunk, rs in zip(survivors, re_scores):
                chunk["rerank_score"] = float(rs)
            survivors.sort(key=lambda c: c["rerank_score"], reverse=True)
        except Exception as rerank_err:
            # Cross-encoder failed (OOM / dtype issue on some Python versions)
            # Fall back gracefully to FAISS cosine similarity scores.
            print(f"  [retriever] cross-encoder failed ({rerank_err!r}); "
                  f"falling back to FAISS scores.")
            for chunk in survivors:
                chunk["rerank_score"] = chunk["score"]
            survivors.sort(key=lambda c: c["rerank_score"], reverse=True)
    else:
        # No re-ranker — use FAISS cosine similarity as-is
        for chunk in survivors:
            chunk["rerank_score"] = chunk["score"]
        survivors.sort(key=lambda c: c["rerank_score"], reverse=True)

    # ── Stage 4: return top-k ────────────────────────────────────────────────
    return survivors[:k]


# ── Quick smoke-test ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    test_q = "contraindications for atorvastatin"
    print(f"\nTest query: '{test_q}'\n")
    for i, r in enumerate(retrieve(test_q, k=4), 1):
        print(
            f"  [{i}] drug={r['drug']}  section={r['section']}"
            f"  faiss={r['score']:.4f}  rerank={r['rerank_score']:.4f}"
        )
        print(f"       {r['text'][:200]}\n")
    print("FILE 3 (SOTA-upgraded) complete ✓")
