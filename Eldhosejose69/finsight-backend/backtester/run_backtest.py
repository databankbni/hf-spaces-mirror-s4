"""
FinSight Backtesting Engine
============================
Main Entry Point: Orchestrates the full backtest pipeline.

Usage:
    python backtester/run_backtest.py [--start YYYY-MM-DD] [--end YYYY-MM-DD]
                                      [--capital AMOUNT] [--top-n N]
                                      [--rebalance-days N] [--refresh-data]
                                      [--no-bear-exit]

Example:
    cd backend
    python backtester/run_backtest.py --start 2022-01-01 --capital 1000000
"""

import sys
import os
import argparse
import logging
from datetime import datetime, date
from pathlib import Path

# ── Setup paths ───────────────────────────────────────────────────────────────
BACKTESTER_DIR = Path(__file__).parent
BACKEND_DIR    = BACKTESTER_DIR.parent
RESULTS_DIR    = BACKTESTER_DIR / "results"
sys.path.insert(0, str(BACKEND_DIR))

from backtester.data_coordinator import (
    download_universe, load_cache, fetch_historical,
    NIFTY_50_UNIVERSE, NIFTY_MIDCAP_100_UNIVERSE, NIFTY_COMBINED_UNIVERSE, INDEX_SYMBOL
)
from backtester.strategy  import BacktestStrategy
from backtester.performance import calculate_metrics, print_report, save_results


def main():
    parser = argparse.ArgumentParser(
        description="FinSight AI Backtesting Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python backtester/run_backtest.py
  python backtester/run_backtest.py --start 2022-01-01 --capital 500000
  python backtester/run_backtest.py --refresh-data --top-n 10
        """
    )
    parser.add_argument("--start",          default="2022-01-01", help="Backtest start date (YYYY-MM-DD)")
    parser.add_argument("--end",            default=date.today().isoformat(), help="Backtest end date (YYYY-MM-DD)")
    parser.add_argument("--capital",        type=float, default=1_000_000.0, help="Starting capital in ₹ (default: 1,000,000)")
    parser.add_argument("--top-n",         type=int,   default=5, help="Number of top stocks to hold (default: 5)")
    parser.add_argument("--rebalance-days",type=int,   default=5, help="Rebalance frequency in trading days (default: 5 ≈ weekly)")
    parser.add_argument("--refresh-data",  action="store_true",   help="Force re-download of all cached data")
    parser.add_argument("--no-bear-exit",  action="store_true",   help="Stay invested during Bear market regimes")
    parser.add_argument("--period",         default="5y",          help="Historical data period (default: 5y)")
    parser.add_argument("--strategy",       default="trend_scalping", choices=["trend_scalping", "sniper"], help="Backtest strategy to run (default: trend_scalping)")
    parser.add_argument("--min-rsi-2",      type=float, default=30.0, help="Minimum RSI_2 threshold for Trend Scalping (default: 30.0)")
    parser.add_argument("--brokerage",      type=float, default=0.0015, help="Brokerage/taxes percentage per trade side (default: 0.0015)")
    parser.add_argument("--slippage",       type=float, default=0.0010, help="Slippage percentage per trade side (default: 0.0010)")
    parser.add_argument("--universe",       default="nifty50", choices=["nifty50", "midcap100", "combined"],
                        help="Stock universe to backtest: nifty50 | midcap100 | combined (default: nifty50)")
    parser.add_argument("--verbose",        action="store_true",   help="Enable verbose logging")
    args = parser.parse_args()

    # Resolve universe
    UNIVERSE_MAP = {
        "nifty50":   NIFTY_50_UNIVERSE,
        "midcap100": NIFTY_MIDCAP_100_UNIVERSE,
        "combined":  NIFTY_COMBINED_UNIVERSE,
    }
    selected_universe = UNIVERSE_MAP[args.universe]

    # ── Logging ───────────────────────────────────────────────────────────────
    # -- Logging ---------------------------------------------------------------
    log_level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    print("\n" + "="*60)
    print("  FinSight AI Backtesting Engine v1.0")
    print("="*60)

    # -- Phase 1: Data Collection ----------------------------------------------
    print("\n>> Phase 1: Data Collection")

    if args.refresh_data:
        print("  Force refresh enabled -- downloading all data fresh...")
        universe_data = download_universe(
            symbols=selected_universe,
            period=args.period,
            force_refresh=True
        )
    else:
        # Try cache first, then download missing
        print("  Loading from cache...")
        universe_data = load_cache()
        if "^NSEI" in universe_data:
            universe_data["__BENCHMARK__"] = universe_data["^NSEI"]
        if "^INDIAVIX" in universe_data:
            universe_data["__VIX__"] = universe_data["^INDIAVIX"]
            
        if len(universe_data) < 5:
            print("  Insufficient cache. Starting download...")
            universe_data = download_universe(
                symbols=selected_universe,
                period=args.period
            )
        else:
            # Check for missing symbols and download them
            cached_symbols = set(universe_data.keys())
            missing = [s for s in selected_universe if s not in cached_symbols]
            if missing:
                print(f"  Downloading {len(missing)} missing symbols...")
                for sym in missing:
                    df = fetch_historical(sym, period=args.period)
                    if df is not None:
                        universe_data[sym] = df

            # Also ensure benchmark is loaded
            if "__BENCHMARK__" not in universe_data:
                from backtester.data_coordinator import _cache_path
                bench_cached = _cache_path(INDEX_SYMBOL)
                if bench_cached.exists():
                    import pandas as pd
                    universe_data["__BENCHMARK__"] = pd.read_parquet(bench_cached)
                else:
                    bench = fetch_historical(INDEX_SYMBOL, period=args.period)
                    if bench is not None:
                        universe_data["__BENCHMARK__"] = bench

            # Also ensure VIX is loaded
            if "__VIX__" not in universe_data:
                vix_cached = _cache_path("^INDIAVIX")
                if vix_cached.exists():
                    import pandas as pd
                    universe_data["__VIX__"] = pd.read_parquet(vix_cached)
                else:
                    vix = fetch_historical("^INDIAVIX", period=args.period)
                    if vix is not None:
                        universe_data["__VIX__"] = vix

            print(f"  Cache loaded: {len([k for k in universe_data if not k.startswith('__')])} stocks + benchmark + VIX")

    # Verify benchmark
    if "__BENCHMARK__" not in universe_data or universe_data["__BENCHMARK__"] is None:
        print("  ERROR: Could not load benchmark data (^NSEI). Aborting.")
        sys.exit(1)

    benchmark_df = universe_data["__BENCHMARK__"]

    # -- Phase 2: Strategy Simulation -----------------------------------------
    print(f"\n>> Phase 2: Strategy Simulation")

    strategy = BacktestStrategy(
        universe_data       = universe_data,
        benchmark_df        = benchmark_df,
        initial_capital     = args.capital,
        top_n               = args.top_n,
        rebalance_every_n_days = args.rebalance_days,
        go_cash_on_bear     = not args.no_bear_exit,
        min_rsi_2           = args.min_rsi_2,
        strategy_type       = args.strategy,
        brokerage_pct       = args.brokerage,
        slippage_pct        = args.slippage
    )

    results = strategy.run(start_date=args.start, end_date=args.end)

    # -- Phase 3: Performance Analysis ----------------------------------------
    print(f"\n>> Phase 3: Performance Analysis")

    metrics = calculate_metrics(
        equity_curve    = results['equity_curve'],
        trades          = results['trades'],
        initial_capital = args.capital
    )

    print_report(metrics)

    # -- Phase 4: Save Results -------------------------------------------------
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = RESULTS_DIR / f"backtest_{timestamp}.json"
    save_results(metrics, output_file)

    # Also save as "latest" for easy frontend consumption
    latest_file = RESULTS_DIR / "latest.json"
    save_results(metrics, latest_file)

    print(f"\n  [OK] Backtest complete!")
    print(f"  Results: {output_file.relative_to(BACKEND_DIR)}\n")


if __name__ == "__main__":
    main()
