import sys
from pathlib import Path
from collections import defaultdict

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backtester.data_coordinator import load_cache, UNIVERSES
from backtester.strategy import BacktestStrategy
from backtester.performance import calculate_metrics

def run_analysis(universe_data, benchmark_df, archetypes_label, archetypes_list, **kwargs):
    print(f"\n============================================================")
    print(f"  RUNNING ANALYSIS: {archetypes_label}")
    print(f"============================================================")
    strategy = BacktestStrategy(
        universe_data=universe_data,
        benchmark_df=benchmark_df,
        strategy_type="trend_scalping",
        active_archetypes=archetypes_list,
        top_n=5,
        **kwargs
    )
    results = strategy.run(start_date="2022-01-01", end_date="2026-05-23")
    metrics = calculate_metrics(results['equity_curve'], results['trades'], 1_000_000.0)

    mc_pf = metrics['robustness'].get('mc_primary_score_7_plus', {}).get('pf_median', 0)
    pf = metrics['trades'].get('profit_factor', 0)
    dd = metrics['risk'].get('max_drawdown_pct', 0)
    total_trades = metrics['trades'].get('total_trades', 0)
    trade_log = metrics.get('trade_log', [])
    avg_hold = sum(t.get('hold_days', 0) for t in trade_log) / max(1, len(trade_log))

    exp_log = strategy.exposure_log
    avg_cap_dep = sum(d['capital_deployed'] for d in exp_log) / max(1, len(exp_log)) if exp_log else 0
    avg_util = (avg_cap_dep / 1_000_000.0) * 100

    # EMC shadow book diagnostics
    emc_shadow = [s for s in strategy.shadow_book if s.get('archetype') == 'EMC']
    mr_shadow   = [s for s in strategy.shadow_book if s.get('archetype') == 'MR']
    print(f"  Trades: {total_trades}")
    pf_str = f"{pf:.2f}" if isinstance(pf, (int, float)) else str(pf)
    print(f"  PF: {pf_str}")
    print(f"  MC PF: {mc_pf:.2f}")
    print(f"  Max DD: {dd:.2f}%")
    print(f"  Avg Util: {avg_util:.1f}%")
    print(f"  Avg Hold: {avg_hold:.1f}d")
    print(f"  Avg Cap: INR {avg_cap_dep:,.0f}")
    print(f"  Shadow Book (MR Score 6): {len(mr_shadow)} signals logged.")
    if emc_shadow:
        print(f"  Shadow Book (EMC Score 6): {len(emc_shadow)} signals logged.")

    return {
        'label': archetypes_label,
        'pf': pf,
        'mc_pf': mc_pf,
        'dd': dd,
        'util': avg_util,
        'trades': total_trades,
        'avg_hold': avg_hold,
        'avg_cap': avg_cap_dep,
        'trade_log': trade_log,
        'shadow_book': strategy.shadow_book
    }


def compute_overlap_and_temporal(label, res, archetype_a='MR', archetype_b='EMC'):
    """Compute same-day overlap AND temporal clustering (same-week, regime)."""
    trade_log = res['trade_log']

    # --- Same-day Overlap Matrix ---
    overlap = {f"{archetype_a} only": 0, f"{archetype_b} only": 0, f"{archetype_a} + {archetype_b}": 0}
    a_regimes = defaultdict(int)
    b_regimes = defaultdict(int)

    for t in trade_log:
        tm = t.get('trigger_matrix', {})
        a_valid = tm.get(archetype_a, 0) >= 7
        b_valid = tm.get(archetype_b, 0) >= 7
        regime = t.get('regime', 'Unknown')
        arch = t.get('archetype', archetype_a)

        if a_valid and b_valid:
            overlap[f"{archetype_a} + {archetype_b}"] += 1
        elif b_valid or arch == archetype_b:
            overlap[f"{archetype_b} only"] += 1
            b_regimes[regime] += 1
        else:
            overlap[f"{archetype_a} only"] += 1
            a_regimes[regime] += 1

    total_b = overlap[f"{archetype_b} only"] + overlap[f"{archetype_a} + {archetype_b}"]
    total_a = overlap[f"{archetype_a} only"] + overlap[f"{archetype_a} + {archetype_b}"]
    overlap_pct = (overlap[f"{archetype_a} + {archetype_b}"] / max(1, total_b)) * 100

    # --- Same-week Temporal Clustering ---
    # For each trade, find trades within +/-5 calendar days
    from datetime import datetime, timedelta
    dates = []
    archs = []
    for t in trade_log:
        try:
            d = datetime.fromisoformat(t['date'])
            dates.append(d)
            tm = t.get('trigger_matrix', {})
            archs.append(archetype_b if (tm.get(archetype_b, 0) >= 7 and tm.get(archetype_a, 0) < 7) else archetype_a)
        except Exception:
            pass

    week_cluster_count = 0
    for i, (d, arch) in enumerate(zip(dates, archs)):
        if arch == archetype_b:
            for j, (d2, arch2) in enumerate(zip(dates, archs)):
                if i != j and arch2 == archetype_a and abs((d - d2).days) <= 5:
                    week_cluster_count += 1
                    break

    print(f"\n--- {label} ---")
    print(f"{'Signal Type':<20} | {'Count':<6}")
    print("-" * 30)
    for k, v in overlap.items():
        print(f"{k:<20} | {v:<6}")
    print(f"\n  Same-day Overlap Rate : {overlap_pct:.1f}% of {archetype_b} trades co-fire with {archetype_a}")
    print(f"\nArchetype    | Bull   | Sideways   | Bear  ")
    print("-" * 45)
    for arch in sorted(env_stats.keys(), reverse=True):
        st = env_stats[arch]
        print(f"{arch:<12} | {st['Bull']:<6} | {st['Sideways']:<10} | {st['Bear']:<6}")

    return overlap, overlap_pct, week_cluster_count

def print_universe_attribution(res_dict: dict):
    print("\n" + "="*60)
    print(f"  UNIVERSE ATTRIBUTION MATRIX ({res_dict['label']})")
    print("="*60)
    
    n50_list = UNIVERSES.get("Nifty 50", [])
    next50_list = UNIVERSES.get("Next 50", [])
    midcap_list = UNIVERSES.get("Midcap 100", [])
    
    uni_stats = {
        'N50': {'trades': 0, 'profit': 0.0, 'max_cap': 0.0, 'pf': 0.0, 'gross_profit': 0.0, 'gross_loss': 0.0},
        'Next50': {'trades': 0, 'profit': 0.0, 'max_cap': 0.0, 'pf': 0.0, 'gross_profit': 0.0, 'gross_loss': 0.0},
        'Midcap': {'trades': 0, 'profit': 0.0, 'max_cap': 0.0, 'pf': 0.0, 'gross_profit': 0.0, 'gross_loss': 0.0},
        'Other': {'trades': 0, 'profit': 0.0, 'max_cap': 0.0, 'pf': 0.0, 'gross_profit': 0.0, 'gross_loss': 0.0}
    }
    
    trade_log = res_dict.get('trade_log', [])
    for t in trade_log:
        if t.get('action') != 'SELL':
            continue
            
        ticker = t['ticker']
        if ticker in n50_list:
            cat = 'N50'
        elif ticker in next50_list:
            cat = 'Next50'
        elif ticker in midcap_list:
            cat = 'Midcap'
        else:
            cat = 'Other'
            
        pnl = t.get('pnl', 0)
        uni_stats[cat]['trades'] += 1
        uni_stats[cat]['profit'] += pnl
        if pnl > 0:
            uni_stats[cat]['gross_profit'] += pnl
        else:
            uni_stats[cat]['gross_loss'] += abs(pnl)
            
    total_trades = sum(st['trades'] for st in uni_stats.values())
    if total_trades == 0:
        print("  No trades to attribute.")
        return
        
    print(f"{'Universe':<12} | {'Trades':<8} | {'% Trades':<10} | {'PF':<6}")
    print("-" * 45)
    for cat in ['N50', 'Next50', 'Midcap', 'Other']:
        st = uni_stats[cat]
        if st['trades'] == 0: continue
        
        pf = (st['gross_profit'] / st['gross_loss']) if st['gross_loss'] > 0 else float('inf')
        pf_str = f"{pf:.2f}" if pf != float('inf') else "inf"
        pct = (st['trades'] / total_trades) * 100
        print(f"{cat:<12} | {st['trades']:<8} | {pct:<9.1f}% | {pf_str:<6}")


def main():
    universe_data = load_cache()
    if "^NSEI" in universe_data:   universe_data["__BENCHMARK__"] = universe_data["^NSEI"]
    if "^INDIAVIX" in universe_data: universe_data["__VIX__"] = universe_data["^INDIAVIX"]
    benchmark_df = universe_data.get("__BENCHMARK__")

    # Filter data to only use NIFTY_200_UNIVERSE
    n200 = UNIVERSES.get("Nifty 200", [])
    filtered_universe = {k: v for k, v in universe_data.items() if k in n200 or k.startswith("__")}
    
    print(f"\nUsing Nifty 200 Universe ({len([k for k in filtered_universe if not k.startswith('__')])} stocks)")

    # ── Phase 7B: MR Only vs Shared Queue on Nifty 200 ──────────────
    res_mr = run_analysis(filtered_universe, benchmark_df, "MR Only (Nifty 200 baseline)", ["MR"])
    res_shared = run_analysis(filtered_universe, benchmark_df, "MR+EMC Shared Queue (Nifty 200)", ["MR", "EMC"])

    # ── Performance Matrix ───────────────────────────────────────────
    results = [res_mr, res_shared]
    print("\n" + "="*95)
    print(f"  PHASE 7B: NIFTY 200 EXPANSION COMPARISON")
    print("="*95)
    print(f"{'Configuration':<35} | {'Trades':<8} | {'PF':<8} | {'MC PF':<8} | {'Max DD':<8} | {'Avg Util':<8}")
    print("-" * 95)
    for r in results:
        pf_val = r['pf']
        pf_str = f"{pf_val:.2f}" if isinstance(pf_val, (int, float)) else str(pf_val)
        print(f"{r['label']:<35} | {r['trades']:<8} | {pf_str:<8} | {r['mc_pf']:<8.2f} | {r['dd']:<7.2f}% | {r['util']:<7.1f}%")

    # ── Universe Attribution ─────────────────────────────────────────
    print_universe_attribution(res_shared)

    # ── Temporal Correlation Matrix ──────────────────────────────────
    print("\n" + "="*60)
    print(f"  TEMPORAL CORRELATION: Shared Queue (Nifty 200)")
    print("="*60)
    compute_overlap_and_temporal("Shared Queue (Nifty 200)", res_shared, 'MR', 'EMC')

if __name__ == "__main__":
    main()

