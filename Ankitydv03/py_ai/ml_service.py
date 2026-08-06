# =====================================================
# PLATOPY ML SERVICE v5.0 - RAG + Self-Learning Edition
# =====================================================
# All phases integrated:
# - Phase 1: Memory & Context (ChromaDB)
# - Phase 2: Feedback Loop & Admin Queue
# - Phase 3: Knowledge Pipeline + Supabase Persistence
# - Phase 5: Skill Expansion (Hinglish, time, budget, sentiment)
# - RAG: Google Gemini + Mistral LLM generation
# PRIORITY: Gems DB → Approved Knowledge → Hyperlocal → General KB
# =====================================================

from flask import Flask, request, jsonify
from flask_cors import CORS
from sentence_transformers import SentenceTransformer
import numpy as np
import os
import re
import json
import time
from datetime import datetime
import random

# Import knowledge base
from knowledge_base import (
    get_knowledge_response,
    get_area_info,
    get_all_areas,
    GREETING_RESPONSES,
    FALLBACK_RESPONSES,
    ABOUT_PLATOPY,
    VARANASI_HISTORY,
    GHATS_INFO,
    TRANSPORT_INFO,
    WEATHER_INFO,
    FESTIVALS,
    SHOPPING_INFO,
    BHU_GUIDE,
    NEARBY_PLACES,
    SAFETY_TIPS,
    HINDI_PHRASES,
    ITINERARIES,
    FOOD_KNOWLEDGE,
    PHOTOGRAPHY_GUIDE,
    AREA_GUIDE,
    WALKING_ROUTES
)

# Import hyperlocal knowledge layers
from knowledge_layers import (
    KnowledgeLayerManager,
    FoodHyperlocalKnowledge,
    ChaiHyperlocalKnowledge,
    GeneralKnowledge,
    AreasKnowledge,
    TemplesHyperlocalKnowledge,
    ShoppingHyperlocalKnowledge
)

# New knowledge layers
from mobility_knowledge import MobilityKnowledge
from entertainment_knowledge import EntertainmentKnowledge
from varanasi_history_knowledge import VaranasiHistoryKnowledge

# Phase 1+2: Self-learning modules
from memory_store import MemoryStore
from conversation_manager import ConversationManager
from feedback_system import FeedbackSystem
from admin_routes import admin_bp

# Phase 3: Knowledge Pipeline
from knowledge_pipeline import KnowledgePipeline

# Phase 5: Skill Expansion
from skill_expansion import SkillExpansion

# Hybrid Intent Classifier
from intent_classifier import HybridIntentClassifier

# Itinerary Planner (multi-turn)
from itinerary_planner import ItineraryPlanner

# RAG: LLM Provider
from llm_provider import LLMProvider, LLMResponseGenerator

app = Flask(__name__)
CORS(app)

# =====================================================
# MODEL INITIALIZATION
# =====================================================
print("🚀 Loading Sentence Transformer model...")
model = SentenceTransformer('all-MiniLM-L6-v2')
print("✅ Model loaded successfully!")

# =====================================================
# KNOWLEDGE LAYER INITIALIZATION
# =====================================================
print("🧠 Initializing Knowledge Layers...")
knowledge_manager = KnowledgeLayerManager()

# Create single instances (reused for registration + direct LLM access)
_mobility_layer = MobilityKnowledge()
_entertainment_layer = EntertainmentKnowledge()
_history_layer = VaranasiHistoryKnowledge()

knowledge_manager.register_layer(FoodHyperlocalKnowledge(), priority=95)
knowledge_manager.register_layer(ChaiHyperlocalKnowledge(), priority=90)
knowledge_manager.register_layer(_mobility_layer, priority=92)
knowledge_manager.register_layer(_entertainment_layer, priority=80)
knowledge_manager.register_layer(AreasKnowledge(), priority=80)
knowledge_manager.register_layer(GeneralKnowledge(), priority=75)
knowledge_manager.register_layer(TemplesHyperlocalKnowledge(), priority=70)
knowledge_manager.register_layer(_history_layer, priority=72)
knowledge_manager.register_layer(ShoppingHyperlocalKnowledge(), priority=65)

# Direct access list for LLMResponseGenerator (bypasses priority conflicts)
knowledge_manager._direct_layers = [_mobility_layer, _entertainment_layer, _history_layer]

print("✅ Knowledge Layers initialized:")
for layer_name in knowledge_manager.get_available_layers():
    print(f"   • {layer_name}")

# =====================================================
# SELF-LEARNING SYSTEM INITIALIZATION (Phase 1+2)
# =====================================================
print("\n🧠 Initializing Self-Learning Systems...")

memory = MemoryStore()
conversations = ConversationManager(max_turns=10, session_timeout_minutes=30)
feedback = FeedbackSystem(memory_store=memory)

# Wire up admin routes
import admin_routes as _admin_routes
_admin_routes.memory_store = memory
_admin_routes.feedback_system = feedback
_admin_routes.conversation_manager = conversations
app.register_blueprint(admin_bp)

print("✅ Self-Learning Systems initialized!")
print(f"   🧠 Memory: {memory.get_stats()['total_conversations']} stored conversations")
print(f"   📚 Approved Knowledge: {memory.get_stats()['total_approved_knowledge']} entries")
print(f"   📊 Feedback entries: {feedback.get_overall_stats()['total_feedback']}")
print("")

# =====================================================
# PHASE 3: KNOWLEDGE PIPELINE
# =====================================================
print("📦 Initializing Knowledge Pipeline (Phase 3)...")
pipeline = KnowledgePipeline(memory_store=memory, feedback_system=feedback)

# Sync from Supabase on startup (if credentials available)
synced_knowledge = pipeline.sync_from_supabase()
synced_profiles = pipeline.sync_user_profiles_from_supabase()
print(f"   📚 Loaded {synced_knowledge} knowledge entries from Supabase")
print(f"   👤 Loaded {synced_profiles} user profiles from Supabase")

# Start background sync (every 30 min)
pipeline.start_background_sync(interval_minutes=30)

# Wire pipeline to admin routes
_admin_routes.knowledge_pipeline = pipeline

# =====================================================
# PHASE 5: SKILL EXPANSION
# =====================================================
print("\n🚀 Initializing Skill Expansion (Phase 5)...")
skills = SkillExpansion(memory_store=memory)

# =====================================================
# HYBRID INTENT CLASSIFIER
# =====================================================
print("\n🧠 Initializing Hybrid Intent Classifier...")
intent_classifier = HybridIntentClassifier(embedding_model=model)

# Itinerary Planner (multi-turn conversational planning)
itinerary_planner = ItineraryPlanner()
print("🗺️ Itinerary Planner initialized (multi-turn mode)")

# =====================================================
# RAG: LLM PROVIDER
# =====================================================
print("\n🤖 Initializing LLM Provider (RAG)...")
llm = LLMProvider()
llm_generator = LLMResponseGenerator(llm_provider=llm, knowledge_manager=knowledge_manager)
print("")

# =====================================================
# IN-MEMORY STORAGE
# =====================================================
places_index = {
    'embeddings': None,
    'places': [],
    'count': 0
}

user_preferences = {}

# =====================================================
# INTENT CLASSIFICATION (v5.0 - expanded keywords)
# =====================================================
INTENT_KEYWORDS = {
    'food_recommendation': [
        # English basics
        'food', 'eat', 'restaurant', 'pizza', 'burger', 'momos', 'momo',
        'lunch', 'dinner', 'breakfast', 'hungry', 'kachori', 'chaat',
        'cafe', 'khana', 'snack', 'biryani', 'dosa', 'thali', 'sweet',
        'mithai', 'lassi', 'street food', 'dhaba',
        # Natural phrases people actually use
        'craving', 'starving', 'famished', 'grab a bite', 'place to eat',
        'good food', 'best food', 'where to eat', 'what to eat',
        'non veg', 'nonveg', 'veg food', 'vegetarian', 'chicken', 'mutton',
        'paneer', 'noodles', 'chinese', 'south indian', 'north indian',
        'spicy', 'sweets', 'dessert', 'ice cream', 'paan', 'thandai',
        'malaiyo', 'rabri', 'jalebi', 'samosa', 'pakora', 'chowmein',
        'rolls', 'kebab', 'tikka', 'tandoori', 'paratha', 'poori',
        'idli', 'vada', 'uttapam', 'chole', 'pav bhaji',
        # Hindi/Hinglish
        'khaana', 'bhojan', 'nashta', 'tiffin', 'bhookh', 'bhook',
        'peyt pooja', 'kuch khaane', 'accha khana', 'sasta khana',
        'tasty', 'yummy', 'delicious', 'mouth watering',
        # Contextual
        'foodie', 'food lover', 'must eat', 'famous for food',
        'late night food', 'midnight snack', 'brunch', 'canteen',
        'mess', 'tiffin service', 'homemade', 'thela', 'stall'
    ],
    'tea_recommendation': [
        'chai', 'tea', 'coffee', 'tapri', 'chaiwala', 'chai wala',
        'kadak', 'cutting chai', 'masala chai', 'garam',
        # Natural phrases
        'cup of tea', 'need chai', 'want chai', 'best chai',
        'morning tea', 'evening tea', 'chai spot', 'tea stall',
        'adrak chai', 'ginger tea', 'elaichi chai', 'cardamom tea',
        'kulhad chai', 'kulhad', 'bun maska', 'chai nashta',
        'irani chai', 'special chai', 'doodh chai', 'black tea',
        'green tea', 'lemon tea',
        # Hindi
        'chaai', 'chay', 'garma garam', 'ek cup', 'tapri wala',
        'chai peena', 'chai pine', 'chai ka thela'
    ],
    'temple_recommendation': [
        'temple', 'mandir', 'darshan', 'worship', 'puja', 'religious',
        'spiritual', 'vishwanath', 'kashi', 'shiva', 'hanuman', 'devi',
        # Natural phrases
        'pray', 'prayer', 'blessing', 'sacred', 'holy', 'divine',
        'devotional', 'bhajan', 'kirtan', 'aarti', 'morning aarti',
        'evening aarti', 'ancient temple', 'old temple', 'hidden temple',
        'less crowded temple', 'peaceful temple', 'powerful temple',
        'famous temple', 'must visit temple', 'shiv mandir', 'durga mandir',
        'ganesh temple', 'ram mandir', 'krishna temple',
        # Hindi
        'bhagwan', 'pooja', 'darshan karna', 'mandir jaana',
        'dham', 'teerth', 'punya', 'prasad'
    ],
    'photo_spot': [
        'photo', 'instagram', 'picture', 'selfie', 'insta', 'photography',
        'aesthetic', 'photogenic', 'camera', 'shoot', 'instagrammable',
        # Natural phrases
        'click photos', 'take pictures', 'photo worthy', 'pic',
        'best view for photos', 'backdrop', 'aesthetic place',
        'reel', 'reels', 'tiktok', 'vlog', 'vlogging', 'youtube',
        'drone shot', 'golden hour', 'night photography', 'street photography',
        'portrait', 'landscape shot', 'hidden spot for photos',
        'where to click', 'photo walk', 'photowalk',
        # Hindi
        'photo kheechna', 'achhi photo', 'sundar jagah'
    ],
    'scenic_location': [
        'view', 'scenic', 'nature', 'sunset', 'sunrise', 'beautiful',
        'peaceful', 'calm', 'quiet', 'serene', 'peace', 'meditation',
        # Natural phrases
        'relax', 'relaxing', 'chill', 'hangout', 'hang out', 'sit and relax',
        'get away', 'escape crowd', 'away from crowd', 'silence',
        'morning walk', 'evening walk', 'rooftop', 'terrace view',
        'river view', 'ganga view', 'greenery', 'garden', 'park',
        'open space', 'breathe', 'zen', 'soothing', 'tranquil',
        'offbeat', 'less known', 'hidden', 'secret spot',
        # Hindi
        'shanti', 'sukoon', 'chain', 'aaram', 'thanda jagah'
    ],
    'dating_spot': [
        'date', 'romantic', 'couple', 'girlfriend', 'boyfriend', 'romance',
        'love', 'partner', 'anniversary',
        # Natural phrases
        'date night', 'cozy place', 'candlelight', 'private',
        'couple friendly', 'with my gf', 'with my bf', 'special dinner',
        'propose', 'valentines', 'honeymoon', 'together time',
        'rooftop dinner', 'romantic dinner', 'surprise date',
        # Hindi
        'pyaar', 'ishq', 'premi', 'premika', 'ladki ke saath'
    ],
    'ghat_info': [
        'ghat', 'ghats', 'river', 'ganga', 'ganges', 'aarti', 'arti',
        'boat', 'cremation', 'dashashwamedh', 'assi ghat', 'manikarnika',
        # Natural phrases
        'boat ride', 'morning boat', 'evening boat', 'ganga aarti',
        'which ghat', 'best ghat', 'quiet ghat', 'famous ghat',
        'bathing ghat', 'steps', 'riverside', 'waterfront',
        'diyas', 'floating diya', 'dev deepawali', 'ganga pooja'
    ],
    'transport': [
        'auto', 'rickshaw', 'fare', 'cost', 'reach', 'transport', 'travel',
        'ola', 'uber', 'bus', 'train', 'boat ride', 'how to go', 'distance',
        # Natural phrases
        'how to reach', 'how far', 'how do i get to', 'nearest',
        'cab', 'taxi', 'e rickshaw', 'cycle rickshaw', 'toto',
        'shared auto', 'tempo', 'direction', 'route', 'way to',
        'from here', 'walking distance', 'how long', 'how many km',
        # Hindi
        'kaise jaaye', 'kaise pahunche', 'kitna door', 'rasta', 'raasta'
    ],
    'shopping': [
        'saree', 'sari', 'silk', 'shopping', 'buy', 'banarasi', 'market',
        'shop', 'store', 'souvenir', 'handicraft',
        # Natural phrases
        'gift', 'gifts', 'what to buy', 'take home', 'memento',
        'wooden toys', 'brass', 'bangles', 'jewellery', 'jewelry',
        'clothing', 'kurta', 'dupatta', 'stole', 'shawl',
        'local craft', 'handloom', 'weaving', 'gulabi meenakari',
        'vishwanath gali', 'thatheri bazaar', 'chowk market',
        # Hindi
        'khareedna', 'kharidna', 'bazaar', 'dukaan', 'le jaana'
    ],
    'about_platopy': [
        'platopy', 'what is platopy', 'who are you', 'about you',
        'tell me about yourself', 'your name', 'how do you work',
        'who created you', 'who made you', 'who built you', 'who developed you',
        'your creator', 'your developer', 'what ai are you', 'which model',
        'are you chatgpt', 'are you gemini', 'are you gpt', 'are you bot',
        'what can you do', 'your purpose', 'why were you made'
    ],
    'varanasi_info': [
        'varanasi', 'banaras', 'kashi', 'history', 'culture', 'about varanasi',
        'oldest city', 'why varanasi', 'significance',
        'heritage', 'ancient', 'mythology', 'legend', 'story of varanasi'
    ],
    'weather_timing': [
        'weather', 'when to visit', 'best time', 'season', 'month',
        'temperature', 'hot', 'cold', 'monsoon', 'winter', 'summer',
        'rainy', 'humidity', 'fog', 'december', 'january', 'march'
    ],
    'festival': [
        'festival', 'dev deepawali', 'diwali', 'holi', 'mahashivratri',
        'celebration', 'event', 'ganga mahotsav',
        'chhath', 'navaratri', 'ram leela', 'buddha purnima', 'kartik poornima'
    ],
    'bhu': [
        'bhu', 'university', 'campus', 'banaras hindu', 'student', 'college',
        'bhu canteen', 'vishwavidyalaya', 'engineering', 'iit bhu'
    ],
    'nearby': [
        'sarnath', 'ramnagar', 'chunar', 'nearby', 'day trip', 'excursion',
        'vindhyachal', 'prayagraj', 'ayodhya', 'mirzapur', 'one day trip'
    ],
    'safety': [
        'safe', 'safety', 'scam', 'avoid', 'danger', 'solo', 'female', 'women',
        'night safety', 'tourist scam', 'is it safe', 'safe for girls',
        'precautions', 'careful', 'watch out'
    ],
    'budget': [
        'budget', 'cheap', 'affordable', 'under 100', 'free', 'expense',
        'money', 'economical',
        'sasta', 'low cost', 'pocket friendly', 'backpacker', 'student budget',
        'how much', 'price', 'rate', 'under 50', 'under 200', 'under 500'
    ],
    'hindi': [
        'hindi', 'phrase', 'speak', 'language', 'say', 'local language',
        'how to say', 'translate', 'hindi word', 'kaise bolte'
    ],
    'itinerary': [
        'itinerary', 'plan', 'schedule', '1 day', 'one day', '2 day',
        'hour', 'suggest', 'what to do', 'things to do',
        'plan my trip', 'plan my day', 'weekend plan', '3 day', 'three day',
        'morning to evening', 'full day', 'half day', 'quick visit'
    ],
    'greeting': [
        'hi', 'hello', 'hey', 'namaste', 'good morning', 'good evening',
        'hola', 'howdy', 'wassup', 'sup', 'yo', 'hii', 'hiii',
        'good afternoon', 'good night', 'kaise ho', 'kya haal'
    ],
    'help': [
        'help', 'how to', 'guide', 'what can you', 'options', 'features',
        'menu', 'commands', 'what do you know', 'kya kar sakte ho'
    ],
    # Context-based discovery — matches gems by their AI context fields
    # NOT by category, but by attributes like historical, couple friendly, etc.
    'context_search': [
        # Historical / Architectural
        'historical', 'historic', 'history', 'ancient', 'heritage',
        'architecture', 'architectural', 'old structure', 'ruins', 'monument',
        'heritage site', 'built by', 'year old', 'centuries old',
        # Couple / Romance (beyond just dating spots)
        'couple friendly', 'couples', 'romantic place', 'with girlfriend',
        'with boyfriend', 'for couples', 'date place',
        # Adventure
        'adventure', 'thrilling', 'trek', 'explore', 'offbeat',
        # Spiritual (non-temple)
        'spiritual place', 'meditation spot', 'peaceful spiritual',
        'spiritual vibe', 'has local belief', 'local belief', 'legend',
        # Photo/Aesthetic
        'pic spot', 'pic-spot', 'photo spot', 'instagrammable',
        'aesthetic place', 'photography location',
        # Safety-based queries
        'women friendly', 'female friendly', 'safe for girls',
        'solo women', 'safe for solo', 'women safe',
        # Entry/Price context
        'free entry', 'free to visit', 'no entry fee', 'paid entry',
        # Accessibility
        'easy to reach', 'parking available', 'tourist friendly',
    ]
}

GEMS_SEARCH_INTENTS = [
    'food_recommendation', 'tea_recommendation', 'temple_recommendation',
    'photo_spot', 'scenic_location', 'dating_spot',
    'context_search',   # searches by ai_context attributes
    'ghat_info',        # ghats — surface scenic/photo gems near ghats
    'shopping',         # shopping — surface shopping gems
    'itinerary',        # itinerary — pulls diverse gems across categories
]

# These intents use knowledge base / hyperlocal layers (no gem search)
KNOWLEDGE_ONLY_INTENTS = [
    'about_platopy', 'transport', 'weather_timing', 'festival',
    'safety', 'hindi', 'varanasi_info',
    'bhu', 'nearby', 'budget'
]

# These intents just chat — no gem search, no knowledge lookup
# LLM handles them conversationally
CHAT_ONLY_INTENTS = [
    'greeting', 'help', 'about_platopy'
]

AREA_KEYWORDS = [
    'pandeypur', 'lanka', 'assi', 'sigra', 'godowlia', 'cantt', 'cantonment',
    'bhelupur', 'sarnath', 'bhu', 'dashashwamedh', 'maidagin', 'chowk',
    'vishwanath', 'kabir chaura', 'sonarpura', 'luxa', 'paharia', 'shivpur',
    'durgakund', 'ravindrapuri', 'mahmoorganj', 'orderly bazar', 'nadesar',
    'ramnagar', 'manduadih', 'kamachha', 'lahori tola'
]


def classify_intent(message):
    """Enhanced intent classification with confidence scoring"""
    message_lower = message.lower()
    words = set(re.findall(r'\w+', message_lower))

    intent_scores = {}

    for intent, keywords in INTENT_KEYWORDS.items():
        score = 0
        for keyword in keywords:
            if ' ' in keyword:
                if keyword in message_lower:
                    score += 2
            else:
                if keyword in words:
                    score += 1
        if score > 0:
            intent_scores[intent] = score

    if not intent_scores:
        return 'general', 0.3

    best_intent = max(intent_scores, key=intent_scores.get)
    max_score = intent_scores[best_intent]
    confidence = min(0.95, 0.5 + (max_score * 0.1))

    return best_intent, confidence


def detect_area(message):
    """Detect if query mentions specific area"""
    message_lower = message.lower()
    for area in AREA_KEYWORDS:
        if area in message_lower:
            return area
    return None


# =====================================================
# VECTOR INDEX (v5.0 - richer text + fuzzy categories)
# =====================================================

# Fuzzy category mapping: intent → list of possible database category values
# This catches "Food Stalls", "food stalls", "Restaurant", "Restaurants", "Cafe", etc.
CATEGORY_MAP = {
    'food_recommendation': ['food stalls', 'food stall', 'restaurant', 'restaurants',
                            'dhaba', 'dhabas', 'eatery', 'eateries', 'food', 'street food',
                            'bakery', 'sweet shop', 'mithai', 'fast food', 'food joint'],
    'tea_recommendation':  ['tea stalls', 'tea stall', 'chai', 'chai stall', 'chai stalls',
                            'coffee', 'coffee shop', 'tapri', 'tea shop', 'drinks',
                            'beverages', 'cafe', 'cafes'],
    'temple_recommendation': ['temples', 'temple', 'mandir', 'religious', 'religious place',
                              'spiritual', 'shrine', 'ashram', 'math'],
    'photo_spot':          ['instagrammable place', 'instagrammable', 'photo spot', 'photo spots',
                            'photography', 'viewpoint', 'aesthetic'],
    'scenic_location':     ['scenic location', 'scenic', 'viewpoint', 'nature', 'park', 'garden',
                            'peaceful place', 'meditation', 'quiet spot'],
    'dating_spot':         ['romantic', 'date spot', 'couple friendly', 'rooftop', 'lounge'],
    'ghat_info':           ['ghat', 'ghats', 'river', 'scenic location', 'scenic', 'viewpoint',
                            'instagrammable place', 'photo spot', 'peaceful place'],
    'shopping':            ['shopping', 'market', 'bazaar', 'store', 'shop', 'handicraft',
                            'silk', 'saree', 'banarasi', 'souvenir'],
    'context_search':      [],  # no category filter — searches all gems
}

def fuzzy_category_match(gem_category, intent):
    """Check if a gem's category matches the intent using fuzzy matching"""
    if not gem_category or not intent:
        return True

    possible_categories = CATEGORY_MAP.get(intent, [])
    if not possible_categories:
        return True

    gem_cat_lower = gem_category.lower().strip()

    # Exact match
    if gem_cat_lower in possible_categories:
        return True

    # Word-boundary match — gem category word must match a full category word
    # Prevents "food" leaking into unrelated matches via loose substring
    gem_words = set(gem_cat_lower.replace('/', ' ').split())
    for possible in possible_categories:
        possible_words = set(possible.split())
        # Match if they share a meaningful word
        if gem_words & possible_words:
            return True
        # Or full substring (for multi-word categories like "food stalls")
        if possible == gem_cat_lower:
            return True

    return False


# =====================================================
# STEP 2A: INPUT SANITIZATION
# Cleans raw gem data before building embedding text
# Prevents garbage values from corrupting vector search
# =====================================================

# Values that are placeholders — treat as empty
PLACEHOLDER_VALUES = {
    'n/a', 'na', 'none', 'null', 'undefined', 'nil',
    'coming soon', 'tbd', 'to be added', 'not available',
    'add soon', '-', '--', '...', 'unknown', 'test',
    'sample', 'example', 'dummy'
}

def sanitize_text(value, max_length=400):
    """
    Clean a text value before adding to embedding.
    Returns empty string if value is garbage.
    """
    if not value:
        return ''
    s = str(value).strip()
    if not s:
        return ''
    # Remove placeholder values
    if s.lower() in PLACEHOLDER_VALUES:
        return ''
    # Remove very short meaningless strings (1-2 chars)
    if len(s) <= 2:
        return ''
    # Truncate long descriptions — later parts dilute embedding signal
    if len(s) > max_length:
        # Truncate at last sentence boundary within limit
        truncated = s[:max_length]
        last_period = max(truncated.rfind('. '), truncated.rfind('! '), truncated.rfind('? '))
        if last_period > max_length * 0.6:
            return truncated[:last_period + 1]
        return truncated
    return s

def sanitize_tags(tags):
    """
    Clean a tags list before adding to embedding.
    Removes empty, null, and placeholder tags.
    """
    if not tags or not isinstance(tags, list):
        return []
    cleaned = []
    for tag in tags:
        if not tag:
            continue
        t = str(tag).strip()
        if t and t.lower() not in PLACEHOLDER_VALUES and len(t) > 1:
            cleaned.append(t)
    return cleaned

def sanitize_ai_context(context):
    """
    Clean ai_context dict before adding to embedding.
    Removes empty arrays, placeholder values, and null entries.
    """
    if not context or not isinstance(context, dict):
        return {}
    cleaned = {}
    for key, value in context.items():
        if not key or not value:
            continue
        # Handle list values (like location_type: ["Historical", "Adventure"])
        if isinstance(value, list):
            clean_list = [
                str(v).strip() for v in value
                if v and str(v).strip().lower() not in PLACEHOLDER_VALUES
                and len(str(v).strip()) > 1
            ]
            if clean_list:
                cleaned[key] = clean_list
        # Handle string values
        elif isinstance(value, str):
            clean_val = sanitize_text(value, max_length=300)
            if clean_val:
                cleaned[key] = clean_val
        # Handle numeric values (price ranges, ratings etc)
        elif isinstance(value, (int, float)):
            cleaned[key] = value
    return cleaned


def _strip_leaked_context(text):
    """
    Output guard: remove any admin context labels, raw JSON, or scores
    that the LLM may have echoed into its response.
    Users should never see internal field names or the ai_context structure.
    """
    if not text:
        return text

    import re as _re

    # Remove lines that look like leaked context blocks
    leak_patterns = [
        r'(?im)^\s*-{2,}\s*Admin Context.*$',      # "--- Admin Context ---"
        r'(?im)^\s*Admin Context.*$',
        r'(?im)^\s*(Historical|Architectural|Spiritual|Location)\s+(Importance|Type|Context)\s*:.*$',
        r'(?im)^\s*(Meal Type|Price Range|Crowd Estimate|Must Order|Safety)\s*:.*$',
        r'(?im)^\s*(similarity_score|final_score|boost_applied|place_id|_id)\s*:.*$',
        r'(?im)^\s*Community votes:\s*\d+\s*$',
        r'(?im)^\s*Tags:\s*\[.*\]\s*$',
    ]
    for pat in leak_patterns:
        text = _re.sub(pat, '', text)

    # Remove obvious raw JSON blobs (e.g. {"location_type": [...]})
    text = _re.sub(r'\{[^{}]*"[a-z_]+"\s*:[^{}]*\}', '', text)

    # Collapse extra blank lines left behind
    text = _re.sub(r'\n{3,}', '\n\n', text).strip()

    return text


class SimpleVectorIndex:
    # Minimum cosine similarity for a gem to be considered relevant
    # Below this, we don't return it — prevents "sushi → chai stall" nonsense
    MIN_SIMILARITY = 0.33

    def __init__(self):
        self.embeddings = None      # normalized embedding matrix
        self.places = []            # aligned with embeddings
        self.valid_mask = None      # which rows are real gems (not skipped)

    def add(self, places_data):
        if not places_data:
            return 0

        texts = []
        valid_flags = []
        skipped = 0

        for p in places_data:
            parts = []
            name        = sanitize_text(p.get('name', ''), max_length=100)
            category    = sanitize_text(p.get('category', ''), max_length=50)
            description = sanitize_text(p.get('description', ''), max_length=400)
            location    = sanitize_text(p.get('location', ''), max_length=150)
            tags        = sanitize_tags(p.get('tags', []))
            ai_context  = sanitize_ai_context(p.get('ai_context', {}))

            # Skip gems with no usable data
            if not name and not description:
                skipped += 1
                texts.append('placeholder_empty_gem_no_match')  # won't match real queries
                valid_flags.append(False)
                continue

            if name:
                parts.append(name)
                parts.append(name)

            if ai_context and any(
                (isinstance(v, list) and v) or (isinstance(v, str) and v.strip())
                for v in ai_context.values()
            ):
                for key, value in ai_context.items():
                    if value and str(value).strip():
                        label = key.replace('_', ' ')
                        val_str = ', '.join(value) if isinstance(value, list) else str(value)
                        parts.append(f"{label}: {val_str}")
                        parts.append(val_str)

            if category:
                parts.append(f"Category: {category}")
            if location:
                parts.append(f"Located in {location}")
                parts.append(f"Area: {location}")
            if description:
                parts.append(description)
            if tags:
                parts.append(f"Known for: {', '.join(tags)}")

            cat_lower = category.lower() if category else ''
            if 'food' in cat_lower or 'restaurant' in cat_lower or 'cafe' in cat_lower:
                parts.append("food eat restaurant dining meal")
            elif 'tea' in cat_lower or 'chai' in cat_lower:
                parts.append("chai tea coffee tapri stall")
            elif 'temple' in cat_lower or 'mandir' in cat_lower:
                parts.append("temple mandir worship prayer spiritual historical ancient heritage")
            elif 'instagram' in cat_lower or 'photo' in cat_lower:
                parts.append("instagram photo photography aesthetic beautiful view")
            elif 'scenic' in cat_lower or 'peaceful' in cat_lower:
                parts.append("scenic peaceful quiet calm sunset sunrise nature")

            texts.append(" ".join(parts))
            valid_flags.append(True)

        # Encode into a temp matrix
        new_embeddings = model.encode(texts, show_progress_bar=False)

        # Pre-normalize so search doesn't recompute norms every time
        norms = np.linalg.norm(new_embeddings, axis=1, keepdims=True) + 1e-8
        new_embeddings = new_embeddings / norms

        # ATOMIC SWAP — replace places + embeddings + mask together
        # Prevents race condition where a search sees new places with old embeddings
        self.embeddings = new_embeddings
        self.places = places_data
        self.valid_mask = np.array(valid_flags, dtype=bool)

        usable = len(places_data) - skipped
        print(f"✅ Indexed {usable}/{len(places_data)} gems ({skipped} skipped — no usable data)")
        return len(places_data)

    # Map of area → nearby areas (so "Lanka" also allows very close areas)
    AREA_NEIGHBORS = {
        'lanka': ['lanka', 'bhu', 'nagwa', 'sunderpur', 'naria', 'durgakund'],
        'assi': ['assi', 'bhadaini', 'sonarpura', 'shivala'],
        'godowlia': ['godowlia', 'dashashwamedh', 'chowk', 'luxa', 'bansphatak'],
        'sarnath': ['sarnath', 'ashapur'],
        'bhu': ['bhu', 'lanka', 'naria', 'sunderpur'],
        'cantt': ['cantt', 'cantonment', 'sigra', 'mahmoorganj'],
        'sigra': ['sigra', 'cantt', 'rathyatra', 'mahmoorganj'],
    }

    def _area_matches(self, gem_location, target_area):
        """Check if a gem's location is in or near the target area"""
        if not gem_location or not target_area:
            return True
        loc = gem_location.lower()
        target = target_area.lower()
        # Direct match
        if target in loc:
            return True
        # Neighbor match
        neighbors = self.AREA_NEIGHBORS.get(target, [target])
        return any(n in loc for n in neighbors)

    def search(self, query, top_k=5, category_filter_intent=None, min_similarity=None,
               area_filter=None):
        """
        Search gems by semantic similarity.
        area_filter: if set, ONLY returns gems in/near that area (hard filter).
        """
        if self.embeddings is None or len(self.places) == 0:
            return []

        threshold = min_similarity if min_similarity is not None else self.MIN_SIMILARITY

        q = model.encode([query], show_progress_bar=False)[0]
        q = q / (np.linalg.norm(q) + 1e-8)
        similarities = self.embeddings @ q

        results = []
        for idx, score in enumerate(similarities):
            if self.valid_mask is not None and not self.valid_mask[idx]:
                continue

            score = float(score)
            if score < threshold:
                continue

            place = self.places[idx]
            if category_filter_intent:
                if not fuzzy_category_match(place.get('category', ''), category_filter_intent):
                    continue

            # HARD area filter — exclude gems not in/near the requested area
            if area_filter:
                if not self._area_matches(place.get('location', ''), area_filter):
                    continue

            results.append({
                **place,
                'similarity_score': score,
                'final_score': score,
            })

        results.sort(key=lambda x: x['final_score'], reverse=True)
        return results[:top_k]

    def get_by_category(self, category, limit=5):
        filtered = [p for p in self.places if p.get('category') == category]
        filtered.sort(key=lambda x: x.get('votes', 0), reverse=True)
        return filtered[:limit]


vector_index = SimpleVectorIndex()

# =====================================================
# STEP 2B: INDEX WATCHDOG
# HF Space restarts frequently on free tier.
# If autoIndexGems fails silently, vector_index stays
# empty and AI gives answers with no gem recommendations.
# This watchdog retries indexing if gems are missing.
# =====================================================

import urllib.request as _urllib_req

def _fetch_gems_directly():
    """
    Fetch gems DIRECTLY from the backend's public /api/places endpoint.
    This is the robust cold-start fix — HF pulls gems itself instead of
    asking Render to push them (which fails if Render is also asleep).
    One dependency instead of a two-service handshake.
    """
    backend_url = os.environ.get('BACKEND_URL', '')
    if not backend_url:
        print("⚠️ BACKEND_URL not set — cannot fetch gems directly")
        return False
    try:
        places_url = f"{backend_url}/api/places?limit=1000"
        req = _urllib_req.Request(places_url, method='GET')
        with _urllib_req.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode('utf-8'))

        # Handle different response shapes
        places = payload if isinstance(payload, list) else payload.get('places') or payload.get('data') or []
        if not places:
            print("⚠️ Direct fetch: /api/places returned no gems")
            return False

        # Fetch ai_context separately if backend exposes it, else proceed without
        placesData = []
        for p in places:
            placesData.append({
                '_id': p.get('id') or p.get('_id'),
                'name': p.get('name'),
                'category': p.get('category'),
                'description': p.get('description'),
                'location': p.get('location'),
                'votes': p.get('votes', 0),
                'tags': p.get('tags', []),
                'imageUrl': p.get('image_url') or p.get('imageUrl'),
                'ai_context': p.get('ai_context', {})  # if backend includes it
            })

        count = vector_index.add(placesData)
        print(f"✅ Direct fetch: indexed {count} gems from /api/places")
        return True
    except Exception as e:
        print(f"⚠️ Direct fetch failed — {e}")
        return False

def _fetch_and_index():
    """Fallback: ask backend to push gems via trigger endpoint."""
    backend_url = os.environ.get('BACKEND_URL', '')
    if not backend_url:
        return False
    try:
        index_url = f"{backend_url}/api/ai/trigger-index"
        req = _urllib_req.Request(
            index_url,
            headers={'X-Internal-Key': os.environ.get('INTERNAL_KEY', '')},
            method='POST'
        )
        with _urllib_req.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            if result.get('success'):
                print(f"✅ Trigger re-index: got {result.get('indexed', 0)} gems")
                return True
    except Exception as e:
        print(f"⚠️ Trigger failed — {e}")
    return False

def start_index_watchdog():
    """
    Fetches gems directly from /api/places on startup.
    No dependency on Render pushing — HF pulls itself.
    """
    import threading

    def _boot_and_watch():
        import time
        time.sleep(8)  # let model finish loading
        if len(vector_index.places) == 0:
            print("🔄 Startup: fetching gems directly from /api/places...")
            _fetch_gems_directly()

        retries = 0
        max_retries = 3
        while retries < max_retries:
            if len(vector_index.places) > 0:
                print(f"✅ Watchdog: {len(vector_index.places)} gems loaded — done")
                return
            time.sleep(30)
            print(f"⚠️ Watchdog: still empty (retry {retries + 1}/{max_retries})")
            if not _fetch_gems_directly():
                _fetch_and_index()  # fallback to push method
            retries += 1

        if len(vector_index.places) == 0:
            print("❌ Watchdog: failed to load gems after retries")

    thread = threading.Thread(target=_boot_and_watch, daemon=True)
    thread.start()
    print("🔍 Index watchdog started — direct fetch on boot")

# =====================================================
# TEMPLATE RESPONSE GENERATION (fallback when LLM unavailable)
# This is your ORIGINAL generate_personalized_response — kept intact
# =====================================================
def generate_personalized_response(message, intent, confidence, search_results,
                                    user_name=None, is_personalized=False, detected_area=None,
                                    preferred_categories=None, viewed_place_ids=None, saved_place_ids=None,
                                    conversation_context=None, user_memory_context=None,
                                    approved_knowledge_results=None):
    """
    Template-based response generator.
    Used as FALLBACK when LLM (Google/Mistral) is unavailable.
    This is the original v4.0 function — all logic preserved.
    """

    preferred_categories = preferred_categories or []
    viewed_place_ids = viewed_place_ids or []
    saved_place_ids = saved_place_ids or []

    # =========================================
    # GREETING (with memory-based personalization)
    # =========================================
    if intent == 'greeting':
        if user_name and is_personalized:
            if user_memory_context and user_memory_context.get("top_interests"):
                interests = user_memory_context["top_interests"]
                interest_str = interests[0] if interests else "exploring"
                greetings = [
                    f"🙏 Hey {user_name}! Welcome back! Last time you were looking for {interest_str} spots. Want more?",
                    f"🙏 Namaste {user_name}! Good to see you again! Want to continue exploring {interest_str} or try something new?",
                    f"👋 {user_name}! Based on your interests, I have some new {interest_str} recommendations. Want to hear them?"
                ]
            else:
                greetings = [
                    f"🙏 Hey {user_name}! Great to see you! What hidden gems are you looking for today?",
                    f"🙏 Namaste {user_name}! Ready to explore Varanasi? What would you like to discover?",
                ]
            return random.choice(greetings), False
        return random.choice(GREETING_RESPONSES), False

    # =========================================
    # HELP
    # =========================================
    if intent == 'help':
        help_text = """🤖 **I can help you with:**
• 🍜 **Food** - Hidden food spots, street food, restaurants
• ☕ **Chai** - Best tea stalls locals love
• 🛕 **Temples** - Peaceful temples, timings, tips
• 📸 **Photos** - Instagram-worthy hidden spots
• 🌅 **Ghats** - Sunrise/sunset spots, quiet ghats
• 🚗 **Transport** - Auto fares, how to reach places
• 👗 **Shopping** - Banarasi sarees, markets
• 🗓️ **Planning** - Itineraries, best time to visit
• 🎉 **Festivals** - Dev Deepawali, Holi, etc.
• 🗣️ **Hindi** - Useful phrases for travelers

**Try asking:**
• "Best chai near Lanka"
• "Peaceful temples for meditation"
• "Auto fare from Assi to Godowlia"
• "Plan my 1 day in Varanasi"

What would you like to know? 😊"""
        return help_text, False

    # =========================================
    # ABOUT PLATOPY (explicit identity handler)
    # =========================================
    if intent == 'about_platopy':
        about_response = """🤖 I'm **PlatoPY** — your AI guide to Varanasi's hidden gems!

I was created by the **Platopy team** to help travelers and locals discover the best hidden spots in Varanasi — places that only locals know about.

**What I can do:**
• Find hidden food spots, chai stalls, temples, photo spots
• Give personalized recommendations based on your taste
• Understand Hindi, Hinglish, and English
• Learn from community feedback to get smarter over time

I search through **real places posted by locals** and community-verified tips. The more people use Platopy, the smarter I get! 🧠

Ask me anything about Varanasi — I'm here to help! 😊"""
        if user_name:
            about_response = f"Hey {user_name}! " + about_response
        return about_response, False

    # =========================================
    # KNOWLEDGE-ONLY INTENTS
    # =========================================
    if intent in KNOWLEDGE_ONLY_INTENTS:
        kb_response, kb_intent = get_knowledge_response(message)
        if kb_response:
            if user_name and is_personalized:
                kb_response = f"Here's what I found for you, {user_name}! 😊\n\n" + kb_response
            return kb_response, False

    # =========================================
    # GEMS DATABASE FIRST
    # =========================================
    if search_results and len(search_results) > 0:
        headers = {
            'food_recommendation': "🍜 **Hidden Food Gems:**",
            'tea_recommendation': "☕ **Best Chai Spots (Local Favorites):**",
            'temple_recommendation': "🛕 **Hidden Temple Gems:**",
            'photo_spot': "📸 **Instagram-Worthy Hidden Spots:**",
            'scenic_location': "🌅 **Peaceful Scenic Gems:**",
            'dating_spot': "❤️ **Romantic Hidden Spots:**",
            'general': "🌟 **Hidden Gems for You:**"
        }

        if user_name and is_personalized:
            response = f"Hey {user_name}! " + headers.get(intent, "🌟 **Here are the best hidden gems:**")
        else:
            response = headers.get(intent, "🌟 **Here are the best hidden gems:**")

        if detected_area:
            response += f" (near {detected_area.title()})"
        response += "\n\n"

        new_places_count = 0
        for i, place in enumerate(search_results[:5], 1):
            place_id = place.get('_id', '')
            is_new = place_id not in viewed_place_ids and place_id not in saved_place_ids
            if is_new:
                new_places_count += 1
            new_badge = " 🆕" if is_new and is_personalized else ""

            response += f"**{i}. {place['name']}**{new_badge}\n"
            response += f"📍 {place.get('location', 'Varanasi')}\n"
            response += f"⭐ {place.get('votes', 0)} community votes\n"
            desc = place.get('description', '')
            if len(desc) > 120:
                desc = desc[:120] + "..."
            response += f"✨ {desc}\n\n"

        if is_personalized and new_places_count > 0:
            response += f"\n🎯 *Found {new_places_count} NEW places you haven't explored yet!*\n"

        # Supplement with approved community knowledge
        if approved_knowledge_results:
            high_relevance = [k for k in approved_knowledge_results if k.get("relevance", 0) > 0.5]
            if high_relevance:
                response += "\n💡 **Community Tips:**\n"
                for tip in high_relevance[:2]:
                    response += f"• {tip['text'][:150]}\n"

        tips = {
            'food_recommendation': "\n💡 **Local Tip:** Ask 'Bhaiya, aapka special kya hai?' for the best dishes!",
            'tea_recommendation': "\n💡 **Local Tip:** Ask for 'kadak chai' (strong tea)!",
            'temple_recommendation': "\n💡 **Local Tip:** Visit early morning (6-8 AM) for peace.",
            'photo_spot': "\n💡 **Local Tip:** Golden hour (6-7 AM or 5-6 PM) gives the best photos!",
            'scenic_location': "\n💡 **Local Tip:** Weekday mornings are most peaceful.",
            'dating_spot': "\n💡 **Local Tip:** Sunset boat rides are magical for couples! (₹300-500)"
        }

        if not approved_knowledge_results:
            response += tips.get(intent, "\n💡 **Tip:** These are community-verified hidden gems!")

        response += "\n\nWant more details about any place? 😊"

        # Follow-up awareness
        if conversation_context and conversation_context.get("turn_count", 0) > 1:
            response += "\n💬 *You can ask follow-ups like 'any near Lanka?' or 'cheaper options?'*"

        return response, True

    # =========================================
    # APPROVED COMMUNITY KNOWLEDGE
    # =========================================
    if approved_knowledge_results:
        relevant = [k for k in approved_knowledge_results if k.get("relevance", 0) > 0.4]
        if relevant:
            response = "💡 **From our community:**\n\n"
            for tip in relevant[:3]:
                response += f"• {tip['text']}\n"
                if tip.get("area"):
                    response += f"  📍 Area: {tip['area'].title()}\n"
            response += "\n📚 *These tips are from verified locals!*"

            if user_name:
                response = f"Hey {user_name}! " + response

            return response, False

    # =========================================
    # HYPERLOCAL KNOWLEDGE LAYERS
    # =========================================
    hyperlocal_result = knowledge_manager.query(message, min_confidence=0.70)
    if hyperlocal_result:
        answer, conf, source_layer = hyperlocal_result
        if user_name:
            answer = f"{user_name}, here's what I found! 😊\n\n" + answer
        answer += f"\n\n📚 *Source: {source_layer}*"
        return answer, False

    # =========================================
    # GENERAL KNOWLEDGE BASE
    # =========================================
    kb_response, kb_intent = get_knowledge_response(message)
    if kb_response:
        if user_name:
            kb_response = f"Here's what I found, {user_name}! 😊\n\n" + kb_response
        if intent in GEMS_SEARCH_INTENTS:
            kb_response += "\n\n---\n💡 *No specific gems indexed yet for this query. Share your favorites on Platopy!*"
        return kb_response, False

    # =========================================
    # FINAL FALLBACK
    # =========================================
    if user_name:
        return f"Hmm {user_name}, I'm not sure about that. Try asking about hidden food spots, chai stalls, temples, or travel tips! 😊", False
    return random.choice(FALLBACK_RESPONSES), False


# =====================================================
# API ENDPOINTS
# =====================================================
@app.route('/')
def home():
    return jsonify({
        'service': 'Platopy ML Service',
        'version': '5.0-rag-self-learning',
        'status': 'running',
        'priority': 'Gems DB → Approved Knowledge → Hyperlocal Layers → General KB',
        'features': [
            'Semantic Search (Vector Embeddings)',
            'Intent Detection (15+ intents)',
            'Tier 1: Gems Database (User-generated)',
            'Tier 1.5: Approved Community Knowledge (ChromaDB)',
            'Tier 2: 7 Hyperlocal Knowledge Layers',
            'Tier 3: General Knowledge Base',
            'Phase 1: Memory & Conversation Context',
            'Phase 2: Feedback Loop & Admin Queue',
            'Phase 3: Knowledge Pipeline + Supabase Persistence',
            'Phase 5: Hinglish Detection',
            'Phase 5: Proactive Suggestions',
            'Phase 5: Time-Aware Recommendations',
            'Phase 5: Budget-Aware Filtering',
            'Phase 5: Itinerary Builder',
            'Phase 5: Sentiment Detection',
            'RAG: Google Gemini + Mistral LLM',
            'Personalization Engine',
            'Follow-up Detection'
        ],
        'self_learning': {
            'memory': memory.get_stats(),
            'feedback': feedback.get_overall_stats(),
            'active_sessions': conversations.get_stats()['active_sessions']
        },
        'knowledge_layers': knowledge_manager.get_available_layers(),
        'indexed_places': len(vector_index.places),
        'llm': llm.get_stats(),
        'skills': skills.get_stats()
    })


@app.route('/health')
def health():
    return jsonify({
        'status': 'healthy',
        'model': 'all-MiniLM-L6-v2',
        'indexed_gems': len(vector_index.places),
        'knowledge_base': 'loaded',
        'self_learning': 'active',
        'phase': 5,
        'rag_enabled': len(llm.providers) > 0,
        'llm': llm.get_stats(),
        'skills': skills.get_stats(),
        'intent_classifier': intent_classifier.get_stats(),
        'memory_conversations': memory.get_stats()['total_conversations'],
        'approved_knowledge': memory.get_stats()['total_approved_knowledge'],
        'knowledge_pipeline': {
            'supabase_connected': pipeline.supabase_available,
            'trending_topics': len(pipeline.trending_topics),
            'knowledge_gaps': len(pipeline.knowledge_gaps)
        }
    })


@app.route('/chat', methods=['POST'])
def chat():
    """
    Main chat endpoint - RAG + SELF-LEARNING EDITION (v5.0)
    """
    try:
        # force=True accepts JSON regardless of Content-Type header
        # silent=True returns None instead of raising 415 on bad content type
        data = request.get_json(force=True, silent=True) or {}
        message = data.get('message', '').strip()
        user_id = data.get('user_id') or data.get('userId') or 'anonymous'
        session_id = data.get('sessionId') or f"session_{user_id}_{int(time.time())}"
        preferences = data.get('preferences')

        if not message:
            return jsonify({'success': False, 'error': 'Message is required'}), 400

        # Cap message length to prevent oversized embeddings / prompt abuse
        if len(message) > 1000:
            message = message[:1000]

        # =========================================
        # COLD START CHECK (non-blocking)
        # If gems aren't loaded yet, trigger a direct fetch in the
        # background and return a quick warming message instead of
        # blocking the worker for 20 seconds.
        # =========================================
        if len(vector_index.places) == 0:
            import threading as _threading
            _threading.Thread(target=_fetch_gems_directly, daemon=True).start()
            warming_msg = ("I'm just waking up and loading the latest spots! 🌅 "
                           "Give me about 30 seconds and ask again — I'll have all "
                           "the hidden gems ready for you!")
            return jsonify({
                'success': True,
                'response': warming_msg,
                'intent': 'warming_up',
                'confidence': 1.0,
                'session_id': session_id,
                'recommendations': [],
                'response_source': 'warming'
            })

        start_time = time.time()

        # =========================================
        # STEP 1: Update user memory profile
        # =========================================
        user_name = None
        preferred_categories = []
        preferred_areas = []
        viewed_place_ids = []
        saved_place_ids = []
        is_personalized = False

        if preferences:
            user_name = preferences.get('userName')
            preferred_categories = preferences.get('topCategories', [])
            preferred_areas = preferences.get('topAreas', [])
            viewed_place_ids = preferences.get('viewedPlaceIds', [])
            saved_place_ids = preferences.get('savedPlaceIds', [])
            is_personalized = preferences.get('totalInteractions', 0) >= 3

        # Classify intent (Hybrid: embedding → LLM → keyword fallback)
        intent, confidence, classify_method = intent_classifier.classify(
            message, keyword_fallback_fn=classify_intent
        )
        detected_area = detect_area(message)

        # Update memory profile (learns preferences over time)
        memory.update_profile_from_query(user_id, message, intent, detected_area, user_name)

        # =========================================
        # ITINERARY PLANNING FLOW (multi-turn)
        # Intercepts before normal processing when in planning mode
        # =========================================
        itinerary_mode = None       # None | 'questions' | 'build' | 'refine'
        itinerary_preferences = {}
        itinerary_refinement = None

        # Case 1: Already in planning mode — handle the answer
        if itinerary_planner.is_in_planning(session_id):
            # Check if user is approving (ends planning)
            if itinerary_planner.is_approval(session_id, message):
                itinerary_planner.end_planning(session_id)
                # Let it fall through to a normal friendly response
                quick_reply = "Awesome! Enjoy exploring Varanasi! 😊 Feel free to ask me anything else — food spots, chai, temples, or another plan!"
                return jsonify({
                    'success': True, 'response': quick_reply,
                    'intent': 'itinerary', 'confidence': 0.9,
                    'conversation_id': memory.store_conversation(
                        user_id, message, quick_reply, 'itinerary', 0.9, detected_area, 'itinerary'
                    ),
                    'session_id': session_id, 'recommendations': [],
                    'response_source': 'itinerary_planner'
                })

            # Check if user wants to refine the built itinerary
            elif itinerary_planner.is_refinement(session_id, message):
                refine_data = itinerary_planner.handle_refinement(session_id, message)
                itinerary_mode = 'refine'
                itinerary_preferences = refine_data['preferences']
                itinerary_refinement = refine_data['refinement']
                intent = 'itinerary'

            # Otherwise — it's an answer to a preference question
            else:
                result = itinerary_planner.handle_answer(session_id, message)
                if result['action'] == 'ask_next':
                    # Ask the next question, no gem search needed
                    return jsonify({
                        'success': True, 'response': result['question'],
                        'intent': 'itinerary', 'confidence': 0.95,
                        'conversation_id': memory.store_conversation(
                            user_id, message, result['question'], 'itinerary', 0.95, detected_area, 'itinerary'
                        ),
                        'session_id': session_id, 'recommendations': [],
                        'response_source': 'itinerary_planner'
                    })
                elif result['action'] == 'build_itinerary':
                    # All questions answered — build it
                    itinerary_mode = 'build'
                    itinerary_preferences = result['preferences']
                    intent = 'itinerary'

        # Case 2: Fresh itinerary request — start the question flow
        elif intent == 'itinerary' and itinerary_planner.is_planning_trigger(message):
            first_q = itinerary_planner.start_planning(session_id, message)
            return jsonify({
                'success': True, 'response': first_q,
                'intent': 'itinerary', 'confidence': 0.95,
                'conversation_id': memory.store_conversation(
                    user_id, message, first_q, 'itinerary', 0.95, detected_area, 'itinerary'
                ),
                'session_id': session_id, 'recommendations': [],
                'response_source': 'itinerary_planner'
            })

        # =========================================
        # STEP 2: Check conversation context (follow-ups)
        # =========================================
        conversation_context = conversations.get_context(session_id)
        follow_up = conversations.detect_follow_up_intent(session_id, message)

        # Resolve follow-up references
        if follow_up.get("is_follow_up"):
            if follow_up.get("resolved_intent") and intent == "general":
                intent = follow_up["resolved_intent"]
            if follow_up.get("resolved_area") and not detected_area:
                detected_area = follow_up["resolved_area"]

        # =========================================
        # STEP 3: Get user memory context
        # =========================================
        user_memory_context = memory.get_user_history_summary(user_id)
        past_context = memory.get_relevant_context(user_id, message, n_results=3)

        # =========================================
        # STEP 4: Search approved community knowledge
        # (Only for gem-search intents, not for chat/knowledge queries)
        # =========================================
        approved_knowledge_results = []
        if intent in GEMS_SEARCH_INTENTS:
            approved_knowledge_results = memory.search_approved_knowledge(
                message, n_results=3,
                category=intent
            )

        # =========================================
        # STEP 5: Search gems database
        # (Only when user is asking for PLACES/SPOTS — not for general chat)
        # =========================================
        search_results = []

        if intent in GEMS_SEARCH_INTENTS and len(vector_index.places) > 0:
            search_query = message
            if detected_area:
                search_query = f"{message} {detected_area}"

            # Itinerary: pull a DIVERSE mix across categories
            # so the LLM can build a full day plan with real gems
            if intent == 'itinerary':
                # CRITICAL: for build/refine, the raw `message` is just the
                # user's last answer (e.g. "no") — NOT a useful search query.
                # Build the query from collected preferences instead.
                if itinerary_mode == 'build' and itinerary_preferences:
                    pref_words = [
                        v for v in itinerary_preferences.values()
                        if v and str(v).strip().lower() not in ('no', 'nah', 'nope', 'skip', 'none', 'nothing')
                    ]
                    itinerary_search_query = " ".join(pref_words) if pref_words else "best places to visit in Varanasi"
                elif itinerary_mode == 'refine' and itinerary_refinement:
                    itinerary_search_query = itinerary_refinement
                else:
                    itinerary_search_query = "best places to visit in Varanasi"

                diverse_results = []
                seen_ids = set()
                # Pull top gems from each key category
                for cat_intent in ['temple_recommendation', 'food_recommendation',
                                     'scenic_location', 'photo_spot', 'tea_recommendation']:
                    cat_gems = vector_index.search(
                        itinerary_search_query, top_k=3, category_filter_intent=cat_intent
                    )
                    for g in cat_gems:
                        gid = g.get('_id')
                        if gid not in seen_ids:
                            seen_ids.add(gid)
                            diverse_results.append(g)
                # Sort by votes so best gems appear first
                diverse_results.sort(key=lambda x: x.get('votes', 0), reverse=True)
                search_results = diverse_results[:8]  # up to 8 for a full itinerary

                # Fallback: if preferences were too specific and returned very
                # few gems, retry with the generic query to ensure a full itinerary
                if len(search_results) < 4 and itinerary_search_query != "best places to visit in Varanasi":
                    fallback_results = []
                    fallback_seen = set(seen_ids)
                    for cat_intent in ['temple_recommendation', 'food_recommendation',
                                         'scenic_location', 'photo_spot', 'tea_recommendation']:
                        cat_gems = vector_index.search(
                            "best places to visit in Varanasi", top_k=3, category_filter_intent=cat_intent
                        )
                        for g in cat_gems:
                            gid = g.get('_id')
                            if gid not in fallback_seen:
                                fallback_seen.add(gid)
                                fallback_results.append(g)
                    combined = search_results + fallback_results
                    combined.sort(key=lambda x: x.get('votes', 0), reverse=True)
                    search_results = combined[:8]

            # Use fuzzy category matching (passes intent name, not hardcoded string)
            # context_search: skip category filter, search all gems
            elif intent == 'context_search':
                search_results = vector_index.search(
                    search_query, top_k=10, category_filter_intent=None,
                    area_filter=detected_area
                )
                # Fallback: if area filter too strict, drop it
                if len(search_results) < 2 and detected_area:
                    search_results = vector_index.search(search_query, top_k=10, category_filter_intent=None)
            else:
                cat_filter = intent if intent != 'general' else None
                # First try WITH hard area filter (if area was mentioned)
                search_results = vector_index.search(
                    search_query, top_k=10, category_filter_intent=cat_filter,
                    area_filter=detected_area
                )

                # Fallback 1: area filter too strict → keep category, drop area
                # (better to show right-category gems from other areas than wrong-category)
                if len(search_results) < 2 and detected_area:
                    search_results = vector_index.search(
                        search_query, top_k=10, category_filter_intent=cat_filter
                    )

                # NOTE: We deliberately do NOT drop the category filter.
                # Showing chaat shops for a tea query is worse than showing fewer results.
                # If category has few gems, the LLM will be honest about it.

            # Re-ranking: apply boosts to final_score, NEVER touch similarity_score
            if search_results:
                msg_lower = message.lower()
                for result in search_results:
                    place_id = result.get('_id', '')
                    base_score = result.get('similarity_score', 0)  # pure cosine
                    boost = 0.0

                    # Explicit area boost — applies to ALL users, not just personalized
                    # (fixes weak area handling — string-append barely shifts the vector)
                    if detected_area:
                        place_loc = result.get('location', '').lower()
                        if detected_area.lower() in place_loc:
                            boost += 0.12

                    # Vote weighting — popular gems get a small nudge
                    votes = result.get('votes', 0) or 0
                    if votes > 0:
                        # Log-scaled so a gem with 100 votes doesn't dominate
                        boost += min(0.08, 0.02 * (votes ** 0.5) / 3)

                    # Personalization boosts (logged-in users)
                    if is_personalized:
                        if result.get('category') in preferred_categories:
                            boost += 0.10
                        place_location = result.get('location', '').lower()
                        for pref_area in preferred_areas:
                            if pref_area.lower() in place_location:
                                boost += 0.05
                        if place_id in viewed_place_ids:
                            boost -= 0.15
                        if place_id in saved_place_ids:
                            boost -= 0.25

                    # AI context boost for context_search
                    ai_context = result.get('ai_context', {})
                    if ai_context and intent == 'context_search':
                        for key, value in ai_context.items():
                            val_str = ', '.join(value).lower() if isinstance(value, list) else str(value).lower()
                            if any(word in val_str for word in msg_lower.split() if len(word) > 3):
                                boost += 0.15
                                break

                    # final_score = cosine + boosts (similarity_score stays pure)
                    result['final_score'] = base_score + boost
                    result['boost_applied'] = round(boost, 3)

                # Itinerary keeps its diverse vote-sorted order (up to 8 gems)
                if intent != 'itinerary':
                    search_results.sort(key=lambda x: x['final_score'], reverse=True)
                    search_results = search_results[:5]

        # =========================================
        # STEP 6: Check for rephrase/mistake
        # =========================================
        session_data = conversations.get_or_create_session(session_id, user_id)
        rephrase_check = feedback.check_for_rephrase(
            user_id, intent, message, session_data.get("turns", [])
        )

        # =========================================
        # STEP 6b: Run Skill Expansion (Phase 5)
        # =========================================
        skills_result = skills.process(
            message=message,
            intent=intent,
            detected_area=detected_area,
            user_id=user_id,
            user_name=user_name,
            session_turns=session_data.get("turns", [])
        )

        # =========================================
        # STEP 7: Generate response (RAG + LLM)
        # Tries LLM first, falls back to template
        # =========================================
        response_text, used_gems, llm_info = llm_generator.generate(
            message=message,
            intent=intent,
            confidence=confidence,
            search_results=search_results,
            user_name=user_name,
            is_personalized=is_personalized,
            detected_area=detected_area,
            approved_knowledge_results=approved_knowledge_results,
            conversation_context=conversation_context,
            user_memory_context=user_memory_context,
            skills_result=skills_result,
            # Itinerary planning context
            itinerary_mode=itinerary_mode,
            itinerary_preferences=itinerary_preferences,
            itinerary_refinement=itinerary_refinement,
            # Pass old template function as fallback
            template_fallback_fn=generate_personalized_response,
            # Extra kwargs for template fallback
            preferred_categories=preferred_categories,
            viewed_place_ids=viewed_place_ids,
            saved_place_ids=saved_place_ids
        )

        # If we just built/refined an itinerary, save it and append the vibe-check question
        if itinerary_mode in ('build', 'refine'):
            itinerary_planner.save_itinerary(session_id, response_text)
            if not any(phrase in response_text.lower() for phrase in ['suit your vibe', 'want me to change', 'like me to change']):
                response_text += "\n\n✨ Does this suit your vibe? Or want me to change anything — the food spots, temples, timing, or add something else? Just tell me!"

        # If rephrase detected, acknowledge it
        if rephrase_check.get("is_rephrase") and rephrase_check.get("reason") == "explicit_correction":
            response_text = "I understand, let me try again! 🙏\n\n" + response_text

        # =========================================
        # STEP 7b: Enhance response with skills (Phase 5)
        # Only apply template-style enhancements if LLM wasn't used
        # (LLM already has skills context baked into its prompt)
        # =========================================
        if llm_info.get('source') == 'template':
            response_text = skills.enhance_response(response_text, skills_result)
        elif not llm_info.get('knowledge_layer_used'):
            # LLM used but no knowledge layer data — safe to add proactive suggestion
            if skills_result.get('proactive_suggestion'):
                response_text += f"\n\n{skills_result['proactive_suggestion']}"
        # If knowledge_layer_used: skip all enhancements — answer is already precise

        response_time = time.time() - start_time

        # =========================================
        # OUTPUT GUARD: strip any leaked admin context
        # LLMs sometimes echo labeled data ("Admin Context:", raw JSON, scores)
        # Remove these before sending to the user
        # =========================================
        response_text = _strip_leaked_context(response_text)

        # =========================================
        # STEP 8: Store conversation in memory
        # =========================================
        conversation_id = memory.store_conversation(
            user_id=user_id,
            message=message,
            response=response_text,
            intent=intent,
            confidence=confidence,
            detected_area=detected_area,
            source='gems_database' if used_gems else 'knowledge_base'
        )

        # STEP 8b: Persist to Supabase (Phase 3)
        pipeline.persist_conversation(
            conversation_id=conversation_id,
            user_id=user_id,
            user_name=user_name,
            message=message,
            response=response_text,
            intent=intent,
            confidence=confidence,
            detected_area=detected_area,
            source='gems_database' if used_gems else 'knowledge_base',
            response_time_ms=round(response_time * 1000),
            is_follow_up=follow_up.get("is_follow_up", False)
        )

        # STEP 8c: Detect knowledge gaps (Phase 3)
        if not used_gems:
            pipeline.detect_knowledge_gap(
                message=message,
                intent=intent,
                detected_area=detected_area,
                had_results=bool(search_results),
                source='knowledge_base'
            )

        # Update session context
        place_names = [r.get('name', '') for r in search_results[:3]] if search_results else []
        conversations.add_turn(
            session_id=session_id,
            user_message=message,
            ai_response=response_text,
            intent=intent,
            detected_area=detected_area,
            places_mentioned=place_names,
            user_id=user_id
        )

        # =========================================
        # STEP 9: Check for community tips
        # =========================================
        tip_detected = feedback.submit_tip(
            user_id, user_name, message, intent, detected_area
        )

        # Save profiles periodically (Phase 3: also persist to Supabase)
        query_count = memory.user_profiles.get(user_id, {}).get("total_queries", 0)
        if query_count % 5 == 0:
            memory.save_profiles()
            # Persist to Supabase
            if user_id != 'anonymous':
                profile_data = memory.user_profiles.get(user_id, {})
                pipeline.persist_user_profile(user_id, profile_data)

        return jsonify({
            'success': True,
            'response': response_text,
            'intent': intent,
            'confidence': confidence,
            'personalized': is_personalized,
            'userName': user_name,
            'source': 'gems_database' if used_gems else 'knowledge_base',
            'area_detected': detected_area,
            'conversation_id': conversation_id,
            'session_id': session_id,
            'is_follow_up': follow_up.get("is_follow_up", False),
            'response_time_ms': round(response_time * 1000),
            'recommendations': [
                {
                    'place_id': r.get('_id'),
                    'name': r.get('name'),
                    'category': r.get('category'),
                    'location': r.get('location'),
                    'votes': r.get('votes', 0),
                    'imageUrl': r.get('imageUrl') or r.get('image_url'),
                    'score': r.get('final_score') or r.get('similarity_score', 0)
                }
                for r in search_results[:3]
            ] if search_results else [],
            'tip_detected': bool(tip_detected),
            # Phase 5 + RAG metadata
            'language_detected': skills_result['language']['language'],
            'hindi_ratio': skills_result['language']['hindi_ratio'],
            'sentiment': skills_result['sentiment']['sentiment'],
            'budget_detected': skills_result['budget'].get('level'),
            'is_best_time': skills_result.get('is_best_time', False),
            'llm_provider': llm_info.get('provider', 'template'),
            'llm_model': llm_info.get('model', 'template'),
            'llm_latency_ms': llm_info.get('latency_ms', 0),
            'response_source': llm_info.get('source', 'template'),
            'skills_active': True,
            'classify_method': classify_method
        })

    except Exception as e:
        print(f"❌ Chat error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'response': "Something went wrong. Please try again! 🙏",
            'error': str(e)
        }), 500


# =====================================================
# FEEDBACK ENDPOINT (with Phase 3 knowledge quality)
# =====================================================
@app.route('/feedback', methods=['POST'])
def submit_feedback():
    try:
        data = request.get_json(force=True, silent=True) or {}
        conversation_id = data.get('conversation_id')
        user_id = data.get('user_id') or data.get('userId', 'anonymous')
        feedback_type = data.get('feedback')

        if not conversation_id or feedback_type not in ['good', 'bad']:
            return jsonify({
                'success': False,
                'error': 'conversation_id and feedback (good/bad) required'
            }), 400

        entry = feedback.record_feedback(
            conversation_id=conversation_id,
            user_id=user_id,
            feedback_type=feedback_type,
            message=data.get('message'),
            intent=data.get('intent'),
            source=data.get('source'),
            response_text=data.get('response_text')
        )

        # Phase 3: Update knowledge quality scores
        pipeline.update_knowledge_quality(conversation_id, feedback_type)

        # Phase 3: Auto-extract knowledge from good conversations
        if feedback_type == 'good':
            pipeline.auto_extract_knowledge(
                conversation_id=conversation_id,
                message=data.get('message', ''),
                response=data.get('response_text', ''),
                intent=data.get('intent', ''),
                detected_area=data.get('area', ''),
                feedback_type='good'
            )

        return jsonify({
            'success': True,
            'message': 'Feedback recorded! Thank you 🙏',
            'feedback': entry
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# =====================================================
# ADMIN ENDPOINTS (Phase 3 + Phase 5 + RAG)
# =====================================================
@app.route('/admin/knowledge-pipeline', methods=['GET'])
def admin_knowledge_pipeline():
    """Phase 3: Knowledge pipeline stats"""
    admin_key = request.headers.get('X-Admin-Key')
    if admin_key != 'platopy-admin-2025':
        return jsonify({'error': 'Unauthorized'}), 401

    return jsonify({
        'success': True,
        'pipeline': pipeline.get_knowledge_stats(),
        'memory': memory.get_stats(),
        'feedback': feedback.get_overall_stats()
    })


@app.route('/admin/skills', methods=['GET'])
def admin_skills():
    """Phase 5: Skills stats"""
    admin_key = request.headers.get('X-Admin-Key')
    if admin_key != 'platopy-admin-2025':
        return jsonify({'error': 'Unauthorized'}), 401

    time_context = skills.get_time_context()

    return jsonify({
        'success': True,
        'skills': skills.get_stats(),
        'current_time': {
            'ist': time_context['ist_time'],
            'period': time_context['time_of_day'],
            'season': time_context['season']
        }
    })


@app.route('/admin/llm', methods=['GET'])
def admin_llm():
    """RAG: LLM provider stats"""
    admin_key = request.headers.get('X-Admin-Key')
    if admin_key != 'platopy-admin-2025':
        return jsonify({'error': 'Unauthorized'}), 401

    return jsonify({
        'success': True,
        'llm': llm.get_stats(),
        'rag_enabled': len(llm.providers) > 0,
        'providers': [
            {
                'name': p['name'],
                'model': p['model'],
                'available': p['available']
            }
            for p in llm.providers
        ]
    })


# =====================================================
# EXISTING ENDPOINTS (unchanged from v4.0)
# =====================================================
@app.route('/search', methods=['GET'])
def search():
    try:
        query = request.args.get('q', '')
        category = request.args.get('category')
        limit = int(request.args.get('limit', 10))
        if not query:
            return jsonify({'success': True, 'results': [], 'message': 'Empty query'})
        results = vector_index.search(query, top_k=limit, category_filter=category)
        return jsonify({'success': True, 'query': query, 'results': results, 'count': len(results)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/index', methods=['POST'])
def index_places():
    try:
        data = request.get_json(force=True, silent=True) or {}
        places = data.get('places', [])
        if not places:
            return jsonify({'success': False, 'error': 'No places provided'}), 400
        count = vector_index.add(places)
        print(f"✅ Indexed {count} gems for semantic search")
        return jsonify({'success': True, 'indexed': count, 'message': f'Successfully indexed {count} places'})
    except Exception as e:
        print(f"❌ Index error: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/feed', methods=['GET'])
def get_feed():
    try:
        user_id = request.args.get('user_id') or request.args.get('userId')
        limit = int(request.args.get('limit', 20))
        places = sorted(vector_index.places, key=lambda x: x.get('votes', 0), reverse=True)
        return jsonify({'success': True, 'feed': places[:limit], 'personalized': False})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/interaction', methods=['POST'])
def record_interaction():
    try:
        data = request.get_json(force=True, silent=True) or {}
        user_id = data.get('user_id') or data.get('userId')
        place_id = data.get('place_id') or data.get('placeId')
        interaction_type = data.get('type')
        if user_id:
            if user_id not in user_preferences:
                user_preferences[user_id] = {'views': [], 'saves': []}
            if interaction_type == 'view':
                user_preferences[user_id]['views'].append(place_id)
            elif interaction_type == 'save':
                user_preferences[user_id]['saves'].append(place_id)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@app.route('/knowledge', methods=['GET'])
def get_knowledge():
    return jsonify({
        'priority': 'gems → approved_knowledge → hyperlocal → general',
        'areas': get_all_areas(),
        'gems_intents': GEMS_SEARCH_INTENTS,
        'knowledge_intents': KNOWLEDGE_ONLY_INTENTS,
        'indexed_gems': len(vector_index.places),
        'approved_knowledge': memory.get_stats()['total_approved_knowledge']
    })


# =====================================================
# MAIN
# =====================================================
if __name__ == '__main__':
    import os
    port = int(os.getenv('PORT', 7860))
    print("\n🚀 Starting Platopy ML Service v5.0 - RAG + Self-Learning Edition")
    print("=" * 60)
    print("📊 Response Priority:")
    print("   1. Gems Database (user-generated)")
    print("   2. Approved Community Knowledge (ChromaDB)")
    print("   3. Hyperlocal Knowledge Layers")
    print("   4. General Knowledge Base")
    print(f"📚 Knowledge Layers: {len(knowledge_manager.layers)} active")
    print(f"🧠 Memory: {memory.get_stats()['total_conversations']} conversations stored")
    print(f"📚 Approved Knowledge: {memory.get_stats()['total_approved_knowledge']} entries")
    print(f"📊 Feedback entries: {feedback.get_overall_stats()['total_feedback']}")
    print(f"🤖 LLM Providers: {len(llm.providers)} active")
    print(f"🚀 Skills: {skills.get_stats()['skills_active']} active")
    print(f"📦 Supabase: {'connected' if pipeline.supabase_available else 'offline (in-memory only)'}")
    print(f"📍 Area Guide: {len(AREA_GUIDE)} areas loaded")
    print(f"🌐 Running on port {port}")
    print("=" * 60)
    # Start index watchdog — detects and recovers from silent indexing failures
    start_index_watchdog()
    app.run(host='0.0.0.0', port=port, debug=False)