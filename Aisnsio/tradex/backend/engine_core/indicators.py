"""
indicators.py — vectorised technical indicators + candlestick patterns.

Everything takes numpy arrays of OHLC and returns numpy arrays the same
length (leading values are NaN until the indicator has enough history).
These are the raw materials the signal library (strategy.py) combines into
entry conditions.
"""
from __future__ import annotations
import numpy as np


def _ema(x: np.ndarray, n: int) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    alpha = 2.0 / (n + 1.0)
    out = np.empty_like(x)
    out[0] = x[0]
    for i in range(1, len(x)):
        out[i] = alpha * x[i] + (1 - alpha) * out[i - 1]
    return out


def ema(close: np.ndarray, n: int) -> np.ndarray:
    return _ema(close, n)


def sma(close: np.ndarray, n: int) -> np.ndarray:
    close = np.asarray(close, dtype=float)
    out = np.full_like(close, np.nan)
    if len(close) < n:
        return out
    c = np.cumsum(np.insert(close, 0, 0.0))
    out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def rsi(close: np.ndarray, n: int = 14) -> np.ndarray:
    close = np.asarray(close, dtype=float)
    out = np.full_like(close, np.nan)
    if len(close) <= n:
        return out
    delta = np.diff(close)
    gain = np.where(delta > 0, delta, 0.0)
    loss = np.where(delta < 0, -delta, 0.0)
    avg_g = gain[:n].mean()
    avg_l = loss[:n].mean()
    for i in range(n, len(close)):
        g = gain[i - 1]
        l = loss[i - 1]
        avg_g = (avg_g * (n - 1) + g) / n
        avg_l = (avg_l * (n - 1) + l) / n
        rs = avg_g / avg_l if avg_l > 1e-12 else 100.0
        out[i] = 100.0 - 100.0 / (1.0 + rs)
    return out


def macd(close: np.ndarray, fast: int = 12, slow: int = 26, signal: int = 9):
    close = np.asarray(close, dtype=float)
    macd_line = _ema(close, fast) - _ema(close, slow)
    signal_line = _ema(macd_line, signal)
    hist = macd_line - signal_line
    return macd_line, signal_line, hist


def atr(high, low, close, n: int = 14) -> np.ndarray:
    high = np.asarray(high, dtype=float)
    low = np.asarray(low, dtype=float)
    close = np.asarray(close, dtype=float)
    prev_close = np.roll(close, 1)
    prev_close[0] = close[0]
    tr = np.maximum(high - low, np.maximum(np.abs(high - prev_close),
                                           np.abs(low - prev_close)))
    return _ema(tr, n)


def stochastic(high, low, close, k: int = 14, d: int = 3):
    high = np.asarray(high, dtype=float)
    low = np.asarray(low, dtype=float)
    close = np.asarray(close, dtype=float)
    out = np.full_like(close, np.nan)
    for i in range(k - 1, len(close)):
        hh = high[i - k + 1:i + 1].max()
        ll = low[i - k + 1:i + 1].min()
        rng = hh - ll
        out[i] = 100.0 * (close[i] - ll) / rng if rng > 1e-12 else 50.0
    dline = sma(out, d)
    return out, dline


def cci(high, low, close, n: int = 20) -> np.ndarray:
    high = np.asarray(high, dtype=float)
    low = np.asarray(low, dtype=float)
    close = np.asarray(close, dtype=float)
    tp = (high + low + close) / 3.0
    out = np.full_like(close, np.nan)
    for i in range(n - 1, len(close)):
        window = tp[i - n + 1:i + 1]
        ma = window.mean()
        md = np.abs(window - ma).mean()
        out[i] = (tp[i] - ma) / (0.015 * md) if md > 1e-12 else 0.0
    return out


def momentum(close: np.ndarray, n: int = 10) -> np.ndarray:
    close = np.asarray(close, dtype=float)
    out = np.full_like(close, np.nan)
    out[n:] = (close[n:] / close[:-n] - 1.0) * 100.0
    return out


def rolling_high(high: np.ndarray, n: int) -> np.ndarray:
    high = np.asarray(high, dtype=float)
    out = np.full_like(high, np.nan)
    for i in range(n, len(high)):
        out[i] = high[i - n:i].max()
    return out


def rolling_low(low: np.ndarray, n: int) -> np.ndarray:
    low = np.asarray(low, dtype=float)
    out = np.full_like(low, np.nan)
    for i in range(n, len(low)):
        out[i] = low[i - n:i].min()
    return out


# ---- candlestick patterns (return boolean arrays) --------------------
def bullish_engulfing(o, h, l, c) -> np.ndarray:
    o, c = np.asarray(o, float), np.asarray(c, float)
    po, pc = np.roll(o, 1), np.roll(c, 1)
    out = (pc < po) & (c > o) & (c >= po) & (o <= pc)
    out[0] = False
    return out


def bearish_engulfing(o, h, l, c) -> np.ndarray:
    o, c = np.asarray(o, float), np.asarray(c, float)
    po, pc = np.roll(o, 1), np.roll(c, 1)
    out = (pc > po) & (c < o) & (c <= po) & (o >= pc)
    out[0] = False
    return out


def pin_bar(o, h, l, c) -> np.ndarray:
    o, h, l, c = (np.asarray(v, float) for v in (o, h, l, c))
    rng = np.maximum(h - l, 1e-9)
    body = np.abs(c - o)
    upper = h - np.maximum(o, c)
    lower = np.minimum(o, c) - l
    bull = (lower > 2 * body) & (lower / rng > 0.5)
    bear = (upper > 2 * body) & (upper / rng > 0.5)
    return bull | bear


def doji(o, h, l, c) -> np.ndarray:
    o, h, l, c = (np.asarray(v, float) for v in (o, h, l, c))
    rng = np.maximum(h - l, 1e-9)
    return np.abs(c - o) / rng < 0.1


def three_soldiers(o, h, l, c) -> np.ndarray:
    o, c = np.asarray(o, float), np.asarray(c, float)
    up = c > o
    out = up & np.roll(up, 1) & np.roll(up, 2) & (c > np.roll(c, 1)) & (np.roll(c, 1) > np.roll(c, 2))
    out[:2] = False
    return out
