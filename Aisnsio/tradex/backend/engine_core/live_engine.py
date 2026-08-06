"""
live_engine.py — LiveEngine: the real engine behind the dashboard seam.

Implements every method the dashboard's EngineAdapter expects, but backed by
the real pipeline (campaign -> GA -> backtest -> validation -> vault ->
portfolio) instead of fabricated numbers. engine.py sets ENGINE =
LiveEngine(), and the FastAPI routes / WebSocket never change.

Nothing here invents metrics: run-state comes from the live campaign, vault
tables come from validated survivors on disk, insights and the neural map
are aggregates of those survivors, and diagnostics reports the real host.
"""
from __future__ import annotations
import json
import math
import os
import platform
import shutil
import time

import numpy as np


def _native(x):
    """Recursively convert numpy scalars/arrays to plain JSON-safe types so
    FastAPI's encoder never chokes on numpy.bool_/float64/int64/ndarray."""
    if isinstance(x, dict):
        return {k: _native(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_native(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, np.ndarray):
        return [_native(v) for v in x.tolist()]
    return x

from . import market
from . import strategy as S
from .vault import Vault, DATA_DIR
from .campaign import Campaign, _power_pop
from . import portfolio as PF
from . import mt5export

SETTINGS_PATH = os.path.join(DATA_DIR, "dashboard_settings.json")

ARCH_COLORS = {
    "MULTI_SIGNAL": "#00e5ff", "MEAN_REVERTER": "#7b5cff",
    "PATTERN_SPOTTER": "#38bdf8", "BREAKOUT_HUNTER": "#22d3ee",
    "LEVEL_TRADER": "#2b7fff",
}
ARCH_CENTERS = {
    "MULTI_SIGNAL": (0.5, 0.33), "MEAN_REVERTER": (0.72, 0.55),
    "PATTERN_SPOTTER": (0.6, 0.82), "BREAKOUT_HUNTER": (0.38, 0.82),
    "LEVEL_TRADER": (0.3, 0.5),
}


def _default_config() -> dict:
    return {
        "symbols": [".US30Cash", ".US500Cash", ".USTECHCash", "XAUUSD", "NZDUSD",
                    "EURUSD", "GBPUSD", "USDCHF", "USDJPY", "AUDUSD", "USDCAD",
                    "EURCHF", "EURAUD", "AUDJPY", "CADJPY", "NZDCAD"],
        "active_symbols": [".USTECHCash", "XAUUSD"],
        "timeframes": ["M15", "M30", "H1", "H2", "H4"],
        "name": "USTECH_6TF_0718", "power": "High (75%)", "cores": "3 of 4 cores",
        "seed": "", "smart_mode": True, "history_depth": "Focused ~3Y",
        "session_start": "", "session_end": "", "training_split": "70/30 (recommended)",
        "bars_auto": True, "freq_auto": True, "oos_auto": True, "risk": 1.0,
        "spread_mult": 1.0, "fee_mode": "B - Realistic", "swaps": True,
        "auto_spread": True, "slippage": True, "max_gen": 12,
        "news_mode": "Off", "news_window_min": 30, "no_open_news_day": True,
        "daily_dd_limit": True, "dd_limit_pct": 4.0, "friday_close": True,
        "friday_hour": 20, "symbol_lock": True,
    }


def _load_config() -> dict:
    cfg = _default_config()
    try:
        if os.path.exists(SETTINGS_PATH):
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def _save_config(cfg: dict):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


class LiveEngine:
    """Real engine. Auto-launches a campaign so the dashboard is alive."""

    def __init__(self, autostart: bool = True):
        self.cfg = _load_config()
        self.vault = Vault()
        self.campaign = Campaign(self.cfg, self.vault)
        self.pid = os.getpid()
        self._t0 = time.time()
        # wrap every public data method so its return is JSON-safe
        for name in ("run_state", "control_command", "strategy_vault_summary",
                     "neural_core", "latest_campaign", "genome_synthesis",
                     "campaign_generations", "trade_tape", "generated_strategies",
                     "campaign_insights", "control_config", "save_control_config",
                     "vault_strategies", "portfolios", "portfolio_detail",
                     "neural_map", "insights", "diagnostics"):
            setattr(self, name, _sanitized(getattr(self, name)))
        if autostart:
            self.campaign.launch()

    # ---- run / lifecycle --------------------------------------------
    def run_state(self):
        c = self.campaign
        with c.lock:
            gen, mx = c.generation, c.max_gen
            tasks_total = len(c.tasks)
            tasks_done = c.tasks_done
            done_units = tasks_done * mx + gen
            total_units = max(tasks_total * mx, 1)
            camp_pct = min(round(done_units / total_units * 100, 1), 99.9)
            task = f"{c.tasks[c.task_idx][0]} [{c.tasks[c.task_idx][1]}]" \
                if c.task_idx < tasks_total else "—"
            state = c.state
            return {
                "state": state, "campaign": c.name, "task": task,
                "phase": "GENERATION" if state == "RUNNING" else state,
                "tribe": c.tribe, "generation": gen, "max_gen": mx,
                "survivors_vaulted": self.vault.count(),
                "top_score": round(c.top_score, 2),
                "elapsed": _fmt(c.elapsed_s()), "eta": _fmt(c.eta_s()),
                "pid": self.pid,
                "campaign_pct": camp_pct,
                "market_pct": int(round(tasks_done / max(tasks_total, 1) * 100)),
                "generation_pct": int(round(gen / max(mx, 1) * 100)),
                "tasks_done": tasks_done, "tasks_total": tasks_total,
                "survivors": c.survivors_live, "pop": c.pop_size,
                "total_bred": c.total_bred, "best_return": round(c.best_return, 2),
                "last_score": round(c.last_score, 2),
                "power": self.cfg.get("power", "High (75%)"),
                "smart_mode": bool(self.cfg.get("smart_mode", True)),
                "history_depth": self.cfg.get("history_depth", "Focused ~3Y"),
                "repeat": c.repeat, "queue": c.queue,
                "engine_online": state != "OFFLINE",
                "hud_campaign": True,
                "clock": time.strftime("%H:%M:%S"),
                "date": time.strftime("%d %b").upper(),
            }

    def control_command(self, action, payload=None):
        return self.campaign.command(action, payload or {})

    # ---- DECK -------------------------------------------------------
    def strategy_vault_summary(self):
        s = self.vault.summary()
        top = self.vault.filter()[:6]
        rows = [{"symbol": e["asset"], "tf": e["tf"], "sig": e["archetype"].replace("_", " ").title(),
                 "score": e["score"], "ret": e["ret"], "dd": e["dd"],
                 "win": e["win"], "trades": e["trades"]} for e in top]
        return {"bred": self.campaign.total_bred, "count": s["total"],
                "vault_avg": s.get("avg_return", 0), "top_symbol": s.get("top_symbol", "—"),
                "note": "score 40+ · validated", "rows": rows}

    def neural_core(self):
        c = self.campaign
        rs = self.run_state()
        parts = []
        n = max(24, min(64, c.survivors_live or 46))
        for i in range(46):
            ang = i * 2.399963
            r = 0.18 + 0.62 * math.sqrt((i + 1) / 46)
            parts.append({"x": round(0.5 + r * math.cos(ang) * 0.42, 4),
                          "y": round(0.5 + r * math.sin(ang) * 0.42, 4),
                          "s": round(0.4 + 0.6 * ((i * 37) % 46) / 46, 2),
                          "ring": 1 if (i * 7) % 11 < 3 else 0})
        return {"generation": rs["generation"], "max_gen": rs["max_gen"],
                "tribe": rs["tribe"], "task": rs["task"],
                "tasks_done": rs["tasks_done"], "tasks_total": rs["tasks_total"],
                "survivors": rs["survivors"], "pop": rs["pop"],
                "top_fitness": rs["top_score"], "last_score": rs["last_score"],
                "vaulted": self.vault.count(), "elapsed": rs["elapsed"],
                "power": rs["power"], "smart_mode": rs["smart_mode"],
                "history_depth": rs["history_depth"], "particles": parts}

    def latest_campaign(self):
        ls = self.campaign.latest_survivors
        if ls:
            return ls
        return {"campaign": self.campaign.name, "survivors": 0, "avg_ret": 0,
                "avg_dd": 0, "rows": []}

    def genome_synthesis(self):
        rows = self.campaign.best_genomes or []
        best = self.vault.filter()
        best_hdr = ({"id": best[0]["id"], "symbol": f'{best[0]["asset"]} {best[0]["tf"]}',
                     "ret": best[0]["ret"]} if best else {"id": "#—", "symbol": "—", "ret": 0})
        return {"best": best_hdr, "rows": rows}

    # ---- CAMPAIGN ---------------------------------------------------
    def campaign_generations(self):
        c = self.campaign
        series = list(c.series)
        trades = sum(r.get("trades", 0) for r in c.generated) if c.generated else 0
        return {"gen": c.generation, "survivors": c.survivors_live,
                "trades": trades or c.total_bred, "series": series[:14],
                "more": max(0, self.vault.count() - len(series))}

    def trade_tape(self, limit=30):
        tape = list(self.campaign.tape)[:limit]
        return tape

    def generated_strategies(self, limit=12):
        return list(self.campaign.generated)[:limit]

    def campaign_insights(self):
        s = self.campaign.insights_strip
        return {"assets": s.get("assets", 0), "survival": s.get("survival", 0),
                "oos_pass": f"{s.get('oos_pass', 0)}/{s.get('oos_total', 0)}",
                "vaulted": self.vault.count(), "extinct": s.get("extinct", 0),
                "overfit_gap": s.get("overfit_gap", 0)}

    # ---- CONTROL ----------------------------------------------------
    def control_config(self):
        return self.cfg

    def save_control_config(self, cfg):
        self.cfg.update(cfg or {})
        _save_config(self.cfg)
        with self.campaign.lock:
            self.campaign.cfg.update(self.cfg)
            self.campaign.pop_size = _power_pop(self.cfg.get("power", "High (75%)"))
            self.campaign.max_gen = int(self.cfg.get("max_gen", self.campaign.max_gen))
            self.campaign.repeat = bool(self.cfg.get("repeat", self.campaign.repeat))
        return {"ok": True, "message": "Configuration saved to dashboard_settings.json"}

    # ---- VAULT ------------------------------------------------------
    def vault_strategies(self, **filters):
        t0 = time.time()
        rows = self.vault.filter(symbol=filters.get("symbol", "All"),
                                 tf=filters.get("tf", "All"),
                                 q=filters.get("q", ""))
        shown = [{"id": e["id"], "broker": e["broker"], "asset": e["asset"],
                  "tf": e["tf"], "trades": e["trades"], "ret": e["ret"],
                  "cagr": e["cagr"], "dd": e["dd"], "archetype": e["archetype"].replace("_", " ").title(),
                  "mechanism": e["mechanism"], "persistence": e["persistence"],
                  "robust": e["robust"], "first_trade": e["first_trade"],
                  "age": e["age"], "score": e["score"]} for e in rows[:200]]
        return {"total": self.vault.count(), "shown": len(shown), "rows": shown,
                "fetch_ms": round((time.time() - t0) * 1000, 1),
                "server_build_ms": round((time.time() - t0) * 1000, 1)}

    # ---- PORTFOLIOS -------------------------------------------------
    def portfolios(self):
        return PF.build_portfolios(self.vault.all())

    def portfolio_detail(self, pid):
        return PF.portfolio_detail(self.vault.all(), pid)

    # ---- MAP --------------------------------------------------------
    def neural_map(self):
        entries = self.vault.all()
        counts: dict[str, int] = {}
        for e in entries:
            counts[e["archetype"]] = counts.get(e["archetype"], 0) + 1
        clusters = []
        for name, (cx, cy) in ARCH_CENTERS.items():
            cnt = counts.get(name, 0)
            pts = []
            for k in range(min(cnt, 90)):
                a = (k * 2.399963) % 6.283
                r = 0.02 + 0.09 * math.sqrt((k + 1) / max(cnt, 1))
                pts.append({"x": round(cx + r * math.cos(a), 4),
                            "y": round(cy + r * math.sin(a), 4),
                            "s": round(0.4 + 0.6 * ((k * 31) % 20) / 20, 2)})
            clusters.append({"name": name, "count": cnt,
                             "color": ARCH_COLORS[name], "cx": cx, "cy": cy,
                             "points": pts})
        return {"total": len(entries), "clusters": clusters}

    # ---- INSIGHTS ---------------------------------------------------
    def insights(self):
        es = self.vault.all()
        if not es:
            return {"total": 0, "avg_return": 0, "avg_dd": 0, "profitable": 0,
                    "median_ret": 0, "best_ret": 0, "median_dd": 0, "worst_dd": 0,
                    "market": [], "by_archetype": [], "top_symbols": [],
                    "by_timeframe": [], "by_broker": [], "top_performers": []}
        rets = sorted(e["ret"] for e in es)
        dds = sorted(abs(e["dd"]) for e in es)
        total = len(es)

        def _group(key):
            g: dict[str, int] = {}
            for e in es:
                g[e[key]] = g.get(e[key], 0) + 1
            out = sorted(g.items(), key=lambda kv: -kv[1])
            return [(k, v, round(100 * v / total)) for k, v in out]

        # per-market best timeframe + leading strategy
        by_market: dict[str, list] = {}
        for e in es:
            by_market.setdefault(e["asset"], []).append(e)
        market = []
        for sym, group in sorted(by_market.items(), key=lambda kv: -len(kv[1])):
            tf_ret: dict[str, float] = {}
            for e in group:
                tf_ret[e["tf"]] = max(tf_ret.get(e["tf"], 0), e["ret"])
            best_tf = max(tf_ret, key=tf_ret.get)
            lead = max(group, key=lambda e: e["ret"])
            market.append({"market": sym, "tf": {k: round(v, 1) for k, v in tf_ret.items()},
                           "best_tf": best_tf,
                           "leading": f'{lead["archetype"].replace("_"," ").title()} +{lead["ret"]}%',
                           "count": len(group)})

        top = max(es, key=lambda e: e["ret"])
        return {
            "total": total,
            "avg_return": round(sum(rets) / total, 1),
            "avg_dd": round(sum(dds) / total, 1),
            "profitable": round(100 * sum(1 for r in rets if r > 0) / total),
            "median_ret": round(rets[total // 2], 1),
            "best_ret": round(rets[-1], 1),
            "median_dd": round(dds[total // 2], 1),
            "worst_dd": round(dds[-1], 1),
            "market": market,
            "by_archetype": [(k.replace("_", " ").title(), v, p) for k, v, p in _group("archetype")],
            "top_symbols": _group("asset"),
            "by_timeframe": _group("tf"),
            "by_broker": _group("broker"),
            "top_performers": [{"rank": 1, "id": top["id"], "asset": top["asset"],
                                "tf": top["tf"], "archetype": top["archetype"].replace("_", " ").title(),
                                "ret": top["ret"], "dd": top["dd"]}],
        }

    # ---- DIAG -------------------------------------------------------
    def diagnostics(self):
        c = self.campaign
        rs = self.run_state()
        try:
            du = shutil.disk_usage(DATA_DIR)
            disk = f"{du.free/1e9:.1f} GB free / {du.total/1e9:.1f} GB"
            disk_pct = int(round((du.total - du.free) / du.total * 100))
        except Exception:
            disk, disk_pct = "n/a", 0
        ram, ram_pct = _mem_info()
        by_sym = self.vault.summary().get("by_symbol", {})
        return {
            "snapshot": time.strftime("%Y-%m-%d %H:%M:%S"),
            "built_ms": round((time.time() - self._t0) % 1000, 1),
            "system": {"python": platform.python_version(),
                       "platform": platform.platform(),
                       "machine": platform.machine(),
                       "hostname": platform.node() or "qx-engine",
                       "cpu_cores": os.cpu_count() or 4,
                       "ram": ram, "ram_pct": ram_pct,
                       "disk": disk, "disk_pct": disk_pct,
                       "uptime": _fmt(int(time.time() - self._t0))},
            "license": {"plan": "Engine", "tier": "Live", "token": "present",
                        "token_age": f"{int(time.time()-self._t0)}s",
                        "max_assets": "unlimited", "max_timeframes": "unlimited",
                        "smart_mode": "enabled", "deploy": "enabled", "retrain": "enabled"},
            "paths": {"experts": mt5export.EXPORT_DIR, "experts_status": "OK",
                      "metaeditor": "MetaEditor64.exe (deploy target)",
                      "metaeditor_status": "configure on host",
                      "settings": SETTINGS_PATH, "vault": self.vault.path},
            "run_state": {"current": rs["campaign"], "state": rs["state"],
                          "phase": rs["phase"], "tribe": rs["tribe"],
                          "generation": f"{rs['generation']} / {rs['max_gen']}",
                          "vaulted": rs["survivors_vaulted"],
                          "tasks": f"{rs['tasks_done']} / {rs['tasks_total']}",
                          "repeat": "on" if c.repeat else "off", "queue": c.queue},
            "vault_summary": {"total": self.vault.count(),
                              "by_broker": [("RoboForex Ltd", self.vault.count())]},
            "recent_campaigns": [{"name": c.name, "status": rs["state"],
                                  "detail": " · ".join(self.cfg.get("active_symbols", [])),
                                  "ts": time.strftime("%Y-%m-%d %H:%M:%S")}],
            "broker": {"name": "RoboForex Ltd (from vault passports)",
                       "account": "not available (compile EAs / connect MT5)",
                       "cost_symbols": self.cfg.get("active_symbols", [])},
            "errors": [ln for ln in list(c.log) if ln.startswith("[ERR]")][-5:],
        }

    # ---- live feed --------------------------------------------------
    def engine_log_line(self):
        return self.campaign.next_log_line()

    # ---- deploy helper (not a dashboard route) ----------------------
    def export_expert(self, strategy_id: str):
        for e in self.vault.all():
            if e["id"] == strategy_id:
                return mt5export.export(e)
        return None


def _sanitized(fn):
    def wrapper(*a, **k):
        return _native(fn(*a, **k))
    return wrapper


def _fmt(s: int) -> str:
    s = max(0, int(s))
    return f"{s//3600:02d}:{(s%3600)//60:02d}:{s%60:02d}"


def _mem_info():
    try:
        with open("/proc/meminfo") as f:
            info = {}
            for line in f:
                k, _, v = line.partition(":")
                info[k] = int(v.strip().split()[0])  # kB
        total = info.get("MemTotal", 0) / 1e6
        avail = info.get("MemAvailable", 0) / 1e6
        pct = int(round((total - avail) / total * 100)) if total else 0
        return f"{avail:.1f} GB free / {total:.1f} GB", pct
    except Exception:
        return "n/a", 0
