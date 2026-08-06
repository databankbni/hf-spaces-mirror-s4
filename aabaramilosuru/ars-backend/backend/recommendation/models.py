"""
Data models for the recommendation engine.

Defines the core data structures used throughout the pipeline:
Interaction, VideoMetadata, UserProfile, UserSignals, FeedCandidate.
"""

from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime
import uuid


@dataclass
class Interaction:
    """A single user-video interaction signal."""

    user_id: str
    video_id: str
    timestamp: datetime = field(default_factory=datetime.utcnow)

    # Watch signals (seconds)
    watch_duration: float = 0.0
    video_duration: float = 0.0
    scroll_past_speed: float = 0.0  # negative = scrolled past fast

    # Explicit signals
    liked: bool = False
    shared: bool = False
    saved: bool = False
    followed_creator: bool = False
    commented: bool = False
    reported: bool = False

    # Derived
    is_positive: bool = False
    completion_rate: float = 0.0

    def __post_init__(self):
        if self.video_duration > 0:
            self.completion_rate = min(self.watch_duration / self.video_duration, 1.0)
        self.is_positive = (
            self.completion_rate >= 0.5
            or self.liked
            or self.shared
            or self.saved
        )

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "video_id": self.video_id,
            "timestamp": self.timestamp.isoformat(),
            "watch_duration": self.watch_duration,
            "video_duration": self.video_duration,
            "completion_rate": self.completion_rate,
            "scroll_past_speed": self.scroll_past_speed,
            "liked": self.liked,
            "shared": self.shared,
            "saved": self.saved,
            "followed_creator": self.followed_creator,
            "commented": self.commented,
            "reported": self.reported,
            "is_positive": self.is_positive,
        }


@dataclass
class VideoMetadata:
    """Metadata and engagement stats for a video."""

    video_id: str
    user_id: str
    created_at: datetime = field(default_factory=datetime.utcnow)

    # Content
    title: str = ""
    description: str = ""
    hashtags: list[str] = field(default_factory=list)
    language: str = "en"
    category: str = "general"
    duration: float = 0.0  # seconds
    sound_id: Optional[str] = None

    # Engagement stats (updated periodically from DB)
    views_count: int = 0
    likes_count: int = 0
    shares_count: int = 0
    comments_count: int = 0
    saves_count: int = 0
    total_watch_time: float = 0.0  # seconds
    avg_watch_percentage: float = 0.0

    # Status
    is_flagged: bool = False
    is_deleted: bool = False
    status: str = "approved"

    @property
    def engagement_rate(self) -> float:
        """(likes + shares + comments + saves) / max(views, 1)"""
        total_engagements = (
            self.likes_count
            + self.shares_count
            + self.comments_count
            + self.saves_count
        )
        return total_engagements / max(self.views_count, 1)

    @property
    def completion_rate(self) -> float:
        """Average watch percentage as a 0-1 score."""
        return self.avg_watch_percentage / 100.0

    @property
    def rewatch_rate(self) -> float:
        """Proxy: if avg_watch_percentage > 100%, users are rewatching.
        Rough estimate: completion_rate > 1 means rewatch.
        """
        return max(0.0, self.completion_rate - 1.0)

    def to_dict(self) -> dict:
        return {
            "video_id": self.video_id,
            "user_id": self.user_id,
            "title": self.title,
            "description": self.description,
            "hashtags": self.hashtags,
            "language": self.language,
            "category": self.category,
            "duration": self.duration,
            "engagement_rate": self.engagement_rate,
            "completion_rate": self.completion_rate,
            "views_count": self.views_count,
            "likes_count": self.likes_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


@dataclass
class UserProfile:
    """User profile snapshot for the recommendation engine."""

    user_id: str
    username: str = ""
    language: str = "en"
    country: str = ""
    interests: list[str] = field(default_factory=list)
    is_banned: bool = False
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class UserSignals:
    """Aggregated user signals for interest vector updates."""

    # Short-term (recent session) — rolling window
    recent_likes: list[str] = field(default_factory=list)  # video IDs
    recent_shares: list[str] = field(default_factory=list)
    recent_comments: list[str] = field(default_factory=list)
    recent_watch_seconds: dict[str, float] = field(default_factory=dict)

    # Long-term
    total_videos_watched: int = 0
    total_likes_given: int = 0
    total_follows: int = 0

    # Negative signals (what to suppress)
    skip_video_ids: list[str] = field(default_factory=list)
    reported_creator_ids: list[str] = field(default_factory=list)


@dataclass
class FeedCandidate:
    """A single candidate in the feed ranking pipeline."""

    video_id: str
    score: float = 0.0

    # Scoring breakdown (for debugging/transparency)
    engagement_score: float = 0.0
    similarity_score: float = 0.0
    recency_score: float = 0.0
    diversity_bonus: float = 0.0
    exploration_bonus: float = 0.0

    # Metadata carried through pipeline
    creator_id: str = ""
    category: str = "general"
    interaction_count: int = 0

    def to_dict(self) -> dict:
        return {
            "video_id": self.video_id,
            "score": round(self.score, 4),
            "breakdown": {
                "engagement": round(self.engagement_score, 4),
                "similarity": round(self.similarity_score, 4),
                "recency": round(self.recency_score, 4),
                "diversity": round(self.diversity_bonus, 4),
                "exploration": round(self.exploration_bonus, 4),
            },
        }
