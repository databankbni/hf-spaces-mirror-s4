"""
mt5_bridge.py — desktop MetaTrader 5 bridge for the trading engine.

Lets a Windows desktop user wire their *local* MT5 terminal into the FastAPI
app so they can:
  * connect to their broker's running terminal (never the MetaQuotes demo),
  * list the broker's tradeable symbols,
  * pull real OHLCV history straight into the engine's data dir (the exact CSV
    format `engine_core/market.py` reads), so the genetic engine trains on the
    user's real broker prices, and
  * export a vaulted strategy as a compiled-ready `.mq5` Expert Advisor, copied
    into the terminal's MQL5/Experts folder when connected (offline copy always
    written too).

HARD RULE honoured here: the `MetaTrader5` package is Windows-only and needs a
running terminal. It is NEVER imported at module top — always lazily inside a
function. On a machine without it (this build box, any Mac/Linux server) every
route returns a clean JSON message instead of crashing, so the module imports
and the API stays up regardless of platform.

Reuse, not duplication:
  * `engine_core.datasource` — TF mapping, MetaQuotes-demo refusal, and the
    market-format CSV writer (`_write_csv`, `cache_path`) live there already.
  * `engine_core.mt5export`  — turns a genome/vault entry into `.mq5` source.
  * `engine_core.vault.Vault` — looks up a vaulted strategy by id for export.
"""
from __future__ import annotations

import os
import shutil
from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel

# ---- engine imports (guarded so the router still loads if the engine tree is
# ---- missing/broken; those routes then report the import error cleanly). None
# ---- of these pull in MetaTrader5 at import time. --------------------------- #
try:
    from engine_core import datasource as _ds
    from engine_core import mt5export as _mt5export
    _ENGINE_ERR: Optional[str] = None
except Exception as _e:  # pragma: no cover - only if engine tree is absent
    _ds = None            # type: ignore[assignment]
    _mt5export = None      # type: ignore[assignment]
    _ENGINE_ERR = f"engine_core unavailable: {_e}"

try:
    from engine_core.vault import Vault
except Exception:          # pragma: no cover
    Vault = None           # type: ignore[assignment]


# Message shown whenever MetaTrader5 can't be used on this machine.
_NO_MT5 = ("MT5 not available on this machine — use the desktop app on Windows "
           "with MT5 running.")

# engine timeframe -> MetaTrader5 timeframe attribute name. Reused from the
# datasource's MT5 source so there is a single source of truth; falls back to a
# local copy if the engine tree failed to import.
TF_MAP: Dict[str, str] = (
    dict(_ds.MT5DataSource._TF_ATTR) if _ds is not None else {
        "M5": "TIMEFRAME_M5", "M15": "TIMEFRAME_M15", "M30": "TIMEFRAME_M30",
        "H1": "TIMEFRAME_H1", "H2": "TIMEFRAME_H2", "H4": "TIMEFRAME_H4",
    }
)

_SYMBOL_CAP = 1000  # never dump more than this many symbol names in one response


# --------------------------------------------------------------------------- #
# lazy MetaTrader5 access + info extraction (no passwords ever leave here)
# --------------------------------------------------------------------------- #
def _import_mt5():
    """Import MetaTrader5 lazily. Returns (module, None) or (None, reason)."""
    try:
        import MetaTrader5 as mt5  # noqa: N813  (Windows-only, lazy on purpose)
        return mt5, None
    except Exception as e:
        return None, f"{_NO_MT5} ({e.__class__.__name__}: {e})"


def _initialize(mt5, connect_kwargs: Optional[dict] = None):
    """Call mt5.initialize(); return (ok, error_str_or_None). Never raises."""
    try:
        ok = mt5.initialize(**connect_kwargs) if connect_kwargs else mt5.initialize()
    except Exception as e:
        return False, f"initialize() raised: {e}"
    if ok:
        return True, None
    try:
        code, msg = mt5.last_error()
    except Exception:
        code, msg = "?", "unknown"
    return False, f"initialize() failed ({code}): {msg}"


def _terminal_dict(mt5) -> Optional[dict]:
    try:
        ti = mt5.terminal_info()
    except Exception:
        return None
    if ti is None:
        return None
    return {
        "company": getattr(ti, "company", None),
        "name": getattr(ti, "name", None),
        "path": getattr(ti, "path", None),
        "data_path": getattr(ti, "data_path", None),
        "connected": bool(getattr(ti, "connected", False)),
        "trade_allowed": bool(getattr(ti, "trade_allowed", False)),
    }


def _account_dict(mt5) -> Optional[dict]:
    # Deliberately omits any credential — no password/investor fields exist on
    # account_info() and none are added here.
    try:
        ai = mt5.account_info()
    except Exception:
        return None
    if ai is None:
        return None
    return {
        "login": getattr(ai, "login", None),
        "name": getattr(ai, "name", None),
        "server": getattr(ai, "server", None),
        "company": getattr(ai, "company", None),
        "currency": getattr(ai, "currency", None),
        "balance": getattr(ai, "balance", None),
        "equity": getattr(ai, "equity", None),
        "leverage": getattr(ai, "leverage", None),
    }


def _status(connect_kwargs: Optional[dict] = None) -> dict:
    """Shared /status + /connect payload builder. Fails closed, never raises."""
    mt5, err = _import_mt5()
    if mt5 is None:
        return {"available": False, "connected": False, "terminal": None,
                "account": None, "error": err}
    ok, ierr = _initialize(mt5, connect_kwargs)
    if not ok:
        return {"available": True, "connected": False, "terminal": None,
                "account": None, "error": ierr}
    return {"available": True, "connected": True,
            "terminal": _terminal_dict(mt5), "account": _account_dict(mt5),
            "error": None}


def _connected_mt5():
    """Return (mt5, None) if importable AND initialize() succeeds now, else
    (None, error_str). Used by the data/symbol routes."""
    mt5, err = _import_mt5()
    if mt5 is None:
        return None, err
    ok, ierr = _initialize(mt5)
    if not ok:
        return None, f"MT5 not connected — call POST /api/mt5/connect first. {ierr}"
    return mt5, None


def _engine_symbol(sym: str) -> str:
    """Map a broker symbol to the engine's clean CSV symbol name.

    Strips a leading '.' (index CFDs are stored without it, e.g. '.US500Cash' ->
    'US500Cash') and a trailing broker suffix ('EURUSD.a', 'EURUSD.raw' ->
    'EURUSD'). A '<PAIR>Cash' index name has no trailing dot so it is untouched.
    """
    s = (sym or "").lstrip(".")
    if "." in s:
        head, tail = s.rsplit(".", 1)
        # broker suffixes are short and lower-case (.a .m .c .raw .ecn .pro .z)
        if head and len(tail) <= 4 and tail == tail.lower():
            s = head
    return s


# --------------------------------------------------------------------------- #
# request bodies
# --------------------------------------------------------------------------- #
class ConnectBody(BaseModel):
    path: Optional[str] = None
    login: Optional[int] = None
    password: Optional[str] = None
    server: Optional[str] = None


class PullBody(BaseModel):
    symbols: List[str] = []
    timeframes: List[str] = []
    bars: int = 6000


class ExportBody(BaseModel):
    vault_id: Optional[str] = None
    strategy: Optional[Dict[str, Any]] = None


# --------------------------------------------------------------------------- #
# router
# --------------------------------------------------------------------------- #
mt5_router = APIRouter(prefix="/api/mt5", tags=["mt5"])


@mt5_router.get("/health")
def health() -> dict:
    return {"ok": True}


@mt5_router.get("/status")
def status() -> dict:
    try:
        return _status()
    except Exception as e:  # pragma: no cover - belt and suspenders
        return {"available": False, "connected": False, "terminal": None,
                "account": None, "error": f"status failed: {e}"}


@mt5_router.post("/connect")
def connect(body: ConnectBody) -> dict:
    try:
        # Refuse the throwaway MetaQuotes demo up front if named explicitly.
        if body.server and "metaquotes" in body.server.lower():
            return {"available": True, "connected": False, "terminal": None,
                    "account": None,
                    "error": ("Refusing the MetaQuotes demo server — connect a "
                              "live or prop broker terminal so history reflects "
                              "real spreads/prices.")}
        kwargs: dict = {}
        if body.path:
            kwargs["path"] = body.path
        if body.login is not None:
            kwargs["login"] = int(body.login)
        if body.password:
            kwargs["password"] = body.password
        if body.server:
            kwargs["server"] = body.server

        payload = _status(kwargs or None)
        if not payload.get("connected"):
            return payload

        # Connected — reject if we actually landed on a MetaQuotes demo account.
        acct = payload.get("account") or {}
        server = (acct.get("server") or "")
        if "metaquotes" in server.lower():
            mt5, _ = _import_mt5()
            if mt5 is not None:
                try:
                    mt5.shutdown()
                except Exception:
                    pass
            return {"available": True, "connected": False, "terminal": None,
                    "account": None,
                    "error": (f"Connected terminal is on a MetaQuotes demo "
                              f"server ('{server}') — use a live or prop broker "
                              f"account instead.")}
        return payload
    except Exception as e:
        return {"available": True, "connected": False, "terminal": None,
                "account": None, "error": f"connect failed: {e}"}


@mt5_router.get("/symbols")
def symbols(q: Optional[str] = None) -> dict:
    try:
        mt5, err = _connected_mt5()
        if mt5 is None:
            return {"error": err, "symbols": []}
        try:
            allsyms = mt5.symbols_get()
        except Exception as e:
            return {"error": f"symbols_get() failed: {e}", "symbols": []}
        if not allsyms:
            return {"symbols": []}

        needle = (q or "").lower().strip()

        def keep(s) -> bool:
            if needle and needle not in getattr(s, "name", "").lower():
                return False
            return True

        # Prefer symbols marked visible in Market Watch; fall back to all if the
        # broker exposes none as visible.
        visible = [s for s in allsyms if getattr(s, "visible", False) and keep(s)]
        chosen = visible or [s for s in allsyms if keep(s)]
        names = [getattr(s, "name", "") for s in chosen if getattr(s, "name", "")]
        return {"symbols": names[:_SYMBOL_CAP], "count": len(names),
                "capped": len(names) > _SYMBOL_CAP}
    except Exception as e:
        return {"error": f"symbols failed: {e}", "symbols": []}


@mt5_router.post("/pull")
def pull(body: PullBody) -> dict:
    written: List[dict] = []
    errors: List[str] = []
    try:
        if _ds is None:
            return {"written": [], "errors": [_ENGINE_ERR or "engine unavailable"]}
        mt5, err = _connected_mt5()
        if mt5 is None:
            return {"written": [], "errors": [err]}

        bars = int(body.bars) if body.bars else 6000
        bars = max(1, min(bars, 200_000))
        syms = [s for s in (body.symbols or []) if s]
        tfs = [t for t in (body.timeframes or []) if t]
        if not syms or not tfs:
            return {"written": [], "errors": ["provide non-empty symbols and timeframes"]}

        for symbol in syms:
            for tf in tfs:
                attr = TF_MAP.get(tf)
                if attr is None:
                    errors.append(f"{symbol} {tf}: unknown timeframe (use "
                                  f"{'/'.join(TF_MAP)})")
                    continue
                try:
                    mt5_tf = getattr(mt5, attr)
                except Exception:
                    errors.append(f"{symbol} {tf}: MT5 missing {attr}")
                    continue
                try:
                    # ensure the (possibly suffixed) symbol is selected first
                    try:
                        mt5.symbol_select(symbol, True)
                    except Exception:
                        pass
                    rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, bars)
                except Exception as e:
                    errors.append(f"{symbol} {tf}: copy_rates failed: {e}")
                    continue
                if rates is None or len(rates) == 0:
                    errors.append(f"{symbol} {tf}: no data returned by terminal")
                    continue
                try:
                    fields = rates.dtype.names
                    has_vol = fields is not None and "tick_volume" in fields
                    rows = [(
                        float(r["open"]), float(r["high"]), float(r["low"]),
                        float(r["close"]),
                        float(r["tick_volume"]) if has_vol else 0.0,
                    ) for r in rates]
                except Exception as e:
                    errors.append(f"{symbol} {tf}: bad rate rows: {e}")
                    continue

                clean = _engine_symbol(symbol)
                path = _ds._write_csv(clean, tf, rows)  # market-format CSV
                if not path:
                    errors.append(f"{symbol} {tf}: failed to write CSV")
                    continue
                written.append({"symbol": clean, "tf": tf, "bars": len(rows),
                                "path": path})
        return {"written": written, "errors": errors}
    except Exception as e:
        errors.append(f"pull failed: {e}")
        return {"written": written, "errors": errors}


def _resolve_entry(body: ExportBody) -> tuple[Optional[dict], Optional[str]]:
    """Turn an export body into a strategy entry dict, or (None, error)."""
    if body.strategy:
        return dict(body.strategy), None
    if body.vault_id:
        if Vault is None:
            return None, "vault unavailable on this machine"
        try:
            v = Vault()
            wanted = str(body.vault_id).lstrip("#").lower()
            for e in v.all():
                if str(e.get("id", "")).lstrip("#").lower() == wanted:
                    return e, None
            return None, f"vault_id '{body.vault_id}' not found"
        except Exception as e:
            return None, f"vault lookup failed: {e}"
    return None, "provide either 'vault_id' or 'strategy'"


@mt5_router.post("/export")
def export(body: ExportBody) -> dict:
    try:
        if _mt5export is None:
            return {"error": _ENGINE_ERR or "mt5export unavailable",
                    "path": None, "copied_to_terminal": False}
        entry, err = _resolve_entry(body)
        if entry is None:
            return {"error": err, "path": None, "copied_to_terminal": False}

        # Always write a local copy first so export works fully offline.
        try:
            local_path = _mt5export.export(entry)
        except Exception as e:
            return {"error": f"failed to generate .mq5: {e}",
                    "path": None, "copied_to_terminal": False}

        # If a terminal is connected, copy the EA into its MQL5/Experts folder.
        mt5, _ = _connected_mt5()
        if mt5 is not None:
            term = _terminal_dict(mt5) or {}
            data_path = term.get("data_path")
            if data_path:
                try:
                    dest_dir = os.path.join(data_path, "MQL5", "Experts")
                    os.makedirs(dest_dir, exist_ok=True)
                    dest = os.path.join(dest_dir, os.path.basename(local_path))
                    shutil.copy2(local_path, dest)
                    return {"path": dest, "copied_to_terminal": True,
                            "local_path": local_path, "error": None}
                except Exception as e:
                    # Copy failed but the local file is valid — report both.
                    return {"path": local_path, "copied_to_terminal": False,
                            "error": f"generated locally but copy to terminal "
                                     f"failed: {e}"}
        return {"path": local_path, "copied_to_terminal": False, "error": None}
    except Exception as e:
        return {"error": f"export failed: {e}", "path": None,
                "copied_to_terminal": False}
