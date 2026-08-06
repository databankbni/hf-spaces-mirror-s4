import sys, os, json
import pandas as pd
import numpy as np
from yahooquery import Ticker
from datetime import datetime, timezone, timedelta

sys.path.insert(0, 'd:/Antigravity/Stock Mobile/FinSight/backend')
from database import supabase_client
from services.zerodha_charges import ZerodhaChargesCalculator

def audit_itc_database():
    print("=== DEEP AUDIT: ITC DATABASE RECORDS ===", flush=True)
    pf_res = supabase_client.table('portfolios').select('*').eq('symbol', 'ITC').execute().data
    orders_res = supabase_client.table('trading_orders').select('*').eq('symbol', 'ITC').execute().data
    
    print("\n--- Portfolio Rows for ITC ---", flush=True)
    for row in pf_res:
        print(row, flush=True)
        
    print("\n--- Order Rows for ITC ---", flush=True)
    for row in orders_res:
        print(row, flush=True)

def audit_22_trades_clock(param_minutes=90):
    print(f"\n=== CLOCK AUDIT FOR ALL 22 TRADES (90-MIN TIMEOUT RULE) ===", flush=True)
    dates = ['2026-07-27', '2026-07-28', '2026-07-29']
    all_orders = []
    for d in dates:
        res = supabase_client.table('trading_orders').select('*').gte('timestamp', f'{d}T00:00:00Z').lte('timestamp', f'{d}T23:59:59Z').order('timestamp').execute()
        all_orders.extend(res.data)

    trades_by_key = {}
    for o in all_orders:
        d_str = o['timestamp'][:10]
        sym = o['symbol']
        key = f"{d_str}_{sym}"
        if key not in trades_by_key:
            trades_by_key[key] = {'date': d_str, 'symbol': sym, 'buy': None, 'sell': None}
        if o['order_type'] == 'buy':
            trades_by_key[key]['buy'] = o
        elif o['order_type'] == 'sell':
            trades_by_key[key]['sell'] = o

    portfolios = supabase_client.table('portfolios').select('*').execute().data
    pf_map = {}
    for p in portfolios:
        d_str = p['created_at'][:10]
        pf_map[f"{d_str}_{p['symbol']}"] = p

    trade_list = []
    for k, t in trades_by_key.items():
        b = t['buy']
        s = t['sell']
        if not b or not s:
            continue
        
        d_str = t['date']
        sym = t['symbol']
        qty = b['quantity']
        buy_p = float(b['price'])
        sell_p = float(s['price'])
        buy_t = b['timestamp']
        sell_t = s['timestamp']
        
        pf_item = pf_map.get(k, {})
        init_sl = float(pf_item.get('stop_loss') or (buy_p * 0.99))
        target_p = float(pf_item.get('target') or (buy_p * 1.02))
        init_risk = max(0.10, abs(buy_p - init_sl))
        
        trade_list.append({
            'key': k,
            'date': d_str,
            'symbol': sym,
            'qty': qty,
            'buy_p': buy_p,
            'sell_p': sell_p,
            'buy_t': buy_t,
            'sell_t': sell_t,
            'init_sl': init_sl,
            'target_p': target_p,
            'init_risk': init_risk
        })

    # Bulk fetch 1-min candles
    unique_symbols = list(set([t['symbol'] for t in trade_list]))
    yahoo_symbols = [f"{s}.NS" for s in unique_symbols]
    t = Ticker(yahoo_symbols, asynchronous=False)
    df_all = t.history(period="7d", interval="1m")

    audit_rows = []

    for trade in trade_list:
        sym = trade['symbol']
        d_str = trade['date']
        buy_p = trade['buy_p']
        sell_p = trade['sell_p']
        init_sl = trade['init_sl']
        target_p = trade['target_p']
        init_risk = trade['init_risk']
        
        # Convert UTC buy_t and sell_t to IST datetime objects
        buy_utc = pd.to_datetime(trade['buy_t'])
        sell_utc = pd.to_datetime(trade['sell_t'])
        
        ist_tz = timezone(timedelta(hours=5, minutes=30))
        buy_ist = buy_utc.tz_convert(ist_tz)
        sell_ist = sell_utc.tz_convert(ist_tz)
        
        # Stagnation eligibility time = buy_ist + param_minutes
        elig_ist = buy_ist + timedelta(minutes=param_minutes)
        
        # Fetch candles for this symbol & day
        yahoo_sym = f"{sym}.NS"
        try:
            if isinstance(df_all.index, pd.MultiIndex):
                df_sym = df_all.xs(yahoo_sym)
            else:
                df_sym = df_all
            df_sym.index = pd.to_datetime(df_sym.index)
            df_day = df_sym[df_sym.index.strftime('%Y-%m-%d') == d_str].copy()
        except Exception:
            df_day = pd.DataFrame()

        # Simulate exact trade lifecycle bar by bar
        cf_exit_t = None
        cf_exit_p = None
        cf_exit_reason = None
        stagnant_trig_t = None
        
        if not df_day.empty:
            # Filter trade bars >= buy_ist
            df_trade = df_day[df_day.index >= buy_ist].copy()
            current_sl = init_sl
            exited = False
            
            for idx, row in df_trade.iterrows():
                bar_high = row['high']
                bar_low = row['low']
                bar_close = row['close']
                
                # Check target
                if bar_high >= target_p:
                    exited = True
                    cf_exit_p = target_p
                    cf_exit_t = idx
                    cf_exit_reason = 'TARGET'
                    break
                    
                # Check SL
                if bar_low <= current_sl:
                    exited = True
                    cf_exit_p = current_sl
                    cf_exit_t = idx
                    cf_exit_reason = 'STOP_LOSS'
                    break
                    
                # Trailing SL update: NEW_SL = BAR_CLOSE - INIT_RISK
                new_sl = bar_close - init_risk
                if new_sl > current_sl:
                    current_sl = new_sl
                    
                # Stagnation exit rule check at/after elig_ist
                if idx >= elig_ist and not exited:
                    exited = True
                    cf_exit_p = bar_close
                    cf_exit_t = idx
                    cf_exit_reason = f'STAGNATION_{param_minutes}M'
                    stagnant_trig_t = idx
                    break
            
            if not exited:
                last_row = df_trade.iloc[-1]
                cf_exit_p = last_row['close']
                cf_exit_t = df_trade.index[-1]
                cf_exit_reason = 'EOD_AUTO'
        else:
            cf_exit_p = sell_p
            cf_exit_t = sell_ist
            cf_exit_reason = 'BASELINE_FALLBACK'

        cf_holding_min = (cf_exit_t - buy_ist).total_seconds() / 60.0 if cf_exit_t else 0.0

        audit_rows.append({
            'Symbol': sym,
            'Date': d_str,
            'Entry Time (IST)': buy_ist.strftime('%H:%M:%S'),
            'Baseline Exit (IST)': sell_ist.strftime('%H:%M:%S'),
            'CF Exit Time (IST)': cf_exit_t.strftime('%H:%M:%S') if cf_exit_t else 'N/A',
            'CF Holding (min)': round(cf_holding_min, 1),
            'CF Exit Reason': cf_exit_reason,
            'Stagnation Elig Time (IST)': elig_ist.strftime('%H:%M:%S'),
            'Actual Stagnation Trigger (IST)': stagnant_trig_t.strftime('%H:%M:%S') if stagnant_trig_t else 'N/A',
            'Exit Price (Rs)': round(cf_exit_p, 2)
        })

    df_audit = pd.DataFrame(audit_rows)
    print(df_audit.to_string(index=False), flush=True)
    df_audit.to_csv('d:/Antigravity/Stock Mobile/FinSight/backend/scratch/clock_audit_22_trades.csv', index=False)

if __name__ == '__main__':
    audit_itc_database()
    audit_22_trades_clock()
