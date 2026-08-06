import os
import sys
import json
from datetime import datetime, time
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import supabase_client
from services.zerodha_charges import ZerodhaChargesCalculator
from services.orb_lab_engine import ORBLabEngine
import yfinance as yf

# ---------------------------------------------------------
# Part 1: Detailed Investigation of the 18 Clean Post-Hardening Trades
# ---------------------------------------------------------

def get_all_18_trades():
    dates = ["2026-07-27", "2026-07-28"]
    all_trades = []
    
    for date_str in dates:
        orders = supabase_client.table('trading_orders').select('*').gte('timestamp', f'{date_str}T00:00:00Z').lte('timestamp', f'{date_str}T23:59:59Z').order('timestamp').execute().data
        portfolios = supabase_client.table('portfolios').select('*').gte('created_at', f'{date_str}T00:00:00Z').lte('created_at', f'{date_str}T23:59:59Z').execute().data
        
        port_map = {p['symbol']: p for p in portfolios}
        
        trades_by_sym = {}
        for o in orders:
            sym = o['symbol']
            if sym not in trades_by_sym:
                trades_by_sym[sym] = {'buy': None, 'sell': None}
            if o['order_type'] == 'buy' and not trades_by_sym[sym]['buy']:
                trades_by_sym[sym]['buy'] = o
            elif o['order_type'] == 'sell' and not trades_by_sym[sym]['sell']:
                trades_by_sym[sym]['sell'] = o
                
        for sym, t in trades_by_sym.items():
            buy_o = t['buy']
            sell_o = t['sell']
            if not buy_o or not sell_o:
                continue
                
            p_info = port_map.get(sym, {})
            qty = int(buy_o['quantity'])
            buy_price = float(buy_o['price'])
            sell_price = float(sell_o['price'])
            
            sl = float(p_info.get('stop_loss') or (buy_price * 0.99))
            tgt = float(p_info.get('target') or (buy_price + 2.0 * (buy_price - sl)))
            
            risk_per_share = buy_price - sl
            if risk_per_share <= 0:
                risk_per_share = buy_price * 0.005
                
            charges = ZerodhaChargesCalculator.calculate_charges(buy_price, sell_price, qty)['total_charges']
            
            projected_2r_target = 2.0 * risk_per_share * qty
            cost_to_target_pct = (charges / max(0.01, projected_2r_target)) * 100.0
            
            all_trades.append({
                "date": date_str,
                "symbol": sym,
                "qty": qty,
                "buy_price": buy_price,
                "sell_price": sell_price,
                "buy_time": buy_o['timestamp'],
                "sell_time": sell_o['timestamp'],
                "initial_sl": sl,
                "initial_target": tgt,
                "risk_per_share": risk_per_share,
                "projected_2r_target": projected_2r_target,
                "cost_to_target_pct": cost_to_target_pct,
                "recorded_gross": (sell_price - buy_price) * qty,
                "recorded_charges": charges
            })
            
    return all_trades

def fetch_1m_candles(symbol, date_str):
    ticker = symbol if ".NS" in symbol else f"{symbol}.NS"
    try:
        df = yf.Ticker(ticker).history(period="5d", interval="1m")
        if df.empty:
            return None
        if df.index.tz is not None:
            df.index = df.index.tz_convert('Asia/Kolkata')
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        df_filtered = df[df.index.date == target_date]
        return df_filtered if not df_filtered.empty else None
    except Exception:
        return None

def simulate_trade_exit_detailed(trade, df_1m, model_type):
    buy_price = trade['buy_price']
    qty = trade['qty']
    risk = trade['risk_per_share']
    init_sl = trade['initial_sl']
    init_tgt = trade['initial_target']
    
    if model_type == "Current Trail":
        gross_pnl = trade['recorded_gross']
        charges = trade['recorded_charges']
        net_pnl = gross_pnl - charges
        gross_r = gross_pnl / max(0.01, risk * qty)
        net_r = net_pnl / max(0.01, risk * qty)
        return {
            "exit_price": trade['sell_price'],
            "gross_pnl": gross_pnl,
            "charges": charges,
            "net_pnl": net_pnl,
            "gross_r": gross_r,
            "net_r": net_r,
            "mfe_r": max(0.0, gross_r),
            "exit_reason": "Live Trail Exit"
        }
        
    if df_1m is None or df_1m.empty:
        gross_pnl = trade['recorded_gross']
        charges = trade['recorded_charges']
        net_pnl = gross_pnl - charges
        gross_r = gross_pnl / max(0.01, risk * qty)
        net_r = net_pnl / max(0.01, risk * qty)
        return {
            "exit_price": trade['sell_price'],
            "gross_pnl": gross_pnl,
            "charges": charges,
            "net_pnl": net_pnl,
            "gross_r": gross_r,
            "net_r": net_r,
            "mfe_r": max(0.0, gross_r),
            "exit_reason": "Data Fallback"
        }

    buy_dt = pd.to_datetime(trade['buy_time']).tz_convert('Asia/Kolkata')
    df_sub = df_1m[df_1m.index >= buy_dt]
    if df_sub.empty:
        df_sub = df_1m

    curr_sl = init_sl
    target = init_tgt
    highest_price = buy_price
    mfe_r = 0.0
    
    exit_price = None
    exit_reason = None
    
    for idx, row in df_sub.iterrows():
        high = float(row['High'])
        low = float(row['Low'])
        close = float(row['Close'])
        
        if high > highest_price:
            highest_price = high
        mfe_r = max(mfe_r, (highest_price - buy_price) / risk)

        # Model Trailing Activation Rules
        if model_type == "Fixed genuine 2R":
            pass # Hard SL & Hard Target

        elif model_type == "Trail after +0.5R":
            if mfe_r >= 0.5:
                curr_sl = max(curr_sl, highest_price - (1.0 * risk))

        elif model_type == "Trail after +0.75R":
            if mfe_r >= 0.75:
                curr_sl = max(curr_sl, highest_price - (1.0 * risk))

        elif model_type == "Trail after +1.0R":
            if mfe_r >= 1.0:
                curr_sl = max(curr_sl, highest_price - (1.0 * risk))

        elif model_type == "Trail after +1.25R":
            if mfe_r >= 1.25:
                curr_sl = max(curr_sl, highest_price - (1.0 * risk))

        elif model_type == "Trail after +1.5R":
            if mfe_r >= 1.5:
                curr_sl = max(curr_sl, highest_price - (1.0 * risk))

        elif model_type == "BE +1R / Trail +1.5R":
            if mfe_r >= 1.5:
                curr_sl = max(curr_sl, highest_price - (1.0 * risk))
            elif mfe_r >= 1.0:
                curr_sl = max(curr_sl, buy_price)

        # Check intra-candle triggers
        # 1. Target 2R
        if high >= target:
            exit_price = target
            exit_reason = "Target Hit (2R)"
            break
            
        # 2. Stop Loss
        if low <= curr_sl:
            exit_price = curr_sl
            exit_reason = f"SL Hit ({curr_sl:.2f})"
            break
            
        # 3. 15:15 IST Cutoff
        if idx.time() >= time(15, 15):
            exit_price = close
            exit_reason = "EOD 15:15 Square-off"
            break

    if exit_price is None:
        exit_price = float(df_sub.iloc[-1]['Close'])
        exit_reason = "Session End Close"

    gross_pnl = (exit_price - buy_price) * qty
    charges = ZerodhaChargesCalculator.calculate_charges(buy_price, exit_price, qty)['total_charges']
    net_pnl = gross_pnl - charges
    
    gross_r = gross_pnl / max(0.01, risk * qty)
    net_r = net_pnl / max(0.01, risk * qty)

    return {
        "exit_price": round(exit_price, 2),
        "gross_pnl": round(gross_pnl, 2),
        "charges": round(charges, 2),
        "net_pnl": round(net_pnl, 2),
        "gross_r": round(gross_r, 2),
        "net_r": round(net_r, 2),
        "mfe_r": round(mfe_r, 2),
        "exit_reason": exit_reason
    }

def calculate_dual_metrics(trade_results):
    """
    Calculates independent Gross and Net metric sets for a list of trade result dicts.
    """
    total_gross_pnl = sum(t['gross_pnl'] for t in trade_results)
    total_net_pnl = sum(t['net_pnl'] for t in trade_results)
    total_charges = sum(t['charges'] for t in trade_results)
    
    gross_wins = [t['gross_pnl'] for t in trade_results if t['gross_pnl'] > 0]
    gross_losses = [abs(t['gross_pnl']) for t in trade_results if t['gross_pnl'] < 0]
    
    net_wins = [t['net_pnl'] for t in trade_results if t['net_pnl'] > 0]
    net_losses = [abs(t['net_pnl']) for t in trade_results if t['net_pnl'] < 0]
    
    gross_pf = sum(gross_wins) / max(0.01, sum(gross_losses)) if gross_losses else (99.0 if gross_wins else 0.0)
    net_pf = sum(net_wins) / max(0.01, sum(net_losses)) if net_losses else (99.0 if net_wins else 0.0)
    
    n_trades = len(trade_results)
    gross_exp_rs = total_gross_pnl / max(1, n_trades)
    net_exp_rs = total_net_pnl / max(1, n_trades)
    
    gross_avg_r = float(np.mean([t['gross_r'] for t in trade_results]))
    net_avg_r = float(np.mean([t['net_r'] for t in trade_results]))
    
    gross_avg_win = float(np.mean(gross_wins)) if gross_wins else 0.0
    gross_avg_loss = float(np.mean(gross_losses)) if gross_losses else 0.0
    
    net_avg_win = float(np.mean(net_wins)) if net_wins else 0.0
    net_avg_loss = float(np.mean(net_losses)) if net_losses else 0.0
    
    gross_win_rate = (len(gross_wins) / max(1, n_trades)) * 100.0
    net_win_rate = (len(net_wins) / max(1, n_trades)) * 100.0
    
    return {
        "n_trades": n_trades,
        "gross": {
            "pnl": round(total_gross_pnl, 2),
            "pf": round(gross_pf, 2),
            "expectancy_rs": round(gross_exp_rs, 2),
            "avg_r": round(gross_avg_r, 2),
            "avg_winner": round(gross_avg_win, 2),
            "avg_loser": round(gross_avg_loss, 2),
            "win_rate": round(gross_win_rate, 1),
            "wins_count": len(gross_wins),
            "losses_count": len(gross_losses)
        },
        "net": {
            "pnl": round(total_net_pnl, 2),
            "charges": round(total_charges, 2),
            "pf": round(net_pf, 2),
            "expectancy_rs": round(net_exp_rs, 2),
            "avg_r": round(net_avg_r, 2),
            "avg_winner": round(net_avg_win, 2),
            "avg_loser": round(net_avg_loss, 2),
            "win_rate": round(net_win_rate, 1),
            "wins_count": len(net_wins),
            "losses_count": len(net_losses)
        }
    }

def main():
    print("=== PART 1: 18 CLEAN POST-HARDENING TRADES (JULY 27 & 28) RE-SIMULATION ===")
    trades18 = get_all_18_trades()
    
    candle_cache = {}
    for t in trades18:
        key = f"{t['symbol']}_{t['date']}"
        if key not in candle_cache:
            candle_cache[key] = fetch_1m_candles(t['symbol'], t['date'])

    # Print MFE breakdown for each trade to explain identical activation behavior
    print("\n--- Individual Trade MFE & Maximum Reached R Breakdown ---")
    mfe_list = []
    for t in trades18:
        key = f"{t['symbol']}_{t['date']}"
        df_1m = candle_cache.get(key)
        res_sample = simulate_trade_exit_detailed(t, df_1m, "Fixed genuine 2R")
        mfe_list.append({
            "date": t['date'],
            "symbol": t['symbol'],
            "mfe_r": res_sample['mfe_r'],
            "recorded_gross": t['recorded_gross'],
            "cost_to_target_pct": round(t['cost_to_target_pct'], 1)
        })
        print(f"  {t['date']} {t['symbol']:<12}: MFE = {res_sample['mfe_r']:>5.2f}R | Recorded Gross = Rs.{t['recorded_gross']:>6.2f} | Cost/Tgt = {t['cost_to_target_pct']:>5.1f}%")

    models_to_test = [
        "Current Trail",
        "Fixed genuine 2R",
        "Trail after +0.5R",
        "Trail after +0.75R",
        "Trail after +1.0R",
        "Trail after +1.25R",
        "Trail after +1.5R",
        "BE +1R / Trail +1.5R"
    ]

    dual_reports_18 = []

    for m in models_to_test:
        results = [simulate_trade_exit_detailed(t, candle_cache.get(f"{t['symbol']}_{t['date']}"), m) for t in trades18]
        metrics = calculate_dual_metrics(results)
        metrics["model"] = m
        dual_reports_18.append(metrics)

    print("\n" + "="*85)
    print("=== DUAL METRICS TABLE: 18 CLEAN TRADES (JULY 27 + JULY 28) ===")
    print("="*85)
    print(f"{'Exit Model':<22} | {'Gross P&L':<10} | {'Gross PF':<8} | {'Net P&L':<10} | {'Net PF':<7} | {'Net Exp (Rs)':<12} | {'Net Avg R':<9} | {'Net Win%':<8}")
    print("-" * 105)
    
    # Sort by Net P&L descending
    dual_reports_18_sorted = sorted(dual_reports_18, key=lambda x: x['net']['pnl'], reverse=True)
    
    for r in dual_reports_18_sorted:
        m_name = r['model']
        g = r['gross']
        n = r['net']
        print(f"{m_name:<22} | Rs.{g['pnl']:<7.2f} | {g['pf']:<8.2f} | Rs.{n['pnl']:<7.2f} | {n['pf']:<7.2f} | Rs.{n['expectancy_rs']:<9.2f} | {n['avg_r']:<9.2f} | {n['win_rate']:<5.1f}%")

    # Save artifact
    os.makedirs("scratch", exist_ok=True)
    with open("scratch/dual_metrics_18_trades.json", "w", encoding="utf-8") as f:
        json.dump(dual_reports_18, f, indent=2)

if __name__ == '__main__':
    main()
