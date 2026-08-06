# =====================================================
# KNOWLEDGE LAYER: HYPERLOCAL FOOD GUIDE
# =====================================================
# Contains area-wise food information for 46 areas
# with specific shops, dishes, and prices

import re
from typing import Optional, Tuple, List, Dict

class FoodHyperlocalKnowledge:
    """
    Knowledge layer for area-wise food recommendations in Varanasi.
    46 areas with specific dishes, shops, and prices.
    """

    # Area-wise food data - comprehensive list
    AREA_FOOD = {
        'ravindrapuri': {
            'area': 'Ravindrapuri',
            'famous_dishes': ['Chaat', 'Kachori', 'Raj Kachori', 'Momos', 'Soya Chaap'],
            'where_to_find': 'Ravindrapuri Main Road, Sankat Mochan Road',
            'price_details': 'Aloo Tikki ₹30-50 (Desi Meals, Gopi Chaat); Papdi Chaat ₹40-70; Kachori ₹20-30'
        },
        'lanka': {
            'area': 'Lanka (BHU)',
            'famous_dishes': ['Lassi', 'Kachori', 'Momos', 'Thali', 'Street Snacks'],
            'where_to_find': 'Lanka crossing, Lanka-BHU Road',
            'price_details': 'Lassi ₹40-150 (Pehalwan Lassi); Kachori ₹20-80 (Chachi Ki Kachori); Momos ₹40-80 (Nainital Momos); Thali ₹140-250 (Capsicum)'
        },
        'nadesar': {
            'area': 'Nadesar',
            'famous_dishes': ['Cafe dishes', 'Bakery', 'Chhole Bhature', 'Dosa'],
            'where_to_find': 'Hotel belt, Nadesar Road',
            'price_details': 'Coffee ₹120-250; Veg Thali ₹250-800 (hotel restaurants); Bakery ₹80-200'
        },
        'pandeypur': {
            'area': 'Pandeypur',
            'famous_dishes': ['Chaat', 'Sweets', 'Gulab Jamun', 'Breakfast'],
            'where_to_find': 'Pandeypur market road',
            'price_details': 'Gol Gappa ₹20-40; Jalebi ₹40-60; Poori Sabzi ₹40-70; Gulab Jamun ₹10-20 (Ramman Saav)'
        },
        'paharia': {
            'area': 'Paharia (Pahariya)',
            'famous_dishes': ['Chaat', 'Mithai', 'Tea snacks', 'Chicken Dishes'],
            'where_to_find': 'Rastogi Sweets, Paharia Chauraha',
            'price_details': 'Papdi Chaat ₹30-50; Rasgulla ₹20-40; Tea ₹10-20; Chicken ₹50-120 (Lucknow Biryani)'
        },
        'assi': {
            'area': 'Assi (Assi Ghat)',
            'famous_dishes': ['Kulhad Chaat', 'Lassi', 'Thandai', 'Pizza', 'Burgers', 'Cafe food'],
            'where_to_find': 'Assi Ghat promenade, Assi Food Street',
            'price_details': 'Kulhad Chaat ₹60-120 (Pawan Chat); Lassi ₹50-120 (Aum Cafe); Pizza ₹100-320 (Pizzeria Café)'
        },
        'bhelupur': {
            'area': 'Bhelupur',
            'famous_dishes': ['Kachori', 'Poori-Aloo', 'Jalebi', 'South Indian'],
            'where_to_find': 'Market lanes near IP Vijaya Mall',
            'price_details': 'Kachori ₹20-30; Poori Aloo ₹40-70; South Indian ₹70-200 (Kerala Cafe)'
        },
        'cantt': {
            'area': 'Cantonment (Cantt)',
            'famous_dishes': ['Bakeries', 'Cafes', 'Korean Food', 'Continental'],
            'where_to_find': 'Cantt Market, JHV Mall',
            'price_details': 'Sandwich ₹120-200; Pastry ₹80-150; Thali ₹250-350 (Heera Sweets); Korean ₹200-520 (JHV Mall)'
        },
        'sigra': {
            'area': 'Sigra',
            'famous_dishes': ['Thali', 'Dhaba curries', 'Desserts'],
            'where_to_find': 'Sigra main road & markets',
            'price_details': 'Veg Thali ₹120-250; Paneer curry ₹180-300; Gulab Jamun ₹30-50'
        },
        'godowlia': {
            'area': 'Godowlia',
            'famous_dishes': ['Chaat', 'Kachori', 'Sweets', 'Lassi'],
            'where_to_find': 'Godowlia Market and lanes',
            'price_details': 'Aloo Chaat ₹30-60; Kachori ₹20-30; Lassi ₹50-120 (Blue Lassi)'
        },
        'chowk': {
            'area': 'Chowk',
            'famous_dishes': ['Banarasi Chaat', 'Kachori-sabzi', 'Malaiyo', 'Jalebi'],
            'where_to_find': 'Lanes around Manikarnika & Kashi Vishwanath',
            'price_details': 'Tamatar Chaat ₹40-80; Malaiyo ₹50-100 (Markandey Sardar); Jalebi ₹40-70'
        },
        'dashashwamedh': {
            'area': 'Dashashwamedh / Harishchandra Ghat',
            'famous_dishes': ['Chaat', 'Sweets', 'Tea', 'Ghat snacks'],
            'where_to_find': 'Ghat approaches & market lanes',
            'price_details': 'Papdi Chaat ₹30-60; Tea ₹10-20; Peda ₹20-40'
        },
        'vishwanath': {
            'area': 'Kashi Vishwanath / Vishwanath Gali',
            'famous_dishes': ['Temple-friendly veg snacks', 'Chaat', 'Sweets'],
            'where_to_find': 'Vishwanath Gali & adjacent alleys',
            'price_details': 'Kachori ₹20-30; Sabzi Plate ₹40-70; Ladoo ₹20-40'
        },
        'lahurabir': {
            'area': 'Lahurabir',
            'famous_dishes': ['Chaat', 'Kachori', 'Pakoras'],
            'where_to_find': 'Lahurabir junction, bazaars',
            'price_details': 'Pakora Plate ₹30-50; Chaat ₹30-60'
        },
        'rajatalab': {
            'area': 'Rajatalab',
            'famous_dishes': ['Vegetarian restaurants', 'Chaat'],
            'where_to_find': 'Rajatalab central market',
            'price_details': 'Veg Thali ₹120-200; Chaat ₹30-60'
        },
        'bhu_area': {
            'area': 'BHU area',
            'famous_dishes': ['Student eats', 'Rolls', 'Dosa', 'Thali'],
            'where_to_find': 'BHU roads / University Road',
            'price_details': 'Veg Roll ₹40-70; Dosa ₹60-120; Thali ₹80-150'
        },
        'sunderpur': {
            'area': 'Sunderpur',
            'famous_dishes': ['Dosa/Idli', 'Sweets', 'Dhaba food'],
            'where_to_find': 'Sunderpur main road',
            'price_details': 'Idli ₹40-60; Dosa ₹70-130; Sweet ₹30-60'
        },
        'lahartara': {
            'area': 'Lahartara',
            'famous_dishes': ['Lassi', 'Chaat', 'Street snacks'],
            'where_to_find': 'Lahartara Road & lanes',
            'price_details': 'Lassi ₹40-120; Gol Gappa ₹20-40'
        },
        'shivpur': {
            'area': 'Shivpur',
            'famous_dishes': ['Ghat-side snacks', 'Seasonal sweets'],
            'where_to_find': 'Shivpur ghats & approaches',
            'price_details': 'Poori Sabzi ₹40-70; Tea ₹10-20; Seasonal malai ₹50-100'
        },
        'rajendra_nagar': {
            'area': 'Rajendra Nagar',
            'famous_dishes': ['Street stalls', 'Tiffin shops'],
            'where_to_find': 'Rajendra Nagar market lanes',
            'price_details': 'Veg Plate ₹80-120; Chaat ₹30-60; Samosa ₹15-30'
        },
        'golghar': {
            'area': 'Golghar',
            'famous_dishes': ['Pakoras', 'Chaat', 'Quick snacks'],
            'where_to_find': 'Golghar and nearby junctions',
            'price_details': 'Pakora plate ₹30-60; Chaat ₹30-60'
        },
        'bengali_tola': {
            'area': 'Bengali Tola',
            'famous_dishes': ['Sweets', 'Chaat', 'Neighborhood restaurants'],
            'where_to_find': 'Bengali Tola market lanes',
            'price_details': 'Sandesh ₹40-80; Chaat ₹30-60'
        },
        'luxa': {
            'area': 'Luxa',
            'famous_dishes': ['Dhaba food', 'Paratha', 'Thali'],
            'where_to_find': 'Station vicinity & transit roads',
            'price_details': 'Paratha ₹40-70; Thali ₹120-250'
        },
        'sarnath': {
            'area': 'Sarnath (tourist belt)',
            'famous_dishes': ['Vegetarian thalis', 'Café food'],
            'where_to_find': 'Near Sarnath site entrances & kiosks',
            'price_details': 'Veg Thali ₹150-300; Coffee ₹100-200'
        },
        'raj_ghat': {
            'area': 'Raj Ghat / Bhelupur edge',
            'famous_dishes': ['Chaat', 'Sweets', 'Local eateries'],
            'where_to_find': 'Raj Ghat junctions and Bhelupur edge',
            'price_details': 'Chaat ₹30-60; Sweets ₹20-80'
        },
        'kabir_chaura': {
            'area': 'Kabir Chauraha / Kabir Math',
            'famous_dishes': ['Chaat', 'Small roadside plates'],
            'where_to_find': 'Kabir Chauraha junction',
            'price_details': 'Aloo Tikki ₹30-50; Pakora ₹30-50'
        },
        'lanka_crossing': {
            'area': 'Lanka Crossing',
            'famous_dishes': ['Pahalwan Lassi', 'Chachi ki Kachori'],
            'where_to_find': 'Lanka trisection / Lahartara (relocated)',
            'price_details': 'Lassi ₹40-150 (Pahalwan Lassi); Kachori ₹20-80 (Chachi Ki Kachori)'
        },
        'harahua': {
            'area': 'Harahua / Kabir Chowk fringe',
            'famous_dishes': ['Breakfast snacks', 'Chaat'],
            'where_to_find': 'Harahua market lanes',
            'price_details': 'Samosa ₹15-30; Chaat ₹30-60'
        },
        'jaitpura': {
            'area': 'Jaitpura',
            'famous_dishes': ['Tiffin-centres', 'Chaat'],
            'where_to_find': 'Jaitpura market and lanes',
            'price_details': 'Veg Tiffin ₹80-120; Chaat ₹30-60'
        },
        'bhadaini': {
            'area': 'Bhadaini',
            'famous_dishes': ['Chaat', 'Mithai', 'Confectionery'],
            'where_to_find': 'Bhadaini markets',
            'price_details': 'Chaat ₹20-60; Sweets ₹20-80'
        },
        'visheshwarganj': {
            'area': 'Visheshwarganj',
            'famous_dishes': ['Poori-Aloo', 'Kachori', 'Sweets'],
            'where_to_find': 'Visheshwarganj markets & alleys',
            'price_details': 'Poori-Aloo ₹40-70; Kachori ₹20-40; Sweets ₹20-80'
        },
        'kachori_gali': {
            'area': 'Kachori Gali',
            'famous_dishes': ['Kachori-sabzi', 'Breakfast combos'],
            'where_to_find': 'Kachori lanes near Chowk/Godowlia',
            'price_details': 'Kachori ₹15-80 (Golu Kachori); Sabzi plate ₹40-80'
        },
        'malviya_nagar': {
            'area': 'Malviya Nagar',
            'famous_dishes': ['Bakeries', 'Cafes', 'Restaurant mains'],
            'where_to_find': 'Malviya Nagar shopping strips',
            'price_details': 'Sandwich ₹120-250; Pastry ₹80-150; North Indian ₹150-400'
        },
        'cantt_east': {
            'area': 'Cantonment Market East',
            'famous_dishes': ['Bakeries', 'Continental', 'Indian breakfasts'],
            'where_to_find': 'East Cantt Market lanes',
            'price_details': 'Breakfast combo ₹120-350; Bakery items ₹80-200'
        },
        'mughal_sarai': {
            'area': 'Mughal Sarai fringe',
            'famous_dishes': ['Highway dhaba food', 'Parathas', 'Thalis'],
            'where_to_find': 'Arterial roads near transit hubs',
            'price_details': 'Paratha ₹50-120; Thali ₹120-300'
        },
        'kamachha': {
            'area': 'Kamachha',
            'famous_dishes': ['Local chaat', 'Family restaurants'],
            'where_to_find': 'Kamachha market pockets',
            'price_details': 'Chaat ₹30-60; Veg Plate ₹80-150'
        },
        'sigra_ext': {
            'area': 'Sigra Extension',
            'famous_dishes': ['Family restaurants', 'Street food'],
            'where_to_find': 'Sigra extension market',
            'price_details': 'Veg Thali ₹120-300; Chaat ₹40-80'
        },
        'shivala': {
            'area': 'Shivala (near ghats)',
            'famous_dishes': ['Ghat snacks', 'Pakoras', 'Tea'],
            'where_to_find': 'Approaches to Shivala ghat',
            'price_details': 'Pakora ₹30-60; Tea ₹10-20; Seasonal sweets ₹30-100'
        },
        'lohta': {
            'area': 'Lohta',
            'famous_dishes': ['Dhaba heavy meals', 'Parathas', 'Thalis'],
            'where_to_find': 'Roadside dhabas near industrial belt',
            'price_details': 'Paratha ₹60-150; Thali ₹120-400'
        },
        'rampur': {
            'area': 'Rampur',
            'famous_dishes': ['Local sweets', 'Chaat'],
            'where_to_find': 'Rampur market lanes',
            'price_details': 'Chaat ₹20-60; Sweets ₹20-80'
        },
        'harihar_pura': {
            'area': 'Harihar Pura',
            'famous_dishes': ['Mithai', 'Breakfast stalls', 'Home-style snacks'],
            'where_to_find': 'Tucked lanes in residential pockets',
            'price_details': 'Kachori ₹20-40; Breakfast combos ₹40-120'
        },
        'suraj_kund': {
            'area': 'Suraj Kund pockets',
            'famous_dishes': ['Evening snacks', 'Chaat', 'Tea'],
            'where_to_find': 'Suraj Kund junctions & market strips',
            'price_details': 'Chaat ₹30-80; Tea & snacks ₹10-60'
        },
        'bairahana': {
            'area': 'Bairahana Market fringe',
            'famous_dishes': ['Chaat', 'Sweets', 'Tea stalls'],
            'where_to_find': 'Bairahana market lanes',
            'price_details': 'Chaat ₹20-80; Samosa ₹15-30; Tea ₹10-20'
        },
        'madanpura': {
            'area': 'Madanpura',
            'famous_dishes': ['Vegetarian plates', 'Sweets', 'Chaat'],
            'where_to_find': 'Madanpura market streets',
            'price_details': 'Veg plate ₹100-200; Chaat ₹30-80; Sweets ₹20-80'
        }
    }

    # Area aliases for matching
    AREA_ALIASES = {
        'assi ghat': 'assi', 'assi food street': 'assi',
        'bhu': 'lanka', 'near bhu': 'lanka', 'bhu area': 'bhu_area',
        'cantt': 'cantt', 'cantonment': 'cantt', 'station': 'cantt',
        'godaulia': 'godowlia',
        'bhelupura': 'bhelupur', 'ip mall': 'bhelupur',
        'pahariya': 'paharia',
        'kashi vishwanath': 'vishwanath', 'vishwanath gali': 'vishwanath',
        'dashashwamedh ghat': 'dashashwamedh',
        'jhv mall': 'cantt',
        'lanka bhu': 'lanka', 'lanka crossing': 'lanka_crossing',
        'sigra mall': 'sigra',
        'sarnath museum': 'sarnath', 'dhamek stupa': 'sarnath'
    }

    def __init__(self):
        self.name = "FoodHyperlocalKnowledge"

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
        for area_key, area_data in self.AREA_FOOD.items():
            area_name = area_data['area'].lower()
            if area_name in query_lower or area_key in query_lower:
                return area_key

        return None

    def get_area_food(self, area_key: str) -> Optional[Dict]:
        """Get food info for an area"""
        return self.AREA_FOOD.get(area_key)

    def query(self, user_query: str) -> Optional[Tuple[str, float]]:
        """
        Answer queries about food in specific areas.
        Returns (answer, confidence) or None if no match.
        """
        query_lower = self._normalize_text(user_query)

        # Check for area-specific food query
        food_keywords = ['food', 'eat', 'restaurant', 'where to eat', 'what to eat', 'hungry', 'snack', 'meal']
        is_food_query = any(kw in query_lower for kw in food_keywords)

        # Find area in query
        area_key = self._find_area(user_query)

        if area_key:
            area_data = self.get_area_food(area_key)
            if area_data:
                response = f"🍽️ **Food in {area_data['area']}**\n\n"
                response += f"**Famous dishes:** {', '.join(area_data['famous_dishes'])}\n\n"
                response += f"📍 **Where to find:** {area_data['where_to_find']}\n\n"
                response += f"💰 **Prices:**\n{area_data['price_details']}\n\n"

                # Add area-specific tips
                if 'lanka' in area_key:
                    response += "💡 **Tip:** Lanka is THE student hub - cheap & delicious! Don't miss Pehalwan Lassi and momos!"
                elif 'assi' in area_key:
                    response += "💡 **Tip:** Assi has the best cafe vibes! Try kulhad chaat at sunset."
                elif 'chowk' in area_key:
                    response += "💡 **Tip:** Chowk has the most authentic Banarasi taste! Try Malaiyo in winter mornings."
                elif 'godowlia' in area_key:
                    response += "💡 **Tip:** Blue Lassi is a must-visit - 80+ flavors! Gets crowded, go early."
                elif 'cantt' in area_key:
                    response += "💡 **Tip:** JHV Mall has good variety including Korean & Continental options."

                return (response, 0.90)

        # If no specific area but food query, suggest popular areas
        if is_food_query and not area_key:
            response = """🍽️ **Where to eat in Varanasi - By Area:**

**For Street Food & Chaat:**
• Godowlia - Blue Lassi, Kachori, Chaat
• Chowk - Kachori Gali, Malaiyo, Tamatar Chaat

**For Students/Budget:**
• Lanka - Momos ₹40-80, Lassi, Thalis ₹80-150

**For Cafes & Modern Food:**
• Assi Ghat - Pizza, Burgers, Shakes ₹100-300
• Cantt/JHV Mall - Continental, Korean ₹200-500

**For Authentic Banarasi:**
• Chowk/Kachori Gali - Kachori Sabzi ₹20-80
• Dashashwamedh - Ghat snacks, Tea

Tell me which area you're in and I'll give specific recommendations! 🙏"""
            return (response, 0.80)

        return None

    def get_all_areas(self) -> List[str]:
        """Get list of all areas"""
        return [data['area'] for data in self.AREA_FOOD.values()]


# Test the layer
if __name__ == "__main__":
    food = FoodHyperlocalKnowledge()

    test_queries = [
        "What to eat in Lanka?",
        "Food near Assi Ghat",
        "Where to eat in Godowlia?",
        "Restaurants in Cantt",
        "Food in Chowk area"
    ]

    for q in test_queries:
        result = food.query(q)
        if result:
            print(f"Q: {q}")
            print(f"A: {result[0][:300]}...")
            print(f"Confidence: {result[1]:.2f}")
            print("---")
