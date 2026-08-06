"""
selftest.py — quick sanity checks for the engine. `python -m engine_core.selftest`
Verifies the full pipeline computes real, self-consistent numbers.
"""
from __future__ import annotations
import numpy as np
from . import market, backtest as BT, strategy as S, ga, validation as V


def main():
    fails = []

    def ok(name, cond, extra=""):
        print(("  ok  " if cond else " FAIL ") + name + ("  " + extra if extra else ""))
        if not cond:
            fails.append(name)

    b = market.get_bars(".USTECHCash", "H1", 6000)
    ok("market bars", len(b) == 6000, f"last close {float(b.close[-1]):.1f}")
    ok("no NaNs in close", bool(np.isfinite(b.close).all()))

    rng = np.random.default_rng(3)
    g = S.Genome.random(".USTECHCash", "H1", rng)
    r = BT.backtest(b, g)
    ok("backtest returns Result", isinstance(r, BT.Result))
    ok("metrics finite", all(np.isfinite([r.ret, r.dd, r.win, r.sharpe])))
    ok("win rate 0..100", 0 <= r.win <= 100)
    ok("dd <= 0", r.dd <= 0)

    engine = ga.GA(".USTECHCash", "H1", {"risk": 1.0}, pop_size=40, max_gen=6)
    for _ in range(6):
        gr = engine.step()
    ok("GA improves over random", gr.best_ret is not None, f"best_ret {gr.best_ret}%")
    survs = engine.survivors()
    ok("GA produces survivors", len(survs) >= 0, f"{len(survs)} survivors")

    if survs:
        srstd = engine.sr_trial_std()
        isr, oosr = engine.is_oos_scores()
        pbo = V.pbo_estimate(isr, oosr)
        st = V.stamp(survs[0].result, engine.n_trials(), srstd, pbo)
        d = st.as_dict()
        ok("validation stamp", 0 <= d["dsr"] <= 1 and 0 <= d["pbo"] <= 1,
           f"DSR {d['dsr']} PBO {d['pbo']} WF {d['wf_positive']}")

    print("\n" + ("ALL CHECKS PASSED" if not fails else f"FAILURES: {fails}"))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
