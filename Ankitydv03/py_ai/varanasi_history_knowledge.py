# =====================================================
# PLATOPY - Varanasi History Knowledge Layer
# Source: varanasi_history.json
# 8 historical eras, 40 micro-topics with rich context
# =====================================================

import json
import os
import re

class VaranasiHistoryKnowledge:
    """
    Deep historical knowledge about Varanasi.
    Covers 8 eras from 1200 BCE to present, with 40 micro-topics
    each having myth, visible reality, hidden facts, and action tips.
    """

    NAME = "Varanasi History & Heritage"
    PRIORITY = 72

    HISTORY_KEYWORDS = [
        'history', 'historical', 'ancient', 'heritage', 'origin', 'old',
        'kashi', 'mythology', 'legend', 'past', 'culture', 'buddhism',
        'mughal', 'british', 'maratha', 'bhakti', 'vedic', 'ganga',
        'how old', 'oldest city', 'founded', 'built', 'bce', 'century',
        'mughal', 'aurangzeb', 'akbar', 'kabir', 'tulsidas', 'ravi shankar',
        'banaras gharana', 'silk', 'weaving', 'excavation', 'archaeological'
    ]

    def __init__(self):
        self.history_data = []
        self._load_data()

    def _load_data(self):
        data_path = os.path.join(os.path.dirname(__file__), 'varanasi_history.json')

        if not os.path.exists(data_path):
            print("⚠️  varanasi_history.json not found — history layer disabled")
            return

        with open(data_path, 'r') as f:
            self.history_data = json.load(f)

        total_topics = sum(len(era['micro_topics']) for era in self.history_data)
        print(f"   ✅ History: {len(self.history_data)} eras, {total_topics} topics loaded")

    def can_handle(self, message):
        msg_lower = message.lower()
        return any(kw in msg_lower for kw in self.HISTORY_KEYWORDS)

    def query(self, message):
        if not self.history_data:
            return None

        msg_lower = message.lower()

        # Try to find a specific era
        era_match = self._find_era(msg_lower)
        if era_match:
            return self._era_response(era_match)

        # Try to find a specific micro-topic
        topic_match = self._find_micro_topic(msg_lower)
        if topic_match:
            return self._topic_response(topic_match)

        # General history overview
        if any(w in msg_lower for w in ['history', 'ancient', 'how old', 'oldest', 'origin', 'about varanasi', 'kashi']):
            return self._overview_response()

        return None

    def _find_era(self, msg_lower):
        """Find which historical era the query is about"""
        era_keywords = {
            'ancient origins': ['ancient', 'kingdom of kashi', 'kashi kingdom', '1200 bce', 'vedic', 'rajghat', 'excavat'],
            'buddhist': ['buddhist', 'buddha', 'buddhism', 'sarnath', 'gautam', 'deer park'],
            'bhakti': ['bhakti', 'kabir', 'tulsidas', 'mirabai', 'spiritual revolution', 'sant'],
            'islamic': ['mughal', 'aurangzeb', 'mosque', 'islamic', 'destruction', 'temple destroyed'],
            'maratha': ['maratha', 'ghats built', 'stone ghat', 'ahilya bai', '18th century'],
            'british': ['british', 'raj', 'colonial', 'print culture', '19th century', 'newspaper'],
            'independence': ['independence', '20th century', 'bhu', 'banaras hindu university', 'gharana', 'ravi shankar'],
            'modern': ['modern', 'present', 'today', 'contemporary', 'smart city', 'ganga cleanup']
        }

        for era_key, keywords in era_keywords.items():
            if any(kw in msg_lower for kw in keywords):
                for era in self.history_data:
                    if era_key in era['core_topic'].lower():
                        return era
                # Return first match approximately
                for era in self.history_data:
                    if any(kw in era['core_topic'].lower() for kw in keywords):
                        return era
        return None

    def _find_micro_topic(self, msg_lower):
        """Find a specific micro-topic"""
        for era in self.history_data:
            for topic in era['micro_topics']:
                title_lower = topic['title'].lower()
                place_lower = topic.get('place', '').lower()

                # Check title words
                title_words = [w for w in re.findall(r'\w+', title_lower) if len(w) > 3]
                if sum(1 for w in title_words if w in msg_lower) >= 2:
                    return topic

                # Check place name
                if place_lower and any(word in msg_lower for word in place_lower.split() if len(word) > 4):
                    return topic
        return None

    def _era_response(self, era):
        """Generate a rich response about a historical era"""
        response = f"**{era['core_topic']}**\n\n"
        response += f"{era['description']}\n\n"

        # Share 2 interesting micro-topics from this era
        for topic in era['micro_topics'][:2]:
            response += f"**{topic['title']}**\n"
            if topic.get('hook'):
                response += f"_{topic['hook']}_\n\n"

            layers = topic.get('layers', {})
            if layers.get('hidden'):
                response += f"{layers['hidden']}\n\n"
            if layers.get('action'):
                response += f"📍 {layers['action']}\n\n"

        return response, 0.88, 'Varanasi History'

    def _topic_response(self, topic):
        """Generate a detailed response about one specific micro-topic"""
        response = f"**{topic['title']}**\n"
        if topic.get('place'):
            response += f"📍 {topic['place']}\n\n"

        if topic.get('hook'):
            response += f"_{topic['hook']}_\n\n"

        layers = topic.get('layers', {})

        if layers.get('myth'):
            response += f"🔮 **The myth:** {layers['myth']}\n\n"

        if layers.get('visible'):
            response += f"👁️ **What you'll see:** {layers['visible']}\n\n"

        if layers.get('hidden'):
            response += f"🔍 **The real story:** {layers['hidden']}\n\n"

        if layers.get('action'):
            response += f"✅ **What to do:** {layers['action']}"

        return response, 0.90, 'Varanasi History'

    def _overview_response(self):
        """Quick historical overview"""
        response = "Varanasi is one of the world's oldest continuously inhabited cities — over 3,000 years of unbroken settlement.\n\n"
        response += "Here's the quick timeline:\n\n"

        summaries = {
            'ancient origins': "**Ancient (1200 BCE)** — Kingdom of Kashi, a wealthy military empire. Archaeological layers at Rajghat date to 800 BCE.",
            'buddhist': "**Buddhist Era (500 BCE–12th C)** — Buddha gave his first sermon at Sarnath, 10km away. Varanasi became a global learning center.",
            'bhakti': "**Bhakti Movement (15–16th C)** — Saints like Kabir and Tulsidas made this the center of devotional poetry that reshaped Hinduism.",
            'islamic': "**Islamic Period (12–17th C)** — Aurangzeb demolished temples but the city absorbed and survived every invader.",
            'maratha': "**Maratha Era (18th C)** — Ahilya Bai Holkar and the Marathas built the stone ghats we see today.",
            'british': "**British Raj (19th C)** — James Prinsep mapped the city; printing presses introduced; BHU founded in 1916.",
            'modern': "**Modern (20th C–now)** — Ravi Shankar, Bismillah Khan. PM Modi's constituency. Ganga cleanup and Smart City projects ongoing."
        }

        for key, summary in summaries.items():
            response += f"• {summary}\n"

        response += "\nAsk me about any specific era or place for deeper history!"
        return response, 0.85, 'Varanasi History'