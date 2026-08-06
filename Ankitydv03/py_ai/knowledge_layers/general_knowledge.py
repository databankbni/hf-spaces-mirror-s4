# =====================================================
# KNOWLEDGE LAYER: GENERAL VARANASI KNOWLEDGE
# =====================================================
# Contains frequently asked questions about Varanasi
# History, culture, ghats, religious importance, etc.

import re
from typing import Optional, Tuple

class GeneralKnowledge:
    """
    Knowledge layer for general Varanasi FAQs.
    Covers history, culture, ghats, religion, tourism basics.
    """

    # Question-Answer pairs with keywords for matching
    QA_DATABASE = [
    {
        'keywords': ['prime minister', 'pm', 'prime minister of india'],
        'question': 'Who is the Prime Minister of India?',
        'answer': "The Prime Minister of India is the head of the Union government and the chief executive authority of the country. This is a time-dependent position, so the current Prime Minister should be verified from official government sources."
    },
    {
        'keywords': ['president of india', 'president', 'rashtrapati'],
        'question': 'Who is the President of India?',
        'answer': "The President of India is the constitutional head of the country and the Supreme Commander of the Indian Armed Forces. Since this position can change, the current President should be verified from official sources."
    },
    {
        'keywords': ['chief minister', 'cm', 'chief minister of uttar pradesh', 'cm up'],
        'question': 'Who is the Chief Minister of Uttar Pradesh?',
        'answer': "The Chief Minister of Uttar Pradesh is the elected head of the state government. This is a time-sensitive position and should be verified from official Uttar Pradesh government portals."
    },
    {
        'keywords': ['governor', 'governor of up'],
        'question': 'Who is the Governor of Uttar Pradesh?',
        'answer': "The Governor of Uttar Pradesh is the constitutional head of the state, appointed by the President of India. The current Governor should be verified from official sources."
    },
    {
        'keywords': ['dm', 'district magistrate', 'collector'],
        'question': 'Who is the DM of Varanasi?',
        'answer': "The District Magistrate (DM) of Varanasi is an IAS officer appointed by the Uttar Pradesh government. The DM oversees administration, law and order, elections, and development work. As this role is time-dependent, the current DM should be verified from official district portals."
    },
    {
        'keywords': ['mp varanasi', 'member of parliament', 'lok sabha'],
        'question': 'Who is the Member of Parliament from Varanasi?',
        'answer': "Varanasi is represented by an elected Member of Parliament (MP) in the Lok Sabha. Since MPs can change through elections, the current MP should be verified from official Election Commission data."
    },
    {
        'keywords': ['history', 'old', 'ancient', 'origin', 'how old'],
        'question': 'What is the history of Varanasi?',
        'answer': "Varanasi is one of the oldest continuously inhabited cities in the world, with a recorded history of over 3,000 years. It has been a major center of spirituality, learning, trade, and culture since ancient times and is mentioned in texts like the Rigveda."
    },
    {
        'keywords': ['kashi', 'why called kashi', 'meaning kashi'],
        'question': 'Why is Varanasi called Kashi?',
        'answer': "The name 'Kashi' comes from the Sanskrit root 'Kash', meaning 'to shine'. It symbolizes Varanasi as a spiritual center of enlightenment and knowledge."
    },
    {
        'keywords': ['banaras', 'benaras', 'why banaras'],
        'question': 'Why is Varanasi also called Banaras?',
        'answer': "The name Banaras is believed to be derived from the rivers Varuna and Assi, which geographically define the city. The name became popular during medieval and colonial periods."
    },
    {
        'keywords': ['river', 'ganga', 'ganges'],
        'question': 'Which river flows through Varanasi?',
        'answer': "The river Ganga (Ganges) flows through Varanasi. It is considered the holiest river in Hinduism and is central to the city’s religious and cultural life."
    },
    {
        'keywords': ['religious importance', 'spiritual significance', 'why holy'],
        'question': 'Why is Varanasi considered a holy city?',
        'answer': "Varanasi is believed to be the city of Lord Shiva. It is said that attaining death in Varanasi grants moksha (liberation from the cycle of rebirth), making it one of Hinduism’s most sacred cities."
    },
    {
        'keywords': ['ghats', 'how many ghats', 'famous ghats'],
        'question': 'How many ghats are there in Varanasi?',
        'answer': "Varanasi has more than 80 ghats along the Ganga river, each with its own historical, religious, or cultural significance."
    },
    {
        'keywords': ['dashashwamedh ghat'],
        'question': 'Why is Dashashwamedh Ghat famous?',
        'answer': "Dashashwamedh Ghat is the most prominent ghat in Varanasi and is famous for the daily evening Ganga Aarti, which attracts thousands of visitors."
    },
    {
        'keywords': ['manikarnika ghat', 'cremation ghat'],
        'question': 'What is Manikarnika Ghat known for?',
        'answer': "Manikarnika Ghat is the main cremation ghat of Varanasi. It is believed that cremation here grants moksha to the departed soul. Photography is prohibited out of respect."
    },
    {
        'keywords': ['ganga aarti', 'evening aarti'],
        'question': 'What is Ganga Aarti?',
        'answer': "Ganga Aarti is a daily ritual performed at Dashashwamedh Ghat, involving synchronized prayers with lamps, bells, and chants offered to the river Ganga."
    },
    {
        'keywords': ['best time', 'when to visit', 'season'],
        'question': 'What is the best time to visit Varanasi?',
        'answer': "The best time to visit Varanasi is between October and March, when the weather is pleasant. Summers are extremely hot, and monsoons are humid."
    },
    {
        'keywords': ['weather', 'temperature'],
        'question': 'What is the climate of Varanasi?',
        'answer': "Varanasi has a subtropical climate with hot summers, a monsoon season from July to September, and cool winters."
    },
    {
        'keywords': ['safe', 'safety', 'tourist safety'],
        'question': 'Is Varanasi safe for tourists?',
        'answer': "Varanasi is generally safe for tourists. Visitors should remain cautious in crowded areas, avoid isolated places at night, and be aware of local scams."
    },
    {
        'keywords': ['languages', 'spoken language'],
        'question': 'What languages are spoken in Varanasi?',
        'answer': "Hindi is the primary language spoken in Varanasi. Bhojpuri is widely used among locals, and English is understood in tourist and educational areas."
    },
    {
        'keywords': ['food', 'famous food', 'local cuisine'],
        'question': 'What food is Varanasi famous for?',
        'answer': "Varanasi is famous for Kachori-Sabzi, Tamatar Chaat, Banarasi Lassi, Malaiyo (seasonal), Baati Chokha, and Banarasi Paan."
    },
    {
        'keywords': ['banarasi silk', 'saree'],
        'question': 'What is Banarasi silk famous for?',
        'answer': "Banarasi silk sarees are known worldwide for their fine weaving, gold and silver zari work, and Mughal-inspired designs."
    },
    {
        'keywords': ['bhu', 'banaras hindu university'],
        'question': 'What is BHU famous for?',
        'answer': "Banaras Hindu University (BHU) is one of Asia’s largest residential universities, known for academics, research, and its vast green campus."
    },
    {
        'keywords': ['iit bhu'],
        'question': 'What is IIT-BHU?',
        'answer': "IIT-BHU is a premier engineering institute in India and a part of Banaras Hindu University, offering undergraduate, postgraduate, and doctoral programs."
    },
    {
        'keywords': ['population'],
        'question': 'What is the population of Varanasi?',
        'answer': "Varanasi has an estimated population of around 1.2 million in the city and over 3 million in the metropolitan region."
    },
    {
        'keywords': ['airport'],
        'question': 'Which airport serves Varanasi?',
        'answer': "Lal Bahadur Shastri International Airport (Babatpur) serves Varanasi and is located approximately 25 km from the city center."
    },
    {
        'keywords': ['railway station', 'varanasi junction'],
        'question': 'Which are the main railway stations in Varanasi?',
        'answer': "The main railway stations are Varanasi Junction (Cantt), Manduadih, and Varanasi City."
    },
    {
        'keywords': ['nearby places', 'day trips'],
        'question': 'Which places can be visited near Varanasi?',
        'answer': "Popular nearby places include Sarnath, Ramnagar Fort, Chunar Fort, and Vindhyachal."
    },
    {
        'keywords': ['sarnath'],
        'question': 'Why is Sarnath important?',
        'answer': "Sarnath is where Lord Buddha delivered his first sermon after enlightenment. It is one of the most important Buddhist pilgrimage sites."
    },
    {
        'keywords': ['economy'],
        'question': 'What is the economy of Varanasi based on?',
        'answer': "Varanasi’s economy is driven by tourism, handloom silk weaving, education, trade, and small-scale industries."
    },
    {
        'keywords': ['culture'],
        'question': 'What is Varanasi famous for culturally?',
        'answer': "Varanasi is famous for classical music, dance, Sanskrit learning, festivals, ghats culture, and spiritual traditions."
    },
    {
        'keywords': ['festival', 'dev deepawali'],
        'question': 'Which festivals are famous in Varanasi?',
        'answer': "Major festivals include Dev Deepawali, Maha Shivratri, Holi, Diwali, Ganga Mahotsav, and Buddha Purnima."
    },
    {
        'keywords': ['time zone'],
        'question': 'Which time zone does Varanasi follow?',
        'answer': "Varanasi follows Indian Standard Time (IST), which is UTC +5:30."
    },
    {
        'keywords': ['prime minister', 'pm', 'prime minister of india'],
        'question': 'Who is the Prime Minister of India?',
        'answer': "The Prime Minister of India is the head of the Union government and the chief executive authority of the country. This is a time-dependent position, so the current Prime Minister should be verified from official government sources."
    },
    {
        'keywords': ['president of india', 'president', 'rashtrapati'],
        'question': 'Who is the President of India?',
        'answer': "The President of India is the constitutional head of the country and the Supreme Commander of the Indian Armed Forces. Since this position can change, the current President should be verified from official sources."
    },
    {
        'keywords': ['chief minister', 'cm', 'chief minister of uttar pradesh', 'cm up'],
        'question': 'Who is the Chief Minister of Uttar Pradesh?',
        'answer': "The Chief Minister of Uttar Pradesh is the elected head of the state government. This is a time-sensitive position and should be verified from official Uttar Pradesh government portals."
    },
    {
        'keywords': ['governor', 'governor of up'],
        'question': 'Who is the Governor of Uttar Pradesh?',
        'answer': "The Governor of Uttar Pradesh is the constitutional head of the state, appointed by the President of India. The current Governor should be verified from official sources."
    },
    {
        'keywords': ['dm', 'district magistrate', 'collector'],
        'question': 'Who is the DM of Varanasi?',
        'answer': "The District Magistrate (DM) of Varanasi is an IAS officer appointed by the Uttar Pradesh government. The DM oversees administration, law and order, elections, and development work. As this role is time-dependent, the current DM should be verified from official district portals."
    },
    {
        'keywords': ['mp varanasi', 'member of parliament', 'lok sabha'],
        'question': 'Who is the Member of Parliament from Varanasi?',
        'answer': "Varanasi is represented by an elected Member of Parliament (MP) in the Lok Sabha. Since MPs can change through elections, the current MP should be verified from official Election Commission data."
    },
    {
        'keywords': ['history', 'old', 'ancient', 'origin', 'how old'],
        'question': 'What is the history of Varanasi?',
        'answer': "Varanasi is one of the oldest continuously inhabited cities in the world, with a recorded history of over 3,000 years. It has been a major center of spirituality, learning, trade, and culture since ancient times and is mentioned in texts like the Rigveda."
    },
    {
        'keywords': ['kashi', 'why called kashi', 'meaning kashi'],
        'question': 'Why is Varanasi called Kashi?',
        'answer': "The name 'Kashi' comes from the Sanskrit root 'Kash', meaning 'to shine'. It symbolizes Varanasi as a spiritual center of enlightenment and knowledge."
    },
    {
        'keywords': ['banaras', 'benaras', 'why banaras'],
        'question': 'Why is Varanasi also called Banaras?',
        'answer': "The name Banaras is believed to be derived from the rivers Varuna and Assi, which geographically define the city. The name became popular during medieval and colonial periods."
    },
    {
        'keywords': ['river', 'ganga', 'ganges'],
        'question': 'Which river flows through Varanasi?',
        'answer': "The river Ganga (Ganges) flows through Varanasi. It is considered the holiest river in Hinduism and is central to the city’s religious and cultural life."
    },
    {
        'keywords': ['religious importance', 'spiritual significance', 'why holy'],
        'question': 'Why is Varanasi considered a holy city?',
        'answer': "Varanasi is believed to be the city of Lord Shiva. It is said that attaining death in Varanasi grants moksha (liberation from the cycle of rebirth), making it one of Hinduism’s most sacred cities."
    },
    {
        'keywords': ['ghats', 'how many ghats', 'famous ghats'],
        'question': 'How many ghats are there in Varanasi?',
        'answer': "Varanasi has more than 80 ghats along the Ganga river, each with its own historical, religious, or cultural significance."
    },
    {
        'keywords': ['dashashwamedh ghat'],
        'question': 'Why is Dashashwamedh Ghat famous?',
        'answer': "Dashashwamedh Ghat is the most prominent ghat in Varanasi and is famous for the daily evening Ganga Aarti, which attracts thousands of visitors."
    },
    {
        'keywords': ['manikarnika ghat', 'cremation ghat'],
        'question': 'What is Manikarnika Ghat known for?',
        'answer': "Manikarnika Ghat is the main cremation ghat of Varanasi. It is believed that cremation here grants moksha to the departed soul. Photography is prohibited out of respect."
    },
    {
        'keywords': ['ganga aarti', 'evening aarti'],
        'question': 'What is Ganga Aarti?',
        'answer': "Ganga Aarti is a daily ritual performed at Dashashwamedh Ghat, involving synchronized prayers with lamps, bells, and chants offered to the river Ganga."
    },
    {
        'keywords': ['best time', 'when to visit', 'season'],
        'question': 'What is the best time to visit Varanasi?',
        'answer': "The best time to visit Varanasi is between October and March, when the weather is pleasant. Summers are extremely hot, and monsoons are humid."
    },
    {
        'keywords': ['weather', 'temperature'],
        'question': 'What is the climate of Varanasi?',
        'answer': "Varanasi has a subtropical climate with hot summers, a monsoon season from July to September, and cool winters."
    },
    {
        'keywords': ['safe', 'safety', 'tourist safety'],
        'question': 'Is Varanasi safe for tourists?',
        'answer': "Varanasi is generally safe for tourists. Visitors should remain cautious in crowded areas, avoid isolated places at night, and be aware of local scams."
    },
    {
        'keywords': ['languages', 'spoken language'],
        'question': 'What languages are spoken in Varanasi?',
        'answer': "Hindi is the primary language spoken in Varanasi. Bhojpuri is widely used among locals, and English is understood in tourist and educational areas."
    },
    {
        'keywords': ['food', 'famous food', 'local cuisine'],
        'question': 'What food is Varanasi famous for?',
        'answer': "Varanasi is famous for Kachori-Sabzi, Tamatar Chaat, Banarasi Lassi, Malaiyo (seasonal), Baati Chokha, and Banarasi Paan."
    },
    {
        'keywords': ['banarasi silk', 'saree'],
        'question': 'What is Banarasi silk famous for?',
        'answer': "Banarasi silk sarees are known worldwide for their fine weaving, gold and silver zari work, and Mughal-inspired designs."
    },
    {
        'keywords': ['bhu', 'banaras hindu university'],
        'question': 'What is BHU famous for?',
        'answer': "Banaras Hindu University (BHU) is one of Asia’s largest residential universities, known for academics, research, and its vast green campus."
    },
    {
        'keywords': ['iit bhu'],
        'question': 'What is IIT-BHU?',
        'answer': "IIT-BHU is a premier engineering institute in India and a part of Banaras Hindu University, offering undergraduate, postgraduate, and doctoral programs."
    },
    {
        'keywords': ['population'],
        'question': 'What is the population of Varanasi?',
        'answer': "Varanasi has an estimated population of around 1.2 million in the city and over 3 million in the metropolitan region."
    },
    {
        'keywords': ['airport'],
        'question': 'Which airport serves Varanasi?',
        'answer': "Lal Bahadur Shastri International Airport (Babatpur) serves Varanasi and is located approximately 25 km from the city center."
    },
    {
        'keywords': ['railway station', 'varanasi junction'],
        'question': 'Which are the main railway stations in Varanasi?',
        'answer': "The main railway stations are Varanasi Junction (Cantt), Manduadih, and Varanasi City."
    },
    {
        'keywords': ['nearby places', 'day trips'],
        'question': 'Which places can be visited near Varanasi?',
        'answer': "Popular nearby places include Sarnath, Ramnagar Fort, Chunar Fort, and Vindhyachal."
    },
    {
        'keywords': ['sarnath'],
        'question': 'Why is Sarnath important?',
        'answer': "Sarnath is where Lord Buddha delivered his first sermon after enlightenment. It is one of the most important Buddhist pilgrimage sites."
    },
    {
        'keywords': ['economy'],
        'question': 'What is the economy of Varanasi based on?',
        'answer': "Varanasi’s economy is driven by tourism, handloom silk weaving, education, trade, and small-scale industries."
    },
    {
        'keywords': ['culture'],
        'question': 'What is Varanasi famous for culturally?',
        'answer': "Varanasi is famous for classical music, dance, Sanskrit learning, festivals, ghats culture, and spiritual traditions."
    },
    {
        'keywords': ['festival', 'dev deepawali'],
        'question': 'Which festivals are famous in Varanasi?',
        'answer': "Major festivals include Dev Deepawali, Maha Shivratri, Holi, Diwali, Ganga Mahotsav, and Buddha Purnima."
    },
    {
        'keywords': ['time zone'],
        'question': 'Which time zone does Varanasi follow?',
        'answer': "Varanasi follows Indian Standard Time (IST), which is UTC +5:30."
    }
    ]
   
    # Additional quick facts
    QUICK_FACTS = {
        'population': 'Varanasi has a population of approximately 1.2 million (city) and 3.6 million (metro area).',
        'pin_code': 'Varanasi pin codes range from 221001 to 221010 depending on the area.',
        'std_code': 'The STD code for Varanasi is 0542.',
        'airport': 'Lal Bahadur Shastri International Airport (Babatpur) is about 25 km from city center.',
        'railway': 'Main railway stations: Varanasi Junction (Cantt), Manduadih, and Varanasi City.',
        'area': 'Varanasi city covers approximately 82 sq km.',
        'elevation': 'Varanasi is at an elevation of about 80 meters above sea level.',
        'timezone': 'Varanasi follows Indian Standard Time (IST), UTC+5:30.'
    }

    def __init__(self):
        self.name = "GeneralKnowledge"

    def _normalize_text(self, text: str) -> str:
        """Normalize text for matching"""
        return re.sub(r'[^\w\s]', '', text.lower().strip())

    def _calculate_match_score(self, query: str, keywords: list) -> float:
        """Calculate how well query matches keywords"""
        query_lower = self._normalize_text(query)
        query_words = set(query_lower.split())

        matches = 0
        for keyword in keywords:
            keyword_lower = keyword.lower()
            # Exact phrase match
            if keyword_lower in query_lower:
                matches += 2
            # Word match
            elif any(keyword_lower in word or word in keyword_lower for word in query_words):
                matches += 1

        return matches / max(len(keywords), 1)

    def query(self, user_query: str) -> Optional[Tuple[str, float]]:
        """
        Check if user query matches any general knowledge Q&A.
        Returns (answer, confidence) or None if no match.
        """
        query_lower = self._normalize_text(user_query)

        # Check quick facts first
        for key, fact in self.QUICK_FACTS.items():
            if key in query_lower:
                return (fact, 0.85)

        # Find best matching Q&A
        best_match = None
        best_score = 0

        for qa in self.QA_DATABASE:
            score = self._calculate_match_score(user_query, qa['keywords'])
            if score > best_score and score >= 0.3:  # Minimum threshold
                best_score = score
                best_match = qa

        if best_match:
            confidence = min(0.95, 0.6 + best_score * 0.35)
            return (best_match['answer'], confidence)

        return None

    def get_all_topics(self) -> list:
        """Return list of topics this layer can answer"""
        return [qa['question'] for qa in self.QA_DATABASE]


# Test the layer
if __name__ == "__main__":
    gk = GeneralKnowledge()

    test_queries = [
        "What is the history of Varanasi?",
        "Why is it called Kashi?",
        "Which river flows here?",
        "Tell me about Ganga Aarti",
        "Is Varanasi safe?",
        "What food should I try?",
        "Best time to visit?"
    ]

    for q in test_queries:
        result = gk.query(q)
        if result:
            print(f"Q: {q}")
            print(f"A: {result[0][:100]}...")
            print(f"Confidence: {result[1]:.2f}")
            print("---")
