# =====================================================
# PLATOPY FEEDBACK SYSTEM - Phase 2
# =====================================================
# Handles:
# 1. Thumbs up/down on AI responses
# 2. Quality scoring per knowledge entry
# 3. Mistake detection (user rephrases = AI failed)
# 4. Admin review queue generation
# 5. Automatic prompt weight adjustment
# =====================================================

import json
import os
import time
from datetime import datetime, timedelta
from collections import defaultdict


# Persist feedback to disk
FEEDBACK_DIR = os.getenv("FEEDBACK_DIR", "/tmp/platopy_feedback")


class FeedbackSystem:
    """
    Tracks how well the AI is performing and learns from mistakes.
    
    Key concepts:
    - Every response gets a conversation_id
    - Users can thumbs up/down responses
    - System detects "rephrases" (user asks same thing differently = AI failed)
    - Knowledge entries get quality scores based on feedback
    - Low-quality responses go to admin review queue
    """

    def __init__(self, memory_store=None):
        """
        Args:
            memory_store: Reference to MemoryStore for updating conversation feedback
        """
        self.memory_store = memory_store
        
        os.makedirs(FEEDBACK_DIR, exist_ok=True)

        # Feedback storage
        self.feedback_log = []           # All feedback entries
        self.response_scores = {}        # {conversation_id: score}
        self.knowledge_quality = {}      # {knowledge_key: {good: N, bad: N, score: float}}
        self.admin_queue = []            # Responses needing admin review
        self.rephrase_tracker = {}       # {user_id: [recent_intents]} for detecting rephrases
        
        # Intent-level performance tracking
        self.intent_performance = defaultdict(lambda: {"good": 0, "bad": 0, "total": 0})
        
        # Load persisted data
        self._load_state()

        print(f"📊 Feedback System initialized:")
        print(f"   👍 Total feedback entries: {len(self.feedback_log)}")
        print(f"   🔍 Admin queue items: {len(self.admin_queue)}")

    # =====================================================
    # FEEDBACK COLLECTION
    # =====================================================
    def record_feedback(self, conversation_id, user_id, feedback_type, 
                        message=None, intent=None, source=None, response_text=None):
        """
        Record thumbs up/down feedback on a response.
        
        Args:
            conversation_id: Unique ID for this Q&A exchange
            user_id: Who gave the feedback
            feedback_type: "good" (thumbs up) or "bad" (thumbs down)
            message: The original user query
            intent: What intent was detected
            source: "gems_database" or "knowledge_base"
            response_text: The AI response that was rated
        """
        entry = {
            "conversation_id": conversation_id,
            "user_id": user_id,
            "feedback": feedback_type,  # "good" or "bad"
            "message": message,
            "intent": intent,
            "source": source,
            "response_text": (response_text or "")[:500],
            "timestamp": datetime.now().isoformat()
        }

        self.feedback_log.append(entry)
        self.response_scores[conversation_id] = 1.0 if feedback_type == "good" else 0.0

        # Update intent performance
        self.intent_performance[intent]["total"] += 1
        if feedback_type == "good":
            self.intent_performance[intent]["good"] += 1
        else:
            self.intent_performance[intent]["bad"] += 1

        # Update user profile satisfaction score
        if self.memory_store and user_id:
            profile = self.memory_store.user_profiles.get(user_id)
            if profile:
                old_score = profile.get("feedback_score", 0.5)
                # Exponential moving average
                new_score = old_score * 0.8 + (1.0 if feedback_type == "good" else 0.0) * 0.2
                profile["feedback_score"] = round(new_score, 3)

        # If bad feedback, add to admin review queue
        if feedback_type == "bad":
            self._add_to_admin_queue(entry, reason="negative_feedback")

        # Persist state periodically
        if len(self.feedback_log) % 10 == 0:
            self._save_state()

        return entry

    # =====================================================
    # MISTAKE DETECTION
    # =====================================================
    def check_for_rephrase(self, user_id, current_intent, current_message, session_turns):
        """
        Detect if user is rephrasing a question (= AI gave bad answer).
        
        Signals:
        1. Same intent asked twice in a row
        2. User says "no", "not that", "I meant" 
        3. Very similar query within same session
        
        Returns: {"is_rephrase": bool, "reason": str}
        """
        if not session_turns or len(session_turns) < 1:
            return {"is_rephrase": False}

        message_lower = current_message.lower()
        last_turn = session_turns[-1]

        # Signal 1: Explicit correction phrases
        correction_phrases = [
            "no ", "not that", "i meant", "i mean", "that's not",
            "wrong", "incorrect", "i was asking", "let me rephrase",
            "actually i want", "no i want", "that's not what"
        ]
        if any(phrase in message_lower for phrase in correction_phrases):
            self._add_to_admin_queue({
                "user_id": user_id,
                "message": current_message,
                "previous_message": last_turn.get("user_message"),
                "intent": current_intent,
                "timestamp": datetime.now().isoformat()
            }, reason="user_correction")
            return {"is_rephrase": True, "reason": "explicit_correction"}

        # Signal 2: Same intent back-to-back (user not satisfied)
        if last_turn.get("intent") == current_intent and current_intent not in ["greeting", "help"]:
            # Check if it's genuinely a new question or a rephrase
            # Simple heuristic: if both messages are about the same thing
            return {"is_rephrase": True, "reason": "repeated_intent"}

        # Signal 3: Very short follow-up after a response (often frustration)
        if len(current_message.split()) <= 3 and last_turn.get("intent") == current_intent:
            return {"is_rephrase": True, "reason": "short_retry"}

        return {"is_rephrase": False}

    # =====================================================
    # ADMIN REVIEW QUEUE
    # =====================================================
    def _add_to_admin_queue(self, entry, reason):
        """Add an item to admin review queue"""
        queue_item = {
            "id": f"review_{int(time.time() * 1000)}",
            "reason": reason,
            "status": "pending",  # pending, reviewed, resolved
            "created_at": datetime.now().isoformat(),
            **entry
        }
        self.admin_queue.append(queue_item)
        
        # Keep queue manageable (max 500 items)
        if len(self.admin_queue) > 500:
            # Remove oldest resolved items
            self.admin_queue = [
                item for item in self.admin_queue 
                if item["status"] == "pending"
            ][-500:]

    def get_admin_queue(self, status="pending", limit=50):
        """Get items in admin review queue"""
        filtered = [
            item for item in self.admin_queue 
            if item.get("status") == status
        ]
        return sorted(filtered, key=lambda x: x.get("created_at", ""), reverse=True)[:limit]

    def resolve_admin_item(self, item_id, action, admin_note=None):
        """
        Resolve an admin queue item.
        
        Actions:
        - "approve_tip": Add to approved knowledge
        - "dismiss": Mark as resolved, no action
        - "improve": Flag for knowledge base improvement
        """
        for item in self.admin_queue:
            if item.get("id") == item_id:
                item["status"] = "resolved"
                item["action"] = action
                item["admin_note"] = admin_note
                item["resolved_at"] = datetime.now().isoformat()
                return item
        return None

    # =====================================================
    # QUALITY ANALYTICS
    # =====================================================
    def get_intent_performance(self):
        """Get performance breakdown by intent"""
        report = {}
        for intent, stats in self.intent_performance.items():
            total = stats["total"]
            if total > 0:
                report[intent] = {
                    "total_responses": total,
                    "positive": stats["good"],
                    "negative": stats["bad"],
                    "satisfaction_rate": round(stats["good"] / total, 2)
                }
        
        # Sort by worst performing
        return dict(sorted(report.items(), key=lambda x: x[1].get("satisfaction_rate", 1.0)))

    def get_weak_areas(self, threshold=0.5):
        """
        Identify intents/areas where AI is performing poorly.
        Returns intents with satisfaction below threshold.
        """
        weak = []
        for intent, stats in self.intent_performance.items():
            total = stats["total"]
            if total >= 3:  # Need minimum samples
                rate = stats["good"] / total
                if rate < threshold:
                    weak.append({
                        "intent": intent,
                        "satisfaction_rate": round(rate, 2),
                        "total_feedback": total,
                        "action_needed": "Review knowledge base for this intent"
                    })
        return sorted(weak, key=lambda x: x["satisfaction_rate"])

    def get_overall_stats(self):
        """Get overall feedback statistics"""
        total = len(self.feedback_log)
        if total == 0:
            return {"total_feedback": 0, "satisfaction_rate": "N/A"}

        good = sum(1 for f in self.feedback_log if f.get("feedback") == "good")
        
        return {
            "total_feedback": total,
            "positive": good,
            "negative": total - good,
            "satisfaction_rate": round(good / total, 2),
            "admin_queue_pending": len([q for q in self.admin_queue if q.get("status") == "pending"]),
            "weak_intents": len(self.get_weak_areas())
        }

    # =====================================================
    # COMMUNITY TIPS PIPELINE
    # =====================================================
    def submit_tip(self, user_id, user_name, message, detected_intent, detected_area):
        """
        User message contains a tip/suggestion.
        Add to admin queue for review before adding to knowledge.
        """
        tip_keywords = [
            'is best', 'is amazing', 'is great', 'recommend', 'you should try',
            'my favorite', 'hidden gem', 'locals go to', 'best place for',
            'i suggest', 'try this', 'must visit', 'should visit',
            'best food', 'best chai', 'best temple'
        ]

        message_lower = message.lower()
        if not any(kw in message_lower for kw in tip_keywords):
            return None

        tip_item = {
            "user_id": user_id,
            "user_name": user_name or "Anonymous",
            "message": message,
            "intent": detected_intent,
            "area": detected_area,
            "timestamp": datetime.now().isoformat()
        }

        self._add_to_admin_queue(tip_item, reason="community_tip")
        return tip_item

    # =====================================================
    # PERSISTENCE
    # =====================================================
    def _save_state(self):
        """Save feedback state to disk"""
        state = {
            "feedback_log": self.feedback_log[-1000:],  # Keep last 1000
            "admin_queue": self.admin_queue[-500:],
            "intent_performance": dict(self.intent_performance),
            "knowledge_quality": self.knowledge_quality
        }
        try:
            path = os.path.join(FEEDBACK_DIR, "feedback_state.json")
            with open(path, "w") as f:
                json.dump(state, f, default=str)
        except Exception as e:
            print(f"⚠️ Could not save feedback state: {e}")

    def _load_state(self):
        """Load feedback state from disk"""
        path = os.path.join(FEEDBACK_DIR, "feedback_state.json")
        if not os.path.exists(path):
            return
        try:
            with open(path, "r") as f:
                state = json.load(f)
            self.feedback_log = state.get("feedback_log", [])
            self.admin_queue = state.get("admin_queue", [])
            self.knowledge_quality = state.get("knowledge_quality", {})
            
            # Rebuild intent_performance
            loaded = state.get("intent_performance", {})
            for intent, stats in loaded.items():
                self.intent_performance[intent] = stats
        except Exception as e:
            print(f"⚠️ Could not load feedback state: {e}")