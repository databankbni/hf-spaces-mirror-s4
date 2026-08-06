# =====================================================
# KNOWLEDGE LAYER: TEMPLES & SPIRITUAL PLACES
# =====================================================
# Contains temple information, timings, rules, and spiritual places
# Data sourced from web research (2026)

import re
from typing import Optional, Tuple, List, Dict


class TemplesHyperlocalKnowledge:
    """
    Knowledge layer for temples and spiritual places in Varanasi.
    Timings, rules, significance, and visiting tips.
    """

    # Temple data with complete information
    TEMPLE_DATA = {
        'kashi_vishwanath': {
            'name': 'Kashi Vishwanath Temple',
            'aliases': ['kashi', 'vishwanath', 'main temple', 'golden temple'],
            'timing': '3:00 AM - 11:00 PM',
            'darshan_options': {
                'regular': 'Free (long queues)',
                'sugam': '₹300 per person (with Shastri escort)',
                'special': '₹300-600 (avoid queues)'
            },
            'aarti_timings': {
                'mangala': '5:00 AM - 6:00 AM (₹500)',
                'saptrishi': '7:00 PM - 8:15 PM (₹300)',
                'shringar_bhog': '9:00 PM - 10:15 PM (₹300)',
                'shayan': '10:30 PM - 11:30 PM (Free)'
            },
            'entry_fee': 'Free (darshan options available)',
            'rules': 'No phones/cameras/electronics, no leather items, dress modestly, two security checks',
            'significance': 'Most sacred Shiva temple, one of 12 Jyotirlingas, believed to grant moksha',
            'location': 'Vishwanath Gali, Godowlia',
            'tips': 'VIP darshan suspended in 2026. Arrive early for regular darshan. Deposit electronics at counter. Shoe-keeping ₹10-20.'
        },
        'new_vishwanath_bhu': {
            'name': 'New Vishwanath Temple (BHU)',
            'aliases': ['bhu temple', 'birla temple', 'new vishwanath', 'university temple'],
            'timing': '4:00 AM - 12:00 PM, 1:00 PM - 9:00 PM',
            'entry_fee': 'Free',
            'rules': 'Remove shoes, dress modestly, photography allowed in campus',
            'significance': 'Built by Birla family, replica of Kashi Vishwanath, 77m tall marble structure',
            'location': 'BHU Campus, Lanka',
            'tips': 'Open to all religions. Less crowded than main temple. Beautiful architecture for photos.'
        },
        'durga_temple': {
            'name': 'Durga Temple (Monkey Temple)',
            'aliases': ['monkey temple', 'durga kund temple', 'red temple'],
            'timing': '5:00 AM - 12:00 PM, 4:00 PM - 9:00 PM',
            'entry_fee': 'Free',
            'rules': 'Remove shoes, beware of monkeys (do not carry food), modest dress',
            'significance': 'Dedicated to Goddess Durga, 18th century temple, distinctive red color',
            'location': 'Durga Kund, near BHU (2 km from Assi Ghat)',
            'tips': 'Watch your belongings - monkeys can snatch! Best visited early morning. Near Tulsi Manas Temple.'
        },
        'sankat_mochan': {
            'name': 'Sankat Mochan Hanuman Temple',
            'aliases': ['hanuman temple', 'sankat mochan', 'lanka temple'],
            'timing': '5:00 AM - 10:00 PM',
            'entry_fee': 'Free',
            'rules': 'No leather, remove shoes, photography restricted',
            'significance': 'Founded by saint Tulsidas, believed to remove difficulties (Sankat Mochan)',
            'location': 'Lanka area, near BHU',
            'tips': 'Tuesdays & Saturdays are special (crowded). Famous for prasad ladoos. Peaceful atmosphere.'
        },
        'tulsi_manas': {
            'name': 'Tulsi Manas Temple',
            'aliases': ['tulsi manas mandir', 'ramcharitmanas temple'],
            'timing': '5:30 AM - 12:00 PM, 3:30 PM - 9:00 PM',
            'entry_fee': 'Free',
            'rules': 'No photography inside, remove shoes, peaceful environment',
            'significance': 'Where Tulsidas composed Ramcharitmanas, white marble temple, scenes from Ramayana',
            'location': 'Durgakund, near Durga Temple',
            'tips': 'Very clean and peaceful. Near Durga Temple - visit both together. Light & sound show in evenings.'
        },
        'sarnath': {
            'name': 'Sarnath Buddhist Temples & Stupa',
            'aliases': ['dhamek stupa', 'buddhist site', 'deer park'],
            'timing': '6:00 AM - 6:00 PM',
            'entry_fee': '₹10-30 for Indians, higher for foreigners',
            'rules': 'Modest dress, remove shoes in temples, photography allowed outside',
            'significance': 'Where Buddha gave first sermon, major Buddhist pilgrimage site, Dhamek Stupa',
            'location': 'Sarnath (10 km from Varanasi city)',
            'tips': 'Visit museum too (₹25). Peaceful atmosphere. Multiple Buddhist temples from different countries.'
        },
        'kaal_bhairav': {
            'name': 'Kaal Bhairav Temple',
            'aliases': ['bhairav temple', 'kotwal', 'kaal bhairon'],
            'timing': '5:00 AM - 10:00 PM',
            'entry_fee': 'Free',
            'rules': 'Alcohol offered to deity (unique), remove shoes, modest dress',
            'significance': 'Guardian deity of Kashi, fierce form of Shiva, very ancient temple',
            'location': 'Visheshwarganj, near Bhelupur',
            'tips': 'Unique practice of offering alcohol. Known as Kotwal (police chief) of Kashi. Morning visit recommended.'
        },
        'annapurna': {
            'name': 'Annapurna Devi Temple',
            'aliases': ['annapurna mandir', 'food goddess temple'],
            'timing': '6:00 AM - 1:00 PM, 5:00 PM - 9:00 PM',
            'entry_fee': 'Free',
            'rules': 'No cameras, remove shoes, modest attire',
            'significance': 'Goddess of food & nourishment, adjacent to Kashi Vishwanath',
            'location': 'Near Kashi Vishwanath Temple, Godowlia',
            'tips': 'Visit after Kashi Vishwanath. Less crowded. Believed to provide abundance.'
        }
    }

    # General temple tips
    GENERAL_TIPS = {
        'best_time': 'Early morning (5-7 AM) for peaceful darshan. Avoid evenings & weekends for main temples.',
        'dress_code': 'Cover shoulders & knees. Avoid shorts, sleeveless tops. Leather items prohibited.',
        'photography': 'Generally not allowed inside. Check before clicking. Exterior photos usually OK.',
        'shoe_keeping': '₹10-20 per pair. Keep receipt. Some temples have free facilities.',
        'donations': 'Voluntary. No fixed amount. Donate as per your wish.',
        'prasad': 'Available at most temples. ₹20-100 depending on temple.',
        'security': 'Deposit electronics, bags at counter (free/nominal charge). Keep valuables with you.',
        'best_circuit': 'Kashi Vishwanath → Annapurna → Durga Temple → Tulsi Manas → Sankat Mochan'
    }

    def __init__(self):
        self.name = "TemplesHyperlocalKnowledge"

    def _normalize_text(self, text: str) -> str:
        """Normalize text for matching"""
        return re.sub(r'[^\w\s]', '', text.lower().strip())

    def _find_temple(self, query: str) -> Optional[str]:
        """Find temple key from query"""
        query_lower = self._normalize_text(query)

        for key, temple in self.TEMPLE_DATA.items():
            # Check temple name
            if self._normalize_text(temple['name']) in query_lower:
                return key

            # Check aliases
            for alias in temple.get('aliases', []):
                if alias.lower() in query_lower:
                    return key

        return None

    def query(self, user_query: str) -> Optional[Tuple[str, float]]:
        """
        Answer queries about temples.
        Returns (answer, confidence) or None if no match.
        """
        query_lower = self._normalize_text(user_query)

        # Check for temple keywords
        temple_keywords = ['temple', 'mandir', 'darshan', 'worship', 'spiritual', 'prayer', 'aarti', 'puja']
        is_temple_query = any(kw in query_lower for kw in temple_keywords)

        if not is_temple_query:
            return None

        # Check for general tips queries
        if 'tip' in query_lower or 'advice' in query_lower or 'should know' in query_lower:
            response = """🛕 **Temple Visit Tips in Varanasi:**

**Best Time:** {best_time}

**Dress Code:** {dress_code}

**Photography:** {photography}

**Shoe Keeping:** {shoe_keeping}

**Donations:** {donations}

**Security:** {security}

**Best Temple Circuit:** {best_circuit}

🙏 **Remember:** Respect the sacred atmosphere, be patient, and enjoy the spiritual experience!""".format(**self.GENERAL_TIPS)
            return (response, 0.88)

        # Find specific temple
        temple_key = self._find_temple(user_query)

        if temple_key:
            temple = self.TEMPLE_DATA[temple_key]
            response = f"🛕 **{temple['name']}**\n\n"
            response += f"**Timing:** {temple['timing']}\n"
            response += f"**Entry Fee:** {temple['entry_fee']}\n"

            # Add aarti timings if available
            if 'aarti_timings' in temple:
                response += f"\n**Aarti Timings:**\n"
                for aarti_name, timing in temple['aarti_timings'].items():
                    response += f"• {aarti_name.title()}: {timing}\n"

            # Add darshan options if available
            if 'darshan_options' in temple:
                response += f"\n**Darshan Options:**\n"
                for option, detail in temple['darshan_options'].items():
                    response += f"• {option.title()}: {detail}\n"

            response += f"\n**Rules:** {temple['rules']}\n"
            response += f"**Significance:** {temple['significance']}\n"
            response += f"📍 **Location:** {temple['location']}\n"
            response += f"\n💡 **Tips:** {temple['tips']}"

            return (response, 0.92)

        # List major temples if no specific temple found
        if 'list' in query_lower or 'all' in query_lower or 'major' in query_lower or 'famous' in query_lower:
            response = """🛕 **Major Temples in Varanasi:**

**1. Kashi Vishwanath Temple** (Main Shiva Temple)
• Timing: 3 AM - 11 PM | Entry: Free, Special darshan ₹300-600
• Most sacred, 12 Jyotirlinga, No phones/cameras
• Location: Vishwanath Gali, Godowlia

**2. New Vishwanath Temple (BHU)**
• Timing: 4 AM - 12 PM, 1 PM - 9 PM | Entry: Free
• 77m tall marble temple, Open to all religions
• Location: BHU Campus, Lanka

**3. Durga Temple (Monkey Temple)**
• Timing: 5 AM - 12 PM, 4 PM - 9 PM | Entry: Free
• 18th century, Red temple, Beware of monkeys!
• Location: Durga Kund, near BHU

**4. Sankat Mochan Hanuman Temple**
• Timing: 5 AM - 10 PM | Entry: Free
• Founded by Tulsidas, Removes difficulties
• Location: Lanka area

**5. Sarnath (Buddhist Site)**
• Timing: 6 AM - 6 PM | Entry: ₹10-30
• Where Buddha gave first sermon
• Location: 10 km from city

**6. Kaal Bhairav Temple**
• Timing: 5 AM - 10 PM | Entry: Free
• Guardian of Kashi, Unique alcohol offering
• Location: Visheshwarganj

💡 **Best for first-timers:** Kashi Vishwanath → Durga Temple → Sankat Mochan

Ask about specific temples for detailed info! 🙏"""
            return (response, 0.88)

        # Default temple response
        response = """🛕 **Temples in Varanasi:**

I can help you with information about:
• Kashi Vishwanath Temple (Main temple)
• New Vishwanath Temple (BHU)
• Durga Temple (Monkey Temple)
• Sankat Mochan (Hanuman Temple)
• Tulsi Manas Temple
• Sarnath (Buddhist site)
• Kaal Bhairav Temple
• Annapurna Temple

Ask about specific temples for timings, fees, and tips! 🙏

**General Tips:**
• Best time: Early morning (5-7 AM)
• Dress modestly, remove shoes
• No phones/cameras in most temples
• Shoe keeping: ₹10-20"""

        return (response, 0.80)


# Test the layer
if __name__ == "__main__":
    temples = TemplesHyperlocalKnowledge()

    test_queries = [
        "Kashi Vishwanath temple timings",
        "Best temples in Varanasi",
        "Durga Temple information",
        "Temple visit tips",
        "List all major temples"
    ]

    for q in test_queries:
        result = temples.query(q)
        if result:
            print(f"Q: {q}")
            print(f"A: {result[0][:300]}...")
            print(f"Confidence: {result[1]:.2f}")
            print("---")
