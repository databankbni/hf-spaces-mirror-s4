"""
REST API endpoints for the recommendation engine.

Endpoints:
  POST /api/recommend/feed     → personalised For You feed
  POST /api/recommend/interact → log a user interaction (real-time update)
  POST /api/recommend/retrain  → trigger model retraining (admin)
  GET  /api/recommend/status   → engine health + stats
"""

import logging
import time

import numpy as np

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity, verify_jwt_in_request, get_jwt

from .feed_generator import generate_feed
from .collaborative import record_interaction
from .user_model import update_interest_vector, get_cold_start_vector
from .storage import get_user_vector, log_interaction as storage_log
from .two_tower import retrain, predict_engagement
from .embeddings import embed_content, compute_all_similarities

logger = logging.getLogger(__name__)

# Blueprint — registered at /api/recommend
recommend_bp = Blueprint("recommend", __name__, url_prefix="/api/recommend")

# ---------------------------------------------------------------------------
# JWT wrapper — tries JWT first, falls back to anonymous for feed/interactions
# Does NOT apply to admin endpoints (/retrain)
# ---------------------------------------------------------------------------

def _get_user_id() -> str:
    """Extract user ID from JWT. Falls back to anonymous if no valid JWT.
    Does NOT accept X-User-Id header to prevent impersonation.
    """
    try:
        verify_jwt_in_request()
        return get_jwt_identity()
    except Exception:
        return "anonymous"


def _require_admin():
    """Require admin JWT with admin_role claim. Raises exception if invalid."""
    verify_jwt_in_request()
    claims = get_jwt()
    admin_role = claims.get("admin_role")
    if not admin_role or admin_role not in ["admin", "super_admin"]:
        raise PermissionError("Admin access required")
    return claims


# ---------------------------------------------------------------------------
# Helper: fetch videos from Supabase
# ---------------------------------------------------------------------------


def _fetch_video_db(page: int = 1, limit: int = 200, user_id: str | None = None) -> list[dict]:
    """Fetch approved videos from the database.

    Uses the existing Supabase client or returns an empty list.
    """
    try:
        from config.database import supabase

        query = (
            supabase.table("videos")
            .select("*")
            .eq("status", "approved")
            .eq("is_deleted", False)
        )

        if user_id and user_id != "anonymous":
            # Exclude user's own videos
            query = query.neq("user_id", user_id)

        total = query.execute().count or 0
        offset = (page - 1) * limit
        result = (
            query.range(offset, offset + limit - 1)
            .order("created_at", desc=True)
            .execute()
        )
        return result.data or []
    except Exception as e:
        logger.error("Failed to fetch video DB: %s", e)
        return []


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@recommend_bp.route("/feed", methods=["POST"])
def get_feed():
    """Generate a personalised For You feed.

    Request body (optional):
    {
        "page": 1,
        "feed_size": 20,
        "force_exploit": false,
        "following_ids": ["uuid1", "uuid2"],
        "blocked_ids": ["uuid3"]
    }
    """
    try:
        user_id = _get_user_id()
        data = request.get_json(silent=True) or {}

        page = max(1, data.get("page", 1))
        feed_size = min(50, max(5, data.get("feed_size", 20)))
        force_exploit = data.get("force_exploit", False)
        following_ids = data.get("following_ids", [])
        blocked_ids = data.get("blocked_ids", [])

        # Fetch videos from DB (paginated)
        video_db = _fetch_video_db(page=page, limit=200, user_id=user_id)

        if not video_db:
            return jsonify({
                "success": True,
                "data": {"feed": [], "total": 0, "page": page},
            })

        # Ensure cold-start vector exists
        user_vec = get_user_vector(user_id)
        if user_vec is None or not user_vec.any():
            get_cold_start_vector(user_id)

        # Ensure content embeddings are computed
        for vid in video_db:
            cid = vid.get("id") or vid.get("content_id", "")
            if cid:
                embed_content(cid, metadata=vid)

        # Generate feed
        feed = generate_feed(
            user_id=user_id,
            video_db=video_db,
            following_ids=following_ids,
            blocked_ids=blocked_ids,
            feed_size=feed_size,
            force_exploit=force_exploit,
        )

        return jsonify({
            "success": True,
            "data": {
                "feed": feed,
                "total": len(feed),
                "page": page,
            },
        })

    except Exception as e:
        logger.error("Feed generation error: %s", e)
        return jsonify({"success": False, "message": str(e)}), 500


@recommend_bp.route("/interact", methods=["POST"])
def log_interaction_route():
    """Log a user interaction and update the interest vector in real-time.

    Request body:
    {
        "content_id": "uuid",
        "type": "like|share|comment|watch_75|watch_50|rewatch|scroll_past_slow|skip_immediately|not_interested",
        "metadata": { "watch_time": 12.5, "duration": 30.0, ... }
    }
    """
    try:
        user_id = _get_user_id()
        data = request.get_json(silent=True) or {}

        content_id = data.get("content_id", "")
        interaction_type = data.get("type", "watch_50")
        meta = data.get("metadata", {})

        if not content_id:
            return jsonify({"success": False, "message": "content_id is required"}), 400

        # Persist to storage
        storage_log(user_id, content_id, interaction_type, metadata=meta)

        # Update collaborative index
        if interaction_type in ("like", "share", "comment", "watch_75", "save", "rewatch"):
            record_interaction(user_id, content_id)

        # Update interest vector (real-time)
        updated_vec = update_interest_vector(user_id, content_id, interaction_type)

        return jsonify({
            "success": True,
            "message": "Interaction logged",
            "user_id": user_id,
            "content_id": content_id,
            "type": interaction_type,
        })

    except Exception as e:
        logger.error("Interaction log error: %s", e)
        return jsonify({"success": False, "message": str(e)}), 500


@recommend_bp.route("/retrain", methods=["POST"])
def retrain_model():
    """Trigger model retraining from recent interactions (admin use only)."""
    try:
        _require_admin()
        result = retrain(epochs=3)
        return jsonify({"success": True, "data": result})
    except PermissionError as e:
        return jsonify({"success": False, "message": str(e)}), 403
    except Exception as e:
        logger.error("Retrain error: %s", e)
        return jsonify({"success": False, "message": str(e)}), 500


@recommend_bp.route("/status", methods=["GET"])
def engine_status():
    """Return engine health and statistics (requires JWT auth)."""
    try:
        verify_jwt_in_request()
        claims = get_jwt()
        is_admin = bool(claims.get("admin_role"))
        
        user_id = get_jwt_identity()
        user_vec = get_user_vector(user_id)
        
        return jsonify({
            "success": True,
            "data": {
                "status": "running",
                "endpoints": {
                    "POST /api/recommend/feed": "Personalised For You feed",
                    "POST /api/recommend/interact": "Log interaction + real-time update",
                    "POST /api/recommend/retrain": "Trigger model retraining (admin)",
                    "GET /api/recommend/status": "Engine health",
                },
            },
        })
    except Exception:
        return jsonify({
            "success": True,
            "data": {
                "status": "running",
                "endpoints": {
                    "POST /api/recommend/feed": "Personalised For You feed",
                    "POST /api/recommend/interact": "Log interaction + real-time update",
                    "GET /api/recommend/status": "Engine health",
                },
            },
        })


@recommend_bp.route("/similar/<content_id>", methods=["GET"])
def get_similar(content_id: str):
    """Return similar content by embedding similarity."""
    try:
        top_k = min(50, max(1, request.args.get("top_k", 20, type=int)))
        similar = compute_all_similarities(content_id)[:top_k]
        results = [{"id": cid, "similarity": round(sim, 4)} for cid, sim in similar]
        return jsonify({"success": True, "data": {"similar": results}})
    except Exception as e:
        logger.error("Similar content error: %s", e)
        return jsonify({"success": False, "message": str(e)}), 500


@recommend_bp.route("/predict", methods=["POST"])
def predict():
    """Predict engagement probability for a (user, content) pair (requires auth)."""
    try:
        verify_jwt_in_request()
        user_id = get_jwt_identity()
        data = request.get_json(silent=True) or {}
        content_id = data.get("content_id", "")

        if not content_id:
            return jsonify({"success": False, "message": "content_id is required"}), 400

        probability = predict_engagement(user_id, content_id)
        return jsonify({
            "success": True,
            "data": {
                "user_id": user_id,
                "content_id": content_id,
                "engagement_probability": round(probability, 4),
            },
        })
    except Exception as e:
        logger.error("Prediction error: %s", e)
        return jsonify({"success": False, "message": str(e)}), 500
