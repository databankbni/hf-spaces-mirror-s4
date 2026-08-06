import sys, os, json
import pandas as pd
import numpy as np
from datetime import datetime, date

sys.path.insert(0, 'd:/Antigravity/Stock Mobile/FinSight/backend')
from backtester.data_coordinator import load_cache, download_universe, NIFTY_COMBINED_UNIVERSE
from backtester.strategy import BacktestStrategy
from backtester.performance import calculate_metrics

def main():
    print("=== HISTORICAL EXIT STUDY ACROSS MULTI-YEAR DATASET ===", flush=True)
    cache_data = load_cache()
    if not cache_data or len(cache_data) < 5:
        print("Downloading universe data for historical study...", flush=True)
        cache_data = download_universe(symbols=NIFTY_COMBINED_UNIVERSE, period="2y")

    print(f"Loaded {len(cache_data)} stock symbols for historical study.", flush=True)

    # We will test baseline strategy
    strat = BacktestStrategy(
        initial_capital=100000.0,
        top_n=3,
        rebalance_days=1,
        mode="ORB",
        brokerage_pct=0.0003, # 0.03% MIS
        slippage_pct=0.0005   # 0.05% slippage
    )

    metrics = strat.run(cache_data)
    print("\n--- HISTORICAL BASELINE RESULTS ---", flush=True)
    print(json.dumps(metrics, indent=2, default=str), flush=True)

if __name__ == '__main__':
    main()
