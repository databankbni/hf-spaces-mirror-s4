import os
import sys
import json
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.orb_lab_engine import orb_lab_engine
from services.zerodha_charges import zerodha_calculator

# Override ticker list for fast instant execution
orb_lab_engine.nifty50_tickers = [
    "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS", 
    "SBIN.NS", "BHARTIARTL.NS", "LT.NS", "TATAMOTORS.NS", "WIPRO.NS"
]
orb_lab_engine.nifty200_tickers = orb_lab_engine.nifty50_tickers

def run_counterfactual_cost_filter():
    print("=== TASK 2: COUNTERFACTUAL COST/TARGET FILTER SENSITIVITY ANALYSIS ===")
    
    backtest_res = orb_lab_engine.run_backtest(
        capital=200000.0,
        risk_per_trade=0.0025,
        rvol_threshold=1.5,
        min_score=6,
        rr_target=2.0,
        slippage_pct=0.0005,
        universe_choice="Nifty 50"
    )

    candidates = backtest_res.get("candidates", [])
    traded_candidates = [c for c in candidates if c.get("decision") == "TRADED"]

    thresholds = [
        ("No Filter (Baseline)", 1.0),
        ("Cost/Target <= 33%", 0.333),
        ("Cost/Target <= 25%", 0.250),
        ("Cost/Target <= 20%", 0.200),
        ("Cost/Target <= 15%", 0.150),
        ("Cost/Target <= 10%", 0.100),
    ]

    results_table = []

    for label, max_cost_ratio in thresholds:
        filtered_trades = []
        charges_saved = 0.0

        for c in traded_candidates:
            entry = c["entry"]
            sl = c["sl"]
            shares = c["shares"]
            risk_per_share = max(entry - sl, entry * 0.005)
            target = entry + (2.0 * risk_per_share)

            z_charges = zerodha_calculator.calculate_charges(entry, target, shares)["total_charges"]
            target_gross_gain = (target - entry) * shares
            cost_target_ratio = z_charges / max(0.01, target_gross_gain)

            if cost_target_ratio <= max_cost_ratio:
                filtered_trades.append(c)
            else:
                charges_saved += z_charges

        trade_count = len(filtered_trades)
        if trade_count == 0:
            results_table.append({
                "filter": label,
                "trades": 0,
                "net_pf": 0.0,
                "net_expectancy_r": 0.0,
                "net_return_pct": 0.0,
                "max_dd_pct": 0.0,
                "charges_saved": round(charges_saved, 2)
            })
            continue

        net_pnls = []
        r_multiples = []
        gross_gains = []
        gross_losses = []

        for c in filtered_trades:
            sim = c["trade_sim"]
            r_val = sim["result_r"]
            entry = c["entry"]
            shares = c["shares"]
            sl = c["sl"]
            risk_amt = (entry - sl) * shares

            gross_pnl = r_val * risk_amt
            z_c = zerodha_calculator.calculate_charges(entry, max(1.0, entry + (r_val * (entry - sl))), shares)["total_charges"]
            net_pnl = gross_pnl - z_c

            net_pnls.append(net_pnl)
            r_multiples.append(r_val)

            if net_pnl > 0:
                gross_gains.append(net_pnl)
            else:
                gross_losses.append(abs(net_pnl))

        sum_gains = sum(gross_gains)
        sum_losses = sum(gross_losses)
        pf = sum_gains / max(0.01, sum_losses)

        avg_expectancy_r = np.mean(r_multiples) if r_multiples else 0.0
        tot_net_pnl = sum(net_pnls)
        net_return_pct = (tot_net_pnl / 200000.0) * 100.0

        cum_pnl = np.cumsum(net_pnls)
        peak = np.maximum.accumulate(cum_pnl)
        dd = (peak - cum_pnl) / 200000.0 * 100.0
        max_dd = np.max(dd) if len(dd) > 0 else 0.0

        results_table.append({
            "filter": label,
            "trades": trade_count,
            "net_pf": round(pf, 2),
            "net_expectancy_r": round(avg_expectancy_r, 2),
            "net_return_pct": round(net_return_pct, 2),
            "max_dd_pct": round(max_dd, 2),
            "charges_saved": round(charges_saved, 2)
        })

    print(json.dumps(results_table, indent=2))
    return results_table


def run_capital_scale_sensitivity():
    print("\n=== TASK 3: CAPITAL SCALE SENSITIVITY ANALYSIS ===")
    
    capital_levels = [20000.0, 50000.0, 100000.0, 200000.0, 500000.0]
    scale_table = []

    for cap in capital_levels:
        res = orb_lab_engine.run_backtest(
            capital=cap,
            risk_per_trade=0.0025,
            rvol_threshold=1.5,
            min_score=6,
            rr_target=2.0,
            slippage_pct=0.0005,
            universe_choice="Nifty 50"
        )
        
        candidates = [c for c in res.get("candidates", []) if c.get("decision") == "TRADED"]
        total_trades = len(candidates)

        tot_gross_pnl = 0.0
        tot_charges = 0.0
        tot_net_pnl = 0.0

        for c in candidates:
            sim = c["trade_sim"]
            r_val = sim["result_r"]
            entry = c["entry"]
            sl = c["sl"]
            risk_per_share = max(entry - sl, entry * 0.005)
            
            qty_risk = int((cap * 0.0025) // risk_per_share)
            qty_cap = int((cap * 0.70) // entry)
            shares = max(1, min(qty_risk, qty_cap))

            gross_pnl = r_val * (risk_per_share * shares)
            exit_price = entry + (r_val * risk_per_share)
            z_c = zerodha_calculator.calculate_charges(entry, max(1.0, exit_price), shares)["total_charges"]

            tot_gross_pnl += gross_pnl
            tot_charges += z_c
            tot_net_pnl += (gross_pnl - z_c)

        sessions_count = max(1, res["trading_days_stats"]["active_trading_days"])
        avg_charges_per_session = tot_charges / sessions_count
        charges_pct_of_capital = (avg_charges_per_session / cap) * 100.0
        charges_pct_of_gross_expectancy = (tot_charges / max(0.01, tot_gross_pnl)) * 100.0 if tot_gross_pnl > 0 else 100.0

        net_pf = res["summary"]["profit_factor"]
        net_return_pct = (tot_net_pnl / cap) * 100.0

        scale_table.append({
            "capital_label": f"₹{int(cap):,}",
            "capital": cap,
            "total_trades": total_trades,
            "tot_gross_pnl": round(tot_gross_pnl, 2),
            "tot_charges": round(tot_charges, 2),
            "tot_net_pnl": round(tot_net_pnl, 2),
            "charges_pct_capital_per_session": round(charges_pct_of_capital, 3),
            "charges_pct_gross_expectancy": round(charges_pct_of_gross_expectancy, 1),
            "net_pf": net_pf,
            "net_return_pct": round(net_return_pct, 2)
        })

    print(json.dumps(scale_table, indent=2))
    return scale_table

if __name__ == '__main__':
    run_counterfactual_cost_filter()
    run_capital_scale_sensitivity()
