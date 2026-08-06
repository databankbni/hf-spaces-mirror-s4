# =====================================================
# KNOWLEDGE LAYER: SHOPPING & MARKETS
# =====================================================
# Contains shopping information: sarees, handicrafts, markets, prices
# Data sourced from web research (2026)

import re
from typing import Optional, Tuple, List, Dict


class ShoppingHyperlocalKnowledge:
    """
    Knowledge layer for shopping in Varanasi.
    Markets, prices, what to buy, bargaining tips.
    """

    # Shopping markets with complete information
    MARKETS = {
        'thatheri_bazaar': {
            'name': 'Thatheri Bazaar',
            'aliases': ['thatheri', 'weaver community', 'weaving hub'],
            'known_for': 'Heart of Varanasi weaving community, direct from weavers',
            'items': ['Banarasi sarees', 'Silk fabrics', 'Brocade work', 'Direct weaver access'],
            'price_range': '₹5,000 - ₹80,000 (artisan sarees)',
            'tips': 'Walk into homes where looms sit. Best prices as you buy direct from weavers. Can take weeks to months for custom pieces.',
            'location': 'Old city, near weaving community'
        },
        'godowlia': {
            'name': 'Godowlia',
            'aliases': ['godaulia', 'godowlia market'],
            'known_for': 'Adjacent to Kashi Vishwanath, all varieties of Banarasi',
            'items': ['Pure silk sarees', 'Katan', 'Georgette', 'All colors & textures'],
            'price_range': '₹8,000 - ₹2,00,000+',
            'tips': 'Tourist area so negotiate well. Good variety. Near temple so convenient stop.',
            'location': 'Adjacent to Vishwanath Temple'
        },
        'julaiya_market': {
            'name': 'Julaiya Market',
            'aliases': ['julaiya', 'bunkar market', 'manufacturer market'],
            'known_for': 'Manufacturer and weaver (bunkar) market, 100,000+ designs',
            'items': ['Modern designs', 'Traditional patterns', 'Bulk options', 'Textile mills'],
            'price_range': '₹5,000 - ₹1,00,000+',
            'tips': 'Explore over 100,000 designs. Good for wholesale or bulk. Mix of modern and traditional.',
            'location': 'Main textile market area'
        },
        'dashashwamedh': {
            'name': 'Dashashwamedh Market',
            'aliases': ['dashashwamedh bazaar', 'ghat market'],
            'known_for': 'Best local street market, numerous saree shops',
            'items': ['Banarasi sarees', 'Souvenirs', 'Handicrafts', 'Tourist items'],
            'price_range': '₹3,000 - ₹50,000',
            'tips': 'Tourist heavy area. Bargain 30-40%. Check authenticity carefully.',
            'location': 'Near Dashashwamedh Ghat'
        },
        'chowk_market': {
            'name': 'Chowk Market',
            'aliases': ['chowk', 'chowk bazaar'],
            'known_for': 'Endless variety, salwar suits, fabrics, affordable',
            'items': ['Banarasi sarees', 'Salwar suits', 'Fabrics', 'Dress materials'],
            'price_range': '₹2,000 - ₹40,000',
            'tips': 'Very affordable. Great variety. Need patience to explore fully.',
            'location': 'Old city market area'
        },
        'vishwanath_gali': {
            'name': 'Vishwanath Gali',
            'aliases': ['temple lane', 'vishwanath lane'],
            'known_for': 'Near temple, traditional shops, high footfall',
            'items': ['Premium Banarasi sarees', 'Temple souvenirs', 'Religious items'],
            'price_range': '₹10,000 - ₹2,00,000+',
            'tips': 'Premium area. Fixed price shops available. Check for GI tag.',
            'location': 'Lane leading to Kashi Vishwanath'
        }
    }

    # Trusted shops (from web research)
    TRUSTED_SHOPS = {
        'sumangal_banaras': {
            'name': 'Sumangal Banaras',
            'established': '1970 (50+ years)',
            'specialty': 'Pure handwoven Banarasi sarees',
            'price_range': '₹8,000 - ₹80,000',
            'trust_level': 'High',
            'tips': 'Family business, authentic pieces'
        },
        'vandana_sarees': {
            'name': 'Vandana Sarees / Vandana Silks',
            'established': '1970 (50+ years legacy)',
            'specialty': 'Pure silk sarees, preserving Banaras artistry',
            'price_range': '₹10,000 - ₹2,00,000+',
            'trust_level': 'High',
            'tips': 'Well-established, quality guaranteed'
        },
        'jds_banaras': {
            'name': 'JDS Banaras (Baldev Das Sarees)',
            'established': '1913 (110+ years)',
            'specialty': 'Oldest shop, heirloom quality',
            'price_range': '₹15,000 - ₹2,00,000+',
            'trust_level': 'Very High',
            'tips': 'Century-old legacy, premium pieces'
        },
        'albeli_fashions': {
            'name': 'Albeli Fashions',
            'established': '1990 (30+ years)',
            'specialty': 'Authentic hand-woven silk sarees',
            'price_range': '₹8,000 - ₹1,00,000',
            'trust_level': 'High',
            'tips': 'Good balance of quality and price'
        },
        'up_handloom': {
            'name': 'Uttar Pradesh Handloom Showroom',
            'established': 'Government owned',
            'specialty': 'Fixed prices, guaranteed authenticity',
            'price_range': '₹10,000 - ₹1,50,000',
            'trust_level': 'Very High',
            'tips': 'Located in Sigra/Cantonment. No bargaining but 100% authentic.',
            'location': 'Sigra or Cantonment area'
        }
    }

    # Price guide for Banarasi sarees (2026)
    PRICE_GUIDE = {
        'simple_designs': '₹5,000 - ₹15,000',
        'mid_range': '₹15,000 - ₹40,000',
        'premium': '₹40,000 - ₹80,000',
        'heirloom_quality': '₹80,000 - ₹2,00,000+',
        'weaving_time': 'Weeks to 6 months depending on detail',
        'note': 'True artisan pieces cost ₹8,000 - ₹80,000+ in Varanasi (2026)'
    }

    # Shopping tips
    SHOPPING_TIPS = {
        'bargaining': 'Negotiate 30-40% from quoted price in markets. Street shops expect bargaining. Fixed price shops clearly state "no bargaining".',
        'authenticity': 'Ask for GST bill, check for GI (Geographical Indication) tag, look for Silk Mark certification. Below ₹3,000 is likely not pure silk.',
        'timing': 'Weekday afternoons less crowded. Better attention and negotiation. Mornings and weekends very busy.',
        'scams': 'Avoid touts who approach you. Don\'t trust "special price only for you". Visit multiple shops before deciding.',
        'payment': 'Many shops accept cards now. Keep cash for street vendors. Get proper receipt.',
        'shipping': 'Reputed shops offer shipping to home. Check packaging and insurance.'
    }

    def __init__(self):
        self.name = "ShoppingHyperlocalKnowledge"

    def _normalize_text(self, text: str) -> str:
        """Normalize text for matching"""
        return re.sub(r'[^\w\s]', '', text.lower().strip())

    def _find_market(self, query: str) -> Optional[str]:
        """Find market key from query"""
        query_lower = self._normalize_text(query)

        for key, market in self.MARKETS.items():
            # Check market name
            if self._normalize_text(market['name']) in query_lower:
                return key

            # Check aliases
            for alias in market.get('aliases', []):
                if alias.lower() in query_lower:
                    return key

        return None

    def query(self, user_query: str) -> Optional[Tuple[str, float]]:
        """
        Answer queries about shopping.
        Returns (answer, confidence) or None if no match.
        """
        query_lower = self._normalize_text(user_query)

        # Check for shopping keywords
        shopping_keywords = ['shopping', 'buy', 'saree', 'silk', 'market', 'shop', 'purchase', 'banarasi', 'handicraft', 'souvenir']
        is_shopping_query = any(kw in query_lower for kw in shopping_keywords)

        if not is_shopping_query:
            return None

        # Check for price queries
        if 'price' in query_lower or 'cost' in query_lower or 'how much' in query_lower:
            response = """💰 **Banarasi Saree Price Guide (2026):**

**Price Ranges:**
• Simple designs: ₹5,000 - ₹15,000
• Mid-range quality: ₹15,000 - ₹40,000
• Premium silk: ₹40,000 - ₹80,000
• Heirloom masterpieces: ₹80,000 - ₹2,00,000+

**Important Notes:**
• True artisan sarees: ₹8,000 - ₹80,000+
• Weaving time: Weeks to 6 months
• Below ₹3,000 likely NOT pure silk
• Prices vary by design complexity & quality

💡 **Tip:** {note}""".format(**self.PRICE_GUIDE)
            return (response, 0.90)

        # Check for tips queries
        if 'tip' in query_lower or 'advice' in query_lower or 'how to' in query_lower or 'avoid scam' in query_lower:
            response = """🛍️ **Banarasi Saree Shopping Tips:**

**Bargaining:**
{bargaining}

**Authenticity Check:**
{authenticity}

**Best Timing:**
{timing}

**Avoid Scams:**
{scams}

**Payment:**
{payment}

**Shipping:**
{shipping}

💡 **Pro tip:** Visit 3-4 shops before deciding. Don't rush!""".format(**self.SHOPPING_TIPS)
            return (response, 0.88)

        # Check for trusted shops query
        if 'trust' in query_lower or 'best shop' in query_lower or 'authentic' in query_lower or 'recommend' in query_lower:
            response = """🏪 **Trusted Banarasi Saree Shops:**

**1. JDS Banaras (Est. 1913)**
• 110+ years old, heirloom quality
• Price: ₹15,000 - ₹2,00,000+
• Trust: ⭐⭐⭐⭐⭐

**2. Sumangal Banaras (Est. 1970)**
• 50+ years, pure handwoven
• Price: ₹8,000 - ₹80,000
• Trust: ⭐⭐⭐⭐⭐

**3. Vandana Sarees/Silks (Est. 1970)**
• 50+ years legacy, pure silk
• Price: ₹10,000 - ₹2,00,000+
• Trust: ⭐⭐⭐⭐⭐

**4. UP Handloom Showroom (Government)**
• Fixed prices, 100% authentic
• Location: Sigra/Cantonment
• Price: ₹10,000 - ₹1,50,000
• Trust: ⭐⭐⭐⭐⭐ (No bargaining)

**5. Albeli Fashions (Est. 1990)**
• 30+ years, good quality-price balance
• Price: ₹8,000 - ₹1,00,000
• Trust: ⭐⭐⭐⭐

💡 **Best for guaranteed authenticity:** UP Handloom (government shop)"""
            return (response, 0.92)

        # Find specific market
        market_key = self._find_market(user_query)

        if market_key:
            market = self.MARKETS[market_key]
            response = f"🛍️ **{market['name']}**\n\n"
            response += f"**Known for:** {market['known_for']}\n\n"
            response += f"**Items:** {', '.join(market['items'])}\n\n"
            response += f"**Price Range:** {market['price_range']}\n\n"
            response += f"📍 **Location:** {market['location']}\n\n"
            response += f"💡 **Tips:** {market['tips']}"

            return (response, 0.90)

        # List all markets if query mentions "list", "all", "where"
        if 'list' in query_lower or 'all' in query_lower or 'where' in query_lower or 'market' in query_lower:
            response = """🛍️ **Best Markets for Banarasi Sarees:**

**1. Thatheri Bazaar** (Best for direct weaver access)
• Heart of weaving community
• Price: ₹5,000 - ₹80,000
• Walk into homes with looms!

**2. Godowlia** (Near Vishwanath Temple)
• All varieties: silk, katan, georgette
• Price: ₹8,000 - ₹2,00,000+
• Convenient location

**3. Julaiya Market** (Manufacturer hub)
• 100,000+ designs available
• Price: ₹5,000 - ₹1,00,000+
• Modern & traditional

**4. Dashashwamedh Market** (Local street market)
• Best local market
• Price: ₹3,000 - ₹50,000
• Bargain 30-40%

**5. Chowk Market** (Affordable variety)
• Endless options
• Price: ₹2,000 - ₹40,000
• Budget-friendly

**6. Vishwanath Gali** (Premium shops)
• Near temple, high-end
• Price: ₹10,000 - ₹2,00,000+
• Fixed price shops available

💡 **Best for beginners:** Start at Godowlia or UP Handloom (government shop)

**Shopping Circuit:** Thatheri Bazaar → Godowlia → Chowk → Dashashwamedh"""
            return (response, 0.88)

        # Default shopping response
        response = """🛍️ **Shopping for Banarasi Sarees in Varanasi:**

**Price Range (2026):**
• Simple: ₹5,000 - ₹15,000
• Premium: ₹40,000 - ₹80,000
• Heirloom: ₹80,000 - ₹2,00,000+

**Best Markets:**
• Thatheri Bazaar - Direct from weavers
• Godowlia - Near temple, all varieties
• Dashashwamedh - Local street market

**Trusted Shops:**
• JDS Banaras (Est. 1913)
• UP Handloom (Government - fixed price)
• Sumangal/Vandana Sarees (50+ years)

**Shopping Tips:**
• Bargain 30-40% in markets
• Check for GI tag & Silk Mark
• Visit 3-4 shops before buying
• Get GST bill for authenticity

Ask me about specific markets, prices, or tips! 🙏"""

        return (response, 0.80)


# Test the layer
if __name__ == "__main__":
    shopping = ShoppingHyperlocalKnowledge()

    test_queries = [
        "Where to buy Banarasi sarees?",
        "Saree prices in Varanasi",
        "Best trusted saree shops",
        "Shopping tips for sarees",
        "Tell me about Thatheri Bazaar"
    ]

    for q in test_queries:
        result = shopping.query(q)
        if result:
            print(f"Q: {q}")
            print(f"A: {result[0][:300]}...")
            print(f"Confidence: {result[1]:.2f}")
            print("---")
