"""Admin panel route blueprints"""

from .auth import admin_auth_bp, admin_profile_bp
from .dashboard import admin_dashboard_bp
from .users import admin_user_mgmt_bp
from .videos import admin_video_mgmt_bp
from .reports import admin_report_bp, admin_appeals_bp
from .settings import admin_settings_bp, admin_app_version_bp
from .notifications import admin_notification_bp, admin_notif_templates_bp
from .analytics import admin_analytics_bp
from .management import admin_mgmt_bp
from .sounds import sound_bp
from .withdrawals import withdrawal_bp
from .coins import coin_bp
from .gifts import gift_bp
from .ads import ads_bp
from .livestreams import livestream_bp
from .hashtags import hashtag_bp
from .logs import logs_bp
from .security import security_bp

__all__ = [
    "admin_auth_bp",
    "admin_profile_bp",
    "admin_dashboard_bp",
    "admin_user_mgmt_bp",
    "admin_video_mgmt_bp",
    "admin_report_bp",
    "admin_appeals_bp",
    "admin_settings_bp",
    "admin_app_version_bp",
    "admin_notification_bp",
    "admin_notif_templates_bp",
    "admin_analytics_bp",
    "admin_mgmt_bp",
    "sound_bp",
    "withdrawal_bp",
    "coin_bp",
    "gift_bp",
    "ads_bp",
    "livestream_bp",
    "hashtag_bp",
    "logs_bp",
    "security_bp",
]
