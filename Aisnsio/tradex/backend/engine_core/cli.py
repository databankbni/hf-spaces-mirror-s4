"""
cli.py — run the engine headless (no dashboard).

Examples
--------
  python -m engine_core.cli run --seconds 45      # breed for 45s, print vault
  python -m engine_core.cli vault                 # dump the current vault
  python -m engine_core.cli export --top 5        # compile top-5 EAs to .mq5
  python -m engine_core.cli clear                 # wipe the vault

Run this from the backend/ directory.
"""
from __future__ import annotations
import argparse
import time

from .live_engine import LiveEngine
from . import mt5export


def _table(engine, n=15):
    rows = engine.vault.filter()[:n]
    if not rows:
        print("  (vault empty)")
        return
    print(f"  {'ID':9} {'ASSET':13} {'TF':4} {'RET%':>7} {'DD%':>6} "
          f"{'SHARPE':>6} {'ROBUST':>6} {'DSR':>5}  ARCHETYPE")
    for e in rows:
        print(f"  {e['id']:9} {e['asset']:13} {e['tf']:4} {e['ret']:>7.1f} "
              f"{e['dd']:>6.1f} {e['sharpe']:>6.2f} {e['robust']:>6} "
              f"{e['dsr']:>5.2f}  {e['archetype']}")


def cmd_run(args):
    eng = LiveEngine(autostart=True)
    c = eng.campaign
    c.pace = args.pace
    print(f"launched campaign '{c.name}'  ({len(c.tasks)} tasks, "
          f"pop {c.pop_size} x {c.max_gen} gen)")
    t0 = time.time()
    while time.time() - t0 < args.seconds and c.state != "DONE":
        time.sleep(2)
        rs = eng.run_state()
        print(f"  t+{int(time.time()-t0):>3}s  {rs['state']:8} "
              f"task {rs['tasks_done']}/{rs['tasks_total']}  "
              f"gen {rs['generation']:>2}/{rs['max_gen']}  "
              f"bred {rs['total_bred']:>5}  vaulted {rs['survivors_vaulted']:>3}  "
              f"best {rs['best_return']:>6.1f}%")
    c._stop.set()
    eng.vault.save()
    print(f"\nVault now holds {eng.vault.count()} validated strategies:")
    _table(eng)


def cmd_vault(args):
    eng = LiveEngine(autostart=False)
    print(f"Vault: {eng.vault.count()} strategies")
    _table(eng, args.top)


def cmd_export(args):
    eng = LiveEngine(autostart=False)
    rows = eng.vault.filter()[:args.top]
    if not rows:
        print("vault empty — run a campaign first")
        return
    for e in rows:
        path = mt5export.export(e)
        print(f"  {e['id']}  ->  {path}")
    print(f"\n{len(rows)} Expert Advisors written to {mt5export.EXPORT_DIR}")
    print("Compile in MetaEditor, prove parity in the Strategy Tester, then go live.")


def cmd_clear(args):
    eng = LiveEngine(autostart=False)
    eng.vault.clear()
    print("vault cleared")


def main():
    ap = argparse.ArgumentParser(prog="engine_core.cli",
                                 description="QX/Algory strategy-factory engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a campaign headless")
    r.add_argument("--seconds", type=int, default=45)
    r.add_argument("--pace", type=float, default=0.2)
    r.set_defaults(func=cmd_run)
    v = sub.add_parser("vault", help="dump the vault")
    v.add_argument("--top", type=int, default=20)
    v.set_defaults(func=cmd_vault)
    e = sub.add_parser("export", help="compile top strategies to MQL5")
    e.add_argument("--top", type=int, default=5)
    e.set_defaults(func=cmd_export)
    c = sub.add_parser("clear", help="wipe the vault")
    c.set_defaults(func=cmd_clear)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
