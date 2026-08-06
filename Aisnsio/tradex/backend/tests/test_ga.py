"""
test_ga.py — the genetic algorithm actually evolves, and does so deterministically.

Determinism: two GA runs with identical (symbol, tf, seed) inside one process
produce an identical stream of generation summaries and the same global best.

Improvement: the global best return is non-decreasing across generations (the
engine only replaces `best` on a higher return), and within a fixed tribe the
population's best fitness is non-decreasing (elitism guarantees it).

Params are tiny (pop 20-24, a handful of gens) so the whole module is fast.
EURUSD/H1 uses the bundled real CSV, so no network and no synthetic RNG drift.
"""
from __future__ import annotations
import numpy as np
import pytest

from engine_core.ga import GA, TRIBES


CFG = {"risk": 1.0}


def _run_sequence(pop_size=20, max_gen=5):
    ga = GA("EURUSD", "H1", CFG, pop_size=pop_size, max_gen=max_gen)
    seq = []
    for _ in range(max_gen):
        gr = ga.step()
        seq.append((gr.gen, gr.best_score, gr.best_ret, gr.mean_score,
                    gr.top_genome["sig"], gr.tribe))
    return seq, ga.best.result.ret


def test_ga_is_deterministic_same_seed():
    seq_a, best_a = _run_sequence()
    seq_b, best_b = _run_sequence()
    assert seq_a == seq_b
    assert best_a == best_b


def test_ga_best_return_non_decreasing():
    ga = GA("EURUSD", "H1", CFG, pop_size=24, max_gen=6)
    initial_best_ret = ga.best.result.ret
    rets = [initial_best_ret]
    for _ in range(5):
        ga.step()
        rets.append(ga.best.result.ret)
    # global best return never regresses, and ends >= where it started
    assert all(rets[i + 1] >= rets[i] - 1e-9 for i in range(len(rets) - 1))
    assert ga.best.result.ret >= initial_best_ret


def test_ga_best_fitness_improves_within_tribe():
    # gens 1 and 2 both run under TRIBE A (tribe = TRIBES[(gen//3) % 2]),
    # so best population fitness must be non-decreasing across them (elitism).
    ga = GA("EURUSD", "H1", CFG, pop_size=24, max_gen=6)
    f0 = max(ind.fit for ind in ga.pop)      # post-init, tribe A
    ga.step()                                 # gen 1, tribe A
    f1 = max(ind.fit for ind in ga.pop)
    ga.step()                                 # gen 2, tribe A
    f2 = max(ind.fit for ind in ga.pop)
    assert ga.tribe == TRIBES[0]
    assert f1 >= f0 - 1e-6
    assert f2 >= f0 - 1e-6


def test_ga_produces_population_and_survivors_list():
    ga = GA("EURUSD", "H1", CFG, pop_size=24, max_gen=4)
    for _ in range(4):
        ga.step()
    assert len(ga.pop) == 24
    survs = ga.survivors()
    assert isinstance(survs, list)          # may be empty, but must be a list
    for ind in survs:                       # survivors meet the hard gates
        assert ind.result.trades >= 30
        assert ind.result.ret > 4.0
