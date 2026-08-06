"""Central configuration for DokterAI, all overridable via environment."""
import os

# --- LLM (Cerebras proxy, OpenAI-compatible) ---
# The proxy Space is private, so the HF token is sent as the bearer key. The
# proxy itself ignores the api_key (it uses its own rotating Cerebras pool),
# but Hugging Face's private-Space gate requires a valid token to reach the app.
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://arabsya87sy7a8-s09as90as90as0.hf.space/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gemma-4-31b")
LLM_API_TOKEN = os.getenv("LLM_API_TOKEN", "")  # set as a Space secret
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))
LLM_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "90"))

# --- PubMed / NCBI Entrez ---
NCBI_EMAIL = os.getenv("NCBI_EMAIL", "dokterai@example.com")
NCBI_API_KEY = os.getenv("NCBI_API_KEY", "")  # set as a Space secret; raises rate limit 3->10/s
PUBMED_FETCH = int(os.getenv("PUBMED_FETCH", "40"))   # candidates pulled per query variant
PUBMED_TOPK = int(os.getenv("PUBMED_TOPK", "6"))      # papers kept after rerank
MAX_QUERY_VARIANTS = int(os.getenv("MAX_QUERY_VARIANTS", "3"))  # combined multi-angle search
# Safe outbound rate: 8/s when an API key is present (cap 10), else 2/s (cap 3).
NCBI_RATE = float(os.getenv("NCBI_RATE", "8" if NCBI_API_KEY else "2"))

# --- Europe PMC fallback (no key needed, covers all of PubMed) ---
EUROPEPMC_ENABLE = os.getenv("EUROPEPMC_ENABLE", "1") == "1"
EUROPEPMC_RATE = float(os.getenv("EUROPEPMC_RATE", "10"))

# --- Cache ---
REDIS_URL = os.getenv("REDIS_URL", "")          # optional; enables shared/persistent cache
CACHE_TTL = int(os.getenv("CACHE_TTL", "86400"))  # seconds (24h)

# --- Reranker (PubMedBERT). Falls back to PubMed native order if unavailable. ---
EMBED_MODEL = os.getenv("EMBED_MODEL", "NeuML/pubmedbert-base-embeddings")
ENABLE_RERANK = os.getenv("ENABLE_RERANK", "1") == "1"

# --- Agent ---
MAX_TOOL_ITERS = int(os.getenv("MAX_TOOL_ITERS", "5"))
MAX_HISTORY_TURNS = int(os.getenv("MAX_HISTORY_TURNS", "12"))

# --- Anti-hallucination: groundedness grader (grade_answer) ---
# Deterministic citation check is ALWAYS on. This flag toggles the extra LLM
# groundedness judge that reads the answer against the retrieved abstracts.
ENABLE_GROUNDING_GRADER = os.getenv("ENABLE_GROUNDING_GRADER", "1") == "1"
# How many corrective regenerations to attempt when grounding fails.
MAX_REGEN_ATTEMPTS = int(os.getenv("MAX_REGEN_ATTEMPTS", "1"))

# --- Auto query-rewrite when PubMed returns nothing ---
ENABLE_AUTO_REWRITE = os.getenv("ENABLE_AUTO_REWRITE", "1") == "1"

# --- Recency: mild freshness tie-breaker in reranking ---
# Final score = similarity + RECENCY_WEIGHT * recency_bonus(year). Keep small so
# a strong older meta-analysis still outranks a weak new paper.
RECENCY_WEIGHT = float(os.getenv("RECENCY_WEIGHT", "0.08"))
RECENCY_HALFLIFE_YEARS = float(os.getenv("RECENCY_HALFLIFE_YEARS", "6"))
