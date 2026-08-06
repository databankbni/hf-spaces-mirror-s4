"""
User interest-vector modelling.

Maintains a 128-dim interest vector per user that is updated in real-time
after each interaction (implicit + explicit signals). Handles cold-start
by falling back to trending priors + demographic defaults.
"""

import time

import numpy as np

from .storage import get_user_vector, set_user_vector, get_demographic_prior
from .embeddings import get_content_embedding

_EMBEDDING_DIM = 128

# Weight decay factor for exponential moving average
# α = 0.1  →  fast adaptation  (10% new, 90% old)
# α = 0.01 →  slow adaptation  (1%  new, 99% old)
_DEFAULT_ALPHA = 0.05

# ---------------------------------------------------------------------------
# Signal → weight mapping
# ---------------------------------------------------------------------------

SIGNAL_WEIGHTS: dict[str, float] = {
    # Explicit signals (high confidence)
    "like": 0.6,
    "share": 0.8,
    "follow_creator": 0.5,
    "comment": 0.5,
    "save": 0.7,
    # Implicit signals (lower confidence)
    "watch_75": 0.4,
    "watch_50": 0.2,
    "rewatch": 0.5,
    "scroll_past_slow": 0.1,
    "scroll_past_fast": -0.2,
    "not_interested": -0.5,
    "skip_immediately": -0.3,
}


def _embedding_or_fallback(content_id: str) -> np.ndarray:
    """Get the content embedding, or return a zero vector if none exists."""
    emb = get_content_embedding(content_id)
    if emb is not None:
        return emb
    return np.zeros(_EMBEDDING_DIM, dtype=np.float32)


def update_interest_vector(
    user_id: str,
    content_id: str,
    signal_type: str,
    alpha: float = _DEFAULT_ALPHA,
) -> np.ndarray:
    """Update the user's interest vector in real-time.

    Moves the user vector toward (or away from) the content embedding
    scaled by the signal weight and the learning rate *alpha*.

    Returns the updated vector.
    """
    weight = SIGNAL_WEIGHTS.get(signal_type, 0.0)
    if weight == 0.0:
        return get_user_vector(user_id)

    content_emb = _embedding_or_fallback(content_id)
    user_vec = get_user_vector(user_id)

    # Direction: attract for positive, repel for negative
    direction = 1.0 if weight > 0 else -1.0
    magnitude = abs(weight)

    update = alpha * magnitude * direction * content_emb
    new_vec = user_vec + update

    # Re-normalise to unit length
    norm = np.linalg.norm(new_vec)
    if norm > 0:
        new_vec /= norm

    set_user_vector(user_id, new_vec)
    return new_vec


def get_cold_start_vector(
    user_id: str,
    region: str | None = None,
) -> np.ndarray:
    """Return an initial interest vector for a brand-new user.

    Strategy:
    1. Check for a demographic prior for the user's region.
    2. Fall back to a zero vector (trending will fill the feed).
    """
    if region:
        prior = get_demographic_prior(region)
        if prior is not None:
            set_user_vector(user_id, prior)
            return prior

    zero = np.zeros(_EMBEDDING_DIM, dtype=np.float32)
    set_user_vector(user_id, zero)
    return zero


def estimate_relevance(
    user_id: str,
    content_id: str,
) -> float:
    """Estimate relevance between a user's current interest vector and a content embedding.

    Returns a score in [-1, 1] (cosine similarity).
    """
    user_vec = get_user_vector(user_id)
    content_emb = _embedding_or_fallback(content_id)
    norm = np.linalg.norm(user_vec) * np.linalg.norm(content_emb)
    if norm == 0:
        return 0.0
    return float(np.dot(user_vec, content_emb) / norm)
