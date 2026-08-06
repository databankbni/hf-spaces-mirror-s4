"""
Storage layer for the recommendation engine.

Provides fast in-memory / Redis-backed storage for:
- User interest vectors
- Content embeddings
- Interaction history
- Demographic priors for cold-start
"""

import json
import logging
import threading
import time
from typing import Optional

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# In-memory fallback (used when Redis is unavailable)
# ---------------------------------------------------------------------------

_user_vectors: dict[str, np.ndarray] = {}
_content_embeddings: dict[str, np.ndarray] = {}
_interaction_log: list[dict] = []
_demographic_priors: dict[str, np.ndarray] = {}
_trending_cache: list[dict] = []
_trending_cache_ts: float = 0.0

_lock = threading.Lock()

_redis_available = False
_redis_client = None


def init_redis(host="localhost", port=6379, db=0, password=None):
    """Initialise Redis client if available (optional dependency)."""
    global _redis_available, _redis_client
    try:
        import redis as _redis

        kwargs = dict(host=host, port=port, db=db, decode_responses=True)
        if password:
            kwargs["password"] = password
        client = _redis.Redis(**kwargs)
        client.ping()
        _redis_client = client
        _redis_available = True
        logger.info("Redis connected for recommendation storage")
    except Exception as e:
        logger.warning("Redis unavailable, using in-memory storage: %s", e)
        _redis_available = False


# ---------------------------------------------------------------------------
# User vectors
# ---------------------------------------------------------------------------


def get_user_vector(user_id: str) -> np.ndarray:
    """Return the current interest vector for *user_id* (zeros if unknown)."""
    with _lock:
        vec = _user_vectors.get(user_id)
    if vec is not None:
        return vec
    if _redis_available and _redis_client:
        raw = _redis_client.get(f"rec:uvec:{user_id}")
        if raw:
            arr = np.array(json.loads(raw), dtype=np.float32)
            with _lock:
                _user_vectors[user_id] = arr
            return arr
    return np.zeros(128, dtype=np.float32)


def set_user_vector(user_id: str, vector: np.ndarray) -> None:
    """Persist user interest vector."""
    with _lock:
        _user_vectors[user_id] = vector
    if _redis_available and _redis_client:
        _redis_client.set(
            f"rec:uvec:{user_id}",
            json.dumps(vector.tolist()),
            ex=86400 * 7,  # 7-day TTL
        )


# ---------------------------------------------------------------------------
# Content embeddings
# ---------------------------------------------------------------------------


def get_content_embedding(content_id: str) -> Optional[np.ndarray]:
    """Return embedding for a piece of content, or *None*."""
    with _lock:
        emb = _content_embeddings.get(content_id)
    if emb is not None:
        return emb
    if _redis_available and _redis_client:
        raw = _redis_client.get(f"rec:cemb:{content_id}")
        if raw:
            arr = np.array(json.loads(raw), dtype=np.float32)
            with _lock:
                _content_embeddings[content_id] = arr
            return arr
    return None


def set_content_embedding(content_id: str, embedding: np.ndarray) -> None:
    """Persist content embedding (no TTL — embeddings are long-lived)."""
    with _lock:
        _content_embeddings[content_id] = embedding
    if _redis_available and _redis_client:
        _redis_client.set(
            f"rec:cemb:{content_id}",
            json.dumps(embedding.tolist()),
        )


def set_content_embeddings_batch(data: dict[str, np.ndarray]) -> None:
    """Batch-set multiple content embeddings at once."""
    with _lock:
        _content_embeddings.update(data)
    if _redis_available and _redis_client:
        pipe = _redis_client.pipeline()
        for cid, emb in data.items():
            pipe.set(f"rec:cemb:{cid}", json.dumps(emb.tolist()))
        pipe.execute()


def get_all_content_embeddings() -> dict[str, np.ndarray]:
    """Return ALL cached content embeddings (for batch similarity)."""
    with _lock:
        return dict(_content_embeddings)


# ---------------------------------------------------------------------------
# Interaction log
# ---------------------------------------------------------------------------


def log_interaction(
    user_id: str,
    content_id: str,
    interaction_type: str,
    metadata: dict | None = None,
) -> None:
    """Record a user interaction for offline training / trending computation."""
    record = {
        "user_id": user_id,
        "content_id": content_id,
        "type": interaction_type,
        "ts": time.time(),
        "meta": metadata or {},
    }
    with _lock:
        _interaction_log.append(record)
        # Keep at most 50k recent interactions in memory
        if len(_interaction_log) > 50000:
            _interaction_log[:10000] = []
    if _redis_available and _redis_client:
        key = f"rec:interactions:{user_id}"
        _redis_client.lpush(key, json.dumps(record))
        _redis_client.ltrim(key, 0, 999)  # keep latest 1k per user
        _redis_client.expire(key, 86400 * 3)


def get_recent_interactions(limit: int = 10000) -> list[dict]:
    """Return the most recent interactions across all users."""
    with _lock:
        return list(_interaction_log[-limit:])


def get_user_interactions(
    user_id: str, limit: int = 200
) -> list[dict]:
    """Return recent interactions for a single user."""
    if _redis_available and _redis_client:
        raw_list = _redis_client.lrange(f"rec:interactions:{user_id}", 0, limit - 1)
        return [json.loads(r) for r in raw_list]
    with _lock:
        return [r for r in _interaction_log if r["user_id"] == user_id][-limit:]


# ---------------------------------------------------------------------------
# Demographic priors (cold-start)
# ---------------------------------------------------------------------------


def set_demographic_prior(region: str, vector: np.ndarray) -> None:
    """Set a demographic prior vector for cold-start users from *region*."""
    with _lock:
        _demographic_priors[region] = vector
    if _redis_available and _redis_client:
        _redis_client.set(
            f"rec:dprior:{region}",
            json.dumps(vector.tolist()),
        )


def get_demographic_prior(region: str) -> Optional[np.ndarray]:
    """Return the demographic prior for a region, or *None*."""
    with _lock:
        vec = _demographic_priors.get(region)
    if vec is not None:
        return vec
    if _redis_available and _redis_client:
        raw = _redis_client.get(f"rec:dprior:{region}")
        if raw:
            arr = np.array(json.loads(raw), dtype=np.float32)
            with _lock:
                _demographic_priors[region] = arr
            return arr
    return None


# ---------------------------------------------------------------------------
# Trending cache
# ---------------------------------------------------------------------------


def get_trending_cache() -> Optional[list[dict]]:
    """Return cached trending list if younger than 5 minutes."""
    global _trending_cache_ts
    if time.time() - _trending_cache_ts < 300:
        return _trending_cache
    return None


def set_trending_cache(data: list[dict]) -> None:
    """Update the trending results cache."""
    global _trending_cache_ts
    _trending_cache = data
    _trending_cache_ts = time.time()
