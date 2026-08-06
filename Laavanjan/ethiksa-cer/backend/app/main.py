"""ethiksa-cer FastAPI application entry point."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.api.v1 import admin, auth, controls, projects, reports, scans
from app.core.config import settings
from app.core.limiter import limiter

# ---------------------------------------------------------------------------
# Rate limiter (shared instance â€” imported by routers via app.core.limiter)
# ---------------------------------------------------------------------------

# Instantiate the FastAPI application with metadata
app = FastAPI(
    title="ethiksa-cer API",
    description="AIGAP Â· Code Ethics Reviewer â€” automated AI ethics pipeline",
    version="0.1.0",
)

app.state.limiter = limiter


async def _rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": f"Rate limit exceeded: {exc.detail}"},
    )


app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]

# Allow the Next.js frontend and any configured origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# API key authentication middleware
# ---------------------------------------------------------------------------

_UNAUTHENTICATED_PATHS = {"/healthz", "/docs", "/openapi.json", "/redoc"}


class ApiKeyMiddleware(BaseHTTPMiddleware):
    """Require X-API-Key header when settings.api_key is configured.

    Paths listed in _UNAUTHENTICATED_PATHS are always allowed so that health
    checks and Swagger UI continue to work without a key.
    """

    async def dispatch(self, request: Request, call_next: object) -> Response:
        if (
            settings.api_key is not None
            and request.url.path not in _UNAUTHENTICATED_PATHS
            and not request.url.path.startswith("/api/v1/auth/")
        ):
            key = request.headers.get("X-API-Key")
            if key != settings.api_key:
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid or missing API key"},
                )
        return await call_next(request)  # type: ignore[operator]


app.add_middleware(ApiKeyMiddleware)
app.add_middleware(SlowAPIMiddleware)

# Mount versioned routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(projects.router, prefix="/api/v1/projects", tags=["projects"])
app.include_router(scans.router, prefix="/api/v1/scans", tags=["scans"])
app.include_router(reports.router, prefix="/api/v1/reports", tags=["reports"])
app.include_router(controls.router, prefix="/api/v1/controls", tags=["controls"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["admin"])


# ---------------------------------------------------------------------------
# Startup: ensure DB schema additions and seed default feature flags
# ---------------------------------------------------------------------------

_DEFAULT_FEATURE_FLAGS = [
    (
        "human_reviewer",
        "Human Reviewer",
        "Allow reviewers to confirm or override AI findings.",
        False,
        True,
    ),
    (
        "code_lines",
        "Code Line Evidence",
        "Show source file and line number in evidence spans.",
        True,
        True,
    ),
    (
        "version_history",
        "Version History",
        "View control outcome history across multiple scans.",
        False,
        True,
    ),
]


@app.on_event("startup")
def _startup_db() -> None:
    from sqlalchemy import text

    import app.models  # noqa: F401 â€” registers all mappers
    from app.core.database import Base, SessionLocal, engine
    from app.models.feature_flag import FeatureFlag

    # Create the feature_flags table if it does not exist yet.
    Base.metadata.create_all(bind=engine, tables=[FeatureFlag.__table__])

    # Add the plan column to the projects table for existing deployments.
    # `ADD COLUMN IF NOT EXISTS` is idempotent and safe to run every startup.
    with engine.connect() as conn:
        conn.execute(
            text(
                "ALTER TABLE projects ADD COLUMN IF NOT EXISTS plan VARCHAR(20) NOT NULL DEFAULT 'free'"
            )
        )
        conn.commit()

    # Seed default feature flags â€” insert only if a row does not already exist.
    db = SessionLocal()
    try:
        for name, label, description, free, pro in _DEFAULT_FEATURE_FLAGS:
            if db.get(FeatureFlag, name) is None:
                db.add(
                    FeatureFlag(
                        name=name,
                        label=label,
                        description=description,
                        enabled_for_free=free,
                        enabled_for_pro=pro,
                    )
                )
        db.commit()

        # Bootstrap the first administrator from deployment secrets.
        if settings.bootstrap_admin_email and settings.bootstrap_admin_password:
            from app.core.auth import hash_password, normalize_email
            from app.models.user import User

            email = normalize_email(settings.bootstrap_admin_email)
            if db.query(User).filter(User.email == email).first() is None:
                try:
                    db.add(
                        User(
                            name=settings.bootstrap_admin_name.strip() or "Administrator",
                            email=email,
                            password_hash=hash_password(settings.bootstrap_admin_password),
                            role="admin",
                        )
                    )
                    db.commit()
                    print(f"✓ Bootstrap admin created: {email}")
                except ValueError as e:
                    print(f"⚠ Bootstrap admin skipped: {e}")
    finally:
        db.close()


@app.get("/", tags=["health"], include_in_schema=False)
def root() -> dict:
    return {
        "message": "Good morning",
        "service": "AIGAP · Code Ethics Reviewer (CER)",
        "status": "running",
        "docs": "/docs",
        "health": "/healthz",
        "frontend": "https://ethiksa.vercel.app",
    }


@app.get("/healthz", tags=["health"])
def healthcheck() -> dict:
    """Liveness probe used by Docker / k8s."""
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Static frontend â€” served only when the Next.js export exists in the image.
# In local development this directory is absent and the dev server runs on
# its own port, so the block is intentionally skipped.
# ---------------------------------------------------------------------------

_FRONTEND_OUT = Path(__file__).parent.parent / "frontend_out"

if _FRONTEND_OUT.exists():
    # Serve Next.js static asset bundles from /_next/
    _next_dir = _FRONTEND_OUT / "_next"
    if _next_dir.exists():
        app.mount("/_next", StaticFiles(directory=str(_next_dir)), name="next-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str) -> FileResponse:
        """Serve the Next.js static export with SPA fallback.

        Resolution order:
        1. Exact file match (e.g. favicon.ico, robots.txt)
        2. Page with trailing-slash index.html (e.g. /intake/ â†’ intake/index.html)
        3. Root index.html â€” lets the Next.js client-side router take over for
           dynamic routes such as /scan/<id> and /report/<id>.
        """
        candidates = [
            _FRONTEND_OUT / full_path,
            _FRONTEND_OUT / full_path / "index.html",
            _FRONTEND_OUT / (full_path.rstrip("/") + ".html"),
        ]
        for candidate in candidates:
            if candidate.is_file():
                return FileResponse(str(candidate))
        # SPA fallback â€” serve root shell and let the client router handle it
        return FileResponse(str(_FRONTEND_OUT / "index.html"))
