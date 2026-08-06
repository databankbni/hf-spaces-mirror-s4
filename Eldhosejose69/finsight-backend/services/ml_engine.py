import pandas as pd
import numpy as np

def calculate_fundamental_score(info: dict) -> float:
    """
    Calculates a normalized fundamental score (0 to 1) based on key metrics.
    """
    score = 0
    max_score = 5

    if info:
        # P/E Ratio (Lower is better, typically)
        pe = info.get('trailingPE', 999)
        if pe > 0 and pe < 20: score += 1
        elif pe >= 20 and pe < 30: score += 0.5

        # PEG Ratio (Lower than 1 is excellent)
        peg = info.get('pegRatio', 999)
        if peg > 0 and peg < 1.5: score += 1

        # ROE (Higher is better)
        roe = info.get('returnOnEquity', 0)
        if roe > 0.15: score += 1

        # Revenue Growth
        rev_growth = info.get('revenueGrowth', 0)
        if rev_growth > 0.10: score += 1

        # Debt/Equity
        de = info.get('debtToEquity', 999)
        if de < 100: score += 1 # Often represented as percentage

    return score / max_score if max_score > 0 else 0

def estimate_target_and_duration(df: pd.DataFrame, current_rsi: float, close: float, sma_200: float) -> tuple[float, float]:
    """
    Estimates the realistic target price upside pct and average duration (in days)
    to reach that target, based on historical setup triggers for this stock.
    """
    is_setup = close > sma_200 and current_rsi < 30
    
    durations = []
    gains = []
    
    n = len(df)
    # Determine the setup trigger threshold based on current RSI level
    threshold = 30
    if is_setup:
        if current_rsi < 10:
            threshold = 10
        elif current_rsi < 20:
            threshold = 20
            
    # Scan historical data for setups
    for i in range(15, n - 15):
        row = df.iloc[i]
        c = row['Close']
        s_200 = row.get('SMA_200', 0)
        r_2 = row.get('RSI_2', 50)
        s_5 = row.get('SMA_5', 0)
        
        # We only check valid setup days
        if s_200 > 0 and c > s_200 and r_2 < threshold and c < s_5:
            entry_price = c
            # Look ahead for up to 15 trading days
            for k in range(i + 1, min(i + 16, n)):
                future_row = df.iloc[k]
                future_close = future_row['Close']
                # Exit condition: Close crosses above SMA_5 (Take Profit)
                if future_close > future_row.get('SMA_5', 0):
                    durations.append(k - i)
                    gains.append((future_close - entry_price) / entry_price)
                    break
                # Or stop loss hit (-2.5%)
                elif (future_close - entry_price) / entry_price < -0.025:
                    durations.append(k - i)
                    gains.append((future_close - entry_price) / entry_price)
                    break

    pos_gains = [g for g in gains if g > 0]
    
    if len(durations) >= 3:
        avg_duration = float(np.mean(durations))
        avg_gain = float(np.mean(pos_gains)) if pos_gains else float(np.mean(gains))
    else:
        # Fallback values if not enough historical setups found
        if current_rsi < 10:
            avg_duration = 2.1
            avg_gain = 0.038
        elif current_rsi < 20:
            avg_duration = 2.9
            avg_gain = 0.026
        else:
            avg_duration = 4.5
            avg_gain = 0.018
            
    # If the stock is NOT in a setup currently, we use standard estimation
    if not is_setup:
        avg_gain = 0.05
        avg_duration = 6.0

    # Ensure bounds are reasonable
    avg_duration = max(1.0, min(10.0, avg_duration))
    avg_gain = max(0.01, min(0.15, avg_gain))
    
    return avg_gain, avg_duration

def rank_stocks(stock_data: dict, regime: str = "Bull") -> list[dict]:
    """
    Ranks a list of stocks by running BOTH Sniper and Trend Scalping strategies.
    Dynamic blending determines the final_score based on the Regime.
    stock_data is a dict of ticker -> { 'df': pd.DataFrame, 'info': dict, 'sentiment': dict }
    """
    rankings = []
    
    for ticker, data in stock_data.items():
        df = data.get('df')
        info = data.get('info', {})
        sentiment = data.get('sentiment', {})
        
        if df is None or df.empty or len(df) < 50:
            continue
            
        latest = df.iloc[-1]
        close = latest['Close']
        sma_200 = latest.get('SMA_200', 0)
        rsi_2 = latest.get('RSI_2', 50)
        atr = latest.get('ATR', 0)
        volatility = atr / close if close > 0 else 0
        
        # Fundamental & Sentiment
        fund_score = calculate_fundamental_score(info)
        sent_val = sentiment.get('raw_score', 0)
        sent_score = 0.5 + (sent_val / 2)
        
        is_green = bool(latest['Close'] > latest['Open'])
        
        # ──────────────────────────────────────────────────────────────────────────
        # STRATEGY 1: SNIPER (Mean Reversion)
        # ──────────────────────────────────────────────────────────────────────────
        sniper_tech = 0.05
        rsi_5 = latest.get('RSI_5', 50)
        prev_rsi_2 = df.iloc[-2].get('RSI_2', 50) if len(df) > 1 else 50
        prev_rsi_5 = df.iloc[-2].get('RSI_5', 50) if len(df) > 1 else 50
        
        rsi_crossed = (prev_rsi_2 < prev_rsi_5) and (rsi_2 > rsi_5)
        
        if close > sma_200:
            if (rsi_crossed or rsi_2 > 25) and prev_rsi_2 < 25 and is_green:
                sniper_tech = 0.98 # Confirmed reversal
            elif rsi_2 < 25 and is_green:
                sniper_tech = 0.85
            elif rsi_2 < 20:
                sniper_tech = 0.60 # Unconfirmed dip
            
        # Selectivity gate
        if close < sma_200: sniper_tech *= 0.1 
            
        sniper_score = (sniper_tech * 0.8) + (fund_score * 0.2)
        if rsi_2 > 30: sniper_score = 0.01

        # ──────────────────────────────────────────────────────────────────────────
        # STRATEGY 2: TREND SCALPING (Confluence + EMC)
        # ──────────────────────────────────────────────────────────────────────────
        trend_tech = 0.40
        adx = latest.get('ADX', 0)
        di_plus = latest.get('DI_Plus', 0)
        di_minus = latest.get('DI_Minus', 0)
        
        # 1. Trend validation
        if adx > 25 and di_plus > di_minus:
            trend_tech += 0.25
        elif di_minus > di_plus:
            trend_tech -= 0.25
        if adx > 40:
            trend_tech -= 0.10 # Climax
            
        # 2. Volume validation
        volume = latest.get('Volume', 0)
        vol_sma = latest.get('Vol_SMA_20', 1)
        if volume > 1.5 * vol_sma: trend_tech += 0.20
        elif is_green and volume < 0.8 * vol_sma: trend_tech -= 0.15
        
        # 3. Volatility Check
        if volatility > 0.035: trend_tech -= 0.15
        elif volatility < 0.015: trend_tech += 0.10
        
        # 4. Long-term trend
        if close > sma_200: trend_tech += 0.15
        else: trend_tech -= 0.30
            
        trend_tech = max(0.0, min(1.0, trend_tech))
        
        # Volatility-Neutral Rank (Phase 7C logic)
        # We use True Penalty (30 - RSI) / (ATR / Close) to prioritize deep dips safely
        true_penalty = (30.0 - rsi_2) / (volatility + 0.0001) if rsi_2 < 30 else 0
        normalized_boost = min(0.20, true_penalty * 0.01) # Small boost based on phase 7c depth
        
        trend_score = (trend_tech * 0.7) + (fund_score * 0.2) + normalized_boost
        
        # Overbought Guards
        rsi_14 = latest.get('RSI', 50)
        if rsi_14 > 75 or rsi_2 > 80:
            trend_score = min(0.15, trend_score)
            
        # ──────────────────────────────────────────────────────────────────────────
        # DYNAMIC ALLOCATION (Regime Switching)
        # ──────────────────────────────────────────────────────────────────────────
        # If Bull Regime: Both strategies work well. Sniper handles sharp dips, Trend handles consolidations.
        # If Sideways: Trend Scalping shines (Phase 7C proven PF 3.21)
        # If Bear: Cash
        
        if regime == "Bear":
            final_score = 0.0
            primary_strategy = "None"
        elif regime == "Sideways":
            # Favor Trend Scalping in Sideways (it avoids chop better)
            trend_score *= 1.1 
            final_score = max(sniper_score, trend_score)
            primary_strategy = "Trend Scalping" if trend_score >= sniper_score else "Sniper"
        else:
            final_score = max(sniper_score, trend_score)
            primary_strategy = "Trend Scalping" if trend_score >= sniper_score else "Sniper"
            
        final_score = min(1.0, final_score)
                
        # ──────────────────────────────────────────────────────────────────────────
        # METADATA & LABELS
        # ──────────────────────────────────────────────────────────────────────────
        sent_label = "Neutral"
        if sent_val > 0.2: sent_label = "Positive"
        elif sent_val < -0.2: sent_label = "Negative"
        # Change Pct
        change_pct = 0
        if len(df) > 1:
            prev_close = df.iloc[-2]['Close']
            if prev_close > 0:
                change_pct = ((latest['Close'] - prev_close) / prev_close) * 100

        # Target Price & Duration calculation
        avg_gain, avg_duration = estimate_target_and_duration(df, rsi_2, close, sma_200)
        target_price = latest['Close'] * (1 + avg_gain)
        upside_pct = avg_gain * 100

        # Recommendation logic
        score_val = final_score * 100
        if rsi_2 > 70:
            recommendation = "HOLD (Wait for RSI Cool-off)"
        elif score_val >= 70:
            recommendation = f"STRONG BUY ({primary_strategy})"
        elif score_val >= 50:
            recommendation = "BUY"
        else:
            recommendation = "HOLD"

        if rsi_2 < 8: 
            est_duration = "1-3 Days (Explosive)"
            max_holding_days = 3
        elif rsi_2 < 15: 
            est_duration = "2-4 Days (Quick)"
            max_holding_days = 4
        else: 
            est_duration = "4-7 Days (Stable)"
            max_holding_days = 7

        if volatility * 100 > 3.5: risk_level = "High"
        elif volatility * 100 > 1.8: risk_level = "Medium"
        else: risk_level = "Low"

        volume_surge = bool(volume > vol_sma * 1.2)
        confidence = 100 - (abs(trend_tech - fund_score) * 30)
        if rsi_2 < 15: confidence += 10
        confidence = min(98, max(40, confidence))

        rankings.append({
            "ticker": ticker,
            "name": info.get("shortName", ticker),
            "sector": info.get("sector", "Other"),
            "industry": info.get("industry", "Other"),
            "final_score": float(score_val),
            "sniper_score": float(sniper_score * 100),
            "trend_score": float(trend_score * 100),
            "primary_strategy": primary_strategy,
            "tech_score": float(trend_tech * 100),
            "fund_score": float(fund_score * 100),
            "sent_score": float(sent_score * 100),
            "risk_score": 0.0,
            "confidence": float(confidence),
            "price": float(close),
            "target_price": float(target_price),
            "upside_pct": float(upside_pct),
            "recommendation": recommendation,
            "change_pct": float(change_pct),
            "rsi": float(rsi_2),
            "adx": float(adx),
            "volume": int(volume),
            "sentiment_label": str(sent_label),
            "is_bullish": bool(latest.get('Golden_Cross', 0) == 1),
            "est_duration": est_duration,
            "max_holding_days": int(max_holding_days),
            "risk_level": risk_level,
            "volume_surge": volume_surge
        })
        
    return sorted(rankings, key=lambda x: x['final_score'], reverse=True)
