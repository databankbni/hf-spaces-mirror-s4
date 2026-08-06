import os
import sys
import json
import pandas as pd
import numpy as np
from datetime import datetime, time
from ta.volatility import AverageTrueRange
from ta.trend import EMAIndicator
from ta.momentum import RSIIndicator
import yfinance as yf

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.orb_lab_engine import ORBLabEngine, calc_intraday_costs
from services.zerodha_charges import ZerodhaChargesCalculator

def simulate_historical_position(future_df, entry_p, sl_p, target_p, shares, slippage_pct, risk_amount, model_type):
    lowest_p = entry_p
    highest_p = entry_p
    exit_p = entry_p
    exit_reason = "TIME_EXIT"
    holding_mins = 0
    risk_per_share = max(entry_p - sl_p, entry_p * 0.005)
    
    curr_sl = sl_p

    for idx, (_, candle) in enumerate(future_df.iterrows()):
        holding_mins += 15 # using 15m candles
        c_high = float(candle["High"])
        c_low = float(candle["Low"])

        if c_low < lowest_p: lowest_p = c_low
        if c_high > highest_p: highest_p = c_high

        mfe_r = (highest_p - entry_p) / risk_per_share

        # Trailing Rules
        if model_type == "Current Trail":
            if mfe_r > 0:
                curr_sl = max(curr_sl, highest_p - risk_per_share)

        elif model_type == "Fixed genuine 2R":
            pass

        elif model_type == "Trail after +0.50R":
            if mfe_r >= 0.50:
                curr_sl = max(curr_sl, highest_p - risk_per_share)

        elif model_type == "Trail after +0.75R":
            if mfe_r >= 0.75:
                curr_sl = max(curr_sl, highest_p - risk_per_share)

        elif model_type == "Trail after +1.00R":
            if mfe_r >= 1.00:
                curr_sl = max(curr_sl, highest_p - risk_per_share)

        elif model_type == "Trail after +1.25R":
            if mfe_r >= 1.25:
                curr_sl = max(curr_sl, highest_p - risk_per_share)

        elif model_type == "Trail after +1.50R":
            if mfe_r >= 1.50:
                curr_sl = max(curr_sl, highest_p - risk_per_share)

        elif model_type == "BE +1R / Trail +1.5R":
            if mfe_r >= 1.50:
                curr_sl = max(curr_sl, highest_p - risk_per_share)
            elif mfe_r >= 1.00:
                curr_sl = max(curr_sl, entry_p)

        hit_sl = c_low <= curr_sl
        hit_tgt = c_high >= target_p

        if hit_sl and hit_tgt:
            exit_p = curr_sl * (1.0 - slippage_pct)
            exit_reason = "AMBIGUOUS_SL_FIRST"
            break
        elif hit_sl:
            exit_p = curr_sl * (1.0 - slippage_pct)
            exit_reason = "STOP_LOSS"
            break
        elif hit_tgt:
            exit_p = target_p * (1.0 - slippage_pct)
            exit_reason = "TARGET"
            break

        # Cutoff at 15:15 IST / EOD
        candle_dt = idx if isinstance(idx, datetime) else None
        if candle_dt and candle_dt.time() >= time(15, 15):
            exit_p = float(candle["Close"])
            exit_reason = "FORCED_EXIT_1515"
            break

    mae_r = (lowest_p - entry_p) / risk_per_share
    mfe_r = (highest_p - entry_p) / risk_per_share

    gross_pnl = (exit_p - entry_p) * shares
    costs = ZerodhaChargesCalculator.calculate_charges(entry_p, exit_p, shares)['total_charges'] + (entry_p + exit_p) * shares * slippage_pct
    net_pnl = gross_pnl - costs

    gross_r = gross_pnl / max(1.0, risk_amount)
    net_r = net_pnl / max(1.0, risk_amount)

    return {
        "entry_price": entry_p,
        "exit_price": exit_p,
        "exit_reason": exit_reason,
        "holding_mins": holding_mins,
        "gross_pnl": gross_pnl,
        "total_costs": costs,
        "net_pnl": net_pnl,
        "gross_r": round(gross_r, 2),
        "net_r": round(net_r, 2),
        "mae_r": round(mae_r, 2),
        "mfe_r": round(mfe_r, 2)
    }

def calculate_dual_metrics_full(trade_results):
    total_gross_pnl = sum(t['gross_pnl'] for t in trade_results)
    total_net_pnl = sum(t['net_pnl'] for t in trade_results)
    total_charges = sum(t['total_costs'] for t in trade_results)
    
    gross_wins = [t['gross_pnl'] for t in trade_results if t['gross_pnl'] > 0]
    gross_losses = [abs(t['gross_pnl']) for t in trade_results if t['gross_pnl'] < 0]
    
    net_wins = [t['net_pnl'] for t in trade_results if t['net_pnl'] > 0]
    net_losses = [abs(t['net_pnl']) for t in trade_results if t['net_pnl'] < 0]
    
    gross_pf = sum(gross_wins) / max(0.01, sum(gross_losses)) if gross_losses else (99.0 if gross_wins else 0.0)
    net_pf = sum(net_wins) / max(0.01, sum(net_losses)) if net_losses else (99.0 if net_wins else 0.0)
    
    n_trades = len(trade_results)
    gross_exp_rs = total_gross_pnl / max(1, n_trades)
    net_exp_rs = total_net_pnl / max(1, n_trades)
    
    gross_avg_r = float(np.mean([t['gross_r'] for t in trade_results])) if trade_results else 0.0
    net_avg_r = float(np.mean([t['net_r'] for t in trade_results])) if trade_results else 0.0
    
    gross_avg_win = float(np.mean(gross_wins)) if gross_wins else 0.0
    gross_avg_loss = float(np.mean(gross_losses)) if gross_losses else 0.0
    
    net_avg_win = float(np.mean(net_wins)) if net_wins else 0.0
    net_avg_loss = float(np.mean(net_losses)) if net_losses else 0.0
    
    gross_win_rate = (len(gross_wins) / max(1, n_trades)) * 100.0
    net_win_rate = (len(net_wins) / max(1, n_trades)) * 100.0
    
    equity_curve = np.cumsum([t['net_pnl'] for t in trade_results])
    peak = np.maximum.accumulate(equity_curve)
    drawdowns = peak - equity_curve
    max_dd = float(np.max(drawdowns)) if len(drawdowns) > 0 else 0.0

    return {
        "n_trades": n_trades,
        "max_drawdown": round(max_dd, 2),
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
    print("=== MULTI-WEEK EXPANDED HISTORICAL STUDY ON NIFTY 200 SIGNALS ===")
    lab = ORBLabEngine()
    tickers = lab.nifty200_tickers[:30] # Top 30 liquid Nifty 200 stocks for fast comprehensive sample
    
    slippage_pct = 0.0005
    signal_candidates = []
    
    print(f"Fetching 60-day historical intraday candles for top {len(tickers)} Nifty 200 tickers...")
    
    for ticker in tickers:
        try:
            df = yf.Ticker(ticker).history(period="60d", interval="15m")
            if df.empty or len(df) < 30:
                continue

            if df.index.tz is not None:
                df.index = df.index.tz_convert('Asia/Kolkata')

            df["EMA9"] = EMAIndicator(close=df["Close"], window=9).ema_indicator()
            df["EMA21"] = EMAIndicator(close=df["Close"], window=21).ema_indicator()
            df["RSI"] = RSIIndicator(close=df["Close"], window=14).rsi()
            df["ATR"] = AverageTrueRange(high=df["High"], low=df["Low"], close=df["Close"], window=14).average_true_range()
            df["VWAP"] = (df["High"] + df["Low"] + df["Close"]).cumsum() / (np.arange(len(df)) + 1)
            df["Vol_Avg"] = df["Volume"].rolling(5).mean()

            # Group by date to find ORB signals per trading day
            grouped = df.groupby(df.index.date)
            for date_val, group_df in grouped:
                if len(group_df) < 5:
                    continue
                    
                orb_high = group_df["High"].iloc[:1].max() # First 15m candle high
                orb_low = group_df["Low"].iloc[:1].min()

                for i in range(1, min(len(group_df) - 1, 10)): # Morning signals up to 12:00
                    candle = group_df.iloc[i]
                    next_candle = group_df.iloc[i + 1]

                    close_p = float(candle["Close"])
                    vol = float(candle.get("Volume", 1000))
                    vol_avg = float(candle.get("Vol_Avg", vol))
                    rvol = vol / max(1.0, vol_avg)
                    rsi_val = float(candle.get("RSI", 50))
                    atr_val = float(candle.get("ATR", close_p * 0.015))
                    if np.isnan(atr_val) or atr_val <= 0: atr_val = close_p * 0.015

                    c1_orb = close_p > orb_high
                    c2_vwap = close_p > float(candle.get("VWAP", close_p))
                    c3_ema = float(candle.get("EMA9", 0)) > float(candle.get("EMA21", 0))
                    c4_rvol = rvol >= 1.2
                    c5_sector = True
                    c6_nifty = True
                    c7_rsi = rsi_val > 50 if not np.isnan(rsi_val) else True

                    score = sum([c1_orb, c2_vwap, c3_ema, c4_rvol, c5_sector, c6_nifty, c7_rsi])
                    extension_dist = (close_p - orb_high) / max(0.01, atr_val)

                    if score >= 5 and extension_dist <= 0.6:
                        entry_p = float(next_candle["Open"]) * (1.0 + slippage_pct)
                        sl_p = min(entry_p - (0.5 * atr_val), orb_low)
                        if sl_p >= entry_p:
                            sl_p = entry_p - (1.0 * atr_val)
                        risk_per_share = max(entry_p - sl_p, entry_p * 0.005)
                        target_p = entry_p + (2.0 * risk_per_share)

                        # Slice future candles for position replay
                        match_idx = list(group_df.index).index(candle.name)
                        future_df = group_df.iloc[match_idx + 1:]

                        signal_candidates.append({
                            "symbol": ticker,
                            "date": str(date_val),
                            "entry_price": entry_p,
                            "sl_price": sl_p,
                            "target_price": target_p,
                            "risk_per_share": risk_per_share,
                            "future_df": future_df
                        })
        except Exception:
            continue

    print(f"Total Multi-Week Qualified Signals Found: {len(signal_candidates)}")
    
    models = [
        "Current Trail",
        "Fixed genuine 2R",
        "Trail after +0.50R",
        "Trail after +0.75R",
        "Trail after +1.00R",
        "Trail after +1.25R",
        "Trail after +1.50R",
        "BE +1R / Trail +1.5R"
    ]
    
    capitals = [20000.0, 5000.0, 2000.0]
    all_capital_reports = {}
    
    for cap in capitals:
        risk_pct = 0.0025
        print(f"\n==========================================================================")
        print(f"=== EXPANDED STUDY RESULT AT CAPITAL = Rs. {cap:,.0f} ===")
        print(f"==========================================================================")
        
        cap_results = []
        
        for m in models:
            trade_results = []
            skipped_count = 0
            
            for sig in signal_candidates:
                risk_amount = cap * risk_pct
                entry_p = sig['entry_price']
                risk_per_share = sig['risk_per_share']
                
                qty_risk = int(risk_amount // risk_per_share)
                affordable_qty = int(cap // entry_p)
                
                if affordable_qty <= 0:
                    skipped_count += 1
                    continue
                    
                target_qty = qty_risk if qty_risk > 0 else 1
                shares = min(target_qty, affordable_qty)
                
                if shares <= 0:
                    skipped_count += 1
                    continue
                    
                pos_sim = simulate_historical_position(
                    sig['future_df'], entry_p, sig['sl_price'], sig['target_price'], shares, slippage_pct, risk_amount, m
                )
                trade_results.append(pos_sim)

            metrics = calculate_dual_metrics_full(trade_results)
            metrics["model"] = m
            metrics["capital"] = cap
            metrics["skipped_count"] = skipped_count
            cap_results.append(metrics)

        # Sort by Net Expectancy (Rs) descending
        sorted_reports = sorted(cap_results, key=lambda x: x['net']['expectancy_rs'], reverse=True)
        all_capital_reports[f"Rs_{int(cap)}"] = sorted_reports
        
        print(f"{'Exit Model':<22} | {'Traded':<6} | {'Gross P&L':<10} | {'Gross PF':<8} | {'Net P&L':<10} | {'Net PF':<7} | {'Net Exp (Rs)':<12} | {'Net Win%':<8}")
        print("-" * 115)
        for r in sorted_reports:
            m_name = r['model']
            n_tr = r['n_trades']
            g = r['gross']
            n = r['net']
            print(f"{m_name:<22} | {n_tr:<6} | Rs.{g['pnl']:<7.2f} | {g['pf']:<8.2f} | Rs.{n['pnl']:<7.2f} | {n['pf']:<7.2f} | Rs.{n['expectancy_rs']:<9.2f} | {n['win_rate']:<5.1f}%")

    os.makedirs("scratch", exist_ok=True)
    with open("scratch/multiweek_historical_exit_study.json", "w", encoding="utf-8") as f:
        json.dump(all_capital_reports, f, indent=2)

if __name__ == '__main__':
    main()
