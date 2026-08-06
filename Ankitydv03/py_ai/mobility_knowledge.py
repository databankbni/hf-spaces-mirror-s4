# =====================================================
# PLATOPY - Mobility Knowledge Layer
# Auto fares, transport between all major Varanasi locations
# Source: varanasi_mobility_layer.json (102 routes, 31 nodes)
# =====================================================

import json
import os
import re

class MobilityKnowledge:
    """
    Handles auto fare and transport queries.
    Covers 102 routes between 31 major Varanasi locations.
    """

    NAME = "Mobility & Auto Fares"
    PRIORITY = 92

    # All 31 nodes with common name aliases
    NODE_ALIASES = {
        'assi': 'assi_ghat',
        'assi ghat': 'assi_ghat',
        'airport': 'babatpur_airport',
        'babatpur': 'babatpur_airport',
        'banaras station': 'banaras_station',
        'manduadih': 'banaras_station',
        'manduadih station': 'banaras_station',
        'bhelupur': 'bhelupur',
        'bhu': 'bhu_gate',
        'bhu gate': 'bhu_gate',
        'lanka': 'lanka',
        'cantt': 'cantt',
        'cantonment': 'cantt',
        'chaukaghat': 'chaukaghat',
        'chitaipur': 'chitaipur',
        'chowk': 'chowk',
        'durgakund': 'durgakund',
        'godowlia': 'godowlia',
        'hyderabad gate': 'hyderabad_gate',
        'kashi station': 'kashi_station',
        'kashi railway station': 'kashi_station',
        'lahurabir': 'lahurabir',
        'luxa': 'luxa',
        'mahmoorganj': 'mahmoorganj',
        'maidagin': 'maidagin',
        'mohan sarai': 'mohan_sarai',
        'naria': 'naria',
        'padav': 'padav',
        'paharia': 'paharia',
        'pandeypur': 'pandeypur',
        'rajghat': 'rajghat',
        'ramnagar': 'ramnagar',
        'ramnagar fort': 'ramnagar_fort',
        'rath yatra': 'rath_yatra',
        'rathyatra': 'rath_yatra',
        'sarnath': 'sarnath',
        'shivpur': 'shivpur',
        'sigra': 'sigra',
        'sunderpur': 'sunderpur',
    }

    # Route lookup keywords
    TRANSPORT_KEYWORDS = [
        'auto', 'fare', 'price', 'cost', 'rate', 'charge', 'how much',
        'kitna', 'kitne', 'paisa', 'rupee', 'rickshaw', 'reach', 'go to',
        'kaise jaaye', 'kaise pahunche', 'transport', 'getting to',
        'from', 'to', 'between', 'distance', 'how far', 'how to get'
    ]

    def __init__(self):
        self.routes = {}      # {(from_id, to_id): route_data}
        self.node_names = {}  # {node_id: display_name}
        self._load_data()

    def _load_data(self):
        """Load mobility data from JSON"""
        data_path = os.path.join(os.path.dirname(__file__), 'varanasi_mobility_layer.json')

        if not os.path.exists(data_path):
            print("⚠️  varanasi_mobility_layer.json not found — mobility layer disabled")
            return

        with open(data_path, 'r') as f:
            data = json.load(f)

        # Load nodes
        for node in data.get('nodes', []):
            self.node_names[node['id']] = node['name']

        # Load routes
        for route in data.get('routes', []):
            key = (route['from'], route['to'])
            self.routes[key] = route

        print(f"   ✅ Mobility: {len(self.routes)} routes, {len(self.node_names)} locations loaded")

    def can_handle(self, message):
        """Check if this message is a transport/fare query"""
        msg_lower = message.lower()
        has_transport_keyword = any(kw in msg_lower for kw in self.TRANSPORT_KEYWORDS)
        has_location = any(alias in msg_lower for alias in self.NODE_ALIASES)
        return has_transport_keyword and has_location

    def _resolve_node(self, text):
        """Find which node ID is mentioned in the text"""
        text_lower = text.lower()
        # Try longest match first
        matches = []
        for alias, node_id in self.NODE_ALIASES.items():
            if alias in text_lower:
                matches.append((len(alias), node_id))
        if matches:
            matches.sort(reverse=True)
            return matches[0][1]
        return None

    def _detect_locations(self, message):
        """Detect FROM and TO locations in message"""
        msg_lower = message.lower()

        # Try to find two locations
        found_nodes = []
        used_positions = set()

        # Sort by length to find longest match first
        sorted_aliases = sorted(self.NODE_ALIASES.items(), key=lambda x: len(x[0]), reverse=True)

        for alias, node_id in sorted_aliases:
            pos = msg_lower.find(alias)
            if pos != -1:
                # Check not already covered
                positions = set(range(pos, pos + len(alias)))
                if not positions.intersection(used_positions):
                    found_nodes.append((pos, node_id))
                    used_positions.update(positions)

        found_nodes.sort(key=lambda x: x[0])  # Sort by position in message
        node_ids = [n[1] for n in found_nodes]
        return node_ids[:2]  # Return max 2 locations

    def query(self, message):
        """
        Handle a transport/fare query.
        Returns (answer_text, confidence) or None
        """
        if not self.routes:
            return None

        locations = self._detect_locations(message)

        if len(locations) == 2:
            from_id, to_id = locations[0], locations[1]
            return self._get_fare_response(from_id, to_id)

        elif len(locations) == 1:
            loc_id = locations[0]
            return self._get_from_location_response(loc_id, message)

        return None

    def _get_fare_response(self, from_id, to_id):
        """Get fare between two specific locations"""
        route = self.routes.get((from_id, to_id)) or self.routes.get((to_id, from_id))

        from_name = self.node_names.get(from_id, from_id.replace('_', ' ').title())
        to_name = self.node_names.get(to_id, to_id.replace('_', ' ').title())

        if not route:
            # Estimate based on nearby routes
            return (
                f"I don't have the exact fare data for {from_name} to {to_name}, "
                f"but a reserved auto in Varanasi typically costs ₹50-200 depending on distance. "
                f"For shared autos, expect ₹10-30. Always confirm the fare before boarding!",
                0.6,
                'Mobility & Auto Fares'
            )

        dist = route.get('distance_km', '?')
        shared = route.get('shared_auto', {})
        reserved = route.get('reserved_auto', {})

        response = f"Auto fares from {from_name} to {to_name} ({dist} km):\n\n"

        if shared and shared.get('min'):
            response += f"Shared auto: ₹{shared['min']}–{shared['max']} per person\n"

        if reserved and reserved.get('min'):
            response += f"Reserved auto: ₹{reserved['min']}–{reserved['max']}\n"

        # Tips based on route tags
        tags = route.get('tags', [])
        if 'tourist' in tags:
            response += "\nTip: This is a tourist route — drivers may quote higher. Always ask for the meter or confirm fare before boarding."
        if 'high_frequency' in tags:
            response += "\nShared autos run very frequently on this route."
        if 'student' in tags:
            response += "\nThis is a popular student route — shared autos are easy to find."

        confidence = route.get('confidence', 0.8)
        return response, confidence, 'Mobility & Auto Fares'

    def _get_from_location_response(self, loc_id, message):
        """Get common fares from/to a single location"""
        loc_name = self.node_names.get(loc_id, loc_id.replace('_', ' ').title())

        # Find routes from/to this location
        connected = []
        for (from_id, to_id), route in self.routes.items():
            if from_id == loc_id:
                connected.append((to_id, route))

        if not connected:
            return None

        response = f"Auto fares from {loc_name}:\n\n"
        for dest_id, route in connected[:6]:
            dest_name = self.node_names.get(dest_id, dest_id.replace('_', ' ').title())
            dist = route.get('distance_km', '?')
            reserved = route.get('reserved_auto', {})
            shared = route.get('shared_auto', {})

            if reserved and reserved.get('min'):
                fare_str = f"Reserved: ₹{reserved['min']}–{reserved['max']}"
            elif shared and shared.get('min'):
                fare_str = f"Shared: ₹{shared['min']}–{shared['max']}"
            else:
                fare_str = "fare varies"

            response += f"→ {dest_name} ({dist} km): {fare_str}\n"

        response += "\nFor exact fares, ask for the meter or confirm before boarding."
        return response, 0.80, 'Mobility & Auto Fares'