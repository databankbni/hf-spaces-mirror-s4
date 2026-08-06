"""User/mobile app route blueprints"""

from .uploads import register_upload_routes
from .app_routes import register_user_routes

__all__ = [
    "register_upload_routes",
    "register_user_routes",
]
