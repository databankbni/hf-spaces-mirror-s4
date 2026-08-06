# =====================================================
# PLATOPY PHASE 5 - Skill Expansion Engine
# =====================================================
# New AI capabilities:
#   1. Hindi/English mixed-language detection & response
#   2. Proactive suggestions ("Since you liked X, try Y...")
#   3. Time-aware recommendations (morning/evening/season)
#   4. Budget-aware filtering (cheap/premium signals)
#   5. Itinerary builder from conversation history
#   6. Sentiment-aware responses (excited/confused/frustrated)
# =====================================================

import re
import random
from datetime import datetime, timedelta


class SkillExpansion:
    """
    Phase 5: Skill Expansion Engine
    
    Plugs into the existing chat pipeline to add new capabilities
    without modifying the core intent/response flow.
    """
    
    def __init__(self, memory_store=None):
        self.memory = memory_store
        
        print("🚀 Phase 5: Skill Expansion Engine initialized")
        print("   🗣️ Hinglish detection")
        print("   💡 Proactive suggestions")
        print("   🕐 Time-aware recommendations")
        print("   💰 Budget-aware filtering")
        print("   🗺️ Itinerary builder")
        print("   😊 Sentiment detection")
    
    # =====================================================
    # SKILL 1: HINDI/ENGLISH (HINGLISH) DETECTION
    # =====================================================
    
    # Common Hindi words users mix with English
    HINDI_WORDS = {
        # Greetings
        'namaste': 'namaste', 'namaskar': 'namaskar', 'pranam': 'pranam',
        # Food
        'khana': 'food', 'peena': 'drink', 'meetha': 'sweet', 'teekha': 'spicy',
        'garam': 'hot', 'thanda': 'cold', 'paani': 'water', 'roti': 'bread',
        'sabzi': 'vegetables', 'daal': 'lentils', 'chawal': 'rice',
        'nashta': 'breakfast', 'tiffin': 'lunch box', 'pakora': 'fritters',
        'samosa': 'samosa', 'jalebi': 'jalebi', 'paan': 'betel leaf',
        'lassi': 'yogurt drink', 'nimbu': 'lemon', 'adrak': 'ginger',
        # Places
        'mandir': 'temple', 'masjid': 'mosque', 'ghat': 'riverbank steps',
        'bazaar': 'market', 'chowk': 'intersection', 'gali': 'lane',
        'mohalla': 'neighborhood', 'nadi': 'river', 'pul': 'bridge',
        'sadak': 'road', 'maidan': 'ground/field',
        # Descriptions
        'accha': 'good', 'bahut': 'very', 'sasta': 'cheap', 'mehenga': 'expensive',
        'sundar': 'beautiful', 'purana': 'old', 'naya': 'new',
        'bada': 'big', 'chhota': 'small', 'paas': 'near', 'door': 'far',
        'sab': 'all', 'kuch': 'some', 'kahan': 'where', 'kab': 'when',
        'kaise': 'how', 'kyun': 'why', 'kitna': 'how much', 'kaun': 'who',
        # Transport
        'auto': 'auto-rickshaw', 'riksha': 'rickshaw',
        'thela': 'cart', 'cycle': 'bicycle',
        # Time
        'subah': 'morning', 'dopahar': 'afternoon', 'shaam': 'evening',
        'raat': 'night', 'kal': 'tomorrow/yesterday', 'aaj': 'today',
        'abhi': 'now', 'baad': 'later',
        # Actions
        'dekho': 'see/look', 'batao': 'tell', 'dikhao': 'show',
        'chalein': 'lets go', 'chalo': 'lets go', 'aao': 'come',
        'jao': 'go', 'khao': 'eat', 'piyo': 'drink',
        'bhai': 'brother', 'bhaiya': 'brother', 'didi': 'sister',
        'yaar': 'friend', 'dost': 'friend',
    }
    
    # Hindi sentence patterns (Devanagari)
    DEVANAGARI_PATTERN = re.compile(r'[\u0900-\u097F]+')
    
    # Common Hinglish question patterns
    HINGLISH_PATTERNS = [
        (r'kahan\s+(?:hai|milega|milegi|hoga)', 'location_query'),     # kahan hai/milega
        (r'(?:best|accha|sabse)\s+(?:wala|wali)', 'best_query'),       # best wala
        (r'kitna\s+(?:door|paas|dur)', 'distance_query'),              # kitna door
        (r'kitne\s+(?:ka|ki|ke|rupay|rs)', 'price_query'),            # kitne ka
        (r'kab\s+(?:khulta|band|hota)', 'timing_query'),              # kab khulta
        (r'(?:yahan|wahan|idhar|udhar)\s+(?:kya|kuch)', 'nearby_query'), # yahan kya
        (r'(?:mujhe|humko|hume)\s+(?:chahiye|batao)', 'request_query'), # mujhe chahiye
    ]
    
    def detect_language(self, message):
        """
        Detect if message is English, Hindi, or Hinglish (mixed).
        
        Returns: {
            'language': 'english' | 'hindi' | 'hinglish',
            'hindi_words_found': [...],
            'has_devanagari': bool,
            'hindi_ratio': float (0-1),
            'hinglish_pattern': str or None
        }
        """
        message_lower = message.lower().strip()
        words = re.findall(r'\w+', message_lower)
        
        if not words:
            return {'language': 'english', 'hindi_words_found': [], 'has_devanagari': False, 'hindi_ratio': 0}
        
        # Check for Devanagari script
        has_devanagari = bool(self.DEVANAGARI_PATTERN.search(message))
        
        # Count Hindi words
        hindi_found = []
        for word in words:
            if word in self.HINDI_WORDS:
                hindi_found.append(word)
        
        hindi_ratio = len(hindi_found) / len(words) if words else 0
        
        # Check Hinglish patterns
        detected_pattern = None
        for pattern, pattern_type in self.HINGLISH_PATTERNS:
            if re.search(pattern, message_lower):
                detected_pattern = pattern_type
                break
        
        # Determine language
        if has_devanagari:
            language = 'hindi'
        elif hindi_ratio > 0.5:
            language = 'hinglish'
        elif hindi_ratio > 0.15 or detected_pattern:
            language = 'hinglish'
        else:
            language = 'english'
        
        return {
            'language': language,
            'hindi_words_found': hindi_found,
            'has_devanagari': has_devanagari,
            'hindi_ratio': round(hindi_ratio, 2),
            'hinglish_pattern': detected_pattern
        }
    
    def get_hinglish_response_prefix(self, language_info, user_name=None):
        """Get appropriate response prefix based on language detection"""
        
        name = user_name or "dost"
        
        if language_info['language'] == 'hindi' or language_info['hindi_ratio'] > 0.4:
            prefixes = [
                f"Arey {name}! Bilkul batata hoon 🙏\n\n",
                f"Haan {name}, yeh lo! 🌟\n\n",
                f"{name}, sun! Yeh jagah try karo 😊\n\n",
                f"Zaroor {name}! Check karo yeh gems 🎯\n\n"
            ]
            return random.choice(prefixes)
        
        elif language_info['language'] == 'hinglish':
            prefixes = [
                f"Sure {name}! Yeh dekho 🌟\n\n",
                f"Haan {name}, here you go! 😊\n\n",
                f"Nice choice {name}! Check these out 🎯\n\n"
            ]
            return random.choice(prefixes)
        
        return None  # English - no special prefix
    
    def get_hinglish_tips(self, intent, language_info):
        """Get Hindi-flavored tips for Hinglish users"""
        
        if language_info['language'] == 'english':
            return None
        
        tips = {
            'food_recommendation': [
                "💡 **Local Tip:** Bhaiya se bolo 'special kya hai?' - best dish milegi!",
                "💡 **Tip:** Yahan ke log thele wali chaat zyada khaate hain, try karo!"
            ],
            'tea_recommendation': [
                "💡 **Tip:** 'Kadak chai dena bhaiya!' - aise bolo, best chai milegi ☕",
                "💡 **Tip:** Subah 6 baje ki chai alag hi level ki hoti hai yahan!"
            ],
            'temple_recommendation': [
                "💡 **Tip:** Subah jaldi jao, bheed nahi hogi aur darshan acche se hoga 🙏",
                "💡 **Tip:** Joote bahar rakhna mat bhoolna!"
            ],
            'photo_spot': [
                "💡 **Tip:** Subah 6-7 baje golden light mein photos ekdum 🔥 aayengi!",
                "💡 **Tip:** Shaam ko ghats pe sunset ke time best photos milte hain 📸"
            ],
            'transport': [
                "💡 **Tip:** Auto wale se pehle rate fix karo, baad mein problem hoti hai 🛺",
                "💡 **Tip:** Ola/Uber se zyada sasta padta hai shared auto!"
            ]
        }
        
        intent_tips = tips.get(intent)
        if intent_tips:
            return random.choice(intent_tips)
        return None
    
    # =====================================================
    # SKILL 2: PROACTIVE SUGGESTIONS
    # =====================================================
    
    # Category relationships for "you might also like"
    RELATED_CATEGORIES = {
        'food_recommendation': ['tea_recommendation', 'shopping'],
        'tea_recommendation': ['food_recommendation', 'scenic_location'],
        'temple_recommendation': ['scenic_location', 'photo_spot'],
        'photo_spot': ['scenic_location', 'ghat_info'],
        'scenic_location': ['photo_spot', 'temple_recommendation'],
        'dating_spot': ['food_recommendation', 'scenic_location'],
        'ghat_info': ['photo_spot', 'temple_recommendation'],
        'shopping': ['food_recommendation', 'transport'],
    }
    
    PROACTIVE_TEMPLATES = [
        "💡 **You might also like:** Since you're into {current}, check out {suggestion} nearby!",
        "🌟 **Pro tip:** People who love {current} in this area also enjoy {suggestion}!",
        "✨ **Also nearby:** Don't miss the {suggestion} spots around here!",
    ]
    
    def get_proactive_suggestion(self, intent, detected_area, user_id=None):
        """
        Generate a proactive "you might also like" suggestion
        based on current query and user history.
        """
        
        related = self.RELATED_CATEGORIES.get(intent, [])
        if not related:
            return None
        
        # Pick suggestion, preferring categories user hasn't explored
        suggestion_intent = None
        
        if self.memory and user_id:
            profile = self.memory.user_profiles.get(user_id, {})
            user_intents = profile.get('intent_counts', {})
            
            # Prefer categories user hasn't tried yet
            for rel in related:
                if user_intents.get(rel, 0) == 0:
                    suggestion_intent = rel
                    break
        
        if not suggestion_intent:
            suggestion_intent = random.choice(related)
        
        # Format names
        category_names = {
            'food_recommendation': 'food spots',
            'tea_recommendation': 'chai stalls',
            'temple_recommendation': 'temples',
            'photo_spot': 'photo spots',
            'scenic_location': 'scenic views',
            'dating_spot': 'romantic spots',
            'ghat_info': 'ghat experiences',
            'shopping': 'shopping areas',
            'transport': 'transport options'
        }
        
        current_name = category_names.get(intent, 'places')
        suggestion_name = category_names.get(suggestion_intent, 'other gems')
        
        template = random.choice(self.PROACTIVE_TEMPLATES)
        suggestion = template.format(current=current_name, suggestion=suggestion_name)
        
        if detected_area:
            suggestion += f" (near {detected_area.title()})"
        
        return suggestion
    
    # =====================================================
    # SKILL 3: TIME-AWARE RECOMMENDATIONS
    # =====================================================
    
    # IST offset (+5:30)
    IST_OFFSET = timedelta(hours=5, minutes=30)
    
    TIME_CONTEXTS = {
        'early_morning': {  # 5-8 AM
            'range': (5, 8),
            'best_for': ['temple_recommendation', 'scenic_location', 'photo_spot'],
            'tips': {
                'temple_recommendation': "🌅 Perfect time! Temples are peaceful at this hour with morning aarti.",
                'scenic_location': "🌅 The golden morning light on the ghats is magical right now!",
                'photo_spot': "📸 This is THE best time for ghat photography - golden light, no crowds!",
                'food_recommendation': "🍳 Look for nashta (breakfast) stalls - kachori-sabzi is the morning special!",
                'tea_recommendation': "☕ Morning chai hits different! Tapris are freshly open."
            }
        },
        'morning': {  # 8-12 PM
            'range': (8, 12),
            'best_for': ['food_recommendation', 'shopping', 'temple_recommendation'],
            'tips': {
                'food_recommendation': "🍜 Great time to explore! Most food stalls are fully stocked.",
                'shopping': "🛍️ Markets are open and not too crowded yet - good time to bargain!",
                'tea_recommendation': "☕ Second chai of the day? Smart choice!"
            }
        },
        'afternoon': {  # 12-4 PM
            'range': (12, 16),
            'best_for': ['food_recommendation', 'scenic_location'],
            'tips': {
                'food_recommendation': "🍛 Lunch time! Thali and biryani stalls are at their best.",
                'temple_recommendation': "⚠️ Note: Some temples close 12-4 PM. Check timings first!",
                'photo_spot': "📸 Tip: The harsh afternoon light isn't ideal for photos. Wait for 5 PM golden hour!",
                'scenic_location': "🌳 It's hot now - look for shaded spots or try indoor cafes."
            }
        },
        'evening': {  # 4-7 PM
            'range': (16, 19),
            'best_for': ['ghat_info', 'photo_spot', 'scenic_location', 'dating_spot'],
            'tips': {
                'ghat_info': "🪔 Evening aarti at Dashashwamedh Ghat starts around 6:45 PM - don't miss it!",
                'photo_spot': "📸 Golden hour magic! This is THE time for stunning photos.",
                'scenic_location': "🌅 Sunset views from the ghats are incredible right now!",
                'dating_spot': "💑 Sunset boat ride time! ₹300-500 for a memorable experience.",
                'food_recommendation': "🍜 Street food stalls are firing up - chaat time!",
                'tea_recommendation': "☕ Shaam ki chai with bun-maska - perfect combo!"
            }
        },
        'night': {  # 7-11 PM
            'range': (19, 23),
            'best_for': ['food_recommendation', 'ghat_info'],
            'tips': {
                'food_recommendation': "🍜 Night food scene is alive! Try street food near Godowlia.",
                'ghat_info': "🪔 The ghats at night with diyas are hauntingly beautiful.",
                'temple_recommendation': "🛕 Note: Most temples close by 9 PM.",
                'scenic_location': "🌙 Night walks along the quieter ghats are magical.",
                'photo_spot': "📸 Night photography at the ghats with candles/diyas = incredible shots!"
            }
        },
        'late_night': {  # 11 PM - 5 AM
            'range': (23, 5),
            'best_for': [],
            'tips': {
                'food_recommendation': "🌙 Late night options are limited. Try near railway station or Lanka for 24hr stalls.",
                'transport': "🚕 Auto fares go up at night. Fix rate before getting in! Night fare is ~1.5x.",
                'general': "🌙 Most of Varanasi sleeps early. The early morning (4-5 AM) ghat scene is worth waking up for!"
            }
        }
    }
    
    # Season awareness
    SEASON_CONTEXT = {
        'winter': {  # Nov-Feb
            'months': [11, 12, 1, 2],
            'tips': {
                'general': "❄️ It's winter in Varanasi! Mornings are foggy. Carry warm clothes for ghat visits.",
                'tea_recommendation': "☕ Perfect chai weather! Ask for adrak (ginger) chai - it warms you up!",
                'scenic_location': "🌫️ Foggy mornings create dreamy ghat photos, but visibility is low before 9 AM."
            }
        },
        'summer': {  # Mar-Jun
            'months': [3, 4, 5, 6],
            'tips': {
                'general': "☀️ It's hot! Stay hydrated. Best to explore early morning or after 5 PM.",
                'food_recommendation': "🧊 Try lassi and thandai to beat the heat!",
                'scenic_location': "💡 Avoid 11 AM - 4 PM outdoors. Indoor cafes or AC spots recommended."
            }
        },
        'monsoon': {  # Jul-Sep
            'months': [7, 8, 9],
            'tips': {
                'general': "🌧️ Monsoon season! Carry an umbrella. Ghats can be slippery.",
                'ghat_info': "⚠️ Water level is high during monsoon. Some ghats may be submerged.",
                'photo_spot': "📸 Monsoon gives dramatic skies - great for photography when it's not raining!"
            }
        },
        'autumn': {  # Oct
            'months': [10],
            'tips': {
                'general': "🍂 Best time to visit! Pleasant weather. Dev Deepawali might be coming up!",
                'festival': "🪔 Check dates for Dev Deepawali - the most spectacular Varanasi festival!"
            }
        }
    }
    
    def get_time_context(self):
        """Get current time of day in IST and season"""
        utc_now = datetime.utcnow()
        ist_now = utc_now + self.IST_OFFSET
        hour = ist_now.hour
        month = ist_now.month
        
        # Determine time of day
        time_of_day = 'morning'
        for period, data in self.TIME_CONTEXTS.items():
            start, end = data['range']
            if start <= end:
                if start <= hour < end:
                    time_of_day = period
                    break
            else:  # wraps midnight (late_night: 23-5)
                if hour >= start or hour < end:
                    time_of_day = period
                    break
        
        # Determine season
        season = 'winter'
        for s, data in self.SEASON_CONTEXT.items():
            if month in data['months']:
                season = s
                break
        
        return {
            'hour': hour,
            'time_of_day': time_of_day,
            'season': season,
            'ist_time': ist_now.strftime('%I:%M %p'),
            'month': month
        }
    
    def get_time_aware_tip(self, intent):
        """Get a tip that's relevant to the current time of day"""
        context = self.get_time_context()
        time_data = self.TIME_CONTEXTS.get(context['time_of_day'], {})
        
        # Time-of-day tip
        time_tip = time_data.get('tips', {}).get(intent) or time_data.get('tips', {}).get('general')
        
        # Season tip (add occasionally)
        season_tip = None
        season_data = self.SEASON_CONTEXT.get(context['season'], {})
        if random.random() < 0.3:  # 30% chance to add season tip
            season_tip = season_data.get('tips', {}).get(intent) or season_data.get('tips', {}).get('general')
        
        result = {
            'time_context': context,
            'time_tip': time_tip,
            'season_tip': season_tip,
            'is_best_time': intent in time_data.get('best_for', [])
        }
        
        return result
    
    # =====================================================
    # SKILL 4: BUDGET-AWARE FILTERING
    # =====================================================
    
    BUDGET_SIGNALS = {
        'ultra_budget': {
            'keywords': ['free', 'no cost', 'muft', 'bina paise'],
            'label': 'Free / No Cost',
            'emoji': '🆓'
        },
        'budget': {
            'keywords': ['cheap', 'sasta', 'budget', 'affordable', 'under 50', 
                        'under 100', 'pocket friendly', 'economical', 'kam paise'],
            'label': 'Budget-Friendly (Under ₹100)',
            'emoji': '💰'
        },
        'mid_range': {
            'keywords': ['decent', 'moderate', 'not too expensive', 'mid range',
                        '100 to 300', '200 rupees', '300 rupees'],
            'label': 'Mid-Range (₹100-300)',
            'emoji': '💵'
        },
        'premium': {
            'keywords': ['premium', 'best quality', 'high end', 'expensive',
                        'luxury', 'fine dining', 'special', 'mehenga'],
            'label': 'Premium',
            'emoji': '💎'
        }
    }
    
    def detect_budget(self, message):
        """Detect budget preference from message"""
        message_lower = message.lower()
        
        for level, data in self.BUDGET_SIGNALS.items():
            for keyword in data['keywords']:
                if keyword in message_lower:
                    return {
                        'detected': True,
                        'level': level,
                        'label': data['label'],
                        'emoji': data['emoji']
                    }
        
        # Check for explicit price mentions
        price_match = re.search(r'(?:under|below|within|upto|max)\s*(?:rs\.?|₹|rupees?)?\s*(\d+)', message_lower)
        if price_match:
            amount = int(price_match.group(1))
            if amount <= 50:
                return {'detected': True, 'level': 'ultra_budget', 'label': f'Under ₹{amount}', 'emoji': '🆓'}
            elif amount <= 150:
                return {'detected': True, 'level': 'budget', 'label': f'Under ₹{amount}', 'emoji': '💰'}
            elif amount <= 500:
                return {'detected': True, 'level': 'mid_range', 'label': f'Under ₹{amount}', 'emoji': '💵'}
            else:
                return {'detected': True, 'level': 'premium', 'label': f'Under ₹{amount}', 'emoji': '💎'}
        
        return {'detected': False, 'level': None}
    
    def get_budget_note(self, budget_info, intent):
        """Get a budget-relevant note to add to response"""
        if not budget_info.get('detected'):
            return None
        
        level = budget_info['level']
        
        notes = {
            'ultra_budget': {
                'food_recommendation': "🆓 Free/cheap eats: Temple prasad, BHU canteen, and street-side ₹10 chai!",
                'scenic_location': "🆓 All ghats are free to visit! Best free experience in Varanasi.",
                'temple_recommendation': "🆓 Temple entry is free! (Only VIP queues at Vishwanath have fees)",
                'photo_spot': "🆓 Most photo spots are free! Just walk along the ghats.",
                'general': "🆓 Varanasi has tons of free experiences - ghats, temples, evening aarti!"
            },
            'budget': {
                'food_recommendation': "💰 Budget picks: Street food thelas (₹20-50), dhabas, and BHU area eateries.",
                'tea_recommendation': "💰 Chai is naturally budget-friendly! ₹10-20 at most stalls.",
                'transport': "💰 Shared autos are cheapest (₹10-20). Walking is free for ghat hopping!",
                'general': "💰 Budget mode! Most hidden gems in Varanasi are wallet-friendly."
            },
            'premium': {
                'food_recommendation': "💎 Premium picks: Try rooftop restaurants near ghats for the experience!",
                'tea_recommendation': "💎 For premium: Try artisan chai cafes near Assi - ₹100-200 range.",
                'general': "💎 Premium Varanasi: Heritage walks, private boat tours, rooftop dining."
            }
        }
        
        return notes.get(level, {}).get(intent) or notes.get(level, {}).get('general')
    
    # =====================================================
    # SKILL 5: ITINERARY BUILDER (from conversation)
    # =====================================================
    
    def build_mini_itinerary(self, user_id, session_turns):
        """
        Build a mini itinerary from places mentioned in the conversation.
        Triggered when user asks for itinerary or plan.
        """
        if not session_turns or len(session_turns) < 2:
            return None
        
        # Extract places mentioned across all turns
        all_places = []
        all_areas = set()
        all_intents = set()
        
        for turn in session_turns:
            places = turn.get('places', [])
            all_places.extend(places)
            if turn.get('area'):
                all_areas.add(turn['area'])
            if turn.get('intent'):
                all_intents.add(turn['intent'])
        
        if len(all_places) < 2:
            return None
        
        # Deduplicate
        unique_places = list(dict.fromkeys(all_places))[:6]
        
        # Build simple time-based itinerary
        time_slots = [
            ("6:00 AM - 7:30 AM", "🌅 Early Morning", "Start with sunrise at the ghats"),
            ("8:00 AM - 9:30 AM", "☕ Breakfast", "Chai and nashta time"),
            ("10:00 AM - 12:00 PM", "🛕 Morning Explore", "Visit temples and heritage spots"),
            ("12:30 PM - 2:00 PM", "🍜 Lunch", "Try local food gems"),
            ("3:00 PM - 5:00 PM", "📸 Afternoon", "Shopping or photo spots"),
            ("5:30 PM - 7:00 PM", "🌅 Golden Hour", "Sunset and evening aarti"),
        ]
        
        itinerary = "🗺️ **Your Personalized Mini-Itinerary:**\n"
        itinerary += f"Based on your interests: {', '.join(all_areas) if all_areas else 'Varanasi'}\n\n"
        
        for i, place in enumerate(unique_places):
            if i < len(time_slots):
                time, emoji, desc = time_slots[i]
                itinerary += f"**{time}** {emoji}\n"
                itinerary += f"📍 {place}\n"
                itinerary += f"   _{desc}_\n\n"
        
        itinerary += "💡 *This is based on places from our conversation. Want to add more?*"
        
        return itinerary
    
    # =====================================================
    # SKILL 6: SENTIMENT DETECTION
    # =====================================================
    
    SENTIMENT_PATTERNS = {
        'excited': {
            'keywords': ['amazing', 'awesome', 'love', 'perfect', 'great', 'wow', 'best',
                        'fantastic', 'incredible', 'beautiful', 'bahut accha', 'mast', 'zabardast',
                        'kamaal', '❤️', '🔥', '😍', '🤩'],
            'response_tone': 'enthusiastic'
        },
        'confused': {
            'keywords': ['confused', 'not sure', 'which one', 'dont know', "don't know",
                        'help me decide', 'too many', 'overwhelmed', 'samajh nahi',
                        'kuch bhi', 'pata nahi', '🤔', '😕'],
            'response_tone': 'helpful'
        },
        'frustrated': {
            'keywords': ['not helpful', 'wrong', 'bad', 'useless', 'terrible',
                        'waste', 'no good', 'kuch nahi mila', 'faltu', 'bakwas', 
                        '😤', '😡', '👎'],
            'response_tone': 'empathetic'
        },
        'urgent': {
            'keywords': ['right now', 'immediately', 'urgent', 'quickly', 'fast',
                        'abhi', 'jaldi', 'turant', 'hurry', 'asap', '⏰'],
            'response_tone': 'direct'
        },
        'curious': {
            'keywords': ['tell me more', 'interesting', 'really', 'wow', 'how',
                        'why', 'aur batao', 'sach mein', 'details', '🤓'],
            'response_tone': 'detailed'
        }
    }
    
    def detect_sentiment(self, message):
        """Detect user sentiment from message"""
        message_lower = message.lower()
        
        scores = {}
        for sentiment, data in self.SENTIMENT_PATTERNS.items():
            score = sum(1 for kw in data['keywords'] if kw in message_lower)
            if score > 0:
                scores[sentiment] = score
        
        if not scores:
            return {'sentiment': 'neutral', 'tone': 'normal', 'confidence': 0.5}
        
        best = max(scores, key=scores.get)
        return {
            'sentiment': best,
            'tone': self.SENTIMENT_PATTERNS[best]['response_tone'],
            'confidence': min(0.95, 0.5 + scores[best] * 0.15)
        }
    
    def get_sentiment_prefix(self, sentiment_info):
        """Get response prefix based on sentiment"""
        sentiment = sentiment_info.get('sentiment', 'neutral')
        
        prefixes = {
            'excited': [
                "Love the energy! 🔥 ",
                "You have great taste! ✨ ",
                "Awesome! Let me find something amazing 🌟 "
            ],
            'confused': [
                "No worries, let me help you decide! 😊 ",
                "I'll make it simple for you! Here's my top pick: ",
                "Let me narrow it down for you 🎯 "
            ],
            'frustrated': [
                "I'm sorry about that! Let me try something different 🙏 ",
                "I hear you. Let me search harder this time! 💪 ",
                "My apologies! Here's a better recommendation: "
            ],
            'urgent': [
                "Quick picks for you! ⚡ ",
                "Right away! Here's what's closest: ",
                "Got it, no time to waste! 🏃 "
            ],
            'curious': [
                "Great question! Here's the full scoop: ",
                "Glad you're curious! Let me tell you more 📚 ",
                "Here's everything you need to know: "
            ]
        }
        
        options = prefixes.get(sentiment)
        if options:
            return random.choice(options)
        return None
    
    # =====================================================
    # MASTER: PROCESS ALL SKILLS
    # =====================================================
    
    def process(self, message, intent, detected_area, user_id=None, 
                user_name=None, session_turns=None):
        """
        Run all skills and return enhancements to add to the response.
        
        Returns: {
            'language': {...},
            'response_prefix': str or None,
            'proactive_suggestion': str or None,
            'time_tip': str or None,
            'season_tip': str or None,
            'budget': {...},
            'budget_note': str or None,
            'sentiment': {...},
            'sentiment_prefix': str or None,
            'hinglish_tip': str or None,
            'mini_itinerary': str or None (only if intent is itinerary)
        }
        """
        
        # 1. Language detection
        language_info = self.detect_language(message)
        response_prefix = self.get_hinglish_response_prefix(language_info, user_name)
        hinglish_tip = self.get_hinglish_tips(intent, language_info)
        
        # 2. Proactive suggestion
        proactive = self.get_proactive_suggestion(intent, detected_area, user_id)
        
        # 3. Time awareness
        time_info = self.get_time_aware_tip(intent)
        
        # 4. Budget detection
        budget_info = self.detect_budget(message)
        budget_note = self.get_budget_note(budget_info, intent)
        
        # 5. Sentiment detection
        sentiment_info = self.detect_sentiment(message)
        sentiment_prefix = self.get_sentiment_prefix(sentiment_info)
        
        # 6. Itinerary (only if asked)
        mini_itinerary = None
        if intent == 'itinerary' and session_turns:
            mini_itinerary = self.build_mini_itinerary(user_id, session_turns)
        
        return {
            'language': language_info,
            'response_prefix': response_prefix,
            'proactive_suggestion': proactive,
            'time_tip': time_info.get('time_tip'),
            'season_tip': time_info.get('season_tip'),
            'is_best_time': time_info.get('is_best_time', False),
            'budget': budget_info,
            'budget_note': budget_note,
            'sentiment': sentiment_info,
            'sentiment_prefix': sentiment_prefix,
            'hinglish_tip': hinglish_tip,
            'mini_itinerary': mini_itinerary
        }
    
    def enhance_response(self, response_text, skills_result):
        """
        Apply skill enhancements to the final response text.
        Called after generate_personalized_response() produces the base response.
        """
        enhanced = response_text
        additions = []
        
        # Prefix: sentiment or hinglish (pick one, sentiment takes priority for frustrated)
        prefix = None
        if skills_result['sentiment']['sentiment'] in ['frustrated', 'confused']:
            prefix = skills_result.get('sentiment_prefix')
        elif skills_result.get('response_prefix'):
            prefix = skills_result['response_prefix']
        elif skills_result.get('sentiment_prefix'):
            prefix = skills_result['sentiment_prefix']
        
        if prefix:
            enhanced = prefix + enhanced
        
        # Time tip (always relevant)
        if skills_result.get('time_tip'):
            additions.append(f"\n\n⏰ {skills_result['time_tip']}")
        
        # Budget note
        if skills_result.get('budget_note'):
            additions.append(f"\n{skills_result['budget_note']}")
        
        # Hinglish tip (replace English tip if user speaks Hindi)
        if skills_result.get('hinglish_tip'):
            additions.append(f"\n{skills_result['hinglish_tip']}")
        
        # Season tip (occasional)
        if skills_result.get('season_tip'):
            additions.append(f"\n{skills_result['season_tip']}")
        
        # Proactive suggestion (at the end)
        if skills_result.get('proactive_suggestion'):
            additions.append(f"\n\n{skills_result['proactive_suggestion']}")
        
        # Mini itinerary (replaces everything if present)
        if skills_result.get('mini_itinerary'):
            additions.append(f"\n\n{skills_result['mini_itinerary']}")
        
        # Add all enhancements
        for addition in additions:
            enhanced += addition
        
        return enhanced
    
    def get_stats(self):
        """Get skill expansion stats"""
        return {
            'skills_active': 6,
            'skills': [
                'hinglish_detection',
                'proactive_suggestions', 
                'time_awareness',
                'budget_filtering',
                'itinerary_builder',
                'sentiment_detection'
            ],
            'hindi_vocabulary_size': len(self.HINDI_WORDS),
            'budget_levels': list(self.BUDGET_SIGNALS.keys()),
            'sentiment_types': list(self.SENTIMENT_PATTERNS.keys())
        }