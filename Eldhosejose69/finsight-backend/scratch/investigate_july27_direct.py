import os
import sys
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import supabase_client
from services.zerodha_charges import ZerodhaChargesCalculator

def main():
    today_str = "2026-07-27"
    
    orders = supabase_client.table('trading_orders').select('*').gte('timestamp', f'{today_str}T00:00:00Z').order('timestamp').execute().data
    portfolios = supabase_client.table('portfolios').select('*').gte('created_at', f'{today_str}T00:00:00Z').execute().data

    trades = {}
    for o in orders:
        sym = o['symbol']
        if sym not in trades:
            trades[sym] = {'buy': None, 'sell': None}
        if o['order_type'] == 'buy':
            trades[sym]['buy'] = o
        elif o['order_type'] == 'sell':
            trades[sym]['sell'] = o

    port_map = {p['symbol']: p for p in portfolios}
    results = []

    for sym, t in trades.items():
        buy_o = t['buy']
        sell_o = t['sell']
        if not buy_o or not sell_o:
            continue

        p_info = port_map.get(sym, {})

        buy_price = float(buy_o['price'])
        sell_price = float(sell_o['price'])
        qty = int(buy_o['quantity'])

        buy_time_raw = buy_o['timestamp']
        sell_time_raw = sell_o['timestamp']

        buy_dt = datetime.fromisoformat(buy_time_raw.replace('Z', '+00:00'))
        sell_dt = datetime.fromisoformat(sell_time_raw.replace('Z', '+00:00'))
        duration_min = round((sell_dt - buy_dt).total_seconds() / 60.0, 1)

        sl_price = float(p_info.get('stop_loss') or (buy_price * 0.99))
        target_price = float(p_info.get('target') or (buy_price + 2.0 * (buy_price - sl_price)))

        risk_per_share = buy_price - sl_price
        if risk_per_share <= 0:
            risk_per_share = buy_price * 0.005

        target_r = (target_price - buy_price) / risk_per_share
        realized_r = (sell_price - buy_price) / risk_per_share

        z_c = ZerodhaChargesCalculator.calculate_charges(buy_price, sell_price, qty)

        results.append({
            "symbol": sym,
            "qty": qty,
            "buy_time_utc": buy_time_raw[11:19],
            "sell_time_utc": sell_time_raw[11:19],
            "holding_minutes": duration_min,
            "buy_price": buy_price,
            "sell_price": sell_price,
            "sl_price": round(sl_price, 2),
            "target_price": round(target_price, 2),
            "risk_per_share": round(risk_per_share, 2),
            "target_r": round(target_r, 2),
            "realized_r": round(realized_r, 2),
            "gross_pnl": round((sell_price - buy_price) * qty, 2),
            "charges": round(z_c['total_charges'], 2),
            "net_pnl": round((sell_price - buy_price) * qty - z_c['total_charges'], 2),
            "portfolio_record": p_info
        })

    print(json.dumps(results, indent=2))

if __name__ == '__main__':
    main()
