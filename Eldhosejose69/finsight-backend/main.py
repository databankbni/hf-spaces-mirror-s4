from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config import settings
from api.routes import router as api_router
from api.trading import router as trading_router
from api.options import router as options_router

app = FastAPI(
    title="AI Stock Ranking API",
    description="API for personal AI stock ranking system",
    version="1.0.0"
)

# CORS middleware for the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, restrict this to the frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
app.include_router(trading_router, prefix="/api/trading")
app.include_router(options_router, prefix="/api/options")

@app.get("/")
def read_root():
    return {"status": "ok", "message": "AI Stock Ranking API is running"}

@app.get("/api/market/regime")
def get_market_regime():
    # Placeholder for actual logic
    return {
        "regime": "Bull",
        "weights": {
            "fundamentals": 0.20,
            "technicals": 0.40,
            "sentiment": 0.20,
            "macro_risk": 0.20
        }
    }
