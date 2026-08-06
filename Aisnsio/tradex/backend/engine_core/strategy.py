"""
strategy.py — the strategy genome + signal library.

A *genome* is the DNA of a trading bot: which entry signals must agree, the
direction it trades, how it enters (LIMIT/STOP/MARKET), its stop distance in
ATR units, its reward:risk, filters, a higher-timeframe bias, a trading
session, and a management style. The genetic algorithm mutates and crosses
these genomes; the backtester scores them.

Each signal returns an int array in {-1, 0, +1} (short / none / long) aligned
to the bars. Combining several signals is what makes a "Multi Signal"
strategy; combining zero indicator-signals with a level/pattern makes the
other archetypes.
"""
from __future__ import annotations
from dataclasses import dataclass, field, asdict
import numpy as np
from . import indicators as ind

SIGNAL_KEYS = [
    "sig_engulfing", "sig_macd", "sig_mom_break", "sig_pin_bar",
    "sig_stoch", "sig_fib", "sig_rsi", "sig_three_soldiers", "sig_cci",
]
DIRECTIONS = ["LONG", "SHORT", "BOTH"]
EXECS = ["LIMIT", "LIMIT2", "MARKET2", "STOP"]
FILTERS = ["None", "RECEDING", "DOJI+VOLATILITY", "VOLATILITY", "SELECTIVE"]
BIASES = ["None", "bias_htf+b", "bias_daily", "HTF_D1"]
SESSIONS = ["Always On", "London-NY Session", "Asian", "Late NY",
            "NY Session", "London-NY Wide", "NY"]
MGMT = ["None", "Active"]

# session windows in hour-of-day (UTC-ish synthetic clock)
SESSION_WINDOWS = {
    "Always On": (0, 24),
    "Asian": (0, 8),
    "London-NY Session": (8, 17),
    "London-NY Wide": (7, 20),
    "NY Session": (13, 21),
    "NY": (14, 21),
    "Late NY": (18, 23),
}


# ---- indicator cache (compute once per Bars object) ------------------
_IND_CACHE: dict[int, dict] = {}


def indicator_cache(bars) -> dict:
    key = id(bars)
    hit = _IND_CACHE.get(key)
    if hit is not None:
        return hit
    o, h, l, c = bars.open, bars.high, bars.low, bars.close
    macd_line, macd_sig, macd_hist = ind.macd(c)
    stoch_k, stoch_d = ind.stochastic(h, l, c)
    d = {
        "rsi": ind.rsi(c, 14),
        "macd_hist": macd_hist,
        "macd_line": macd_line,
        "ema_fast": ind.ema(c, 12),
        "ema_slow": ind.ema(c, 50),
        "ema_htf": ind.ema(c, 200),
        "atr": ind.atr(h, l, c, 14),
        "mom": ind.momentum(c, 10),
        "cci": ind.cci(h, l, c, 20),
        "stoch_k": stoch_k,
        "stoch_d": stoch_d,
        "hi20": ind.rolling_high(h, 20),
        "lo20": ind.rolling_low(l, 20),
        "bull_eng": ind.bullish_engulfing(o, h, l, c),
        "bear_eng": ind.bearish_engulfing(o, h, l, c),
        "pin": ind.pin_bar(o, h, l, c),
        "doji": ind.doji(o, h, l, c),
        "soldiers": ind.three_soldiers(o, h, l, c),
    }
    if len(_IND_CACHE) > 256:
        _IND_CACHE.clear()
    _IND_CACHE[key] = d
    return d


def _zeros(n):
    return np.zeros(n, dtype=np.int8)


# ---- signal library : each returns {-1,0,+1} per bar -----------------
def _sig_engulfing(b, ic):
    s = _zeros(len(b))
    s[ic["bull_eng"]] = 1
    s[ic["bear_eng"]] = -1
    return s


def _sig_macd(b, ic):
    hist = ic["macd_hist"]
    prev = np.roll(hist, 1)
    s = _zeros(len(b))
    s[(prev <= 0) & (hist > 0)] = 1
    s[(prev >= 0) & (hist < 0)] = -1
    return s


def _sig_mom_break(b, ic):
    c = b.close
    s = _zeros(len(b))
    s[c > ic["hi20"]] = 1
    s[c < ic["lo20"]] = -1
    return s


def _sig_pin_bar(b, ic):
    s = _zeros(len(b))
    pin = ic["pin"]
    long_ctx = b.close > ic["ema_slow"]
    s[pin & long_ctx] = 1
    s[pin & ~long_ctx] = -1
    return s


def _sig_stoch(b, ic):
    k, d = ic["stoch_k"], ic["stoch_d"]
    pk = np.roll(k, 1)
    s = _zeros(len(b))
    s[(pk <= 20) & (k > 20)] = 1
    s[(pk >= 80) & (k < 80)] = -1
    return s


def _sig_fib(b, ic):
    # retracement to ~0.618 of the last 20-bar swing, entering with trend
    c = b.close
    hi, lo = ic["hi20"], ic["lo20"]
    rng = np.maximum(hi - lo, 1e-9)
    pos = (c - lo) / rng
    up = b.close > ic["ema_slow"]
    s = _zeros(len(b))
    s[up & (pos > 0.35) & (pos < 0.5)] = 1
    s[~up & (pos > 0.5) & (pos < 0.65)] = -1
    return s


def _sig_rsi(b, ic):
    r = ic["rsi"]
    pr = np.roll(r, 1)
    s = _zeros(len(b))
    s[(pr <= 30) & (r > 30)] = 1
    s[(pr >= 70) & (r < 70)] = -1
    return s


def _sig_three_soldiers(b, ic):
    s = _zeros(len(b))
    s[ic["soldiers"]] = 1
    # bearish mirror: three lower closes
    c = b.close
    down = (c < np.roll(c, 1)) & (np.roll(c, 1) < np.roll(c, 2)) & (np.roll(c, 2) < np.roll(c, 3))
    down[:3] = False
    s[down] = -1
    return s


def _sig_cci(b, ic):
    cc = ic["cci"]
    pcc = np.roll(cc, 1)
    s = _zeros(len(b))
    s[(pcc <= -100) & (cc > -100)] = 1
    s[(pcc >= 100) & (cc < 100)] = -1
    return s


SIGNALS = {
    "sig_engulfing": _sig_engulfing,
    "sig_macd": _sig_macd,
    "sig_mom_break": _sig_mom_break,
    "sig_pin_bar": _sig_pin_bar,
    "sig_stoch": _sig_stoch,
    "sig_fib": _sig_fib,
    "sig_rsi": _sig_rsi,
    "sig_three_soldiers": _sig_three_soldiers,
    "sig_cci": _sig_cci,
}


@dataclass
class Genome:
    symbol: str
    tf: str
    signals: list = field(default_factory=list)
    direction: str = "BOTH"
    exec: str = "MARKET2"
    sl_atr: float = 2.0
    rr: float = 1.0
    filter: str = "None"
    bias: str = "None"
    session: str = "Always On"
    mgmt: str = "None"
    min_agree: int = 1  # how many signals must agree to fire

    # ---- construction / evolution ----
    @staticmethod
    def random(symbol: str, tf: str, rng: np.random.Generator) -> "Genome":
        k = int(rng.integers(1, 5))
        sigs = list(rng.choice(SIGNAL_KEYS, size=k, replace=False))
        return Genome(
            symbol=symbol, tf=tf, signals=[str(s) for s in sigs],
            direction=str(rng.choice(DIRECTIONS, p=[0.4, 0.3, 0.3])),
            exec=str(rng.choice(EXECS)),
            sl_atr=round(float(rng.uniform(1.0, 3.5)), 2),
            rr=round(float(rng.uniform(0.8, 2.2)), 2),
            filter=str(rng.choice(FILTERS, p=[0.45, 0.15, 0.15, 0.13, 0.12])),
            bias=str(rng.choice(BIASES, p=[0.55, 0.15, 0.15, 0.15])),
            session=str(rng.choice(SESSIONS)),
            mgmt=str(rng.choice(MGMT, p=[0.6, 0.4])),
            min_agree=1 if k == 1 else int(rng.integers(1, k + 1)),
        )

    def copy(self) -> "Genome":
        return Genome(**asdict(self))

    def mutate(self, rng: np.random.Generator, rate: float = 0.35) -> "Genome":
        g = self.copy()
        if rng.random() < rate:  # add/remove/swap a signal
            move = rng.random()
            if move < 0.4 and len(g.signals) < 4:
                pool = [s for s in SIGNAL_KEYS if s not in g.signals]
                if pool:
                    g.signals.append(str(rng.choice(pool)))
            elif move < 0.7 and len(g.signals) > 1:
                g.signals.pop(int(rng.integers(0, len(g.signals))))
            else:
                i = int(rng.integers(0, len(g.signals)))
                pool = [s for s in SIGNAL_KEYS if s not in g.signals]
                if pool:
                    g.signals[i] = str(rng.choice(pool))
        if rng.random() < rate:
            g.sl_atr = round(float(np.clip(g.sl_atr + rng.normal(0, 0.5), 0.6, 4.0)), 2)
        if rng.random() < rate:
            g.rr = round(float(np.clip(g.rr + rng.normal(0, 0.3), 0.6, 3.0)), 2)
        if rng.random() < rate * 0.6:
            g.direction = str(rng.choice(DIRECTIONS))
        if rng.random() < rate * 0.5:
            g.exec = str(rng.choice(EXECS))
        if rng.random() < rate * 0.5:
            g.filter = str(rng.choice(FILTERS))
        if rng.random() < rate * 0.5:
            g.bias = str(rng.choice(BIASES))
        if rng.random() < rate * 0.5:
            g.session = str(rng.choice(SESSIONS))
        if rng.random() < rate * 0.5:
            g.mgmt = str(rng.choice(MGMT))
        g.min_agree = int(np.clip(g.min_agree, 1, max(1, len(g.signals))))
        return g

    @staticmethod
    def crossover(a: "Genome", b: "Genome", rng: np.random.Generator) -> "Genome":
        pick = lambda x, y: x if rng.random() < 0.5 else y
        sigs = list(dict.fromkeys((a.signals if rng.random() < 0.5 else b.signals)))
        child = Genome(
            symbol=a.symbol, tf=a.tf, signals=sigs[:4] or [str(rng.choice(SIGNAL_KEYS))],
            direction=pick(a.direction, b.direction),
            exec=pick(a.exec, b.exec),
            sl_atr=round((a.sl_atr + b.sl_atr) / 2, 2),
            rr=round((a.rr + b.rr) / 2, 2),
            filter=pick(a.filter, b.filter),
            bias=pick(a.bias, b.bias),
            session=pick(a.session, b.session),
            mgmt=pick(a.mgmt, b.mgmt),
            min_agree=pick(a.min_agree, b.min_agree),
        )
        child.min_agree = int(np.clip(child.min_agree, 1, len(child.signals)))
        return child

    # ---- labels ----
    def archetype(self) -> str:
        n = len(self.signals)
        if n >= 3:
            return "MULTI_SIGNAL"
        if "sig_rsi" in self.signals or "sig_stoch" in self.signals or "sig_cci" in self.signals:
            return "MEAN_REVERTER"
        if "sig_mom_break" in self.signals:
            return "BREAKOUT_HUNTER"
        if "sig_engulfing" in self.signals or "sig_pin_bar" in self.signals or "sig_three_soldiers" in self.signals:
            return "PATTERN_SPOTTER"
        return "LEVEL_TRADER"

    def mechanism(self) -> str:
        if self.rr >= 1.6:
            return "TP Hitter"
        if self.mgmt == "Active":
            return "EOD Closer"
        if self.session in ("Late NY", "NY"):
            return "Friday Drifter"
        if len(self.signals) >= 2:
            return "Mixed"
        return "Level Trader"

    def signature(self) -> str:
        return "+".join(self.signals)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["archetype"] = self.archetype()
        d["mechanism"] = self.mechanism()
        return d


def combined_signal(bars, genome: Genome) -> np.ndarray:
    """Combine the genome's signals into a net {-1,0,+1} entry array."""
    ic = indicator_cache(bars)
    n = len(bars)
    if not genome.signals:
        return _zeros(n)
    votes = np.zeros(n, dtype=np.int16)
    active = np.zeros(n, dtype=np.int16)
    for key in genome.signals:
        fn = SIGNALS.get(key)
        if fn is None:
            continue
        s = fn(bars, ic)
        votes += s
        active += (s != 0).astype(np.int16)
    need = max(1, min(genome.min_agree, len(genome.signals)))
    out = _zeros(n)
    out[(votes >= need)] = 1
    out[(votes <= -need)] = -1
    if genome.direction == "LONG":
        out[out < 0] = 0
    elif genome.direction == "SHORT":
        out[out > 0] = 0
    return out
