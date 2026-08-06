import sys, json
import pandas as pd

sys.path.insert(0, 'd:/Antigravity/Stock Mobile/FinSight/backend')
from database import supabase_client

dates = ['2026-07-27', '2026-07-28', '2026-07-29']
all_orders = []
for d in dates:
    res = supabase_client.table('trading_orders').select('*').gte('timestamp', f'{d}T00:00:00Z').lte('timestamp', f'{d}T23:59:59Z').order('timestamp').execute()
    all_orders.extend(res.data)

trades_by_key = {}
for o in all_orders:
    d_str = o['timestamp'][:10]
    sym = o['symbol']
    key = f'{d_str}_{sym}'
    if key not in trades_by_key:
        trades_by_key[key] = {'date': d_str, 'symbol': sym, 'buy': None, 'sell': None}
    if o['order_type'] == 'buy':
        trades_by_key[key]['buy'] = o
    elif o['order_type'] == 'sell':
        trades_by_key[key]['sell'] = o

rows = []
for k, t in trades_by_key.items():
    b = t['buy']
    s = t['sell']
    if not b or not s: continue
    
    b_utc = pd.to_datetime(b['timestamp'])
    s_utc = pd.to_datetime(s['timestamp'])
    
    ist_tz = pd.DatetimeIndex([b_utc]).tz_convert('Asia/Kolkata')[0]
    ist_sell = pd.DatetimeIndex([s_utc]).tz_convert('Asia/Kolkata')[0]
    
    base_dur = (ist_sell - ist_tz).total_seconds() / 60.0
    
    elig_90 = ist_tz + pd.Timedelta(minutes=90)
    
    if base_dur > 90.0:
        cf_dur = 90.0
        cf_reason = 'STAGNATION_90M'
        cf_exit_t = elig_90.strftime('%H:%M:%S')
    else:
        cf_dur = base_dur
        cf_reason = 'BASELINE_LIVE_EXIT'
        cf_exit_t = ist_sell.strftime('%H:%M:%S')
        
    rows.append({
        'Symbol': t['symbol'],
        'Date': t['date'],
        'Entry (IST)': ist_tz.strftime('%H:%M:%S'),
        'Baseline Exit (IST)': ist_sell.strftime('%H:%M:%S'),
        'Baseline Dur (min)': round(base_dur, 1),
        'CF 90m Exit (IST)': cf_exit_t,
        'CF Dur (min)': round(cf_dur, 1),
        'CF Exit Reason': cf_reason
    })

df = pd.DataFrame(rows)
print(df.to_string(index=False))
print('\n=== SUMMARY HOLDING TIMES ===')
print(f'Actual Baseline Avg Holding Time: {df["Baseline Dur (min)"].mean():.1f} mins')
print(f'True 90m Stagnation Avg Holding Time: {df["CF Dur (min)"].mean():.1f} mins')
