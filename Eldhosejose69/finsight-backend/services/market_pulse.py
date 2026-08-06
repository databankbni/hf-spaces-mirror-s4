from services.data_fetcher import fetch_stock_data
import pandas as pd
import logging

logger = logging.getLogger(__name__)

def detect_market_regime(index_symbol: str = "^NSEI") -> dict:
    """
    Analyzes the index trend to automatically detect the market regime.
    """
    try:
        # Fetch 1 year of index data
        df = fetch_stock_data(index_symbol, period="1y")
        
        if df is None or df.empty:
            return {"regime": "Sideways", "reason": "Insufficient data"}

        # Calculate Moving Averages
        df['SMA50'] = df['Close'].rolling(window=50).mean()
        df['SMA200'] = df['Close'].rolling(window=200).mean()
        
        latest = df.iloc[-1]
        current_price = latest['Close']
        sma50 = latest['SMA50']
        sma200 = latest['SMA200']
        
        # Calculate Slope (Trend) over last 10 days
        slope = (df['Close'].iloc[-1] - df['Close'].iloc[-10]) / df['Close'].iloc[-10] * 100

        if current_price > sma50 and sma50 > sma200:
            regime = "Bull"
            reason = "Index trading above 50 and 200 SMA (Strong Uptrend)"
        elif current_price < sma50 and sma50 < sma200:
            regime = "Bear"
            reason = "Index trading below 50 and 200 SMA (Strong Downtrend)"
        else:
            regime = "Sideways"
            reason = "Index in consolidation between Moving Averages"

        return {
            "regime": regime,
            "reason": reason,
            "index_price": float(current_price),
            "sma50": float(sma50) if not pd.isna(sma50) else None,
            "sma200": float(sma200) if not pd.isna(sma200) else None,
            "trend_10d": float(slope)
        }
    except Exception as e:
        logger.error(f"Regime detection failed: {e}")
        return {"regime": "Sideways", "reason": f"Error: {str(e)}"}
