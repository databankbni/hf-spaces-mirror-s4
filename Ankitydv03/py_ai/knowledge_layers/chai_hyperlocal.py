# =====================================================
# KNOWLEDGE LAYER: CHAI STALLS & TEA SPOTS
# =====================================================
# Contains area-wise chai stall information
# Famous chai spots, tapris, and tea culture

import re
from typing import Optional, Tuple, List, Dict


class ChaiHyperlocalKnowledge:
    """
    Knowledge layer for chai stalls in Varanasi.
    Area-wise famous chai spots, prices, and vibes.
    """

    # TODO: Add your chai data here
    # Example structure:
    CHAI_DATA = {
        'lanka': {
            'area': 'Lanka (BHU)',
            'famous_stalls': ['Sharma Ji Ki Chai', 'BHU Gate tapris', 'Lanka Crossing chai stalls'],
            'price': '₹10-20',
            'speciality': 'Student favorite, kadak chai, budget-friendly',
            'best_time': 'Evening (5-8 PM) - student crowd, great vibes'
        },
        'assi': {
            'area': 'Assi Ghat',
            'famous_stalls': ['Ghat-side chai stalls', 'Aum Cafe (special chai)', 'Morning yoga chai'],
            'price': '₹15-40',
            'speciality': 'Peaceful ghat vibes, sunrise chai, traveler hangout',
            'best_time': 'Sunrise (5:30-7 AM) or evening (6-8 PM)'
        },
        'godowlia': {
            'area': 'Godowlia',
            'famous_stalls': ['Vishwanath Gali tapris', 'Market chai stalls', 'Old city chai'],
            'price': '₹10-25',
            'speciality': 'Authentic Banarasi chai, kulhad chai, bustling market vibes',
            'best_time': 'Morning (7-9 AM) or evening (5-7 PM)'
        },
        # Add more areas...
    }

    # Area aliases
    AREA_ALIASES = {
        'bhu': 'lanka',
        'assi ghat': 'assi',
        'godaulia': 'godowlia',
        # Add more aliases...
    }

    def __init__(self):
        self.name = "ChaiHyperlocalKnowledge"

    def _normalize_text(self, text: str) -> str:
        """Normalize text for matching"""
        return re.sub(r'[^\w\s]', '', text.lower().strip())

    def _find_area(self, query: str) -> Optional[str]:
        """Find area from query"""
        query_lower = self._normalize_text(query)

        # Check aliases first
        for alias, area_key in self.AREA_ALIASES.items():
            if alias in query_lower:
                return area_key

        # Check area names
        for area_key, area_data in self.CHAI_DATA.items():
            area_name = area_data['area'].lower()
            if area_name in query_lower or area_key in query_lower:
                return area_key

        return None

    def query(self, user_query: str) -> Optional[Tuple[str, float]]:
        """
        Answer queries about chai stalls.
        Returns (answer, confidence) or None if no match.
        """
        query_lower = self._normalize_text(user_query)

        # Check for chai keywords
        chai_keywords = ['chai', 'tea', 'tapri', 'stall', 'kadak', 'kulhad']
        is_chai_query = any(kw in query_lower for kw in chai_keywords)

        if not is_chai_query:
            return None

        # Find area in query
        area_key = self._find_area(user_query)

        if area_key and area_key in self.CHAI_DATA:
            area_data = self.CHAI_DATA[area_key]
            response = f"☕ **Chai in {area_data['area']}**\n\n"
            response += f"**Famous stalls:** {', '.join(area_data['famous_stalls'])}\n\n"
            response += f"💰 **Price:** {area_data['price']}\n\n"
            response += f"**Speciality:** {area_data['speciality']}\n\n"
            response += f"⏰ **Best time:** {area_data['best_time']}\n\n"

            # Add area-specific tips
            if area_key == 'lanka':
                response += "💡 **Tip:** Sharma Ji Ki Chai is legendary among BHU students!"
            elif area_key == 'assi':
                response += "💡 **Tip:** Try sunrise chai at the ghat - magical experience!"
            elif area_key == 'godowlia':
                response += "💡 **Tip:** Try kulhad chai in the old city lanes!"

            return (response, 0.90)

        # If no specific area but chai query, suggest popular spots
        if is_chai_query and not area_key:
            response = """☕ **Best Chai Spots in Varanasi:**

**For Student Vibes:**
• Lanka - Sharma Ji Ki Chai (₹10-20)

**For Ghat Vibes:**
• Assi Ghat - Sunrise chai by the river (₹15-40)
• Dashashwamedh - Ghat-side tapris (₹10-20)

**For Authentic Banarasi:**
• Godowlia/Vishwanath Gali - Kulhad chai (₹10-25)
• Chowk - Old city tapris (₹10-20)

**Pro tip:** Kulhad (clay cup) chai hits different! 🙏

Tell me which area you're in for specific recommendations!"""
            return (response, 0.80)

        return None

    def get_all_areas(self) -> List[str]:
        """Get list of all areas"""
        return [data['area'] for data in self.CHAI_DATA.values()]


# Test the layer
if __name__ == "__main__":
    chai = ChaiHyperlocalKnowledge()

    test_queries = [
        "Best chai in Lanka",
        "Chai near Assi Ghat",
        "Where to drink tea in Varanasi"
    ]

    for q in test_queries:
        result = chai.query(q)
        if result:
            print(f"Q: {q}")
            print(f"A: {result[0][:200]}...")
            print(f"Confidence: {result[1]:.2f}")
            print("---")
