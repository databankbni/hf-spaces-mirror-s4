"""
Weighted scoring system for video recommendation.

Combines multiple signals into a single freshness-biased score:
  - engagement rate
  - completion rate
  - rewatch rate
  - share/comment signals
  - recency decay (logarithmic)
  - user-personalisation (content similarity)
  - diversity penalty (prevents filter bubbles)
"""

import time
import math
from typing import Optional

import numpy as np

from .embeddings import compute_similarity, get_content_embedding
from .user_model import estimate_relevance
from .storage import get_user_vector

# ---------------------------------------------------------------------------
# Default weights (tunable)
# ---------------------------------------------------------------------------

SCORE_WEIGHTS = {
    "engagement_rate": 1.2,
    "completion_rate": 1.5,
    "rewatch_rate": 0.8,
    "share_comment_signal": 1.0,
    "recency": 1.0,
    "personalisation": 1.5,
    "diversity_penalty": -0.3,
}


def _sigmoid(x: float, k: float = 1.0) -> float:
    """Logistic function squashing to (0, 1)."""
    return 1.0 / (1.0 + math.exp(-k * x))


def recency_score(created_at_ts: float, now: float | None = None) -> float:
    """Logarithmic recency: 1.0 → fresh, decays toward 0 over days.

    Score = 1 / (1 + log2(1 + hours_since_creation))
    """
    if now is None:
        now = time.time()
    hours = max(0, (now - created_at_ts) / 3600.0)
    return 1.0 / (1.0 + math.log2(1.0 + hours))


def quality_score(
    likes: int = 0,
    views: int = 0,
    shares: int = 0,
    comments: int = 0,
    watch_time_avg: float = 0.0,
    duration: float = 30.0,
    rewatch_count: int = 0,
) -> dict[str, float]:
    """Compute raw signal scores from engagement statistics.

    Returns a dict with normalised component scores.
    """
    views = max(views, 1)

    engagement_rate = (likes + shares + comments) / views
    completion_rate = min(watch_time_avg / max(duration, 1.0), 1.0)
    rewatch_rate = min(rewatch_count / max(views, 1), 1.0)
    share_comment_signal = (shares + comments) / views

    return {
        "engagement_rate": engagement_rate,
        "completion_rate": completion_rate,
        "rewatch_rate": rewatch_rate,
        "share_comment_signal": share_comment_signal,
    }


def _get_category(content_id: str, metadata: dict | None = None) -> str:
    """Extract category from metadata or content_id prefix."""
    if metadata and "category" in metadata:
        return metadata["category"]
    return content_id.split(":")[0] if ":" in content_id else "unknown"


def compute_final_score(
    content_id: str,
    user_id: str | None,
    quality_signals: dict[str, float],
    created_at_ts: float,
    weights: dict[str, float] | None = None,
    metadata: dict | None = None,
    seen_categories: set[str] | None = None,
) -> float:
    """Combine all signals into a single final score.

    Args:
        content_id: The video content ID.
        user_id: User ID (None for anonymous / cold-start).
        quality_signals: Output from *quality_score()*.
        created_at_ts: Unix timestamp of content creation.
        weights: Optional override for *SCORE_WEIGHTS*.
        metadata: Optional video metadata dict.
        seen_categories: Categories already in the current feed (for diversity).

    Returns:
        A scalar score – higher = more likely the user will engage.
    """
    w = weights or SCORE_WEIGHTS
    score = 0.0

    # --- Engagement components ---
    score += w["engagement_rate"] * _sigmoid(quality_signals.get("engagement_rate", 0) * 20)
    score += w["completion_rate"] * quality_signals.get("completion_rate", 0.5)
    score += w["rewatch_rate"] * quality_signals.get("rewatch_rate", 0.0)
    score += w["share_comment_signal"] * _sigmoid(quality_signals.get("share_comment_signal", 0) * 20)

    # --- Recency ---
    score += w["recency"] * recency_score(created_at_ts)

    # --- Personalisation (content-based filtering) ---
    if user_id and user_id != "anonymous":
        personalisation = estimate_relevance(user_id, content_id)
        # personalisation ∈ [-1, 1]; map to [0, 1]
        score += w["personalisation"] * (personalisation + 1.0) / 2.0

    # --- Diversity penalty ---
    if seen_categories and metadata:
        cat = _get_category(content_id, metadata)
        if cat in seen_categories:
            # Penalise repeated categories
            penalty = w["diversity_penalty"] * len(seen_categories) * 0.1
            score += min(penalty, 0.0)  # never positive

    return score


def diversify_ranking(
    ranked: list[tuple[str, float]],
    metadata_map: dict[str, dict],
    max_per_category: int = 3,
) -> list[tuple[str, float]]:
    """Re-rank to inject diversity — limits consecutive same-category items.

    Uses a greedy interleaving: picks the highest-scoring item whose
    category hasn't already filled its quota in the tail window.
    """
    if not ranked:
        return ranked

    seen: dict[str, int] = {}
    result: list[tuple[str, float]] = []
    deferred: list[tuple[str, float]] = []

    for cid, score in ranked:
        meta = metadata_map.get(cid, {})
        cat = _get_category(cid, meta)
        count = seen.get(cat, 0)
        if count < max_per_category:
            result.append((cid, score))
            seen[cat] = count + 1
        else:
            deferred.append((cid, score))

    # Append any items that didn't fit the diversity constraint
    result.extend(deferred)
    return result
