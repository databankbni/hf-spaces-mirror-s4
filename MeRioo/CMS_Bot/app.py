"""
Xentra PDF Generator — FastAPI Application
==========================================
Standalone microservice that renders transcript and agreement PDFs.
Receives a task_id, fetches data from the backend, generates PDFs,
and callbacks the bot with the results.
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from config import SERVICE_VERSION

# ── Logging ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s:%(name)s:%(message)s",
    handlers=[
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("pdf_service")

# ── Startup timestamp ───────────────────────────────────────────────────
_start_time: float = 0.0


# ── Lifespan ────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    global _start_time
    _start_time = time.time()
    logger.info("Xentra PDF Generator v%s starting up", SERVICE_VERSION)

    # Pre-warm the logo/watermark cache
    try:
        from utils.cache import warm_cache
        await warm_cache()
        logger.info("Logo/watermark cache warmed successfully")
    except Exception:
        logger.warning("Failed to warm logo/watermark cache (will retry on first request)")

    yield

    logger.info("Xentra PDF Generator shutting down")


# ── App ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Xentra PDF Generator",
    description="Microservice for rendering Xentra transcript and agreement PDFs.",
    version=SERVICE_VERSION,
    lifespan=lifespan,
)


# ── Health Check ────────────────────────────────────────────────────────
@app.api_route(
    "/health",
    methods=["GET", "HEAD"],
    include_in_schema=False,
)
async def health_check():
    """
    Health check endpoint. Supports both GET and HEAD for uptime monitors.
    Returns service status, version, and uptime.
    """
    uptime = int(time.time() - _start_time)
    return JSONResponse(
        status_code=200,
        content={
            "status": "healthy",
            "version": SERVICE_VERSION,
            "uptime_seconds": uptime,
        },
    )


# ── Routes ──────────────────────────────────────────────────────────────
# Import and register route modules after app creation to avoid circular imports
from routes.generate import router as generate_router  # noqa: E402

app.include_router(generate_router)


# ── Entry point ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=7860,  # HuggingFace default port
        reload=False,
        log_level="info",
    )
