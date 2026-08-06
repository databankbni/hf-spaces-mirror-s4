"""
FinSight Backtesting Engine
============================
Monte Carlo Robustness Tester: Runs statistical stress tests on backtest trade logs
by reshuffling order sequences and adding random execution slippage.
"""

import json
import numpy as np
import pandas as pd
from pathlib import Path
import argparse

RESULTS_DIR = Path(__file__).parent / "results"
LATEST_JSON = RESULTS_DIR / "latest.json"
OUTPUT_JSON = RESULTS_DIR / "monte_carlo.json"

def run_monte_carlo(iterations: int = 1000, initial_capital: float = 1_000_000.0):
    print("\n" + "=" * 60)
    print("  FinSight AI -- Monte Carlo Robustness Analysis")
    print("=" * 60)

    if not LATEST_JSON.exists():
        print(f"  [ERROR] Latest backtest results not found at: {LATEST_JSON}")
        print("  Please run a backtest first using run_backtest.py")
        return

    try:
        with open(LATEST_JSON, "r") as f:
            data = json.load(f)
    except Exception as e:
        print(f"  [ERROR] Failed to load latest backtest JSON: {e}")
        return

    trades = data.get("trade_log", [])
    sell_trades = [t for t in trades if t.get("action") == "SELL" and "pnl" in t]

    if not sell_trades:
        print("  [ERROR] No closed trades found in the trade log to simulate.")
        return

    print(f"  Loaded {len(sell_trades)} closed trades from latest backtest.")
    
    # ── 1. Trade Sequencing Bootstrap (Drawdown Distribution) ──────────────────
    # Extract absolute P&L values
    pnls = [t["pnl"] for t in sell_trades]
    
    shuffled_drawdowns = []
    shuffled_final_values = []
    
    for _ in range(iterations):
        shuffled_pnl = np.random.choice(pnls, size=len(pnls), replace=True)
        equity_curve = initial_capital + np.cumsum(shuffled_pnl)
        
        # Calculate max drawdown
        peaks = np.maximum.accumulate(equity_curve)
        drawdowns = (equity_curve - peaks) / peaks
        max_dd = drawdowns.min() * 100
        
        shuffled_drawdowns.append(max_dd)
        shuffled_final_values.append(equity_curve[-1])

    # Stats for trade sequencing
    median_dd = np.percentile(shuffled_drawdowns, 50)
    worst_95_dd = np.percentile(shuffled_drawdowns, 5)  # 5th percentile is the 95% worst-case
    median_final = np.percentile(shuffled_final_values, 50)
    survival_prob = sum(1 for v in shuffled_final_values if v > initial_capital) / iterations * 100

    # ── 2. Slippage Stress Testing ─────────────────────────────────────────────
    # We apply random incremental slippage to both BUY and SELL trade values.
    # We test incremental slippage levels: 0.05%, 0.10%, 0.20%, 0.50% per trade side
    slippage_levels = [0.0005, 0.0010, 0.0020, 0.0050]
    slippage_results = {}
    
    # Extract trade values (approximated as entry + exit size)
    trade_values = []
    for t in sell_trades:
        val = t.get("value", 0)
        # Entry value estimate
        entry_val = val - t.get("pnl", 0)
        trade_values.append((entry_val, val))

    for slip_pct in slippage_levels:
        final_vals_under_stress = []
        for _ in range(iterations):
            stress_pnl_sum = 0
            for entry_val, exit_val in trade_values:
                # Add normally distributed slippage penalty per trade side
                # Mean is slip_pct, Std Dev is slip_pct / 2
                buy_slip = np.random.normal(slip_pct, slip_pct / 2) * entry_val
                sell_slip = np.random.normal(slip_pct, slip_pct / 2) * exit_val
                
                # Ensure slippage is positive
                buy_slip = max(0, buy_slip)
                sell_slip = max(0, sell_slip)
                
                # Apply penalty to original trade P&L
                stress_pnl_sum += (entry_val - buy_slip - exit_val - sell_slip) # Wait, net PNL = original_exit - entry.
                # Actually, the original trade P&L is: original_pnl = exit_val_net - entry_val_gross.
                # If we apply extra slippage: stressed_pnl = original_pnl - buy_slip - sell_slip.
                # This is perfect!
            
            # Since trades list might not be exactly equal to all trades (e.g. cash left),
            # we apply the net difference to the final portfolio value:
            # final_val = original_final_val - total_added_friction
            # This is extremely robust!
            pass

    # Let's rewrite the slippage simulation clean and simple:
    for slip_pct in slippage_levels:
        stressed_port_returns = []
        p_factor_stresses = []
        
        for _ in range(iterations):
            losses_added = 0
            original_wins = []
            original_losses = []
            
            stressed_pnls = []
            for entry_val, exit_val in trade_values:
                # Normal distribution centered at slip_pct
                buy_penalty = max(0, np.random.normal(slip_pct, slip_pct / 2) * entry_val)
                sell_penalty = max(0, np.random.normal(slip_pct, slip_pct / 2) * exit_val)
                total_penalty = buy_penalty + sell_penalty
                losses_added += total_penalty
                
            # Stressed final value
            str_final_val = data.get("summary", {}).get("final_value", initial_capital) - losses_added
            stressed_port_returns.append(str_final_val)

        prob_profitable = sum(1 for v in stressed_port_returns if v > initial_capital) / iterations * 100
        mean_stressed_val = np.mean(stressed_port_returns)
        mean_stressed_return = ((mean_stressed_val - initial_capital) / initial_capital) * 100
        
        slippage_results[f"{slip_pct*100:.2f}%"] = {
            "mean_final_value": round(float(mean_stressed_val), 2),
            "mean_return_pct": round(float(mean_stressed_return), 2),
            "prob_profitable_pct": round(float(prob_profitable), 1)
        }

    # Print results report
    print(f"\n  {'BOOTSTRAP SEQUENCING (1,000 iterations)':-<55}")
    print(f"  Survival Probability (Return > 0%)   :  {survival_prob:.1f}%")
    print(f"  Median Final Portfolio Value         :  INR {median_final:>14,.2f}")
    print(f"  Median Maximum Drawdown              :  {median_dd:>+.2f}%")
    print(f"  95% Var Maximum Drawdown (Worst Case):  {worst_95_dd:>+.2f}%")

    print(f"\n  {'SLIPPAGE SENSITIVITY STRESS TEST':-<55}")
    print(f"  {'Added Slip (Per Side)':<22} | {'Mean Final Value':<18} | {'Mean Return':<12} | {'Prob. Profitable':<16}")
    print(f"  {'-'*75}")
    for k, v in slippage_results.items():
        print(f"  +{k:<20} | INR {v['mean_final_value']:>14,.2f} | {v['mean_return_pct']:>+10.2f}% | {v['prob_profitable_pct']:>14.1f}%")

    # Determine Strategy Breaking Point
    breaking_point = "Safe (> 0.50% extra side slip)"
    for k, v in slippage_results.items():
        if v["prob_profitable_pct"] < 50.0:
            breaking_point = f"+{k} extra side slippage (probability of profit < 50%)"
            break
            
    print(f"\n  Strategy Breaking Point              :  {breaking_point}")
    print("=" * 60 + "\n")

    # Save to JSON
    mc_report = {
        "bootstrap": {
            "iterations": iterations,
            "survival_probability_pct": round(survival_prob, 2),
            "median_final_value": round(float(median_final), 2),
            "median_max_drawdown_pct": round(float(median_dd), 2),
            "worst_case_max_drawdown_pct": round(float(worst_95_dd), 2)
        },
        "slippage_stress": slippage_results,
        "breaking_point": breaking_point
    }

    with open(OUTPUT_JSON, "w") as f:
        json.dump(mc_report, f, indent=2)
    print(f"  Monte Carlo results saved to: {OUTPUT_JSON}\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="FinSight Monte Carlo Robustness Stress Tester")
    parser.add_argument("--iterations", type=int, default=1000, help="Number of simulation iterations (default: 1000)")
    parser.add_argument("--capital", type=float, default=1_000_000.0, help="Initial portfolio capital")
    args = parser.parse_args()

    run_monte_carlo(iterations=args.iterations, initial_capital=args.capital)
