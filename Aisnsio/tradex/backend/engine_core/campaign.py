"""
campaign.py — the orchestrator that runs the whole pipeline live.

A Campaign runs in a background thread. It walks a task list (every
active-symbol x timeframe), and for each task it runs the genetic algorithm
(FORGE) generation by generation, validates the survivors (WF/DSR/PBO) and
writes the passers to the Vault. It keeps a thread-safe snapshot of state
(what the header, footer, DIAG and neural core read) and a live log ring
buffer (what the WebSocket feed streams).

State machine:  OFFLINE -> RUNNING <-> PAUSED -> STOPPED / DONE
Commands:       LAUNCH START STOP PAUSE SKIP REPEAT QUEUE
"""
from __future__ import annotations
import threading
import time
import collections
import numpy as np

from .ga import GA
from . import validation as V
from .vault import Vault
from .market import bars_for_history_depth

PALETTE = ["#00e5ff", "#2b7fff", "#7b5cff", "#00ffc6", "#38bdf8",
           "#5eead4", "#818cf8", "#22d3ee", "#60a5fa", "#a78bfa",
           "#34d399", "#93c5fd", "#c084fc", "#2dd4bf"]

POWER_POP = {"Low": 28, "Medium": 44, "High": 60, "Max": 84}


def _power_pop(power: str) -> int:
    for k, v in POWER_POP.items():
        if k.lower() in (power or "").lower():
            return v
    return 60


class Campaign:
    def __init__(self, cfg: dict, vault: Vault, seed: int = 20260718):
        self.cfg = dict(cfg)
        self.vault = vault
        self.seed = seed
        self.lock = threading.RLock()

        self.state = "OFFLINE"
        self.name = cfg.get("name", "USTECH_6TF")
        self.repeat = bool(cfg.get("repeat", True))
        self.queue = 0

        self.pop_size = _power_pop(cfg.get("power", "High (75%)"))
        self.max_gen = int(cfg.get("max_gen", 12))
        self._bars = bars_for_history_depth(cfg.get("history_depth", "Focused ~3Y"))

        self.tasks: list[tuple] = self._make_tasks()
        self.task_idx = 0
        self.tasks_done = 0

        self.generation = 0
        self.tribe = "TRIBE A (CONSISTENCY)"
        self.ga: GA | None = None

        # live counters
        self.total_bred = 0
        self.vaulted = 0
        self.top_score = 0.0
        self.last_score = 0.0
        self.best_return = 0.0
        self.survivors_live = 0

        # streamed artefacts
        self.log = collections.deque(maxlen=500)
        self._feed = collections.deque(maxlen=500)
        self.series: list[dict] = []       # campaign chart survivor curves
        self.generated: list[dict] = []    # right-rail generated strategies
        self.tape: list[dict] = []         # live trade tape
        self.best_genomes: list[dict] = []  # DNA panel
        self.latest_survivors: list[dict] = []
        self.insights_strip = {"assets": 0, "survival": 0, "oos_total": 0,
                               "oos_pass": 0, "vaulted": 0, "extinct": 0,
                               "overfit_gap": 0}

        self.t0 = time.time()
        self.task_t0 = time.time()
        self._gen_time = 0.6
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._skip = threading.Event()
        self.pace = 0.55  # seconds between generations (watchable feed)

    # ------------------------------------------------------------------
    def _make_tasks(self) -> list[tuple]:
        syms = self.cfg.get("active_symbols") or self.cfg.get("symbols", [])[:2]
        tfs = self.cfg.get("timeframes", ["H1", "H2", "H4"])
        # bias toward the higher timeframes first (like the real product)
        tasks = [(s, tf) for s in syms for tf in tfs]
        return tasks or [(".USTECHCash", "H1")]

    def _log(self, line: str):
        self.log.append(line)
        self._feed.append(line)

    # ---- commands ----
    def command(self, action: str, payload: dict | None = None) -> dict:
        a = (action or "").upper()
        with self.lock:
            if a in ("LAUNCH", "START"):
                self.launch()
                msg = "campaign launched"
            elif a == "STOP":
                self._stop.set()
                self.state = "STOPPED"
                msg = "stopping after current generation"
            elif a == "PAUSE":
                if self.state == "RUNNING":
                    self.state = "PAUSED"
                elif self.state == "PAUSED":
                    self.state = "RUNNING"
                msg = f"state={self.state}"
            elif a == "SKIP":
                self._skip.set()
                msg = "skipping current task"
            elif a == "REPEAT":
                self.repeat = not self.repeat
                msg = f"repeat={'on' if self.repeat else 'off'}"
            elif a == "QUEUE":
                self.queue += 1
                msg = f"queued ({self.queue})"
            else:
                msg = "unknown command"
            self._log(f"[CMD] {a} acknowledged - state={self.state}")
            return {"ok": True, "state": self.state, "message": msg}

    def launch(self):
        if self._thread and self._thread.is_alive():
            self.state = "RUNNING"
            return
        self._stop.clear()
        self._skip.clear()
        self.state = "RUNNING"
        self.t0 = time.time()
        self._log(f"[SYS] campaign {self.name} launched - {len(self.tasks)} tasks")
        # warm-seed synchronously so the dashboard has real data immediately
        if self.vault.count() < 6:
            self._run_task(self.tasks[0], paced=False)
            self.task_idx = 1
            self.tasks_done = 1
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    # ---- main loop ----
    def _loop(self):
        try:
            while not self._stop.is_set():
                if self.task_idx >= len(self.tasks):
                    if self.repeat:
                        self.task_idx = 0
                        self.tasks_done = 0
                        self.name = self._bump_name()
                        self._log(f"[SYS] repeat -> new campaign {self.name}")
                    else:
                        with self.lock:
                            self.state = "DONE"
                        self._log("[SYS] campaign complete")
                        return
                task = self.tasks[self.task_idx]
                self._run_task(task, paced=True)
                if self._stop.is_set():
                    return
                self.task_idx += 1
                self.tasks_done = min(self.task_idx, len(self.tasks))
        except Exception as e:  # keep the server alive no matter what
            self._log(f"[ERR] loop: {e}")
            with self.lock:
                self.state = "STOPPED"

    def _run_task(self, task, paced=True):
        symbol, tf = task
        cfg = dict(self.cfg)
        cfg["_bars"] = self._bars
        ga = GA(symbol, tf, cfg, seed=self.seed,
                pop_size=self.pop_size, max_gen=self.max_gen)
        with self.lock:
            self.ga = ga
            self.task_t0 = time.time()
            self.generation = 0
        self._skip.clear()
        self._log(f"[TASK] {symbol} [{tf}] - pop {self.pop_size} x {self.max_gen} gen")

        for _ in range(self.max_gen):
            # pause gate
            while self.state == "PAUSED" and not self._stop.is_set():
                time.sleep(0.2)
            if self._stop.is_set() or self._skip.is_set():
                break
            t0 = time.time()
            gr = ga.step()
            self._absorb_generation(ga, gr)
            self._gen_time = 0.7 * self._gen_time + 0.3 * (time.time() - t0)
            if paced:
                time.sleep(self.pace)

        self._validate_and_vault(ga, symbol, tf)

    def _absorb_generation(self, ga: GA, gr):
        with self.lock:
            self.generation = gr.gen
            self.tribe = gr.tribe
            self.total_bred += self.pop_size
            self.top_score = max(self.top_score, gr.best_score)
            self.last_score = gr.best_score
            self.best_return = max(self.best_return, gr.best_ret)
            self.survivors_live = gr.survivors
            for ln in gr.log:
                self._log(ln)
            self._refresh_artifacts(ga)

    def _refresh_artifacts(self, ga: GA):
        survs = ga.survivors()
        top = survs[:14] if survs else [ind for ind in ga.pop[:14]]
        series = []
        for i, ind in enumerate(top):
            series.append({
                "id": "#" + f"{abs(hash(ind.genome.signature()+str(i)))&0xFFFFFF:06X}",
                "symbol": f"{ga.symbol} {ga.tf}",
                "color": PALETTE[i % len(PALETTE)],
                "ret": round(ind.result.ret, 1),
                "pts": GA._downsample(ind.result.equity, 40)})
        series.sort(key=lambda s: -s["ret"])
        self.series = series
        # generated strategies (right rail)
        gen = [{"id": "#_GEN_PRE", "symbol": ga.symbol, "tf": ga.tf,
                "score": 10, "ret": 0.0, "dd": 0.0, "type": ""}]
        for ind in ga.pop[:12]:
            r = ind.result
            gen.append({"id": "#" + f"{abs(hash(ind.genome.signature()))&0xFFFFFF:06X}",
                        "symbol": ga.symbol, "tf": ga.tf, "score": ind.score,
                        "ret": round(r.ret, 1), "dd": round(abs(r.dd), 1),
                        "type": ind.genome.archetype()})
        self.generated = gen
        # DNA / genome synthesis panel
        self.best_genomes = [{
            "id": "#" + f"{abs(hash(ind.genome.signature()+ind.genome.direction))&0xFFFFFF:06X}",
            "symbol": f"{ga.symbol} {ga.tf}", "score": ind.score,
            "ret": round(ind.result.ret, 1), "sig": ind.genome.signature(),
            "tag": (f"BIAS {ind.genome.bias}" if ind.genome.bias != "None"
                    else (f"EXEC {ind.genome.exec}" if ind.genome.exec != "MARKET2" else None))}
            for ind in top[:4]]
        # latest campaign survivors block
        rows = []
        for ind in top[:6]:
            r = ind.result
            rows.append({"symbol": ga.symbol, "tf": ga.tf,
                         "type": ind.genome.archetype(), "ret": round(r.ret, 2),
                         "dd": round(r.dd, 2), "win": round(r.win, 1),
                         "sharpe": round(r.sharpe, 2), "trades": r.trades})
        avg_ret = round(np.mean([x["ret"] for x in rows]), 2) if rows else 0
        avg_dd = round(np.mean([x["dd"] for x in rows]), 2) if rows else 0
        self.latest_survivors = {"campaign": self.name, "survivors": len(survs),
                                 "avg_ret": avg_ret, "avg_dd": avg_dd, "rows": rows}
        # live trade tape from the current best strategy's real trades
        if top:
            tr = np.asarray(top[0].result.trade_returns, float)
            risk = float(self.cfg.get("risk", 1.0))
            tape = []
            for R in tr[-30:][::-1]:
                pct = round(float(R) * risk, 2)
                up = R > 0
                tag = "TP" if R > 0.2 else ("SL" if R < -0.5 else "FRIDAY")
                tape.append({"id": "#" + f"{abs(hash((ga.symbol, float(R))))&0xFFFFFF:06X}",
                             "symbol": ga.symbol, "tf": ga.tf,
                             "pct": pct, "up": up, "tag": tag})
            self.tape = tape

    def _validate_and_vault(self, ga: GA, symbol: str, tf: str):
        survs = ga.survivors()
        if not survs:
            self.insights_strip["extinct"] += 1
            return
        srstd = ga.sr_trial_std()
        isr, oosr = ga.is_oos_scores()
        pbo = V.pbo_estimate(isr, oosr)
        nt = ga.n_trials()
        oos_total = len(survs)
        oos_pass = 0
        gaps = []
        for ind in survs:
            st = V.stamp(ind.result, nt, srstd, pbo)
            gaps.append(st.overfit_gap)
            if st.passed:
                oos_pass += 1
                entry = self.vault.add(ind.genome, ind.result, st, self.name)
                if entry is not None:
                    with self.lock:
                        self.vaulted += 1
                    self._log(f"[VAULT] {symbol} {tf} {ind.genome.archetype()} "
                              f"ret {ind.result.ret:.1f}% robust {st.robust} -> PASS")
        self.vault.save()
        with self.lock:
            self.insights_strip = {
                "assets": len({t[0] for t in self.tasks[:self.task_idx + 1]}),
                "survival": max(self.insights_strip["survival"], oos_pass),
                "oos_total": self.insights_strip["oos_total"] + oos_total,
                "oos_pass": self.insights_strip["oos_pass"] + oos_pass,
                "vaulted": self.vault.count(),
                "extinct": self.insights_strip["extinct"],
                "overfit_gap": round(float(np.mean(gaps)), 1) if gaps else 0}
        self._log(f"[VALIDATE] {symbol} {tf}: {oos_pass}/{oos_total} passed "
                  f"WF/DSR/PBO (PBO={pbo:.2f})")

    def _bump_name(self) -> str:
        base = self.name.split("_r")[0]
        n = 1
        if "_r" in self.name:
            try:
                n = int(self.name.split("_r")[1]) + 1
            except Exception:
                n = 1
        return f"{base}_r{n}"

    # ---- accessors ----
    def elapsed_s(self) -> int:
        return int(time.time() - self.t0)

    def eta_s(self) -> int:
        remaining_gen = (self.max_gen - self.generation) \
            + (len(self.tasks) - self.task_idx - 1) * self.max_gen
        return max(0, int(remaining_gen * self._gen_time + 2))

    def next_log_line(self) -> str:
        with self.lock:
            if self._feed:
                return self._feed.popleft()
        g = self.generation
        return (f"[HB] {self.name} · {self.tribe.split()[1] if self.tribe else '—'} "
                f"gen {g}/{self.max_gen} · vaulted {self.vault.count()} · {self.state}")
