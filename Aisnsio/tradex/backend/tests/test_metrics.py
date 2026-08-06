"""
test_metrics.py — the engine's metric math, checked against hand computation.

Two flavours:
  1. Fully hand-numbered cases against the engine's *exposed* metric helpers
     (montecarlo._path_metrics for drawdown, validation.walk_forward).
  2. Self-consistency: recompute win-rate / profit-factor / annualised Sharpe /
     max-drawdown from a real backtest's own trade_returns + equity curve using
     the formulas documented in backtest.py, and assert they equal the Result.
"""
from __future__ import annotations
import numpy as np
import pytest

from engine_core import backtest as BT, strategy as S, market
from engine_core import validation as V
from engine_core.montecarlo import _path_metrics

BARS_PER_YEAR_DAY = 252


# --------------------------------------------------------------------------- #
# hand-numbered cases against exposed helpers
# --------------------------------------------------------------------------- #
def test_max_drawdown_known_curve():
    # one equity path; running max = 100,110,110,120,120,120
    eq = np.array([[100.0, 110.0, 90.0, 120.0, 60.0, 90.0]])
    final_ret, max_dd, min_eq = _path_metrics(eq, ruin_floor=50.0)
    assert abs(final_ret[0] - (-10.0)) < 1e-9          # ends at 90
    assert abs(max_dd[0] - (-50.0)) < 1e-9             # 60 vs peak 120 -> -50%
    assert abs(min_eq[0] - 60.0) < 1e-9


def test_walk_forward_all_positive():
    eq = np.linspace(100.0, 200.0, 101)  # strictly increasing
    pos, eff, folds = V.walk_forward(eq, folds=5)
    assert len(folds) == 5
    assert pos == 1.0                     # every fold positive
    assert all(f > 0 for f in folds)
    assert eff > 0                        # later half also grows


def test_walk_forward_partial_positive():
    # up then down: first half gains, second half gives it all back
    eq = np.concatenate([np.linspace(100.0, 150.0, 50),
                         np.linspace(150.0, 100.0, 50)])
    pos, eff, folds = V.walk_forward(eq, folds=4)
    assert 0.0 <= pos <= 1.0
    assert pos < 1.0                      # not every fold is positive


# --------------------------------------------------------------------------- #
# self-consistency on a real backtest
# --------------------------------------------------------------------------- #
def _known_backtest():
    bars = market.get_bars("EURUSD", "H1", 6000)
    g = S.Genome(symbol="EURUSD", tf="H1", signals=["sig_mom_break"],
                 direction="BOTH", exec="MARKET2", sl_atr=2.0, rr=1.3,
                 min_agree=1)
    return bars, BT.backtest(bars, g)


def test_profit_factor_and_winrate_match():
    bars, r = _known_backtest()
    tr = np.asarray(r.trade_returns, dtype=float)
    assert r.trades == len(tr) >= 20

    gross_win = tr[tr > 0].sum()
    gross_loss = -tr[tr <= 0].sum()
    if gross_loss > 1e-9:
        exp_pf = gross_win / gross_loss
    else:
        exp_pf = gross_win if gross_win > 0 else 0.0
    exp_pf = min(exp_pf, 99.0)
    assert abs(r.profit_factor - exp_pf) < 1e-6

    exp_win = 100.0 * (tr > 0).sum() / len(tr)
    assert abs(r.win - exp_win) < 1e-9


def test_sharpe_annualization_matches():
    bars, r = _known_backtest()
    tr = np.asarray(r.trade_returns, dtype=float)
    mu, sd = tr.mean(), tr.std()
    if sd <= 1e-9:
        pytest.skip("degenerate zero-variance trade set")

    n = len(bars)
    minutes = market.TF_MINUTES["H1"]
    years = max(n * minutes / (60 * 24 * BARS_PER_YEAR_DAY), 1e-6)
    tpy = r.trades / years
    exp_sharpe = float(np.clip(mu / sd * np.sqrt(max(tpy, 1e-6)), -8, 12))
    assert abs(r.sharpe - exp_sharpe) < 1e-6


def test_max_drawdown_matches_equity_curve():
    bars, r = _known_backtest()
    eq = np.asarray(r.equity, dtype=float)
    running_max = np.maximum.accumulate(eq)
    dd = (eq / running_max - 1.0) * 100.0
    assert abs(r.dd - dd.min()) < 1e-6
    assert r.dd <= 0.0
