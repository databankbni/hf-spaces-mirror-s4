import numpy as np
import pandas as pd
import logging
from typing import Dict, Any
from services.data_fetcher import fetch_stock_data

logger = logging.getLogger(__name__)

# Default profile thresholds
DEFAULT_REGIME_PROFILE = {
    "strong_bull_slope": 3.0,     # % slope over 10 days for strong bull
    "panic_slope": -5.0,          # % slope over 10 days for panic
    "volatile_std": 0.02,         # 2% daily returns standard deviation
    "bear_slope": -1.5            # Bear slope threshold
}

def detect_market_regime(
    index_symbol: str = "^NSEI",
    profile: Dict[str, float] = None
) -> Dict[str, Any]:
    """
    Standalone market regime detector.
    Analyzes trend, moving averages, and volatility of the index symbol
    against a configurable thresholds profile.
    """
    if profile is None:
        profile = DEFAULT_REGIME_PROFILE

    try:
        df = fetch_stock_data(index_symbol, period="1y")
        if df is None or df.empty:
            return {"regime": "Sideways", "reason": "Insufficient data"}

        df = df.dropna(subset=["Close"])
        if df.empty:
            return {"regime": "Sideways", "reason": "Insufficient data"}

        if index_symbol == "MONIFTY500.NS":
            df["Open"] = df["Open"] * 1000.0
            df["High"] = df["High"] * 1000.0
            df["Low"] = df["Low"] * 1000.0
            df["Close"] = df["Close"] * 1000.0

        # Calculate Indicators
        df['SMA50'] = df['Close'].rolling(window=50).mean()
        df['SMA200'] = df['Close'].rolling(window=200).mean()
        df['Returns'] = df['Close'].pct_change()
        
        # Volatility over last 20 days
        vol_std = df['Returns'].iloc[-20:].std()
        
        latest = df.iloc[-1]
        close = latest['Close']
        sma50 = latest['SMA50']
        sma200 = latest['SMA200']
        
        # Trend Slope over last 10 days
        slope = (df['Close'].iloc[-1] - df['Close'].iloc[-10]) / df['Close'].iloc[-10] * 100

        # Regime Evaluation
        if slope < profile["panic_slope"] and close < sma200:
            regime = "Panic"
            reason = f"Severe index sell-off (10d slope {slope:.1f}%) and trading below 200 SMA."
        elif vol_std > profile["volatile_std"]:
            regime = "Volatile"
            reason = f"High intraday swings (20d daily std dev {vol_std*100:.2f}%)."
        elif slope > profile["strong_bull_slope"] and close > sma50:
            regime = "Strong Bull"
            reason = f"Rapid index breakout (10d slope {slope:.1f}%)."
        elif close > sma50 and sma50 > sma200:
            regime = "Bull"
            reason = "Steady uptrend: index trading above 50 and 200 Moving Averages."
        elif close < sma50 and sma50 < sma200:
            regime = "Bear"
            reason = "Steady downtrend: index trading below 50 and 200 Moving Averages."
        else:
            regime = "Sideways"
            reason = "Index in rangebound consolidation between Moving Averages."

        return {
            "regime": regime,
            "reason": reason,
            "index_price": float(close),
            "sma50": float(sma50) if not pd.isna(sma50) else None,
            "sma200": float(sma200) if not pd.isna(sma200) else None,
            "trend_10d": float(slope),
            "volatility_20d": float(vol_std) if not pd.isna(vol_std) else 0.0
        }
    except Exception as e:
        logger.error(f"Failed standalone regime detection: {e}")
        return {"regime": "Sideways", "reason": f"Error: {str(e)}"}
