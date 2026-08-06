# =====================================================
# PLATOPY ADMIN ROUTES - Phase 2
# =====================================================
# Flask Blueprint for admin endpoints:
# 1. Review queue (approve/reject tips & bad responses)
# 2. Analytics dashboard data
# 3. Knowledge management (add/remove approved knowledge)
# 4. User insights
# =====================================================

from flask import Blueprint, request, jsonify
import os

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# These will be set by ml_service.py during initialization
memory_store = None
feedback_system = None
conversation_manager = None

ADMIN_KEY = os.getenv("ADMIN_KEY", "platopy-admin-2025")


def require_admin(f):
    """Simple admin authentication decorator"""
    def wrapper(*args, **kwargs):
        key = request.headers.get("X-Admin-Key") or request.args.get("admin_key")
        if key != ADMIN_KEY:
            return jsonify({"error": "Unauthorized. Provide X-Admin-Key header."}), 401
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper


# =====================================================
# REVIEW QUEUE
# =====================================================
@admin_bp.route('/queue', methods=['GET'])
@require_admin
def get_review_queue():
    """Get items pending admin review"""
    status = request.args.get('status', 'pending')
    limit = int(request.args.get('limit', 50))
    
    items = feedback_system.get_admin_queue(status=status, limit=limit)
    
    return jsonify({
        "success": True,
        "queue": items,
        "count": len(items),
        "status_filter": status
    })


@admin_bp.route('/queue/<item_id>/resolve', methods=['POST'])
@require_admin
def resolve_queue_item(item_id):
    """
    Resolve a queue item.
    
    Body: {
        "action": "approve_tip" | "dismiss" | "improve",
        "admin_note": "optional note",
        "tip_text": "cleaned up tip text (for approve_tip)",
        "category": "food_recommendation" (for approve_tip),
        "area": "lanka" (for approve_tip)
    }
    """
    data = request.json
    action = data.get("action", "dismiss")
    admin_note = data.get("admin_note")
    
    # Resolve in feedback system
    item = feedback_system.resolve_admin_item(item_id, action, admin_note)
    
    if not item:
        return jsonify({"error": "Item not found"}), 404
    
    # If approving a tip, add to knowledge base
    if action == "approve_tip" and memory_store:
        tip_text = data.get("tip_text", item.get("message", ""))
        category = data.get("category", item.get("intent", "general"))
        area = data.get("area", item.get("area"))
        source_user = item.get("user_name", "community")
        
        doc_id = memory_store.add_approved_knowledge(
            tip_text=tip_text,
            category=category,
            area=area,
            source_user=source_user
        )
        
        item["knowledge_id"] = doc_id
    
    return jsonify({
        "success": True,
        "item": item,
        "message": f"Item resolved with action: {action}"
    })


# =====================================================
# ANALYTICS
# =====================================================
@admin_bp.route('/analytics', methods=['GET'])
@require_admin
def get_analytics():
    """Get comprehensive analytics"""
    feedback_stats = feedback_system.get_overall_stats()
    memory_stats = memory_store.get_stats() if memory_store else {}
    conversation_stats = conversation_manager.get_stats() if conversation_manager else {}
    intent_perf = feedback_system.get_intent_performance()
    weak_areas = feedback_system.get_weak_areas()
    
    return jsonify({
        "success": True,
        "feedback": feedback_stats,
        "memory": memory_stats,
        "conversations": conversation_stats,
        "intent_performance": intent_perf,
        "weak_areas": weak_areas,
        "timestamp": __import__('datetime').datetime.now().isoformat()
    })


@admin_bp.route('/analytics/weak-areas', methods=['GET'])
@require_admin
def get_weak_areas():
    """Get intents/areas where AI is performing poorly"""
    threshold = float(request.args.get('threshold', 0.5))
    weak = feedback_system.get_weak_areas(threshold=threshold)
    
    return jsonify({
        "success": True,
        "weak_areas": weak,
        "threshold": threshold
    })


# =====================================================
# KNOWLEDGE MANAGEMENT
# =====================================================
@admin_bp.route('/knowledge', methods=['GET'])
@require_admin
def get_knowledge_stats():
    """Get approved knowledge stats"""
    if not memory_store:
        return jsonify({"error": "Memory store not initialized"}), 500
    
    stats = memory_store.get_stats()
    return jsonify({
        "success": True,
        "approved_knowledge_count": stats.get("total_approved_knowledge", 0),
        "total_conversations_stored": stats.get("total_conversations", 0),
        "total_user_profiles": stats.get("total_user_profiles", 0)
    })


@admin_bp.route('/knowledge/add', methods=['POST'])
@require_admin
def add_knowledge():
    """
    Manually add knowledge entry.
    Body: {"text": "...", "category": "food_recommendation", "area": "lanka"}
    """
    data = request.json
    text = data.get("text", "").strip()
    category = data.get("category", "general")
    area = data.get("area")
    
    if not text:
        return jsonify({"error": "Text is required"}), 400
    
    if not memory_store:
        return jsonify({"error": "Memory store not initialized"}), 500
    
    doc_id = memory_store.add_approved_knowledge(
        tip_text=text,
        category=category,
        area=area,
        source_user="admin"
    )
    
    return jsonify({
        "success": True,
        "knowledge_id": doc_id,
        "message": "Knowledge added successfully"
    })


@admin_bp.route('/knowledge/search', methods=['GET'])
@require_admin
def search_knowledge():
    """Search approved knowledge"""
    query = request.args.get('q', '')
    category = request.args.get('category')
    
    if not query:
        return jsonify({"error": "Query parameter 'q' is required"}), 400
    
    results = memory_store.search_approved_knowledge(query, n_results=5, category=category)
    
    return jsonify({
        "success": True,
        "results": results,
        "count": len(results)
    })


# =====================================================
# USER INSIGHTS
# =====================================================
@admin_bp.route('/users', methods=['GET'])
@require_admin
def get_user_insights():
    """Get user profile summaries"""
    if not memory_store:
        return jsonify({"error": "Memory store not initialized"}), 500
    
    limit = int(request.args.get('limit', 20))
    
    profiles = []
    for user_id, profile in list(memory_store.user_profiles.items())[:limit]:
        profiles.append({
            "user_id": user_id,
            "name": profile.get("name"),
            "total_queries": profile.get("total_queries", 0),
            "top_interests": profile.get("preferred_categories", []),
            "frequent_areas": profile.get("preferred_areas", []),
            "satisfaction": profile.get("feedback_score", 0.5),
            "last_active": profile.get("last_active")
        })
    
    # Sort by most active
    profiles.sort(key=lambda x: x.get("total_queries", 0), reverse=True)
    
    return jsonify({
        "success": True,
        "users": profiles,
        "total_users": len(memory_store.user_profiles)
    })


@admin_bp.route('/users/<user_id>', methods=['GET'])
@require_admin
def get_user_detail(user_id):
    """Get detailed user profile"""
    if not memory_store:
        return jsonify({"error": "Memory store not initialized"}), 500
    
    summary = memory_store.get_user_history_summary(user_id)
    if not summary:
        return jsonify({"error": "User not found"}), 404
    
    return jsonify({
        "success": True,
        "user": summary
    })