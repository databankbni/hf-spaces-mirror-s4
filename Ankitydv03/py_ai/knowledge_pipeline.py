# =====================================================
# PLATOPY PHASE 3 - Knowledge Growth Pipeline
# =====================================================
# Features:
# - Supabase persistence (survives HF restarts)
# - Auto-extract knowledge from high-rated conversations
# - Pattern mining (trending topics, knowledge gaps)
# - Quality scoring based on feedback
# - Sync ChromaDB ↔ Supabase
# =====================================================

import os
import json
import time
import threading
from datetime import datetime, timedelta
from collections import Counter

# Supabase client
SUPABASE_URL = os.environ.get('SUPABASE_URL', '')
SUPABASE_KEY = os.environ.get('SUPABASE_KEY', '')

class KnowledgePipeline:
    """
    Phase 3: Knowledge Growth
    
    Responsibilities:
    1. Persist conversations/knowledge to Supabase
    2. Auto-extract knowledge from good conversations
    3. Detect knowledge gaps (unanswered queries)
    4. Track trending topics
    5. Quality-score knowledge entries
    6. Sync on startup (Supabase → ChromaDB)
    """
    
    def __init__(self, memory_store=None, feedback_system=None):
        self.memory = memory_store
        self.feedback = feedback_system
        self.supabase_available = bool(SUPABASE_URL and SUPABASE_KEY)
        self._sync_lock = threading.Lock()
        
        if self.supabase_available:
            print("✅ Knowledge Pipeline: Supabase connected")
        else:
            print("⚠️ Knowledge Pipeline: No Supabase credentials, running in-memory only")
        
        # Track knowledge gaps in memory
        self.knowledge_gaps = {}  # query_pattern → count
        self.trending_topics = Counter()
        
        # Auto-extraction thresholds
        self.MIN_POSITIVE_FEEDBACK = 2  # Min thumbs-up before auto-extract
        self.MIN_CONFIDENCE = 0.7
        self.EXTRACTION_KEYWORDS = [
            'try', 'recommend', 'best', 'amazing', 'hidden', 'secret',
            'local', 'favorite', 'must visit', 'worth', 'famous for',
            'known for', 'special', 'unique', 'authentic'
        ]
    
    # =========================================
    # SUPABASE HELPERS
    # =========================================
    def _supabase_request(self, method, endpoint, data=None, params=None):
        """Make authenticated request to Supabase REST API"""
        if not self.supabase_available:
            return None
        
        import urllib.request
        import urllib.parse
        import urllib.error
        
        url = f"{SUPABASE_URL}/rest/v1/{endpoint}"
        if params:
            url += '?' + urllib.parse.urlencode(params)
        
        headers = {
            'apikey': SUPABASE_KEY,
            'Authorization': f'Bearer {SUPABASE_KEY}',
            'Content-Type': 'application/json',
            'Prefer': 'return=representation'
        }
        
        body = json.dumps(data).encode() if data else None
        
        try:
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            with urllib.request.urlopen(req, timeout=10) as resp:
                response_data = resp.read().decode()
                return json.loads(response_data) if response_data else []
        except urllib.error.HTTPError as e:
            if e.code == 404:
                # Table doesn't exist yet (Phase 3 tables not created) — skip silently
                return None
            print(f"⚠️ Supabase {method} {endpoint} error: {e}")
            return None
        except Exception as e:
            print(f"⚠️ Supabase {method} {endpoint} error: {e}")
            return None
    
    # =========================================
    # 1. PERSIST CONVERSATION TO SUPABASE
    # =========================================
    def persist_conversation(self, conversation_id, user_id, user_name, 
                             message, response, intent, confidence,
                             detected_area, source, response_time_ms=None,
                             is_follow_up=False):
        """Store conversation in Supabase for persistence"""
        
        # Track trending topics
        if intent and intent != 'greeting':
            self.trending_topics[intent] += 1
            if detected_area:
                self.trending_topics[f"{intent}:{detected_area}"] += 1
        
        if not self.supabase_available:
            return None
        
        try:
            data = {
                'conversation_id': conversation_id,
                'user_id': str(user_id) if user_id else 'anonymous',
                'user_name': user_name,
                'message': message,
                'response': response[:2000] if response else None,  # Truncate
                'intent': intent,
                'confidence': confidence,
                'detected_area': detected_area,
                'source': source,
                'response_time_ms': response_time_ms,
                'is_follow_up': is_follow_up
            }
            
            result = self._supabase_request('POST', 'ai_conversations', data)
            return result
        except Exception as e:
            print(f"⚠️ Persist conversation error: {e}")
            return None
    
    # =========================================
    # 2. PERSIST USER PROFILE
    # =========================================
    def persist_user_profile(self, user_id, profile_data):
        """Sync user profile to Supabase"""
        if not self.supabase_available or not user_id or user_id == 'anonymous':
            return None
        
        try:
            data = {
                'user_id': str(user_id),
                'user_name': profile_data.get('user_name'),
                'total_queries': profile_data.get('total_queries', 0),
                'top_intents': json.dumps(profile_data.get('intent_counts', {})),
                'top_areas': json.dumps(profile_data.get('area_counts', {})),
                'satisfaction_score': profile_data.get('satisfaction_score', 0.5),
                'last_query_at': datetime.utcnow().isoformat(),
                'updated_at': datetime.utcnow().isoformat()
            }
            
            # Upsert (insert or update)
            result = self._supabase_request(
                'POST', 'ai_user_profiles',
                data,
                params={'on_conflict': 'user_id'}
            )
            return result
        except Exception as e:
            print(f"⚠️ Persist profile error: {e}")
            return None
    
    # =========================================
    # 3. AUTO-EXTRACT KNOWLEDGE
    # =========================================
    def auto_extract_knowledge(self, conversation_id, message, response, 
                                intent, detected_area, feedback_type=None):
        """
        Auto-extract knowledge from conversations that get good feedback.
        
        Triggers:
        - User explicitly says something is good/recommends
        - Conversation gets thumbs-up feedback
        - Response mentions specific local tips
        """
        
        if not message or not response:
            return None
        
        # Check if message contains recommendation-worthy content
        message_lower = message.lower()
        has_tip_keywords = any(kw in message_lower for kw in self.EXTRACTION_KEYWORDS)
        
        if not has_tip_keywords and feedback_type != 'good':
            return None
        
        # Extract the knowledge nugget
        knowledge_text = self._extract_nugget(message, response, intent)
        
        if not knowledge_text:
            return None
        
        # Store as auto-extracted knowledge
        knowledge_entry = {
            'text': knowledge_text,
            'category': intent,
            'area': detected_area,
            'source': 'auto_extracted',
            'quality_score': 0.6 if feedback_type == 'good' else 0.4,
            'status': 'auto_extracted',
            'extracted_from': conversation_id
        }
        
        # Save to Supabase
        if self.supabase_available:
            try:
                self._supabase_request('POST', 'ai_knowledge', knowledge_entry)
                print(f"💡 Auto-extracted knowledge: {knowledge_text[:80]}...")
            except Exception as e:
                print(f"⚠️ Knowledge extraction save error: {e}")
        
        # Also add to ChromaDB approved knowledge if memory available
        if self.memory and feedback_type == 'good':
            try:
                self.memory.add_approved_knowledge(
                    text=knowledge_text,
                    category=intent,
                    area=detected_area,
                    source='auto_extracted'
                )
            except Exception as e:
                print(f"⚠️ ChromaDB knowledge add error: {e}")
        
        return knowledge_entry
    
    def _extract_nugget(self, message, response, intent):
        """Extract a clean knowledge nugget from conversation"""
        
        # If user is sharing a tip directly
        tip_patterns = [
            'you should try', 'best place for', 'i recommend',
            'hidden gem', 'local favorite', 'must try',
            'amazing place', 'best food at', 'great chai at',
            'go to', 'check out', 'visit'
        ]
        
        message_lower = message.lower()
        for pattern in tip_patterns:
            if pattern in message_lower:
                # User is sharing a recommendation - use their message
                return message[:300]
        
        # From AI response: extract the first recommendation
        response_lines = response.split('\n')
        for line in response_lines:
            line = line.strip()
            if line and ('📍' in line or '⭐' in line or '✨' in line):
                # This is a place/tip line
                clean = line.replace('📍', '').replace('⭐', '').replace('✨', '').strip()
                if len(clean) > 20:
                    return clean[:300]
        
        return None
    
    # =========================================
    # 4. DETECT KNOWLEDGE GAPS
    # =========================================
    def detect_knowledge_gap(self, message, intent, detected_area, 
                              had_results, source):
        """
        Track queries where AI couldn't find good answers.
        These represent knowledge gaps that need to be filled.
        """
        
        # Only track if no gems were found (fell back to knowledge base)
        if had_results and source == 'gems_database':
            return None
        
        # Skip greetings and help
        skip_intents = ['greeting', 'help', 'about_platopy']
        if intent in skip_intents:
            return None
        
        # Normalize the query for pattern matching
        query_key = f"{intent}:{detected_area or 'general'}:{message[:50].lower()}"
        
        self.knowledge_gaps[query_key] = self.knowledge_gaps.get(query_key, 0) + 1
        
        # Persist to Supabase if repeated enough
        if self.knowledge_gaps[query_key] >= 3 and self.supabase_available:
            try:
                gap_data = {
                    'query': message[:200],
                    'intent': intent,
                    'area': detected_area,
                    'occurrence_count': self.knowledge_gaps[query_key],
                    'last_seen': datetime.utcnow().isoformat()
                }
                self._supabase_request('POST', 'ai_knowledge_gaps', gap_data)
                print(f"🕳️ Knowledge gap detected: {intent}/{detected_area}: {message[:60]}")
            except Exception as e:
                print(f"⚠️ Knowledge gap save error: {e}")
        
        return query_key
    
    # =========================================
    # 5. UPDATE KNOWLEDGE QUALITY SCORE
    # =========================================
    def update_knowledge_quality(self, conversation_id, feedback_type):
        """
        When a user gives feedback, update quality scores of
        knowledge entries that were used in that response.
        """
        if not self.supabase_available:
            return
        
        try:
            # Find the conversation
            result = self._supabase_request(
                'GET', 'ai_conversations',
                params={
                    'conversation_id': f'eq.{conversation_id}',
                    'select': 'intent,detected_area,message'
                }
            )
            
            if not result:
                return
            
            conv = result[0] if isinstance(result, list) else result
            
            # Update feedback on the conversation record
            self._supabase_request(
                'PATCH', 'ai_conversations',
                {'feedback_type': feedback_type},
                params={'conversation_id': f'eq.{conversation_id}'}
            )
            
            # Find related knowledge entries and update scores
            intent = conv.get('intent')
            area = conv.get('detected_area')
            
            if intent:
                # Get knowledge entries for this intent/area
                params = {'category': f'eq.{intent}', 'select': 'id,quality_score,positive_feedback,negative_feedback,usage_count'}
                if area:
                    params['area'] = f'eq.{area}'
                
                knowledge_entries = self._supabase_request(
                    'GET', 'ai_knowledge', params=params
                )
                
                if knowledge_entries:
                    for entry in knowledge_entries[:5]:
                        updates = {
                            'usage_count': (entry.get('usage_count', 0) or 0) + 1,
                            'updated_at': datetime.utcnow().isoformat()
                        }
                        
                        if feedback_type == 'good':
                            pos = (entry.get('positive_feedback', 0) or 0) + 1
                            updates['positive_feedback'] = pos
                        else:
                            neg = (entry.get('negative_feedback', 0) or 0) + 1
                            updates['negative_feedback'] = neg
                        
                        # Recalculate quality score
                        pos_total = updates.get('positive_feedback', entry.get('positive_feedback', 0) or 0)
                        neg_total = updates.get('negative_feedback', entry.get('negative_feedback', 0) or 0)
                        total = pos_total + neg_total
                        if total > 0:
                            updates['quality_score'] = round(pos_total / total, 3)
                        
                        self._supabase_request(
                            'PATCH', 'ai_knowledge',
                            updates,
                            params={'id': f"eq.{entry['id']}"}
                        )
            
        except Exception as e:
            print(f"⚠️ Knowledge quality update error: {e}")
    
    # =========================================
    # 6. PERSIST TRENDING TOPICS
    # =========================================
    def persist_trending(self):
        """Save trending topics to Supabase (call periodically)"""
        if not self.supabase_available or not self.trending_topics:
            return
        
        try:
            today = datetime.utcnow().strftime('%Y-%m-%d')
            
            for topic, count in self.trending_topics.most_common(20):
                # Determine category from topic
                parts = topic.split(':')
                category = parts[0] if parts else 'general'
                
                data = {
                    'topic': topic,
                    'category': category,
                    'query_count': count,
                    'period': 'daily',
                    'date': today
                }
                
                self._supabase_request('POST', 'ai_trending', data)
            
            print(f"📈 Persisted {len(self.trending_topics)} trending topics")
            
        except Exception as e:
            print(f"⚠️ Trending persist error: {e}")
    
    # =========================================
    # 7. STARTUP SYNC: Supabase → ChromaDB
    # =========================================
    def sync_from_supabase(self):
        """
        On startup, load approved knowledge from Supabase into ChromaDB.
        This ensures ChromaDB data survives HF Space restarts.
        """
        if not self.supabase_available or not self.memory:
            return 0
        
        with self._sync_lock:
            try:
                # Load approved knowledge
                knowledge = self._supabase_request(
                    'GET', 'ai_knowledge',
                    params={
                        'status': 'in.(approved,auto_extracted)',
                        'quality_score': 'gte.0.4',
                        'select': 'text,category,area,source,quality_score',
                        'order': 'quality_score.desc',
                        'limit': '200'
                    }
                )
                
                if not knowledge:
                    print("📦 No knowledge to sync from Supabase")
                    return 0
                
                loaded = 0
                for entry in knowledge:
                    try:
                        self.memory.add_approved_knowledge(
                            text=entry['text'],
                            category=entry.get('category'),
                            area=entry.get('area'),
                            source=entry.get('source', 'supabase_sync')
                        )
                        loaded += 1
                    except Exception:
                        pass
                
                print(f"✅ Synced {loaded} knowledge entries from Supabase → ChromaDB")
                return loaded
                
            except Exception as e:
                print(f"⚠️ Sync from Supabase error: {e}")
                return 0
    
    def sync_user_profiles_from_supabase(self):
        """Load user profiles from Supabase on startup"""
        if not self.supabase_available or not self.memory:
            return 0
        
        try:
            profiles = self._supabase_request(
                'GET', 'ai_user_profiles',
                params={
                    'select': 'user_id,user_name,total_queries,top_intents,top_areas,satisfaction_score',
                    'limit': '500'
                }
            )
            
            if not profiles:
                return 0
            
            loaded = 0
            for profile in profiles:
                uid = profile.get('user_id')
                if uid and uid != 'anonymous':
                    self.memory.user_profiles[uid] = {
                        'user_name': profile.get('user_name'),
                        'total_queries': profile.get('total_queries', 0),
                        'intent_counts': json.loads(profile.get('top_intents', '{}')),
                        'area_counts': json.loads(profile.get('top_areas', '{}')),
                        'satisfaction_score': profile.get('satisfaction_score', 0.5)
                    }
                    loaded += 1
            
            print(f"✅ Synced {loaded} user profiles from Supabase")
            return loaded
            
        except Exception as e:
            print(f"⚠️ Sync user profiles error: {e}")
            return 0
    
    # =========================================
    # 8. GET ANALYTICS DATA
    # =========================================
    def get_knowledge_stats(self):
        """Get knowledge pipeline statistics"""
        stats = {
            'trending_topics': dict(self.trending_topics.most_common(10)),
            'knowledge_gaps': len(self.knowledge_gaps),
            'top_gaps': sorted(
                self.knowledge_gaps.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10],
            'supabase_connected': self.supabase_available
        }
        
        if self.supabase_available:
            try:
                # Get counts from Supabase
                knowledge_count = self._supabase_request(
                    'GET', 'ai_knowledge',
                    params={'select': 'id', 'limit': '1'}
                )
                
                gaps_count = self._supabase_request(
                    'GET', 'ai_knowledge_gaps',
                    params={'resolved': 'eq.false', 'select': 'id', 'limit': '1'}
                )
                
                stats['supabase_knowledge_count'] = len(knowledge_count) if knowledge_count else 0
                stats['supabase_open_gaps'] = len(gaps_count) if gaps_count else 0
                
            except Exception:
                pass
        
        return stats
    
    # =========================================
    # 9. BACKGROUND SYNC THREAD
    # =========================================
    def start_background_sync(self, interval_minutes=30):
        """Start periodic sync in background thread"""
        
        def sync_loop():
            while True:
                time.sleep(interval_minutes * 60)
                try:
                    print(f"🔄 Background sync running...")
                    
                    # Persist trending topics
                    self.persist_trending()
                    
                    # Persist user profiles
                    if self.memory:
                        for uid, profile in list(self.memory.user_profiles.items()):
                            if uid != 'anonymous':
                                self.persist_user_profile(uid, profile)
                    
                    # Reset trending counter (keep accumulating for next period)
                    self.trending_topics = Counter()
                    
                    print(f"✅ Background sync complete")
                    
                except Exception as e:
                    print(f"⚠️ Background sync error: {e}")
        
        thread = threading.Thread(target=sync_loop, daemon=True)
        thread.start()
        print(f"🔄 Background sync started (every {interval_minutes} min)")