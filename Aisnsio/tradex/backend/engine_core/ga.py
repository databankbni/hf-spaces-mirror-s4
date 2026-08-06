"""
ga.py — the FORGE stage: a genetic algorithm that breeds strategies.

For one task (a symbol + timeframe) it evolves a population of genomes over
several generations. Two "tribes" apply different selection pressure:

  TRIBE A (CONSISTENCY) — rewards Sharpe, out-of-sample carry and low
                          drawdown; punishes curve-fit spikes.
  TRIBE B (RETURN)      — rewards raw return and profit factor.

Each generation: score everyone with a real backtest, keep the elites,
breed the rest by tournament selection + crossover + mutation, and inject a
few fresh immigrants for diversity. Runs one `step()` at a time so the
campaign orchestrator can pause/stop between generations.
"""
from __future__ import annotations
import hashlib
from dataclasses import dataclass
import numpy as np
from . import strategy as S
from . import backtest as BT
from .market import get_bars

TRIBES = ["TRIBE A (CONSISTENCY)", "TRIBE B (RETURN)"]


def _clip(x, lo, hi):
    return max(lo, min(hi, x))


def fitness(r: BT.Result, tribe: str) -> float:
    if r.trades < 15:
        return -200.0 + r.trades      # keep a gradient toward "more trades"
    dd_pen = abs(r.dd)
    if tribe.startswith("TRIBE A"):
        return (8.0 * _clip(r.sharpe, -2, 6)
                + 0.06 * _clip(r.ret, -100, 300)
                - 0.9 * dd_pen
                + 0.10 * _clip(r.oos_ret, -50, 150)
                + 4.0 * _clip(r.profit_factor, 0, 3))
    return (0.12 * _clip(r.ret, -100, 400)
            + 3.0 * _clip(r.profit_factor, 0, 4)
            - 0.4 * dd_pen
            + 4.0 * _clip(r.sharpe, -2, 6))


def display_score(r: BT.Result, robust: int = 60) -> int:
    s = (18.0
         + 0.10 * min(max(r.ret, 0), 300)
         + 6.0 * _clip(r.sharpe, 0, 4)
         - 1.0 * abs(r.dd)
         + 0.20 * robust
         + 4.0 * _clip(r.profit_factor - 1, 0, 3))
    return int(_clip(round(s), 5, 96))


@dataclass
class Individual:
    genome: S.Genome
    result: BT.Result
    fit: float
    score: int


@dataclass
class GenResult:
    gen: int
    tribe: str
    best_score: float
    best_ret: float
    mean_score: float
    survivors: int
    top_genome: dict
    top_equity: list          # downsampled equity pts for the chart
    heat: int
    log: list


class GA:
    def __init__(self, symbol: str, tf: str, cfg: dict, seed: int = 20260718,
                 pop_size: int = 60, max_gen: int = 12):
        self.symbol = symbol
        self.tf = tf
        self.cfg = cfg
        self.seed = seed
        self.pop_size = pop_size
        self.max_gen = max_gen
        self.gen = 0
        # Stable (non-salted) seed so a given (symbol, tf, seed) reproduces a run
        # across process restarts — Python's built-in hash() is per-process salted.
        self.rng = np.random.default_rng(
            int.from_bytes(hashlib.blake2b(f"{symbol}|{tf}|{seed}".encode(), digest_size=4).digest(), "big")
        )
        self.bars = get_bars(symbol, tf, cfg.get("_bars", 6000), seed)
        self.pop: list[Individual] = []
        self.best: Individual | None = None
        self.tribe = TRIBES[0]
        self._bt_kwargs = dict(
            risk_pct=float(cfg.get("risk", 1.0)),
            spread_mult=float(cfg.get("spread_mult", 1.0)),
            slippage=bool(cfg.get("slippage", True)),
            friday_close=bool(cfg.get("friday_close", True)),
        )
        self._init_pop()

    def _eval(self, g: S.Genome) -> Individual:
        r = BT.backtest(self.bars, g, **self._bt_kwargs)
        f = fitness(r, self.tribe)
        return Individual(g, r, f, display_score(r))

    def _init_pop(self):
        self.pop = [self._eval(S.Genome.random(self.symbol, self.tf, self.rng))
                    for _ in range(self.pop_size)]
        self.pop.sort(key=lambda ind: -ind.fit)
        self.best = self.pop[0]

    def _tournament(self, k: int = 3) -> Individual:
        idx = self.rng.integers(0, len(self.pop), size=k)
        return max((self.pop[i] for i in idx), key=lambda ind: ind.fit)

    def step(self) -> GenResult:
        """Advance one generation and return a streamable summary."""
        self.gen += 1
        # alternate tribe pressure as generations advance
        self.tribe = TRIBES[(self.gen // 3) % 2]

        elite_n = max(2, self.pop_size // 6)
        self.pop.sort(key=lambda ind: -ind.fit)
        elites = self.pop[:elite_n]
        children: list[Individual] = list(elites)

        immigrants = max(1, self.pop_size // 12)
        while len(children) < self.pop_size - immigrants:
            p1 = self._tournament()
            p2 = self._tournament()
            child_g = S.Genome.crossover(p1.genome, p2.genome, self.rng)
            child_g = child_g.mutate(self.rng)
            children.append(self._eval(child_g))
        for _ in range(immigrants):
            children.append(self._eval(S.Genome.random(self.symbol, self.tf, self.rng)))

        # re-score elites under the (possibly new) tribe objective
        for e in elites:
            e.fit = fitness(e.result, self.tribe)

        self.pop = children
        self.pop.sort(key=lambda ind: -ind.fit)
        top = self.pop[0]
        if self.best is None or top.result.ret > self.best.result.ret:
            self.best = top

        survivors = [ind for ind in self.pop if self._is_survivor(ind)]
        scores = np.array([ind.score for ind in self.pop], dtype=float)
        heat = int(self.rng.integers(0, 4))
        log = self._gen_log(top, len(survivors))
        return GenResult(
            gen=self.gen, tribe=self.tribe,
            best_score=float(top.score), best_ret=round(top.result.ret, 2),
            mean_score=round(float(scores.mean()), 1),
            survivors=len(survivors),
            top_genome=self._genome_row(top),
            top_equity=self._downsample(top.result.equity, 40),
            heat=heat, log=log)

    def _is_survivor(self, ind: Individual) -> bool:
        r = ind.result
        return (r.trades >= 30 and r.ret > 4.0 and r.sharpe > 0.4
                and r.oos_ret > -2.0 and abs(r.dd) < 18.0)

    def survivors(self) -> list[Individual]:
        seen = set()
        out = []
        for ind in sorted(self.pop, key=lambda i: -i.result.ret):
            if not self._is_survivor(ind):
                continue
            key = ind.genome.signature() + ind.genome.direction
            if key in seen:
                continue
            seen.add(key)
            out.append(ind)
        return out

    def sr_trial_std(self) -> float:
        """Std of the *per-trade* Sharpe across the population — the scale the
        Deflated Sharpe Ratio deflates against (must match validation)."""
        srs = []
        for ind in self.pop:
            tr = ind.result.trade_returns
            if len(tr) >= 30 and tr.std() > 1e-9 and ind.result.ret > 0:
                srs.append(tr.mean() / tr.std())
        srs = np.array(srs, dtype=float)
        return float(srs.std()) if len(srs) > 2 else 0.1

    def n_trials(self) -> int:
        """Effective number of independent configurations tried (two tribes
        across the generations run) — the multiple-testing count for DSR."""
        return max(4, self.gen * len(TRIBES))

    def is_oos_scores(self):
        isr = [ind.result.is_ret for ind in self.pop]
        oosr = [ind.result.oos_ret for ind in self.pop]
        return np.array(isr), np.array(oosr)

    # ---- helpers ----
    @staticmethod
    def _downsample(arr, n):
        arr = np.asarray(arr, dtype=float)
        if len(arr) <= n:
            return [round(float(x), 2) for x in arr]
        idx = np.linspace(0, len(arr) - 1, n).astype(int)
        base = arr[idx[0]]
        return [round(float(arr[i] - base), 2) for i in idx]

    def _genome_row(self, ind: Individual) -> dict:
        g, r = ind.genome, ind.result
        return {"symbol": f"{self.symbol} {self.tf}", "score": ind.score,
                "ret": round(r.ret, 1), "dd": round(r.dd, 1),
                "win": round(r.win, 1), "sharpe": round(r.sharpe, 2),
                "trades": r.trades, "sig": g.signature(),
                "archetype": g.archetype(), "type": g.archetype(),
                "direction": g.direction, "exec": g.exec}

    def _gen_log(self, top: Individual, n_surv: int) -> list:
        g, r = top.genome, top.result
        return [
            f"Tribe {self.tribe.split()[1]} Gen {self.gen}: Score {top.score}",
            f"Heat {self.rng.integers(0,4)} | Survivors {n_surv}/{self.pop_size}",
            f"GEN_STATS Ret {r.ret:.1f}% | DD {abs(r.dd):.1f}% | "
            f"WR {r.win:.1f}% | IS Tr {r.trades}",
            f"Bias:{g.bias} | Filt:{g.filter}",
            f"Sig:{g.signals[0].replace('sig_','').upper() if g.signals else 'NONE'} "
            f"| Exec:{g.exec}",
            f"RR:1:{g.rr} | Mgmt:{g.mgmt}",
        ]
