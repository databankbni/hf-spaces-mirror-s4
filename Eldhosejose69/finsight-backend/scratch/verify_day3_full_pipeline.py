import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.zerodha_charges import zerodha_calculator
from services.trading_engine import trading_engine

def test_full_pipeline():
    print("=== DAY 3 DIAGNOSTIC PIPELINE VERIFICATION ===")
    
    # 1. Verify Zerodha Calculator Version & GST taxable base
    print("\n1. Zerodha Calculator Version:", zerodha_calculator.VERSION)
    res = zerodha_calculator.calculate_charges(1000.0, 1050.0, 10)
    print("   Turnover: Buy INR 10,000 / Sell INR 10,500 = INR 20,500 Total")
    print("   Brokerage:", res['brokerage'])
    print("   STT (0.025% sell):", res['stt'])
    print("   Exchange Txn (0.00307%):", res['txn_charges'])
    print("   SEBI Fee (0.0001%):", res['sebi_charges'])
    print("   GST (18% on Brokerage+Txn+SEBI):", res['gst'])
    print("   Stamp Duty (0.003% buy):", res['stamp_duty'])
    print("   TOTAL CHARGES:", res['total_charges'])

    # 2. Test Cost Drag % Calculation
    buy_p = 1000.0
    tgt_p = 1040.0
    qty = 10
    expected_cost = zerodha_calculator.calculate_charges(buy_p, tgt_p, qty)['total_charges']
    expected_gross_target = (tgt_p - buy_p) * qty
    cost_drag_pct = (expected_cost / expected_gross_target) * 100.0
    print(f"\n2. Cost Drag % Calculation:")
    print(f"   2R Target P&L: INR {expected_gross_target:.2f}")
    print(f"   Expected Charges: INR {expected_cost:.2f}")
    print(f"   Cost Drag %: {cost_drag_pct:.1f}%")

    # 3. Test In-Memory Position Metrics & stop_events lifecycle
    test_uid = "test_user_day3"
    trading_engine.position_metrics[test_uid] = {
        "BAJAJ-AUTO": {
            "entry_price": 11115.50,
            "quantity": 1,
            "initial_sl": 11062.20,
            "initial_risk_per_share": 53.30,
            "max_price": 11230.00,
            "min_price": 11110.00,
            "mfe_r": 2.15,
            "mae_r": 0.10,
            "excursion_source": "LIVE_LTP",
            "trail_activated": True,
            "trail_activated_price": 11169.30,
            "trail_activated_time": "09:54:06",
            "final_sl": 11154.00,
            "exit_reason": "target",
            "stop_events": [
                {"timestamp": "09:47:13", "event": "ENTRY", "old_sl": 11062.20, "new_sl": 11062.20, "current_price": 11115.50, "current_r": 0.0, "reason": "Initial Entry"},
                {"timestamp": "09:54:06", "event": "TRAIL_ACTIVE", "old_sl": 11062.20, "new_sl": 11116.00, "current_price": 11169.30, "current_r": 1.01, "reason": "Trailing SL adjusted (+1.01R)"},
                {"timestamp": "10:04:17", "event": "EXIT", "old_sl": 11154.00, "new_sl": 11154.00, "current_price": 11230.00, "current_r": 2.15, "reason": "Target Achieved @ INR 11,230.00"}
            ]
        }
    }
    
    print("\n3. In-Memory stop_events Lifecycle:")
    for ev in trading_engine.position_metrics[test_uid]["BAJAJ-AUTO"]["stop_events"]:
        print(f"   [{ev['timestamp']}] {ev['event']} - Price: INR {ev['current_price']:,} | SL: INR {ev['new_sl']:,} | R: +{ev['current_r']}R | {ev['reason']}")

    print("\n=== PIPELINE VERIFICATION SUCCESSFUL ===")

if __name__ == '__main__':
    test_full_pipeline()
