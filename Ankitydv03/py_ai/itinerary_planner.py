# =====================================================
# PLATOPY - Itinerary Planner
# Multi-turn conversational itinerary builder
# =====================================================
# Flow:
#   1. User asks to plan itinerary
#   2. AI asks 5 preference questions one by one (skippable)
#   3. AI builds itinerary from preferences + real gems
#   4. AI asks if it suits their vibe
#   5. User can request changes → AI refines
#
# State is stored per session in the planner.
# =====================================================

import re
import time


class ItineraryPlanner:
    """
    Manages multi-turn itinerary planning conversations.
    Tracks state per session, collects preferences, handles refinement.
    """

    # The 5 questions asked one by one
    QUESTIONS = [
        {
            'key': 'food',
            'question': "Let's plan your perfect day in Varanasi! 🗺️\n\nFirst — what kind of food are you in the mood for? Spicy, sweet, street food, or should I just go with local favorites? (You can say 'skip' anytime to move on)"
        },
        {
            'key': 'crowd',
            'question': "Got it! 🍽️\n\nNext — do you prefer lively busy spots, quieter peaceful places, or should I just pick the best regardless of crowd?"
        },
        {
            'key': 'temple',
            'question': "Perfect. 🛕\n\nFor temples — do you want the famous popular ones, or hidden old-vibe temples with fewer tourists?"
        },
        {
            'key': 'extras',
            'question': "Almost there! ✨\n\nWant me to include anything specific? Like waterparks, malls, shopping spots, ghats, or anything particular you have in mind?"
        },
        {
            'key': 'notes',
            'question': "Last one! 📝\n\nAnything else I should keep in mind while planning? (budget, timing, mobility, who you're traveling with, etc.) — or just say 'no' and I'll build your itinerary!"
        }
    ]

    # Keywords that trigger itinerary planning
    TRIGGER_KEYWORDS = [
        'plan my', 'plan a', 'itinerary', 'plan my trip', 'plan my day',
        'one day', '1 day', '2 day', 'two day', 'plan for', 'day trip',
        'what to do', 'things to do', 'full day', 'half day', 'schedule',
        'plan me', 'make a plan', 'trip plan', 'day plan'
    ]

    # Skip words
    SKIP_WORDS = ['skip', 'next', 'no preference', 'anything', 'whatever',
                  'you decide', 'your choice', 'dont care', "don't care", 'any',
                  'no', 'nah', 'nope', 'nothing', 'none', 'na']

    # Refinement trigger words
    REFINE_WORDS = ['change', 'replace', 'different', 'swap', 'instead',
                    'not this', 'other', 'another', 'redo', 'modify', 'update',
                    'more', 'less', 'add', 'remove']

    # Approval words (itinerary is good)
    APPROVE_WORDS = ['perfect', 'great', 'good', 'love it', 'looks good',
                     'thats good', "that's good", 'suits', 'nice', 'awesome',
                     'thanks', 'thank you', 'ok', 'okay', 'cool', 'yes']

    def __init__(self):
        # session_id → planning state
        self.sessions = {}

    def is_planning_trigger(self, message):
        """Check if the message wants to start itinerary planning"""
        msg_lower = message.lower()
        return any(kw in msg_lower for kw in self.TRIGGER_KEYWORDS)

    def is_in_planning(self, session_id):
        """Check if a session is currently in planning mode"""
        return session_id in self.sessions and \
               self.sessions[session_id].get('state') not in [None, 'done']

    def get_state(self, session_id):
        """Get current planning state"""
        return self.sessions.get(session_id, {}).get('state')

    def start_planning(self, session_id, message):
        """
        Begin the planning flow. Returns the first question.
        """
        self.sessions[session_id] = {
            'state': 'asking',
            'current_q': 0,
            'preferences': {},
            'started_at': time.time(),
            'last_itinerary': None
        }
        return self.QUESTIONS[0]['question']

    def handle_answer(self, session_id, message):
        """
        Process a user's answer during planning.

        Returns a dict:
          {
            'action': 'ask_next' | 'build_itinerary' | 'not_planning',
            'question': str (if ask_next),
            'preferences': dict (if build_itinerary)
          }
        """
        if session_id not in self.sessions:
            return {'action': 'not_planning'}

        session = self.sessions[session_id]

        if session['state'] != 'asking':
            return {'action': 'not_planning'}

        current_q = session['current_q']
        msg_lower = message.lower().strip().rstrip('.!?')

        # Save the answer (unless it's a skip)
        # Use exact word match for short skip words (avoids "not" matching "no"),
        # substring match only for multi-word skip phrases
        msg_words = set(msg_lower.split())
        is_skip = False
        if len(msg_lower) < 20:
            for sw in self.SKIP_WORDS:
                if ' ' in sw:
                    # Multi-word phrase — substring match is fine
                    if sw in msg_lower:
                        is_skip = True
                        break
                else:
                    # Single word — must match a whole word, not a substring
                    if sw in msg_words:
                        is_skip = True
                        break

        q_key = self.QUESTIONS[current_q]['key']

        if not is_skip:
            session['preferences'][q_key] = message.strip()
        else:
            session['preferences'][q_key] = None  # explicitly skipped

        # Move to next question
        session['current_q'] += 1

        # More questions left?
        if session['current_q'] < len(self.QUESTIONS):
            next_q = self.QUESTIONS[session['current_q']]['question']
            return {'action': 'ask_next', 'question': next_q}
        else:
            # All questions answered — build itinerary
            session['state'] = 'built'
            return {
                'action': 'build_itinerary',
                'preferences': session['preferences']
            }

    # Negation words that, when preceding a refine word, mean "no change wanted"
    NEGATION_WORDS = ['no', 'not', "don't", 'dont', 'nah', 'never', 'none']

    def is_refinement(self, session_id, message):
        """
        Check if user is asking to refine an existing itinerary.
        Only valid if an itinerary was already built.
        "no change" / "not different" should NOT count as refinement —
        those mean the user is happy, not requesting a change.
        """
        if session_id not in self.sessions:
            return False
        session = self.sessions[session_id]
        if session.get('state') != 'built':
            return False
        msg_lower = message.lower().strip()
        words = msg_lower.split()

        for rw in self.REFINE_WORDS:
            if rw in msg_lower:
                # Check if a negation word appears right before this refine word
                rw_pos = msg_lower.find(rw)
                preceding_text = msg_lower[:rw_pos].strip()
                preceding_words = preceding_text.split()
                if preceding_words and preceding_words[-1] in self.NEGATION_WORDS:
                    continue  # "no change" — skip, not a real refinement trigger
                return True
        return False

    def is_approval(self, session_id, message):
        """Check if user approves the itinerary (ends planning)"""
        if session_id not in self.sessions:
            return False
        session = self.sessions[session_id]
        if session.get('state') != 'built':
            return False
        msg_lower = message.lower().strip()
        if len(msg_lower) < 30:
            # Direct approval words
            if any(aw in msg_lower for aw in self.APPROVE_WORDS):
                return True
            # Negated-refine phrases like "no change", "not different" count as approval
            words = msg_lower.split()
            for rw in self.REFINE_WORDS:
                if rw in msg_lower:
                    rw_pos = msg_lower.find(rw)
                    preceding_words = msg_lower[:rw_pos].strip().split()
                    if preceding_words and preceding_words[-1] in self.NEGATION_WORDS:
                        return True
        return False

    def handle_refinement(self, session_id, message):
        """
        Process a refinement request.
        Returns the preferences + the refinement instruction.
        """
        session = self.sessions.get(session_id, {})
        preferences = session.get('preferences', {})
        return {
            'preferences': preferences,
            'refinement': message.strip(),
            'last_itinerary': session.get('last_itinerary')
        }

    def save_itinerary(self, session_id, itinerary_text):
        """Store the built itinerary for refinement context"""
        if session_id in self.sessions:
            self.sessions[session_id]['last_itinerary'] = itinerary_text

    def end_planning(self, session_id):
        """Mark planning as done"""
        if session_id in self.sessions:
            self.sessions[session_id]['state'] = 'done'

    def get_preferences(self, session_id):
        """Get collected preferences for a session"""
        return self.sessions.get(session_id, {}).get('preferences', {})

    def cleanup_old_sessions(self, max_age_seconds=1800):
        """Remove planning sessions older than 30 min"""
        now = time.time()
        expired = [
            sid for sid, s in self.sessions.items()
            if now - s.get('started_at', now) > max_age_seconds
        ]
        for sid in expired:
            del self.sessions[sid]