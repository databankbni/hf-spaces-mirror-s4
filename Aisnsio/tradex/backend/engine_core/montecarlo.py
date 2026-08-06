"""
montecarlo.py — Monte Carlo robustness over a strategy's REAL backtested trades.

The point of this module is to prove a strategy's headline numbers aren't a
lucky ordering of a handful of trades. It runs the engine's real event-driven
backtest ONCE (backtest.backtest on real bars from market.get_bars), pulls the
actual per-trade result sequence it produced — `Result.trade_returns`, the list
of R-multiples the simulator recorded, one per closed trade — and then perturbs
only that real sequence:

  BOOTSTRAP — resample the real trades with replacement to build thousands of
              alternate equity paths. Answers "given this edge, how wide is the
              cone of outcomes?"
  SHUFFLE   — keep the exact same trades but randomise their ORDER. The set of
              returns (and therefore the final return, win-rate, Sharpe) is
              invariant to order, so this isolates PATH dependence: how bad the
              drawdown / ruin risk gets purely from an unlucky sequencing.

Everything is vectorised with numpy and deterministic given `seed`. No trades
are fabricated — if the real backtest produced too few trades to resample
meaningfully we say so instead of returning noise.
"""
from __future__ import annotations
from dataclasses import fields as _dc_fields
import numpy as np

from . import strategy as S
from . import backtest as BT
from .market import get_bars, TF_MINUTES, SYMBOL_SPEC

BARS_PER_YEAR_DAY = 252
MIN_TRADES = 10          # below this, bootstrap is meaningless
MAX_RUNS = 5000          # hard cap so an API call can't hang the server
DEFAULT_RUNS = 1000
BAND_POINTS = 60         # downsample resolution for equity bands / samples
N_SAMPLE_PATHS = 20
DEFAULT_SEED = 20260718


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _genome_from(strategy) -> S.Genome:
    """Accept a Genome, a genome dict (e.g. vault entry['genome'] which carries
    extra label keys), and coerce to a real Genome."""
    if isinstance(strategy, S.Genome):
        return strategy
    if isinstance(strategy, dict):
        valid = {f.name for f in _dc_fields(S.Genome)}
        clean = {k: v for k, v in strategy.items() if k in valid}
        if "symbol" not in clean or "tf" not in clean:
            raise ValueError("genome dict missing 'symbol'/'tf'")
        clean.setdefault("signals", [])
        return S.Genome(**clean)
    raise TypeError(f"unsupported strategy type: {type(strategy).__name__}")


def _pctiles(a: np.ndarray, ps) -> dict:
    q = np.percentile(a, ps)
    return {f"p{int(p)}": round(float(v), 2) for p, v in zip(ps, q)}


def _downsample(arr: np.ndarray, n: int) -> list:
    arr = np.asarray(arr, dtype=float)
    if len(arr) <= n:
        return [round(float(x), 2) for x in arr]
    idx = np.linspace(0, len(arr) - 1, n).astype(int)
    return [round(float(arr[i]), 2) for i in idx]


def _equity_paths(samples_frac: np.ndarray) -> np.ndarray:
    """Turn a (runs, T) matrix of per-trade fractional returns into a
    (runs, T+1) matrix of compounding equity paths starting at 100."""
    runs = samples_frac.shape[0]
    growth = np.cumprod(1.0 + samples_frac, axis=1) * 100.0
    start = np.full((runs, 1), 100.0)
    return np.hstack([start, growth])


def _path_metrics(eq: np.ndarray, ruin_floor: float):
    """From (runs, T+1) equity paths return (final_ret%, max_dd% negative,
    min_equity) per run."""
    final_ret = eq[:, -1] - 100.0
    running_max = np.maximum.accumulate(eq, axis=1)
    dd = (eq / running_max - 1.0) * 100.0
    max_dd = dd.min(axis=1)
    min_eq = eq.min(axis=1)
    return final_ret, max_dd, min_eq


# --------------------------------------------------------------------------- #
# core
# --------------------------------------------------------------------------- #
def monte_carlo(strategy, symbol: str, tf: str, runs: int = DEFAULT_RUNS,
                seed: int = DEFAULT_SEED, risk_pct: float = 1.0,
                ruin_pct: float = 50.0, n_bars: int = 6000) -> dict:
    """Monte Carlo a strategy over its REAL backtested trades.

    Runs the engine's real backtest once on real bars, then resamples the
    resulting per-trade R-multiples to build a distribution of outcomes.

    Returns a JSON-safe dict. On failure (bad symbol/tf, too few trades) returns
    {"ok": False, "reason": ...} rather than garbage.
    """
    # ---- validate inputs -------------------------------------------------- #
    if tf not in TF_MINUTES:
        return {"ok": False, "reason": f"unknown timeframe '{tf}'"}
    if not symbol or not isinstance(symbol, str):
        return {"ok": False, "reason": "symbol required"}
    runs = int(max(100, min(int(runs), MAX_RUNS)))
    ruin_pct = float(min(max(ruin_pct, 1.0), 99.0))
    risk_pct = float(min(max(risk_pct, 0.01), 100.0))

    try:
        genome = _genome_from(strategy)
    except (TypeError, ValueError) as e:
        return {"ok": False, "reason": str(e)}

    # ---- the REAL backtest ------------------------------------------------ #
    bars = get_bars(symbol, tf, n_bars, seed)
    result = BT.backtest(bars, genome, risk_pct=risk_pct)

    R = np.asarray(result.trade_returns, dtype=float)  # per-trade R-multiples
    T = R.size
    if T < MIN_TRADES:
        return {"ok": False, "reason": "too few trades",
                "trades": int(T), "min_trades": MIN_TRADES,
                "symbol": symbol, "tf": tf}

    # per-trade fractional return on equity, exactly as the backtester applies
    # it: pnl_frac = (risk_pct/100) * R  ->  equity *= (1 + pnl_frac)
    frac = (risk_pct / 100.0) * R

    ruin_floor = 100.0 * (1.0 - ruin_pct / 100.0)

    # annualisation for per-run Sharpe (mirrors backtest.py)
    n = len(bars)
    minutes = TF_MINUTES.get(tf, 60)
    years = max(n * minutes / (60 * 24 * BARS_PER_YEAR_DAY), 1e-6)
    tpy = T / years
    sqrt_tpy = np.sqrt(max(tpy, 1e-6))

    rng = np.random.default_rng(seed)

    # ---- BOOTSTRAP: resample trades with replacement ---------------------- #
    boot_idx = rng.integers(0, T, size=(runs, T))
    boot_R = R[boot_idx]
    boot_frac = frac[boot_idx]
    boot_eq = _equity_paths(boot_frac)
    b_ret, b_dd, b_min = _path_metrics(boot_eq, ruin_floor)

    mu = boot_R.mean(axis=1)
    sd = boot_R.std(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boot_sharpe = np.where(sd > 1e-9, mu / sd * sqrt_tpy, 0.0)
    boot_sharpe = np.clip(boot_sharpe, -8, 12)

    prob_profit = float((b_ret > 0).mean())
    prob_ruin = float((b_min <= ruin_floor).mean())

    # ---- SHUFFLE: same trades, random order (path dependence) ------------- #
    shuf = np.argsort(rng.random((runs, T)), axis=1)
    shuf_frac = frac[shuf]
    shuf_eq = _equity_paths(shuf_frac)
    s_ret, s_dd, s_min = _path_metrics(shuf_eq, ruin_floor)
    shuf_prob_ruin = float((s_min <= ruin_floor).mean())

    # ---- equity bands + sample paths (from bootstrap) --------------------- #
    band_p5 = np.percentile(boot_eq, 5, axis=0)
    band_p50 = np.percentile(boot_eq, 50, axis=0)
    band_p95 = np.percentile(boot_eq, 95, axis=0)

    sample_ids = np.linspace(0, runs - 1, min(N_SAMPLE_PATHS, runs)).astype(int)
    samples = [_downsample(boot_eq[i], BAND_POINTS) for i in sample_ids]

    return {
        "ok": True,
        "runs": runs,
        "symbol": symbol,
        "tf": tf,
        "risk_pct": round(risk_pct, 3),
        "ruin_floor_pct": round(ruin_pct, 1),
        "base": {
            "ret": round(float(result.ret), 2),
            "dd": round(float(result.dd), 2),
            "sharpe": round(float(result.sharpe), 2),
            "trades": int(result.trades),
            "win": round(float(result.win), 1),
            "profit_factor": round(float(result.profit_factor), 2),
        },
        "dist": {
            "ret_pctiles": _pctiles(b_ret, [5, 25, 50, 75, 95]),
            "dd_pctiles": {
                "p50": round(float(np.percentile(b_dd, 50)), 2),
                "p95": round(float(np.percentile(b_dd, 5)), 2),   # 5th pct = deeper dd
                "worst": round(float(b_dd.min()), 2),
            },
            "prob_profit": round(prob_profit, 4),
            "prob_ruin": round(prob_ruin, 4),
            "sharpe_med": round(float(np.median(boot_sharpe)), 2),
        },
        # path-dependence: identical trade set, only the ORDER varies
        "shuffle": {
            "dd_pctiles": {
                "p50": round(float(np.percentile(s_dd, 50)), 2),
                "p95": round(float(np.percentile(s_dd, 5)), 2),
                "worst": round(float(s_dd.min()), 2),
            },
            "prob_ruin": round(shuf_prob_ruin, 4),
            # sanity: final return is order-invariant, so this ~= base.ret
            "ret_med": round(float(np.median(s_ret)), 2),
        },
        "bands": {
            "p5": _downsample(band_p5, BAND_POINTS),
            "p50": _downsample(band_p50, BAND_POINTS),
            "p95": _downsample(band_p95, BAND_POINTS),
        },
        "samples": samples,
    }


# --------------------------------------------------------------------------- #
# FastAPI surface
# --------------------------------------------------------------------------- #
try:
    from fastapi import APIRouter, HTTPException
    from pydantic import BaseModel

    mc_router = APIRouter()

    class MCRequest(BaseModel):
        symbol: str
        tf: str
        runs: int | None = DEFAULT_RUNS
        seed: int | None = DEFAULT_SEED
        risk: float | None = 1.0
        ruin_pct: float | None = 50.0
        strategy: dict | None = None
        vault_id: str | None = None

    def _resolve_strategy(req: "MCRequest"):
        """Return a Genome from either a passed genome dict or a vault_id."""
        if req.strategy:
            return _genome_from(req.strategy)
        if req.vault_id:
            from .vault import Vault
            for e in Vault().all():
                if e.get("id") == req.vault_id or e.get("_key") == req.vault_id:
                    g = e.get("genome")
                    if not g:
                        raise HTTPException(422, "vault entry has no genome")
                    # vault genome carries symbol/tf; keep them consistent
                    g = dict(g)
                    g.setdefault("symbol", e.get("asset", req.symbol))
                    g.setdefault("tf", e.get("tf", req.tf))
                    return _genome_from(g)
            raise HTTPException(404, f"vault_id '{req.vault_id}' not found")
        raise HTTPException(422, "provide either 'strategy' or 'vault_id'")

    @mc_router.get("/api/montecarlo/health")
    def montecarlo_health():
        return {"ok": True}

    @mc_router.post("/api/montecarlo")
    def montecarlo_endpoint(req: MCRequest):
        if req.tf not in TF_MINUTES:
            raise HTTPException(422, f"unknown timeframe '{req.tf}'")
        if not req.symbol:
            raise HTTPException(422, "symbol required")
        try:
            genome = _resolve_strategy(req)
        except (TypeError, ValueError) as e:
            raise HTTPException(422, str(e))
        res = monte_carlo(
            genome, req.symbol, req.tf,
            runs=req.runs or DEFAULT_RUNS,
            seed=req.seed if req.seed is not None else DEFAULT_SEED,
            risk_pct=req.risk or 1.0,
            ruin_pct=req.ruin_pct if req.ruin_pct is not None else 50.0,
        )
        return res

except ImportError:  # FastAPI not installed — core monte_carlo still usable
    mc_router = None
