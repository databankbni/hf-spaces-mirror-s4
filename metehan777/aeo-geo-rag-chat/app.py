"""
AEO/GEO RAG chat web app — Hugging Face Space (Docker) build.

Simulates the "search-the-web-before-answering" UX of ChatGPT/Claude/Gemini,
but grounded in our own 1.19M-chunk AEO/GEO knowledge base instead of live
web search:

  1. Query decomposition: an LLM call breaks the user's question into a
     handful of focused sub-searches (like search-engine query fanout).
  2. Retrieval: each sub-search is embedded (bge-small-en-v1.5) and matched
     against the chunk embeddings independently (bi-encoder, cheap + broad).
  3. Fusion: hits from all sub-searches are combined with Reciprocal Rank
     Fusion (RRF) — a chunk that ranks well across several sub-searches beats
     a chunk that only ranked #1 in a single one.
  4. Rerank: the top ~40 RRF-fused candidates are rescored by a cross-encoder
     (BAAI/bge-reranker-base) against the ORIGINAL question, since bi-encoder
     cosine similarity is a rough recall signal and cross-encoders are far
     more accurate at precision ranking. This final order decides what
     actually goes in the prompt (and its relevance rank is passed to the LLM
     so ranked-list answers trace back to real retrieval scores).
  5. Generation: gpt-oss-120b (via HF Inference API, low reasoning effort for
     speed) answers using only the retrieved passages, citing source domains.
     Every prompt is stamped with today's real date so the model doesn't
     reason from a stale training-cutoff year.

Data (embeddings.npy + chunks.parquet, ~2.7GB) is pulled from the
metehan777/aeo-geo-rag dataset on first boot and cached on the Space's disk.

/api/chat/stream streams every step live (NDJSON, one JSON object per line)
so the frontend can show a live "searching..." trace like real search-mode
LLMs do. /api/chat is the same pipeline without the live steps.
"""
import os, time, json, re
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import requests
import torch
from flask import Flask, request, jsonify, send_file, Response, stream_with_context
from sentence_transformers import SentenceTransformer, CrossEncoder
from huggingface_hub import hf_hub_download

HF_TOKEN = os.environ["HF_TOKEN"]
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")
DATA_REPO = os.environ.get("DATA_REPO", "metehan777/aeo-geo-rag")
DATA_DIR = os.environ.get("DATA_DIR", "/data" if os.path.isdir("/data") else "/tmp/rag_data")
EMBED_MODEL = "BAAI/bge-small-en-v1.5"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
PORT = int(os.environ.get("PORT", 7860))
TOP_K = 8              # how many chunks actually go into the LLM prompt (post-rerank)
CANDIDATE_POOL = 60    # how many reranked chunks we show in the debug panel
# ChatGPT/Claude/Gemini all default to temperature=1.0 + top_p=1.0 (their
# published API defaults). OpenAI's own guidance is to tune ONE of the two and
# leave the other neutral, so we keep top_p pinned at the neutral 1.0 and let
# temperature (default 1.0) be the user-facing knob. This is what actually
# makes re-asking the same question surface a slightly different synthesis,
# exactly like real search-mode assistants.
DEFAULT_TEMPERATURE = 1.0
DEFAULT_TOP_P = 1.0

# Generation models. gpt-oss-120b runs on the HF Inference router; the Gemini
# models run through OpenRouter (needs OPENROUTER_API_KEY). Decomposition and
# answer generation can each target any of these.
CHAT_MODELS = {
    "gpt-oss-120b": {
        "model": "openai/gpt-oss-120b", "provider": "hf",
        "label": "gpt-oss-120b (HF router)", "reasoning": True,
    },
    "gemini-3.5-flash": {
        "model": "google/gemini-3.5-flash", "provider": "openrouter",
        "label": "Gemini 3.5 Flash (OpenRouter)", "reasoning": False,
    },
    "gemini-3-flash": {
        "model": "google/gemini-3-flash-preview", "provider": "openrouter",
        "label": "Gemini 3 Flash (OpenRouter)", "reasoning": False,
    },
    "gemini-3.1-pro": {
        "model": "google/gemini-3.1-pro-preview", "provider": "openrouter",
        "label": "Gemini 3.1 Pro (OpenRouter)", "reasoning": False,
    },
}
DEFAULT_CHAT_MODEL = os.environ.get("CHAT_MODEL_ID",
                                    "gemini-3.5-flash" if OPENROUTER_API_KEY else "gpt-oss-120b")

# The bi-encoder recall pass scores ALL 1.19M chunks regardless of k (it's one
# big matrix-vector product); only the top-k *selection* cost changes, so
# widening SUBQ_K is essentially free. RERANK_POOL is the real cost knob since
# every candidate needs a forward pass through the cross-encoder.
SUBQ_K = 40       # how many chunks to retrieve per sub-search (bi-encoder recall stage)
# RERANK_POOL is the dominant latency knob: every candidate is a cross-encoder
# forward pass. On the free cpu-basic box (2 vCPU) Ettin-150M costs ~1.3s/pair,
# so 60 pairs = ~75s. 36 keeps a wide, domain-diverse slate (per-domain cap +
# downstream dedup preserve variety) while cutting rerank latency ~40%.
RERANK_POOL = int(os.environ.get("RERANK_POOL", "36" if DEVICE == "cpu" else "100"))
RRF_K = 60        # standard RRF damping constant (Cormack et al. / Elasticsearch default)

# Selectable rerankers, roughly ordered fast -> accurate. Loaded lazily +
# cached, so picking a new one in the UI only pays its load cost once. The
# Ettin family (ModernBERT, Apache-2.0, 2026 SOTA-per-param) is the sweet spot:
# ettin-17m already beats ms-marco-MiniLM-L12 at half the params, and ettin-150m
# is the strongest reranker under 600M on MTEB — better than every BGE variant.
# These need transformers>=5 + sentence-transformers>=5.4 (pinned in
# requirements) or their classification head loads randomly-initialised.
RERANKER_CHOICES = {
    "minilm-l6": {
        "model": "cross-encoder/ms-marco-MiniLM-L-6-v2",
        "label": "MiniLM-L6 (22M, fastest baseline)", "params": "22M",
    },
    "ettin-17m": {
        "model": "cross-encoder/ettin-reranker-17m-v1",
        "label": "Ettin-17M (beats MiniLM-L12, very fast)", "params": "17M",
    },
    "ettin-68m": {
        "model": "cross-encoder/ettin-reranker-68m-v1",
        "label": "Ettin-68M (≈Qwen3-0.6B quality)", "params": "68M",
    },
    "ettin-150m": {
        "model": "cross-encoder/ettin-reranker-150m-v1",
        "label": "Ettin-150M (strongest <600M, 2026 SOTA)", "params": "150M",
    },
    "gte-modernbert": {
        "model": "Alibaba-NLP/gte-reranker-modernbert-base",
        "label": "GTE-reranker-ModernBERT (150M, high MTEB)", "params": "150M",
    },
    "bge-base": {
        "model": "BAAI/bge-reranker-base",
        "label": "BGE-reranker-base (278M, accurate)", "params": "278M",
    },
    "bge-v2-m3": {
        "model": "BAAI/bge-reranker-v2-m3",
        "label": "BGE-reranker-v2-m3 (568M, most accurate, slow on CPU)", "params": "568M",
    },
    "ettin-400m": {
        "model": "cross-encoder/ettin-reranker-400m-v1",
        "label": "Ettin-400M (accurate, slow on CPU)", "params": "400M",
    },
}
FALLBACK_RERANKER = "minilm-l6"
DEFAULT_RERANKER = os.environ.get("RERANKER_ID", "ettin-150m" if DEVICE == "cpu" else "bge-v2-m3")
if DEFAULT_RERANKER not in RERANKER_CHOICES:
    DEFAULT_RERANKER = "ettin-150m"
RERANK_MODEL = RERANKER_CHOICES[DEFAULT_RERANKER]["model"]  # for the startup log line below

app = Flask(__name__)

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

os.makedirs(DATA_DIR, exist_ok=True)
log(f"Device: {DEVICE}")
log(f"Downloading knowledge base from {DATA_REPO} into {DATA_DIR} (first boot only, ~2.7GB)...")
EMB_PATH = hf_hub_download(repo_id=DATA_REPO, filename="embeddings.npy", repo_type="dataset",
                            local_dir=DATA_DIR, token=HF_TOKEN)
CHUNKS_PATH = hf_hub_download(repo_id=DATA_REPO, filename="chunks.parquet", repo_type="dataset",
                              local_dir=DATA_DIR, token=HF_TOKEN)

log("Loading embeddings + chunks metadata...")
EMBS = np.load(EMB_PATH, mmap_mode="r")
CHUNKS = pd.read_parquet(CHUNKS_PATH)
EMBS_ARR = np.asarray(EMBS)
log(f"Loaded {EMBS.shape[0]:,} embeddings, {len(CHUNKS):,} chunks")

log(f"Loading embed model {EMBED_MODEL} on {DEVICE}...")
EMBED = SentenceTransformer(EMBED_MODEL, device=DEVICE)
EMBED.max_seq_length = 512

_reranker_cache = {}


def get_reranker(reranker_id):
    """Lazily load + cache a CrossEncoder by its RERANKER_CHOICES key, so
    switching models in the UI only pays the load cost the first time."""
    reranker_id = reranker_id if reranker_id in RERANKER_CHOICES else DEFAULT_RERANKER
    if reranker_id not in _reranker_cache:
        model_name = RERANKER_CHOICES[reranker_id]["model"]
        log(f"Loading reranker {model_name} on {DEVICE} (first use of '{reranker_id}')...")
        t0 = time.time()
        try:
            # gte-modernbert historically ships a custom head; trust_remote_code
            # keeps it loadable across transformers versions. Harmless otherwise.
            trust = model_name.startswith("Alibaba-NLP/")
            _reranker_cache[reranker_id] = CrossEncoder(
                model_name, max_length=512, device=DEVICE, trust_remote_code=trust)
            log(f"Loaded {model_name} in {time.time() - t0:.1f}s")
        except Exception as e:
            # Never let a single bad checkpoint take down the request/boot — fall
            # back to the always-loadable MiniLM and reuse its cached instance.
            log(f"Failed to load reranker '{reranker_id}' ({model_name}): {e}. "
                f"Falling back to '{FALLBACK_RERANKER}'.")
            fb_name = RERANKER_CHOICES[FALLBACK_RERANKER]["model"]
            if FALLBACK_RERANKER not in _reranker_cache:
                _reranker_cache[FALLBACK_RERANKER] = CrossEncoder(fb_name, max_length=512, device=DEVICE)
            return FALLBACK_RERANKER, _reranker_cache[FALLBACK_RERANKER]
    return reranker_id, _reranker_cache[reranker_id]


log(f"Pre-loading default reranker {RERANK_MODEL} on {DEVICE}...")
try:
    get_reranker(DEFAULT_RERANKER)
except Exception as e:
    log(f"Default reranker preload failed: {e} (will load on first request)")
log("Ready.")


def today_str():
    """Real wall-clock date, injected into prompts so the model doesn't
    silently assume an outdated year (gpt-oss/Gemma training cutoffs lag
    behind, and our corpus itself is crawled through 2026)."""
    return datetime.now(timezone.utc).strftime("%B %d, %Y")


def llm_chat(chat_model_id, messages, max_tokens=900, temperature=0.3, top_p=None,
             timeout=90, reasoning_effort=None, retries=3):
    """Provider-agnostic chat call with retry/backoff.

    Routes to the HF Inference router (gpt-oss-120b) or OpenRouter (Gemini)
    depending on the selected model. Retries on 429/5xx with exponential
    backoff — this matters because a transient 429 on the *decomposition* call
    was silently collapsing the whole search to a single query (no fan-out),
    which is exactly what made a 1.19M-chunk corpus feel narrow."""
    spec = CHAT_MODELS.get(chat_model_id, CHAT_MODELS[DEFAULT_CHAT_MODEL])
    payload = {"model": spec["model"], "messages": messages,
               "max_tokens": max_tokens, "temperature": temperature}
    if top_p is not None:
        payload["top_p"] = top_p
    if spec["provider"] == "openrouter":
        if not OPENROUTER_API_KEY:
            raise RuntimeError("OPENROUTER_API_KEY not set on this Space")
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"}
    else:
        if reasoning_effort:
            payload["reasoning_effort"] = reasoning_effort  # gpt-oss reasoning models: low/medium/high
        url = "https://router.huggingface.co/v1/chat/completions"
        headers = {"Authorization": f"Bearer {HF_TOKEN}", "Content-Type": "application/json"}

    last_err = None
    for attempt in range(retries):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code == 200:
                msg = resp.json()["choices"][0]["message"]
                content = (msg.get("content") or "").strip()
                if not content and msg.get("reasoning"):
                    content = msg["reasoning"].strip()
                return content
            if resp.status_code in (429, 500, 502, 503, 504):
                last_err = f"HTTP {resp.status_code}: {resp.text[:200]}"
                time.sleep(1.5 * (2 ** attempt))  # 1.5s, 3s, 6s backoff
                continue
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:500]}")
        except requests.RequestException as e:
            last_err = str(e)
            time.sleep(1.5 * (2 ** attempt))
    raise RuntimeError(f"LLM call failed after {retries} retries: {last_err}")


def decompose_query(query, chat_model_id=None):
    """Break the user's question into a few focused sub-searches, the way
    ChatGPT/Claude/Gemini fan a search query out before browsing."""
    chat_model_id = chat_model_id or DEFAULT_CHAT_MODEL
    prompt = (
        "You are the query-planning module inside an AI assistant that searches a knowledge base "
        "before answering, the same way ChatGPT, Claude, or Gemini plan web searches. "
        f"Today's real date is {today_str()} — use that as the current date, not any older date you "
        "might otherwise assume. Break the user's question into 4 to 6 short, distinct search queries "
        "that together cover the different angles needed to fully answer it (specific product/brand "
        "names, comparisons, definitions, use-cases, alternatives, pricing). If a query benefits from a year "
        "qualifier (e.g. \"best tools 2026\"), use the CURRENT year, never an older one. Keep each "
        "search query under 8 words.\n\n"
        f'User question: "{query}"\n\n'
        'Respond with ONLY a JSON array of strings, no other text. '
        'Example: ["query one", "query two", "query three"]'
    )
    subqueries = []
    try:
        content = llm_chat(chat_model_id, [{"role": "user", "content": prompt}],
                           max_tokens=400, temperature=0.4, timeout=30, reasoning_effort="low")
        match = re.search(r"\[.*\]", content, re.S)
        if match:
            arr = json.loads(match.group(0))
            subqueries = [str(s).strip() for s in arr if str(s).strip()][:6]
    except Exception as e:
        log(f"decompose_query failed, falling back to raw query: {e}")

    if not subqueries:
        subqueries = [query]
    if query.lower() not in [s.lower() for s in subqueries]:
        subqueries = [query] + subqueries

    seen, deduped = set(), []
    for s in subqueries:
        k = s.lower()
        if k not in seen:
            seen.add(k)
            deduped.append(s)
    return deduped[:7]


def embed_text(text):
    return EMBED.encode([text], normalize_embeddings=True)[0].astype(np.float32)


def search_subquery(q_emb, k=SUBQ_K):
    """Returns [(chunk_idx, score), ...] best-first for one sub-search."""
    scores = EMBS_ARR @ q_emb
    top_idx = np.argsort(scores)[-k:][::-1]
    return [(int(i), float(scores[i])) for i in top_idx]


def merge_hit(merged, idx, score, subquery, rank, rrf_k=RRF_K):
    """Accumulate a bi-encoder hit into the fused pool. `score` is the raw
    cosine similarity (kept for display); ranking for the recall stage is
    driven by Reciprocal Rank Fusion: a chunk gets 1/(rrf_k + rank) added for
    every sub-search list it appears in, so hits confirmed by multiple
    sub-searches outrank a single lucky top-1 hit."""
    entry = merged.get(idx)
    rrf_contribution = 1.0 / (rrf_k + rank)
    if entry is None:
        merged[idx] = {
            "raw_score": score,
            "rrf_score": rrf_contribution,
            "hits": [{"subquery": subquery, "score": round(score, 4), "rank": rank}],
        }
    else:
        entry["raw_score"] = max(entry["raw_score"], score)
        entry["rrf_score"] += rrf_contribution
        entry["hits"].append({"subquery": subquery, "score": round(score, 4), "rank": rank})


def select_rerank_pool(merged, pool_size=RERANK_POOL, per_domain_cap=4):
    """RRF-fused candidates handed to the cross-encoder for precise reranking.

    Sorted best-first by RRF, but with a soft per-domain cap so a single
    domain's near-duplicate listicle chunks can't swallow the whole rerank
    pool. Without this, the reranker only ever *sees* a few domains and domain
    dedup downstream has nothing diverse to pick from — the corpus has 17k+
    domains on these topics, so we make sure the cross-encoder judges a wide
    slate. Any leftover slots are backfilled from the capped overflow so we
    never shrink the pool below pool_size when enough candidates exist."""
    ordered = sorted(merged.keys(), key=lambda i: -merged[i]["rrf_score"])
    primary, overflow, seen = [], [], {}
    for idx in ordered:
        dom = CHUNKS.iloc[idx]["domain"]
        if seen.get(dom, 0) < per_domain_cap:
            seen[dom] = seen.get(dom, 0) + 1
            primary.append(idx)
        else:
            overflow.append(idx)
    pool = primary[:pool_size]
    if len(pool) < pool_size:
        pool += overflow[: pool_size - len(pool)]
    return pool


def rerank(query, pool_idx, reranker_id=DEFAULT_RERANKER):
    """Cross-encoder rerank: scores (query, passage) pairs jointly, which is
    much more accurate than bi-encoder cosine similarity for final ranking.
    Returns (reranker_id_used, [(chunk_idx, rerank_score), ...] best first)."""
    if not pool_idx:
        return reranker_id, []
    reranker_id, model = get_reranker(reranker_id)
    pairs = [[query, str(CHUNKS.iloc[i]["text"])] for i in pool_idx]
    scores = model.predict(pairs, show_progress_bar=False)
    order = sorted(zip(pool_idx, scores), key=lambda t: -float(t[1]))
    return reranker_id, [(int(idx), float(s)) for idx, s in order]


def finalize_candidates(merged, ranked, pool_size, top_k, subqueries, dedup_domains=True):
    """Build the final candidate list from the reranked order. The first
    `top_k` (by cross-encoder score) are what actually go in the LLM prompt.

    With dedup_domains=True (the ChatGPT/Claude-like behaviour we want): the
    top_k slots that actually go in the prompt are filled one domain at a time
    — once a domain has a passage in the prompt, its lower-ranked passages can
    still appear in the debug pool but can't take another prompt slot. This is
    the single biggest reason our 1.19M-chunk corpus was collapsing to ~4
    domains per answer (e.g. thepromptinsider.com taking 3 of 8 slots): the
    same domain's nearly-identical listicle chunks dominated reranking, even
    though hundreds of other domains cover the same topic. Diversifying by
    domain gives the LLM genuinely independent viewpoints to synthesize from,
    the way a real web search would surface distinct sources."""
    ranked = ranked[:pool_size]
    if not ranked:
        return [], [], "", []

    rerank_scores = [s for _, s in ranked]
    max_s, min_s = max(rerank_scores), min(rerank_scores)
    score_range = max(max_s - min_s, 1e-6)

    candidates, context_parts = [], []
    prompt_domains_seen = set()
    used_rank = 0
    for display_rank, (idx, rerank_score) in enumerate(ranked):
        row = CHUNKS.iloc[idx]
        text = str(row["text"])
        m = merged[idx]
        matched = sorted({h["subquery"] for h in m["hits"]})
        domain = row["domain"]

        if dedup_domains:
            # Reserve prompt slots for distinct domains. A domain already in
            # the prompt can't take a second slot; it stays in the displayed
            # pool so the user can see it was available.
            used = used_rank < top_k and domain not in prompt_domains_seen
            if used:
                prompt_domains_seen.add(domain)
                used_rank += 1
        else:
            used = display_rank < top_k

        candidates.append({
            "rank": display_rank + 1,
            "score": round(rerank_score, 4),
            "embed_score": round(m["raw_score"], 4),
            "rrf_score": round(m["rrf_score"], 4),
            "score_pct": round(100 * (rerank_score - min_s) / score_range, 1),
            "used": used,
            "domain": domain,
            "url": row["url"],
            "term": row["term"],
            "chunk_id": row["chunk_id"],
            "chunk_index": int(row["chunk_index"]),
            "total_chunks_in_doc": int(row["total_chunks_in_doc"]),
            "text": text[:2500],
            "text_truncated": len(text) > 2500,
            "matched_subqueries": matched,
        })
        if used:
            context_parts.append(
                f"[Passage relevance rank {used_rank}/{top_k} (1=most relevant, deduplicated by domain) | Source: {domain} | "
                f"matched search: \"{matched[0]}\"]\n{text[:1000]}"
            )

    context = "\n\n---\n\n".join(context_parts)
    retrieved = [c for c in candidates if c["used"]]
    domains = sorted({c["domain"] for c in retrieved})
    return candidates, retrieved, context, domains


def build_answer_prompt(query, context):
    return f"""You are an AI research assistant that just ran several targeted searches over a knowledge base of crawled AEO/GEO (Answer Engine Optimization / Generative Engine Optimization) web pages, the same way ChatGPT or Claude search the web before answering. Today's real date is {today_str()} — treat that as "now". The passages below may themselves reference other dates (2023-2026); weigh the most recent, most specific information most heavily and don't assume the current date is earlier than it actually is.

Below are the passages you found, each tagged with its retrieval relevance rank (1 = most relevant, based on embedding search + cross-encoder reranking) and the search that surfaced it. Treat that rank as one useful signal, not a rigid template: if you build a ranked list or table (e.g. "best X tools"), you have real latitude to weigh it against what the passages actually claim (explicit "best overall" statements, pricing, breadth of evidence, how many different searches surfaced it) and use your own judgment on the final order, the same way a human analyst would after reading the same search results. Briefly note your reasoning for the top pick so a reader can see why, especially if it doesn't match the passage relevance rank.

Write a clear, well-structured answer to the user's question using ONLY these passages. Cite the source domain in parentheses right after each claim, e.g. (peec.ai). Use markdown (headers/bullets) where it helps readability. If the passages conflict or coverage is thin on some angle, say so plainly instead of guessing.

Retrieved passages:
{context}

Original question: {query}

Answer:"""


@app.route("/")
def index():
    return send_file(os.path.join(os.path.dirname(__file__), "rag_chat.html"))


@app.route("/api/rerankers")
def rerankers():
    return jsonify({
        "default": DEFAULT_RERANKER,
        "choices": [
            {"id": k, "label": v["label"], "model": v["model"], "params": v["params"],
             "loaded": k in _reranker_cache}
            for k, v in RERANKER_CHOICES.items()
        ],
    })


@app.route("/api/models")
def models():
    return jsonify({
        "default": DEFAULT_CHAT_MODEL,
        "choices": [
            {"id": k, "label": v["label"], "model": v["model"], "provider": v["provider"],
             "available": v["provider"] != "openrouter" or bool(OPENROUTER_API_KEY)}
            for k, v in CHAT_MODELS.items()
        ],
    })


@app.route("/api/inspect")
def inspect():
    """Corpus introspection for the same knowledge base the retrieval is
    over. Lets the UI/admin answer 'how many chunks actually mention X,
    and from which domains?' without re-downloading the 1.1GB parquet.
    Used to sanity-check that we're surfacing a representative slice of a
    1.19M-chunk corpus, not the same handful of domains every time."""
    import re as _re
    q = (request.args.get("q") or "").strip().lower()
    terms = [t for t in _re.split(r"[,\s]+", q) if t] if q else []
    limit = min(int(request.args.get("limit") or 50), 200)
    if not terms:
        return jsonify({"error": "provide q= search terms"}), 400

    pattern = _re.compile("|".join(_re.escape(t) for t in terms), _re.IGNORECASE)
    mask = CHUNKS["text"].str.contains(pattern, regex=True, na=False)
    matched = CHUNKS[mask]
    domain_counts = matched["domain"].value_counts().head(limit)
    return jsonify({
        "terms": terms,
        "matched_chunks": int(len(matched)),
        "total_chunks": int(len(CHUNKS)),
        "matched_domains": int(matched["domain"].nunique()),
        "top_domains": [{"domain": d, "chunks": int(c)} for d, c in domain_counts.items()],
        "sample_urls": sorted(matched["url"].drop_duplicates().head(limit).tolist()),
    })


@app.route("/api/chat", methods=["POST"])
def chat():
    body = request.get_json(force=True)
    query = (body.get("query") or "").strip()
    top_k = int(body.get("top_k") or TOP_K)
    pool_size = int(body.get("pool_size") or CANDIDATE_POOL)
    temperature = float(body.get("temperature") if body.get("temperature") is not None else DEFAULT_TEMPERATURE)
    reranker_id = body.get("reranker") or DEFAULT_RERANKER
    chat_model_id = body.get("model") if body.get("model") in CHAT_MODELS else DEFAULT_CHAT_MODEL
    if not query:
        return jsonify({"error": "empty query"}), 400

    t_start = time.time()
    t0 = time.time()
    subqueries = decompose_query(query, chat_model_id)
    t_decompose = time.time() - t0

    t0 = time.time()
    merged = {}
    for sq in subqueries:
        q_emb = embed_text(sq)
        for rank, (idx, score) in enumerate(search_subquery(q_emb), start=1):
            merge_hit(merged, idx, score, sq, rank)
    t_retrieve = time.time() - t0

    t0 = time.time()
    rerank_pool_idx = select_rerank_pool(merged)
    reranker_id, ranked = rerank(query, rerank_pool_idx, reranker_id)
    t_rerank = time.time() - t0

    candidates, retrieved, context, domains = finalize_candidates(merged, ranked, pool_size, top_k, subqueries)
    prompt = build_answer_prompt(query, context)

    t1 = time.time()
    error, answer = None, ""
    try:
        answer = llm_chat(chat_model_id, [{"role": "user", "content": prompt}], max_tokens=1600,
                          temperature=temperature, top_p=DEFAULT_TOP_P, reasoning_effort="low")
    except Exception as e:
        error = str(e)
    t_generate = time.time() - t1

    log(f"query={query!r} model={chat_model_id} subq={len(subqueries)} decompose={t_decompose:.2f}s "
        f"retrieve={t_retrieve:.2f}s rerank={t_rerank:.2f}s generate={t_generate:.2f}s "
        f"top_score={candidates[0]['score'] if candidates else None}")

    return jsonify({
        "query": query, "answer": answer, "error": error,
        "retrieved": retrieved, "candidates": candidates, "subqueries": subqueries,
        "domains": domains, "top_k": top_k, "pool_size": pool_size,
        "prompt": prompt, "model": chat_model_id, "model_label": CHAT_MODELS[chat_model_id]["label"],
        "temperature": temperature,
        "reranker": reranker_id, "reranker_label": RERANKER_CHOICES[reranker_id]["label"],
        "timing": {
            "decompose_s": round(t_decompose, 2), "retrieve_s": round(t_retrieve, 2),
            "rerank_s": round(t_rerank, 2),
            "generate_s": round(t_generate, 2), "total_s": round(time.time() - t_start, 2),
        },
    })


@app.route("/api/chat/stream", methods=["POST"])
def chat_stream():
    body = request.get_json(force=True)
    query = (body.get("query") or "").strip()
    top_k = int(body.get("top_k") or TOP_K)
    pool_size = int(body.get("pool_size") or CANDIDATE_POOL)
    temperature = float(body.get("temperature") if body.get("temperature") is not None else DEFAULT_TEMPERATURE)
    reranker_id = body.get("reranker") or DEFAULT_RERANKER
    if reranker_id not in RERANKER_CHOICES:
        reranker_id = DEFAULT_RERANKER
    chat_model_id = body.get("model") if body.get("model") in CHAT_MODELS else DEFAULT_CHAT_MODEL
    if not query:
        return jsonify({"error": "empty query"}), 400

    def line(obj):
        return json.dumps(obj, ensure_ascii=False) + "\n"

    def gen():
        t_start = time.time()
        yield line({"type": "status", "stage": "decompose",
                    "msg": f"Planning searches with {CHAT_MODELS[chat_model_id]['label']}..."})

        t0 = time.time()
        subqueries = decompose_query(query, chat_model_id)
        t_decompose = time.time() - t0
        yield line({"type": "decomposition", "subqueries": subqueries, "elapsed_s": round(t_decompose, 2)})

        t0 = time.time()
        merged = {}
        for si, sq in enumerate(subqueries):
            yield line({"type": "searching", "subquery": sq, "index": si, "total": len(subqueries)})
            q_emb = embed_text(sq)
            hits = search_subquery(q_emb)
            preview = []
            for rank, (idx, score) in enumerate(hits, start=1):
                merge_hit(merged, idx, score, sq, rank)
                if rank <= 4:
                    row = CHUNKS.iloc[idx]
                    preview.append({"rank": rank, "score": round(score, 4), "domain": row["domain"]})
            yield line({"type": "search_result", "subquery": sq, "index": si, "count": len(hits), "chunks": preview})
        t_retrieve = time.time() - t0

        rerank_pool_idx = select_rerank_pool(merged)
        reranker_label = RERANKER_CHOICES[reranker_id]["label"]
        loading_note = "" if reranker_id in _reranker_cache else " (loading model, first use)"
        yield line({
            "type": "status", "stage": "reranking",
            "msg": f"Reranking {len(rerank_pool_idx)} fused candidates with {reranker_label}{loading_note}...",
        })
        t0 = time.time()
        used_reranker_id, ranked = rerank(query, rerank_pool_idx, reranker_id)
        t_rerank = time.time() - t0

        candidates, retrieved, context, domains = finalize_candidates(merged, ranked, pool_size, top_k, subqueries)
        yield line({
            "type": "status", "stage": "reading",
            "msg": f"Reading {len(retrieved)} passages across {len(domains)} domains...",
            "domains": domains,
        })

        prompt = build_answer_prompt(query, context)
        yield line({"type": "status", "stage": "generating", "msg": "Synthesizing answer..."})

        t1 = time.time()
        error, answer = None, ""
        try:
            answer = llm_chat(chat_model_id, [{"role": "user", "content": prompt}], max_tokens=1600,
                              temperature=temperature, top_p=DEFAULT_TOP_P, reasoning_effort="low")
        except Exception as e:
            error = str(e)
        t_generate = time.time() - t1

        log(f"query={query!r} model={chat_model_id} subq={len(subqueries)} decompose={t_decompose:.2f}s "
            f"retrieve={t_retrieve:.2f}s rerank={t_rerank:.2f}s generate={t_generate:.2f}s "
            f"top_score={candidates[0]['score'] if candidates else None}")

        yield line({
            "type": "final",
            "query": query, "answer": answer, "error": error,
            "retrieved": retrieved, "candidates": candidates, "subqueries": subqueries,
            "domains": domains, "top_k": top_k, "pool_size": pool_size,
            "prompt": prompt, "model": chat_model_id, "model_label": CHAT_MODELS[chat_model_id]["label"],
            "temperature": temperature,
            "reranker": used_reranker_id, "reranker_label": RERANKER_CHOICES[used_reranker_id]["label"],
            "timing": {
                "decompose_s": round(t_decompose, 2), "retrieve_s": round(t_retrieve, 2),
                "rerank_s": round(t_rerank, 2),
                "generate_s": round(t_generate, 2), "total_s": round(time.time() - t_start, 2),
            },
        })

    return Response(
        stream_with_context(gen()),
        mimetype="application/x-ndjson",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT, debug=False, threaded=True)
