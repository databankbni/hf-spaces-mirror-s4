import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import get_memory_store, router
from app.db.engine import SessionLocal, init_db
from app.seed.generator import ensure_demo_data

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    async with SessionLocal() as session:
        user = await ensure_demo_data(session, get_memory_store())
        if user:
            logger.info("Startup seed complete: %s", user.name)
    yield


app = FastAPI(
    title="Lifestylo Weekly Reflection Engine",
    description="Demo of a personal weekly reflection engine with deterministic analysis and a single reflection agent.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(router, prefix="/api")
static_dir = Path(__file__).parent / "static"
app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
