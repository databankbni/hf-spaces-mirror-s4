# =====================================================
# KNOWLEDGE LAYER: AREAS & DISTANCES
# =====================================================
# Contains information about Varanasi areas, localities,
# and distances between places based on city graph data

import re
from typing import Optional, Tuple, List, Dict

class AreasKnowledge:
    """
    Knowledge layer for Varanasi areas, localities, and distances.
    Based on city graph with anchor points and connected places.
    """

    # Distance tiers explanation
    DISTANCE_TIERS = {
        'Inner Core': '0-300m (walking distance, 2-5 mins)',
        'Effective': '300m-1km (short walk/rickshaw, 5-10 mins)',
        'Outer': '1-2km (auto/rickshaw, 10-15 mins)',
        'Extended': '2km+ (auto/cab needed, 15+ mins)'
    }

    # Area graph - Anchor → [Connected places with distances]
    # Format: {anchor: [(place, distance_km, distance_m, tier), ...]}
    AREA_GRAPH = {
        'Pandeypur': [
            ('Daulatpur', 0.20, 200, 'Inner Core'),
            ('Khajuri', 1.60, 1600, 'Extended'),
            ('Jamhi', 3.30, 3300, 'Extended'),
            ('Sajepur', 3.00, 3000, 'Extended'),
            ('Lalpur', 5.00, 5000, 'Extended'),
            ('Police Line', 0.50, 500, 'Effective'),
            ('Paharia', 1.50, 1500, 'Outer'),
            ('Hukulganj', 0.20, 200, 'Inner Core'),
            ('Naibasti', 0.20, 200, 'Inner Core'),
            ('Orderly Bazar', 1.40, 1400, 'Outer'),
            ('Taktakpur', 2.60, 2600, 'Extended'),
            ('Sikraul', 2.00, 2000, 'Extended'),
        ],
        'Paharia': [
            ('Ganpatingar', 0.50, 500, 'Effective'),
            ('Sorang Chauraha', 0.80, 800, 'Effective'),
            ('Pandeypur', 1.50, 1500, 'Outer'),
            ('Om Nagar', 0.05, 50, 'Inner Core'),
            ('Bhaktinagar', 0.20, 200, 'Inner Core'),
            ('Ashok Vihar', 0.60, 600, 'Effective'),
            ('Akatha', 0.30, 300, 'Inner Core'),
            ('Mavaiya', 1.00, 1000, 'Outer'),
            ('Sarnath', 3.00, 3000, 'Extended'),
            ('Dangani', 3.00, 3000, 'Extended'),
            ('Salarpur', 2.50, 2500, 'Extended'),
        ],
        'Ashapur': [
            ('Tilmipur', 0.20, 200, 'Inner Core'),
            ('Mavaiya', 1.50, 1500, 'Outer'),
            ('Dindayalpur', 2.40, 2400, 'Extended'),
            ('Raghunathpur', 3.00, 3000, 'Extended'),
            ('Income Tax Colony', 1.00, 1000, 'Outer'),
            ('Sarnath', 2.00, 2000, 'Extended'),
            ('Harahua', 4.00, 4000, 'Extended'),
        ],
        'Police Line': [
            ('Orderly Bazar', 0.40, 400, 'Effective'),
            ('Hamrautia', 0.20, 200, 'Inner Core'),
            ('Kachani', 0.80, 800, 'Effective'),
            ('Bhojubeer', 1.20, 1200, 'Outer'),
            ('Mahool Alam Road', 1.30, 1300, 'Outer'),
        ],
        'Chaukaghat': [
            ('Cantt', 1.50, 1500, 'Outer'),
            ('Orderly Bazar', 1.50, 1500, 'Outer'),
            ('Maldahiya', 1.70, 1700, 'Extended'),
            ('Sigra', 3.00, 3000, 'Extended'),
            ('Jogadganj', 1.30, 1300, 'Outer'),
            ('Nadesar', 1.00, 1000, 'Outer'),
            ('Railviganj', 3.00, 3000, 'Extended'),
            ('Dhelwariya', 2.00, 2000, 'Extended'),
        ],
        'Lahurabir': [
            ('Chetganj', 0.85, 850, 'Outer'),
            ('Nadesar', 2.00, 2000, 'Extended'),
            ('Chaukaghat', 1.90, 1900, 'Extended'),
            ('Varanasi Junction', 1.60, 1600, 'Extended'),
            ('Chowk', 1.50, 1500, 'Outer'),
            ('Bulanala', 1.50, 1500, 'Outer'),
            ('Maldahiya', 1.20, 1200, 'Outer'),
            ('Jagatganj', 1.00, 1000, 'Outer'),
            ('Sant Kabir Road', 0.80, 800, 'Effective'),
            ('Beniya Bagh', 1.10, 1100, 'Outer'),
            ('Govindpura', 2.00, 2000, 'Extended'),
            ('Siddhigiri Bagh', 1.80, 1800, 'Extended'),
        ],
        'Lanka': [
            ('Saket Nagar', 1.50, 1500, 'Outer'),
            ('Nagwa', 2.50, 2500, 'Extended'),
            ('Bhagwanpur', 2.20, 2200, 'Extended'),
            ('Dharma Nagar', 2.00, 2000, 'Extended'),
            ('Anandbagh', 1.80, 1800, 'Extended'),
            ('Naria', 0.85, 850, 'Effective'),
            ('Sundarpur', 2.10, 2100, 'Extended'),
            ('Durgakund', 1.50, 1500, 'Outer'),
            ('Bhelupura', 3.10, 3100, 'Extended'),
            ('Mahmoorganj', 5.30, 5300, 'Extended'),
            ('Manduadih', 5.70, 5700, 'Extended'),
            ('BHU', 0.25, 250, 'Inner Core'),
        ],
    }

    # Aliases for common area names
    AREA_ALIASES = {
        'cantt': 'Cantt',
        'cantonment': 'Cantt',
        'station': 'Varanasi Junction',
        'railway station': 'Varanasi Junction',
        'varanasi junction': 'Varanasi Junction',
        'bhu': 'BHU',
        'university': 'BHU',
        'assi': 'Assi Ghat',
        'assi ghat': 'Assi Ghat',
        'godowlia': 'Godowlia',
        'godaulia': 'Godowlia',
        'dashashwamedh': 'Dashashwamedh Ghat',
        'lanka': 'Lanka',
        'sigra': 'Sigra',
        'sarnath': 'Sarnath',
        'lahurabir': 'Lahurabir',
        'chowk': 'Chowk',
        'maldahiya': 'Maldahiya',
        'bhelupur': 'Bhelupura',
        'bhelupura': 'Bhelupura',
        'nadesar': 'Nadesar',
        'paharia': 'Paharia',
        'pahariya': 'Paharia',
        'pandeypur': 'Pandeypur',
    }

    # Major areas with descriptions
    MAJOR_AREAS = {
        'Lanka': {
            'type': 'Student Hub',
            'description': 'Bustling area near BHU, famous for student life, cheap food, momos, and bookstores',
            'known_for': ['Street food', 'Momos', 'Student hangouts', 'Bookshops', 'Pehalwan Lassi'],
            'nearby': ['BHU', 'Assi Ghat', 'Naria', 'Durgakund']
        },
        'Assi Ghat': {
            'type': 'Tourist & Spiritual',
            'description': 'Popular ghat known for peaceful mornings, yoga, and cafes',
            'known_for': ['Sunrise view', 'Yoga', 'Cafes', 'Evening walks', 'Boat rides'],
            'nearby': ['Lanka', 'Tulsi Ghat', 'BHU']
        },
        'Godowlia': {
            'type': 'Commercial Old City',
            'description': 'Heart of old Varanasi with narrow lanes, markets, and temples',
            'known_for': ['Shopping', 'Street food', 'Silk sarees', 'Chaat', 'Blue Lassi'],
            'nearby': ['Dashashwamedh Ghat', 'Chowk', 'Vishwanath Temple']
        },
        'Sigra': {
            'type': 'Modern Commercial',
            'description': 'Modern commercial area with malls, restaurants, and hospitals',
            'known_for': ['Shopping malls', 'Restaurants', 'Hospitals', 'IP Mall'],
            'nearby': ['Bhelupur', 'Cantt', 'Mahmoorganj']
        },
        'Cantt': {
            'type': 'Transit Hub',
            'description': 'Clean, organized area near railway station with hotels',
            'known_for': ['Varanasi Junction', 'Hotels', 'JHV Mall', 'Restaurants'],
            'nearby': ['Sigra', 'Nadesar', 'Lahurabir']
        },
        'Sarnath': {
            'type': 'Buddhist Heritage',
            'description': 'Buddhist pilgrimage site where Buddha gave his first sermon',
            'known_for': ['Dhamek Stupa', 'Sarnath Museum', 'Deer Park', 'Buddhist temples'],
            'nearby': ['Paharia', 'Pandeypur']
        },
        'Chowk': {
            'type': 'Old City Heart',
            'description': 'Traditional old city area with famous kachori lanes and temples',
            'known_for': ['Kachori Gali', 'Sweets', 'Vishwanath Temple access', 'Malaiyo'],
            'nearby': ['Godowlia', 'Vishwanath', 'Lahurabir']
        },
        'BHU': {
            'type': 'University Campus',
            'description': 'Banaras Hindu University - one of Asia\'s largest universities',
            'known_for': ['University campus', 'Vishwanath Temple', 'Museums', 'Gardens'],
            'nearby': ['Lanka', 'Assi Ghat', 'Nagwa']
        }
    }

    def __init__(self):
        self.name = "AreasKnowledge"
        # Build reverse lookup for distances
        self._build_distance_lookup()

    def _build_distance_lookup(self):
        """Build a lookup dict for quick distance queries"""
        self.distance_lookup = {}
        for anchor, connections in self.AREA_GRAPH.items():
            for place, km, m, tier in connections:
                # Store both directions
                key1 = (anchor.lower(), place.lower())
                key2 = (place.lower(), anchor.lower())
                self.distance_lookup[key1] = (km, m, tier)
                self.distance_lookup[key2] = (km, m, tier)

    def _normalize_area(self, area: str) -> str:
        """Normalize area name using aliases"""
        area_lower = area.lower().strip()
        return self.AREA_ALIASES.get(area_lower, area.title())

    def _extract_areas_from_query(self, query: str) -> List[str]:
        """Extract area names from query"""
        query_lower = query.lower()
        found_areas = []

        # Check aliases first
        for alias, real_name in self.AREA_ALIASES.items():
            if alias in query_lower:
                found_areas.append(real_name)

        # Check graph areas
        all_areas = set()
        for anchor in self.AREA_GRAPH.keys():
            all_areas.add(anchor)
            for place, _, _, _ in self.AREA_GRAPH[anchor]:
                all_areas.add(place)

        for area in all_areas:
            if area.lower() in query_lower and area not in found_areas:
                found_areas.append(area)

        return found_areas

    def get_distance(self, from_area: str, to_area: str) -> Optional[Dict]:
        """Get distance between two areas"""
        from_norm = self._normalize_area(from_area).lower()
        to_norm = self._normalize_area(to_area).lower()

        key = (from_norm, to_norm)
        if key in self.distance_lookup:
            km, m, tier = self.distance_lookup[key]
            return {
                'from': from_area,
                'to': to_area,
                'distance_km': km,
                'distance_m': m,
                'tier': tier,
                'tier_description': self.DISTANCE_TIERS.get(tier, '')
            }
        return None

    def get_nearby_places(self, area: str) -> Optional[List[Dict]]:
        """Get places near an area"""
        area_norm = self._normalize_area(area)

        if area_norm in self.AREA_GRAPH:
            return [
                {
                    'place': place,
                    'distance_km': km,
                    'distance_m': m,
                    'tier': tier
                }
                for place, km, m, tier in self.AREA_GRAPH[area_norm]
            ]

        # Check if it's a connected place
        nearby = []
        for anchor, connections in self.AREA_GRAPH.items():
            for place, km, m, tier in connections:
                if place.lower() == area_norm.lower():
                    nearby.append({
                        'place': anchor,
                        'distance_km': km,
                        'distance_m': m,
                        'tier': tier
                    })
        return nearby if nearby else None

    def get_area_info(self, area: str) -> Optional[Dict]:
        """Get information about a major area"""
        area_norm = self._normalize_area(area)

        for area_name, info in self.MAJOR_AREAS.items():
            if area_name.lower() == area_norm.lower():
                return {
                    'name': area_name,
                    **info
                }
        return None

    def query(self, user_query: str) -> Optional[Tuple[str, float]]:
        """
        Answer queries about areas and distances.
        Returns (answer, confidence) or None if no match.
        """
        query_lower = user_query.lower()

        # Check for distance queries
        distance_keywords = ['how far', 'distance', 'far from', 'km from', 'near', 'close to', 'reach', 'get to']
        is_distance_query = any(kw in query_lower for kw in distance_keywords)

        # Check for area info queries
        info_keywords = ['tell me about', 'what is', 'describe', 'info about', 'known for', 'famous for']
        is_info_query = any(kw in query_lower for kw in info_keywords)

        # Check for nearby queries
        nearby_keywords = ['nearby', 'near', 'around', 'close to', 'places near', 'what\'s near']
        is_nearby_query = any(kw in query_lower for kw in nearby_keywords)

        # Extract areas from query
        areas = self._extract_areas_from_query(user_query)

        # Handle distance query between two areas
        if is_distance_query and len(areas) >= 2:
            dist_info = self.get_distance(areas[0], areas[1])
            if dist_info:
                response = f"📍 **Distance: {areas[0]} to {areas[1]}**\n\n"
                response += f"• Distance: {dist_info['distance_km']} km ({dist_info['distance_m']} meters)\n"
                response += f"• Category: {dist_info['tier']} - {dist_info['tier_description']}\n"

                if dist_info['distance_km'] < 0.5:
                    response += "\n💡 Walking distance! Should take 5-10 mins on foot."
                elif dist_info['distance_km'] < 2:
                    response += "\n💡 Take an auto-rickshaw or e-rickshaw. ~10-15 mins."
                else:
                    response += "\n💡 Auto or cab recommended. Check transport fares!"

                return (response, 0.90)

        # Handle area info query
        if is_info_query and len(areas) >= 1:
            area_info = self.get_area_info(areas[0])
            if area_info:
                response = f"📍 **{area_info['name']}** ({area_info['type']})\n\n"
                response += f"{area_info['description']}\n\n"
                response += f"**Known for:** {', '.join(area_info['known_for'])}\n"
                response += f"**Nearby:** {', '.join(area_info['nearby'])}"
                return (response, 0.88)

        # Handle nearby places query
        if is_nearby_query and len(areas) >= 1:
            nearby = self.get_nearby_places(areas[0])
            if nearby:
                response = f"📍 **Places near {areas[0]}:**\n\n"

                # Sort by distance
                nearby_sorted = sorted(nearby, key=lambda x: x['distance_km'])

                for i, place in enumerate(nearby_sorted[:8], 1):
                    tier_emoji = {'Inner Core': '🚶', 'Effective': '🚶‍♂️', 'Outer': '🛺', 'Extended': '🚗'}
                    emoji = tier_emoji.get(place['tier'], '📍')
                    response += f"{i}. {emoji} **{place['place']}** - {place['distance_km']} km ({place['tier']})\n"

                return (response, 0.85)

        # Handle single area query
        if len(areas) == 1:
            area_info = self.get_area_info(areas[0])
            if area_info:
                response = f"📍 **{area_info['name']}** - {area_info['type']}\n\n"
                response += f"{area_info['description']}\n\n"
                response += f"**Known for:** {', '.join(area_info['known_for'])}"
                return (response, 0.80)

        return None


# Test the layer
if __name__ == "__main__":
    areas = AreasKnowledge()

    test_queries = [
        "How far is Lanka from BHU?",
        "What is the distance between Assi and Godowlia?",
        "Tell me about Lanka area",
        "What's near Sarnath?",
        "Places near Cantt station"
    ]

    for q in test_queries:
        result = areas.query(q)
        if result:
            print(f"Q: {q}")
            print(f"A: {result[0]}")
            print(f"Confidence: {result[1]:.2f}")
            print("---")
