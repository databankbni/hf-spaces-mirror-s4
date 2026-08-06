"""
datafeed.py — OPTIONAL manual refresh of the real-data CSVs used by market.py.

This is a thin, network-guarded convenience wrapper around
``datasource.OfflineDataSource``. It is NOT imported or called on boot: engine
boot stays fast and fully offline. Nothing here runs unless you explicitly call
``refresh(...)``. The heavy/optional dep (yfinance) is imported lazily deep
inside the data source, so importing this module never requires it and never
touches the network.

Usage (manual, when you actually want fresh history)::

    from engine_core import datafeed
    datafeed.refresh("EURUSD", "H1")     # writes engine_core/data/EURUSD_H1.csv
    datafeed.refresh_all()               # best-effort over the mapped symbols

market.py then picks the new CSV up automatically (native CSV -> live fetch ->
resampled -> synthetic). Only H1/M15 are worth fetching; market.py aggregates
the coarser timeframes (M30/H2/H4) from them.

The engine ALSO fetches lazily on its own now (see market.get_bars): a symbol
with no local CSV triggers a real fetch+cache on first request. This module is
just the manual/batch entrypoint that forces a fresh pull.
"""
from __future__ import annotations

import os

from . import datasource
from .datasource import DATA_DIR, YF_TICKER as _YF_TICKER  # re-exported for compat


def _csv_path(symbol: str, tf: str) -> str:
    return datasource.cache_path(symbol, tf)


def refresh(symbol: str, tf: str) -> str | None:
    """Force a fresh OHLC download for (symbol, tf) and write it as SYMBOL_TF.csv
    in the format market.py expects (time,open,high,low,close,volume). Returns
    the written path, or None if the symbol/tf is unmapped or the fetch failed.

    Network + yfinance are only touched here (lazily, inside the data source).
    Never call this on boot."""
    return datasource.OfflineDataSource().fetch_to_csv(symbol, tf)


def refresh_all(tfs: tuple[str, ...] = ("H1", "M15")) -> dict[str, str | None]:
    """Best-effort refresh of every mapped symbol for the given timeframes.
    Manual only. Returns {"SYMBOL_TF": path_or_None}."""
    src = datasource.OfflineDataSource()
    out: dict[str, str | None] = {}
    for symbol in _YF_TICKER:
        for tf in tfs:
            out[f"{symbol}_{tf}"] = src.fetch_to_csv(symbol, tf)
    return out
