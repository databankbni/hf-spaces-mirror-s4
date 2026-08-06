# =====================================================
# PLATOPY - Hybrid Intent Classifier
# =====================================================
# Primary: Embedding similarity (free, fast, ~5ms)
# Fallback: LLM classification (for ambiguous queries)
# Emergency: Keyword matching (original system)
#
# How it works:
# 1. Pre-encode 10-15 example sentences per intent
# 2. When user sends message, encode it
# 3. Compare against all intent examples via cosine similarity
# 4. If top match confidence > threshold → use it
# 5. If ambiguous (close scores) → ask LLM to classify
# 6. If LLM fails → fall back to keyword matching
# =====================================================

import numpy as np
import re
import json
import urllib.request
import os

# LLM keys for fallback classification
GOOGLE_API_KEY = os.environ.get('GOOGLE_AI_KEY', '')
MISTRAL_API_KEY = os.environ.get('MISTRAL_API_KEY', '')


class HybridIntentClassifier:
    """
    Embedding-based intent classification with LLM fallback.
    
    Much smarter than keyword matching because:
    - Understands meaning, not just exact words
    - "I'm starving" matches food even without the word "food"
    - Hindi/Hinglish understood through semantic similarity
    - Ambiguous queries get LLM-level understanding
    """
    
    # Confidence thresholds
    HIGH_CONFIDENCE = 0.55    # Above this → use embedding result directly
    AMBIGUOUS_ZONE = 0.40     # Between this and HIGH → check if LLM can help
    LOW_CONFIDENCE = 0.30     # Below this → likely general/unclear
    
    # How close top-2 scores need to be to trigger LLM disambiguation
    AMBIGUITY_GAP = 0.05      # If top1 - top2 < this, it's ambiguous
    
    def __init__(self, embedding_model):
        """
        Args:
            embedding_model: The sentence-transformers model (already loaded in ml_service.py)
        """
        self.model = embedding_model
        self.intent_embeddings = {}  # {intent: np.array of example embeddings}
        self.intent_centroids = {}   # {intent: mean embedding vector}
        self.all_intents = []
        self.llm_classify_calls = 0
        self.embedding_classify_calls = 0
        self.keyword_fallback_calls = 0
        
        # Build the example database and pre-encode
        self._build_examples()
        
        print(f"🧠 Hybrid Intent Classifier initialized")
        print(f"   📊 {len(self.all_intents)} intents, {sum(len(v) for v in self.INTENT_EXAMPLES.values())} example sentences")
        print(f"   ⚡ Embedding primary, LLM fallback for ambiguous queries")
    
    # =====================================================
    # EXAMPLE SENTENCES PER INTENT
    # Each intent gets 10-15 diverse examples covering:
    # - English formal
    # - English casual
    # - Hindi/Hinglish
    # - Implicit/contextual expressions
    # =====================================================
    
    INTENT_EXAMPLES = {
        'food_recommendation': [
            "best food near Lanka",
            "where can I eat good momos",
            "I'm hungry, suggest something to eat",
            "craving spicy street food",
            "suggest a good restaurant for dinner",
            "kuch accha khana kahan milega",
            "bhai mujhe bhookh lagi hai",
            "best biryani in Varanasi",
            "cheap food options for students",
            "late night food spots",
            "where do locals eat lunch",
            "non veg food near Assi ghat",
            "vegetarian thali under 100 rupees",
            "I want something sweet to eat",
            "famous kachori chaat place",
        ],
        'tea_recommendation': [
            "best chai near Lanka",
            "where can I get good tea",
            "I need a cup of chai right now",
            "bhai kadak chai kahan milegi",
            "best tapri in Varanasi",
            "kulhad chai spot",
            "coffee shop near BHU",
            "chai nashta kahan kare",
            "morning tea with a view",
            "ginger chai wala kaun sa accha hai",
            "cutting chai ke liye kahan jaaye",
            "chai and bun maska",
        ],
        'temple_recommendation': [
            "peaceful temple for meditation",
            "best temples to visit in Varanasi",
            "hidden temple that tourists don't know about",
            "mandir jaana hai subah",
            "darshan karna hai kashi vishwanath",
            "where can I attend morning aarti",
            "ancient shiva temple near ghats",
            "small quiet temple away from crowds",
            "spiritual places in Varanasi",
            "hanuman mandir kahan hai",
            "temple with beautiful architecture",
            "where to do pooja in the morning",
            "sacred places for devotion",
        ],
        'photo_spot': [
            "Instagram worthy places in Varanasi",
            "best spots for photography",
            "where to click good photos",
            "aesthetic places for reels",
            "hidden photo spots near ghats",
            "sunrise photography location",
            "best backdrop for selfies",
            "photo walk route in old city",
            "achhi photo kahan kheeche",
            "vlogging spots in Varanasi",
            "golden hour photo locations",
            "street photography spots",
        ],
        'scenic_location': [
            "peaceful place to sit and relax",
            "I want somewhere quiet and calm",
            "best sunset view in Varanasi",
            "hidden peaceful spot away from crowd",
            "somewhere I can just chill",
            "nature spots in Varanasi",
            "rooftop with ganga view",
            "sukoon wali jagah chahiye",
            "morning walk ke liye acchi jagah",
            "serene place for meditation",
            "I need to get away from the noise",
            "beautiful view of the river",
            "take me somewhere relaxing",
        ],
        'dating_spot': [
            "romantic place for date night",
            "couple friendly spots in Varanasi",
            "where to take my girlfriend",
            "cozy cafe for a date",
            "sunset boat ride for couples",
            "romantic dinner place",
            "girlfriend ke saath kahan jaaye",
            "anniversary celebration spot",
            "private and peaceful place for couples",
            "candlelight dinner in Varanasi",
        ],
        'ghat_info': [
            "tell me about the ghats",
            "which ghat should I visit first",
            "ganga aarti timing and location",
            "best ghat for morning experience",
            "boat ride on the ganges",
            "cremation ghat information",
            "dashashwamedh ghat aarti kab hoti hai",
            "quiet ghat without tourists",
            "floating diyas in ganga",
            "how many ghats are there",
            "morning boat ride cost",
        ],
        'transport': [
            "how to reach Assi ghat from Lanka",
            "auto fare from station to BHU",
            "how far is Sarnath from main city",
            "best way to get around Varanasi",
            "kaise pahunche dashashwamedh ghat",
            "Ola Uber available in Varanasi",
            "shared auto route for ghats",
            "cycle rickshaw rates",
            "how to go from airport to hotel",
            "walking distance between ghats",
            "e-rickshaw fare in old city",
        ],
        'shopping': [
            "where to buy banarasi saree",
            "best silk shopping in Varanasi",
            "souvenirs to take home",
            "local handicraft market",
            "gift shopping for family",
            "wooden toys kahan milenge",
            "thatheri bazaar kya famous hai",
            "bargaining tips for markets",
            "what to buy from Varanasi",
            "best market for traditional items",
        ],
        'about_platopy': [
            "who are you",
            "who created you",
            "what is Platopy",
            "who made this AI",
            "tell me about yourself",
            "are you ChatGPT or Gemini",
            "which AI model are you",
            "what can you do",
            "tumhe kisne banaya",
            "how does this chatbot work",
        ],
        'varanasi_info': [
            "tell me about Varanasi history",
            "why is Varanasi famous",
            "how old is this city",
            "cultural significance of Kashi",
            "Varanasi ka itihas batao",
            "what makes Banaras special",
            "heritage of Varanasi",
            "mythology of Kashi",
        ],
        'weather_timing': [
            "best time to visit Varanasi",
            "how is the weather in December",
            "is it too hot in May",
            "monsoon season in Varanasi",
            "winter temperature at night",
            "when should I plan my trip",
            "kab jaana chahiye Varanasi",
        ],
        'festival': [
            "when is Dev Deepawali",
            "Holi celebration in Varanasi",
            "festival calendar for this year",
            "Mahashivratri in Kashi",
            "best festivals to experience",
            "Ganga Mahotsav kab hai",
            "Chhath puja in Varanasi",
        ],
        'bhu': [
            "tell me about BHU campus",
            "things to do inside BHU",
            "BHU canteen food",
            "Banaras Hindu University visit",
            "student life at BHU",
            "IIT BHU campus tour",
        ],
        'nearby': [
            "day trip from Varanasi",
            "Sarnath visit guide",
            "Ramnagar fort worth visiting",
            "nearby places to explore",
            "weekend trip from Varanasi",
            "Chunar fort kaise jaaye",
        ],
        'safety': [
            "is Varanasi safe for solo female",
            "common tourist scams to avoid",
            "safety tips for night walks",
            "safe areas to stay in",
            "things to be careful about",
            "akele jaana safe hai kya",
        ],
        'budget': [
            "how much money do I need per day",
            "budget travel tips for Varanasi",
            "cheapest places to eat and stay",
            "kitna kharcha aayega 3 din ka",
            "backpacker budget for Varanasi",
            "free things to do in Varanasi",
        ],
        'hindi': [
            "how to say thank you in Hindi",
            "useful Hindi phrases for tourists",
            "basic Hindi words I should know",
            "how do locals greet each other",
            "Hindi mein kaise bolte hain",
        ],
        'itinerary': [
            "plan my one day in Varanasi",
            "2 day itinerary for first time visitor",
            "what to do morning to evening",
            "3 day trip plan for Varanasi",
            "quick half day tour",
            "ek din ka plan bana do",
            "suggest things to do today",
        ],
        'greeting': [
            "hi",
            "hello",
            "hey there",
            "namaste",
            "good morning",
            "good evening",
            "howdy",
            "kaise ho",
            "kya haal hai",
        ],
        'help': [
            "what can you help me with",
            "show me your features",
            "what kind of questions can I ask",
            "help me explore Varanasi",
            "kya kya bata sakte ho",
            "menu dikhao",
        ],
    }
    
    def _build_examples(self):
        """Pre-encode all example sentences at startup"""
        self.all_intents = list(self.INTENT_EXAMPLES.keys())
        
        print("   ⏳ Encoding intent examples...")
        for intent, examples in self.INTENT_EXAMPLES.items():
            embeddings = self.model.encode(examples, show_progress_bar=False)
            self.intent_embeddings[intent] = embeddings
            # Centroid = mean of all example embeddings for this intent
            self.intent_centroids[intent] = np.mean(embeddings, axis=0)
        print("   ✅ All intent examples encoded")
    
    # =====================================================
    # MAIN CLASSIFY METHOD
    # =====================================================
    
    def classify(self, message, keyword_fallback_fn=None):
        """
        Classify user message into an intent.
        
        Returns: (intent, confidence, method)
            method: 'embedding', 'llm', or 'keyword'
        """
        if not message or not message.strip():
            return 'general', 0.3, 'keyword'
        
        # Step 1: Embedding-based classification
        scores = self._embedding_classify(message)
        
        top_intent = scores[0][0]
        top_score = scores[0][1]
        second_score = scores[1][1] if len(scores) > 1 else 0
        gap = top_score - second_score
        
        # High confidence → use directly
        if top_score >= self.HIGH_CONFIDENCE and gap >= self.AMBIGUITY_GAP:
            self.embedding_classify_calls += 1
            return top_intent, min(0.95, top_score), 'embedding'
        
        # Ambiguous zone → try LLM
        if top_score >= self.AMBIGUOUS_ZONE:
            # Get top 3 candidates for LLM to choose from
            candidates = [s[0] for s in scores[:3]]
            llm_result = self._llm_classify(message, candidates)
            
            if llm_result:
                self.llm_classify_calls += 1
                return llm_result, min(0.90, top_score + 0.15), 'llm'
        
        # Low confidence → check if embedding still has a reasonable guess
        if top_score >= self.LOW_CONFIDENCE:
            self.embedding_classify_calls += 1
            return top_intent, top_score, 'embedding'
        
        # Very low → keyword fallback
        if keyword_fallback_fn:
            intent, conf = keyword_fallback_fn(message)
            self.keyword_fallback_calls += 1
            return intent, conf, 'keyword'
        
        return 'general', 0.3, 'keyword'
    
    # =====================================================
    # EMBEDDING CLASSIFICATION
    # =====================================================
    
    def _embedding_classify(self, message):
        """
        Compare message embedding against all intent centroids.
        
        Returns: sorted list of (intent, score) tuples
        """
        msg_embedding = self.model.encode([message], show_progress_bar=False)[0]
        
        scores = []
        for intent, centroid in self.intent_centroids.items():
            # Cosine similarity
            sim = np.dot(msg_embedding, centroid) / (
                np.linalg.norm(msg_embedding) * np.linalg.norm(centroid) + 1e-8
            )
            scores.append((intent, float(sim)))
        
        # Also check against individual examples (not just centroid)
        # This catches edge cases where centroid averages wash out specific patterns
        for intent, embeddings in self.intent_embeddings.items():
            sims = np.dot(embeddings, msg_embedding) / (
                np.linalg.norm(embeddings, axis=1) * np.linalg.norm(msg_embedding) + 1e-8
            )
            max_sim = float(np.max(sims))
            
            # If any single example is a very strong match, boost that intent
            for i, (existing_intent, existing_score) in enumerate(scores):
                if existing_intent == intent:
                    # Blend: 60% centroid + 40% best-example
                    blended = (existing_score * 0.6) + (max_sim * 0.4)
                    scores[i] = (intent, blended)
                    break
        
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores
    
    # =====================================================
    # LLM CLASSIFICATION (for ambiguous queries)
    # =====================================================
    
    def _llm_classify(self, message, candidates):
        """
        Ask LLM to classify when embedding is ambiguous.
        Uses a very short prompt + low tokens = fast + cheap.
        
        Returns: intent string or None
        """
        
        candidate_list = ", ".join(candidates)
        
        prompt = f"""Classify this user message into ONE of these categories: {candidate_list}

Message: "{message}"

Reply with ONLY the category name, nothing else."""
        
        # Try Google first (faster)
        result = self._quick_llm_call(prompt)
        
        if result:
            result_clean = result.strip().lower().replace('"', '').replace("'", "")
            # Match against candidates
            for candidate in candidates:
                if candidate in result_clean or result_clean in candidate:
                    return candidate
        
        return None
    
    def _quick_llm_call(self, prompt):
        """Ultra-fast LLM call with low tokens for classification only"""
        
        # Try Google Gemini
        if GOOGLE_API_KEY:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GOOGLE_API_KEY}"
                payload = {
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.1, "maxOutputTokens": 20, "thinkingConfig": {"thinkingBudget": 0}}
                }
                data = json.dumps(payload).encode('utf-8')
                req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'}, method='POST')
                with urllib.request.urlopen(req, timeout=5) as resp:
                    result = json.loads(resp.read().decode('utf-8'))
                candidates = result.get('candidates', [])
                if candidates:
                    parts = candidates[0].get('content', {}).get('parts', [])
                    if parts:
                        return parts[0].get('text', '')
            except Exception as e:
                pass  # Silent fail, try Mistral
        
        # Try Mistral
        if MISTRAL_API_KEY:
            try:
                url = "https://api.mistral.ai/v1/chat/completions"
                payload = {
                    "model": "mistral-small-latest",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 20,
                    "temperature": 0.1
                }
                data = json.dumps(payload).encode('utf-8')
                req = urllib.request.Request(url, data=data, headers={
                    'Content-Type': 'application/json',
                    'Authorization': f'Bearer {MISTRAL_API_KEY}'
                }, method='POST')
                with urllib.request.urlopen(req, timeout=5) as resp:
                    result = json.loads(resp.read().decode('utf-8'))
                choices = result.get('choices', [])
                if choices:
                    return choices[0].get('message', {}).get('content', '')
            except Exception:
                pass
        
        return None
    
    # =====================================================
    # STATS
    # =====================================================
    
    def get_stats(self):
        total = self.embedding_classify_calls + self.llm_classify_calls + self.keyword_fallback_calls
        return {
            'total_classifications': total,
            'embedding_calls': self.embedding_classify_calls,
            'llm_calls': self.llm_classify_calls,
            'keyword_fallback_calls': self.keyword_fallback_calls,
            'embedding_pct': round(self.embedding_classify_calls / max(total, 1) * 100, 1),
            'llm_pct': round(self.llm_classify_calls / max(total, 1) * 100, 1),
            'intents_loaded': len(self.all_intents),
            'examples_per_intent': {k: len(v) for k, v in self.INTENT_EXAMPLES.items()}
        }