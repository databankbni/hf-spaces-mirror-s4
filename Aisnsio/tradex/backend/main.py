"""
Algory (Blue) — FastAPI server.

Serves the dashboard frontend and a JSON API backed by the EngineAdapter.
Swap the engine in engine.py; the routes below never change.

Run:  uvicorn backend.main:app --reload --port 8777
  or:  python backend/main.py
"""
from __future__ import annotations
import asyncio, os, sys, pathlib

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, Body, Query
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.middleware.cors import CORSMiddleware

sys.path.insert(0, os.path.dirname(__file__))
from engine import ENGINE  # noqa: E402
from builder import builder_router  # noqa: E402  (AI Strategy Builder)
from credits import credits_router  # noqa: E402  (credits / billing)
from auth import auth_router  # noqa: E402  (accounts / login)
from engine_core.montecarlo import mc_router  # noqa: E402  (Monte Carlo robustness)
from mt5_bridge import mt5_router  # noqa: E402  (MT5 broker connection — desktop)
from knowledge import kb_router  # noqa: E402  (arXiv research knowledge base)
from analysis import analysis_router  # noqa: E402  (AI market analysis)
from propfirm import propfirm_router  # noqa: E402  (AI prop-firm rule lookup)
from history import (  # noqa: E402  (per-user build history)
    history_router, ensure_schema as _ensure_history_schema,
)
from hub import (  # noqa: E402  (strategy hub: licences, platform fee)
    hub_router, ensure_schema as _ensure_hub_schema,
)
from mt5bridge import (  # noqa: E402  (signals to the user's own MT5 terminal)
    mt5bridge_router, ensure_schema as _ensure_bridge_schema,
)
from paper import (  # noqa: E402  (paper trading: what a signal actually made)
    paper_router, ensure_schema as _ensure_paper_schema,
)
from admin import (  # noqa: E402  (admin control plane: pricing, users, payments)
    admin_router, quote_router, ensure_schema as _ensure_admin_schema,
    page_flags, is_admin, public_site,
)

ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"


def _load_dotenv():
    """Minimal .env loader (desktop app): reads KEY=VALUE lines, doesn't override
    existing env. No-op on HF (no .env shipped)."""
    for p in (ROOT / ".env", ROOT / "backend" / ".env"):
        try:
            if p.exists():
                for line in p.read_text().splitlines():
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        os.environ.setdefault(k.strip(), v.strip())
        except Exception:
            pass


_load_dotenv()

_ensure_admin_schema()
_ensure_hub_schema()
_ensure_history_schema()
_ensure_bridge_schema()
_ensure_paper_schema()

app = FastAPI(title="TradeX", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# Mount the API routers (before the static "/" mount so /api/* wins).
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(quote_router)
app.include_router(hub_router)
app.include_router(mt5bridge_router)
app.include_router(paper_router)
app.include_router(history_router)
app.include_router(propfirm_router)
app.include_router(analysis_router)
app.include_router(builder_router)
app.include_router(credits_router)
app.include_router(mc_router)
app.include_router(mt5_router)
app.include_router(kb_router)


@app.on_event("startup")
async def _boost_threadpool():
    """Sync endpoints (Anthropic calls, yt-dlp ingestion up to 180s) run in anyio's
    threadpool — default 40 tokens. A few slow calls could starve it and make even
    health checks queue, so HF's gateway 503s the whole Space. Give it headroom."""
    try:
        import anyio
        anyio.to_thread.current_default_thread_limiter().total_tokens = 200
    except Exception:
        pass


try:
    import MetaTrader5  # noqa: F401
    _MT5_AVAILABLE = True
except Exception:
    _MT5_AVAILABLE = False


@app.get("/api/config")
async def app_config(request: Request):
    """Frontend bootstrap: local desktop mode vs the web SaaS, plus capabilities.
    async so it always answers on the event loop, even under threadpool load."""
    return {
        "local_mode": os.environ.get("LOCAL_MODE") == "1",
        "has_key": bool(os.environ.get("ANTHROPIC_API_KEY")),
        "mt5": {"available": _MT5_AVAILABLE},
        "pages": page_flags(),
        "is_admin": is_admin(request),
        "site": public_site(),
        "google_client_id": os.environ.get("GOOGLE_CLIENT_ID", ""),
    }

api = "/api"


@app.get(f"{api}/run-state")
async def run_state():            return ENGINE.run_state()

@app.post(f"{api}/command/{{action}}")
def command(action: str, payload: dict = Body(default={})):
    return ENGINE.control_command(action, payload)

@app.get(f"{api}/deck")
def deck():
    return {"vault": ENGINE.strategy_vault_summary(),
            "neural_core": ENGINE.neural_core(),
            "latest_campaign": ENGINE.latest_campaign(),
            "genome": ENGINE.genome_synthesis(),
            "generations": ENGINE.campaign_generations(),
            "portfolios": ENGINE.portfolios(),
            "run_state": ENGINE.run_state()}

@app.get(f"{api}/campaign")
def campaign():
    return {"run_state": ENGINE.run_state(),
            "generations": ENGINE.campaign_generations(),
            "trade_tape": ENGINE.trade_tape(30),
            "generated": ENGINE.generated_strategies(12),
            "insights": ENGINE.campaign_insights()}

@app.get(f"{api}/control")
def control():
    return {"config": ENGINE.control_config(), "run_state": ENGINE.run_state()}

@app.post(f"{api}/control")
def save_control(cfg: dict = Body(...)):
    return ENGINE.save_control_config(cfg)

@app.get(f"{api}/vault")
def vault(symbol: str = Query("All"), tf: str = Query("All"), q: str = Query("")):
    return ENGINE.vault_strategies(symbol=symbol, tf=tf, q=q)

@app.get(f"{api}/portfolios")
def portfolios():          return {"portfolios": ENGINE.portfolios()}

@app.get(f"{api}/portfolios/{{pid}}")
def portfolio(pid: str):   return ENGINE.portfolio_detail(pid)

@app.get(f"{api}/map")
def neural_map():          return ENGINE.neural_map()

@app.get(f"{api}/insights")
def insights():            return ENGINE.insights()

@app.get(f"{api}/diag")
def diag():                return ENGINE.diagnostics()

@app.get(f"{api}/trade-tape")
def trade_tape(limit: int = 30): return {"rows": ENGINE.trade_tape(limit)}


@app.websocket("/ws/feed")
async def ws_feed(ws: WebSocket):
    """Streams live engine-log lines + a fresh run-state heartbeat."""
    await ws.accept()
    try:
        while True:
            await ws.send_json({"type": "log", "line": ENGINE.engine_log_line()})
            await asyncio.sleep(1.1)
            await ws.send_json({"type": "state", "state": ENGINE.run_state()})
            await asyncio.sleep(0.9)
    except WebSocketDisconnect:
        return
    except Exception:
        return


# ---- static frontend (mounted last so /api wins) ----------------------
QUANTX = FRONTEND / "quant-x"


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")


@app.get("/quant-x")
def quantx_index():
    """Quant X — the second product, served from the same origin as Trade X AI.

    Same origin is the whole point: both share the session cookie set by
    /api/auth, so signing in to one signs you in to the other. A separate
    subdomain would have meant a second login or a cookie-domain juggle.

    Mounted ahead of the root SPA so /quant-x/* resolves to real files and a
    missing page 404s here rather than silently rendering the Trade X shell.
    """
    return FileResponse(QUANTX / "index.html")


class SPAStaticFiles(StaticFiles):
    """Serve the bundle, but hand unknown paths to index.html so client-side
    routes (/builder, /research, ...) are directly linkable and survive reload.
    /api and /ws keep their real 404s — a bad endpoint must not answer HTML."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code == 404 and not path.startswith(("api/", "ws/")):
                return FileResponse(FRONTEND / "index.html")
            raise


app.mount("/quant-x", StaticFiles(directory=str(QUANTX), html=True), name="quantx")
app.mount("/", SPAStaticFiles(directory=str(FRONTEND), html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8777, reload=False)
