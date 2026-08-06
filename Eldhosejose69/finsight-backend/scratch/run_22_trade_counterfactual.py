import sys, os, json
import pandas as pd
import numpy as np
from yahooquery import Ticker
from datetime import datetime, timedelta

sys.path.insert(0, 'd:/Antigravity/Stock Mobile/FinSight/backend')
from database import supabase_client
from services.zerodha_charges import ZerodhaChargesCalculator

def load_22_trades():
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
        
        chg_act = ZerodhaChargesCalculator.calculate_charges(buy_p, sell_p, qty)['total_charges']
        gross_act = (sell_p - buy_p) * qty
        net_act = gross_act - chg_act
        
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
            'init_risk': init_risk,
            'actual_gross': gross_act,
            'actual_chg': chg_act,
            'actual_net': net_act
        })
    return trade_list

def bulk_fetch_candles(unique_symbols):
    yahoo_symbols = [f"{s}.NS" for s in unique_symbols]
    print(f"Bulk fetching 5d 1m data for {len(yahoo_symbols)} symbols...", flush=True)
    t = Ticker(yahoo_symbols, asynchronous=False)
    df = t.history(period="7d", interval="1m")
    return df

def simulate_trade_strategy(trade, df_all, strategy_type, param_minutes=30):
    buy_p = trade['buy_p']
    sell_p = trade['sell_p']
    qty = trade['qty']
    init_sl = trade['init_sl']
    target_p = trade['target_p']
    init_risk = trade['init_risk']
    sym = trade['symbol']
    date_str = trade['date']
    
    if strategy_type == 'baseline' or df_all is None or df_all.empty:
        g = trade['actual_gross']
        c = trade['actual_chg']
        n = trade['actual_net']
        b_dt = pd.to_datetime(trade['buy_t'])
        s_dt = pd.to_datetime(trade['sell_t'])
        duration = max(1.0, (s_dt - b_dt).total_seconds() / 60.0)
        return {
            'gross': g,
            'charges': c,
            'net': n,
            'duration_min': duration,
            'exit_type': 'baseline',
            'is_false_exit': False
        }

    yahoo_sym = f"{sym}.NS"
    try:
        if isinstance(df_all.index, pd.MultiIndex):
            df_sym = df_all.xs(yahoo_sym)
        else:
            df_sym = df_all
    except Exception:
        return {
            'gross': trade['actual_gross'],
            'charges': trade['actual_chg'],
            'net': trade['actual_net'],
            'duration_min': 60.0,
            'exit_type': 'fallback',
            'is_false_exit': False
        }

    df_sym.index = pd.to_datetime(df_sym.index)
    df_day = df_sym[df_sym.index.strftime('%Y-%m-%d') == date_str].copy()
    if df_day.empty:
        return {
            'gross': trade['actual_gross'],
            'charges': trade['actual_chg'],
            'net': trade['actual_net'],
            'duration_min': 60.0,
            'exit_type': 'fallback',
            'is_false_exit': False
        }

    # Calculate Indicators: VWAP, EMA9, EMA21
    df_day['tp'] = (df_day['high'] + df_day['low'] + df_day['close']) / 3.0
    df_day['tpv'] = df_day['tp'] * df_day['volume']
    df_day['vwap'] = df_day['tpv'].cumsum() / df_day['volume'].cumsum().replace(0, np.nan)
    df_day['vwap'] = df_day['vwap'].ffill()
    df_day['ema9'] = df_day['close'].ewm(span=9, adjust=False).mean()
    df_day['ema21'] = df_day['close'].ewm(span=21, adjust=False).mean()

    buy_dt = pd.to_datetime(trade['buy_t'])
    sell_dt = pd.to_datetime(trade['sell_t'])
    
    df_trade = df_day[df_day.index >= buy_dt].copy()
    if df_trade.empty:
        return {
            'gross': trade['actual_gross'],
            'charges': trade['actual_chg'],
            'net': trade['actual_net'],
            'duration_min': max(1.0, (sell_dt - buy_dt).total_seconds() / 60.0),
            'exit_type': 'fallback',
            'is_false_exit': False
        }

    exited = False
    exit_p = None
    exit_t = None
    exit_reason = None
    
    cutoff_dt = buy_dt + pd.Timedelta(minutes=param_minutes)
    current_sl = init_sl
    
    for idx, row in df_trade.iterrows():
        bar_high = row['high']
        bar_low = row['low']
        bar_close = row['close']
        bar_vwap = row['vwap']
        bar_e9 = row['ema9']
        bar_e21 = row['ema21']
        
        # 1. Target check
        if bar_high >= target_p:
            exited = True
            exit_p = target_p
            exit_t = idx
            exit_reason = 'target'
            break
            
        # 2. SL check
        if bar_low <= current_sl:
            exited = True
            exit_p = current_sl
            exit_t = idx
            exit_reason = 'sl'
            break

        # Trailing stop
        new_sl = bar_close - init_risk
        if new_sl > current_sl:
            current_sl = new_sl

        # 3. Strategy specific exit rules at cutoff_dt
        if idx >= cutoff_dt and not exited:
            sub = df_trade[df_trade.index <= idx]
            mfe_p = sub['high'].max() - buy_p
            mfe_r = mfe_p / init_risk
            
            if strategy_type == 'time_exit':
                exited = True
                exit_p = bar_close
                exit_t = idx
                exit_reason = f'time_{param_minutes}m'
                break
            elif strategy_type == 'mfe_momentum_failure':
                below_vwap = bar_close < bar_vwap
                ema_bear = bar_e9 < bar_e21
                if mfe_r < 0.25 and (below_vwap or ema_bear):
                    exited = True
                    exit_p = bar_close
                    exit_t = idx
                    exit_reason = f'mom_fail_{param_minutes}m'
                    break
    
    if not exited:
        last_row = df_trade.iloc[-1]
        exit_p = last_row['close']
        exit_t = df_trade.index[-1]
        exit_reason = 'eod'

    is_false_exit = False
    if 'time_' in str(exit_reason) or 'mom_fail_' in str(exit_reason):
        sub_after = df_trade[df_trade.index > exit_t]
        if not sub_after.empty:
            max_after_high = sub_after['high'].max()
            post_r = (max_after_high - buy_p) / init_risk
            if post_r >= 1.0:
                is_false_exit = True

    gross = (exit_p - buy_p) * qty
    chg = ZerodhaChargesCalculator.calculate_charges(buy_p, exit_p, qty)['total_charges']
    net = gross - chg
    duration = max(1.0, (exit_t - buy_dt).total_seconds() / 60.0)
    
    return {
        'gross': gross,
        'charges': chg,
        'net': net,
        'duration_min': duration,
        'exit_type': exit_reason,
        'is_false_exit': is_false_exit
    }

def main():
    trades = load_22_trades()
    print(f"Loaded {len(trades)} trades from July 27-29.", flush=True)
    
    unique_symbols = list(set([t['symbol'] for t in trades]))
    df_all = bulk_fetch_candles(unique_symbols)
    print("Bulk candle fetch complete.", flush=True)

    strategies = [
        ('Baseline (Current Engine)', 'baseline', None),
        ('Time Stagnation 30m', 'time_exit', 30),
        ('Time Stagnation 45m', 'time_exit', 45),
        ('Time Stagnation 60m', 'time_exit', 60),
        ('Time Stagnation 90m', 'time_exit', 90),
        ('Momentum Failure 30m', 'mfe_momentum_failure', 30),
        ('Momentum Failure 45m', 'mfe_momentum_failure', 45),
        ('Momentum Failure 60m', 'mfe_momentum_failure', 60),
    ]

    results = []

    for name, stype, param in strategies:
        tot_gross = 0.0
        tot_chg = 0.0
        tot_net = 0.0
        durations = []
        wins = 0
        losses = 0
        false_exits_count = 0
        gross_gains = 0.0
        gross_losses_sum = 0.0

        for t in trades:
            res = simulate_trade_strategy(t, df_all, stype, param)
            
            g = res['gross']
            c = res['charges']
            n = res['net']
            
            tot_gross += g
            tot_chg += c
            tot_net += n
            durations.append(res['duration_min'])
            
            if n > 0:
                wins += 1
                gross_gains += n
            else:
                losses += 1
                gross_losses_sum += abs(n)
                
            if res['is_false_exit']:
                false_exits_count += 1

        net_pf = (gross_gains / gross_losses_sum) if gross_losses_sum > 0 else 999.0
        win_rate = (wins / len(trades)) * 100.0
        expectancy = tot_net / len(trades)
        avg_dur = np.mean(durations)
        avg_win = (gross_gains / wins) if wins > 0 else 0.0
        avg_loss = (gross_losses_sum / losses) if losses > 0 else 0.0

        results.append({
            'Strategy': name,
            'Total Trades': len(trades),
            'Gross PnL (Rs)': round(tot_gross, 2),
            'Charges (Rs)': round(tot_chg, 2),
            'Net PnL (Rs)': round(tot_net, 2),
            'Net Win Rate (%)': round(win_rate, 1),
            'Net Profit Factor': round(net_pf, 2),
            'Expectancy (Rs/trade)': round(expectancy, 2),
            'Avg Winner (Rs)': round(avg_win, 2),
            'Avg Loser (Rs)': round(avg_loss, 2),
            'Avg Holding Time (min)': round(avg_dur, 1),
            'False Exits (Cut Winners)': false_exits_count
        })

    df_res = pd.DataFrame(results)
    print("\n" + "="*80, flush=True)
    print("COUNTERFACTUAL REPLAY RESULTS ACROSS ALL 22 TRADES (JULY 27-29)", flush=True)
    print("="*80, flush=True)
    print(df_res.to_string(index=False), flush=True)

    with open('d:/Antigravity/Stock Mobile/FinSight/backend/scratch/22_trades_counterfactual_summary.json', 'w') as f:
        json.dump(results, f, indent=2)

if __name__ == '__main__':
    main()
