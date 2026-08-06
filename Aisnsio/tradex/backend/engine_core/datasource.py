"""
datasource.py — pluggable REAL-data layer for the engine.

A `DataSource` knows how to fetch OHLCV history for an engine symbol/timeframe
and (for the offline source) cache it to disk in the exact CSV format
`market.py` already reads (``SYMBOL_TF.csv`` with columns
time,open,high,low,close,volume). This is what lets the genetic engine optimize
on real data for ANY configured symbol instead of only the pre-baked CSVs.

Two concrete sources ship here:

  * ``MT5DataSource``   — live history from a running MetaTrader 5 terminal, IF
                          the ``MetaTrader5`` package imports AND ``initialize()``
                          succeeds against a REAL (non-MetaQuotes-demo) terminal.
                          Windows-only; ``available()`` is False everywhere else.
  * ``OfflineDataSource`` — free historical data via **yfinance** (imported
                          lazily), mapping engine symbols to Yahoo tickers. It
                          caches every download so re-runs are instant and
                          offline-repeatable. Always ``available()``.

``select_source()`` returns MT5 if it is usable, otherwise the offline source,
and caches that choice.

HARD RULES honoured here:
  * No network or heavy dep touched at import time. ``yfinance`` /
    ``MetaTrader5`` are imported lazily inside methods, so this module imports
    fine with neither installed and no network.
  * A fetch that fails (rate-limit, datacenter-IP block, unknown symbol,
    missing dep) returns None — it never raises out of a fetch, so a campaign
    can fall back to resample/synthetic instead of crashing.
"""
from __future__ import annotations

import csv
import time
import os
from dataclasses import dataclass

import numpy as np

_BUNDLED_DATA = os.path.join(os.path.dirname(__file__), "data")
# Refreshed price CSVs must outlive a rebuild, or every deploy silently reverts
# the analysis to the snapshot baked into the image. When persistent storage is
# attached they are written there instead; the bundled files remain the fallback
# for anything not yet refreshed.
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

# minutes per engine timeframe (mirrors market.TF_MINUTES; kept local so this
# module has no import-time dependency on market and no circular import).
_TF_MINUTES = {"M5": 5, "M15": 15, "M30": 30, "H1": 60, "H2": 120, "H4": 240}


# --------------------------------------------------------------------------- #
# engine symbol -> Yahoo Finance ticker.
#
# FX majors/crosses use the "<PAIR>=X" convention, except USD-base pairs which
# Yahoo quotes as "<QUOTE>=X" (e.g. USDJPY -> "JPY=X"). Metals map to the front
# future, and the CFD index symbols (.US500Cash etc.) map to the nearest Yahoo
# index. Keys are stored WITHOUT the leading '.' so both ".US500Cash" and
# "US500Cash" resolve (lookups normalise via lstrip('.')).
# --------------------------------------------------------------------------- #
YF_TICKER = {
    # metals
    "XAUUSD": "GC=F",
    # USD-base majors (Yahoo uses the quote currency only)
    "USDJPY": "JPY=X",
    "USDCHF": "CHF=X",
    "USDCAD": "CAD=X",
    # non-USD-base majors
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "AUDUSD": "AUDUSD=X",
    "NZDUSD": "NZDUSD=X",
    # EUR crosses
    "EURCHF": "EURCHF=X",
    "EURAUD": "EURAUD=X",
    "EURCAD": "EURCAD=X",
    "EURNZD": "EURNZD=X",
    # GBP crosses
    "GBPCHF": "GBPCHF=X",
    "GBPCAD": "GBPCAD=X",
    "GBPNZD": "GBPNZD=X",
    # JPY crosses
    "AUDJPY": "AUDJPY=X",
    "CADJPY": "CADJPY=X",
    "CHFJPY": "CHFJPY=X",
    "NZDJPY": "NZDJPY=X",
    # AUD/CAD/NZD crosses
    "AUDNZD": "AUDNZD=X",
    "AUDCAD": "AUDCAD=X",
    "AUDCHF": "AUDCHF=X",
    "CADCHF": "CADCHF=X",
    "NZDCAD": "NZDCAD=X",
    # indices (CFD symbol -> nearest Yahoo index)
    "USTECHCash": "^NDX",
    "US30Cash": "^DJI",
    "US500Cash": "^GSPC",
    "DE40Cash": "^GDAXI",
}


def yahoo_ticker(symbol: str) -> str | None:
    """Yahoo ticker for an engine symbol, or None if unmapped."""
    return YF_TICKER.get(symbol.lstrip("."))


# engine timeframe -> (yfinance interval, period). Yahoo caps intraday history:
# ~730d for 1h, ~60d for the finer intervals. Coarser engine timeframes
# (M30/H2/H4) have no native Yahoo interval and are intentionally absent — the
# caller resamples those up from a fetched H1/M15 CSV instead.
_YF_TF = {
    "M5": ("5m", "60d"),
    "M15": ("15m", "60d"),
    "H1": ("1h", "730d"),
}


@dataclass
class OHLCV:
    """A block of real OHLCV as parallel numpy arrays."""
    time: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray

    def __len__(self) -> int:
        return len(self.close)


def cache_path(symbol: str, tf: str) -> str:
    """Where a fetched (symbol, tf) is cached — the exact name market.py reads."""
    return os.path.join(DATA_DIR, f"{symbol.lstrip('.')}_{tf}.csv")


def _write_csv(symbol: str, tf: str, rows: list[tuple]) -> str | None:
    """Write rows as market-format CSV. Returns path or None.

    Accepts either (o,h,l,c,v) or (ts,o,h,l,c,v). The timestamp is written when
    it is there: it used to be replaced with the row index, which meant the real
    bar time was destroyed at write time and nothing downstream could ever say
    how old the data was or line a level up with a chart."""
    if not rows:
        return None
    path = cache_path(symbol, tf)
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["time", "open", "high", "low", "close", "volume"])
            for i, row in enumerate(rows):
                if len(row) >= 6:
                    ts, o, h, l, c, v = row[0], row[1], row[2], row[3], row[4], row[5]
                else:
                    o, h, l, c, v = row
                    ts = i
                w.writerow([ts, o, h, l, c, v])
    except OSError:
        return None
    return path


def cache_age_seconds(path: str) -> float:
    """How long ago the cache file was written, or inf if it is not there."""
    try:
        return max(0.0, time.time() - os.path.getmtime(path))
    except OSError:
        return float("inf")


def _cache_is_stale(path: str, tf: str) -> bool:
    """One bar-width of tolerance: an H1 cache is good for an hour, an M15 for
    fifteen minutes. Past that the newest bar is no longer the current one and
    any level drawn from it sits at a price the market has left."""
    return cache_age_seconds(path) > _TF_MINUTES.get(tf, 60) * 60.0


def _read_ohlcv_csv(path: str, tf: str) -> OHLCV | None:
    """Read a market-format CSV back into an OHLCV block."""
    try:
        raw = np.genfromtxt(path, delimiter=",", names=True, dtype=None,
                            encoding="utf-8")
        cols = {name.lower(): name for name in raw.dtype.names}
        c = np.atleast_1d(raw[cols["close"]].astype(float))
        o = np.atleast_1d(raw[cols["open"]].astype(float))
        h = np.atleast_1d(raw[cols["high"]].astype(float))
        l = np.atleast_1d(raw[cols["low"]].astype(float))
        v = (np.atleast_1d(raw[cols["volume"]].astype(float))
             if "volume" in cols else np.ones_like(c))
        # A real epoch is kept; an old index-based file still resolves to the
        # synthetic spacing it was written with, so old caches keep working.
        t = None
        if "time" in cols:
            try:
                raw_t = np.atleast_1d(raw[cols["time"]].astype(float))
                if len(raw_t) == len(c) and float(np.nanmax(raw_t)) > 1e8:
                    t = raw_t
            except Exception:
                t = None
        if t is None:
            t = np.arange(len(c), dtype=float) * _TF_MINUTES.get(tf, 60) * 60.0
        return OHLCV(t, o, h, l, c, v)
    except Exception:
        return None


class DataSource:
    """Abstract real-data source."""

    name = "abstract"

    def available(self) -> bool:
        raise NotImplementedError

    def get_ohlcv(self, symbol: str, tf: str, n_bars: int | None = None) -> OHLCV | None:
        """Return real OHLCV for (symbol, tf), or None if it can't be fetched.
        Must never raise: a failure falls back to None so the caller can degrade
        gracefully to resample/synthetic."""
        raise NotImplementedError


class OfflineDataSource(DataSource):
    """Free historical data via yfinance, cached to disk. Always available:
    when a fetch can't be made (no yfinance, no network, blocked IP, unknown
    symbol) it simply returns None and the caller degrades gracefully."""

    name = "offline-yfinance"

    def available(self) -> bool:
        return True

    def _fetch_rows(self, symbol: str, tf: str) -> list[tuple] | None:
        """Download rows from Yahoo. Lazy import; returns None on any failure."""
        ticker = yahoo_ticker(symbol)
        tf_spec = _YF_TF.get(tf)
        if ticker is None or tf_spec is None:
            return None
        interval, period = tf_spec
        try:
            import yfinance as yf  # lazy: optional dep, never required at import
        except Exception:
            return None
        try:
            df = yf.download(ticker, interval=interval, period=period,
                            progress=False, auto_adjust=False)
        except Exception:
            return None
        if df is None or len(df) == 0:
            return None

        def _col(row, field):
            """One float for `field`, whatever column shape yfinance returned.

            With a single ticker yfinance gives MultiIndex columns, so row[field]
            succeeds but yields a one-element Series rather than a number. The
            old version only tried the (field, ticker) key when row[field]
            *raised* — which it never did — so float(Series) failed, every field
            came back None, every row was skipped, and the fetch silently
            produced nothing. Prices then never refreshed at all."""
            for key in (field, (field, ticker)):
                try:
                    val = row[key]
                except Exception:
                    continue
                # A one-element Series is the MultiIndex case; unwrap it.
                if hasattr(val, "iloc"):
                    if len(val) != 1:
                        continue
                    val = val.iloc[0]
                try:
                    f = float(val)
                except (TypeError, ValueError):
                    continue
                return None if f != f else f          # drop NaN
            return None

        rows: list[tuple] = []
        try:
            idx = df.index
            for i in range(len(df)):
                row = df.iloc[i]
                o = _col(row, "Open"); h = _col(row, "High")
                l = _col(row, "Low");  c = _col(row, "Close")
                v = _col(row, "Volume")
                if None in (o, h, l, c):
                    continue
                try:
                    ts = float(idx[i].timestamp())
                except Exception:
                    ts = float(i)
                rows.append((ts, o, h, l, c, 0 if v is None else v))
        except Exception:
            return None
        return rows or None

    def fetch_to_csv(self, symbol: str, tf: str) -> str | None:
        """Force a fresh download and (re)write the cache CSV. Returns path or
        None. Used by datafeed.refresh() for a manual top-up."""
        rows = self._fetch_rows(symbol, tf)
        if not rows:
            return None
        return _write_csv(symbol, tf, rows)

    def get_ohlcv(self, symbol: str, tf: str, n_bars: int | None = None) -> OHLCV | None:
        # Cache-first, but only while the cache is still current. It used to be
        # cache-forever: once a file existed it was never refetched, so prices
        # drifted from the live chart indefinitely and every level the analysis
        # produced pointed at a market that had moved on.
        path = cache_path(symbol, tf)
        if os.path.exists(path) and not _cache_is_stale(path, tf):
            cached = _read_ohlcv_csv(path, tf)
            if cached is not None and len(cached):
                return cached
        fresh = self.fetch_to_csv(symbol, tf)
        if fresh:
            out = _read_ohlcv_csv(fresh, tf)
            if out is not None and len(out):
                return out
        # A failed refresh must not lose the data we already had — stale bars
        # beat no bars, and the caller reports the age.
        if os.path.exists(path):
            return _read_ohlcv_csv(path, tf)
        return None


class MT5DataSource(DataSource):
    """Live history from a running MetaTrader 5 terminal. Only usable on
    Windows with the terminal open and logged into a REAL (non MetaQuotes-demo)
    account. Guarded end-to-end: import, initialize, and account checks all fail
    closed to available()=False rather than raising."""

    name = "mt5"

    # engine tf -> MT5 timeframe attribute name (resolved lazily).
    _TF_ATTR = {
        "M5": "TIMEFRAME_M5",
        "M15": "TIMEFRAME_M15",
        "M30": "TIMEFRAME_M30",
        "H1": "TIMEFRAME_H1",
        "H2": "TIMEFRAME_H2",
        "H4": "TIMEFRAME_H4",
    }

    def __init__(self) -> None:
        self._checked = False
        self._ok = False

    def _mt5(self):
        try:
            import MetaTrader5 as mt5  # noqa: N813  (lazy, Windows-only)
            return mt5
        except Exception:
            return None

    def available(self) -> bool:
        if self._checked:
            return self._ok
        self._checked = True
        mt5 = self._mt5()
        if mt5 is None:
            self._ok = False
            return False
        try:
            if not mt5.initialize():
                self._ok = False
                return False
            # Never attach to the throwaway MetaQuotes demo — we want the user's
            # real broker terminal, whose history reflects real spreads/prices.
            info = mt5.account_info()
            server = (getattr(info, "server", "") or "") if info else ""
            if "metaquotes" in server.lower():
                self._ok = False
                return False
            self._ok = True
        except Exception:
            self._ok = False
        return self._ok

    def get_ohlcv(self, symbol: str, tf: str, n_bars: int | None = None) -> OHLCV | None:
        if not self.available():
            return None
        mt5 = self._mt5()
        if mt5 is None:
            return None
        attr = self._TF_ATTR.get(tf)
        if attr is None:
            return None
        try:
            mt5_tf = getattr(mt5, attr)
            count = int(n_bars) if n_bars else 6000
            # MT5 symbol names carry no leading dot in the standard set.
            rates = mt5.copy_rates_from_pos(symbol.lstrip("."), mt5_tf, 0, count)
            if rates is None or len(rates) == 0:
                return None
            rows = [(float(r["open"]), float(r["high"]), float(r["low"]),
                     float(r["close"]),
                     float(r["tick_volume"]) if "tick_volume" in r.dtype.names else 0.0)
                    for r in rates]
        except Exception:
            return None
        path = _write_csv(symbol, tf, rows)  # cache for offline re-runs
        if not path:
            # even if caching failed, return the data we already have in memory
            arr = np.array(rows, dtype=float)
            if len(arr) == 0:
                return None
            t = np.arange(len(arr), dtype=float) * _TF_MINUTES.get(tf, 60) * 60.0
            return OHLCV(t, arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3], arr[:, 4])
        return _read_ohlcv_csv(path, tf)


class CryptoDataSource(DataSource):
    """Real crypto OHLCV from public exchange APIs (no key, market data only).
    Tries Binance (global; falls back to Binance.US), then Coinbase (works from
    US IPs) — so it fetches from HF (US) and residential alike. Caches to CSV."""

    name = "crypto"

    # engine symbol -> (binance symbol, coinbase product)
    _MAP = {
        "BTCUSD": ("BTCUSDT", "BTC-USD"), "ETHUSD": ("ETHUSDT", "ETH-USD"),
        "SOLUSD": ("SOLUSDT", "SOL-USD"), "XRPUSD": ("XRPUSDT", "XRP-USD"),
        "DOGEUSD": ("DOGEUSDT", "DOGE-USD"), "BNBUSD": ("BNBUSDT", None),
        "ADAUSD": ("ADAUSDT", "ADA-USD"), "AVAXUSD": ("AVAXUSDT", "AVAX-USD"),
        "LINKUSD": ("LINKUSDT", "LINK-USD"), "LTCUSD": ("LTCUSDT", "LTC-USD"),
    }
    _BINANCE_INT = {"M5": "5m", "M15": "15m", "M30": "30m", "H1": "1h", "H2": "2h", "H4": "4h"}
    _CB_GRAN = {"M5": 300, "M15": 900, "H1": 3600}  # coinbase supported; others resample from these

    def available(self) -> bool:
        return True

    @staticmethod
    def _json(url: str, timeout: int = 20):
        import urllib.request
        import json as _json
        req = urllib.request.Request(url, headers={"User-Agent": "TradeX/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return _json.loads(r.read())

    def _binance(self, sym: str, tf: str):
        interval = self._BINANCE_INT.get(tf)
        if not interval:
            return None
        for host in ("https://api.binance.com", "https://api.binance.us"):
            try:
                data = self._json(f"{host}/api/v3/klines?symbol={sym}&interval={interval}&limit=1000")
                rows = [(float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])) for k in data]
                if rows:
                    return rows
            except Exception:
                continue
        return None

    def _coinbase(self, product: str, tf: str):
        gran = self._CB_GRAN.get(tf)
        if not gran or not product:
            return None
        try:
            data = self._json(f"https://api.exchange.coinbase.com/products/{product}/candles?granularity={gran}")
            data = sorted(data, key=lambda x: x[0])  # oldest-first; API returns [time,low,high,open,close,volume]
            rows = [(float(c[3]), float(c[2]), float(c[1]), float(c[4]), float(c[5])) for c in data]
            return rows or None
        except Exception:
            return None

    def fetch_to_csv(self, symbol: str, tf: str) -> str | None:
        m = self._MAP.get(symbol.lstrip("."))
        if not m:
            return None
        bsym, cbprod = m
        rows = self._binance(bsym, tf) or (self._coinbase(cbprod, tf) if cbprod else None)
        if not rows:
            return None
        return _write_csv(symbol, tf, rows)

    def get_ohlcv(self, symbol: str, tf: str, n_bars: int | None = None) -> OHLCV | None:
        path = cache_path(symbol, tf)
        if os.path.exists(path):
            cached = _read_ohlcv_csv(path, tf)
            if cached is not None and len(cached):
                return cached
        path = self.fetch_to_csv(symbol, tf)
        if not path:
            return None
        return _read_ohlcv_csv(path, tf)


def is_crypto(symbol: str) -> bool:
    return symbol.lstrip(".") in CryptoDataSource._MAP


_SELECTED: DataSource | None = None
_CRYPTO: DataSource | None = None


def select_source() -> DataSource:
    """Return the best available real-data source (MT5 if usable, else the
    offline yfinance source). The choice is cached for the process."""
    global _SELECTED
    if _SELECTED is not None:
        return _SELECTED
    mt5 = MT5DataSource()
    _SELECTED = mt5 if mt5.available() else OfflineDataSource()
    return _SELECTED


def source_for(symbol: str) -> DataSource:
    """Crypto symbols -> the crypto exchange source; everything else -> select_source()."""
    global _CRYPTO
    if is_crypto(symbol):
        if _CRYPTO is None:
            _CRYPTO = CryptoDataSource()
        return _CRYPTO
    return select_source()
