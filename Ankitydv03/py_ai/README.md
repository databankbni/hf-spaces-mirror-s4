---
title: Platopy ML Service
emoji: 🏛️
colorFrom: yellow
colorTo: red
sdk: docker
pinned: false
---

# Platopy ML Service v3.0

AI-powered hyperlocal assistant for Varanasi with 7 specialized knowledge layers.

## 🎯 Features

### 3-Tier Knowledge Architecture
1. **Gems Database** - User-generated content with vector search
2. **Hyperlocal Knowledge Layers** - 7 specialized layers with 95-65 priority
3. **General Knowledge Base** - Broad Varanasi information

### 📚 Knowledge Layers (Priority Order)

- **Food (95)**: 46 areas with dishes, prices, and locations
- **Chai (90)**: Area-wise chai stall recommendations
- **Transport (85)**: 18 routes with auto/bus fares
- **Areas (80)**: City graph with distances between landmarks
- **General (75)**: 16 Varanasi FAQs
- **Temples (70)**: 8 major temples with 2026 timings, fees, aarti schedules
- **Shopping (65)**: 6 markets + 5 trusted Banarasi saree shops

## 🚀 API Endpoints

### Chat
```bash
POST /chat
{
  "message": "Best food in Lanka?",
  "user_id": "user123"
}
```

### Search Places
```bash
POST /search
{
  "query": "temples near BHU",
  "user_id": "user123",
  "top_k": 5
}
```

### Index Places
```bash
POST /index
{
  "places": [{
    "name": "Kashi Vishwanath Temple",
    "description": "Most sacred Shiva temple...",
    "category": "temple"
  }]
}
```

## 📊 Coverage

- 46 hyperlocal food areas
- 18 transport routes with real fares
- 16 general Varanasi FAQs
- 8 temples with 2026 data
- 6 markets + 5 trusted shops
- City navigation graph
- Area-wise chai recommendations

## 🏗️ Tech Stack

- **Framework**: Flask + CORS
- **ML Model**: Sentence Transformers (all-MiniLM-L6-v2)
- **Vector Search**: Cosine similarity (384 dimensions)
- **Confidence Scoring**: 0.60-0.95 range
- **Intent Classification**: 15+ intent types

---

Built with ❤️ for Varanasi explorers
