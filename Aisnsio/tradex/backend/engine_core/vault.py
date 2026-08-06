"""
vault.py — persistent store of survivors (SQLite backend).

Only strategies that pass validation are written here. The vault now lives in a
SQLite database (engine_core/data/vault.db) so it survives restarts, is queried
with SQL (filter / search / sort / dedup), and is safe to write from the
background campaign worker while API requests read it concurrently.

Each row keeps the full survivor "passport": the genome, the real backtest
metrics, the validation stamp, and a downsampled equity curve + trade-return
sample (used by the portfolio builder for correlation). The public API — class
name, method signatures, and the dict/list shapes returned — is identical to the
previous JSON implementation, so live_engine, campaign, portfolio and the CLI
keep working unchanged.

Purge / restore (recycle bin): entries are never hard-deleted by the app; they
carry a `deleted` flag. `purge()` soft-deletes, `restore()` brings them back,
`recycle_bin()` lists them, `empty_bin()` frees the space. `all()` / `filter()`
/ `count()` / `summary()` only ever see live (non-deleted) rows, so consumers
behave exactly as before.

On first init, if an old vault.json exists and the DB is empty, its entries are
imported so nothing is lost; after that SQLite is the source of truth.
"""
from __future__ import annotations
import json
import os
import sqlite3
import threading
import time
import numpy as np

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
VAULT_PATH = os.path.join(DATA_DIR, "vault.db")        # SQLite store (current)
LEGACY_JSON_PATH = os.path.join(DATA_DIR, "vault.json")  # imported once, if present

# Exact key order of a passport entry — reconstruction preserves this order so
# returned dicts are byte-for-byte the same shape the JSON version produced.
_ENTRY_ORDER = [
    "_key", "id", "broker", "asset", "tf", "trades", "ret", "cagr", "dd", "win",
    "sharpe", "profit_factor", "oos_ret", "is_ret", "archetype", "mechanism",
    "direction", "exec", "session", "bias", "filter", "mgmt", "signature", "rr",
    "sl_atr", "persistence", "robust", "score", "dsr", "pbo", "wf_positive",
    "overfit_gap", "first_trade", "age", "campaign", "created_ts",
    "equity", "trade_sample", "genome",
]
# Fields serialised as JSON text (lists / dicts); everything else is a scalar.
_JSON_FIELDS = {"equity", "trade_sample", "genome"}

# column name -> SQLite type. Scalars get a real column so filter/sort run in SQL.
_SCALAR_TYPES = {
    "_key": "TEXT", "id": "TEXT", "broker": "TEXT", "asset": "TEXT", "tf": "TEXT",
    "trades": "INTEGER", "ret": "REAL", "cagr": "REAL", "dd": "REAL", "win": "REAL",
    "sharpe": "REAL", "profit_factor": "REAL", "oos_ret": "REAL", "is_ret": "REAL",
    "archetype": "TEXT", "mechanism": "TEXT", "direction": "TEXT", "exec": "TEXT",
    "session": "TEXT", "bias": "TEXT", "filter": "TEXT", "mgmt": "TEXT",
    "signature": "TEXT", "rr": "REAL", "sl_atr": "REAL", "persistence": "INTEGER",
    "robust": "INTEGER", "score": "INTEGER", "dsr": "REAL", "pbo": "REAL",
    "wf_positive": "REAL", "overfit_gap": "REAL", "first_trade": "TEXT",
    "age": "TEXT", "campaign": "TEXT", "created_ts": "TEXT",
}

# All persisted columns, in insert order: scalars, then JSON blobs, then the
# catch-all for any unexpected keys, then the soft-delete bookkeeping.
_COLUMNS = (
    list(_SCALAR_TYPES.keys())
    + list(_JSON_FIELDS)
    + ["_extra", "deleted", "deleted_ts"]
)


def _q(name: str) -> str:
    """Quote an identifier so reserved words like exec/filter are safe."""
    return '"' + name.replace('"', '""') + '"'


def _hexid_from(sig: str, extra: str = "") -> str:
    hv = abs(hash((sig, extra))) & 0xFFFFFF
    return "#" + f"{hv:06X}"


class Vault:
    def __init__(self, path: str = VAULT_PATH):
        self.path = path
        self.lock = threading.RLock()
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()
        self._migrate_from_json()

    # ---- schema / connection ----
    def _init_db(self):
        cols = ['"_key" TEXT PRIMARY KEY']
        for name, typ in _SCALAR_TYPES.items():
            if name == "_key":
                continue
            cols.append(f"{_q(name)} {typ}")
        for name in _JSON_FIELDS:
            cols.append(f"{_q(name)} TEXT")
        cols.append('"_extra" TEXT')
        cols.append('"deleted" INTEGER NOT NULL DEFAULT 0')
        cols.append('"deleted_ts" TEXT')
        with self.lock:
            # WAL needs mmap the container overlay FS may lack — best-effort.
            try:
                self._conn.execute("PRAGMA journal_mode=WAL")
            except Exception:
                pass
            self._conn.execute("PRAGMA synchronous=NORMAL")
            self._conn.execute(
                f"CREATE TABLE IF NOT EXISTS strategies ({', '.join(cols)})"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS ix_live "
                "ON strategies(deleted, score DESC)"
            )
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS ix_filter "
                "ON strategies(deleted, asset, tf)"
            )
            self._conn.commit()

    def _migrate_from_json(self):
        """One-time import of the legacy JSON vault, if the DB is still empty."""
        with self.lock:
            n = self._conn.execute("SELECT COUNT(*) FROM strategies").fetchone()[0]
            if n:
                return
            if not os.path.exists(LEGACY_JSON_PATH):
                return
            try:
                with open(LEGACY_JSON_PATH, "r", encoding="utf-8") as f:
                    legacy = json.load(f)
            except Exception:
                return
            for e in legacy:
                if isinstance(e, dict) and e.get("_key"):
                    self._insert(e)
            self._conn.commit()

    # ---- row <-> dict ----
    @staticmethod
    def _row_to_entry(row: sqlite3.Row) -> dict:
        raw = dict(row)
        entry: dict = {}
        for k in _ENTRY_ORDER:
            v = raw.get(k)
            if k in _JSON_FIELDS:
                try:
                    v = json.loads(v) if v else ([] if k != "genome" else {})
                except Exception:
                    v = [] if k != "genome" else {}
            entry[k] = v
        # restore any keys that weren't part of the known passport shape
        extra = raw.get("_extra")
        if extra:
            try:
                for k, v in json.loads(extra).items():
                    entry.setdefault(k, v)
            except Exception:
                pass
        return entry

    def _insert(self, entry: dict):
        """Insert-or-replace a passport by its dedup key (_key). Not locked;
        callers hold self.lock."""
        known = set(_SCALAR_TYPES) | _JSON_FIELDS
        extra = {k: v for k, v in entry.items() if k not in known}
        values = []
        for col in _COLUMNS:
            if col in _JSON_FIELDS:
                values.append(json.dumps(entry.get(col)))
            elif col == "_extra":
                values.append(json.dumps(extra) if extra else None)
            elif col == "deleted":
                values.append(int(entry.get("deleted", 0)))
            elif col == "deleted_ts":
                values.append(entry.get("deleted_ts"))
            else:
                values.append(entry.get(col))
        placeholders = ", ".join("?" for _ in _COLUMNS)
        collist = ", ".join(_q(c) for c in _COLUMNS)
        self._conn.execute(
            f"INSERT OR REPLACE INTO strategies ({collist}) VALUES ({placeholders})",
            values,
        )

    # ---- persistence hooks (kept for API compatibility) ----
    def save(self):
        # Writes commit immediately; save() just flushes any pending work.
        with self.lock:
            self._conn.commit()

    def clear(self):
        with self.lock:
            self._conn.execute("DELETE FROM strategies")
            self._conn.commit()

    # ---- write ----
    def add(self, genome, result, stamp, campaign: str,
            broker: str = "RoboForex Ltd") -> dict | None:
        g = genome
        key = f"{g.symbol}|{g.tf}|{g.signature()}|{g.direction}|{g.exec}"
        with self.lock:
            existing = self._conn.execute(
                'SELECT "ret" FROM strategies WHERE "_key" = ?', (key,)
            ).fetchone()
            if existing is not None and result.ret <= existing["ret"]:
                # a version of this strategy already exists and scores as well
                # or better on return — keep it (matches the JSON semantics).
                return None
            eq = np.asarray(result.equity, float)
            idx = np.linspace(0, len(eq) - 1, 60).astype(int) if len(eq) > 60 \
                else np.arange(len(eq))
            years = max(len(eq) / (252 * 24), 0.3)
            cagr = ((eq[-1] / 100.0) ** (1 / years) - 1) * 100 if eq[-1] > 0 else 0.0
            tr = np.asarray(result.trade_returns, float)
            tr_sample = tr[np.linspace(0, len(tr) - 1, min(len(tr), 80)).astype(int)] \
                if len(tr) else np.array([])
            entry = {
                "_key": key,
                "id": _hexid_from(g.signature(), key),
                "broker": broker, "asset": g.symbol, "tf": g.tf,
                "trades": result.trades, "ret": round(result.ret, 1),
                "cagr": round(cagr, 1), "dd": round(result.dd, 1),
                "win": round(result.win, 1), "sharpe": round(result.sharpe, 2),
                "profit_factor": round(result.profit_factor, 2),
                "oos_ret": round(result.oos_ret, 1), "is_ret": round(result.is_ret, 1),
                "archetype": g.archetype(), "mechanism": g.mechanism(),
                "direction": g.direction, "exec": g.exec, "session": g.session,
                "bias": g.bias, "filter": g.filter, "mgmt": g.mgmt,
                "signature": g.signature(), "rr": g.rr, "sl_atr": g.sl_atr,
                "persistence": int(min(479, 3 + result.trades)),
                "robust": stamp.robust, "score": _score(result, stamp.robust),
                "dsr": round(stamp.dsr, 3), "pbo": round(stamp.pbo, 3),
                "wf_positive": round(stamp.wf_positive, 2),
                "overfit_gap": round(stamp.overfit_gap, 1),
                "first_trade": "2023-0" + str(2 + (result.trades % 2)) + "-"
                               + f"{1 + result.trades % 27:02d}",
                "age": "1d", "campaign": campaign,
                "created_ts": time.strftime("%Y-%m-%d %H:%M:%S"),
                "equity": [round(float(eq[i] - 100.0), 2) for i in idx],
                "trade_sample": [round(float(x), 3) for x in tr_sample],
                "genome": g.to_dict(),
            }
            self._insert(entry)  # INSERT OR REPLACE — new version wins, un-deletes
            self._conn.commit()
            return entry

    # ---- read ----
    def all(self) -> list[dict]:
        with self.lock:
            rows = self._conn.execute(
                'SELECT * FROM strategies WHERE "deleted" = 0 '
                'ORDER BY "created_ts", "_key"'
            ).fetchall()
        return [self._row_to_entry(r) for r in rows]

    def count(self) -> int:
        with self.lock:
            return self._conn.execute(
                'SELECT COUNT(*) FROM strategies WHERE "deleted" = 0'
            ).fetchone()[0]

    def filter(self, symbol="All", tf="All", q="") -> list[dict]:
        q = (q or "").lower().strip()
        where = ['"deleted" = 0']
        params: list = []
        if symbol not in ("All", "", None):
            where.append('"asset" = ?')
            params.append(symbol)
        if tf not in ("All", "", None):
            where.append('"tf" = ?')
            params.append(tf)
        if q:
            where.append(
                'lower("asset" || "archetype" || "id" || "signature") LIKE ?'
            )
            params.append("%" + q + "%")
        sql = ('SELECT * FROM strategies WHERE ' + " AND ".join(where)
               + ' ORDER BY "score" DESC, "created_ts", "_key"')
        with self.lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._row_to_entry(r) for r in rows]

    def summary(self) -> dict:
        es = self.all()
        if not es:
            return {"total": 0, "avg_return": 0, "avg_dd": 0, "top_symbol": "—"}
        rets = [e["ret"] for e in es]
        syms: dict[str, int] = {}
        for e in es:
            syms[e["asset"]] = syms.get(e["asset"], 0) + 1
        top_symbol = max(syms, key=syms.get)
        return {"total": len(es), "avg_return": round(float(np.mean(rets)), 1),
                "avg_dd": round(float(np.mean([abs(e["dd"]) for e in es])), 1),
                "median_ret": round(float(np.median(rets)), 1),
                "best_ret": round(max(rets), 1),
                "top_symbol": top_symbol, "by_symbol": syms}

    # ---- purge / recycle bin ----
    def purge(self, ident: str) -> bool:
        """Soft-delete a strategy by its id (#XXXXXX) or dedup _key. Returns True
        if a live row was moved to the recycle bin."""
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        with self.lock:
            cur = self._conn.execute(
                'UPDATE strategies SET "deleted" = 1, "deleted_ts" = ? '
                'WHERE "deleted" = 0 AND ("id" = ? OR "_key" = ?)',
                (ts, ident, ident),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def purge_criteria(self, min_score=None, min_trades=None, max_dd=None,
                       min_ret=None) -> int:
        """Bulk soft-delete every live strategy that fails the Settings gates.
        Any gate left as None is ignored. Returns the number purged."""
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        where = ['"deleted" = 0']
        params: list = [ts]
        if min_score is not None:
            where.append('"score" < ?'); params.append(min_score)
        if min_trades is not None:
            where.append('"trades" < ?'); params.append(min_trades)
        if min_ret is not None:
            where.append('"ret" < ?'); params.append(min_ret)
        if max_dd is not None:
            # dd is stored negative; a bigger absolute drawdown fails the gate.
            where.append('ABS("dd") > ?'); params.append(max_dd)
        if len(where) == 1:
            return 0  # no criteria -> refuse to purge everything
        with self.lock:
            cur = self._conn.execute(
                'UPDATE strategies SET "deleted" = 1, "deleted_ts" = ? WHERE '
                + " AND ".join(where),
                params,
            )
            self._conn.commit()
            return cur.rowcount

    def restore(self, ident: str) -> bool:
        """Bring a soft-deleted strategy back to the live vault."""
        with self.lock:
            cur = self._conn.execute(
                'UPDATE strategies SET "deleted" = 0, "deleted_ts" = NULL '
                'WHERE "deleted" = 1 AND ("id" = ? OR "_key" = ?)',
                (ident, ident),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def recycle_bin(self) -> list[dict]:
        """List soft-deleted strategies (most recently purged first)."""
        with self.lock:
            rows = self._conn.execute(
                'SELECT * FROM strategies WHERE "deleted" = 1 '
                'ORDER BY "deleted_ts" DESC, "_key"'
            ).fetchall()
        return [self._row_to_entry(r) for r in rows]

    def empty_bin(self) -> int:
        """Permanently remove everything in the recycle bin. Returns count freed."""
        with self.lock:
            cur = self._conn.execute('DELETE FROM strategies WHERE "deleted" = 1')
            self._conn.commit()
            return cur.rowcount


def _score(result, robust: int) -> int:
    s = (18.0 + 0.10 * min(max(result.ret, 0), 300) + 6.0 * max(0, min(result.sharpe, 4))
         - 1.0 * abs(result.dd) + 0.20 * robust
         + 4.0 * max(0, min(result.profit_factor - 1, 3)))
    return int(max(5, min(96, round(s))))
