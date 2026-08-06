"""
ARS Nepal - Main Flask Application
Admin panel + Mobile app API server

Works for both:
  - Local development (serves admin panel at /)
  - Cloud deployment (Hugging Face Spaces, returns JSON at /)
"""

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
import os
from dotenv import load_dotenv

# Load environment variables
# Try project root .env first (local dev), fallback to current dir (cloud/HF Spaces)
env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
if os.path.isfile(env_path):
    load_dotenv(env_path)
else:
    load_dotenv()

# Validate environment variables (skip if SKIP_ENV_VALIDATION=1, e.g. on HF Spaces)
if os.environ.get("SKIP_ENV_VALIDATION") != "1":
    from config.env_validator import validate_environment

    validate_environment()

# Import configuration
from config import get_config
from config.database import init_db

# JWT Configuration
jwt = JWTManager()

# Register token blocklist handler
from middleware.auth_middleware import register_token_blocklist_handler
register_token_blocklist_handler(jwt)

# Import admin route blueprints
from routes.admin import (
    admin_auth_bp,
    admin_profile_bp,
    admin_dashboard_bp,
    admin_user_mgmt_bp,
    admin_video_mgmt_bp,
    admin_report_bp,
    admin_appeals_bp,
    admin_settings_bp,
    admin_app_version_bp,
    admin_notification_bp,
    admin_notif_templates_bp,
    admin_analytics_bp,
    admin_mgmt_bp,
    sound_bp,
    withdrawal_bp,
    coin_bp,
    gift_bp,
    ads_bp,
    livestream_bp,
    hashtag_bp,
    logs_bp,
    security_bp,
)

# Import user/mobile route registrars
from routes.user import register_upload_routes, register_user_routes

# AI routes
from routes.user.ai import ai_bp

# Recommendation engine routes
from recommendation.routes import recommend_bp

# ===================== APP SETUP =====================

ADMIN_DIR = os.path.join(os.path.dirname(__file__), "..", "admin")
HAS_ADMIN_PANEL = os.path.isdir(ADMIN_DIR)

if HAS_ADMIN_PANEL:
    app = Flask(
        __name__,
        static_folder=os.path.join(ADMIN_DIR, "static"),
        static_url_path="/static",
    )
else:
    app = Flask(__name__)

config = get_config()
app.config.from_object(config)

# CORS
CORS(
    app,
    resources={
        r"/api/*": {
            "origins": app.config.get("CORS_ORIGINS", ["*"]),
            "methods": app.config.get(
                "CORS_METHODS", ["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"]
            ),
            "allow_headers": app.config.get(
                "CORS_ALLOW_HEADERS",
                ["Content-Type", "Authorization", "X-Requested-With"],
            ),
            "expose_headers": ["Content-Length", "Content-Type"],
            "supports_credentials": app.config.get("CORS_SUPPORTS_CREDENTIALS", True),
        }
    },
)

jwt.init_app(app)

# Apply security middleware
from middleware.security_middleware import setup_security_middleware
setup_security_middleware(app)

# Apply auth middleware (rate limiting, token blacklist check, banned user check)
from middleware.auth_middleware import setup_auth_middleware
setup_auth_middleware(app)

# ===================== REGISTER ADMIN ROUTES =====================

app.register_blueprint(admin_auth_bp, url_prefix="/api/admin/auth")
app.register_blueprint(admin_profile_bp, url_prefix="/api/admin")
app.register_blueprint(admin_dashboard_bp, url_prefix="/api/admin/dashboard")
app.register_blueprint(admin_user_mgmt_bp, url_prefix="/api/admin/users")
app.register_blueprint(admin_video_mgmt_bp, url_prefix="/api/admin/videos")
app.register_blueprint(admin_report_bp, url_prefix="/api/admin/reports")
app.register_blueprint(admin_appeals_bp, url_prefix="/api/admin/appeals")
app.register_blueprint(admin_settings_bp, url_prefix="/api/admin/settings")
app.register_blueprint(admin_app_version_bp, url_prefix="/api/admin/app-version")
app.register_blueprint(admin_notification_bp, url_prefix="/api/admin/notifications")
app.register_blueprint(admin_notif_templates_bp, url_prefix="/api/admin/notification-templates")
app.register_blueprint(admin_analytics_bp, url_prefix="/api/admin/analytics")
app.register_blueprint(admin_mgmt_bp, url_prefix="/api/admin/admins")
app.register_blueprint(sound_bp, url_prefix="/api/admin/sounds")
app.register_blueprint(withdrawal_bp, url_prefix="/api/admin/withdrawals")
app.register_blueprint(coin_bp, url_prefix="/api/admin")
app.register_blueprint(gift_bp, url_prefix="/api/admin")
app.register_blueprint(ads_bp, url_prefix="/api/admin/ads")
app.register_blueprint(livestream_bp, url_prefix="/api/admin/livestreams")
app.register_blueprint(hashtag_bp, url_prefix="/api/admin/hashtags")
app.register_blueprint(logs_bp, url_prefix="/api/admin/logs")
app.register_blueprint(security_bp, url_prefix="/api/admin/security")

# ===================== REGISTER USER/MOBILE ROUTES =====================

register_upload_routes(app)
register_user_routes(app)
app.register_blueprint(ai_bp, url_prefix="/api/ai")
app.register_blueprint(recommend_bp)


def run_startup_migrations():
    """Create optional feature tables (messaging, device tokens) if the
    `exec_sql` RPC exists on the Supabase project. Never fatal — logs a
    pointer to the SQL Editor so the operator can apply them manually."""
    try:
        from config.database import supabase_service, SUPABASE_CONNECTED
        from migrations.create_messaging_tables import get_migration_sql

        if not SUPABASE_CONNECTED:
            return
        sql = get_migration_sql()
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        app.logger.info("Startup migration: messaging tables ensured.")
    except Exception as e:
        app.logger.warning(
            "Startup migration for messaging/device tables skipped: %s. "
            "Run the SQL in migrations/create_messaging_tables.py in the "
            "Supabase SQL Editor to enable DMs.",
            e,
        )


run_startup_migrations()

# Initialise recommendation engine storage (non-blocking)
try:
    from recommendation.storage import init_redis
    import os
    redis_host = os.environ.get("RECOMMEND_REDIS_HOST", "localhost")
    redis_port = int(os.environ.get("RECOMMEND_REDIS_PORT", "6379"))
    redis_password = os.environ.get("RECOMMEND_REDIS_PASSWORD")
    if redis_host:
        init_redis(host=redis_host, port=redis_port, password=redis_password)
except Exception:
    pass

# ===================== FRONTEND (ADMIN PANEL) =====================


@app.route("/")
def index():
    if HAS_ADMIN_PANEL:
        return send_from_directory(ADMIN_DIR, "index.html")
    return jsonify({
        "service": "Aaba Ramilo Suru API",
        "status": "running",
        "version": "1.0.0",
    })


if HAS_ADMIN_PANEL:

    @app.route("/<path:filename>")
    def serve_static(filename):
        if filename.startswith("static/"):
            return send_from_directory(app.static_folder, filename[7:])

        file_path = os.path.join(ADMIN_DIR, filename)
        if os.path.isfile(file_path):
            return send_from_directory(ADMIN_DIR, filename)

        # Serve from pages/ structure (e.g., dashboard.html → pages/dashboard/dashboard.html)
        page_name = filename.replace(".html", "")
        pages_path = os.path.join(ADMIN_DIR, "pages", page_name, f"{page_name}.html")
        if os.path.isfile(pages_path):
            return send_from_directory(
                os.path.join(ADMIN_DIR, "pages", page_name), f"{page_name}.html"
            )

        return send_from_directory(ADMIN_DIR, "index.html")


# ===================== HEALTH =====================


@app.route("/api/health")
def health():
    """Health + config diagnostics. Reports which critical secrets are missing
    (names only, never values) so a degraded Space can be fixed from a browser."""
    from config.database import SUPABASE_CONNECTED

    required_vars = [
        "SUPABASE_URL",
        "SUPABASE_KEY",
        "SUPABASE_SERVICE_KEY",
        "R2_ACCOUNT_ID",
        "R2_ACCESS_KEY",
        "R2_SECRET_KEY",
        "R2_ENDPOINT",
        "R2_PUBLIC_URL",
    ]
    missing = [v for v in required_vars if not os.environ.get(v)]
    db_connected = SUPABASE_CONNECTED
    r2_configured = bool(os.environ.get("R2_PUBLIC_URL"))
    return jsonify(
        {
            "status": "healthy",
            "service": "ARS Nepal API",
            "database": "connected" if db_connected else "unavailable",
            "r2_configured": r2_configured,
            "degraded": (not db_connected) or (not r2_configured),
            "missing_env_vars": missing,
        }
    )


# ===================== INITIALIZE =====================

with app.app_context():
    init_db(app)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=True)
