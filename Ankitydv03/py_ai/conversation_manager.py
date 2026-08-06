# =====================================================
# PLATOPY CONVERSATION MANAGER - Phase 1
# =====================================================
# Handles:
# 1. Session-based conversation history (multi-turn)
# 2. Context window management (last N turns)
# 3. Follow-up detection ("what about near Lanka?")
# 4. Conversation summarization for long sessions
# =====================================================

import re
import time
from datetime import datetime, timedelta
from collections import defaultdict


class ConversationManager:
    """
    Manages conversation sessions so the AI remembers
    what was said earlier in the same chat.
    """

    def __init__(self, max_turns=10, session_timeout_minutes=30):
        """
        Args:
            max_turns: Max conversation turns to keep in context
            session_timeout_minutes: Session expires after this many minutes of inactivity
        """
        self.sessions = {}  # {session_id: SessionData}
        self.max_turns = max_turns
        self.session_timeout = timedelta(minutes=session_timeout_minutes)

        print(f"💬 Conversation Manager initialized (max_turns={max_turns}, timeout={session_timeout_minutes}min)")

    # =====================================================
    # SESSION MANAGEMENT
    # =====================================================
    def get_or_create_session(self, session_id, user_id=None):
        """Get existing session or create new one"""
        # Clean expired sessions periodically
        self._cleanup_expired()

        if session_id in self.sessions:
            session = self.sessions[session_id]
            session["last_active"] = datetime.now()
            return session

        session = {
            "session_id": session_id,
            "user_id": user_id,
            "created_at": datetime.now(),
            "last_active": datetime.now(),
            "turns": [],           # [{role, message, intent, area, timestamp}]
            "current_topic": None,  # Track what we're talking about
            "current_area": None,   # Track location context
            "mentioned_places": [], # Places mentioned in this session
            "follow_up_count": 0    # How many follow-ups in a row
        }
        self.sessions[session_id] = session
        return session

    def add_turn(self, session_id, user_message, ai_response, intent, detected_area=None, 
                 places_mentioned=None, user_id=None):
        """Add a conversation turn to the session"""
        session = self.get_or_create_session(session_id, user_id)

        turn = {
            "role": "exchange",
            "user_message": user_message,
            "ai_response": ai_response[:500],  # Truncate for memory
            "intent": intent,
            "area": detected_area,
            "places": places_mentioned or [],
            "timestamp": datetime.now().isoformat()
        }

        session["turns"].append(turn)

        # Keep only last N turns
        if len(session["turns"]) > self.max_turns:
            session["turns"] = session["turns"][-self.max_turns:]

        # Update session context
        if intent and intent != "greeting":
            session["current_topic"] = intent
        if detected_area:
            session["current_area"] = detected_area
        if places_mentioned:
            session["mentioned_places"].extend(places_mentioned)
            session["mentioned_places"] = session["mentioned_places"][-20:]  # Keep last 20

        return session

    # =====================================================
    # CONTEXT RETRIEVAL
    # =====================================================
    def get_context(self, session_id):
        """
        Get conversation context for response generation.
        Returns a dict with everything the AI needs to know about this session.
        """
        session = self.sessions.get(session_id)
        if not session or not session["turns"]:
            return None

        return {
            "turn_count": len(session["turns"]),
            "current_topic": session.get("current_topic"),
            "current_area": session.get("current_area"),
            "recent_turns": session["turns"][-3:],  # Last 3 exchanges
            "mentioned_places": list(set(session.get("mentioned_places", []))),
            "is_follow_up": self._is_follow_up(session),
            "session_duration_mins": (datetime.now() - session["created_at"]).total_seconds() / 60
        }

    def get_context_summary(self, session_id):
        """
        Get a text summary of the conversation so far.
        Useful for injecting into prompts if you add an LLM later.
        """
        session = self.sessions.get(session_id)
        if not session or not session["turns"]:
            return ""

        summary_parts = []

        if session.get("current_topic"):
            summary_parts.append(f"Current topic: {session['current_topic']}")
        if session.get("current_area"):
            summary_parts.append(f"Discussing area: {session['current_area']}")
        
        # Last 3 queries
        recent = session["turns"][-3:]
        for turn in recent:
            summary_parts.append(f"User asked about: {turn['user_message'][:80]}")

        return " | ".join(summary_parts)

    # =====================================================
    # FOLLOW-UP DETECTION
    # =====================================================
    def _is_follow_up(self, session):
        """Detect if current message is a follow-up to previous"""
        if len(session["turns"]) < 2:
            return False
        return True  # Any message after the first is potentially a follow-up

    def detect_follow_up_intent(self, session_id, message):
        """
        Detect if the message is a follow-up and resolve references.
        
        Examples:
        - "what about near Lanka?" → uses previous intent + new area
        - "any cheaper options?" → same intent, add budget filter  
        - "tell me more about the first one" → reference to previous results
        - "and for tea?" → same area, different intent
        
        Returns: {is_follow_up, resolved_intent, resolved_area, modifier}
        """
        session = self.sessions.get(session_id)
        if not session or not session["turns"]:
            return {"is_follow_up": False}

        message_lower = message.lower().strip()
        last_turn = session["turns"][-1]

        result = {
            "is_follow_up": False,
            "resolved_intent": None,
            "resolved_area": None,
            "modifier": None,
            "reference_type": None
        }

        # Pattern 1: "what about [area]?" / "and near [area]?"
        area_follow_up = re.search(
            r'(?:what about|how about|and (?:near|in|around)|near|in)\s+(\w+)',
            message_lower
        )
        if area_follow_up and last_turn.get("intent"):
            result["is_follow_up"] = True
            result["resolved_intent"] = last_turn["intent"]
            result["resolved_area"] = area_follow_up.group(1)
            result["reference_type"] = "area_change"
            return result

        # Pattern 2: "any cheaper/budget options?" / "something more expensive?"
        budget_words = ["cheap", "budget", "affordable", "expensive", "premium", "free"]
        if any(w in message_lower for w in budget_words) and last_turn.get("intent"):
            result["is_follow_up"] = True
            result["resolved_intent"] = last_turn["intent"]
            result["resolved_area"] = last_turn.get("area") or session.get("current_area")
            result["modifier"] = "budget_filter"
            result["reference_type"] = "modifier"
            return result

        # Pattern 3: "tell me more" / "more details" / "first one" / "second one"
        more_patterns = [
            r'(?:tell me|know) more',
            r'more (?:details|info|about)',
            r'(?:first|second|third|1st|2nd|3rd) (?:one|place|option)',
            r'what about (?:it|that|this)',
            r'expand on'
        ]
        for pattern in more_patterns:
            if re.search(pattern, message_lower):
                result["is_follow_up"] = True
                result["resolved_intent"] = last_turn["intent"]
                result["resolved_area"] = last_turn.get("area") or session.get("current_area")
                result["reference_type"] = "detail_request"
                return result

        # Pattern 4: "and for tea?" / "what about temples?"
        # Short message that changes topic but keeps area
        if len(message_lower.split()) <= 5 and session.get("current_area"):
            topic_words = {
                "tea": "tea_recommendation", "chai": "tea_recommendation",
                "food": "food_recommendation", "eat": "food_recommendation",
                "temple": "temple_recommendation", "mandir": "temple_recommendation",
                "photo": "photo_spot", "instagram": "photo_spot",
                "scenic": "scenic_location", "peaceful": "scenic_location"
            }
            for word, intent in topic_words.items():
                if word in message_lower:
                    result["is_follow_up"] = True
                    result["resolved_intent"] = intent
                    result["resolved_area"] = session.get("current_area")
                    result["reference_type"] = "topic_change"
                    return result

        # Pattern 5: Pronouns without context ("is it open now?", "how to reach there?")
        pronoun_patterns = [r'\b(?:it|there|that place|this place)\b']
        for pattern in pronoun_patterns:
            if re.search(pattern, message_lower) and session.get("mentioned_places"):
                result["is_follow_up"] = True
                result["resolved_intent"] = last_turn.get("intent")
                result["resolved_area"] = last_turn.get("area") or session.get("current_area")
                result["reference_type"] = "pronoun_reference"
                return result

        return result

    # =====================================================
    # CLEANUP
    # =====================================================
    def _cleanup_expired(self):
        """Remove sessions that have been inactive too long"""
        now = datetime.now()
        expired = [
            sid for sid, session in self.sessions.items()
            if now - session["last_active"] > self.session_timeout
        ]
        for sid in expired:
            del self.sessions[sid]

    def get_stats(self):
        """Get conversation manager stats"""
        return {
            "active_sessions": len(self.sessions),
            "max_turns_per_session": self.max_turns,
            "session_timeout_mins": self.session_timeout.total_seconds() / 60
        }