import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import supabase_client
from services.zerodha_charges import ZerodhaChargesCalculator

def main():
    today_str = "2026-07-28"
    print(f"=== FULL RECONCILIATION & ANALYSIS FOR {today_str} ===")
    
    orders = supabase_client.table('trading_orders').select('*').gte('timestamp', f'{today_str}T00:00:00Z').order('timestamp').execute().data
    txs = supabase_client.table('virtual_transactions').select('*').gte('timestamp', f'{today_str}T00:00:00Z').order('timestamp').execute().data
    portfolios = supabase_client.table('portfolios').select('*').execute().data
    wallet = supabase_client.table('virtual_wallets').select('*').execute().data

    print(f"Total Orders Today: {len(orders)}")
    print(f"Total Virtual Transactions Today: {len(txs)}")
    print("\n--- Wallet State ---")
    print(json.dumps(wallet, indent=2))

    print("\n--- Current Open Portfolios ---")
    print(json.dumps(portfolios, indent=2))

    # Match buy and sell pairs per symbol
    trades = {}
    for o in orders:
        sym = o['symbol']
        if sym not in trades:
            trades[sym] = {'buy': None, 'sell': None}
        if o['order_type'] == 'buy':
            trades[sym]['buy'] = o
        elif o['order_type'] == 'sell':
            trades[sym]['sell'] = o

    print("\n=== TRADE DETAILS & CHARGES BREAKDOWN ===")
    total_gross_pnl = 0.0
    total_net_pnl = 0.0
    total_charges_sum = 0.0
    wins = 0
    losses = 0
    breakevens = 0

    reconciled_trades = []

    for sym, t in trades.items():
        buy_o = t['buy']
        sell_o = t['sell']
        
        if not buy_o or not sell_o:
            print(f"WARNING: Incomplete trade pair for {sym}: Buy={buy_o}, Sell={sell_o}")
            continue
            
        qty = buy_o['quantity']
        buy_price = float(buy_o['price'])
        sell_price = float(sell_o['price'])
        
        buy_time_utc = buy_o['timestamp']
        sell_time_utc = sell_o['timestamp']
        
        capital_invested = buy_price * qty
        
        gross_pnl = (sell_price - buy_price) * qty
        charges = ZerodhaChargesCalculator.calculate_charges(buy_price, sell_price, qty)
        net_pnl = gross_pnl - charges['total_charges']
        
        total_gross_pnl += gross_pnl
        total_net_pnl += net_pnl
        total_charges_sum += charges['total_charges']
        
        if gross_pnl > 0:
            wins += 1
            status = "WIN"
        elif gross_pnl < 0:
            losses += 1
            status = "LOSS"
        else:
            breakevens += 1
            status = "NEUTRAL"
            
        reconciled_trades.append({
            'symbol': sym,
            'qty': qty,
            'capital_invested': round(capital_invested, 2),
            'buy_price': buy_price,
            'buy_time': buy_time_utc,
            'sell_price': sell_price,
            'sell_time': sell_time_utc,
            'gross_pnl': round(gross_pnl, 2),
            'charges': round(charges['total_charges'], 2),
            'net_pnl': round(net_pnl, 2),
            'status': status,
        })

    print(json.dumps(reconciled_trades, indent=2))
    
    print("\n=== SUMMARY METRICS ===")
    print(f"Total Trades: {len(reconciled_trades)}")
    print(f"Wins / Losses / Breakeven: {wins} Wins / {losses} Losses / {breakevens} Neutral")
    print(f"Total Gross P&L: ₹{total_gross_pnl:.2f}")
    print(f"Total Charges & Friction: ₹{total_charges_sum:.2f}")
    print(f"Total Net P&L: ₹{total_net_pnl:.2f}")

if __name__ == '__main__':
    main()
