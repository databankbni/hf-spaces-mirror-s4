import json
import os
from pathlib import Path
from collections import Counter

BASE_DIR = Path(r"d:\10.ANTIGRAVITY\Stock Mobile\backend")
RESULTS_DIR = BASE_DIR / "backtester" / "results"
LATEST_JSON = RESULTS_DIR / "latest.json"

def main():
    if not LATEST_JSON.exists():
        print("No latest.json found.")
        return

    with open(LATEST_JSON, "r") as f:
        data = json.load(f)

    trades = data.get("trade_log", [])
    if not trades:
        print("No trades found.")
        return

    failures = []
    
    for t in trades:
        # We only care about exit trades
        if t['action'] in ['SELL', 'SELL_PARTIAL']:
            hold_days = t.get('hold_days', 999)
            pnl = t.get('pnl', 0)
            
            # 0-5 day losers
            if hold_days <= 5 and pnl < 0:
                failures.append(t)
                
    if not failures:
        print("No 0-5 day failures found!")
        return
        
    print(f"--- FAILURE DIAGNOSIS (0-5 Day Losers) ---")
    print(f"Total Failures Analyzed: {len(failures)}\n")
    
    # Aggregators
    reasons = Counter()
    regimes = Counter()
    scores = Counter()
    sectors = Counter()
    rsi_depths = []
    vol_ratios = []
    rel_strengths = []
    
    for f in failures:
        reasons[f.get('reason', 'Unknown')] += 1
        regimes[f.get('regime', 'Unknown')] += 1
        scores[f.get('entry_score', 0)] += 1
        sectors[f.get('sector', 'Unknown')] += 1
        
        # Metadata
        rsi = f.get('rsi_depth')
        vol = f.get('vol_ratio')
        rs = f.get('rel_strength')
        
        if rsi is not None: rsi_depths.append(rsi)
        if vol is not None: vol_ratios.append(vol)
        if rs is not None: rel_strengths.append(rs)
        
    print("EXIT REASONS:")
    for k, v in reasons.most_common(): print(f"  {k}: {v}")
    
    print("\nREGIMES:")
    for k, v in regimes.most_common(): print(f"  {k}: {v}")
    
    print("\nENTRY SCORES:")
    for k, v in scores.most_common(): print(f"  {k}: {v}")
    
    print("\nSECTORS:")
    for k, v in sectors.most_common(): print(f"  {k}: {v}")
    
    print("\nMETADATA AVERAGES:")
    if rsi_depths: print(f"  Avg RSI Depth (lower=more oversold): {sum(rsi_depths)/len(rsi_depths):.2f}")
    if vol_ratios: print(f"  Avg Vol Ratio (higher=stronger vol): {sum(vol_ratios)/len(vol_ratios):.2f}")
    if rel_strengths: print(f"  Avg Rel Strength (vs Nifty 20d): {sum(rel_strengths)/len(rel_strengths):.4f}")
    
if __name__ == "__main__":
    main()
