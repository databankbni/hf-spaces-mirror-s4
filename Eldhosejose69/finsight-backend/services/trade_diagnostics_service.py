import os
import sqlite3
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

# Constants for Exit Reasons Taxonomy
class ExitReason:
    TARGET = "TARGET"
    STOP_LOSS = "STOP_LOSS"
    BREAK_EVEN = "BREAK_EVEN"
    TRAILING_STOP = "TRAILING_STOP"
    EOD_SQUARE_OFF = "EOD_SQUARE_OFF"
    EMERGENCY_EXIT = "EMERGENCY_EXIT"
    MANUAL_CLOSE = "MANUAL_CLOSE"
    STALE_POSITION_RECONCILED = "STALE_POSITION_RECONCILED"

DEFAULT_STRATEGY_VERSION = "ORB_V1.1"

class TradeDiagnosticsService:
    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            data_dir = os.path.join(backend_dir, "data")
            os.makedirs(data_dir, exist_ok=True)
            db_path = os.path.join(data_dir, "trade_diagnostics.db")
        
        self.db_path = db_path
        self.jsonl_path = os.path.join(os.path.dirname(db_path), "trade_diagnostics.jsonl")
        self._init_sqlite()

    def _init_sqlite(self):
        try:
            with sqlite3.connect(self.db_path) as conn:
                cur = conn.cursor()
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS trade_diagnostics (
                        id TEXT PRIMARY KEY,
                        trade_id TEXT,
                        user_id TEXT,
                        symbol TEXT NOT NULL,
                        strategy_version TEXT NOT NULL DEFAULT 'ORB_V1.1',
                        
                        -- Entry Metrics
                        entry_score REAL,
                        rvol REAL,
                        atr REAL,
                        distance_above_orb REAL,
                        market_trend TEXT,
                        sector_trend TEXT,
                        
                        -- Lifecycle Metrics
                        time_to_025r REAL,
                        time_to_05r REAL,
                        time_to_1r REAL,
                        time_to_2r REAL,
                        mfe REAL,
                        mae REAL,
                        mfe_r REAL,
                        mae_r REAL,
                        highest_price_seen REAL,
                        lowest_price_seen REAL,
                        highest_price_time TEXT,
                        lowest_price_time TEXT,
                        
                        -- Exit & Economics
                        entry_price REAL,
                        exit_price REAL,
                        exit_r REAL,
                        exit_efficiency REAL,
                        gross_pnl REAL,
                        charges REAL,
                        net_pnl REAL,
                        profit_charge_ratio REAL,
                        holding_minutes REAL,
                        exit_reason TEXT,
                        opportunity_cost_r REAL,
                        
                        created_at TEXT NOT NULL
                    )
                """)
                conn.commit()
                logger.info(f"Initialized Trade Diagnostics SQLite DB at {self.db_path}")
        except Exception as e:
            logger.error(f"Failed to initialize trade_diagnostics SQLite database: {e}")

    def record_diagnostic(self, data: Dict[str, Any]) -> bool:
        """
        Records a trade diagnostic entry to SQLite, JSONL archive, and attempts Supabase fallback.
        """
        if "id" not in data:
            import uuid
            data["id"] = str(uuid.uuid4())
            
        if "created_at" not in data:
            data["created_at"] = datetime.now(timezone.utc).isoformat()

        if "strategy_version" not in data:
            data["strategy_version"] = DEFAULT_STRATEGY_VERSION

        # Calculate profit_charge_ratio if applicable
        gross_pnl = data.get("gross_pnl", 0.0)
        charges = data.get("charges", 0.0)
        if charges > 0:
            data["profit_charge_ratio"] = round(gross_pnl / charges, 2)
        else:
            data["profit_charge_ratio"] = 0.0

        # Save to SQLite
        try:
            with sqlite3.connect(self.db_path) as conn:
                cur = conn.cursor()
                columns = list(data.keys())
                placeholders = ", ".join(["?"] * len(columns))
                sql = f"INSERT OR REPLACE INTO trade_diagnostics ({', '.join(columns)}) VALUES ({placeholders})"
                cur.execute(sql, list(data.values()))
                conn.commit()
        except Exception as e:
            logger.error(f"Error saving diagnostic to SQLite: {e}")

        # Append to JSONL
        try:
            with open(self.jsonl_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"Error appending diagnostic to JSONL: {e}")

        return True

    def get_all_diagnostics(self) -> List[Dict[str, Any]]:
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.cursor()
                cur.execute("SELECT * FROM trade_diagnostics ORDER BY created_at DESC")
                rows = cur.fetchall()
                return [dict(row) for row in rows]
        except Exception as e:
            logger.error(f"Error querying diagnostics: {e}")
            return []

# Singleton instance
trade_diagnostics_service = TradeDiagnosticsService()
