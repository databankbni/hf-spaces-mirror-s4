"""
FinSight Backtesting Engine
============================
Strategy Engine: Replays the AI ranking logic day-by-day over
historical data. Uses the exact same scoring functions from
services/ml_engine.py and services/indicators.py.

Completely standalone — zero modifications to existing files.
"""

import sys
import os
import logging
import pandas as pd
import numpy as np
from datetime import datetime
import collections

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

# ── Import existing FinSight services (read-only) ─────────────────────────────
from services.indicators import calculate_technical_indicators
from services.ml_engine import rank_stocks
import json

# Sector Mapping Lookup
SECTOR_MAPPING = {}
INDUSTRY_MAPPING = {}
mapping_path = os.path.join(BACKEND_DIR, 'data', 'sector_industry_mapping.json')
if os.path.exists(mapping_path):
    try:
        with open(mapping_path, 'r') as f:
            full_data = json.load(f)
            mappings = full_data.get("mappings", full_data)
            for ticker, info in mappings.items():
                SECTOR_MAPPING[ticker] = info.get("sector", "Other")
                INDUSTRY_MAPPING[ticker] = info.get("industry", "Other")
    except Exception as e:
        print(f"Warning: Failed to load sector mapping: {e}")


# ── Regime Detection (Standalone version — no API calls) ─────────────────────
def detect_regime_from_df(index_df: pd.DataFrame) -> str:
    """
    Detects market regime from a pre-loaded index DataFrame slice.
    Mirrors the logic in market_pulse.py but works purely on cached data.
    """
    if index_df is None or len(index_df) < 55:
        return "Sideways"

    df = index_df.copy()
    df['SMA50']  = df['Close'].rolling(50).mean()
    df['SMA200'] = df['Close'].rolling(200).mean()

    latest   = df.iloc[-1]
    price    = latest['Close']
    sma50    = latest.get('SMA50', float('nan'))
    sma200   = latest.get('SMA200', float('nan'))

    if pd.isna(sma50) or pd.isna(sma200):
        return "Sideways"

    if price > sma50 and sma50 > sma200:
        return "Bull"
    elif price < sma50 and sma50 < sma200:
        return "Bear"
    return "Sideways"


# ── Portfolio State ───────────────────────────────────────────────────────────
class Portfolio:
    """Tracks the virtual trading account during the backtest."""

    def __init__(self, initial_capital: float = 1_000_000.0, brokerage_pct: float = 0.0015, slippage_pct: float = 0.0010):
        self.cash = initial_capital
        self.initial_capital = initial_capital
        self.brokerage_pct = brokerage_pct
        self.slippage_pct = slippage_pct
        self.holdings: dict[str, dict] = {}  # ticker → {shares, entry_price}
        self.trades: list[dict] = []
        # Risk-Adjusted Contribution Tracker
        self.score_metrics = {s: {'capital_used': 0.0, 'profit_contribution': 0.0, 'trades': 0} for s in range(0, 20)}

    def total_value(self, current_prices: dict[str, float]) -> float:
        """Returns total portfolio value (cash + market value of positions)."""
        market_value = sum(
            h['shares'] * current_prices.get(ticker, h['entry_price'])
            for ticker, h in self.holdings.items()
        )
        return self.cash + market_value

    def buy(self, ticker: str, shares: float, price: float, date: datetime, reason: str = "Signal", entry_score: int = 0, metadata: dict = None):
        """Buys a position using a calculated number of shares."""
        amount = shares * price
        self.cash -= amount
        meta = metadata or {}
        self.holdings[ticker] = {
            'shares': shares, 'entry_price': price, 'entry_date': date, 'is_half_sold': False, 'entry_score': entry_score,
            'rsi_depth': meta.get('rsi_depth'),
            'vol_ratio': meta.get('vol_ratio'),
            'rel_strength': meta.get('rel_strength'),
            'regime': meta.get('regime'),
            'archetype': meta.get('archetype', 'MR'),
            'trigger_matrix': meta.get('trigger_matrix', {})
        }
        self.score_metrics[entry_score]['capital_used'] += amount
        self.score_metrics[entry_score]['trades'] += 1
        
        self.trades.append({
            'date': date.isoformat(), 'ticker': ticker, 'action': 'BUY',
            'price': price, 'shares': round(shares, 4), 'value': round(amount, 2),
            'reason': reason, 'entry_score': entry_score,
            'rsi_depth': meta.get('rsi_depth'),
            'vol_ratio': meta.get('vol_ratio'),
            'rel_strength': meta.get('rel_strength'),
            'regime': meta.get('regime')
        })

    def sell(self, ticker: str, price: float, date: datetime, reason: str = "Rotation"):
        """Sells all shares in a position."""
        if ticker not in self.holdings:
            return
        pos    = self.holdings.pop(ticker)
        friction_pct = self.brokerage_pct + self.slippage_pct
        amount = pos['shares'] * price * (1 - friction_pct)
        self.cash += amount
        # Net Realized P&L: amount received (exit value after friction) - entry cost (entry value + entry friction)
        entry_friction = pos['shares'] * pos['entry_price'] * friction_pct
        exit_friction = pos['shares'] * price * friction_pct
        pnl = (price - pos['entry_price']) * pos['shares'] - entry_friction - exit_friction
        
        entry_s = pos.get('entry_score', 0)
        self.score_metrics[entry_s]['profit_contribution'] += pnl
        
        self.trades.append({
            'date': date.isoformat(), 'ticker': ticker, 'action': 'SELL',
            'price': price, 'shares': round(pos['shares'], 4),
            'value': round(amount, 2), 'pnl': round(pnl, 2), 'reason': reason,
            'hold_days': (date - pos['entry_date']).days,
            'sector': SECTOR_MAPPING.get(ticker, "Other"),
            'entry_score': entry_s,
            'rsi_depth': pos.get('rsi_depth'),
            'vol_ratio': pos.get('vol_ratio'),
            'rel_strength': pos.get('rel_strength'),
            'regime': pos.get('regime'),
            'archetype': pos.get('archetype', 'MR'),
            'trigger_matrix': pos.get('trigger_matrix', {})
        })

    def liquidate_all(self, current_prices: dict[str, float], date: datetime):
        """Sells all holdings (used when entering Bear mode)."""
        for ticker in list(self.holdings.keys()):
            price = current_prices.get(ticker, self.holdings[ticker]['entry_price'])
            self.sell(ticker, price, date, reason="Bear Market Exit")


# ── Strategy Core ─────────────────────────────────────────────────────────────
class BacktestStrategy:
    """
    Implements a regime-adaptive, institutional quantitative trading system:
    - Multivariable entry triggers with candle, volume, and slope validation.
    - Volatility positioning (default 0.5% risk per trade).
    - Equity curve protections and portfolio heat controls.
    """

    def __init__(
        self,
        universe_data: dict[str, pd.DataFrame],
        benchmark_df: pd.DataFrame,
        initial_capital: float = 1_000_000.0,
        top_n: int = 5,
        rebalance_every_n_days: int = 5,
        go_cash_on_bear: bool = True,
        min_rsi_2: float = 30.0,
        strategy_type: str = "trend_scalping",
        active_archetypes: list[str] = ["MR", "PB"],
        brokerage_pct: float = 0.0015,
        slippage_pct: float = 0.0010,
        vix_df: pd.DataFrame = None,
        risk_pct: float = 0.005,
        max_sector_pct: float = 0.20,
        max_heat_pct: float = 0.04,
        cooldown_days: int = 5,
        stagnant_days: int = 5,
        atr_period: int = 14,
        atr_multiplier: float = 2.0,
        vix_threshold: float = 22.0,
        min_price: float = 20.0,
        min_volume: float = 30000.0,
        min_adt: float = 20000000.0,
        # VE Compression Parameters
        ve_bb_multiplier: float = 0.9,
        ve_atr_multiplier: float = 0.9,
        ve_use_atr: bool = True,
        queue_sort_mode: str = "volatility_seeking"  # Options: 'raw', 'volatility_seeking', 'volatility_neutral'
    ):
        self.universe_data  = {}
        for ticker, df in universe_data.items():
            if ticker.startswith("__") or ticker.startswith("^"): continue
            self.universe_data[ticker] = calculate_technical_indicators(df)
            
        self.benchmark_df   = benchmark_df
        self.portfolio       = Portfolio(initial_capital, brokerage_pct, slippage_pct)
        self.top_n           = top_n
        self.rebalance_days  = rebalance_every_n_days
        self.go_cash_on_bear = go_cash_on_bear
        self.min_rsi_2       = min_rsi_2
        self.strategy_type   = strategy_type
        self.active_archetypes = active_archetypes

        # Upgraded configurations
        self.vix_df = vix_df
        self.risk_pct = risk_pct
        self.max_sector_pct = max_sector_pct
        self.max_heat_pct = max_heat_pct
        self.cooldown_days = cooldown_days
        self.stagnant_days = stagnant_days
        self.atr_period = atr_period
        self.atr_multiplier = atr_multiplier
        self.vix_threshold = vix_threshold
        self.min_price = min_price
        self.min_volume = min_volume
        self.min_adt = min_adt

        # VE Parameters
        self.ve_bb_multiplier = ve_bb_multiplier
        self.ve_atr_multiplier = ve_atr_multiplier
        self.ve_use_atr = ve_use_atr
        
        self.queue_sort_mode = queue_sort_mode

        # Portfolio protection constraints (must be set before sleeve_config)
        self.max_open_positions = 5
        self.max_positions_per_sector = 2

        # Dedicated Execution Sleeves
        # Maps archetype name -> reserved slot count.
        # Default: all slots go to MR (backward compatible).
        # Set via configure_sleeves() after init, or override directly.
        self.sleeve_config: dict[str, int] = {'MR': self.max_open_positions}

        # Operational state
        self.cooldown_until = {}
        self.equity_curve: list[dict] = []
        self.rejected_signals: list[dict] = []
        self.shadow_book: list[dict] = []
        self.exposure_log: list[dict] = []
        self.queue_pressure_log: list[float] = []
        self.top_n_exits_blocked = 0

    def _get_snapshot(self, df: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
        """Strict point-in-time slice — no look-ahead."""
        return df[df.index < as_of].copy()

    def is_entry_confirmed(self, ticker: str, as_of: pd.Timestamp, nifty_close: float, nifty_ema200: float, vix_close: float) -> tuple[bool, int]:
        """Applies probabilistic scoring model and minimum liquidity filters."""
        df = self.universe_data.get(ticker)
        if df is None or as_of not in df.index:
            return False, 0, 100.0, 0.0, None, {}, False
            
        idx = df.index.get_loc(as_of)
        if idx < 20:
            return False, 0, 100.0, 0.0, None, {}, False
            
        curr = df.iloc[idx]
        prev = df.iloc[idx - 1]
        
        # 1. Trade Cooldown check
        if ticker in self.cooldown_until and as_of < self.cooldown_until[ticker]:
            return False, 0, 100.0, 0.0, None, {}, False

        # 2. Hard Market Filters
        if vix_close >= self.vix_threshold:
            return False, 0, 100.0, 0.0, None, {}, False

        # 3. Liquidity Filter
        close = curr['Close']
        vol_sma = curr.get('Vol_SMA_20', 0)
        volume = curr['Volume']
        adt = close * vol_sma
        if close < self.min_price or volume < self.min_volume or adt < self.min_adt:
            return False, 0, 100.0, 0.0, None, {}, False

        # 4. Probabilistic Scoring Model
        score = 0
        
        # EMA200
        ema_200 = curr.get('EMA_200', float('nan'))
        if not pd.isna(ema_200) and close > ema_200:
            score += 1
            
        # EMA200 Slope
        prev_20_ema = df.iloc[idx - 20].get('EMA_200', float('nan')) if idx >= 20 else float('nan')
        if not pd.isna(prev_20_ema) and ema_200 > prev_20_ema:
            score += 1
            
        # Nifty > EMA200
        if nifty_close > nifty_ema200:
            score += 1

        score_mr = score
        score_pb = score
        score_ve = 0

        if self.strategy_type == "sniper":
            prev_rsi_2 = prev.get('RSI_2', 100)
            curr_rsi_2 = curr.get('RSI_2', 100)
            prev_rsi_5 = prev.get('RSI_5', 100)
            curr_rsi_5 = curr.get('RSI_5', 100)

            # ── Archetype 1: Mean Reversion (MR) ────────────────────────
            if "MR" in self.active_archetypes:
                
                rsi_cross = (prev_rsi_2 < prev_rsi_5) and (curr_rsi_2 > curr_rsi_5)
                rsi_bounce = (prev_rsi_2 < 25 and curr_rsi_2 > 25)
                
                if (rsi_cross and prev_rsi_2 < 25) or rsi_bounce:
                    score_mr += 2
                
                if curr['Close'] > prev['Close'] and curr['Close'] > curr['Open']:
                    score_mr += 1

                if volume > (1.1 * vol_sma):
                    score_mr += 1

        elif self.strategy_type == "trend_scalping":
            if "MR" in self.active_archetypes:
                curr_rsi = curr.get('RSI_2', 100)
                if curr_rsi >= self.min_rsi_2:
                    score_mr += 2
                if curr['Close'] > prev['Close'] and curr['Close'] > curr['Open']:
                    score_mr += 1
                if volume > (1.1 * vol_sma):
                    score_mr += 1

        # ── Archetype 2: Pullback Continuation (PB) ─────────────────
        if "PB" in self.active_archetypes:
            # Must be in a strong uptrend and SMA50 must be rising
            sma_50 = curr.get('SMA_50', 0)
            sma_50_10d_ago = df.iloc[idx - 10].get('SMA_50', 0) if idx >= 10 else 0
            
            if score >= 2 and sma_50 > sma_50_10d_ago:
                prev_rsi_2 = prev.get('RSI_2', 100)
                # RSI_2 dropped from > 60 to between 35 and 50
                rsi_2_days_ago = df.iloc[idx - 2].get('RSI_2', 100) if idx >= 2 else 100
                if rsi_2_days_ago > 60 and 35 <= prev_rsi_2 <= 50:
                    score_pb += 2
                
                # Confirmation
                if curr['Close'] > prev['Close'] and curr['Close'] > curr['Open']:
                    score_pb += 1

                # Volume
                if volume > (1.1 * vol_sma):
                    score_pb += 1

        # ── Archetype 3: Volatility Expansion (VE) ──────────────────
        trigger_matrix = {}
        if "MR" in self.active_archetypes: trigger_matrix['MR'] = score_mr
        if "PB" in self.active_archetypes: trigger_matrix['PB'] = score_pb
        
        if "VE" in self.active_archetypes:
            # Completely decoupled from MR scoring
            ve_score = 0
            
            # 1. Trend Filter (+2)
            sma_50 = curr.get('SMA_50', 0)
            sma_50_10d_ago = df.iloc[idx - 10].get('SMA_50', 0) if idx >= 10 else 0
            if close > sma_50 and sma_50 > ema_200 and sma_50 > sma_50_10d_ago:
                ve_score += 2
                
            # 2. Compression (+2) must be evaluated on the PREVIOUS bar (contraction precedes breakout)
            prev_bb_width = prev.get('BB_width', float('inf'))
            prev_bb_width_sma20 = prev.get('BB_width_SMA20', 0)
            prev_atr = prev.get('ATR', float('inf'))
            prev_atr_sma20 = prev.get('ATR_SMA20', 0)
            
            # Parameterized Compression
            bb_compressed = prev_bb_width < self.ve_bb_multiplier * prev_bb_width_sma20
            atr_compressed = prev_atr < self.ve_atr_multiplier * prev_atr_sma20 if self.ve_use_atr else True
            
            if bb_compressed and atr_compressed:
                ve_score += 2
                
            # 3. Volume Dry-up (+1) evaluated on the PREVIOUS bar
            prev_volume = prev.get('Volume', float('inf'))
            prev_vol_sma = prev.get('Vol_SMA_20', 0)
            if prev_volume < 0.8 * prev_vol_sma:
                ve_score += 1
                
            # 4. Expansion Breakout Trigger (+2)
            bb_upper = curr.get('BB_upper', float('inf'))
            prev_high = prev.get('High', float('inf'))
            if close > bb_upper and close > prev_high:
                ve_score += 2
                
            # Only map to trigger matrix if it passes the minimum viable threshold for VE
            if ve_score >= 6:
                # We boost it by 1 so it matches MR's 7/8 entry threshold system
                trigger_matrix['VE'] = ve_score + 1

        # ── Archetype 4: Extended Momentum Continuation (EMC) ────────
        if "EMC" in self.active_archetypes:
            emc_score = 0

            # Pre-fetch data needed across conditions
            sma_50  = curr.get('SMA_50', 0)
            sma_20  = curr.get('SMA_20', 0)
            rsi_14  = curr.get('RSI_14', 0)
            sma_50_10d_ago = df.iloc[idx - 10].get('SMA_50', 0) if idx >= 10 else 0

            prev_sma_20 = prev.get('SMA_20', 0)
            prev_rsi_14 = prev.get('RSI_14', 0)
            prev_close_val = prev.get('Close', 0)

            # Rolling 5-day high on the PREVIOUS bar (for sequential logic)
            prev_5d_high = df.iloc[idx - 5 : idx]['High'].max() if idx >= 5 else float('inf')

            # 1. Trend (+2): Clean uptrend with rising SMA50
            if close > sma_50 and sma_50 > ema_200 and sma_50 > sma_50_10d_ago:
                emc_score += 2

            # 2. Leadership / Relative Strength (+2): 20d return vs Nifty
            #    Computed inline here so we don't break the existing rel_strength flow
            try:
                if idx >= 20:
                    stock_ret_20 = close / df.iloc[idx - 20].get('Close', close) - 1
                    # nifty_close is available in scope from caller — proxy: already known >= ema200 means bull
                    # use nifty_close / nifty_ema200 proxy for direction
                    nifty_rs_proxy = (nifty_close / nifty_ema200 - 1) if nifty_ema200 > 0 else 0
                    emc_rs = stock_ret_20 - nifty_rs_proxy
                else:
                    emc_rs = -1
            except Exception:
                emc_rs = -1

            if emc_rs > 0:
                emc_score += 2

            # 3. Momentum state (+1): RSI14 > 60 (leaders, not just bullish)
            if rsi_14 > 60:
                emc_score += 1

            # 4. Pullback present on PREVIOUS bar (+1)
            #    Stock must have been cooling without breaking below SMA20
            pullback_present = (prev_close_val < prev_5d_high) and (prev_close_val > prev_sma_20)
            if pullback_present:
                emc_score += 1

            # 5. Continuation Breakout Trigger (+2): current bar resolves consolidation upward
            if close > prev_5d_high:
                emc_score += 2

            # 6. Volume Confirmation (+1): institutional participation on breakout
            if volume > 1.1 * vol_sma:
                emc_score += 1

            # Map to trigger matrix (threshold consistent with VE design)
            if emc_score >= 6:
                trigger_matrix['EMC'] = emc_score

        # --- VCC: Volatility Contraction Confirmation (VE-B profile) ---
        # VCC is a confirmation signal that upgrades queue priority for MR signals.
        # It does NOT mutate the MR score — it acts as a pure tiebreaker.
        vcc_confirmed = False
        if 'MR' in trigger_matrix and trigger_matrix.get('MR', 0) >= 7:
            _prev_bb_width = prev.get('BB_width', float('inf'))
            _prev_bb_sma = prev.get('BB_width_SMA20', 0)
            _prev_atr = prev.get('ATR', float('inf'))
            _prev_atr_sma = prev.get('ATR_SMA20', 0)
            _bb_upper = curr.get('BB_upper', float('inf'))
            # VCC conditions (VE-B profile: relaxed 1.0x multiplier)
            _bb_contract = _prev_bb_width < 1.0 * _prev_bb_sma if _prev_bb_sma > 0 else False
            _atr_contract = _prev_atr < 1.0 * _prev_atr_sma if _prev_atr_sma > 0 else False
            _breakout = close > _bb_upper
            if _bb_contract and _atr_contract and _breakout:
                vcc_confirmed = True
        
        best_archetype = None
        best_score = 0
        for arch, s in trigger_matrix.items():
            if s > best_score:
                best_score = s
                best_archetype = arch
        
        if best_score >= 5:
            prev_rsi_2 = df.iloc[idx - 1].get('RSI_2', 100) if idx >= 1 else 100
            prev_atr = df.iloc[idx - 1].get('ATR', float('nan')) if idx >= 1 else float('nan')
            
            normalized_depth = float(prev_rsi_2)
            if not pd.isna(prev_atr) and prev_atr > 0 and curr['Close'] > 0:
                if self.queue_sort_mode == "volatility_seeking":
                    # Midcap tilt formula
                    normalized_depth = prev_rsi_2 * (curr['Close'] / prev_atr)
                elif self.queue_sort_mode == "volatility_neutral":
                    # True Neutralization formula (sort descending)
                    # We negate it so that existing sorting (-x['rsi_depth']) doesn't need to change if we want it to be ranked highest
                    # Wait, existing sort is ascending (x['rsi_depth']). If we want higher values to win, we should negate it here.
                    # Formula: (30 - RSI_2) / (ATR/Close)
                    val = (30.0 - prev_rsi_2) / (prev_atr / curr['Close'])
                    normalized_depth = -val
                elif self.queue_sort_mode == "raw":
                    normalized_depth = float(prev_rsi_2)
            else:
                if self.queue_sort_mode == "volatility_neutral":
                    normalized_depth = 0.0 # Lowest priority if no ATR

            vol_ratio = (curr['Volume'] / vol_sma) if vol_sma > 0 else 0
            return True, best_score, float(normalized_depth), float(vol_ratio), best_archetype, trigger_matrix, vcc_confirmed
        return False, best_score, 100.0, 0.0, None, trigger_matrix, False

    def _score_universe(self, as_of: pd.Timestamp, regime: str, nifty_close: float, nifty_ema200: float, vix_close: float) -> list[dict]:
        """Runs the ML scoring engine on point-in-time data slices, with 4-factor tie-breaking."""
        stock_data = {}
        for ticker, full_df in self.universe_data.items():
            snap = self._get_snapshot(full_df, as_of)
            if len(snap) < 210:
                continue
            
            info = {
                "sector": SECTOR_MAPPING.get(ticker, "Other"),
                "shortName": ticker.split('.')[0]
            }
            sentiment = {'raw_score': 0.0}
            stock_data[ticker] = {
                'df': snap,
                'info': info,
                'sentiment': sentiment
            }

        if not stock_data:
            return {}
            
        rankings = rank_stocks(stock_data, regime, strategy_type=self.strategy_type)
        
        # Apply entry confirmation filters and collect queue ranking factors
        filtered_rankings = []
        for r in rankings:
            ticker = r['ticker']
            if r.get('final_score', 0) < 60.0:
                continue
                
            result = self.is_entry_confirmed(ticker, as_of, nifty_close, nifty_ema200, vix_close)
            is_valid, entry_score, rsi_depth, vol_ratio, best_arch, trigger_matrix, vcc_confirmed = result
            
            # Compute Relative Strength vs Nifty (20-day return diff)
            snap = self._get_snapshot(self.universe_data[ticker], as_of)
            try:
                stock_ret_20 = (snap['Close'].iloc[-1] / snap['Close'].iloc[-20] - 1) if len(snap) >= 20 else 0
                nifty_snap = self.benchmark_df[self.benchmark_df.index < as_of]
                nifty_ret_20 = (nifty_snap['Close'].iloc[-1] / nifty_snap['Close'].iloc[-20] - 1) if len(nifty_snap) >= 20 else 0
                rel_strength = stock_ret_20 - nifty_ret_20
            except:
                rel_strength = 0.0

            required_score = 7
            if vix_close > self.vix_threshold:
                required_score = 8
                
            # MR Score 6 -> Shadow Book (NO EXECUTION)
            if entry_score == 6:
                self.shadow_book.append({
                    'date': as_of.isoformat(),
                    'ticker': ticker,
                    'regime': regime,
                    'rsi_depth': rsi_depth,
                    'vol_ratio': vol_ratio,
                    'rel_strength': rel_strength,
                    'archetype': 'MR'
                })

            # EMC Score 6 -> Shadow Book (NO EXECUTION, diagnostic only)
            emc_raw = trigger_matrix.get('EMC', 0)
            if emc_raw == 6 and entry_score < 7:
                self.shadow_book.append({
                    'date': as_of.isoformat(),
                    'ticker': ticker,
                    'regime': regime,
                    'rsi_depth': rsi_depth,
                    'vol_ratio': vol_ratio,
                    'rel_strength': rel_strength,
                    'archetype': 'EMC',
                    'emc_score': emc_raw
                })
                
            if entry_score >= required_score:  # Strict: only elite-quality signals

                r['entry_score'] = entry_score
                r['rsi_depth'] = rsi_depth
                r['vol_ratio'] = vol_ratio
                r['rel_strength'] = rel_strength
                r['archetype'] = best_arch
                r['trigger_matrix'] = trigger_matrix
                r['vcc_confirmed'] = vcc_confirmed   # VCC queue tiebreaker flag
                filtered_rankings.append(r)

        # ── Per-Sleeve ranked lists ──────────────────────────────────
        # Each archetype's candidates are ranked independently by their own score.
        # This allows sleeve-based selection in the run loop without cross-archetype competition.
        per_sleeve: dict[str, list] = {}
        for arch in self.active_archetypes:
            sleeve_candidates = [
                r for r in filtered_rankings
                if r.get('trigger_matrix', {}).get(arch, 0) >= required_score
            ]
            sleeve_candidates.sort(key=lambda x: (
                -x['trigger_matrix'].get(arch, 0),
                -int(x.get('vcc_confirmed', False)),
                x['rsi_depth'],
                -x['vol_ratio'],
                -x['rel_strength']
            ))
            per_sleeve[arch] = sleeve_candidates

        return per_sleeve

    def run(self, start_date: str, end_date: str) -> dict:
        """Main simulation loop."""
        # Calculate EMA_200 on benchmark once
        self.benchmark_df['EMA_200'] = self.benchmark_df['Close'].ewm(span=200, adjust=False).mean()

        mask = (self.benchmark_df.index >= pd.Timestamp(start_date)) & \
               (self.benchmark_df.index <= pd.Timestamp(end_date))
        trading_days = self.benchmark_df.index[mask].tolist()

        if not trading_days:
            raise ValueError(f"No benchmark data found between {start_date} and {end_date}")

        print(f"\n{'='*60}")
        print(f"  FinSight Backtest -- Simulation Phase")
        print(f"  Period : {start_date}  ->  {end_date}")
        print(f"  Strategy: {self.strategy_type.upper()} (min_rsi: {self.min_rsi_2})")
        print(f"  Days   : {len(trading_days)} | Rebalance: Every {self.rebalance_days}d | Max Holdings: {self.top_n}")
        print(f"  Capital: INR {self.portfolio.initial_capital:,.0f}")
        print(f"{'='*60}\n")

        benchmark_start = self.benchmark_df.loc[trading_days[0], 'Close']
        benchmark_initial_units = self.portfolio.initial_capital / benchmark_start

        last_regime = "Sideways"
        day_counter = 0

        # Equity Curve Protection Peak Tracking
        max_portfolio_val = self.portfolio.initial_capital
        current_drawdown = 0.0

        for day in trading_days:
            # ── Current prices for all holdings ──────────────────────────────
            current_prices = {}
            for ticker in list(self.portfolio.holdings.keys()):
                snap = self._get_snapshot(self.universe_data.get(ticker, pd.DataFrame()), day)
                if snap is not None and not snap.empty:
                    current_prices[ticker] = float(snap.iloc[-1]['Close'])

            portfolio_val = self.portfolio.total_value(current_prices)

            # Update Peak and Drawdown for Equity Curve Protection
            if portfolio_val > max_portfolio_val:
                max_portfolio_val = portfolio_val
            current_drawdown = (max_portfolio_val - portfolio_val) / max_portfolio_val

            # Apply Risk Reductions based on equity curve drawdown levels
            risk_multiplier = 1.0
            pause_new_entries = False
            if current_drawdown >= 0.12:
                pause_new_entries = True
                risk_multiplier = 0.0
            elif current_drawdown >= 0.08:
                risk_multiplier = 0.5

            # Get daily benchmark and VIX values
            idx_bench_snap = self.benchmark_df[self.benchmark_df.index <= day]
            nifty_close = float(idx_bench_snap.iloc[-1]['Close']) if not idx_bench_snap.empty else 0
            nifty_ema200 = float(idx_bench_snap.iloc[-1]['EMA_200']) if not idx_bench_snap.empty and 'EMA_200' in idx_bench_snap.columns else 0

            if self.vix_df is not None:
                vix_snap = self.vix_df[self.vix_df.index <= day]
                vix_close = float(vix_snap.iloc[-1]['Close']) if not vix_snap.empty else 15.0
            else:
                vix_close = 15.0

            # ── Open prices for holdings (for execution on day T+1) ───────────
            open_prices = {}
            for ticker in list(self.portfolio.holdings.keys()):
                hist = self.universe_data.get(ticker)
                if hist is not None and day in hist.index:
                    open_prices[ticker] = float(hist.loc[day, 'Open'])
                else:
                    open_prices[ticker] = current_prices.get(ticker, self.portfolio.holdings[ticker]['entry_price'])

            # ── Benchmark value ───────────────────────────────────────────────
            benchmark_val = float(idx_bench_snap.iloc[-1]['Close']) * benchmark_initial_units if not idx_bench_snap.empty else self.portfolio.initial_capital

            self.equity_curve.append({
                'date': day.isoformat(),
                'portfolio_value': round(portfolio_val, 2),
                'benchmark_value': round(benchmark_val, 2),
                'cash': round(self.portfolio.cash, 2),
                'regime': last_regime
            })

            # ── Daily risk monitoring & Exits ─────────────────────────────────
            if self.portfolio.holdings:
                for ticker in list(self.portfolio.holdings.keys()):
                    hist = self.universe_data.get(ticker)
                    if hist is not None and day in hist.index:
                        pos = self.portfolio.holdings[ticker]
                        entry_price = pos['entry_price']
                        shares = pos['shares']
                        entry_date = pos['entry_date']
                        entry_atr = pos.get('entry_atr', 0.0)
                        stop_loss_price = pos.get('stop_loss_price', entry_price * 0.975)
                        is_half_sold = pos.get('is_half_sold', False)
                        hold_days = (day - entry_date).days

                        open_price = hist.loc[day, 'Open']
                        low_price = hist.loc[day, 'Low']
                        high_price = hist.loc[day, 'High']
                        curr_price = hist.loc[day, 'Close']

                        # Determine target R-multiple adaptively
                        regime_target_mult = 2.0
                        if last_regime == "Bull":
                            regime_target_mult = 3.0
                        elif last_regime == "Sideways":
                            regime_target_mult = 2.0
                        else:
                            regime_target_mult = 1.5

                        if vix_close > self.vix_threshold:
                            regime_target_mult = 1.5

                        is_stopped = False
                        
                        # 1. ATR Stop Loss check (incorporating Gap-Risk protection)
                        if open_price < stop_loss_price:
                            self.portfolio.sell(ticker, open_price, day, reason=f"Gap-Down Stop Loss (Open {open_price:.2f} < Stop {stop_loss_price:.2f})")
                            self.cooldown_until[ticker] = day + pd.Timedelta(days=self.cooldown_days)
                            is_stopped = True
                        elif low_price <= stop_loss_price:
                            self.portfolio.sell(ticker, stop_loss_price, day, reason=f"ATR Stop Loss (Low < {stop_loss_price:.2f})")
                            self.cooldown_until[ticker] = day + pd.Timedelta(days=self.cooldown_days)
                            is_stopped = True

                        if not is_stopped:
                            # 2. Check Partial Exit
                            stop_distance = entry_atr * self.atr_multiplier
                            target_price = entry_price + (stop_distance * regime_target_mult)
                            
                            if not is_half_sold and high_price >= target_price:
                                half_shares = shares / 2.0
                                friction_pct = self.portfolio.brokerage_pct + self.portfolio.slippage_pct
                                amount = half_shares * target_price * (1 - friction_pct)
                                self.portfolio.cash += amount
                                
                                entry_friction = half_shares * entry_price * friction_pct
                                exit_friction = half_shares * target_price * friction_pct
                                pnl = (target_price - entry_price) * half_shares - entry_friction - exit_friction
                                
                                entry_s = pos.get('entry_score', 0)
                                self.portfolio.score_metrics[entry_s]['profit_contribution'] += pnl
                                
                                self.portfolio.trades.append({
                                    'date': day.isoformat(), 'ticker': ticker, 'action': 'SELL_PARTIAL',
                                    'price': target_price, 'shares': round(half_shares, 4),
                                    'value': round(amount, 2), 'pnl': round(pnl, 2),
                                    'reason': f"Partial Profit {regime_target_mult}R",
                                    'hold_days': hold_days,
                                    'sector': SECTOR_MAPPING.get(ticker, "Other"),
                                    'entry_score': entry_s,
                                    'rsi_depth': pos.get('rsi_depth'),
                                    'vol_ratio': pos.get('vol_ratio'),
                                    'rel_strength': pos.get('rel_strength'),
                                    'regime': pos.get('regime')
                                })
                                pos['shares'] = shares - half_shares
                                pos['is_half_sold'] = True
                                is_half_sold = True

                            # 3. Trailing Stop adjustment (only after booking half profit)
                            if is_half_sold:
                                hist_since_entry = hist.loc[entry_date:day]
                                highest_high = hist_since_entry['High'].max() if 'High' in hist_since_entry.columns else hist_since_entry['Close'].max()
                                new_stop = highest_high - (entry_atr * self.atr_multiplier)
                                pos['stop_loss_price'] = max(stop_loss_price, new_stop)

                            # 4. Time Exits
                            pnl_pct = (curr_price - entry_price) / entry_price
                            if hold_days >= self.stagnant_days and pnl_pct <= 0:
                                self.portfolio.sell(ticker, curr_price, day, reason=f"Stagnant Exit ({hold_days}d PnL <= 0)")
                            elif hold_days >= 7:
                                self.portfolio.sell(ticker, curr_price, day, reason="Time Exit (7 Days)")

            # --- REBALANCE LOGIC ---
            if day_counter % self.rebalance_days == 0:
                idx_snap = self._get_snapshot(self.benchmark_df, day)
                regime   = detect_regime_from_df(idx_snap)
                last_regime = regime

                print(f"  {day.date()} | Regime: {regime:<10} | Portfolio: INR {portfolio_val:>12,.0f}", end="")

                if regime == "Bear" and self.go_cash_on_bear:
                    if self.portfolio.holdings:
                        self.portfolio.liquidate_all(open_prices, day)
                        print(f"  -> Liquidated to cash", end="")
                else:
                    # Adaptive max concurrent trades (Bull: top_n, Sideways: top_n - 2, High VIX: max 2)
                    current_top_n = self.top_n if regime == "Bull" else max(1, self.top_n - 2)
                    if vix_close > self.vix_threshold:
                        current_top_n = min(current_top_n, 2)

                    # Score and select top stocks — per dedicated sleeve
                    per_sleeve = self._score_universe(day, regime, nifty_close, nifty_ema200, vix_close)

                    # Queue Saturation Analytics (use combined unique count)
                    all_tickers_seen = set()
                    for arch_list in per_sleeve.values():
                        for r in arch_list:
                            all_tickers_seen.add(r['ticker'])
                    slots_available = self.max_open_positions - len(self.portfolio.holdings)
                    if slots_available > 0:
                        self.queue_pressure_log.append(len(all_tickers_seen) / slots_available)

                    # Assemble candidates from each sleeve up to its reserved slot count.
                    # Dedup by ticker: first sleeve to claim a ticker wins.
                    seen_tickers: set[str] = set()
                    top_candidates: list[dict] = []
                    for arch, slots in self.sleeve_config.items():
                        # Scale sleeve slots with regime (same adaptive logic as before)
                        arch_slots = slots if regime == "Bull" else max(1, slots - 1)
                        if vix_close > self.vix_threshold:
                            arch_slots = min(arch_slots, 1)
                        arch_candidates = per_sleeve.get(arch, [])
                        for cand in arch_candidates:
                            if cand['ticker'] not in seen_tickers:
                                # Override archetype tag to reflect which sleeve selected it
                                cand = dict(cand)
                                cand['archetype'] = arch
                                top_candidates.append(cand)
                                seen_tickers.add(cand['ticker'])
                            if len([c for c in top_candidates if c.get('archetype') == arch]) >= arch_slots:
                                break
                    
                    # Track top tickers
                    top_tickers = [c['ticker'] for c in top_candidates]

                    # Sell positions that are no longer in top N (Soft hold limit of 5 days)
                    for ticker in list(self.portfolio.holdings.keys()):
                        if ticker not in top_tickers:
                            hold_days = (day - self.portfolio.holdings[ticker]['entry_date']).days
                            if hold_days >= 5:
                                price = open_prices.get(ticker, self.portfolio.holdings[ticker]['entry_price'])
                                self.portfolio.sell(ticker, price, day, "Dropped from Top-N")
                            else:
                                self.top_n_exits_blocked += 1

                    # Buy new positions (buy at today's open price)
                    if not pause_new_entries:
                        for candidate in top_candidates:
                            ticker = candidate['ticker']
                            entry_score = candidate.get('entry_score', 0)
                            if ticker in self.portfolio.holdings: continue
                            
                            # ── Portfolio cap: Max open positions ─────────────
                            if len(self.portfolio.holdings) >= self.max_open_positions:
                                self.rejected_signals.append({
                                    'date': day.isoformat(), 'ticker': ticker,
                                    'entry_score': entry_score, 'reason': 'Portfolio Full'
                                })
                                continue

                            # ── Correlation cap: Max 2 per sector ─────────────
                            sector = SECTOR_MAPPING.get(ticker, "Other")
                            sector_count = sum(1 for t in self.portfolio.holdings if SECTOR_MAPPING.get(t, "Other") == sector)
                            if sector_count >= self.max_positions_per_sector:
                                self.rejected_signals.append({
                                    'date': day.isoformat(), 'ticker': ticker,
                                    'entry_score': entry_score, 'reason': 'Sector Cap'
                                })
                                continue
                            
                            hist = self.universe_data.get(ticker)
                            if hist is None or day not in hist.index: continue
                            
                            price = float(hist.loc[day, 'Open'])
                            entry_atr = hist.loc[day, 'ATR']
                            if pd.isna(entry_atr) or entry_atr <= 0:
                                entry_atr = price * 0.02

                            stop_distance = entry_atr * self.atr_multiplier
                            stop_loss_price = price - stop_distance

                            # Score-Weighted Position Sizing
                            score_multiplier = 1.0
                            if entry_score == 7:
                                score_multiplier = 1.10
                            elif entry_score >= 8:
                                score_multiplier = 1.25

                            day_risk_pct = self.risk_pct * risk_multiplier
                            if vix_close > self.vix_threshold:
                                day_risk_pct *= 0.5
                                
                            # Max Single Trade Risk Cap
                            effective_risk_pct = min(day_risk_pct * score_multiplier, 0.01)
                                
                            risk_amount = portfolio_val * effective_risk_pct
                            shares = risk_amount / stop_distance
                            target_amount = shares * price

                            # Portfolio Constraints: Max 20% stock size, max equal weight size
                            equal_weight_cap = portfolio_val / max(1, current_top_n)
                            target_amount = min(target_amount, 0.20 * portfolio_val, equal_weight_cap, self.portfolio.cash / 1.0025)

                            # Sector value cap (Max 20% per sector by value)
                            sector_val = sum(h['shares'] * current_prices.get(t, h['entry_price']) for t, h in self.portfolio.holdings.items() if SECTOR_MAPPING.get(t, "Other") == sector)
                            if sector_val + target_amount > 0.20 * portfolio_val:
                                space_left = max(0.0, 0.20 * portfolio_val - sector_val)
                                target_amount = min(target_amount, space_left)
                                if target_amount < price:
                                    continue

                            # Portfolio Heat Limit check (Max 4% total risk)
                            current_heat = sum(h['shares'] * (h['entry_price'] - h.get('stop_loss_price', h['entry_price']*0.975)) for h in self.portfolio.holdings.values())
                            new_trade_risk = (target_amount / price) * stop_distance
                            if current_heat + new_trade_risk > 0.04 * portfolio_val:
                                heat_space = max(0.0, 0.04 * portfolio_val - current_heat)
                                if heat_space < new_trade_risk:
                                    target_amount = (heat_space / stop_distance) * price
                                    target_amount = min(target_amount, self.portfolio.cash / 1.0025)
                                    if target_amount < price:
                                        continue

                            # Execute position purchase
                            shares_to_buy = target_amount / price
                            meta = {
                                'rsi_depth': candidate.get('rsi_depth'),
                                'vol_ratio': candidate.get('vol_ratio'),
                                'rel_strength': candidate.get('rel_strength'),
                                'regime': regime,
                                'archetype': candidate.get('archetype', 'MR'),
                                'trigger_matrix': candidate.get('trigger_matrix', {})
                            }
                            self.portfolio.buy(ticker, shares_to_buy, price, day, reason=f"{regime} Regime Entry", entry_score=entry_score, metadata=meta)
                            if ticker in self.portfolio.holdings:
                                self.portfolio.holdings[ticker]['entry_atr'] = entry_atr
                                self.portfolio.holdings[ticker]['stop_loss_price'] = stop_loss_price
                                self.portfolio.holdings[ticker]['is_half_sold'] = False

                    held = list(self.portfolio.holdings.keys())
                    print(f"  | Holdings: {', '.join([t.split('.')[0] for t in held])}", end="")

                print()

            day_counter += 1
            
            # Exposure Audit Tracking
            open_pos = len(self.portfolio.holdings)
            cap_deployed = sum(h['shares'] * current_prices.get(t, h['entry_price']) for t, h in self.portfolio.holdings.items())
            daily_heat = sum(h['shares'] * (h['entry_price'] - h.get('stop_loss_price', h['entry_price']*0.975)) for h in self.portfolio.holdings.values())
            
            self.exposure_log.append({
                'open_positions': open_pos,
                'capital_deployed': cap_deployed,
                'heat': daily_heat
            })

        print(f"  Simulation complete. {len(self.equity_curve)} data points recorded.\n")
        
        # Rejection reason summary
        rejection_counts = collections.Counter(sig['reason'] for sig in self.rejected_signals)
        if rejection_counts:
            print(f"  Rejected Signals: {dict(rejection_counts)}\n")

        if self.queue_pressure_log:
            avg_pressure = sum(self.queue_pressure_log) / len(self.queue_pressure_log)
            print(f"  Queue Pressure Ratio (Signals/Slots): {avg_pressure:.2f}\n")

        # Exposure Audit
        if self.exposure_log:
            avg_open_pos = sum(d['open_positions'] for d in self.exposure_log) / len(self.exposure_log)
            avg_cap_dep = sum(d['capital_deployed'] for d in self.exposure_log) / len(self.exposure_log)
            avg_heat = sum(d['heat'] for d in self.exposure_log) / len(self.exposure_log)
            peak_heat = max((d['heat'] for d in self.exposure_log), default=0)
            print(f"  Exposure Audit:")
            print(f"    Avg Open Positions : {avg_open_pos:.1f}")
            print(f"    Avg Cap Deployed   : INR {avg_cap_dep:>10,.0f}")
            print(f"    Avg Heat           : INR {avg_heat:>10,.0f}")
            print(f"    Peak Heat          : INR {peak_heat:>10,.0f}")
            print(f"    Top-N Exits Blocked: {self.top_n_exits_blocked}\n")
            
        print(f"  Shadow Book (Score 6): {len(self.shadow_book)} signals logged.\n")

        # Print Risk-Adjusted Contribution
        print(f"  Risk-Adjusted Contribution (per Entry Score):")
        for s in sorted(self.portfolio.score_metrics.keys()):
            m = self.portfolio.score_metrics[s]
            if m['trades'] > 0:
                eff = m['profit_contribution'] / max(1.0, m['capital_used'])
                print(f"    Score {s:2d} | Trades: {m['trades']:3d} | Cap Used: INR {m['capital_used']:>10,.0f} | Profit: INR {m['profit_contribution']:>10,.0f} | Eff: {eff:.4f}")
        print()

        return {
            'equity_curve': self.equity_curve,
            'trades': self.portfolio.trades,
            'rejected_signals': self.rejected_signals,
            'final_value': self.portfolio.total_value(current_prices),
            'final_cash': self.portfolio.cash,
            'score_metrics': self.portfolio.score_metrics
        }
