# =====================================================
# PLATOPY MEMORY STORE - Phase 1
# =====================================================
# ChromaDB-based persistent memory for:
# 1. User preference tracking (what they like/dislike)
# 2. Conversation embeddings (semantic search over past chats)
# 3. Knowledge growth (approved tips become searchable)
# =====================================================

import chromadb
from chromadb.config import Settings
import json
import os
import time
from datetime import datetime, timedelta
from collections import defaultdict

# =====================================================
# PERSISTENT DIRECTORY (works on HF Spaces)
# =====================================================
CHROMA_DIR = os.getenv("CHROMA_PERSIST_DIR", "/tmp/platopy_chroma")


class MemoryStore:
    """
    Central memory system for Platopy AI.
    
    Collections:
    - user_memories: Per-user preferences, favorite areas, past queries
    - conversation_log: All Q&A pairs with embeddings (searchable)
    - approved_knowledge: Admin-approved tips that become part of AI knowledge
    """

    def __init__(self):
        print("🧠 Initializing ChromaDB Memory Store...")
        
        os.makedirs(CHROMA_DIR, exist_ok=True)
        
        self.client = chromadb.PersistentClient(
            path=CHROMA_DIR,
            settings=Settings(anonymized_telemetry=False)
        )

        # Collection 1: Conversation logs (searchable by semantic similarity)
        self.conversations = self.client.get_or_create_collection(
            name="conversation_log",
            metadata={"description": "All user conversations for context retrieval"}
        )

        # Collection 2: Approved knowledge (admin-approved tips become searchable)
        self.approved_knowledge = self.client.get_or_create_collection(
            name="approved_knowledge",
            metadata={"description": "Admin-approved community tips"}
        )

        # In-memory user profiles (lightweight, fast access)
        # Structure: { user_id: UserProfile }
        self.user_profiles = {}
        
        # Load existing profiles from ChromaDB metadata
        self._load_user_profiles()

        print(f"✅ Memory Store initialized:")
        print(f"   📝 Conversations stored: {self.conversations.count()}")
        print(f"   📚 Approved knowledge: {self.approved_knowledge.count()}")
        print(f"   👤 User profiles loaded: {len(self.user_profiles)}")

    # =====================================================
    # USER PROFILE MANAGEMENT
    # =====================================================
    def get_or_create_profile(self, user_id, user_name=None):
        """Get existing profile or create new one"""
        if user_id in self.user_profiles:
            profile = self.user_profiles[user_id]
            if user_name and not profile.get("name"):
                profile["name"] = user_name
            return profile

        profile = {
            "user_id": user_id,
            "name": user_name or "Anonymous",
            "created_at": datetime.now().isoformat(),
            "total_queries": 0,
            "intent_counts": {},        # {"food_recommendation": 5, "temple": 3}
            "area_counts": {},           # {"lanka": 4, "assi": 2}
            "liked_places": [],          # place_ids they upvoted/saved
            "disliked_intents": [],      # intents where they gave thumbs down
            "preferred_categories": [],  # computed top categories
            "preferred_areas": [],       # computed top areas
            "last_queries": [],          # last 10 queries for context
            "feedback_score": 0.5,       # rolling satisfaction (0-1)
            "last_active": datetime.now().isoformat()
        }
        self.user_profiles[user_id] = profile
        return profile

    def update_profile_from_query(self, user_id, message, intent, detected_area=None, user_name=None):
        """Update user profile after every query"""
        profile = self.get_or_create_profile(user_id, user_name)

        # Update query count
        profile["total_queries"] += 1
        profile["last_active"] = datetime.now().isoformat()

        # Track intent preferences
        profile["intent_counts"][intent] = profile["intent_counts"].get(intent, 0) + 1

        # Track area preferences
        if detected_area:
            profile["area_counts"][detected_area] = profile["area_counts"].get(detected_area, 0) + 1

        # Keep last 10 queries
        profile["last_queries"].append({
            "message": message,
            "intent": intent,
            "area": detected_area,
            "timestamp": datetime.now().isoformat()
        })
        profile["last_queries"] = profile["last_queries"][-10:]

        # Recompute preferences
        profile["preferred_categories"] = self._top_n_keys(profile["intent_counts"], 3)
        profile["preferred_areas"] = self._top_n_keys(profile["area_counts"], 3)

        return profile

    def _top_n_keys(self, d, n=3):
        """Get top N keys from a count dict"""
        return [k for k, v in sorted(d.items(), key=lambda x: x[1], reverse=True)[:n]]

    def _load_user_profiles(self):
        """Load user profiles from a local JSON file (lightweight persistence)"""
        profile_path = os.path.join(CHROMA_DIR, "user_profiles.json")
        if os.path.exists(profile_path):
            try:
                with open(profile_path, "r") as f:
                    self.user_profiles = json.load(f)
            except Exception as e:
                print(f"⚠️ Could not load profiles: {e}")
                self.user_profiles = {}

    def save_profiles(self):
        """Persist user profiles to disk"""
        profile_path = os.path.join(CHROMA_DIR, "user_profiles.json")
        try:
            with open(profile_path, "w") as f:
                json.dump(self.user_profiles, f, default=str)
        except Exception as e:
            print(f"⚠️ Could not save profiles: {e}")

    # =====================================================
    # CONVERSATION MEMORY
    # =====================================================
    def store_conversation(self, user_id, message, response, intent, confidence,
                           detected_area=None, source=None, feedback=None):
        """
        Store a conversation turn in ChromaDB for future retrieval.
        The message+response pair is embedded for semantic search.
        """
        doc_id = f"{user_id}_{int(time.time() * 1000)}"

        # Combine Q&A for richer embedding
        combined_text = f"User asked: {message}\nAI answered about: {intent}"
        if detected_area:
            combined_text += f" in {detected_area}"

        metadata = {
            "user_id": user_id,
            "message": message[:500],       # Truncate for metadata limits
            "response": response[:1000],
            "intent": intent,
            "confidence": float(confidence),
            "area": detected_area or "",
            "source": source or "unknown",
            "feedback": feedback or "none",  # Will be updated later
            "timestamp": datetime.now().isoformat()
        }

        self.conversations.add(
            documents=[combined_text],
            metadatas=[metadata],
            ids=[doc_id]
        )

        return doc_id

    def get_relevant_context(self, user_id, current_message, n_results=3):
        """
        Retrieve past conversations relevant to the current query.
        Used to give the AI context about what this user has asked before.
        """
        try:
            results = self.conversations.query(
                query_texts=[current_message],
                n_results=n_results,
                where={"user_id": user_id}
            )

            if not results or not results["documents"] or not results["documents"][0]:
                return []

            context = []
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i]
                distance = results["distances"][0][i] if results.get("distances") else None
                context.append({
                    "past_query": meta.get("message", ""),
                    "past_intent": meta.get("intent", ""),
                    "past_area": meta.get("area", ""),
                    "relevance": 1.0 - (distance or 0.5),  # Convert distance to similarity
                    "timestamp": meta.get("timestamp", "")
                })

            return context

        except Exception as e:
            print(f"⚠️ Context retrieval error: {e}")
            return []

    def get_user_history_summary(self, user_id):
        """Get a summary of what this user typically asks about"""
        profile = self.user_profiles.get(user_id)
        if not profile:
            return None

        return {
            "name": profile.get("name"),
            "total_queries": profile.get("total_queries", 0),
            "top_interests": profile.get("preferred_categories", []),
            "frequent_areas": profile.get("preferred_areas", []),
            "satisfaction": profile.get("feedback_score", 0.5),
            "last_queries": [q["message"] for q in profile.get("last_queries", [])[-3:]]
        }

    # =====================================================
    # APPROVED KNOWLEDGE (Admin-approved tips)
    # =====================================================
    def add_approved_knowledge(self, tip_text, category, area=None, source_user=None):
        """
        Add admin-approved tip to searchable knowledge.
        This is how the AI 'learns' new information.
        """
        doc_id = f"tip_{int(time.time() * 1000)}"

        metadata = {
            "category": category,
            "area": area or "general",
            "source_user": source_user or "admin",
            "approved_at": datetime.now().isoformat(),
            "type": "community_tip"
        }

        self.approved_knowledge.add(
            documents=[tip_text],
            metadatas=[metadata],
            ids=[doc_id]
        )

        print(f"📚 New knowledge added: {tip_text[:60]}...")
        return doc_id

    def search_approved_knowledge(self, query, n_results=3, category=None):
        """Search through approved community knowledge"""
        try:
            where_filter = None
            if category:
                where_filter = {"category": category}

            results = self.approved_knowledge.query(
                query_texts=[query],
                n_results=n_results,
                where=where_filter
            )

            if not results or not results["documents"] or not results["documents"][0]:
                return []

            tips = []
            for i, doc in enumerate(results["documents"][0]):
                meta = results["metadatas"][0][i]
                distance = results["distances"][0][i] if results.get("distances") else 1.0
                tips.append({
                    "text": doc,
                    "category": meta.get("category", ""),
                    "area": meta.get("area", ""),
                    "relevance": 1.0 - distance,
                    "source": meta.get("source_user", "")
                })

            return tips

        except Exception as e:
            print(f"⚠️ Knowledge search error: {e}")
            return []

    # =====================================================
    # STATS
    # =====================================================
    def get_stats(self):
        """Get memory system statistics"""
        return {
            "total_conversations": self.conversations.count(),
            "total_approved_knowledge": self.approved_knowledge.count(),
            "total_user_profiles": len(self.user_profiles),
            "storage_path": CHROMA_DIR
        }