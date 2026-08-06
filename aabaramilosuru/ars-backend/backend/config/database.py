"""
ARS Nepal Admin Panel - Supabase Database Configuration
"""

import logging
import os
from dotenv import load_dotenv
from supabase import create_client, Client
from datetime import datetime

# Import directly from root config.py (avoid circular import via config/__init__.py)
import sys
import os
import importlib.util
_config_path = os.path.join(os.path.dirname(__file__), '..', 'config.py')
_spec = importlib.util.spec_from_file_location('_root_config_direct', os.path.abspath(_config_path))
_root_config = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_root_config)
get_required_env = _root_config.get_required_env

logger = logging.getLogger(__name__)

# Load .env from project root
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', '.env'))

# SQLAlchemy Base (for models that still use SQLAlchemy)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


# Dummy db_session for models that expect it
class DummySession:
    pass


db_session = DummySession()


# Supabase Configuration - from environment variables.
# Default to "" so a missing/empty HF secret degrades to dummy clients below
# instead of crashing the app at import in production.
SUPABASE_URL = get_required_env("SUPABASE_URL", "")
SUPABASE_KEY = get_required_env("SUPABASE_KEY", "")
SUPABASE_SERVICE_KEY = get_required_env("SUPABASE_SERVICE_KEY", "")


class DummySupabaseResponse:
    """Mock response with .data attribute for dummy Supabase queries."""
    def __init__(self, data=None, count=None):
        self.data = data or []
        self.count = count


class DummySupabaseQuery:
    """Mock query builder that returns empty results for any operation."""
    def __init__(self, table_name=""):
        self._table = table_name
    def select(self, *args, **kwargs):
        return self
    def eq(self, *args, **kwargs):
        return self
    def neq(self, *args, **kwargs):
        return self
    def in_(self, *args, **kwargs):
        return self
    def not_(self, *args, **kwargs):
        return self
    def gt(self, *args, **kwargs):
        return self
    def lt(self, *args, **kwargs):
        return self
    def gte(self, *args, **kwargs):
        return self
    def lte(self, *args, **kwargs):
        return self
    def like(self, *args, **kwargs):
        return self
    def ilike(self, *args, **kwargs):
        return self
    def order(self, *args, **kwargs):
        return self
    def range(self, *args, **kwargs):
        return self
    def limit(self, *args, **kwargs):
        return self
    def offset(self, *args, **kwargs):
        return self
    def text_search(self, *args, **kwargs):
        return self
    def or_(self, *args, **kwargs):
        return self
    def update(self, *args, **kwargs):
        return self
    def insert(self, *args, **kwargs):
        return self
    def delete(self, *args, **kwargs):
        return self
    def upsert(self, *args, **kwargs):
        return self
    def execute(self):
        return DummySupabaseResponse()
    def then(self, *args, **kwargs):
        return self


class DummySupabase:
    """Dummy Supabase client that returns empty data for all queries.
    Allows the backend to run in development without Supabase credentials.
    """
    def table(self, table_name):
        return DummySupabaseQuery(table_name)
    def rpc(self, *args, **kwargs):
        return DummySupabaseQuery()
    def from_(self, table_name):
        return DummySupabaseQuery(table_name)
    def storage(self, *args, **kwargs):
        return self
    def auth(self, *args, **kwargs):
        return self

# Initialize Supabase clients - use service key for admin operations.
# A failure here (bad/empty URL or key, trailing whitespace in an HF secret,
# transient network error) must NOT take the whole API down. We boot with
# dummy clients and surface the problem via SUPABASE_CONNECTED + /api/health.
SUPABASE_CONNECTED = False

try:
    supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
    supabase_service: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
    SUPABASE_CONNECTED = True
    logger.info(f"Supabase connected successfully to {SUPABASE_URL}")
except Exception as e:
    supabase = DummySupabase()
    supabase_service = DummySupabase()
    flask_env = os.environ.get("FLASK_ENV", "development")
    if flask_env == "production":
        logger.critical(
            "PRODUCTION BOOT: Supabase client creation failed (%s). Running in "
            "degraded mode. Fix the HF Space secrets SUPABASE_URL / SUPABASE_KEY "
            "/ SUPABASE_SERVICE_KEY (check for trailing whitespace/newlines), then "
            "restart the Space.",
            e,
        )
    else:
        logger.warning(f"Using dummy Supabase clients for {flask_env}: {e}")


def init_db(app=None):
    """Initialize database tables in Supabase"""
    if not SUPABASE_CONNECTED:
        logger.warning("Supabase not connected - using dummy database")
        return None
    logger.info("Supabase connected successfully")
    return supabase


class User:
    """User model for Supabase"""

    def __init__(
        self,
        id=None,
        email=None,
        username=None,
        display_name=None,
        role="user",
        is_verified=False,
        is_banned=False,
        ban_reason=None,
        followers_count=0,
        videos_count=0,
        country=None,
        avatar_url=None,
        bio=None,
        created_at=None,
        last_login=None,
        login_count=0,
    ):
        self.id = id
        self.email = email
        self.username = username
        self.display_name = display_name
        self.role = role
        self.is_verified = is_verified
        self.is_banned = is_banned
        self.ban_reason = ban_reason
        self.followers_count = followers_count
        self.videos_count = videos_count
        self.country = country
        self.avatar_url = avatar_url
        self.bio = bio
        self.created_at = created_at
        self.last_login = last_login
        self.login_count = login_count

    @staticmethod
    def from_dict(data):
        """Create User from dictionary"""
        return User(
            id=data.get("id"),
            email=data.get("email"),
            username=data.get("username"),
            display_name=data.get("display_name"),
            role=data.get("role", "user"),
            is_verified=data.get("is_verified", False),
            is_banned=data.get("is_banned", False),
            ban_reason=data.get("ban_reason"),
            followers_count=data.get("followers_count", 0),
            videos_count=data.get("videos_count", 0),
            country=data.get("country"),
            avatar_url=data.get("avatar_url"),
            bio=data.get("bio"),
            created_at=data.get("created_at"),
            last_login=data.get("last_login"),
            login_count=data.get("login_count", 0),
        )

    def to_dict(self):
        """Convert User to dictionary"""
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "display_name": self.display_name,
            "role": self.role,
            "is_verified": self.is_verified,
            "is_banned": self.is_banned,
            "ban_reason": self.ban_reason,
            "followers_count": self.followers_count,
            "videos_count": self.videos_count,
            "country": self.country,
            "avatar_url": self.avatar_url,
            "bio": self.bio,
            "created_at": self.created_at,
            "last_login": self.last_login,
            "login_count": self.login_count,
        }


class Video:
    """Video model for Supabase"""

    def __init__(
        self,
        id=None,
        user_id=None,
        video_url=None,
        thumbnail_url=None,
        duration=None,
        title=None,
        description=None,
        status="pending",
        views_count=0,
        likes_count=0,
        comments_count=0,
        shares_count=0,
        created_at=None,
        updated_at=None,
    ):
        self.id = id
        self.user_id = user_id
        self.video_url = video_url
        self.thumbnail_url = thumbnail_url
        self.duration = duration
        self.title = title
        self.description = description
        self.status = status
        self.views_count = views_count
        self.likes_count = likes_count
        self.comments_count = comments_count
        self.shares_count = shares_count
        self.created_at = created_at
        self.updated_at = updated_at

    @staticmethod
    def from_dict(data):
        """Create Video from dictionary"""
        return Video(
            id=data.get("id"),
            user_id=data.get("user_id"),
            video_url=data.get("video_url"),
            thumbnail_url=data.get("thumbnail_url"),
            duration=data.get("duration"),
            title=data.get("title"),
            description=data.get("description"),
            status=data.get("status", "pending"),
            views_count=data.get("views_count", 0),
            likes_count=data.get("likes_count", 0),
            comments_count=data.get("comments_count", 0),
            shares_count=data.get("shares_count", 0),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )

    def to_dict(self):
        """Convert Video to dictionary"""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "video_url": self.video_url,
            "thumbnail_url": self.thumbnail_url,
            "duration": self.duration,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "views_count": self.views_count,
            "likes_count": self.likes_count,
            "comments_count": self.comments_count,
            "shares_count": self.shares_count,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# Helper functions for database operations
def get_user_by_id(user_id):
    """Get user by ID from Supabase"""
    if supabase is None:
        return None
    try:
        response = supabase.table("users").select("*").eq("id", user_id).execute()
        if response.data and len(response.data) > 0:
            return User.from_dict(response.data[0])
        return None
    except Exception as e:
        logger.warning(f"Error getting user by ID: {e}")
        return None


def get_user_by_email(email):
    """Get user by email from Supabase"""
    if supabase is None:
        return None
    try:
        response = supabase.table("users").select("*").eq("email", email).execute()
        if response.data and len(response.data) > 0:
            return User.from_dict(response.data[0])
        return None
    except Exception as e:
        logger.warning(f"Error getting user by email: {e}")
        return None


def create_user(user_data):
    """Create new user in Supabase"""
    if supabase is None:
        return None
    try:
        response = supabase.table("users").insert(user_data).execute()
        if response.data and len(response.data) > 0:
            return User.from_dict(response.data[0])
        return None
    except Exception as e:
        logger.warning(f"Error creating user: {e}")
        return None


def update_user(user_id, updates):
    """Update user in Supabase"""
    if supabase is None:
        return None
    try:
        response = supabase.table("users").update(updates).eq("id", user_id).execute()
        if response.data and len(response.data) > 0:
            return User.from_dict(response.data[0])
        return None
    except Exception as e:
        logger.warning(f"Error updating user: {e}")
        return None
