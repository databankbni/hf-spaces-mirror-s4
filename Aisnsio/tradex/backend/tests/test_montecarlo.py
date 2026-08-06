"""
test_montecarlo.py — Monte Carlo robustness over a strategy's real trades.

With enough trades the distribution must be sane: ordered return percentiles,
ordered drawdown percentiles, and probabilities in [0, 1].  Below MIN_TRADES the
module must refuse (ok:false) rather than resample noise.
"""
from __future__ import annotations
import pytest

from engine_core import strategy as S
from engine_core.montecarlo import monte_carlo, MIN_TRADES


def _mom_genome(symbol):
    return S.Genome(symbol=symbol, tf="H1", signals=["sig_mom_break"],
                    direction="BOTH", exec="MARKET2", sl_atr=2.0, rr=1.2,
                    min_agree=1)


def test_monte_carlo_distribution_is_sane():
    g = _mom_genome("EURUSD")
    res = monte_carlo(g, "EURUSD", "H1", runs=300, seed=20260718)
    assert res["ok"] is True
    assert res["base"]["trades"] >= MIN_TRADES

    # return percentiles must be monotonically ordered
    p = res["dist"]["ret_pctiles"]
    assert p["p5"] <= p["p25"] <= p["p50"] <= p["p75"] <= p["p95"]

    # drawdowns are <= 0; median dd is shallower than the 5th-pct which is
    # shallower than the worst.
    dd = res["dist"]["dd_pctiles"]
    assert dd["p50"] >= dd["p95"] >= dd["worst"]
    assert dd["worst"] <= 0.0

    # probabilities in range
    assert 0.0 <= res["dist"]["prob_profit"] <= 1.0
    assert 0.0 <= res["dist"]["prob_ruin"] <= 1.0
    assert 0.0 <= res["shuffle"]["prob_ruin"] <= 1.0

    # compounding is order-invariant, so shuffling the same trades leaves the
    # final return essentially unchanged from the base backtest.
    assert abs(res["shuffle"]["ret_med"] - res["base"]["ret"]) < 1.0

    # equity bands are ordered p5 <= p50 <= p95 at every point
    b = res["bands"]
    assert len(b["p5"]) == len(b["p50"]) == len(b["p95"])
    for lo, mid, hi in zip(b["p5"], b["p50"], b["p95"]):
        assert lo <= mid <= hi


def test_monte_carlo_too_few_trades_guard():
    # a purely synthetic symbol with < 300 bars -> backtest yields 0 trades
    g = _mom_genome("SYNTHONLY_MC")
    res = monte_carlo(g, "SYNTHONLY_MC", "H1", runs=200, seed=1, n_bars=250)
    assert res["ok"] is False
    assert res["reason"] == "too few trades"
    assert res["trades"] < MIN_TRADES


def test_monte_carlo_unknown_timeframe_guard():
    g = _mom_genome("EURUSD")
    res = monte_carlo(g, "EURUSD", "NOPE", runs=200, seed=1)
    assert res["ok"] is False
    assert "timeframe" in res["reason"]
