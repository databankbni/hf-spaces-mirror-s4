import sys
import os
import logging
from datetime import datetime
import pandas as pd

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

from backtester.strategy import BacktestStrategy
from backtester.data_coordinator import load_cache, UNIVERSES
from backtester.performance import calculate_metrics

def print_regime_universe_attribution(res_dict: dict):
    print("\n" + "="*70)
    print(f"  REGIME + UNIVERSE ATTRIBUTION ({res_dict['label']})")
    print("="*70)
    
    n50_list = UNIVERSES.get("Nifty 50", [])
    next50_list = UNIVERSES.get("Next 50", [])
    midcap_list = UNIVERSES.get("Midcap 100", [])
    
    # Structure: stats[Regime][Universe] = {'trades': 0, 'gross_profit': 0, 'gross_loss': 0}
    regimes = ['Bull', 'Sideways', 'Bear']
    universes = ['N50', 'Next50', 'Midcap', 'Other']
    
    stats = {r: {u: {'trades': 0, 'gp': 0.0, 'gl': 0.0} for u in universes} for r in regimes}
    regime_totals = {r: {'trades': 0, 'gp': 0.0, 'gl': 0.0} for r in regimes}
    
    trade_log = res_dict.get('trade_log', [])
    for t in trade_log:
        if t.get('action') != 'SELL':
            continue
            
        ticker = t['ticker']
        if ticker in n50_list: cat = 'N50'
        elif ticker in next50_list: cat = 'Next50'
        elif ticker in midcap_list: cat = 'Midcap'
        else: cat = 'Other'
            
        regime = t.get('regime', 'Sideways')
        if regime not in stats: regime = 'Sideways' # fallback
            
        pnl = t.get('pnl', 0)
        
        stats[regime][cat]['trades'] += 1
        regime_totals[regime]['trades'] += 1
        
        if pnl > 0:
            stats[regime][cat]['gp'] += pnl
            regime_totals[regime]['gp'] += pnl
        else:
            stats[regime][cat]['gl'] += abs(pnl)
            regime_totals[regime]['gl'] += abs(pnl)
            
    # Print Top-Level Regime
    print(f"{'Regime':<10} | {'Trades':<8} | {'PF':<6}")
    print("-" * 35)
    for r in regimes:
        rt = regime_totals[r]
        if rt['trades'] == 0: continue
        pf = (rt['gp'] / rt['gl']) if rt['gl'] > 0 else float('inf')
        pf_str = f"{pf:.2f}" if pf != float('inf') else "inf"
        print(f"{r:<10} | {rt['trades']:<8} | {pf_str:<6}")
        
    print("\n" + f"{'Regime + Universe':<20} | {'Trades':<8} | {'PF':<6}")
    print("-" * 45)
    for r in regimes:
        for u in universes:
            st = stats[r][u]
            if st['trades'] == 0: continue
            pf = (st['gp'] / st['gl']) if st['gl'] > 0 else float('inf')
            pf_str = f"{pf:.2f}" if pf != float('inf') else "inf"
            label = f"{r} + {u}"
            print(f"{label:<20} | {st['trades']:<8} | {pf_str:<6}")

def run_analysis(universe_data, benchmark_df, label, active_archetypes, queue_sort_mode, start_date="2020-01-01", end_date="2026-12-31"):
    strategy = BacktestStrategy(
        universe_data=universe_data,
        benchmark_df=benchmark_df,
        active_archetypes=active_archetypes,
        queue_sort_mode=queue_sort_mode
    )
    res = strategy.run(start_date=start_date, end_date=end_date)
    metrics = calculate_metrics(res['equity_curve'], res['trades'])
    
    trade_count = metrics.get('trades', {}).get('total_trades', 0)
    pf = metrics.get('trades', {}).get('profit_factor', 0)
    dd = metrics.get('risk', {}).get('max_drawdown_pct', 0)
    mc_pf = metrics.get('robustness', {}).get('mc_primary_score_7_plus', {}).get('pf_median', 0)
    util = metrics.get('risk', {}).get('avg_utilization_pct', 0)
    
    return {
        'label': label,
        'trades': trade_count,
        'pf': pf,
        'mc_pf': mc_pf,
        'dd': dd,
        'util': util,
        'trade_log': res['trades']
    }

def print_queue_composition(res_dict):
    n50_list = UNIVERSES.get("Nifty 50", [])
    next50_list = UNIVERSES.get("Next 50", [])
    midcap_list = UNIVERSES.get("Midcap 100", [])
    
    counts = {'N50': 0, 'Next50': 0, 'Midcap': 0, 'Other': 0}
    trade_log = res_dict.get('trade_log', [])
    total_trades = 0
    for t in trade_log:
        if t.get('action') != 'SELL': continue
        total_trades += 1
        ticker = t['ticker']
        if ticker in n50_list: counts['N50'] += 1
        elif ticker in next50_list: counts['Next50'] += 1
        elif ticker in midcap_list: counts['Midcap'] += 1
        else: counts['Other'] += 1
        
    print(f"\n  Queue Composition ({res_dict['label']})")
    print("-" * 40)
    if total_trades == 0:
        print("  No trades.")
        return
    for k in ['N50', 'Next50', 'Midcap']:
        pct = (counts[k] / total_trades) * 100
        print(f"{k:<10} | {pct:>5.1f}% ({counts[k]} trades)")

def main():
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    print("Loading cache...")
    universe_data = load_cache()
    if not universe_data:
        print("No data in cache.")
        return

    if "^NSEI" in universe_data: universe_data["__BENCHMARK__"] = universe_data["^NSEI"]
    if "^INDIAVIX" in universe_data: universe_data["__VIX__"] = universe_data["^INDIAVIX"]
    benchmark_df = universe_data.get("__BENCHMARK__")

    # Filter data to only use NIFTY_200_UNIVERSE
    n200 = UNIVERSES.get("Nifty 200", [])
    filtered_universe = {k: v for k, v in universe_data.items() if k in n200 or k.startswith("__")}
    print(f"Using Nifty 200 Universe ({len([k for k in filtered_universe if not k.startswith('__')])} stocks)")

    # ── TEST 1: QUEUE NEUTRALITY EXPERIMENT ──────────────────────────────
    print("\n" + "="*95)
    print("  TEST 1: QUEUE NEUTRALITY EXPERIMENT (2021-2026)")
    print("="*95)
    res_raw = run_analysis(filtered_universe, benchmark_df, "A: Raw RSI", ["MR", "EMC"], "raw")
    res_seek = run_analysis(filtered_universe, benchmark_df, "B: Volatility-Seeking (Midcap Tilt)", ["MR", "EMC"], "volatility_seeking")
    res_neut = run_analysis(filtered_universe, benchmark_df, "C: Volatility-Neutral (True Penalty)", ["MR", "EMC"], "volatility_neutral")
    
    results_t1 = [res_raw, res_seek, res_neut]
    print(f"\n{'Model':<40} | {'Trades':<8} | {'PF':<8} | {'MC PF':<8} | {'Max DD':<8} | {'Avg Util':<8}")
    print("-" * 95)
    for r in results_t1:
        pf_str = f"{r['pf']:.2f}" if isinstance(r['pf'], (int, float)) else str(r['pf'])
        print(f"{r['label']:<40} | {r['trades']:<8} | {pf_str:<8} | {r['mc_pf']:<8.2f} | {r['dd']:<7.2f}% | {r['util']:<7.1f}%")
        
    for r in results_t1:
        print_queue_composition(r)

    # ── TEST 2: WALK-FORWARD ANALYSIS ──────────────────────────────────────
    print("\n" + "="*95)
    print("  TEST 2: WALK-FORWARD ANALYSIS (True Penalty Model)")
    print("="*95)
    
    periods = [
        ("Build (2021-2023)", "2021-01-01", "2023-12-31"),
        ("Validation (2024)", "2024-01-01", "2024-12-31"),
        ("Unseen (2025-Now)", "2025-01-01", "2026-12-31")
    ]
    
    wf_results = []
    for label, st, ed in periods:
        res = run_analysis(filtered_universe, benchmark_df, label, ["MR", "EMC"], "volatility_neutral", st, ed)
        wf_results.append(res)
        
    print(f"\n{'Period':<25} | {'Trades':<8} | {'PF':<8} | {'Max DD':<8} | {'Avg Util':<8}")
    print("-" * 70)
    for r in wf_results:
        pf_str = f"{r['pf']:.2f}" if isinstance(r['pf'], (int, float)) else str(r['pf'])
        print(f"{r['label']:<25} | {r['trades']:<8} | {pf_str:<8} | {r['dd']:<7.2f}% | {r['util']:<7.1f}%")

    # ── TEST 3: REGIME ATTRIBUTION ───────────────────────────────────────
    print_regime_universe_attribution(res_neut)


if __name__ == "__main__":
    main()
