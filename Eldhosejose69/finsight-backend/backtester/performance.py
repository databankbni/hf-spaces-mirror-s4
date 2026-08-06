"""
FinSight Backtesting Engine
============================
Performance Auditor: Calculates all key performance metrics
from the equity curve and trade log produced by the strategy engine.
"""

import numpy as np
import pandas as pd
import json
import random
import copy
from pathlib import Path



def run_monte_carlo(trades, iterations=1000, remove_pct=0.15, max_slip=0.005):
    if not trades:
        return {"pf_median": 0, "pf_5th": 0, "dd_median": 0, "dd_worst": 0}
    pfs = []
    dds = []
    for _ in range(iterations):
        n_trades = int(len(trades) * (1 - remove_pct))
        if n_trades <= 0: continue
        sampled = random.choices(trades, k=n_trades)
        cap = 1000000.0
        peak = cap
        max_dd = 0.0
        gross_win = 0.0
        gross_loss = 0.0
        for t in sampled:
            slip = t['value'] * random.uniform(0.001, max_slip)
            net_pnl = t['pnl'] - slip
            cap += net_pnl
            if cap > peak: peak = cap
            dd = (cap - peak) / peak
            if dd < max_dd: max_dd = dd
            if net_pnl > 0: gross_win += net_pnl
            else: gross_loss += abs(net_pnl)
        pf = gross_win / gross_loss if gross_loss > 0 else float('inf')
        if pf != float('inf'):
            pfs.append(pf)
        dds.append(max_dd)
    if not pfs: return {"pf_median": 0, "pf_5th": 0, "dd_median": 0, "dd_worst": 0}



    return {
        "pf_median": round(float(np.median(pfs)), 2),
        "pf_5th": round(float(np.percentile(pfs, 5)), 2),
        "dd_median": round(float(np.median(dds) * 100), 2),
        "dd_worst": round(float(np.min(dds) * 100), 2)
    }

def calculate_metrics(
    equity_curve: list[dict],
    trades: list[dict],
    initial_capital: float = 1_000_000.0,
    risk_free_rate_annual: float = 0.065  # India 10Y bond rate ~6.5%
) -> dict:
    """
    Computes a comprehensive set of performance metrics.
    
    Args:
        equity_curve: List of {date, portfolio_value, benchmark_value, regime}
        trades:       List of all virtual trades executed
        initial_capital: Starting capital
        risk_free_rate_annual: Annualized risk-free rate for Sharpe calculation
    
    Returns:
        A dict of all metrics, ready for JSON export and display.
    """
    if not equity_curve:
        return {"error": "No equity curve data"}


    df = pd.DataFrame(equity_curve)
    df['date'] = pd.to_datetime(df['date'])
    df = df.set_index('date').sort_index()

    # ── Daily Returns ─────────────────────────────────────────────────────────
    df['portfolio_return'] = df['portfolio_value'].pct_change().fillna(0)
    df['benchmark_return'] = df['benchmark_value'].pct_change().fillna(0)

    # ── Core Return Metrics ───────────────────────────────────────────────────
    final_value = df['portfolio_value'].iloc[-1]
    benchmark_final = df['benchmark_value'].iloc[-1]

    total_return_pct = ((final_value - initial_capital) / initial_capital) * 100
    benchmark_return_pct = ((benchmark_final - initial_capital) / initial_capital) * 100
    alpha = total_return_pct - benchmark_return_pct

    n_days = len(df)
    n_years = n_days / 252  # Trading days per year
    cagr = ((final_value / initial_capital) ** (1 / n_years) - 1) * 100 if n_years > 0 else 0

    # ── Sharpe Ratio ─────────────────────────────────────────────────────────
    daily_rfr = risk_free_rate_annual / 252
    excess_returns = df['portfolio_return'] - daily_rfr
    sharpe = (excess_returns.mean() / excess_returns.std()) * np.sqrt(252) if excess_returns.std() > 0 else 0

    # ── Max Drawdown ──────────────────────────────────────────────────────────
    rolling_max = df['portfolio_value'].cummax()
    drawdown = (df['portfolio_value'] - rolling_max) / rolling_max
    max_drawdown = drawdown.min() * 100

    # ── Benchmark Drawdown ────────────────────────────────────────────────────
    bm_rolling_max = df['benchmark_value'].cummax()
    bm_drawdown = (df['benchmark_value'] - bm_rolling_max) / bm_rolling_max
    bm_max_drawdown = bm_drawdown.min() * 100

    # ── Win Rate from Trade Log ───────────────────────────────────────────────
    sell_trades = [t for t in trades if t['action'] in ['SELL', 'SELL_PARTIAL'] and 'pnl' in t]
    
    # Map each sell trade's date to the regime active on that day
    for t in sell_trades:
        trade_date = pd.to_datetime(t['date']).normalize()
        if trade_date in df.index:
            t['regime'] = df.loc[trade_date, 'regime']
        else:
            t['regime'] = 'Unknown'

    win_rate = 0
    avg_win = 0
    avg_loss = 0
    total_pnl = 0
    profit_factor = 0

    if sell_trades:
        wins  = [t['pnl'] for t in sell_trades if t['pnl'] > 0]
        losses = [t['pnl'] for t in sell_trades if t['pnl'] <= 0]
        win_rate = len(wins) / len(sell_trades) * 100
        avg_win  = np.mean(wins)  if wins   else 0
        avg_loss = np.mean(losses) if losses else 0
        total_pnl = sum(t['pnl'] for t in sell_trades)
        gross_profit = sum(wins)
        gross_loss   = abs(sum(losses))
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')

    # ── Volatility ────────────────────────────────────────────────────────────
    annual_vol = df['portfolio_return'].std() * np.sqrt(252) * 100
    bm_annual_vol = df['benchmark_return'].std() * np.sqrt(252) * 100

    # ── Regime Breakdown ──────────────────────────────────────────────────────
    regime_counts = df['regime'].value_counts().to_dict()

    # ── Regime-specific stats ─────────────────────────────────────────────────
    regime_metrics = {}
    for regime in ['Bull', 'Sideways', 'Bear']:
        regime_df = df[df['regime'] == regime]
        r_trades = [t for t in sell_trades if t.get('regime') == regime]
        
        if not regime_df.empty:
            r_port_ret = (regime_df['portfolio_return'] + 1).prod() - 1
            r_bench_ret = (regime_df['benchmark_return'] + 1).prod() - 1
            
            r_wins = [t['pnl'] for t in r_trades if t['pnl'] > 0]
            r_win_rate = (len(r_wins) / len(r_trades) * 100) if r_trades else 0.0
            
            regime_metrics[regime] = {
                "days": len(regime_df),
                "portfolio_return_pct": round(r_port_ret * 100, 2),
                "benchmark_return_pct": round(r_bench_ret * 100, 2),
                "closed_trades": len(r_trades),
                "win_rate_pct": round(r_win_rate, 1)
            }
        else:
            regime_metrics[regime] = {
                "days": 0,
                "portfolio_return_pct": 0.0,
                "benchmark_return_pct": 0.0,
                "closed_trades": 0,
                "win_rate_pct": 0.0
            }

    # ── Year-by-Year Breakdown ────────────────────────────────────────────────
    df['year'] = df.index.year
    years = sorted(df['year'].unique())
    year_metrics = {}
    for yr in years:
        yr_df = df[df['year'] == yr]
        yr_trades = [t for t in sell_trades if pd.to_datetime(t['date']).year == yr]
        
        yr_port_ret = (yr_df['portfolio_return'] + 1).prod() - 1
        yr_bench_ret = (yr_df['benchmark_return'] + 1).prod() - 1
        
        # Sharpe
        yr_excess = yr_df['portfolio_return'] - daily_rfr
        yr_sharpe = (yr_excess.mean() / yr_excess.std()) * np.sqrt(252) if yr_excess.std() > 0 else 0
        
        # Drawdown
        yr_rolling_max = yr_df['portfolio_value'].cummax()
        yr_drawdown = (yr_df['portfolio_value'] - yr_rolling_max) / yr_rolling_max
        yr_max_dd = yr_drawdown.min() * 100
        
        # Win rate
        yr_wins = [t['pnl'] for t in yr_trades if t['pnl'] > 0]
        yr_win_rate = (len(yr_wins) / len(yr_trades) * 100) if yr_trades else 0.0
        
        year_metrics[str(yr)] = {
            "portfolio_return_pct": round(yr_port_ret * 100, 2),
            "benchmark_return_pct": round(yr_bench_ret * 100, 2),
            "sharpe_ratio": round(yr_sharpe, 3),
            "max_drawdown_pct": round(yr_max_dd, 2),
            "closed_trades": len(yr_trades),
            "win_rate_pct": round(yr_win_rate, 1)
        }

    # ── Sector Breakdown ──────────────────────────────────────────────────────
    sector_metrics = {}
    for t in sell_trades:
        sec = t.get('sector', 'Unknown')
        if sec not in sector_metrics:
            sector_metrics[sec] = {'wins': [], 'losses': []}
        if t['pnl'] > 0:
            sector_metrics[sec]['wins'].append(t['pnl'])
        else:
            sector_metrics[sec]['losses'].append(t['pnl'])

    for sec, data in sector_metrics.items():
        w = data['wins']
        l = data['losses']
        gross_profit = sum(w)
        gross_loss = abs(sum(l))
        pf = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        win_rate = (len(w) / (len(w) + len(l))) * 100 if (len(w) + len(l)) > 0 else 0
        sector_metrics[sec] = {
            'trades': len(w) + len(l),
            'win_rate_pct': round(win_rate, 1),
            'profit_factor': round(pf, 2) if pf != float('inf') else "INF"
        }

    # ── Holding Duration Breakdown ────────────────────────────────────────────
    duration_metrics = {}
    for t in sell_trades:
        days = t.get('hold_days', 0)
        bucket = "0-2 Days" if days <= 2 else "3-5 Days" if days <= 5 else "6-10 Days" if days <= 10 else ">10 Days"
        if bucket not in duration_metrics:
            duration_metrics[bucket] = {'wins': [], 'losses': []}
        if t['pnl'] > 0:
            duration_metrics[bucket]['wins'].append(t['pnl'])
        else:
            duration_metrics[bucket]['losses'].append(t['pnl'])

    for bkt, data in duration_metrics.items():
        w = data['wins']
        l = data['losses']
        gross_profit = sum(w)
        gross_loss = abs(sum(l))
        pf = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        win_rate = (len(w) / (len(w) + len(l))) * 100 if (len(w) + len(l)) > 0 else 0
        duration_metrics[bkt] = {
            'trades': len(w) + len(l),
            'win_rate_pct': round(win_rate, 1),
            'profit_factor': round(pf, 2) if pf != float('inf') else "INF"
        }

    # ── Entry Score Breakdown ─────────────────────────────────────────────────
    score_metrics = {}
    for t in sell_trades:
        score = str(t.get('entry_score', 'Unknown'))
        if score not in score_metrics:
            score_metrics[score] = {'wins': [], 'losses': []}
        if t['pnl'] > 0:
            score_metrics[score]['wins'].append(t['pnl'])
        else:
            score_metrics[score]['losses'].append(t['pnl'])

    for sc, data in score_metrics.items():
        w = data['wins']
        l = data['losses']
        gross_profit = sum(w)
        gross_loss = abs(sum(l))
        pf = gross_profit / gross_loss if gross_loss > 0 else float('inf')
        win_rate = (len(w) / (len(w) + len(l))) * 100 if (len(w) + len(l)) > 0 else 0

        score_metrics[sc] = {
            'trades': len(w) + len(l),
            'win_rate_pct': round(win_rate, 1),
            'profit_factor': round(pf, 2) if pf != float('inf') else "INF",
            'avg_pnl': round(np.mean(w + l), 2) if (w + l) else 0
        }



    # ── Trade Dependency Analysis ─────────────────────────────────────────────
    sorted_trades = sorted(sell_trades, key=lambda x: x['pnl'], reverse=True)
    gross_profit_total = sum(t['pnl'] for t in sell_trades if t['pnl'] > 0)
    top_3_pct = (sum(t['pnl'] for t in sorted_trades[:3] if t['pnl'] > 0) / gross_profit_total * 100) if gross_profit_total > 0 else 0
    top_5_pct = (sum(t['pnl'] for t in sorted_trades[:5] if t['pnl'] > 0) / gross_profit_total * 100) if gross_profit_total > 0 else 0

    # ── Best / Worst Day ──────────────────────────────────────────────────────
    best_day  = df['portfolio_return'].max() * 100
    worst_day = df['portfolio_return'].min() * 100


    robustness = {
        "dependency_top3_pct": round(top_3_pct, 1),
        "dependency_top5_pct": round(top_5_pct, 1),
        "mc_primary_score_7_plus": run_monte_carlo([t for t in sell_trades if int(t.get('entry_score', 0)) >= 7]),
        "mc_score_5": run_monte_carlo([t for t in sell_trades if int(t.get('entry_score', 0)) == 5]),
        "mc_score_6": run_monte_carlo([t for t in sell_trades if int(t.get('entry_score', 0)) == 6]),
        "mc_score_7": run_monte_carlo([t for t in sell_trades if int(t.get('entry_score', 0)) == 7]),
        "mc_score_8": run_monte_carlo([t for t in sell_trades if int(t.get('entry_score', 0)) == 8])
    }

    return {
        "summary": {
            "initial_capital":        round(initial_capital, 2),
            "final_value":            round(final_value, 2),
            "total_return_pct":       round(total_return_pct, 2),
            "benchmark_return_pct":   round(benchmark_return_pct, 2),
            "alpha_pct":              round(alpha, 2),
            "cagr_pct":               round(cagr, 2),
            "n_trading_days":         n_days,
            "n_years":                round(n_years, 2),
        },
        "risk": {
            "sharpe_ratio":           round(sharpe, 3),
            "max_drawdown_pct":       round(max_drawdown, 2),
            "benchmark_max_drawdown": round(bm_max_drawdown, 2),
            "annual_volatility_pct":  round(annual_vol, 2),
            "benchmark_volatility":   round(bm_annual_vol, 2),
            "best_day_pct":           round(best_day, 2),
            "worst_day_pct":          round(worst_day, 2),
        },
        "trades": {
            "total_trades":           len(trades),
            "closed_positions":       len(sell_trades),
            "win_rate_pct":           round(win_rate, 1),
            "avg_win_inr":            round(avg_win, 2),
            "avg_loss_inr":           round(avg_loss, 2),
            "total_pnl_inr":          round(total_pnl, 2),
            "profit_factor":          round(profit_factor, 3) if profit_factor != float('inf') else "INF",
        },
        "regime_days": regime_counts,
        "regime_metrics": regime_metrics,
        "sector_metrics": sector_metrics,
        "duration_metrics": duration_metrics,
        "score_metrics": score_metrics,
        "robustness": robustness,
        "annual_metrics": year_metrics,
        "equity_curve": equity_curve,  # Full time-series for charting
        "trade_log": trades
    }


def print_report(metrics: dict):
    """Prints a formatted report to the terminal."""
    s = metrics.get("summary", {})
    r = metrics.get("risk", {})
    t = metrics.get("trades", {})

    print("\n" + "="*60)
    print("  FinSight AI Backtest -- Performance Report")
    print("="*60)

    # WARNING DISCLOSURE
    print("\n  [WARNING] SURVIVORSHIP BIAS DISCLAIMER")
    print("  This backtest utilizes the historical price history of the current")
    print("  index constituents. Stocks removed from Nifty 50 historically (e.g.")
    print("  Yes Bank, Zee, Shree Cement) are not simulated, which may introduce")
    print("  an optimistic survivorship bias to long-term historical returns.")

    print(f"\n  {'RETURNS':-<55}")
    print(f"  Initial Capital     :  INR {s['initial_capital']:>14,.0f}")
    print(f"  Final Value         :  INR {s['final_value']:>14,.0f}")
    print(f"  Total Return        :  {s['total_return_pct']:>+.2f}%")
    print(f"  Benchmark Return    :  {s['benchmark_return_pct']:>+.2f}%")
    alpha = s['alpha_pct']
    alpha_label = "OUTPERFORMED" if alpha > 0 else "UNDERPERFORMED"
    alpha_str = f"{alpha:>+.2f}% [{alpha_label}]"
    print(f"  Alpha (vs Nifty 50) :  {alpha_str}")
    print(f"  CAGR                :  {s['cagr_pct']:>+.2f}%  over {s['n_years']:.1f} years")

    print(f"\n  {'RISK METRICS':-<55}")
    print(f"  Sharpe Ratio        :  {r['sharpe_ratio']:.3f}")
    print(f"  Max Drawdown        :  {r['max_drawdown_pct']:.2f}%")
    print(f"  Annual Volatility   :  {r['annual_volatility_pct']:.2f}%")
    print(f"  Best Day            :  {r['best_day_pct']:>+.2f}%")
    print(f"  Worst Day           :  {r['worst_day_pct']:>+.2f}%")

    print(f"\n  {'TRADE STATISTICS':-<55}")
    print(f"  Total Trades        :  {t['total_trades']}")
    print(f"  Closed Positions    :  {t['closed_positions']}")
    print(f"  Win Rate            :  {t['win_rate_pct']:.1f}%")
    print(f"  Profit Factor       :  {t['profit_factor']}")
    print(f"  Total Realized P&L  :  INR {t['total_pnl_inr']:>12,.0f}")

    print(f"\n  {'REGIME PERFORMANCE SEGMENTATION':-<55}")
    print(f"  {'Regime':<12} | {'Days':<5} | {'Port Ret':<10} | {'Bench Ret':<10} | {'Trades':<6} | {'Win Rate':<8}")
    print(f"  {'-'*75}")
    for regime in ['Bull', 'Sideways', 'Bear']:
        m = metrics.get("regime_metrics", {}).get(regime, {})
        if m:
            print(f"  {regime:<12} | {m['days']:<5} | {m['portfolio_return_pct']:>+9.2f}% | {m['benchmark_return_pct']:>+9.2f}% | {m['closed_trades']:<6} | {m['win_rate_pct']:>7.1f}%")

    print(f"\n  {'YEAR-BY-YEAR PERFORMANCE':-<55}")
    print(f"  {'Year':<6} | {'Port Ret':<10} | {'Bench Ret':<10} | {'Sharpe':<8} | {'Max DD':<8} | {'Win Rate':<8}")
    print(f"  {'-'*65}")
    for yr, m in sorted(metrics.get("annual_metrics", {}).items()):
        print(f"  {yr:<6} | {m['portfolio_return_pct']:>+9.2f}% | {m['benchmark_return_pct']:>+9.2f}% | {m['sharpe_ratio']:>8.3f} | {m['max_drawdown_pct']:>7.2f}% | {m['win_rate_pct']:>7.1f}%")

    print(f"\n  {'SECTOR PERFORMANCE SEGMENTATION':-<55}")
    print(f"  {'Sector':<20} | {'Trades':<6} | {'Win Rate':<8} | {'Profit Factor':<12}")
    print(f"  {'-'*65}")
    for sec, m in sorted(metrics.get("sector_metrics", {}).items(), key=lambda x: x[1]['trades'], reverse=True):
        print(f"  {sec:<20} | {m['trades']:<6} | {m['win_rate_pct']:>7.1f}% | {m['profit_factor']}")

    print(f"\n  {'HOLDING DURATION SEGMENTATION':-<55}")
    print(f"  {'Duration':<15} | {'Trades':<6} | {'Win Rate':<8} | {'Profit Factor':<12}")
    print(f"  {'-'*55}")
    for bkt, m in sorted(metrics.get("duration_metrics", {}).items()):
        print(f"  {bkt:<15} | {m['trades']:<6} | {m['win_rate_pct']:>7.1f}% | {m['profit_factor']}")

    print(f"\n  {'ENTRY SCORE EXPECTANCY & DECAY':-<55}")
    print(f"  {'Score':<15} | {'Trades':<6} | {'Win Rate':<8} | {'Profit Factor':<12} | {'Avg PnL':<10}")
    print(f"  {'-'*65}")
    for sc, m in sorted(metrics.get("score_metrics", {}).items(), key=lambda x: str(x[0]), reverse=True):
        print(f"  {sc:<15} | {m['trades']:<6} | {m['win_rate_pct']:>7.1f}% | {m['profit_factor']:<12} | {m['avg_pnl']}")

    rob = metrics.get("robustness", {})
    print(f"\n  {'ROBUSTNESS & DEPENDENCY ANALYSIS':-<55}")
    print(f"  Top 3 Trades Profit Contribution: {rob.get('dependency_top3_pct', 0)}%")
    print(f"  Top 5 Trades Profit Contribution: {rob.get('dependency_top5_pct', 0)}%")
    print(f"\n  {'MONTE CARLO SIMULATION (Bootstrap w/ 15% Removal & Slippage)':-<60}")
    print(f"  {'Bucket':<15} | {'Median PF':<10} | {'5th% PF':<10} | {'Median DD':<10} | {'Worst DD':<10}")
    print(f"  {'-'*70}")
    
    mc_7_plus = rob.get("mc_primary_score_7_plus", {})
    if mc_7_plus:
        print(f"  {'Primary (>=7)':<15} | {mc_7_plus.get('pf_median', 0):<10} | {mc_7_plus.get('pf_5th', 0):<10} | {mc_7_plus.get('dd_median', 0):<9}% | {mc_7_plus.get('dd_worst', 0):<9}%")
    
    for score in [8, 7, 6, 5]:
        mc = rob.get(f"mc_score_{score}", {})
        if mc:
            print(f"  {f'Score {score}':<15} | {mc.get('pf_median', 0):<10} | {mc.get('pf_5th', 0):<10} | {mc.get('dd_median', 0):<9}% | {mc.get('dd_worst', 0):<9}%")

    print("\n" + "="*60 + "\n")


def save_results(metrics: dict, output_path: Path):
    """Saves the full results to a JSON file for frontend consumption."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f"  Results saved to: {output_path}")
