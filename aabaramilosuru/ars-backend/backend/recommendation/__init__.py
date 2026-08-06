"""
ARS Nepal - TikTok-Style Recommendation Engine

A production-ready content recommendation system with:

- Collaborative filtering (user-user and item-item similarity)
- Content-based filtering using metadata embeddings
- Weighted scoring (engagement, completion, recency, diversity)
- Two-tower neural ranking model (PyTorch)
- Dynamic user interest vectors with real-time updates
- Cold-start handling via trending + demographic priors
- Diversity injection with exploration vs exploitation (epsilon-greedy)

Architecture:
  User signals → UserModel.update() → interest vector updated
  New video  → EmbeddingService.generate() → content embedding stored
  GET /feed  → FeedGenerator.generate(user_id) → ranked + filtered content IDs
"""

from .routes import recommend_bp

__all__ = ["recommend_bp"]
