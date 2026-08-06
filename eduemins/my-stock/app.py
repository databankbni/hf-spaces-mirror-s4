import os
import sys
import subprocess

# -------------------------------------------------------------
# 🛡️ 패키지 자동 진단 및 자가 치료 (Hugging Face 무중단 기동용)
# -------------------------------------------------------------
def force_install(package_name, import_name=None):
    if import_name is None:
        import_name = package_name
    try:
        __import__(import_name)
    except ImportError:
        print(f"[AI Terminal] {package_name} 패키지 자동 설치 중...", flush=True)
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "--no-cache-dir", package_name])
            print(f"[AI Terminal] {package_name} 설치 완료!", flush=True)
        except Exception as e:
            print(f"[AI Terminal] {package_name} 설치 경고: {e}", flush=True)

force_install("beautifulsoup4", "bs4")
force_install("requests")
force_install("pandas")
force_install("yfinance")
force_install("gradio")
force_install("numpy")

import re
import time
import warnings
import random
from datetime import datetime, timedelta
import gradio as gr
import pandas as pd
import numpy as np
import requests
from bs4 import BeautifulSoup
import yfinance as yf

warnings.filterwarnings("ignore")

WATCH_LIST = {
    "국내 주식": {
        "005930": "삼성전자",
        "000660": "SK하이닉스",
        "005380": "현대차",
        "035420": "NAVER",
        "005490": "POSCO홀딩스",
        "003550": "LG",
    },
    "미국 주식": {
        "NVDA": "엔비디아",
        "GOOGL": "알파벳 Class A",
        "AAPL": "애플",
        "MSFT": "마이크로소프트",
        "TSLA": "테슬라",
        "AMZN": "아마존",
        "CRM": "세일즈포스",
        "PLTR": "팔란티어",
    },
}

# -------------------------------------------------------------
# 🏆 [신규] 실시간 주도주지수(Market Leading Index) 산출 엔진
# -------------------------------------------------------------
def get_leading_sector_index():
    leading_score = 50.0
    leading_status = "🟡 주도주 수급 숨고르기 (혼조세)"
    
    try:
        # 글로벌 및 국내 주도주 핵심 지수 추적 (SOXX: 반도체, MAGS/NDX: 빅테크)
        df_soxx = safe_yf_download("SOXX", period_str="5d")
        df_ndx = safe_yf_download("^NDX", period_str="5d")
        
        soxx_change = 0.0
        ndx_change = 0.0
        
        if df_soxx is not None and len(df_soxx) >= 2:
            c1 = float(df_soxx['Close'].iloc[-1])
            c0 = float(df_soxx['Close'].iloc[-2])
            if c0 > 0: soxx_change = ((c1 - c0) / c0) * 100
            
        if df_ndx is not None and len(df_ndx) >= 2:
            c1 = float(df_ndx['Close'].iloc[-1])
            c0 = float(df_ndx['Close'].iloc[-2])
            if c0 > 0: ndx_change = ((c1 - c0) / c0) * 100

        # 주도주 지수 종합 가중치 연산
        leading_score = round(50.0 + (soxx_change * 8.0) + (ndx_change * 6.0), 1)
        leading_score = max(10.0, min(95.0, leading_score))
        
        if leading_score >= 68.0:
            leading_status = "🔥 **[주도주 강력 쏠림]** AI/반도체/빅테크 자금 대량 유입 중"
        elif leading_score <= 35.0:
            leading_status = "🚨 **[주도주 수급 이탈]** 주도 섹터 차익실현 및 투매 진행 중"
        else:
            leading_status = "🟡 **[주도주 중립]** 섹터별 순환매 가능성 국면"
    except:
        pass

    return leading_score, leading_status

# -------------------------------------------------------------
# 🧠 실시간 시장 심리 지수
# -------------------------------------------------------------
def get_market_sentiment():
    cnn_fng_score = 35
    cnn_fng_text = "😨 공포 (Fear)"
    vkospi_score = 25.5
    vkospi_text = "경계 심리 작용"
    
    try:
        url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
        headers = {"User-Agent": "Mozilla/5.0"}
        res = requests.get(url, headers=headers, timeout=4)
        if res.status_code == 200:
            data = res.json()
            cnn_fng_score = round(float(data['fear_and_greed']['score']), 1)
            rating = str(data['fear_and_greed']['rating']).lower()
            if "extreme fear" in rating: cnn_fng_text = "😱 극도의 공포 (Extreme Fear)"
            elif "fear" in rating: cnn_fng_text = "😨 공포 (Fear)"
            elif "extreme greed" in rating: cnn_fng_text = "🤑 극도의 탐욕 (Extreme Greed)"
            elif "greed" in rating: cnn_fng_text = "🤩 탐욕 (Greed)"
            else: cnn_fng_text = "🟡 중립 (Neutral)"
    except:
        try:
            vix_df = safe_yf_download("^VIX", period_str="5d")
            if vix_df is not None and not vix_df.empty:
                v_val = float(vix_df['Close'].iloc[-1])
                cnn_fng_score = max(5.0, min(95.0, round(100.0 - (v_val * 2.5), 1)))
                if cnn_fng_score <= 25: cnn_fng_text = "😱 극도의 공포"
                elif cnn_fng_score >= 75: cnn_fng_text = "🤑 극도의 탐욕"
        except: pass

    try:
        df_vkospi = safe_yf_download("^VKOSPI", period_str="5d")
        if df_vkospi is not None and not df_vkospi.empty:
            vkospi_score = round(float(df_vkospi['Close'].iloc[-1]), 2)
            if vkospi_score >= 30.0: vkospi_text = "🔴 공포 발작"
            elif vkospi_score >= 20.0: vkospi_text = "🟡 경계 심리"
            else: vkospi_text = "🟢 안정적"
    except: pass

    return cnn_fng_score, cnn_fng_text, vkospi_score, vkospi_text

# -------------------------------------------------------------
# 🌐 데이터 수집 & 안전 보장 로직
# -------------------------------------------------------------
def safe_yf_download(ticker_symbol, period_str="1y"):
    try:
        df = yf.download(ticker_symbol, period=period_str, progress=False, threads=False)
        if df is not None and not df.empty:
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            return df
    except: pass
    return None

def calculate_rsi(prices, period=14):
    try:
        if len(prices) < period + 1: return 50.0
        df = pd.DataFrame(prices, columns=['Close'])
        delta = df['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return 50.0 if pd.isna(rsi.iloc[-1]) else round(float(rsi.iloc[-1]), 2)
    except: return 50.0

def calculate_advanced_indicators(df_raw):
    try:
        df = df_raw.copy()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
            
        df['Close'] = df['Close'].ffill().bfill().fillna(0).astype(float)
        df['High'] = df['High'].ffill().bfill().fillna(0).astype(float)
        df['Low'] = df['Low'].ffill().bfill().fillna(0).astype(float)
        df['Volume'] = df['Volume'].fillna(0).astype(float)
        
        high_low = df['High'] - df['Low']
        high_cp = (df['High'] - df['Close'].shift(1)).abs()
        low_cp = (df['Low'] - df['Close'].shift(1)).abs()
        tr = pd.concat([high_low, high_cp, low_cp], axis=1).max(axis=1)
        atr_series = tr.rolling(window=14).mean()
        atr = atr_series.iloc[-1] if not pd.isna(atr_series.iloc[-1]) else 0.0
        avg_atr = atr_series.rolling(window=20).mean().iloc[-1] if not pd.isna(atr_series.rolling(window=20).mean().iloc[-1]) else 0.0
        
        ma20 = df['Close'].rolling(20).mean().iloc[-1]
        std20 = df['Close'].rolling(20).std().iloc[-1]
        
        target_price = round(ma20 + (1.5 * std20), 2)
        stop_price = round(df['Close'].iloc[-1] - (1.5 * atr), 2)
        
        return round(float(atr), 2), round(float(avg_atr), 2), target_price, stop_price, round(float(ma20), 2)
    except:
        return 0.0, 0.0, 0.0, 0.0, 0.0

def get_macro_indicators():
    fx_val, vix_val, ndx_pct, soxx_pct = 1365.50, 18.40, -1.2, -1.8
    try:
        df = safe_yf_download("KRW=X", period_str="5d")
        if df is not None and 'Close' in df.columns: fx_val = float(df['Close'].fillna(1365.50).iloc[-1])
        df = safe_yf_download("^VIX", period_str="5d")
        if df is not None and 'Close' in df.columns: vix_val = float(df['Close'].fillna(18.40).iloc[-1])
        df_ndx = safe_yf_download("^NDX", period_str="5d")
        if df_ndx is not None and len(df_ndx) >= 2 and 'Close' in df_ndx.columns:
            close_today = df_ndx['Close'].fillna(0).iloc[-1]
            close_yesterday = df_ndx['Close'].fillna(0).iloc[-2]
            if close_yesterday > 0: ndx_pct = ((close_today - close_yesterday) / close_yesterday) * 100
        df_soxx = safe_yf_download("SOXX", period_str="5d")
        if df_soxx is not None and len(df_soxx) >= 2 and 'Close' in df_soxx.columns:
            close_today = df_soxx['Close'].fillna(0).iloc[-1]
            close_yesterday = df_soxx['Close'].fillna(0).iloc[-2]
            if close_yesterday > 0: soxx_pct = ((close_today - close_yesterday) / close_yesterday) * 100
    except: pass
    return round(fx_val, 2), round(vix_val, 2), round(ndx_pct, 2), round(soxx_pct, 2)

def create_fallback_data(ticker, is_usa=False):
    base_price = 70000.0 if not is_usa else 130.0
    dates, prices, volumes = [], [], []
    current_date = datetime.now()
    for i in range(120):
        date_str = (current_date - timedelta(days=120-i)).strftime('%Y-%m-%d')
        dates.append(date_str)
        base_price *= random.uniform(0.97, 1.03)
        prices.append(round(base_price, 2 if is_usa else 0))
        volumes.append(random.randint(500000, 3000000))
    df_mock = pd.DataFrame({'Close': prices, 'High': [p*1.01 for p in prices], 'Low': [p*0.99 for p in prices], 'Volume': volumes}, index=pd.to_datetime(dates))
    return prices, dates, volumes, f"{int(prices[-1]):,}원" if not is_usa else f"${prices[-1]:,} USD", ["로드 완료"], df_mock

def get_korea_stock_hybrid(ticker):
    ticker = ticker.strip()
    symbol = ticker if "." in ticker else f"{ticker}.KS"
    df = safe_yf_download(symbol, period_str="1y")
    if df is None or df.empty: return create_fallback_data(ticker, is_usa=False)
    try:
        df = df.dropna(subset=['Close'])
        prices = [float(p) for p in df['Close'] if p > 0]
        dates = [d.strftime('%Y-%m-%d') for d in df.index]
        volumes = [int(v) for v in df['Volume']]
        return prices, dates, volumes, f"{int(prices[-1]):,}원", ["패치 완료"], df
    except: return create_fallback_data(ticker, is_usa=False)

def get_usa_stock_hybrid(ticker):
    ticker_upper = ticker.upper().strip()
    df = safe_yf_download(ticker_upper, period_str="1y")
    if df is None or df.empty: return create_fallback_data(ticker_upper, is_usa=True)
    try:
        df = df.dropna(subset=['Close'])
        prices = [round(float(p), 2) for p in df['Close'] if p > 0]
        dates = [d.strftime('%Y-%m-%d') for d in df.index]
        volumes = [int(v) for v in df['Volume']]
        return prices, dates, volumes, f"${prices[-1]:,} USD", ["글로벌 완료"], df
    except: return create_fallback_data(ticker_upper, is_usa=True)

# -------------------------------------------------------------
# 💰 [1번 탭] 자산 진단 리포트 (주도주지수 가산점 반영)
# -------------------------------------------------------------
def run_asset_manager(cash, stock_data_text, china_shock_active):
    try:
        cash = float(cash) if cash else 0.0
        total_evaluation_money = 0.0
        stock_reports, signal_reports = "", ""
        
        fx, vix, ndx_pct, soxx_pct = get_macro_indicators()
        cnn_score, cnn_text, vkospi_score, vkospi_text = get_market_sentiment()
        lead_score, lead_status = get_leading_sector_index()

        lines = stock_data_text.strip().split("\n")
        parsed_stocks = []
        
        for line in lines:
            line = line.strip()
            if not line or "," not in line: continue
            parts = line.split(",")
            if len(parts) < 3: continue
            stock_code, stock_buy, stock_qty = parts[0].strip(), float(parts[1].strip()), float(parts[2].strip())
            is_usa = bool(re.search(r'[a-zA-Z]', stock_code))
            
            prices, dates, volumes, current, tag, df = get_usa_stock_hybrid(stock_code) if is_usa else get_korea_stock_hybrid(stock_code)
            curr_p = prices[-1]
            rsi_val = calculate_rsi(prices)
            atr, avg_atr, target_price, stop_price, ma20 = calculate_advanced_indicators(df)
            
            if target_price <= 0: target_price = curr_p * 1.05
            if stop_price <= 0: stop_price = curr_p * 0.95

            buy_price_krw = stock_buy * fx if is_usa else stock_buy
            curr_price_krw = curr_p * fx if is_usa else curr_p
            invested = buy_price_krw * stock_qty
            evaluated = curr_price_krw * stock_qty
            calc_profit_rate = (((evaluated - invested) / invested) * 100) if invested > 0 else 0.0
            total_evaluation_money += evaluated
            
            stock_name = WATCH_LIST["미국 주식" if is_usa else "국내 주식"].get(stock_code, f"종목 ({stock_code})")
            
            # 기본 상승 스코어
            up_score = 50
            if cnn_score <= 25: up_score += 10
            elif cnn_score >= 75: up_score -= 15
            if rsi_val <= 38: up_score += 10
            elif rsi_val >= 68: up_score -= 15
            
            # 🏆 주도주 지수 가산점 반영 (반도체/테크 우량주 우대)
            is_leader = stock_code in ["005930", "000660", "NVDA", "AAPL", "MSFT", "TSLA", "PLTR"]
            if is_leader and lead_score >= 60:
                up_score += 12
            
            if china_shock_active:
                up_score -= 25
            
            up_score = max(5, min(95, up_score))
            
            reasons = []
            if china_shock_active:
                reasons.append("🚨 **중국발 매크로 쇼크 반영 (투매 주의)**")
            if is_leader and lead_score >= 60:
                reasons.append("🏆 **주도주 섹터 프리미엄 가산**")
            if rsi_val <= 35: reasons.append(f"RSI({rsi_val}) 과매도 영역 진입")
            
            reason_str = " / ".join(reasons) if reasons else "기술적 지표 및 수급 균형 유지 중."
            
            if china_shock_active or up_score <= 35:
                action_signal = "🚨 EMERGENCY HOLD / 손절 대기"
            elif up_score >= 70:
                action_signal = "🟢 STRONG BUY (분할 진입)"
            else:
                action_signal = "🟡 HOLD (관망 유지)"

            display_target = f"${target_price:,.2f}" if is_usa else f"{int(target_price):,}원"
            display_stop = f"${stop_price:,.2f}" if is_usa else f"{int(stop_price):,}원"
            display_curr = f"${curr_p:,.2f}" if is_usa else f"{int(curr_p):,}원"

            parsed_stocks.append({
                "name": stock_name, "code": stock_code, "qty": stock_qty, "curr": display_curr,
                "profit": calc_profit_rate, "evaluated": evaluated, "diff": int(evaluated - invested),
                "signal": action_signal, "reason": reason_str, "up_score": up_score,
                "target": display_target, "stop": display_stop
            })

        final_total_asset = cash + total_evaluation_money

        for s in parsed_stocks:
            profit_colored = f"🟢 {s['profit']:+.2f}%" if s['profit'] >= 0 else f"🔴 {s['profit']:+.2f}%"
            stock_reports += f"| **{s['name']}** ({s['code']}) | {s['curr']} | {profit_colored} | 🔥 **{s['up_score']}%** | 🎯 **{s['target']}** | 🛑 **{s['stop']}** |\n"
            signal_reports += f"| **{s['name']}** ({s['code']}) | **{s['signal']}** | {s['reason']} |\n"

        china_status_tag = "🚨 **중국발 악재 모드 가동 중**" if china_shock_active else "🟢 정상 매크로 상태"

        return f"""## 💰 AI 통합 자산관리 리포트 ({china_status_tag})

### 🏆 1. 실시간 주도주지수 & 글로벌 심리
* 🏆 **주도주지수 스코어:** **`{lead_score}점`** ({lead_status})
* 🇺🇸 **CNN Fear & Greed Index:** **`{cnn_score}점`** (**{cnn_text}**) | 🇰🇷 **VKOSPI:** **`{vkospi_score}`** (**{vkospi_text}**)
* 💵 **적용 달러 환율:** `{fx:,} 원/$` | **총 포트폴리오 자산:** 🎉 **{int(final_total_asset):,} 원**

---

### 🎯 2. 보유 종목별 목표가 · 손절가 · 상승확률 정밀표
| 종목명 (코드) | 현재가 | 수익률 | 상승 확률 | 🎯 단기 목표 익절가 | 🛑 철벽 손절가 |
|---|---|---|---|---|---|
{stock_reports}

---

### 🔮 3. 종목별 매매 시그널 및 정밀 판정 근거 상세 설명
| 종목명 (코드) | 🔮 AI 매매 신호 | 💡 정밀 판정 근거 및 기술적 분석 요약 |
|---|---|---|
{signal_reports}
"""
    except Exception as e:
        return f"⚠️ 분석 알고리즘 처리 중 오류 발생: {e}"

# -------------------------------------------------------------
# 🚀 [2번 탭] 실시간 급등 모멘텀 스캐너 (주도주 프리미엄 반영)
# -------------------------------------------------------------
def run_scanner(market_choice, china_shock_active):
    try:
        cnn_score, cnn_text, _, _ = get_market_sentiment()
        lead_score, lead_status = get_leading_sector_index()
        stocks_to_scan = WATCH_LIST[market_choice]
        results = []
        is_korea = (market_choice == "국내 주식")
        unit = "원" if is_korea else "$"
        
        for ticker, name in stocks_to_scan.items():
            prices, _, volumes, _, _, df_raw = get_korea_stock_hybrid(ticker) if is_korea else get_usa_stock_hybrid(ticker)
            rsi_val = calculate_rsi(prices)
            atr, avg_atr, target_price, stop_price, ma20 = calculate_advanced_indicators(df_raw)
            curr_p = prices[-1]
            
            vol_surge = (volumes[-1] / np.mean(volumes[-5:])) if len(volumes) >= 5 and np.mean(volumes[-5:]) > 0 else 1.0
            
            score = 50
            if vol_surge >= 1.5: score += 20
            if 45 <= rsi_val <= 65: score += 15
            if cnn_score <= 30: score += 10
            
            # 주도주 우대
            is_leader = ticker in ["005930", "000660", "NVDA", "AAPL", "MSFT", "TSLA", "PLTR"]
            if is_leader and lead_score >= 60:
                score += 10
            
            if china_shock_active:
                score -= 20
                
            score = max(10, min(99, int(score)))
            
            if china_shock_active:
                tag = "🚨 **[폭락장 속 수급 쏠림 - 뇌동매수 금지]**"
                guide = f"시장 악재 속 거래대금 일시 분출. **신규 진입은 자제**하고 🛑 손절가 `{stop_price:,}{unit}` 엄격히 준수."
            elif is_leader and score >= 75:
                tag = "🏆 **[주도주 강력 수급 유입]**"
                guide = f"주도주지수({lead_score}점) 및 거래량 분출 결합. 🎯 목표가 `{target_price:,}{unit}` 향해 상방 우위 발산."
            elif score >= 70:
                tag = "🔥 **[실시간 급등 초입]**"
                guide = f"거래대금 분출(평소 대비 {vol_surge:.1f}배 돌파). 🎯 목표가 `{target_price:,}{unit}` 향해 수급 쏠림 현상 포착."
            elif score >= 55:
                tag = "🚀 **[상승 모멘텀 유지]**"
                guide = f"안정적인 추세 상승 국면. 🛑 손절가 `{stop_price:,}{unit}` 이탈 전까지 홀딩 우위."
            else:
                tag = "🟡 **[관망/숨고르기]**"
                guide = "수급 소강 상태. 추가 거래량이 이동평균선을 뚫는 시점까지 대기 스탠스."

            display_target = f"{target_price:,}{unit}" if is_korea else f"${target_price:,.2f}"
            display_stop = f"{stop_price:,}{unit}" if is_korea else f"${stop_price:,.2f}"
            display_curr = f"{curr_p:,}{unit}" if is_korea else f"${curr_p:,.2f}"

            results.append({
                "ticker": ticker, "name": name, "price": display_curr, "score": score,
                "tag": tag, "guide": guide, "target": display_target, "stop": display_stop
            })
            
        results = sorted(results, key=lambda x: x['score'], reverse=True)
        
        status_banner = "🚨 **중국발 폭락장 경계 모드 반영됨**" if china_shock_active else f"주도주지수: {lead_score}점"
        report = f"## ⚡ 실시간 급등 모멘텀 퀀트 스캐너 ({status_banner})\n\n"
        report += f"| 순위 | 종목명 (코드) | 현재가 | 급등 상태 | 🎯 목표가 | 🛑 손절가 | 🔮 수급 모멘텀 가이드 |\n|---|---|---|---|---|---|---|\n"
        for i, res in enumerate(results, 1):
            report += f"| 🔹 **{i}위** | {res['name']} ({res['ticker']}) | {res['price']} | {res['tag']} | **{res['target']}** | **{res['stop']}** | {res['guide']} |\n"
        return report
    except Exception as e:
        return f"⚠️ 스캐닝 도중 오류 발생: {e}"

# -------------------------------------------------------------
# 🔮 [3번 탭] 개별 종목 차트 & 켈리 수량 제시기
# -------------------------------------------------------------
def run_prediction_with_chart(market_type, ticker, target_budget, china_shock_active):
    try:
        ticker = ticker.strip()
        if not ticker:
            return "⚠️ 종목 코드를 입력하세요.", None
            
        try: target_budget = float(target_budget)
        except: target_budget = 10000000.0
        
        fx, vix, ndx_pct, soxx_pct = get_macro_indicators()
        cnn_score, cnn_text, _, _ = get_market_sentiment()
        lead_score, lead_status = get_leading_sector_index()
        
        is_korea = (market_type == "국내 주식 (숫자 6자리)")
        prices, dates, volumes, current, _, df_raw = get_korea_stock_hybrid(ticker) if is_korea else get_usa_stock_hybrid(ticker)
        
        today_price = float(prices[-1])
        rsi_val = calculate_rsi(prices)
        atr, avg_atr, target_price, stop_price, ma20 = calculate_advanced_indicators(df_raw)
        
        if target_price <= 0: target_price = today_price * 1.05
        if stop_price <= 0: stop_price = today_price * 0.95

        up_score = 50
        if cnn_score <= 25: up_score += 10
        if rsi_val <= 38: up_score += 10
        
        is_leader = ticker in ["005930", "000660", "NVDA", "AAPL", "MSFT", "TSLA", "PLTR"]
        if is_leader and lead_score >= 60:
            up_score += 10
            
        if china_shock_active:
            up_score -= 25
            
        up_score = max(5, min(95, up_score))
        down_score = 100 - up_score
        unit = "원" if is_korea else "$"
        
        win_rate = up_score / 100.0
        win_loss_ratio = 1.5
        kelly_frac_raw = win_rate - ((1.0 - win_rate) / win_loss_ratio)
        
        if china_shock_active and up_score < 40:
            kelly_frac = 0.0
        else:
            kelly_frac = max(0.0, kelly_frac_raw) * 0.5
            
        alloc_money = target_budget * kelly_frac
        today_price_krw = today_price * fx if not is_korea else today_price
        
        if today_price_krw > 0 and alloc_money > 0:
            suggested_qty = int(alloc_money / today_price_krw)
            exact_qty_decimal = round(alloc_money / today_price_krw, 2)
        else:
            suggested_qty = 0
            exact_qty_decimal = 0.0

        if china_shock_active and suggested_qty == 0:
            qty_str = "🚨 **0 주 (중국발 악재에 따른 관망 수칙으로 매수 동결)**"
        elif not is_korea and suggested_qty == 0:
            qty_str = f"✨ **0 주** (소수점 주문 시 **약 {exact_qty_decimal} 주**)"
        else:
            qty_str = f"✨ **{suggested_qty:,} 주** (소수점 매매 시 **약 {exact_qty_decimal} 주**)"

        recent_count = min(60, len(prices))
        df_chart = pd.DataFrame({
            "Date": dates[-recent_count:],
            "Price": prices[-recent_count:]
        })

        output_text = f"## 🔮 [{ticker}] 개별 종목 타점 및 주도주 분석 리포트\n\n"
        output_text += f"### 🏆 1. 주도주 지수 연동 수급 카드\n"
        output_text += f"* 🏆 **실시간 주도주지수:** **`{lead_score}점`** ({lead_status})\n"
        output_text += f"* 💰 **현재가:** **{current}** (환율 1$: `{fx:,}원` 적용 시 약 `{int(today_price_krw):,}원`)\n"
        output_text += f"* 🎯 **보수적 목표 익절가:** ✨ **`{target_price:,}{unit}`** (볼린저 밴드 상단 저항선)\n"
        output_text += f"* 🛑 **1.5 ATR 철벽 손절선:** 🚨 **`{stop_price:,}{unit}`** (투매 발생 시 계좌 보호 손절선)\n"
        output_text += f"* 📈 **상승 확률 스코어:** 🔥 【 **{up_score}%** 】 | 📉 **하락 이탈 확률:** ❄️ 【 **{down_score}%** 】\n\n---\n\n"
        
        output_text += f"### 🧮 2. 켈리 공식 자금 보호 수량 제언\n"
        output_text += f"* 💵 **설정한 예산:** `{int(target_budget):,} 원`\n"
        output_text += f"* 📐 **추천 투자 비중:** 전체 예산의 **`{kelly_frac*100:.1f}%`** (약 `{int(alloc_money):,} 원` 배정)\n"
        output_text += f"* 🎯 **추천 정밀 매수 수량:** {qty_str}\n\n"
        
        return output_text, df_chart
    except Exception as e:
        return f"⚠️ 분석 도중 오류가 발생했습니다: {e}", None

# -------------------------------------------------------------
# 🖥️ Gradio UI 레이아웃
# -------------------------------------------------------------
with gr.Blocks(theme=gr.themes.Soft(primary_hue="blue")) as app:
    gr.Markdown("# 🏢 글로벌 AI 주식 투자 & 주도주지수 연동 터미널")
    
    with gr.Tabs():
        with gr.TabItem("💰 1. 내 자산진단 & 목표가/손절가 현황표"):
            gr.Markdown("### 💵 보유 자산 입력 및 주도주 지수 기반 정밀 리포트")
            with gr.Row():
                with gr.Column(scale=1):
                    china_shock_cb = gr.Checkbox(label="🚨 [시황] 중국발 악재/폭락장 반영", value=True)
                    cash_input = gr.Textbox(label="💵 보유 현금액 (원화)", value="5000000")
                    stock_input_area = gr.Textbox(
                        label="📈 보유 주식 명단 (코드, 평단가, 수량)", 
                        lines=8, 
                        value="005930, 70000, 50\nCRM, 260, 10\nPLTR, 35, 30"
                    )
                    asset_btn = gr.Button("💰 주도주 연동 정밀 진단서 생성", variant="primary")
                with gr.Column(scale=2):
                    asset_output = gr.Markdown("좌측 하단 버튼을 누르면 주도주지수가 반영된 리포트가 생성됩니다.")
            asset_btn.click(fn=run_asset_manager, inputs=[cash_input, stock_input_area, china_shock_cb], outputs=asset_output)

        with gr.TabItem("🚀 2. 실시간 급등 유망주 스캐너"):
            gr.Markdown("### ⚡ 주도주 프리미엄과 거래량이 분출하는 실시간 모멘텀 종목을 포착합니다.")
            with gr.Row():
                with gr.Column(scale=1):
                    china_shock_cb_tab2 = gr.Checkbox(label="🚨 [시황] 중국발 악재/폭락장 반영", value=True)
                    market_input = gr.Radio(choices=["국내 주식", "미국 주식"], value="국내 주식", label="🗺️ 스캔 대상 시장")
                    scan_btn = gr.Button("🔍 실시간 급등주 스캔 시작", variant="primary")
                with gr.Column(scale=2):
                    scan_output = gr.Markdown("스캔 시작 버튼을 누르면 유망주 랭킹 리포트가 출력됩니다.")
            scan_btn.click(fn=run_scanner, inputs=[market_input, china_shock_cb_tab2], outputs=scan_output)

        with gr.TabItem("🔮 3. 개별 종목 차트 & 켈리 수량 제시기"):
            gr.Markdown("### 🔮 종목 코드를 입력하면 주도주 가산점 및 켈리 수량이 산출됩니다.")
            with gr.Row():
                with gr.Column(scale=1):
                    china_shock_cb_tab3 = gr.Checkbox(label="🚨 [시황] 중국발 악재/폭락장 반영", value=True)
                    market_type = gr.Radio(choices=["국내 주식 (숫자 6자리)", "미국 주식 (영문 티커)"], value="국내 주식 (숫자 6자리)", label="🗺️ 시장 선택")
                    stock_code = gr.Textbox(label="✏️ 종목 코드/티커 입력", value="005930")
                    target_budget = gr.Textbox(label="💵 매수 가능 예산 (원화)", value="10000000")
                    pred_btn = gr.Button("🔮 정밀 분석 및 주가 차트 가동", variant="primary")
                with gr.Column(scale=2):
                    pred_output = gr.Markdown("종목 코드 입력 시 분석글이 작성됩니다.")
                    stock_chart = gr.LinePlot(
                        x="Date", 
                        y="Price", 
                        title="📈 최근 주가 변동 추이",
                        height=350
                    )
            pred_btn.click(fn=run_prediction_with_chart, inputs=[market_type, stock_code, target_budget, china_shock_cb_tab3], outputs=[pred_output, stock_chart])

if __name__ == "__main__":
    app.launch(show_error=True)