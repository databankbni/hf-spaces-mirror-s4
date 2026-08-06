"""
test_backtester.py — backtester correctness on a hand-built, deterministic
OHLC series where the trades and P&L are computable by hand.

Toy series: a strict linear up-ramp.  close[i] = P0 + i*step, open[i] = prev
close, high[i] = close[i], low[i] = open[i].  Then:
  * True range is exactly `step` every bar -> ATR converges to `step`.
  * sig_mom_break (close > 20-bar rolling high) fires LONG on every bar.
  * With sl_atr=2, rr=1 the stop sits 2*step below entry (never touched on a
    monotone up-ramp) and the target 2*step above entry, so every trade is a
    WIN of exactly rr, minus the engine's fixed 0.03 R round-turn commission.
  * A win resolves exactly `sl_atr*rr` bars after entry, so trades are evenly
    spaced and countable.
"""
from __future__ import annotations
import numpy as np
import pytest

from engine_core import backtest as BT, strategy as S, market


COMMISSION_R = 0.03  # backtest.py charges this per round-turn trade


def make_ramp_bars(n=600, P0=100.0, step=0.5, tf="H1"):
    idx = np.arange(n)
    close = P0 + idx * step
    open_ = np.empty(n)
    open_[0] = P0
    open_[1:] = close[:-1]
    high = close.copy()          # each bar closes at its high (monotone up)
    low = open_.copy()           # and opens at its low
    volume = np.full(n, 1000.0)
    t = idx.astype(float) * 3600.0
    return market.Bars("RAMP", tf, t, open_, high, low, close, volume,
                       point=0.01, spread_pts=10.0)


def _ramp_genome(sl_atr=2.0, rr=1.0):
    return S.Genome(symbol="RAMP", tf="H1", signals=["sig_mom_break"],
                    direction="LONG", exec="MARKET2", sl_atr=sl_atr, rr=rr,
                    filter="None", bias="None", session="Always On",
                    mgmt="None", min_agree=1)


def expected_ramp_trades(n, warm=210, hold=2):
    """Replay the ramp geometry: first eligible bar is the warmup (210), a
    trade resolves `hold` bars later, then no-overlap means the next scan
    starts one bar after resolution."""
    i, count = warm, 0
    while i < n - 1:
        j = i + hold
        if j >= n:
            break
        count += 1
        i = j + 1
    return count


def test_ramp_all_wins_exact():
    n = 600
    bars = make_ramp_bars(n=n)
    g = _ramp_genome(sl_atr=2.0, rr=1.0)
    r = BT.backtest(bars, g, risk_pct=1.0, spread_mult=0.0, slippage=False,
                    friday_close=False)

    # trade count matches the hand-derived geometry (hold = sl_atr*rr = 2 bars)
    assert r.trades == expected_ramp_trades(n, hold=2)
    assert r.trades == 130  # concrete value for n=600

    # every trade is a full-target win of rr minus commission
    assert r.win == 100.0
    assert np.allclose(r.trade_returns, 1.0 - COMMISSION_R)

    # monotone-up equity => no drawdown, and profit factor caps at 99 (no losses)
    assert r.dd == 0.0
    assert r.profit_factor == 99.0

    # compounding P&L: equity *= (1 + risk/100 * R) each trade
    per_trade = 1.0 + (1.0 / 100.0) * (1.0 - COMMISSION_R)
    expected_equity = 100.0 * per_trade ** r.trades
    assert abs((100.0 + r.ret) - expected_equity) < 1e-6
    assert abs(r.equity[-1] - expected_equity) < 1e-6


def test_risk_pct_scales_position_size():
    bars = make_ramp_bars(n=600)
    g = _ramp_genome()
    r1 = BT.backtest(bars, g, risk_pct=1.0, spread_mult=0.0, slippage=False,
                     friday_close=False)
    r2 = BT.backtest(bars, g, risk_pct=2.0, spread_mult=0.0, slippage=False,
                     friday_close=False)
    # same trades, double the per-trade equity fraction
    assert r1.trades == r2.trades
    per_trade2 = 1.0 + (2.0 / 100.0) * (1.0 - COMMISSION_R)
    assert abs((100.0 + r2.ret) - 100.0 * per_trade2 ** r2.trades) < 1e-6
    # bigger risk -> bigger return on a winning system
    assert r2.ret > r1.ret


def test_costs_reduce_pnl():
    """Spread + slippage move the entry against us, pushing the target farther
    and thinning the trade count -> strictly lower net return than zero-cost."""
    bars = make_ramp_bars(n=600)
    g = _ramp_genome()
    no_cost = BT.backtest(bars, g, risk_pct=1.0, spread_mult=0.0,
                          slippage=False, friday_close=False)
    with_cost = BT.backtest(bars, g, risk_pct=1.0, spread_mult=1.0,
                            slippage=True, friday_close=False)
    assert with_cost.ret < no_cost.ret
    # higher spread multiplier hurts at least as much again
    heavy = BT.backtest(bars, g, risk_pct=1.0, spread_mult=5.0,
                        slippage=True, friday_close=False)
    assert heavy.ret <= with_cost.ret


def test_short_series_returns_empty():
    bars = make_ramp_bars(n=250)  # below the 300-bar minimum
    g = _ramp_genome()
    r = BT.backtest(bars, g)
    assert r.trades == 0
    assert r.ret == 0.0


def test_no_signals_no_trades():
    bars = make_ramp_bars(n=600)
    g = _ramp_genome()
    g.signals = []  # nothing can fire
    r = BT.backtest(bars, g, friday_close=False)
    assert r.trades == 0
