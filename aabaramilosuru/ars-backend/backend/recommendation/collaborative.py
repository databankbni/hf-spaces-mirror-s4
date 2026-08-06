"""
Collaborative filtering components.

Implements:
1. User-user collaborative similarity (users with similar interaction patterns)
2. Item-item collaborative similarity (items frequently consumed together)

Uses the interaction log to build implicit-feedback co-occurrence matrices,
updating them incrementally as new interactions arrive.
"""

import math
import time
from collections import defaultdict

import numpy as np

from .storage import get_recent_interactions, get_user_interactions

# ---------------------------------------------------------------------------
# In-memory co-occurrence tracking
# ---------------------------------------------------------------------------

# item → set of user_ids who engaged
_item_users: dict[str, set[str]] = defaultdict(set)
# user → set of item_ids the user engaged with
_user_items: dict[str, set[str]] = defaultdict(set)

_update_counter: int = 0
_UPDATE_BATCH_SIZE = 100  # rebuild index every N interactions


def _rebuild_index() -> None:
    """Rebuild the co-occurrence index from the interaction log."""
    global _item_users, _user_items
    _item_users.clear()
    _user_items.clear()
    interactions = get_recent_interactions()
    for record in interactions:
        uid = record["user_id"]
        cid = record["content_id"]
        _item_users[cid].add(uid)
        _user_items[uid].add(cid)


def record_interaction(user_id: str, content_id: str) -> None:
    """Record a user↔content pair for collaborative filtering."""
    global _update_counter
    _item_users[content_id].add(user_id)
    _user_items[user_id].add(content_id)
    _update_counter += 1
    if _update_counter >= _UPDATE_BATCH_SIZE:
        _rebuild_index()
        _update_counter = 0


def _jaccard_similarity(set_a: set, set_b: set) -> float:
    """Jaccard index between two sets."""
    union = len(set_a | set_b)
    if union == 0:
        return 0.0
    return len(set_a & set_b) / union


# ---------------------------------------------------------------------------
# Item-item collaborative filtering
# ---------------------------------------------------------------------------


def item_item_similarity(
    content_a: str,
    content_b: str,
) -> float:
    """Compute co-engagement Jaccard similarity between two items.

    Higher means users who engaged with A also tend to engage with B.
    """
    users_a = _item_users.get(content_a, set())
    users_b = _item_users.get(content_b, set())
    return _jaccard_similarity(users_a, users_b)


def similar_items(
    content_id: str,
    top_k: int = 20,
    exclude: set[str] | None = None,
) -> list[tuple[str, float]]:
    """Return top-K most co-engaged items.

    This is pure collaborative filtering — it finds items that users
    who liked *content_id* also tend to like regardless of topic.
    """
    target_users = _item_users.get(content_id, set())
    if not target_users:
        return []

    candidates: dict[str, float] = {}
    for uid in target_users:
        for cid in _user_items.get(uid, set()):
            if cid == content_id or (exclude and cid in exclude):
                continue
            sim = item_item_similarity(content_id, cid)
            candidates[cid] = max(candidates.get(cid, 0.0), sim)

    ranked = sorted(candidates.items(), key=lambda x: x[1], reverse=True)
    return ranked[:top_k]


# ---------------------------------------------------------------------------
# User-user collaborative filtering
# ---------------------------------------------------------------------------


def user_user_similarity(user_a: str, user_b: str) -> float:
    """Compute interaction-Jaccard similarity between two users."""
    items_a = _user_items.get(user_a, set())
    items_b = _user_items.get(user_b, set())
    return _jaccard_similarity(items_a, items_b)


def similar_users(
    user_id: str,
    top_k: int = 10,
) -> list[tuple[str, float]]:
    """Return the top-K most similar users by interaction overlap."""
    target_items = _user_items.get(user_id, set())
    if not target_items:
        return []

    candidates: dict[str, float] = {}
    # Only check users who share at least one item with the target
    for cid in target_items:
        for uid in _item_users.get(cid, set()):
            if uid == user_id:
                continue
            sim = user_user_similarity(user_id, uid)
            if sim > 0:
                candidates[uid] = max(candidates.get(uid, 0.0), sim)

    ranked = sorted(candidates.items(), key=lambda x: x[1], reverse=True)
    return ranked[:top_k]


def collaborative_recommendations(
    user_id: str,
    top_k: int = 30,
    exclude: set[str] | None = None,
) -> list[tuple[str, float]]:
    """Recommend items that similar users engaged with.

    Hybrid approach: for each similar user, collect items they engaged
    with weighted by the user-user similarity score.
    """
    similar = similar_users(user_id)
    if not similar:
        return []

    candidates: dict[str, float] = {}
    for other_uid, sim_score in similar:
        for cid in _user_items.get(other_uid, set()):
            if exclude and cid in exclude:
                continue
            if cid in _user_items.get(user_id, set()):
                continue  # already seen
            candidates[cid] = candidates.get(cid, 0.0) + sim_score

    ranked = sorted(candidates.items(), key=lambda x: x[1], reverse=True)
    return ranked[:top_k]
