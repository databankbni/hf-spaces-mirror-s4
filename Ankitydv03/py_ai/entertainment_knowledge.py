# =====================================================
# PLATOPY - Entertainment Knowledge Layer
# Theatres, Malls, Waterparks in Varanasi
# Source: Mall_waterpark_Theatre.xlsx
# =====================================================

class EntertainmentKnowledge:
    """
    Handles queries about cinemas, malls, and waterparks in Varanasi.
    """

    NAME = "Entertainment (Malls, Theatres, Waterparks)"
    PRIORITY = 80

    # ---- THEATRES / CINEMAS ----
    THEATRES = [
        {
            "name": "IP Sigra Mall Cinema",
            "area": "Sigra",
            "location": "Vidyapeeth Rd, Shastri Nagar, Guru Nanak Nagar Colony, Sigra, Varanasi",
            "tips": "Located inside IP Sigra Mall — easy to combine shopping and a movie.",
            "aliases": ["ip sigra", "sigra mall cinema", "ip mall"]
        },
        {
            "name": "JHV Cinemas",
            "area": "Cantonment",
            "location": "678, The Mall Rd, Varanasi Cantonment",
            "tips": "One of the most popular multiplexes in Varanasi. Good screens and sound.",
            "aliases": ["jhv cinema", "jhv cinemas", "jhv mall cinema", "mall road cinema"]
        },
        {
            "name": "Carnival Cinemas PDR",
            "area": "Luxa",
            "location": "2nd Floor, PDR Mall, Luxa Rd, Varanasi",
            "tips": "Inside PDR Mall. Affordable tickets compared to JHV.",
            "aliases": ["carnival", "pdr cinema", "carnival cinemas", "pdr mall cinema"]
        },
        {
            "name": "Chhotu Maharaj Cinema",
            "area": "Mehrauli",
            "location": "Plot No. 237/3, Near St. John's School, Mehrauli, Varanasi",
            "tips": "Budget cinema, good for local Bollywood releases.",
            "aliases": ["chhotu maharaj", "mehrauli cinema"]
        },
        {
            "name": "Vijaya Cinema Hall",
            "area": "Bhelupur",
            "location": "Bhelupur, Varanasi",
            "tips": "Old-school single screen cinema in Bhelupur.",
            "aliases": ["vijaya cinema", "bhelupur cinema", "vijaya hall"]
        },
        {
            "name": "Pari Cineplex",
            "area": "Babatpur",
            "location": "Satomahua Airport Road, Near Kawasaki Bike Showroom, Babatpur, Varanasi",
            "tips": "Near the airport road. Great option if you're coming from that side.",
            "aliases": ["pari cineplex", "pari cinema", "babatpur cinema"]
        },
    ]

    # ---- MALLS ----
    MALLS = [
        {
            "name": "JHV Mall",
            "area": "Cantonment",
            "location": "The Mall Rd, adj. Hotel Ramada Plaza, Varanasi Cantonment",
            "tips": "The biggest and most premium mall in Varanasi. Has JHV Cinemas inside. Food court is decent.",
            "aliases": ["jhv mall", "mall road mall"]
        },
        {
            "name": "PDR Mall",
            "area": "Luxa",
            "location": "Luxa Rd, Varanasi",
            "tips": "Affordable shopping. Has Carnival Cinemas on 2nd floor.",
            "aliases": ["pdr mall", "luxa mall"]
        },
        {
            "name": "IP Sigra Mall",
            "area": "Sigra",
            "location": "Vidyapeeth Rd, Shastri Nagar, Guru Nanak Nagar Colony, Sigra, Varanasi",
            "tips": "Popular mall in the Sigra area. Good for shopping and movies together.",
            "aliases": ["ip sigra mall", "sigra mall", "ip mall"]
        },
        {
            "name": "Vinayak Plaza",
            "area": "Maldahiya",
            "location": "C30/37-A-1, Maldahiya Crossing, Fatman Rd, Maldahiya, Varanasi",
            "tips": "Smaller shopping center in Maldahiya. Handy for locals in that area.",
            "aliases": ["vinayak plaza", "maldahiya mall"]
        },
        {
            "name": "IP Vijaya Mall",
            "area": "Bhelupur",
            "location": "Bhelupur - Durgakund Rd, Bhelupur, Varanasi",
            "tips": "Multi-story mall near Durgakund. Good mix of shops and eateries.",
            "aliases": ["ip vijaya", "vijaya mall", "bhelupur mall", "durgakund mall"]
        },
        {
            "name": "Kuber Complex",
            "area": "Sigra / Rathyatra",
            "location": "Rathyatra-Sigra, Main Road, Varanasi",
            "tips": "Shopping complex at the Rathyatra junction. Convenient location.",
            "aliases": ["kuber complex", "rathyatra mall"]
        },
        {
            "name": "Swastik City Centre",
            "area": "Sigra / Mahmoorganj",
            "location": "D.58/7, Rathyatra - Mahmoorganj Rd, Sigra, Varanasi",
            "tips": "More of a shopping center than a full mall, but has a good variety of shops.",
            "aliases": ["swastik", "swastik city centre", "swastik city center"]
        },
    ]

    # ---- WATERPARKS ----
    WATERPARKS = [
        {
            "name": "Funtasia Waterpark and Resort",
            "area": "Chandmari (near Ring Road)",
            "location": "Lodhan, near Varanasi Ring Road, Chandmari, Varanasi",
            "tips": "One of the most popular waterparks near Varanasi. Good for families and groups.",
            "aliases": ["funtasia", "funtasia waterpark", "chandmari waterpark"]
        },
        {
            "name": "Varanasi Fun City",
            "area": "Pandeypur / Panchkoshi Road",
            "location": "Sona Talab Pandeypur, Panchkoshi Rd, near St. Mary Convent School, Daniyalpur, Varanasi",
            "tips": "Located near Pandeypur. Good rides and slides for groups.",
            "aliases": ["fun city", "varanasi fun city", "pandeypur waterpark"]
        },
        {
            "name": "Aqua Jungle Water Park & Resort",
            "area": "Near Chunar / Lakhaniya Dari",
            "location": "Latifpur, Ahraura Varanasi-Robertsganj Road, near Lakhaniya Dari, Uttar Pradesh",
            "tips": "A bit far from the city but great for a full-day trip. Set amidst natural surroundings.",
            "aliases": ["aqua jungle", "lakhaniya dari waterpark"]
        },
        {
            "name": "Aqualand Water Park",
            "area": "Harhua / Panchkoshi Road",
            "location": "Ramsinghpur, Panchkoshi Rd, Harhua, Varanasi",
            "tips": "Good for budget trips. Basic facilities but decent slides.",
            "aliases": ["aqualand", "harhua waterpark"]
        },
        {
            "name": "Golden Kashi Waterpark & Resort",
            "area": "Sakaldiha Road / Ring Road",
            "location": "Ring Road, Mahadevpura, Sakaldiha - Mughalsarai Hwy, Uttar Pradesh",
            "tips": "Newer waterpark on the Ring Road side. Clean facilities.",
            "aliases": ["golden kashi", "golden kashi waterpark"]
        },
        {
            "name": "Krishna Gokul Water Park",
            "area": "Ashapur / Salarpur",
            "location": "Ashapur Chandra Chauraha, Balua Rd, near Shitla Mata Mandir, Salarpur, Varanasi",
            "tips": "Near Ashapur area. Good for families with kids.",
            "aliases": ["krishna gokul", "gokul waterpark", "ashapur waterpark"]
        },
        {
            "name": "Aqual World",
            "area": "Mohan Sarai / NH-2",
            "location": "NH 2, Mohan Sarai Bypass, Panditpur, Varanasi",
            "tips": "On the highway side. Easy to reach from Mohan Sarai area.",
            "aliases": ["aqual world", "mohan sarai waterpark", "nh2 waterpark"]
        },
        {
            "name": "Lakhaniya Water Safari & Resort",
            "area": "Chunar",
            "location": "SH 5A, Latifpur, Chunar, Uttar Pradesh",
            "tips": "More of a resort experience. Good for overnight stays combined with Chunar Fort visit.",
            "aliases": ["lakhaniya water safari", "chunar waterpark"]
        },
    ]

    # Keywords that trigger this layer
    THEATRE_KEYWORDS = [
        'cinema', 'movie', 'film', 'theatre', 'theater', 'multiplex',
        'pvr', 'inox', 'show', 'ticket', 'screen', 'watch movie'
    ]
    MALL_KEYWORDS = [
        'mall', 'shopping mall', 'shopping center', 'shopping centre',
        'shopping complex', 'brand', 'store', 'outlet'
    ]
    WATERPARK_KEYWORDS = [
        'waterpark', 'water park', 'water ride', 'splash', 'swimming',
        'slides', 'pool', 'resort', 'amusement', 'fun park', 'outing'
    ]

    def can_handle(self, message):
        msg_lower = message.lower()
        return (
            any(kw in msg_lower for kw in self.THEATRE_KEYWORDS) or
            any(kw in msg_lower for kw in self.MALL_KEYWORDS) or
            any(kw in msg_lower for kw in self.WATERPARK_KEYWORDS)
        )

    def query(self, message):
        msg_lower = message.lower()

        is_theatre = any(kw in msg_lower for kw in self.THEATRE_KEYWORDS)
        is_mall = any(kw in msg_lower for kw in self.MALL_KEYWORDS)
        is_waterpark = any(kw in msg_lower for kw in self.WATERPARK_KEYWORDS)

        # Detect area filter
        area_filter = self._detect_area(msg_lower)

        if is_waterpark:
            return self._waterpark_response(area_filter)
        elif is_theatre and is_mall:
            return self._combined_response(area_filter)
        elif is_theatre:
            return self._theatre_response(area_filter)
        elif is_mall:
            return self._mall_response(area_filter)

        return None

    def _detect_area(self, msg_lower):
        areas = [
            'sigra', 'cantt', 'cantonment', 'bhelupur', 'luxa', 'maldahiya',
            'babatpur', 'pandeypur', 'durgakund', 'assi', 'lanka', 'godowlia'
        ]
        for area in areas:
            if area in msg_lower:
                return area
        return None

    def _filter_by_area(self, items, area):
        if not area:
            return items
        return [i for i in items if area in i['area'].lower() or area in i['location'].lower()] or items

    def _theatre_response(self, area_filter):
        theatres = self._filter_by_area(self.THEATRES, area_filter)
        response = "Here are the cinemas in Varanasi:\n\n"
        for t in theatres[:4]:
            response += f"**{t['name']}** ({t['area']})\n"
            response += f"📍 {t['location']}\n"
            response += f"💡 {t['tips']}\n\n"
        response += "Tip: Book tickets online in advance for weekends — shows fill up fast!"
        return response, 0.92, 'Entertainment Guide'

    def _mall_response(self, area_filter):
        malls = self._filter_by_area(self.MALLS, area_filter)
        response = "Malls and shopping centers in Varanasi:\n\n"
        for m in malls[:4]:
            response += f"**{m['name']}** ({m['area']})\n"
            response += f"📍 {m['location']}\n"
            response += f"💡 {m['tips']}\n\n"
        return response, 0.92, 'Entertainment Guide'

    def _waterpark_response(self, area_filter):
        parks = self._filter_by_area(self.WATERPARKS, area_filter)
        response = "Waterparks near Varanasi:\n\n"
        for p in parks[:4]:
            response += f"**{p['name']}** ({p['area']})\n"
            response += f"📍 {p['location']}\n"
            response += f"💡 {p['tips']}\n\n"
        response += "Tip: Best visited on weekdays to avoid the weekend crowd. Carry sunscreen!"
        return response, 0.92, 'Entertainment Guide'

    def _combined_response(self, area_filter):
        response = "Here's what you need for a movie + mall day in Varanasi:\n\n"
        response += "**Cinemas:**\n"
        for t in self.THEATRES[:3]:
            response += f"• {t['name']} — {t['area']}\n"
        response += "\n**Malls:**\n"
        for m in self.MALLS[:3]:
            response += f"• {m['name']} — {m['area']}\n"
        response += "\nJHV Mall + JHV Cinemas or PDR Mall + Carnival Cinemas are the best combos."
        return response, 0.90, 'Entertainment Guide'