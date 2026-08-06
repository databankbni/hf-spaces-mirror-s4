"""
market.py — OHLC price-data provider.

Default source is a *synthetic but realistic* regime-switching price model:
trending / ranging / volatile regimes, intraday seasonality, fat-tailed
shocks, and per-symbol price scale + spread. It is deterministic given
(symbol, timeframe, seed) so backtests are reproducible and a genome scored
today scores the same tomorrow.

Real data hook: drop CSV files named like `EURUSD_H1.csv` (columns
time,open,high,low,close[,volume]) into engine_core/data/ and they are used
instead of synthetic bars. That is the single place to wire MT5/broker
history exports.

Source preference (see `data_source()`): native real CSV first, then real
bars RESAMPLED up from a finer real CSV, and only synthetic as a last resort.
Native CSVs typically exist just for H1 and M15, so the coarser timeframes are
aggregated from them:

    M30  <-  M15   (2 x M15 -> 1 x M30)
    H2   <-  H1    (2 x H1  -> 1 x H2)
    H4   <-  H1    (4 x H1  -> 1 x H4)

M5 has no finer real source, so it stays synthetic. Aggregation is proper
OHLC: open=first, high=max, low=min, close=last, volume=sum. If a resampled
series is shorter than the engine asks for, its (older) front is padded with
synthetic bars shifted to join continuously — the recent tail stays real.
"""
from __future__ import annotations
import hashlib
import os
import time
import numpy as np

_BUNDLED_DATA = os.path.join(os.path.dirname(__file__), "data")
# Mirrors datasource.py: refreshed CSVs are written to persistent storage when it
# exists. Reads check there first and fall back to the files baked into the
# image, so a refresh is visible immediately and un-refreshed symbols still work.
if os.environ.get("TRADEX_MARKET_DIR"):
    DATA_DIR = os.environ["TRADEX_MARKET_DIR"]
elif os.path.isdir("/data"):
    DATA_DIR = "/data/market"
else:
    DATA_DIR = _BUNDLED_DATA
try:
    os.makedirs(DATA_DIR, exist_ok=True)
except Exception:
    DATA_DIR = _BUNDLED_DATA


def _csv_candidates(symbol: str, tf: str) -> list:
    """Refreshed copy first, bundled snapshot second."""
    name = f"{symbol.lstrip('.')}_{tf}.csv"
    paths = [os.path.join(DATA_DIR, name)]
    if DATA_DIR != _BUNDLED_DATA:
        paths.append(os.path.join(_BUNDLED_DATA, name))
    return paths

# minutes per bar for each timeframe
TF_MINUTES = {"M5": 5, "M15": 15, "M30": 30, "H1": 60, "H2": 120, "H4": 240}

# per-symbol characteristics: (base_price, annual_vol, point_value, spread_pts)
# point = the smallest quote increment used for spread/slippage sizing.
SYMBOL_SPEC = {
    ".USTECHCash": (18500.0, 0.24, 1.0, 80.0),
    ".US30Cash":   (39000.0, 0.16, 1.0, 120.0),
    ".US500Cash":  (5200.0, 0.17, 0.1, 40.0),
    ".DE40Cash":   (18200.0, 0.19, 1.0, 90.0),
    "XAUUSD":      (2350.0, 0.15, 0.01, 25.0),
    "EURUSD":      (1.0850, 0.07, 0.00001, 8.0),
    "GBPUSD":      (1.2700, 0.08, 0.00001, 10.0),
    "USDCHF":      (0.9050, 0.07, 0.00001, 9.0),
    "USDJPY":      (156.50, 0.09, 0.001, 9.0),
    "NZDUSD":      (0.6100, 0.09, 0.00001, 12.0),
    "AUDUSD":      (0.6650, 0.09, 0.00001, 10.0),
    "USDCAD":      (1.3650, 0.06, 0.00001, 11.0),
    "EURCHF":      (0.9700, 0.05, 0.00001, 10.0),
    "EURAUD":      (1.6300, 0.08, 0.00001, 16.0),
    "EURCAD":      (1.4800, 0.07, 0.00001, 15.0),
    "EURNZD":      (1.7800, 0.09, 0.00001, 20.0),
    "GBPCHF":      (1.1500, 0.07, 0.00001, 15.0),
    "GBPCAD":      (1.7300, 0.08, 0.00001, 18.0),
    "GBPNZD":      (2.0800, 0.10, 0.00001, 24.0),
    "AUDJPY":      (104.00, 0.10, 0.001, 11.0),
    "AUDNZD":      (1.0900, 0.06, 0.00001, 14.0),
    "AUDCAD":      (0.9080, 0.07, 0.00001, 13.0),
    "AUDCHF":      (0.6020, 0.07, 0.00001, 12.0),
    "CADJPY":      (114.60, 0.09, 0.001, 11.0),
    "CADCHF":      (0.6640, 0.06, 0.00001, 12.0),
    "CHFJPY":      (172.90, 0.08, 0.001, 12.0),
    "NZDJPY":      (95.50, 0.10, 0.001, 12.0),
    "NZDCAD":      (0.8330, 0.07, 0.00001, 14.0),
    # --- Crypto (real data via datasource.CryptoDataSource; higher vol) ---
    "BTCUSD":      (65000.0, 0.60, 0.1, 50.0),
    "ETHUSD":      (3500.0, 0.70, 0.01, 20.0),
    "SOLUSD":      (150.0, 0.90, 0.01, 5.0),
    "BNBUSD":      (600.0, 0.65, 0.01, 8.0),
    "XRPUSD":      (0.5500, 0.80, 0.00010, 3.0),
    "ADAUSD":      (0.4500, 0.85, 0.00010, 3.0),
    "AVAXUSD":     (35.00, 0.95, 0.01, 4.0),
    "LINKUSD":     (18.00, 0.85, 0.001, 3.0),
    "LTCUSD":      (85.00, 0.75, 0.01, 5.0),
    "DOGEUSD":     (0.1500, 1.00, 0.000010, 2.0),
}
_DEFAULT_SPEC = (100.0, 0.12, 0.01, 10.0)


class Bars:
    """A block of OHLC data plus its point/spread metadata."""
    __slots__ = ("symbol", "tf", "time", "open", "high", "low", "close",
                 "volume", "point", "spread_pts")

    def __init__(self, symbol, tf, t, o, h, l, c, v, point, spread_pts):
        self.symbol = symbol
        self.tf = tf
        self.time = t
        self.open = o
        self.high = h
        self.low = l
        self.close = c
        self.volume = v
        self.point = point
        self.spread_pts = spread_pts

    def __len__(self):
        return len(self.close)


def spec(symbol: str):
    return SYMBOL_SPEC.get(symbol, _DEFAULT_SPEC)


def _seed_for(symbol: str, tf: str, seed: int) -> int:
    # Stable per-(symbol,tf) seed — built-in hash() is per-process salted.
    sym_h = int.from_bytes(hashlib.blake2b(f"{symbol}|{tf}".encode(), digest_size=4).digest(), "big")
    return (sym_h % 1_000_000) ^ (seed * 2654435761 & 0xFFFFFFFF)


def _synth(symbol: str, tf: str, n_bars: int, seed: int) -> Bars:
    base, ann_vol, point, spread = spec(symbol)
    rng = np.random.default_rng(_seed_for(symbol, tf, seed))
    minutes = TF_MINUTES.get(tf, 60)
    bars_per_year = 252 * 24 * 60 / minutes
    bar_vol = ann_vol / np.sqrt(bars_per_year)

    # regime-switching drift & vol multiplier (trend / range / shock)
    regimes = np.array([
        (0.6,  1.00),   # ranging
        (1.7,  1.12),   # trending up
        (-1.5, 1.12),   # trending down
        (0.1,  2.05),   # volatile / shock
    ])
    reg = 0
    drift = np.empty(n_bars)
    volmul = np.empty(n_bars)
    switch_p = 0.011
    for i in range(n_bars):
        if rng.random() < switch_p:
            reg = int(rng.integers(0, len(regimes)))
        drift[i] = regimes[reg, 0] * bar_vol / 8.0
        volmul[i] = regimes[reg, 1]

    # intraday seasonality (higher vol around session opens)
    idx = np.arange(n_bars)
    minute_of_day = (idx * minutes) % (24 * 60)
    hour = minute_of_day / 60.0
    seasonal = (0.75
                + 0.55 * np.exp(-((hour - 9) ** 2) / 8.0)    # London/NY am
                + 0.45 * np.exp(-((hour - 15) ** 2) / 10.0)  # NY pm
                + 0.20 * np.exp(-((hour - 1) ** 2) / 6.0))   # Asia

    shocks = rng.standard_t(df=4, size=n_bars) * bar_vol
    steps = drift + shocks * volmul * seasonal
    log_price = np.cumsum(steps) + np.log(base)
    close = np.exp(log_price)

    # build OHLC around the close path
    open_ = np.empty(n_bars)
    open_[0] = base
    open_[1:] = close[:-1]
    intrabar = np.abs(shocks) * volmul * seasonal * close * 0.9 + point * spread
    up = rng.random(n_bars) < 0.5
    high = np.maximum(open_, close) + intrabar * rng.uniform(0.2, 1.0, n_bars)
    low = np.minimum(open_, close) - intrabar * rng.uniform(0.2, 1.0, n_bars)
    high = np.maximum.reduce([high, open_, close])
    low = np.minimum.reduce([low, open_, close])
    volume = (1000 + 4000 * seasonal * (1 + np.abs(shocks) / (bar_vol + 1e-9))).astype(float)
    t = idx.astype(float) * minutes * 60.0
    return Bars(symbol, tf, t, open_, high, low, close, volume, point, spread)


def _csv_is_stale(path: str, tf: str) -> bool:
    """One bar-width of tolerance. Past that the newest bar is no longer the
    current one, and anything derived from it is describing a market that has
    moved on."""
    try:
        return (time.time() - os.path.getmtime(path)) > TF_MINUTES.get(tf, 60) * 60.0
    except OSError:
        return True


def _load_csv(symbol: str, tf: str, allow_stale: bool = False) -> Bars | None:
    path = _native_path(symbol, tf)
    if not os.path.exists(path):
        return None
    if not allow_stale and _csv_is_stale(path, tf):
        return None          # caller refetches, then falls back to us on failure
    try:
        raw = np.genfromtxt(path, delimiter=",", names=True, dtype=None, encoding="utf-8")
        cols = {name.lower(): name for name in raw.dtype.names}
        o = raw[cols["open"]].astype(float)
        h = raw[cols["high"]].astype(float)
        l = raw[cols["low"]].astype(float)
        c = raw[cols["close"]].astype(float)
        v = raw[cols["volume"]].astype(float) if "volume" in cols else np.ones_like(c)
        # Real epoch when the file carries one. This loader had its own copy of
        # the synthetic-index bug: rebuilding t as arange() throws away when each
        # bar actually happened, which makes "has a newer bar arrived?" — the
        # question paper settlement is built on — unanswerable.
        t = None
        if "time" in cols:
            try:
                raw_t = np.atleast_1d(raw[cols["time"]].astype(float))
                if len(raw_t) == len(c) and float(np.nanmax(raw_t)) > 1e8:
                    t = raw_t
            except Exception:
                t = None
        if t is None:
            t = np.arange(len(c), dtype=float) * TF_MINUTES.get(tf, 60) * 60.0
        _, _, point, spread = spec(symbol)
        return Bars(symbol, tf, t, o, h, l, c, v, point, spread)
    except Exception:
        return None


# which finer real timeframe a missing timeframe is aggregated from.
# only integer-divisible steps: M30<-M15 (x2), H2<-H1 (x2), H4<-H1 (x4).
_RESAMPLE_FROM = {"M30": "M15", "H2": "H1", "H4": "H1"}


def _native_path(symbol: str, tf: str) -> str:
    """The path actually used: a refreshed file wins, otherwise the bundled one.
    Returns the writable location when neither exists yet."""
    for p in _csv_candidates(symbol, tf):
        if os.path.exists(p):
            return p
    return os.path.join(DATA_DIR, f"{symbol.lstrip('.')}_{tf}.csv")


def _has_native(symbol: str, tf: str) -> bool:
    return os.path.exists(_native_path(symbol, tf))


def _aggregate(src: Bars, symbol: str, tf: str, factor: int) -> Bars | None:
    """Aggregate `factor` consecutive source bars into one destination bar.

    Groups are aligned to the END of the series so the most recent bar stays
    the latest; the oldest incomplete remainder is dropped. Returns None if
    there is not even one full group.
    """
    n_src = len(src.close)
    n_out = n_src // factor
    if n_out < 1:
        return None
    start = n_src - n_out * factor  # drop oldest partial group
    def _blk(a):
        return a[start:].reshape(n_out, factor)
    o = _blk(src.open)[:, 0]
    h = _blk(src.high).max(axis=1)
    l = _blk(src.low).min(axis=1)
    c = _blk(src.close)[:, -1]
    v = _blk(src.volume).sum(axis=1)
    t = np.arange(n_out, dtype=float) * TF_MINUTES.get(tf, 60) * 60.0
    _, _, point, spread = spec(symbol)
    return Bars(symbol, tf, t, o, h, l, c, v, point, spread)


def _resample(symbol: str, tf: str) -> Bars | None:
    """Build real bars for `tf` by aggregating up from a finer native CSV."""
    src_tf = _RESAMPLE_FROM.get(tf)
    if src_tf is None:
        return None
    src = _load_csv(symbol, src_tf)
    if src is None or len(src) < 2:
        return None
    factor = TF_MINUTES[tf] // TF_MINUTES[src_tf]
    if factor < 2:
        return None
    try:
        return _aggregate(src, symbol, tf, factor)
    except Exception:
        return None


def _pad_front(real: Bars, symbol: str, tf: str, n_bars: int, seed: int) -> Bars:
    """Prepend synthetic bars so the block reaches n_bars, keeping the real
    tail. The synthetic pad is shifted so its last close joins the first real
    open continuously; the recent (real) bars are untouched."""
    need = n_bars - len(real)
    if need <= 0:
        return real
    pad = _synth(symbol, tf, need, seed)
    offset = float(real.open[0]) - float(pad.close[-1])
    o = np.concatenate([pad.open + offset, real.open])
    h = np.concatenate([pad.high + offset, real.high])
    l = np.concatenate([pad.low + offset, real.low])
    c = np.concatenate([pad.close + offset, real.close])
    v = np.concatenate([pad.volume, real.volume])
    t = np.arange(len(c), dtype=float) * TF_MINUTES.get(tf, 60) * 60.0
    return Bars(symbol, tf, t, o, h, l, c, v, real.point, real.spread_pts)


# per-process guard: (symbol, tf) we have already attempted a live fetch for,
# so a rate-limited / blocked symbol is tried at most once per run and never
# re-hammers Yahoo on every get_bars() call.
_FETCH_TRIED: set[tuple[str, str]] = set()


def _bars_from_ohlcv(symbol: str, tf: str, d) -> Bars:
    """Wrap a datasource.OHLCV block in a Bars with this symbol's point/spread."""
    c = np.asarray(d.close, dtype=float)
    o = np.asarray(d.open, dtype=float)
    h = np.asarray(d.high, dtype=float)
    l = np.asarray(d.low, dtype=float)
    v = np.asarray(d.volume, dtype=float)
    t = np.arange(len(c), dtype=float) * TF_MINUTES.get(tf, 60) * 60.0
    _, _, point, spread = spec(symbol)
    return Bars(symbol, tf, t, o, h, l, c, v, point, spread)


def _fetch_live(symbol: str, tf: str) -> Bars | None:
    """Try a real live fetch via the selected DataSource, which also caches the
    result to a native CSV so subsequent runs skip the network. Attempted at
    most once per (symbol, tf) per process. Never raises: any failure returns
    None so the caller degrades to resample/synthetic."""
    key = (symbol, tf)
    if key in _FETCH_TRIED:
        # already tried this run; if the fetch had succeeded a CSV now exists.
        return _load_csv(symbol, tf)
    _FETCH_TRIED.add(key)
    try:
        from . import datasource
        d = datasource.source_for(symbol).get_ohlcv(symbol, tf)  # crypto-aware routing
    except Exception:
        return None
    if d is None or len(d) == 0:
        return None
    return _bars_from_ohlcv(symbol, tf, d)


def data_source(symbol: str, tf: str) -> str:
    """Classify where bars for (symbol, tf) come from, without loading them:
    "csv" (native real), "resampled:<src_tf>" (aggregated real), or
    "synthetic". Mirrors the selection logic in get_bars().

    Note: a symbol with no local CSV reports "synthetic" here UNTIL get_bars()
    has actually fetched-and-cached it (fetching is lazy, never done from this
    pure classifier). Once cached, _has_native() is true and this reports "csv"
    — so a fetched-then-cached symbol correctly reads as real."""
    if _has_native(symbol, tf):
        return "csv"
    src_tf = _RESAMPLE_FROM.get(tf)
    if src_tf and _has_native(symbol, src_tf):
        return f"resampled:{src_tf}"
    return "synthetic"


def _discover_symbols() -> list[str]:
    """Symbols that have at least one native CSV in the data dir."""
    out = set()
    try:
        listing = set()
        for d in ({DATA_DIR, _BUNDLED_DATA}):
            try:
                listing.update(os.listdir(d))
            except Exception:
                pass
        for fn in listing:
            if fn.endswith(".csv") and "_" in fn:
                out.add(fn.rsplit("_", 1)[0])
    except OSError:
        pass
    return sorted(out)


def coverage(symbols: list[str] | None = None,
             tfs: list[str] | None = None) -> dict[str, dict[str, str]]:
    """Per symbol/tf map of data_source() -> real / resampled / synthetic.
    Handy for a DIAG view. Defaults to symbols found on disk and all known
    timeframes."""
    syms = symbols or _discover_symbols()
    tf_list = tfs or list(TF_MINUTES.keys())
    return {s: {tf: data_source(s, tf) for tf in tf_list} for s in syms}


# (cached_at, bars) — the timestamp is what makes expiry possible.
_CACHE: dict[tuple, tuple] = {}


def get_bars(symbol: str, tf: str, n_bars: int = 6000, seed: int = 20260718) -> Bars:
    """Return cached OHLC for (symbol, tf).

    Source preference:
      1. native cached CSV (real, on disk)
      2. live fetch via the selected DataSource (real) — then cached to CSV, so
         a symbol with NO local CSV now pulls real data instead of jumping
         straight to synthetic. Tried at most once per (symbol, tf) per process.
      3. real bars resampled up from a finer real CSV
      4. synthetic (deterministic given seed) — last resort only.

    A real block shorter than n_bars is front-padded with synthetic bars so the
    engine never gets fewer bars than it asked for. The live fetch never raises:
    a rate-limit / blocked-IP / unknown-symbol failure falls through to
    resample and then synthetic, so a campaign can't be crashed by the network.
    """
    key = (symbol, tf, n_bars, seed)
    hit = _CACHE.get(key)
    if hit is not None:
        cached_at, bars = hit
        if time.time() - cached_at < TF_MINUTES.get(tf, 60) * 60.0:
            return bars
        _CACHE.pop(key, None)
    bars = _load_csv(symbol, tf)          # native real (cached CSV, if current)
    if bars is None:
        bars = _fetch_live(symbol, tf)    # real, live fetch (then cached)
    if bars is None:
        # The refetch failed — stale real bars still beat synthetic ones, as long
        # as whoever reads them can see how old they are.
        bars = _load_csv(symbol, tf, allow_stale=True)
    if bars is None:
        bars = _resample(symbol, tf)      # real, aggregated from finer CSV
    if bars is None:
        bars = _synth(symbol, tf, n_bars, seed)
    elif len(bars) < n_bars:              # real but short -> pad older front
        bars = _pad_front(bars, symbol, tf, n_bars, seed)
    _CACHE[key] = (time.time(), bars)
    return bars


def bars_for_history_depth(depth: str) -> int:
    """Map the CONTROL 'history_depth' label to a bar count."""
    d = (depth or "").lower()
    if "full" in d:
        return 9000
    if "deep" in d:
        return 7500
    if "focused" in d:
        return 6000
    if "quick" in d or "fast" in d:
        return 3500
    return 6000
