"""
FinSight Backtesting Engine
============================
Data Coordinator: Fetches, caches, and manages historical data
for the backtesting simulation. Completely standalone - does not
modify any existing backend files.
"""

import os
import sys
import logging
import time
import pandas as pd
import json
from datetime import datetime, timedelta
from pathlib import Path

# ── Allow imports from the parent backend directory ──────────────────────────
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

from services.data_fetcher import fetch_stock_data

logger = logging.getLogger(__name__)

# ── Cache Directory ───────────────────────────────────────────────────────────
CACHE_DIR = Path(__file__).parent / "data_cache"
CACHE_DIR.mkdir(exist_ok=True)

# ── Universe Registry ────────────────────────────────────────────────────────
def load_universe_registry() -> dict[str, list[str]]:
    """Loads universe definitions from data/universes.json."""
    registry_path = BACKEND_DIR + "/data/universes.json"
    if os.path.exists(registry_path):
        with open(registry_path, "r") as f:
            return json.load(f)
    return {"Nifty 50": []}

UNIVERSES = load_universe_registry()
NIFTY_50_UNIVERSE = UNIVERSES.get("Nifty 50", [])
NIFTY_100_UNIVERSE = UNIVERSES.get("Nifty 100", [])
NIFTY_MIDCAP_100_UNIVERSE = UNIVERSES.get("Midcap 100", [])

INDEX_SYMBOL = "^NSEI"  # Nifty 50 benchmark


def _cache_path(symbol: str) -> Path:
    """Returns the cache file path for a symbol."""
    safe_name = symbol.replace("^", "IDX_").replace(".", "_")
    return CACHE_DIR / f"{safe_name}.parquet"


def _is_cache_fresh(path: Path, max_age_hours: int = 12) -> bool:
    """Returns True if the cache file exists and is not too old."""
    if not path.exists():
        return False
    age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
    return age < timedelta(hours=max_age_hours)


def fetch_historical(symbol: str, period: str = "5y", force_refresh: bool = False) -> pd.DataFrame | None:
    """
    Fetches historical OHLCV data for a symbol, using a local Parquet cache
    to avoid repeated API calls. Cache is valid for 12 hours.
    """
    cache_path = _cache_path(symbol)

    # Use cache if fresh
    if not force_refresh and _is_cache_fresh(cache_path):
        logger.info(f"[CACHE HIT] {symbol}")
        try:
            return pd.read_parquet(cache_path)
        except Exception:
            pass  # Fall through to re-fetch

    logger.info(f"[FETCHING] {symbol} ({period})...")
    try:
        # fetch_stock_data handles the Kite/Yahoo logic and column standardization
        df = fetch_stock_data(symbol, period=period)

        if df is None or df.empty:
            logger.warning(f"No data for {symbol}")
            return None

        # Standardize index to datetime and strip timezone for backtest compatibility
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df = df.sort_index()

        # Cache to parquet
        df.to_parquet(cache_path)
        logger.info(f"[CACHED] {symbol} → {len(df)} rows")
        return df

    except Exception as e:
        logger.error(f"Failed to fetch {symbol}: {e}")
        return None


def download_universe(symbols: list[str] = None, period: str = "5y", force_refresh: bool = False) -> dict[str, pd.DataFrame]:
    """
    Downloads historical data for all symbols in the universe.
    Skips symbols that are already cached and fresh.
    Returns a dict of {ticker: DataFrame}.
    """
    symbols = symbols or NIFTY_50_UNIVERSE
    universe_data = {}

    print(f"\n{'='*60}")
    print(f"  FinSight Backtest — Data Collection Phase")
    print(f"  Universe: {len(symbols)} symbols | Period: {period}")
    print(f"{'='*60}")

    for i, symbol in enumerate(symbols, 1):
        print(f"  [{i:>2}/{len(symbols)}] {symbol:<20}", end=" ", flush=True)
        df = fetch_historical(symbol, period=period, force_refresh=force_refresh)
        if df is not None and not df.empty:
            universe_data[symbol] = df
            print(f"OK {len(df)} rows  ({df.index[0].date()} -> {df.index[-1].date()})")
        else:
            print("SKIP  No data")

    # Also fetch benchmark
    print(f"\n  [IDX] {INDEX_SYMBOL:<18}", end=" ", flush=True)
    benchmark_df = fetch_historical(INDEX_SYMBOL, period=period, force_refresh=force_refresh)
    if benchmark_df is not None:
        print("OK")
        universe_data["__BENCHMARK__"] = benchmark_df
    else:
        print("SKIP  No data")

    # Also fetch VIX
    print(f"  [VIX] ^INDIAVIX          ", end=" ", flush=True)
    vix_df = fetch_historical("^INDIAVIX", period=period, force_refresh=force_refresh)
    if vix_df is not None:
        print("OK")
        universe_data["__VIX__"] = vix_df
    else:
        print("SKIP  No data")

    print(f"\n  OK Collected {len([k for k in universe_data if not k.startswith('__')])} / {len(symbols)} stocks\n")
    return universe_data


def get_snapshot(df: pd.DataFrame, as_of_date: pd.Timestamp) -> pd.DataFrame:
    """
    Returns a slice of the DataFrame up to (but not including) the given date.
    This is the core of the point-in-time safeguard to prevent look-ahead bias.
    """
    return df[df.index < as_of_date].copy()


def audit_cache(universe_data: dict[str, pd.DataFrame]) -> None:
    """Runs an integrity audit on the loaded cache."""
    print(f"\n{'='*60}")
    print(f"  CACHE INTEGRITY AUDIT")
    print(f"{'='*60}")
    
    total_symbols = len([k for k in universe_data.keys() if not k.startswith("__")])
    print(f"Total Cached Symbols: {total_symbols}")
    
    warnings = []
    
    for symbol, df in universe_data.items():
        if symbol.startswith("__"): continue
        
        # Check history length (need at least 200 days for EMA200)
        if len(df) < 210:
            warnings.append(f"[{symbol}] Short history: {len(df)} days (needs 210+)")
            continue
            
        # Check NaN ratio in core indicators
        nan_cols = []
        for col in ['Close', 'EMA_200', 'ATR', 'BB_width']:
            if col in df.columns:
                nan_ratio = df[col].isna().sum() / len(df)
                if nan_ratio > 0.05: # more than 5% missing
                    nan_cols.append(col)
        
        if nan_cols:
            warnings.append(f"[{symbol}] High NaN ratio in: {', '.join(nan_cols)}")
            
        # Check indicator readiness at the end of the series
        last_row = df.iloc[-1]
        if pd.isna(last_row.get('EMA_200')) or pd.isna(last_row.get('ATR')) or pd.isna(last_row.get('BB_width')):
            warnings.append(f"[{symbol}] Indicators not fully warmed up at latest date")
            
    if warnings:
        print(f"\nFound {len(warnings)} potential issues:")
        for w in warnings[:15]:
            print(f"  {w}")
        if len(warnings) > 15:
            print(f"  ... and {len(warnings)-15} more.")
    else:
        print("\nAll symbols passed integrity checks: length, NaNs, and indicators are healthy.")
    print(f"{'='*60}\n")


def load_cache() -> dict[str, pd.DataFrame]:
    """
    Loads all available cached parquet files from the data_cache directory.
    """
    data = {}
    for path in CACHE_DIR.glob("*.parquet"):
        symbol = path.stem.replace("IDX_", "^").replace("_", ".")
        # Reverse the safe name transformation for common cases
        if path.stem.startswith("IDX_"):
            symbol = "^" + path.stem[4:].replace("_", "")
        try:
            df = pd.read_parquet(path)
            data[symbol] = df
        except Exception as e:
            logger.error(f"Could not load cache for {path.stem}: {e}")
            
    # Audit before returning
    if data:
        audit_cache(data)
        
    return data


if __name__ == "__main__":
    # Run this file directly to just download and cache data
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    print("\nStarting data download for FinSight Backtester...")
    n200 = UNIVERSES.get("Nifty 200", [])
    data = download_universe(symbols=n200, period="5y")
    print(f"Data collection complete. {len(data)-1} stocks cached in: {CACHE_DIR}")
