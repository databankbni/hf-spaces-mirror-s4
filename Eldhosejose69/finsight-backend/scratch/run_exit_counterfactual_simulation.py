import os
import sys
import json
from datetime import datetime, time
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import supabase_client
from services.zerodha_charges import ZerodhaChargesCalculator
import yfinance as yf

def get_all_trades():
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
            
            # SL & Target
            sl = float(p_info.get('stop_loss') or (buy_price * 0.99))
            tgt = float(p_info.get('target') or (buy_price + 2.0 * (buy_price - sl)))
            
            risk_per_share = buy_price - sl
            if risk_per_share <= 0:
                risk_per_share = buy_price * 0.005
                
            target_distance = tgt - buy_price
            charges = ZerodhaChargesCalculator.calculate_charges(buy_price, sell_price, qty)['total_charges']
            
            # Projected 2R Gross Target Profit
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
        # Convert index to IST timezone naive or localized
        if df.index.tz is not None:
            df.index = df.index.tz_convert('Asia/Kolkata')
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        df_filtered = df[df.index.date == target_date]
        return df_filtered if not df_filtered.empty else None
    except Exception as e:
        return None

def simulate_trade_exit(trade, df_1m, model_type):
    buy_price = trade['buy_price']
    qty = trade['qty']
    risk = trade['risk_per_share']
    init_sl = trade['initial_sl']
    init_tgt = trade['initial_target']
    
    # Baseline Recorded Live Trailing model
    if model_type == "Current Trail":
        gross_pnl = trade['recorded_gross']
        charges = trade['recorded_charges']
        net_pnl = gross_pnl - charges
        r_mult = gross_pnl / max(0.01, risk * qty)
        return {
            "exit_price": trade['sell_price'],
            "gross_pnl": gross_pnl,
            "charges": charges,
            "net_pnl": net_pnl,
            "r_mult": r_mult,
            "exit_reason": "Live Trail Exit"
        }
        
    if df_1m is None or df_1m.empty:
        gross_pnl = trade['recorded_gross']
        charges = trade['recorded_charges']
        net_pnl = gross_pnl - charges
        r_mult = gross_pnl / max(0.01, risk * qty)
        return {
            "exit_price": trade['sell_price'],
            "gross_pnl": gross_pnl,
            "charges": charges,
            "net_pnl": net_pnl,
            "r_mult": r_mult,
            "exit_reason": "Data Fallback"
        }

    # Filter candles starting from buy_time to 15:15 IST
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

        # Model Trailing Rules
        if model_type == "Fixed genuine 2R":
            pass # Hard SL & Hard Target only

        elif model_type == "Trail after +0.5R":
            if mfe_r >= 0.5:
                curr_sl = max(curr_sl, highest_price - (1.0 * risk))

        elif model_type == "Trail after +1.0R":
            if mfe_r >= 1.0:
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
    r_mult = gross_pnl / max(0.01, risk * qty)

    return {
        "exit_price": round(exit_price, 2),
        "gross_pnl": round(gross_pnl, 2),
        "charges": round(charges, 2),
        "net_pnl": round(net_pnl, 2),
        "r_mult": round(r_mult, 2),
        "exit_reason": exit_reason
    }

def main():
    trades = get_all_trades()
    
    # Pre-fetch 1m candle data for all symbols
    candle_cache = {}
    for t in trades:
        key = f"{t['symbol']}_{t['date']}"
        if key not in candle_cache:
            candle_cache[key] = fetch_1m_candles(t['symbol'], t['date'])

    models = [
        "Current Trail",
        "Fixed genuine 2R",
        "Trail after +0.5R",
        "Trail after +1.0R",
        "Trail after +1.5R",
        "BE +1R / Trail +1.5R"
    ]
    
    summary_results = []

    for m in models:
        total_gross = 0.0
        total_charges = 0.0
        total_net = 0.0
        r_multiples = []
        winning_gross_pnls = []
        losing_gross_pnls = []
        
        trade_details = []

        for t in trades:
            key = f"{t['symbol']}_{t['date']}"
            df_1m = candle_cache.get(key)
            
            res = simulate_trade_exit(t, df_1m, m)
            
            total_gross += res['gross_pnl']
            total_charges += res['charges']
            total_net += res['net_pnl']
            r_multiples.append(res['r_mult'])
            
            if res['gross_pnl'] > 0:
                winning_gross_pnls.append(res['gross_pnl'])
            elif res['gross_pnl'] < 0:
                losing_gross_pnls.append(res['gross_pnl'])
                
            trade_details.append({
                "date": t['date'],
                "symbol": t['symbol'],
                "qty": t['qty'],
                "buy_price": t['buy_price'],
                "exit_price": res['exit_price'],
                "gross_pnl": res['gross_pnl'],
                "net_pnl": res['net_pnl'],
                "r_mult": res['r_mult'],
                "reason": res['exit_reason']
            })

        sum_wins = sum(winning_gross_pnls)
        sum_losses = abs(sum(losing_gross_pnls))
        pf = sum_wins / max(0.01, sum_losses) if sum_losses > 0 else (99.0 if sum_wins > 0 else 0.0)
        
        avg_r = float(np.mean(r_multiples)) if r_multiples else 0.0
        avg_winner = float(np.mean(winning_gross_pnls)) if winning_gross_pnls else 0.0
        
        summary_results.append({
            "model": m,
            "total_gross": round(total_gross, 2),
            "total_charges": round(total_charges, 2),
            "net_pnl": round(total_net, 2),
            "profit_factor": round(pf, 2),
            "avg_r": round(avg_r, 2),
            "avg_winner": round(avg_winner, 2),
            "winners_count": len(winning_gross_pnls),
            "losers_count": len(losing_gross_pnls),
            "trade_details": trade_details
        })

    print("=== SUMMARY METRICS TABLE ===")
    print(f"{'Exit model':<22} | {'Net P&L':<10} | {'PF':<6} | {'Avg R':<6} | {'Avg winner':<11} | {'Costs':<8}")
    print("-" * 75)
    for s in summary_results:
        print(f"{s['model']:<22} | Rs.{s['net_pnl']:<7.2f} | {s['profit_factor']:<6.2f} | {s['avg_r']:<6.2f} | Rs.{s['avg_winner']:<8.2f} | Rs.{s['total_charges']:<6.2f}")

    print("\n=== JULY 28 COST/TARGET <= 10% THRESHOLD ANALYSIS ===")
    j28_trades = [t for t in trades if t['date'] == '2026-07-28']
    j28_passed = [t for t in j28_trades if t['cost_to_target_pct'] <= 10.0]
    j28_rejected = [t for t in j28_trades if t['cost_to_target_pct'] > 10.0]
    
    print(f"Total July 28 Trades: {len(j28_trades)}")
    print(f"Passed Cost/Target <= 10%: {len(j28_passed)} trades")
    print(f"Rejected (Cost/Target > 10%): {len(j28_rejected)} trades")
    
    print("\nRejected Trades Breakdown (Cost/Target > 10%):")
    for t in j28_rejected:
        print(f"  - {t['symbol']}: Cost/Target = {t['cost_to_target_pct']:.1f}%, Recorded Net = Rs.{t['recorded_gross'] - t['recorded_charges']:.2f}")

    gross_passed = sum(t['recorded_gross'] for t in j28_passed)
    charges_passed = sum(t['recorded_charges'] for t in j28_passed)
    net_passed = gross_passed - charges_passed
    print(f"\nJuly 28 Net P&L if Cost/Target <= 10% Filter Applied: Rs.{net_passed:.2f} (vs Baseline Rs.-12.11)")

    # Save JSON report artifact
    os.makedirs("scratch", exist_ok=True)
    with open("scratch/exit_counterfactual_results.json", "w", encoding="utf-8") as f:
        json.dump({
            "summary": summary_results,
            "cost_filter_july28": {
                "total_trades": len(j28_trades),
                "passed_count": len(j28_passed),
                "rejected_count": len(j28_rejected),
                "baseline_net": -12.11,
                "filtered_net": round(net_passed, 2)
            }
        }, f, indent=2)

if __name__ == '__main__':
    main()
