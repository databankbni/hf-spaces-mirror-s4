"""
Feed generation pipeline — candidates → ranking → filtering → diversity.

Pipeline stages:
1. **Candidate retrieval** — collect from multiple sources:
   - Collaborative filtering (similar users' liked items)
   - Content-based filtering (similar to recently engaged items)
   - Trending / high-scoring general items
   - Following (new items from followed creators)
2. **Ranking** — apply the weighted scoring system + two-tower neural model
3. **Filtering** — remove already-seen, blocked, flagged content
4. **Diversity injection** — re-rank to mix topics and avoid filter bubbles
5. **Exploration vs. exploitation** — epsilon-greedy for fresh content
"""

import random
import time
from collections import defaultdict
from typing import Optional

import numpy as np

from .models import VideoMetadata, UserProfile
from .storage import (
    get_user_vector,
    get_content_embedding,
    get_trending_cache,
    set_trending_cache,
    log_interaction,
    get_user_interactions,
)
from .embeddings import compute_similarity, embed_content, get_content_embedding
from .scoring import (
    quality_score,
    compute_final_score,
    diversify_ranking,
)
from .collaborative import collaborative_recommendations, record_interaction
from .user_model import update_interest_vector, get_cold_start_vector, estimate_relevance
from .two_tower import predict_engagement

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

MIN_CANDIDATES = 200
FEED_SIZE = 20

# Candidate source mix (proportions)
CANDIDATE_MIX = {
    "collaborative": 0.30,
    "content_based": 0.25,
    "trending": 0.25,
    "following": 0.20,
}

# Exploration
EPSILON = 0.10  # 10% chance to serve an exploratory item


# ---------------------------------------------------------------------------
# Candidate sources
# ---------------------------------------------------------------------------


def _get_collaborative_candidates(
    user_id: str,
    seen: set[str],
    limit: int = 60,
) -> list[tuple[str, float]]:
    """Candidates from collaborative filtering."""
    return collaborative_recommendations(user_id, top_k=limit, exclude=seen)


def _get_content_based_candidates(
    user_id: str,
    seen: set[str],
    limit: int = 60,
) -> list[tuple[str, float]]:
    """Candidates whose embeddings are similar to the user's interest vector."""
    user_vec = get_user_vector(user_id)
    if np.all(user_vec == 0):
        return []

    from .storage import get_all_content_embeddings

    all_embs = get_all_content_embeddings()
    if not all_embs:
        return []

    scored: list[tuple[str, float]] = []
    for cid, emb in all_embs.items():
        if cid in seen:
            continue
        sim = compute_similarity(user_vec, emb)
        scored.append((cid, sim))

    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:limit]


def _get_trending_candidates(
    video_db: list[dict],
    user_id: str | None = None,
    seen: set[str] | None = None,
    limit: int = 60,
) -> list[tuple[str, float]]:
    """Candidates from trending / high-engagement content.

    Uses a cached trending list if available, otherwise scores from *video_db*.
    """
    cached = get_trending_cache()
    if cached:
        candidates: list[tuple[str, float]] = []
        for item in cached:
            cid = item.get("id") or item.get("content_id", "")
            if cid and (not seen or cid not in seen):
                candidates.append((cid, item.get("trending_score", 0.0)))
        return candidates[:limit]

    # Build from video DB
    if not video_db:
        return []

    scored = []
    for vid in video_db:
        cid = vid.get("id") or vid.get("content_id", "")
        if not cid or (seen and cid in seen):
            continue
        qs = quality_score(
            likes=vid.get("likes_count", vid.get("like_count", 0)),
            views=vid.get("views_count", vid.get("view_count", 0)),
            shares=vid.get("shares_count", vid.get("share_count", 0)),
            comments=vid.get("comments_count", vid.get("comment_count", 0)),
            watch_time_avg=vid.get("watch_time_avg", vid.get("avg_watch_time", 0.0)),
            duration=vid.get("duration", 30.0),
            rewatch_count=vid.get("rewatch_count", 0),
        )
        score = compute_final_score(
            content_id=cid,
            user_id=user_id,
            quality_signals=qs,
            created_at_ts=_parse_ts(vid.get("created_at", vid.get("createdAt", 0))),
        )
        scored.append((cid, score))

    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:limit]


def _get_following_candidates(
    user_id: str,
    following_ids: list[str],
    video_db: list[dict],
    seen: set[str] | None = None,
    limit: int = 40,
) -> list[tuple[str, float]]:
    """Candidates from creators the user follows."""
    following_set = set(following_ids)
    candidates = []
    for vid in video_db:
        cid = vid.get("id") or vid.get("content_id", "")
        creator = vid.get("user_id") or vid.get("creator_id", "")
        if not cid or (seen and cid in seen):
            continue
        if creator in following_set:
            # Score heavily based on recency
            ts = _parse_ts(vid.get("created_at", vid.get("createdAt", 0)))
            recency = 1.0 / (1.0 + (time.time() - ts) / 3600.0)
            candidates.append((cid, recency))

    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates[:limit]


def _parse_ts(value) -> float:
    """Parse a timestamp to float (Unix epoch)."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.timestamp()
        except Exception:
            return time.time()
    return time.time()


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------


def generate_feed(
    user_id: str,
    *,
    video_db: list[dict],
    following_ids: list[str] | None = None,
    blocked_ids: list[str] | None = None,
    feed_size: int = FEED_SIZE,
    force_exploit: bool = False,
) -> list[dict]:
    """Generate a personalised For You feed.

    Args:
        user_id: The user requesting the feed.
        video_db: Full list of approved video metadata dicts from the database.
        following_ids: IDs of creators the user follows.
        blocked_ids: IDs of blocked users/creators.
        feed_size: Number of items to return.
        force_exploit: If True, skip epsilon-greedy exploration.

    Returns:
        List of dicts: [{"id": str, "score": float, "source": str, ...}, ...]
    """
    # ── Phase 0: Cold-start handling ────────────────────────────────
    user_vec = get_user_vector(user_id)
    if np.all(user_vec == 0):
        get_cold_start_vector(user_id)

    # ── Phase 1: Gather "already seen" set ───────────────────────────
    seen: set[str] = set()
    for record in get_user_interactions(user_id, limit=500):
        cid = record.get("content_id", "")
        if cid:
            seen.add(cid)

    blocked_set = set(blocked_ids or [])

    # ── Phase 2: Candidate retrieval from multiple sources ───────────
    collab_candidates = _get_collaborative_candidates(user_id, seen)
    content_candidates = _get_content_based_candidates(user_id, seen)
    trending_candidates = _get_trending_candidates(video_db, user_id, seen)
    following_candidates = _get_following_candidates(
        user_id, following_ids or [], video_db, seen
    )

    # Merge with proportional mix
    candidate_pool: dict[str, dict] = {}

    def _merge(source_list: list[tuple[str, float]], source_name: str, max_items: int):
        for cid, score in source_list[:max_items]:
            if cid in candidate_pool:
                continue
            if cid in seen or cid in blocked_set:
                continue
            candidate_pool[cid] = {"id": cid, "score": score, "source": source_name}

    _merge(collab_candidates, "collaborative", 60)
    _merge(content_candidates, "content_based", 60)
    _merge(trending_candidates, "trending", 60)
    _merge(following_candidates, "following", 40)

    if not candidate_pool:
        # Fallback: return trending items even without any candidate source
        for vid in video_db[:feed_size * 2]:
            cid = vid.get("id") or vid.get("content_id", "")
            if cid and cid not in seen and cid not in blocked_set:
                candidate_pool[cid] = {
                    "id": cid,
                    "score": 0.0,
                    "source": "fallback",
                    "metadata": vid,
                }

    # ── Phase 3: Full ranking ───────────────────────────────────────
    ranked: list[tuple[str, float, dict]] = []
    for cid, info in candidate_pool.items():
        # Find video metadata
        meta = info.get("metadata") or next(
            (v for v in video_db if v.get("id") == cid or v.get("content_id") == cid), {}
        )

        qs = quality_score(
            likes=meta.get("likes_count", meta.get("like_count", 0)),
            views=meta.get("views_count", meta.get("view_count", 0)),
            shares=meta.get("shares_count", meta.get("share_count", 0)),
            comments=meta.get("comments_count", meta.get("comment_count", 0)),
            watch_time_avg=meta.get("watch_time_avg", meta.get("avg_watch_time", 0.0)),
            duration=meta.get("duration", 30.0),
            rewatch_count=meta.get("rewatch_count", 0),
        )

        base_score = compute_final_score(
            content_id=cid,
            user_id=user_id,
            quality_signals=qs,
            created_at_ts=_parse_ts(
                meta.get("created_at", meta.get("createdAt", time.time()))
            ),
            metadata=meta,
        )

        # Neural re-ranking bonus
        neural_score = predict_engagement(user_id, cid)

        # Weighted combination: 40% base score, 60% neural score
        final_score = 0.4 * base_score + 0.6 * neural_score
        ranked.append((cid, final_score, meta))

    ranked.sort(key=lambda x: x[1], reverse=True)

    # ── Phase 4: Diversity injection ────────────────────────────────
    metadata_map = {cid: meta for cid, _, meta in ranked}
    diversifed = diversify_ranking(
        [(cid, score) for cid, score, _ in ranked],
        metadata_map,
        max_per_category=3,
    )

    # ── Phase 5: Exploration vs. exploitation ───────────────────────
    if not force_exploit and random.random() < EPSILON:
        # Swap in a lower-ranked item for exploration
        if len(diversifed) > feed_size:
            tail = diversifed[feed_size:]
            if tail:
                replacement = random.choice(tail)
                insert_pos = random.randint(0, feed_size - 1)
                diversifed[insert_pos] = replacement

    # ── Phase 6: Build output ───────────────────────────────────────
    feed = diversifed[:feed_size]
    result = []
    for cid, score in feed:
        meta = metadata_map.get(cid, {})
        result.append({
            "id": cid,
            "score": round(score, 4),
            "source": candidate_pool.get(cid, {}).get("source", "unknown"),
            "title": meta.get("title", meta.get("description", "")),
            "video_url": meta.get("video_url", ""),
            "thumbnail_url": meta.get("thumbnail_url", ""),
            "duration": meta.get("duration", 0.0),
            "creator_id": meta.get("user_id", meta.get("creator_id", "")),
            "creator_username": meta.get("username", ""),
        })

    # Cache trending for the next 5 minutes
    set_trending_cache(ranked[:100])

    return result
