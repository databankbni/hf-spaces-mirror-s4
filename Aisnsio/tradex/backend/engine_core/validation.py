"""
validation.py — the part that makes QX "prove its work".

Every candidate that the genetic algorithm likes is pushed through:

  * Walk-forward consistency  — is the equity curve positive across
    contiguous time folds, or was it one lucky stretch?
  * Deflated Sharpe Ratio (DSR) — Bailey & Lopez de Prado: deflate the
    observed Sharpe for the number of trials tried and for non-normal
    (skewed / fat-tailed) trade returns, yielding the probability the edge
    is real rather than the best of many coin-flips.
  * Probability of Backtest Overfitting (PBO) — CSCV-style estimate of how
    often an in-sample winner degrades to below-median out-of-sample.

A survivor only earns a Vault stamp of PASS if all three agree.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
import numpy as np

GAMMA = 0.5772156649015329  # Euler-Mascheroni


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_ppf(p: float) -> float:
    # Acklam's rational approximation to the inverse normal CDF
    p = min(max(p, 1e-9), 1 - 1e-9)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / \
               ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / \
                ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / \
           (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


@dataclass
class Stamp:
    passed: bool
    dsr: float          # probability 0..1
    pbo: float          # probability 0..1 (lower better)
    wf_positive: float  # fraction of folds positive
    wf_eff: float       # later-period return / earlier-period return
    robust: int         # 0..99 headline robustness
    overfit_gap: float  # % IS - OOS (annualised-ish)
    reason: str

    def as_dict(self):
        return {"passed": self.passed, "dsr": round(self.dsr, 3),
                "pbo": round(self.pbo, 3), "wf_positive": round(self.wf_positive, 2),
                "wf_eff": round(self.wf_eff, 2), "robust": self.robust,
                "overfit_gap": round(self.overfit_gap, 1),
                "stamp": "PASS" if self.passed else "FAIL", "reason": self.reason}


def deflated_sharpe(trade_returns: np.ndarray, n_trials: int,
                    sr_trial_std: float) -> float:
    """Probability the true Sharpe > 0 after deflating for n_trials."""
    r = np.asarray(trade_returns, dtype=float)
    N = len(r)
    if N < 8 or r.std() < 1e-9:
        return 0.0
    sr = r.mean() / r.std()
    m = r - r.mean()
    var = (m ** 2).mean()
    skew = (m ** 3).mean() / (var ** 1.5 + 1e-12)
    kurt = (m ** 4).mean() / (var ** 2 + 1e-12)
    K = max(n_trials, 2)
    if sr_trial_std < 1e-9:
        sr_trial_std = abs(sr) * 0.5 + 1e-6
    # expected maximum Sharpe under the null of zero-skill trials
    sr0 = sr_trial_std * ((1 - GAMMA) * _norm_ppf(1 - 1.0 / K)
                          + GAMMA * _norm_ppf(1 - 1.0 / (K * math.e)))
    denom = math.sqrt(max(1e-9, 1 - skew * sr + (kurt - 1) / 4.0 * sr * sr))
    z = (sr - sr0) * math.sqrt(max(N - 1, 1)) / denom
    return float(_norm_cdf(z))


def walk_forward(equity: np.ndarray, folds: int = 5) -> tuple[float, float, list]:
    """From a per-bar equity curve: fraction of folds positive + efficiency."""
    eq = np.asarray(equity, dtype=float)
    if len(eq) < folds + 1:
        return 0.0, 0.0, []
    edges = np.linspace(0, len(eq) - 1, folds + 1).astype(int)
    fold_rets = []
    for a, b in zip(edges[:-1], edges[1:]):
        start = eq[a] if eq[a] > 0 else 1e-6
        fold_rets.append((eq[b] / start - 1.0) * 100.0)
    fold_rets = [round(x, 2) for x in fold_rets]
    pos = sum(1 for x in fold_rets if x > 0) / len(fold_rets)
    half = len(eq) // 2
    early = eq[half] / eq[0] - 1.0
    late = eq[-1] / eq[half] - 1.0 if eq[half] > 0 else 0.0
    eff = late / early if abs(early) > 1e-6 else (1.0 if late > 0 else 0.0)
    return pos, float(np.clip(eff, -2, 3)), fold_rets


def pbo_estimate(is_scores: np.ndarray, oos_scores: np.ndarray,
                 n_splits: int = 200, seed: int = 7) -> float:
    """CSCV-style Probability of Backtest Overfitting over a trial pool."""
    is_scores = np.asarray(is_scores, dtype=float)
    oos_scores = np.asarray(oos_scores, dtype=float)
    m = len(is_scores)
    if m < 4:
        return 0.5
    rng = np.random.default_rng(seed)
    logits = []
    for _ in range(n_splits):
        mask = rng.random(m) < 0.5
        if mask.sum() < 2 or (~mask).sum() < 2:
            continue
        best_is = np.argmax(np.where(mask, is_scores, -np.inf))
        oos_out = oos_scores[~mask]
        rank = (oos_out < oos_scores[best_is]).mean()  # relative rank OOS
        rank = min(max(rank, 1e-3), 1 - 1e-3)
        logits.append(rank <= 0.5)
    if not logits:
        return 0.5
    return float(np.mean(logits))


def stamp(result, n_trials: int, sr_trial_std: float,
          pbo: float, min_trades: int = 30) -> Stamp:
    """Combine the checks into a single PASS/FAIL Vault stamp."""
    dsr = deflated_sharpe(result.trade_returns, n_trials, sr_trial_std)
    wf_pos, wf_eff, _ = walk_forward(result.equity, folds=5)
    # annualised-ish IS vs OOS gap
    gap = max(0.0, result.is_ret - result.oos_ret) / max(abs(result.is_ret), 1.0) * 100.0
    gap = min(gap, 60.0)
    robust = int(np.clip(
        100 * (0.40 * dsr + 0.30 * wf_pos + 0.20 * (1 - pbo)
               + 0.10 * min(result.profit_factor / 2.0, 1.0)),
        1, 99))
    reasons = []
    if result.trades < min_trades:
        reasons.append("too-few-trades")
    if dsr < 0.55:
        reasons.append("low-DSR")
    if wf_pos < 0.60:
        reasons.append("inconsistent-WF")
    if pbo > 0.55:
        reasons.append("high-PBO")
    if result.oos_ret <= 0:
        reasons.append("negative-OOS")
    passed = not reasons
    return Stamp(passed=passed, dsr=dsr, pbo=pbo, wf_positive=wf_pos,
                 wf_eff=wf_eff, robust=robust, overfit_gap=gap,
                 reason="OK" if passed else ",".join(reasons))
