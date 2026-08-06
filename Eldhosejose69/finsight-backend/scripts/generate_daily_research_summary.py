import os
import sys
import json
import sqlite3
from datetime import datetime, timezone

backend_dir = r"d:\Antigravity\Stock Mobile\FinSight\backend"
sys.path.insert(0, backend_dir)
from services.trade_diagnostics_service import trade_diagnostics_service

def generate_summary_report():
    diagnostics = trade_diagnostics_service.get_all_diagnostics()
    if not diagnostics:
        print("No trade diagnostics records found.")
        return

    # Find Best and Worst trades by Net PnL
    best_trade = max(diagnostics, key=lambda x: x.get("net_pnl", 0.0))
    worst_trade = min(diagnostics, key=lambda x: x.get("net_pnl", 0.0))

    # Largest Opportunity Missed (highest opportunity_cost_r)
    largest_opp_missed = max(diagnostics, key=lambda x: x.get("opportunity_cost_r", 0.0))

    # Largest Fee Drag (lowest profit_charge_ratio among trades with gross_pnl > 0)
    winning_trades = [d for d in diagnostics if d.get("gross_pnl", 0.0) > 0]
    largest_fee_drag = min(winning_trades, key=lambda x: x.get("profit_charge_ratio", 999.0)) if winning_trades else None

    # Exit Efficiency
    highest_exit_eff = max(diagnostics, key=lambda x: x.get("exit_efficiency", 0.0))
    lowest_exit_eff = min(diagnostics, key=lambda x: x.get("exit_efficiency", 0.0))

    # Averages
    avg_profit_charge_ratio = round(sum(d.get("profit_charge_ratio", 0.0) for d in diagnostics) / len(diagnostics), 2)
    avg_holding_time = round(sum(d.get("holding_minutes", 0.0) for d in diagnostics) / len(diagnostics), 2)
    avg_mfe = round(sum(d.get("mfe_r", 0.0) for d in diagnostics) / len(diagnostics), 2)
    avg_mae = round(sum(d.get("mae_r", 0.0) for d in diagnostics) / len(diagnostics), 2)

    # Most common exit reason
    exit_reasons = [d.get("exit_reason") for d in diagnostics if d.get("exit_reason")]
    most_common_exit_reason = max(set(exit_reasons), key=exit_reasons.count) if exit_reasons else "N/A"

    # Momentum metrics for winners (+0.5R and +1.0R time)
    winners_with_05r = [d.get("time_to_05r") for d in winning_trades if d.get("time_to_05r") is not None]
    avg_time_to_05r = round(sum(winners_with_05r) / len(winners_with_05r), 2) if winners_with_05r else "N/A"

    winners_with_1r = [d.get("time_to_1r") for d in winning_trades if d.get("time_to_1r") is not None]
    avg_time_to_1r = round(sum(winners_with_1r) / len(winners_with_1r), 2) if winners_with_1r else "N/A"

    report_md = f"""# 📈 Daily Research Journal & Diagnostic Summary
**Generated At:** {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")}  
**Total Analyzed Trades:** {len(diagnostics)}

---

## 🏆 Key Trade Benchmarks

- **Today's Best Trade:** `{best_trade['symbol']}` (Net PnL: **+₹{best_trade['net_pnl']:.2f}**, Profit/Charge Ratio: **{best_trade['profit_charge_ratio']:.1f}x**)
- **Today's Worst Trade:** `{worst_trade['symbol']}` (Net PnL: **₹{worst_trade['net_pnl']:.2f}**, Exit Reason: `{worst_trade['exit_reason']}`)
- **Largest Opportunity Missed:** `{largest_opp_missed['symbol']}` (Opportunity Cost: **{largest_opp_missed['opportunity_cost_r']:.2f}R**)
- **Largest Fee Drag:** `{largest_fee_drag['symbol'] if largest_fee_drag else 'N/A'}` (Profit/Charge Ratio: **{largest_fee_drag['profit_charge_ratio'] if largest_fee_drag else 'N/A'}x**)
- **Highest Exit Efficiency:** `{highest_exit_eff['symbol']}` (**{highest_exit_eff['exit_efficiency']*100:.1f}%**)
- **Lowest Exit Efficiency:** `{lowest_exit_eff['symbol']}` (**{lowest_exit_eff['exit_efficiency']*100:.1f}%**)

---

## 📊 Portfolio Diagnostic Averages

| Metric | Value |
| :--- | :--- |
| **Average Profit / Charges Ratio** | **{avg_profit_charge_ratio}x** |
| **Average Holding Time** | **{avg_holding_time} mins** |
| **Average MFE (Max Favorable Excursion)** | **+{avg_mfe}R** |
| **Average MAE (Max Adverse Excursion)** | **{avg_mae}R** |
| **Most Common Exit Reason** | `{most_common_exit_reason}` |
| **Winning Trades Avg Time to +0.5R** | **{avg_time_to_05r} mins** |
| **Winning Trades Avg Time to +1.0R** | **{avg_time_to_1r} mins** |

---
"""
    out_dir = r"d:\Antigravity\Stock Mobile\FinSight"
    out_path = os.path.join(out_dir, "daily_research_summary.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report_md)

    print("Research Summary generated successfully!")
    print(f"File location: {out_path}")

if __name__ == "__main__":
    generate_summary_report()
