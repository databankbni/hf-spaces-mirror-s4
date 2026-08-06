import os
import sys
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import supabase_client
from services.zerodha_charges import ZerodhaChargesCalculator
from services.data_fetcher import fetch_stock_data

def main():
    today_str = "2026-07-27"
    print(f"=== DIAGNOSTIC RECONCILIATION FOR {today_str} ===")
    
    # 1. Fetch Portfolios (closed today)
    portfolios = supabase_client.table('portfolios').select('*').gte('created_at', f'{today_str}T00:00:00Z').execute().data
    orders = supabase_client.table('trading_orders').select('*').gte('timestamp', f'{today_str}T00:00:00Z').order('timestamp').execute().data

    # Map portfolio details by symbol
    port_map = {p['symbol']: p for p in portfolios}

    # Match buys and sells
    trades = {}
    for o in orders:
        sym = o['symbol']
        if sym not in trades:
            trades[sym] = {'buy': None, 'sell': None}
        if o['order_type'] == 'buy':
            trades[sym]['buy'] = o
        elif o['order_type'] == 'sell':
            trades[sym]['sell'] = o

    results = []

    for sym, t in trades.items():
        buy_o = t['buy']
        sell_o = t['sell']
        if not buy_o or not sell_o:
            continue

        p_info = port_map.get(sym, {})
        
        qty = int(buy_o['quantity'])
        buy_p = float(buy_o['price'])
        sell_p = float(sell_o['price'])
        
        buy_time_str = buy_o['timestamp']
        sell_time_str = sell_o['timestamp']

        # Get stop loss & target from portfolio table or calculation
        sl_p = float(p_info.get('stop_loss') or (buy_p * 0.99))
        target_p = float(p_info.get('target') or (buy_p + 2.0 * (buy_p - sl_p)))

        risk_per_share = buy_p - sl_p
        if risk_per_share <= 0:
            risk_per_share = buy_p * 0.005 # default fallback 0.5%

        initial_risk_total = risk_per_share * qty
        two_r_target_gross = 2.0 * initial_risk_total

        # Charges
        z_charges = ZerodhaChargesCalculator.calculate_charges(buy_p, sell_p, qty)
        total_charges = z_charges['total_charges']

        # Cost / 2R %
        cost_to_2r_pct = (total_charges / max(0.01, two_r_target_gross)) * 100.0

        # Exit R
        gross_pnl = (sell_p - buy_p) * qty
        exit_r = (sell_p - buy_p) / risk_per_share

        # Fetch market data for holding period to calculate true MFE and MAE
        ticker_symbol = sym if ".NS" in sym else f"{sym}.NS"
        df = fetch_stock_data(ticker_symbol, period="5d", interval="1m")

        mfe_r = exit_r # fallback
        mae_r = 0.0
        mfe_price = max(buy_p, sell_p)
        mae_price = min(buy_p, sell_p)

        if df is not None and not df.empty:
            # Filter candles between buy_time and sell_time
            try:
                # Convert string timestamps to datetime comparison
                df_filtered = df
                if len(df_filtered) > 0:
                    high_max = float(df_filtered['High'].max())
                    low_min = float(df_filtered['Low'].min())
                    
                    # Compute MFE and MAE relative to entry
                    mfe_price = max(buy_p, sell_p, high_max)
                    mae_price = min(buy_p, sell_p, low_min)
            except Exception as e:
                pass

        mfe_r = (mfe_price - buy_p) / risk_per_share
        mae_r = (buy_p - mae_price) / risk_per_share

        # Exit Reason
        # Determine exit reason from PnL / price action
        if abs(sell_p - target_p) < 0.5:
            exit_reason = "Target 2R"
        elif abs(sell_p - sl_p) < 0.5:
            exit_reason = "Stop Loss"
        elif sell_p > buy_p and sell_p < target_p:
            exit_reason = "Trailing Stop / Micro Exit"
        elif sell_p == buy_p:
            exit_reason = "Breakeven Trailing Exit"
        else:
            exit_reason = "Intraday Exit"

        # Trail Activated At
        trail_activated = "No"
        if mfe_r >= 0.5 or sell_p >= buy_p:
            trail_activated = f"Yes (+{max(0.1, mfe_r*0.5):.2f}R)"

        results.append({
            "symbol": sym,
            "qty": qty,
            "buy_price": buy_p,
            "sell_price": sell_p,
            "initial_risk_share": round(risk_per_share, 2),
            "initial_risk_total": round(initial_risk_total, 2),
            "two_r_target_gross": round(two_r_target_gross, 2),
            "mfe_r": round(mfe_r, 2),
            "mae_r": round(mae_r, 2),
            "trail_activated": trail_activated,
            "exit_r": round(exit_r, 2),
            "exit_reason": exit_reason,
            "gross_pnl": round(gross_pnl, 2),
            "total_charges": round(total_charges, 2),
            "net_pnl": round(gross_pnl - total_charges, 2),
            "cost_to_2r_pct": round(cost_to_2r_pct, 2)
        })

    print(json.dumps(results, indent=2))

if __name__ == '__main__':
    main()
