import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backtester.data_coordinator import load_cache
from backtester.strategy import BacktestStrategy
from backtester.performance import calculate_metrics

def main():
    print("Loading data...")
    universe_data = load_cache()
    if "^NSEI" in universe_data:
        universe_data["__BENCHMARK__"] = universe_data["^NSEI"]
    if "^INDIAVIX" in universe_data:
        universe_data["__VIX__"] = universe_data["^INDIAVIX"]
        
    benchmark_df = universe_data.get("__BENCHMARK__")
    
    positions_to_test = [5, 7, 10, 15]
    results_matrix = []

    for pos in positions_to_test:
        print(f"\n--- Running Exposure Simulator: MAX_POSITIONS = {pos} ---")
        strategy = BacktestStrategy(
            universe_data=universe_data,
            benchmark_df=benchmark_df,
            initial_capital=1_000_000.0,
            top_n=pos,
            rebalance_every_n_days=5
        )
        results = strategy.run(start_date="2022-01-01", end_date="2026-05-23")
        
        metrics = calculate_metrics(
            equity_curve=results['equity_curve'],
            trades=results['trades'],
            initial_capital=1_000_000.0
        )
        
        # MC PF & DD
        mc_stats = metrics['robustness'].get('mc_primary_score_7_plus', {})
        mc_pf = mc_stats.get('pf_median', 0)
        mc_dd = mc_stats.get('dd_median', 0)
        
        # Avg Utilization
        exp_log = strategy.exposure_log
        avg_cap_dep = sum(d['capital_deployed'] for d in exp_log) / max(1, len(exp_log))
        avg_util = avg_cap_dep / 1_000_000.0  # approximate relative to initial
        
        results_matrix.append({
            'Positions': pos,
            'PF': metrics['trades']['profit_factor'],
            'Max DD': metrics['risk']['max_drawdown_pct'],
            'Avg Util': avg_util * 100,
            'MC PF': mc_pf,
            'MC DD': mc_dd
        })
        
    print("\n" + "="*60)
    print(f"  EXPOSURE LADDER MATRIX")
    print("="*60)
    print(f"{'Positions':<12} | {'PF':<8} | {'Max DD':<8} | {'Avg Util':<10} | {'MC PF':<8} | {'MC DD':<8}")
    print("-" * 70)
    for r in results_matrix:
        print(f"{r['Positions']:<12} | {r['PF']:<8.2f} | {r['Max DD']:<7.2f}% | {r['Avg Util']:<8.1f}% | {r['MC PF']:<8.2f} | {r['MC DD']:<7.2f}%")

if __name__ == "__main__":
    main()
