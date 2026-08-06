"""
backtest.py — event-driven backtester.

Given a genome and a block of OHLC bars it simulates trades bar-by-bar:
enter on the bar after a signal fires (respecting exec style, session, bias
and filters), place a stop-loss at sl_atr * ATR and a take-profit at
RR * stop, then walk forward until one is touched (or a max holding period /
Friday close). Trades are sized so a full stop loses `risk`% of equity and a
full target wins `risk * RR`%. Costs (spread, slippage, commission) are
charged on every trade.

Returns a Result with the real metrics the whole dashboard is built on:
net return, max drawdown, win rate, Sharpe, profit factor, trade count, an
equity curve, and the in-sample / out-of-sample split used by the validator.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from . import strategy as S
from .market import TF_MINUTES

BARS_PER_YEAR_DAY = 252


@dataclass
class Result:
    ret: float            # net return %  (in-sample+oos combined)
    dd: float             # max drawdown % (negative)
    win: float            # win rate %
    sharpe: float
    profit_factor: float
    trades: int
    is_ret: float         # in-sample return %
    oos_ret: float        # out-of-sample return %
    equity: np.ndarray    # equity curve over closed trades (starts at 100)
    trade_returns: np.ndarray  # per-trade % of equity (for correlation)
    exposure: float       # fraction of bars in a position

    def as_row(self) -> dict:
        return {
            "ret": round(self.ret, 2), "dd": round(self.dd, 2),
            "win": round(self.win, 1), "sharpe": round(self.sharpe, 2),
            "profit_factor": round(self.profit_factor, 2), "trades": self.trades,
            "is_ret": round(self.is_ret, 2), "oos_ret": round(self.oos_ret, 2),
        }


_EMPTY = None


def empty_result() -> Result:
    global _EMPTY
    if _EMPTY is None:
        _EMPTY = Result(0.0, 0.0, 0.0, 0.0, 0.0, 0, 0.0, 0.0,
                        np.array([100.0]), np.array([]), 0.0)
    return _EMPTY


def _hour_of_day(t: np.ndarray) -> np.ndarray:
    return (t / 3600.0) % 24.0


def _day_of_week(t: np.ndarray) -> np.ndarray:
    return (t // 86400.0) % 7.0


def backtest(bars, genome: S.Genome, risk_pct: float = 1.0,
             spread_mult: float = 1.0, slippage: bool = True,
             friday_close: bool = True, oos_split: float = 0.7,
             max_hold: int = 60) -> Result:
    n = len(bars)
    if n < 300:
        return empty_result()
    ic = S.indicator_cache(bars)
    sig = S.combined_signal(bars, genome)

    o, h, l, c = bars.open, bars.high, bars.low, bars.close
    atr = ic["atr"]
    ema_htf = ic["ema_htf"]
    doji = ic["doji"]
    hour = _hour_of_day(bars.time)
    dow = _day_of_week(bars.time)

    # session mask
    s0, s1 = S.SESSION_WINDOWS.get(genome.session, (0, 24))
    in_session = (hour >= s0) & (hour < s1)

    # filter masks
    atr_med = np.nanmedian(atr[200:]) if n > 200 else np.nanmedian(atr)
    filt = genome.filter
    ok_filter = np.ones(n, dtype=bool)
    if filt in ("DOJI+VOLATILITY", "DOJI"):
        ok_filter &= ~doji
    if filt in ("DOJI+VOLATILITY", "VOLATILITY"):
        ok_filter &= (atr > atr_med)
    if filt == "RECEDING":
        ok_filter &= (atr < atr_med)
    if filt == "SELECTIVE":
        ok_filter &= ~doji & (atr > 0.6 * atr_med) & (atr < 1.8 * atr_med)

    use_bias = genome.bias not in ("None", "", None)

    point = bars.point
    cost_price = (bars.spread_pts * spread_mult) * point
    slip_price = (bars.spread_pts * 0.4) * point if slippage else 0.0
    commission_R = 0.03  # ~3% of risked amount round-turn

    equity = 100.0
    peak = 100.0
    max_dd = 0.0
    eq_curve = [100.0]
    trade_R = []            # per-trade result in R multiples
    wins = 0
    gross_win = 0.0
    gross_loss = 0.0
    bars_in_pos = 0
    is_end = int(n * oos_split)

    i = 1
    warm = 210
    while i < n - 1:
        if i < warm or not sig[i] or not in_session[i] or not ok_filter[i] \
                or not np.isfinite(atr[i]) or atr[i] <= 0:
            eq_curve.append(equity)
            i += 1
            continue
        direction = 1 if sig[i] > 0 else -1
        if use_bias:
            trend = 1 if c[i] > ema_htf[i] else -1
            if trend != direction:
                eq_curve.append(equity)
                i += 1
                continue

        # entry on next bar
        entry_idx = i + 1
        entry = o[entry_idx]
        fill = True
        if genome.exec in ("LIMIT", "LIMIT2"):
            # wait for a small retrace; ~18% don't fill
            retr = atr[i] * 0.15
            want = entry - retr if direction > 0 else entry + retr
            if direction > 0:
                fill = l[entry_idx] <= want
            else:
                fill = h[entry_idx] >= want
            if fill:
                entry = want
        if not fill:
            eq_curve.append(equity)
            i += 1
            continue
        # costs move entry against us
        entry += direction * (cost_price + slip_price)

        stop_dist = genome.sl_atr * atr[i]
        if stop_dist <= 0:
            eq_curve.append(equity); i += 1; continue
        if direction > 0:
            stop = entry - stop_dist
            target = entry + stop_dist * genome.rr
        else:
            stop = entry + stop_dist
            target = entry - stop_dist * genome.rr

        # walk forward to resolution
        R = None
        j = entry_idx
        end = min(entry_idx + max_hold, n)
        while j < end:
            hi, lo = h[j], l[j]
            if direction > 0:
                if lo <= stop:
                    R = -1.0; break
                if hi >= target:
                    R = genome.rr; break
            else:
                if hi >= stop:
                    R = -1.0; break
                if lo <= target:
                    R = genome.rr; break
            if friday_close and dow[j] >= 4 and hour[j] >= 20:
                exitp = c[j]
                R = direction * (exitp - entry) / stop_dist
                break
            j += 1
        if R is None:  # timed out — mark to market at close
            exitp = c[min(j, n - 1)]
            R = direction * (exitp - entry) / stop_dist
        R -= commission_R
        bars_in_pos += (min(j, n - 1) - entry_idx + 1)

        pnl_frac = (risk_pct / 100.0) * R
        equity *= (1.0 + pnl_frac)
        if equity <= 1.0:
            equity = 1.0
        trade_R.append(R)
        eq_curve.append(equity)
        if R > 0:
            wins += 1
            gross_win += R
        else:
            gross_loss += -R
        peak = max(peak, equity)
        dd = (equity / peak - 1.0) * 100.0
        max_dd = min(max_dd, dd)
        i = j + 1  # no overlapping positions

    trades = len(trade_R)
    if trades == 0:
        return empty_result()

    trade_R = np.array(trade_R)
    ret = equity - 100.0
    win_rate = 100.0 * wins / trades
    pf = gross_win / gross_loss if gross_loss > 1e-9 else (gross_win if gross_win > 0 else 0.0)

    # Sharpe from per-trade returns, annualised by trade frequency
    minutes = TF_MINUTES.get(bars.tf, 60)
    years = max(n * minutes / (60 * 24 * BARS_PER_YEAR_DAY), 1e-6)
    tpy = trades / years
    mu, sd = trade_R.mean(), trade_R.std()
    sharpe = float(mu / sd * np.sqrt(max(tpy, 1e-6))) if sd > 1e-9 else 0.0
    sharpe = float(np.clip(sharpe, -8, 12))

    # in-sample vs out-of-sample split by trade position in time
    eq = np.array(eq_curve)
    split_val = eq[min(is_end, len(eq) - 1)]
    is_ret = split_val - 100.0
    oos_ret = (eq[-1] / split_val - 1.0) * 100.0 if split_val > 0 else 0.0

    exposure = bars_in_pos / n
    return Result(ret=ret, dd=max_dd, win=win_rate, sharpe=sharpe,
                  profit_factor=float(min(pf, 99.0)), trades=trades,
                  is_ret=is_ret, oos_ret=oos_ret, equity=eq,
                  trade_returns=trade_R, exposure=exposure)
