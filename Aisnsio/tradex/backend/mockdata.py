"""
mockdata.py  —  fabricated-but-consistent data for the dashboard.

Everything here is stand-in data so the UI is fully alive before a real
engine exists. The SHAPES returned here are the contract; a real engine
must return the same keys. See engine.py.
"""
from __future__ import annotations
import random, time, math

random.seed(4718)  # stable-ish base; live state advances over time

SYMBOLS = [".USTECHCash", "XAUUSD", "NZDUSD", "EURUSD", "GBPUSD",
           "USDCHF", ".US30Cash", ".US500Cash", "USDJPY", ".DE40Cash"]
TFS = ["M5", "M15", "M30", "H1", "H2", "H4"]
ARCHETYPES = ["Multi Signal", "Reversion", "Pattern Spotter",
              "Breakout Hunter", "Level Trader"]
MECHANISMS = ["TP Hitter", "Mixed", "Friday Drifter", "EOD Closer", "Level Trader"]
SESSIONS = ["Always On", "London-NY Session", "Asian", "Late NY",
            "NY Session", "London-NY Wide", "NY"]
EXECS = ["LIMIT", "LIMIT2", "MARKET2", "STOP"]
SIGNALS = ["sig_engulfing", "sig_macd", "sig_mom_break", "sig_pin_bar",
           "sig_stoch", "sig_fib", "sig_rsi", "sig_three_soldiers", "sig_cci"]


def _hexid(n=6):
    return "#" + "".join(random.choice("0123456789ABCDEF") for _ in range(n))


# ----------------------------------------------------------------------
#  Live run state — advances a little each time it's read so the UI moves
# ----------------------------------------------------------------------
class State:
    def __init__(self):
        self.t0 = time.time()
        self.state = "RUNNING"
        self.campaign = "USTECH_6TF_0718"
        self.task = ".USTECHCash [H1]"
        self.phase = "TRIBE A (CONSISTENCY)"
        self.tribe = "TRIBE A (CONSISTENCY)"
        self.generation = 5
        self.max_gen = 20
        self.vaulted = 18
        self.top_score = 29.59
        self.last_score = 2.58
        self.tasks_done = 2
        self.tasks_total = 6
        self.survivors = 77
        self.pop = 200
        self.total_bred = 197
        self.best_return = 28.72
        self.repeat = True
        self.queue = 0
        self.power = "High (75%)"
        self.smart_mode = True
        self.history_depth = "Focused ~3Y"
        self.config = _default_config()
        self._log = list(_seed_log())
        self._genlines = _gen_survivor_lines()

    def _elapsed_s(self):
        return int(time.time() - self.t0) + 4021  # start at ~01:07

    def _fmt(self, s):
        h = s // 3600; m = (s % 3600) // 60; sec = s % 60
        return f"{h:02d}:{m:02d}:{sec:02d}"

    def run_state(self):
        el = self._elapsed_s()
        prog = min(0.34 + (el % 600) / 6000, 0.995)
        return {
            "state": self.state, "campaign": self.campaign, "task": self.task,
            "phase": self.phase, "tribe": self.tribe,
            "generation": self.generation, "max_gen": self.max_gen,
            "survivors_vaulted": self.vaulted, "top_score": self.top_score,
            "elapsed": self._fmt(el), "eta": self._fmt(7692 - (el % 7692)),
            "pid": 5216,
            "campaign_pct": round(prog * 100, 1),
            "market_pct": 6, "generation_pct": 25,
            "tasks_done": self.tasks_done, "tasks_total": self.tasks_total,
            "survivors": self.survivors, "pop": self.pop,
            "total_bred": self.total_bred, "best_return": self.best_return,
            "last_score": self.last_score, "power": self.power,
            "smart_mode": self.smart_mode, "history_depth": self.history_depth,
            "repeat": self.repeat, "queue": self.queue,
            "engine_online": self.state != "OFFLINE",
            "hud_campaign": True,
            "clock": time.strftime("%H:%M:%S"), "date": time.strftime("%d %b").upper(),
        }

    def command(self, action, payload):
        a = action.upper()
        if a == "STOP":   self.state = "STOPPED"
        elif a == "PAUSE": self.state = "PAUSED" if self.state == "RUNNING" else "RUNNING"
        elif a in ("LAUNCH", "START"): self.state = "RUNNING"
        elif a == "SKIP": self.tasks_done = min(self.tasks_done + 1, self.tasks_total)
        elif a == "REPEAT": self.repeat = not self.repeat
        elif a == "QUEUE": self.queue += 1
        self._log.append(f"[CMD] {a} acknowledged - state={self.state}")
        return {"ok": True, "state": self.state, "message": f"{a} accepted"}

    def save_config(self, cfg):
        self.config.update(cfg or {})
        return {"ok": True, "message": "Configuration saved to dashboard_settings.json"}


def _default_config():
    return {
        "symbols": [".US30Cash", ".US500Cash", ".USTECHCash", "NZDUSD", "EURCHF",
                    "EURAUD", "EURCAD", "EURNZD", "GBPCHF", "GBPCAD", "GBPNZD",
                    "AUDJPY", "AUDNZD", "AUDCAD", "AUDCHF", "CADJPY", "CADCHF",
                    "CHFJPY", "NZDJPY", "NZDCAD"],
        "active_symbols": [".US30Cash", ".USTECHCash"],
        "timeframes": ["M5", "M15", "M30", "H1", "H2", "H4"],
        "name": "23A_6TF_0718_1354", "power": "High (75%)", "cores": "3 of 4 cores",
        "seed": "", "smart_mode": True, "history_depth": "Focused ~3Y",
        "session_start": "", "session_end": "", "training_split": "70/30 (recommended)",
        "bars_auto": True, "freq_auto": True, "oos_auto": True, "risk": 1.0,
        "spread_mult": 1.0, "fee_mode": "B - Realistic", "swaps": True,
        "auto_spread": True, "slippage": True,
        "news_mode": "Off", "news_window_min": 30, "no_open_news_day": True,
        "daily_dd_limit": True, "dd_limit_pct": 4.0, "friday_close": True,
        "friday_hour": 20, "symbol_lock": True,
    }


# ----------------------------------------------------------------------
def strategy_vault_summary(st: State):
    rows = []
    base = [("XAUUSD", "H1", 86, 244.6, -6.9, 69, 203),
            ("XAUUSD", "H1", 80, 185.3, -5.1, 69.4, 193),
            ("NZDUSD", "M15", 65, 35.7, -5.1, 62.3, 199),
            ("NZDUSD", "H4", 62, 22.7, -2.1, 70.6, 85),
            ("XAUUSD", "H1", 78, 245.7, -6.9, 65, 246),
            ("XAUUSD", "H1", 84, 251.4, -6.2, 68, 231)]
    for sym, tf, sc, ret, dd, win, tr in base:
        rows.append({"symbol": sym, "tf": tf, "sig": "Multi Signal",
                     "score": sc, "ret": ret, "dd": dd, "win": win, "trades": tr})
    return {"bred": st.total_bred and 381, "count": 381, "vault_avg": 137.6,
            "top_symbol": "XAUUSD", "note": "score 60+ · diverse", "rows": rows}


def neural_core(st: State):
    parts = []
    for i in range(46):
        ang = i * 2.399963
        r = 0.18 + 0.62 * math.sqrt((i + 1) / 46)
        parts.append({"x": round(0.5 + r * math.cos(ang) * 0.42, 4),
                      "y": round(0.5 + r * math.sin(ang) * 0.42, 4),
                      "s": round(random.uniform(0.4, 1.0), 2),
                      "ring": 1 if random.random() < 0.28 else 0})
    return {"generation": st.generation, "max_gen": st.max_gen,
            "tribe": st.tribe, "task": st.task,
            "tasks_done": st.tasks_done, "tasks_total": st.tasks_total,
            "survivors": st.survivors, "pop": st.pop,
            "top_fitness": st.top_score, "last_score": st.last_score,
            "vaulted": st.vaulted, "elapsed": st.run_state()["elapsed"],
            "power": st.power, "smart_mode": st.smart_mode,
            "history_depth": st.history_depth, "particles": parts}


def latest_campaign(st: State):
    rows = [(".USTECHCash", "H2", "MULTI_SIGNAL", 28.72, -6.58, 57.6, 2.73, 172),
            (".USTECHCash", "H4", "PATTERN_SPOTTER", 17.4, -6.71, 60.5, 3.07, 157),
            (".USTECHCash", "H4", "MULTI_SIGNAL", 17.21, -5.05, 59.5, 4.2, 74),
            (".USTECHCash", "H4", "MULTI_SIGNAL", 16.82, -4.45, 63, 4.09, 119),
            (".USTECHCash", "H4", "MULTI_SIGNAL", 16.28, -5.21, 58.7, 3.79, 126),
            (".USTECHCash", "H2", "MULTI_SIGNAL", 15.9, -6.1, 56.2, 2.61, 143)]
    return {"campaign": st.campaign, "survivors": 19, "avg_ret": 12.48, "avg_dd": -5.54,
            "rows": [{"symbol": r[0], "tf": r[1], "type": r[2], "ret": r[3],
                      "dd": r[4], "win": r[5], "sharpe": r[6], "trades": r[7]} for r in rows]}


def genome_synthesis(st: State):
    g = [("#0932E2", "XAUUSD H1", 86, 244.6, "sig_engulfing+sig_macd+sig_mom_break+sig_pin_bar", None),
         ("#A0C95E", "XAUUSD H1", 80, 185.3, "sig_engulfing+sig_macd+sig_stoch", "BIAS bias_htf+b"),
         ("#A0281D", "NZDUSD M15", 65, 35.7, "sig_engulfing+sig_pin_bar+sig_stoch", "EXEC STOP"),
         ("#43CDF1", "NZDUSD H4", 62, 22.7, "sig_engulfing+sig_fib+sig_stoch", "BIAS bias_daily")]
    return {"best": {"id": "#1CB4AD", "symbol": ".USTECHCash H1", "ret": 15.3},
            "rows": [{"id": r[0], "symbol": r[1], "score": r[2], "ret": r[3],
                      "sig": r[4], "tag": r[5]} for r in g]}


def campaign_generations(st: State):
    series = []
    palette = ["#00e5ff", "#2b7fff", "#7b5cff", "#00ffc6", "#38bdf8",
               "#5eead4", "#818cf8", "#22d3ee", "#60a5fa", "#a78bfa"]
    for i in range(14):
        pts, v = [], 0.0
        for k in range(40):
            v += random.uniform(-0.7, 1.3) + 0.35
            pts.append(round(v, 2))
        series.append({"id": _hexid(), "symbol": ".USTECHCash H1",
                       "color": palette[i % len(palette)],
                       "ret": round(24 + random.uniform(0, 12), 1), "pts": pts})
    series.sort(key=lambda s: -s["ret"])
    return {"gen": st.generation, "survivors": st.survivors, "trades": 2225,
            "series": series, "more": 59}


def trade_tape(st: State, limit=30):
    out = []
    for _ in range(limit):
        up = random.random() > 0.45
        pct = round(random.uniform(0.3, 1.6) * (1 if up else -1), 2)
        tag = "TP" if up else ("SL" if random.random() > 0.5 else "FRIDAY")
        out.append({"id": _hexid(), "symbol": ".USTECHCash", "tf": "H1",
                    "pct": pct, "up": up, "tag": tag})
    return out


def generated_strategies(st: State, limit=12):
    out = [{"id": "#_GEN_PRE", "symbol": ".USTECHCash", "tf": "H1",
            "score": 10, "ret": 0.0, "dd": 0.0, "type": ""}]
    for _ in range(limit - 1):
        out.append({"id": _hexid(), "symbol": ".USTECHCash",
                    "tf": random.choice(["H1", "H2", "H4"]),
                    "score": random.randint(15, 40),
                    "ret": round(random.uniform(3, 30), 1),
                    "dd": round(random.uniform(3, 9), 1),
                    "type": random.choice(["MULTI_SIGNAL", "LEVEL_TRADER", "REVERSION"])})
    return out


def campaign_insights(st: State):
    return {"assets": 3, "survival": 4, "oos_pass": "31/815", "vaulted": 18,
            "extinct": 0, "overfit_gap": 9}


def control_config(st: State):
    return st.config


def vault_strategies(st: State, **filters):
    rows = []
    for i in range(60):
        sym = random.choice(SYMBOLS)
        rows.append({
            "id": _hexid(), "broker": "RoboForex Ltd", "asset": sym,
            "tf": random.choice(TFS), "trades": random.randint(70, 360),
            "ret": round(random.uniform(3, 45), 1), "cagr": None,
            "dd": round(-random.uniform(2, 13), 1),
            "archetype": random.choice(ARCHETYPES),
            "mechanism": random.choice(MECHANISMS),
            "persistence": random.randint(3, 479),
            "robust": random.randint(78, 99),
            "first_trade": "2023-0" + str(random.randint(2, 3)) + "-" + f"{random.randint(1,28):02d}",
            "age": "1d", "score": random.randint(21, 69)})
    return {"total": 381, "shown": len(rows), "rows": rows,
            "fetch_ms": 86, "server_build_ms": 29.8}


_PORTS = [
    {"id": "Balanced_Mix", "grade": "C", "bots": 26, "ret": 722.8, "dd": -11.1, "corr": 0.17},
    {"id": "Best_Mix", "grade": "C", "bots": 10, "ret": 251.7, "dd": -11.7, "corr": 0.2},
    {"id": "GOLD 1H", "grade": "D", "bots": 20, "ret": 198.9, "dd": -8.5, "corr": 0.3},
    {"id": "eurusd", "grade": "C", "bots": 14, "ret": 730.7, "dd": -10.0, "corr": 0.22},
    {"id": "gbpusd", "grade": "D", "bots": 7, "ret": 146.9, "dd": -6.4, "corr": 0.28},
    {"id": "us30", "grade": "D", "bots": 9, "ret": 23.6, "dd": -5.4, "corr": 0.19},
]


def portfolios(st: State):
    return _PORTS


def portfolio_detail(st: State, pid: str):
    p = next((x for x in _PORTS if x["id"] == pid), _PORTS[0])
    members = []
    for _ in range(min(p["bots"], 14)):
        members.append({"id": _hexid(), "asset": random.choice(SYMBOLS),
                        "tf": random.choice(TFS),
                        "ret": round(random.uniform(20, 4200), 1),
                        "dd": round(-random.uniform(4, 16), 1),
                        "trades": random.randint(90, 350),
                        "score": random.randint(22, 69),
                        "archetype": random.choice(ARCHETYPES),
                        "session": random.choice(SESSIONS),
                        "exec": random.choice(EXECS), "dep": True})
    curve, v = [], 0.0
    for k in range(120):
        v += random.uniform(-0.5, 2.6) + (k / 60)
        curve.append(round(max(v, 0), 2))
    grades = {"concentration": "C", "size": "A", "exposure": "A", "correlation": "B"}
    dims = [("SYMBOL", 6, "EURUSD 42%", "orange"), ("CURRENCY", 7, "USD 48%", "orange"),
            ("ARCHETYPE", 3, "MULTI_SIGNAL 50%", "orange"),
            ("MECHANISM", 4, "FRIDAY_DRIFTER 58%", "orange"),
            ("TIMEFRAME", 2, "M15 69%", "orange"), ("SESSION", 9, "Always On 35%", "green"),
            ("DIRECTION", 2, "41% LONG 59%", "green"), ("EXEC MODE", 4, "MARKET2 69%", "green"),
            ("BIAS", 2, "NONE 73%", "red"), ("FILTERS", 2, "SELECTIVE 65%", "green"),
            ("MANAGEMENT", 2, "ACTIVE 62%", "green"), ("TRAIN START", 3, "2025 62%", "green")]
    return {"portfolio": p, "members": members,
            "grade": {"overall": p["grade"], "count": p["bots"], "worst_exposure": 1,
                      "sub": grades,
                      "dims": [{"name": d[0], "buckets": d[1], "top": d[2], "tone": d[3]} for d in dims]},
            "equity": {"avg_ret": round(p["ret"] / p["bots"] * (p["bots"]/26) if p["bots"] else 0, 1),
                       "basket_dd": p["dd"], "total_ret": p["ret"] * 26,
                       "curve": curve, "days": 463}}


def neural_map(st: State):
    counts = {"MULTI_SIGNAL": 117, "MEAN_REVERTER": 49, "PATTERN_SPOTTER": 14,
              "BREAKOUT_HUNTER": 12, "LEVEL_TRADER": 5}
    colors = {"MULTI_SIGNAL": "#00e5ff", "MEAN_REVERTER": "#7b5cff",
              "PATTERN_SPOTTER": "#38bdf8", "BREAKOUT_HUNTER": "#22d3ee",
              "LEVEL_TRADER": "#2b7fff"}
    centers = {"MULTI_SIGNAL": (0.5, 0.33), "MEAN_REVERTER": (0.72, 0.55),
               "PATTERN_SPOTTER": (0.6, 0.82), "BREAKOUT_HUNTER": (0.38, 0.82),
               "LEVEL_TRADER": (0.3, 0.5)}
    clusters = []
    for name, cnt in counts.items():
        cx, cy = centers[name]
        pts = []
        for _ in range(min(cnt, 90)):
            a = random.uniform(0, 6.283); r = random.uniform(0, 0.11)
            pts.append({"x": round(cx + r * math.cos(a), 4),
                        "y": round(cy + r * math.sin(a), 4),
                        "s": round(random.uniform(0.4, 1.0), 2)})
        clusters.append({"name": name, "count": cnt, "color": colors[name],
                         "cx": cx, "cy": cy, "points": pts})
    return {"total": 197, "clusters": clusters}


def insights(st: State):
    market = [
        ("XAUUSD", {"M15": 25.7, "H1": 193.6}, "H1", "Reversion +206%", 38),
        ("NZDUSD", {"M15": 1039.3, "M30": 10.3, "H1": 18.4, "H2": 22.5, "H4": 14.8}, "M15", "Multi Signal +217.7%", 30),
        ("GBPUSD", {"M15": 814.7, "M30": 19.5, "H1": 16.3, "H2": 25.9, "H4": 19.9}, "M15", "Reversion +235.3%", 4),
        (".US30Cash", {"M15": 14.6, "M30": 17, "H1": 21.9, "H2": 13, "H4": 24.2}, "H4", "Pattern Spotter +23.7%", 7),
        (".USTECHCash", {"H1": 32.9, "H2": 11.7, "H4": 14.3}, "H1", "Level Trader +26%", 3),
        ("EURUSD", {"M15": 1418.7, "H1": 38.4}, "M15", "Multi Signal +1068.8%", 9),
        ("USDCHF", {"M15": 139.2}, "M15", "Reversion +139.2%", 5),
    ]
    return {
        "total": 381, "avg_return": 137.6, "avg_dd": 7.8, "profitable": 100,
        "median_ret": 35.7, "best_ret": 4132.6, "median_dd": 7.3, "worst_dd": 15.6,
        "market": [{"market": m[0], "tf": m[1], "best_tf": m[2], "leading": m[3], "count": m[4]} for m in market],
        "by_archetype": [("Multi Signal", 206, 54), ("Reversion", 57, 15),
                         ("Pattern Spotter", 54, 14), ("Breakout Hunter", 53, 14),
                         ("Level Trader", 11, 3)],
        "top_symbols": [("XAUUSD", 170, 45), ("NZDUSD", 77, 20), ("GBPUSD", 60, 16),
                        (".US30Cash", 33, 9), (".USTECHCash", 20, 5), ("EURUSD", 16, 4), ("USDCHF", 5, 1)],
        "by_timeframe": [("H1", 196, 51), ("H4", 72, 19), ("H2", 49, 13), ("M15", 34, 9), ("M30", 30, 8)],
        "by_broker": [("RoboForex Ltd", 381, 100)],
        "top_performers": [{"rank": 1, "id": "#FC46A7", "asset": "EURUSD", "tf": "M15",
                            "archetype": "Multi Signal", "ret": 4132.6, "dd": -4.8}],
    }


def diagnostics(st: State):
    rs = st.run_state()
    return {
        "snapshot": time.strftime("%Y-%m-%d %H:%M:%S"), "built_ms": 11.7,
        "system": {"python": "3.13.7", "platform": "Windows-11-10.0.26200-SP0",
                   "machine": "ARM64", "hostname": "CERBEREXC89B", "cpu_cores": 4,
                   "ram": "2.6 GB free / 8.0 GB", "ram_pct": 68,
                   "disk": "183.2 GB free / 254.5 GB", "disk_pct": 28, "uptime": "11h 28m"},
        "license": {"plan": "Monthly", "tier": "Pro", "token": "present", "token_age": "305s",
                    "max_assets": "unlimited", "max_timeframes": "unlimited",
                    "smart_mode": "enabled", "deploy": "enabled", "retrain": "enabled"},
        "paths": {"experts": r"C:\Users\cerberex\AppData\Roaming\MetaQuotes\Terminal\D0E8209F77C8CF37AD8BF550E51FF075\MQL5\Experts",
                  "experts_status": "OK",
                  "metaeditor": r"C:\Program Files\MetaTrader 5\MetaEditor64.exe",
                  "metaeditor_status": "OK",
                  "settings": r"C:\Users\cerberex\AppData\Local\Algory\dashboard_settings.json",
                  "vault": r"C:\Users\cerberex\AppData\Local\Algory\vault"},
        "run_state": {"current": rs["campaign"], "state": rs["state"], "phase": "GENERATION",
                      "tribe": rs["tribe"], "generation": f"{rs['generation']} / {rs['max_gen']}",
                      "vaulted": rs["survivors_vaulted"], "tasks": f"{rs['tasks_done']} / {rs['tasks_total']}",
                      "repeat": "on" if st.repeat else "off", "queue": st.queue},
        "vault_summary": {"total": 381, "by_broker": [("RoboForex Ltd", 381)]},
        "recent_campaigns": [{"name": "USTECH_6TF_0718", "status": "RUNNING",
                              "detail": ".USTECHCash · M5,M15,M30,H1,H2,H4", "ts": "2026-07-18 12:47:17"},
                             {"name": "23A_6TF_0718_1244", "status": "DONE",
                              "detail": ".US30CASH,.US500CASH,.USTECHCASH,NZDUSD,EURCHF,EURA", "ts": ""}],
        "broker": {"name": "RoboForex Ltd (from vault passports)",
                   "account": "not available (open the desktop app / connect MT5)",
                   "cost_symbols": [".US30CASH", ".US500CASH", ".USTECHCASH", "AUDUSD",
                                    "EURUSD", "GBPUSD", "NZDUSD", "USDCAD", "USDCHF", "USDJPY", "XAUUSD"]},
        "errors": [],
    }


# ----------------------------------------------------------------------
def _seed_log():
    return [
        "GEN_STATS Ret 12.0% | DD 3.7% | WR 65.3% | IS Tr 72",
        "Bias:None | Filt:DOJI+VOLATILITY",
        "Sig:FIB | Exec:MARKET2",
        "RR:1:1.0 | Mgmt:None",
    ]


def _gen_survivor_lines():
    return []


_LOG_TEMPLATES = [
    "Tribe A Gen {g}: Score {s}",
    "Heat {h} | Survivors {sv}/200",
    "GEN_STATS Ret {r}% | DD {d}% | WR {w}% | IS Tr {t}",
    "Bias:{b} | Filt:{f}",
    "Sig:{sig} | Exec:{ex}",
    "RR:1:{rr} | Mgmt:{mg}",
]


def engine_log_line(st: State):
    tpl = random.choice(_LOG_TEMPLATES)
    return tpl.format(
        g=st.generation, s=round(random.uniform(0.4, 3.0), 2), h=random.randint(0, 3),
        sv=random.randint(40, 95), r=round(random.uniform(10, 18), 1),
        d=round(random.uniform(3, 6), 1), w=round(random.uniform(60, 70), 1),
        t=random.randint(70, 130), b=random.choice(["None", "HTF_D1"]),
        f=random.choice(["None", "RECEDING", "DOJI+VOLATILITY"]),
        sig=random.choice(["FIB", "THREE_SOLDIERS[0.4atr]", "MACD"]),
        ex=random.choice(EXECS), rr=round(random.uniform(0.9, 1.5), 1),
        mg=random.choice(["None", "Active"]))
