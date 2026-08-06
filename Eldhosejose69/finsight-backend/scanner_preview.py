import os
import sys
import pandas as pd
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from services.data_fetcher import fetch_stock_data, fetch_stock_info
from services.ml_engine import rank_stocks
from services.kite_service import kite_service

# Universe
NIFTY_50 = [
    "ADANIENT.NS", "ADANIPORTS.NS", "APOLLOHOSP.NS", "ASIANPAINT.NS", "AXISBANK.NS",
    "BAJAJ-AUTO.NS", "BAJFINANCE.NS", "BAJAJFINSV.NS", "BPCL.NS", "BHARTIARTL.NS",
    "BRITANNIA.NS", "CIPLA.NS", "COALINDIA.NS", "DIVISLAB.NS", "DRREDDY.NS",
    "EICHERMOT.NS", "GRASIM.NS", "HCLTECH.NS", "HDFCBANK.NS", "HDFCLIFE.NS",
    "HEROMOTOCO.NS", "HINDALCO.NS", "HINDUNILVR.NS", "ICICIBANK.NS", "ITC.NS",
    "INDUSINDBK.NS", "INFY.NS", "JSWSTEEL.NS", "KOTAKBANK.NS", "LTIM.NS",
    "LT.NS", "M&M.NS", "MARUTI.NS", "NTPC.NS", "NESTLEIND.NS", "ONGC.NS",
    "POWERGRID.NS", "RELIANCE.NS", "SBILIFE.NS", "SBIN.NS", "SUNPHARMA.NS",
    "TCS.NS", "TATACONSUM.NS", "TATAMOTORS.NS", "TATASTEEL.NS", "TECHM.NS",
    "TITAN.NS", "ULTRACEMCO.NS", "UPL.NS", "WIPRO.NS"
]

def preview_scanner():
    print("Fetching current market data (Kite/Yahoo)...")
    stock_data = {}
    
    # Just take 10 for quick preview
    for symbol in NIFTY_50[:20]:
        df = fetch_stock_data(symbol, period="1y")
        if df is not None:
            info = fetch_stock_info(symbol) or {}
            stock_data[symbol] = {
                'df': df,
                'info': info,
                'sentiment': {'raw_score': 0.0}
            }
    
    # Assume Bull regime for preview
    rankings = rank_stocks(stock_data, "Bull")
    
    print("\n" + "="*60)
    print("  TOP SNIPER PICKS (v5.3 Logic)")
    print("="*60)
    for i, r in enumerate(rankings[:5], 1):
        print(f"{i}. {r['ticker']:<15} | RSI(2): {r['rsi_2']:>5.2f} | Score: {r['score']:>4.1f} | {r['recommendation']}")
        print(f"   Target: ₹{r['target_price']:,.2f} ({r['upside_pct']:.1f}%) | Duration: {r['est_duration']}")
        print("-" * 60)

if __name__ == "__main__":
    preview_scanner()
