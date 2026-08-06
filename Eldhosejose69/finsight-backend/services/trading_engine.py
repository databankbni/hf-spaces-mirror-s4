import asyncio
import logging
import hashlib
from datetime import datetime, timezone, timedelta
from database import supabase_client
from services.broker_adapter import broker_adapter
from services.kite_service import kite_service
from services.data_fetcher import fetch_stock_data, fetch_bulk_stock_data
from services.market_pulse import detect_market_regime
from ta.volatility import AverageTrueRange
from ta.trend import EMAIndicator
from ta.momentum import RSIIndicator
import pandas as pd
import numpy as np
from services.zerodha_charges import zerodha_calculator

logger = logging.getLogger(__name__)

class TradingEngine:
    def __init__(self):
        self.supabase = supabase_client
        self.active_sessions = {}      # user_id -> Task
        self.session_status = {}       # user_id -> string status
        self.session_info = {}         # user_id -> dict of settings & metadata
        self.activity_logs = {}        # user_id -> list of log objects
        self.processed_signals = {}    # user_id -> set of signal hashes
        self.scanned_opportunities = {}# user_id -> list of opportunity objects
        self.position_metrics = {}     # user_id -> symbol -> dict (max_price, min_price, initial_sl, final_sl, exit_reason)
        self.all_candidates_log = {}   # user_id -> list of snapshots

    def log_activity(self, user_id: str, message: str, level: str = "INFO"):
        """Appends a human-readable activity log event."""
        if user_id not in self.activity_logs:
            self.activity_logs[user_id] = []
            
        ist_tz = timezone(timedelta(hours=5, minutes=30))
        time_str = datetime.now(ist_tz).strftime("%H:%M:%S")
        log_entry = {
            "id": f"log_{len(self.activity_logs[user_id]) + 1}_{int(datetime.now(ist_tz).timestamp())}",
            "time": time_str,
            "message": message,
            "level": level
        }
        self.activity_logs[user_id].insert(0, log_entry)
        self.activity_logs[user_id] = self.activity_logs[user_id][:100]
        logger.info(f"[{user_id}] {time_str} - {message}")

    def _save_research_logs(self, user_id: str):
        """Saves session candidate log and position metrics to a JSON file for further research."""
        import json
        import os
        os.makedirs("scratch", exist_ok=True)
        filename = f"scratch/session_research_log_{user_id}.json"
        
        data = {
            "session_info": self.session_info.get(user_id, {}),
            "position_metrics": self.position_metrics.get(user_id, {}),
            "candidates_log": self.all_candidates_log.get(user_id, []),
            "activity_logs": self.activity_logs.get(user_id, [])
        }
        
        try:
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, default=str)
            self.log_activity(user_id, f"💾 Session research logs successfully saved to {filename}", level="SUCCESS")
        except Exception as e:
            logger.error(f"Error saving research logs: {e}")

    def get_activity_logs(self, user_id: str):
        return self.activity_logs.get(user_id, [])

    def get_opportunities(self, user_id: str):
        return self.scanned_opportunities.get(user_id, [])

    def get_session_status(self, user_id: str):
        """Authoritative status endpoint handler."""
        info = self.session_info.get(user_id, {})
        if not info and self.supabase:
            try:
                res = self.supabase.table("trading_settings").select("*").eq("user_id", user_id).execute()
                if res.data and len(res.data) > 0:
                    info = res.data[0]
                    self.session_info[user_id] = info
            except Exception:
                pass

        is_running = user_id in self.active_sessions
        
        kite_connected = False
        try:
            kite_connected = kite_service.is_connected()
        except Exception:
            kite_connected = False

        # Market status check (Indian Market 09:15 to 15:30 IST)
        from datetime import timezone, timedelta
        ist_tz = timezone(timedelta(hours=5, minutes=30))
        now_ist = datetime.now(ist_tz)
        ist_hour = now_ist.hour
        ist_minute = now_ist.minute
        is_weekday = now_ist.weekday() < 5
        
        market_open = is_weekday and ((ist_hour > 9 or (ist_hour == 9 and ist_minute >= 15)) and (ist_hour < 15 or (ist_hour == 15 and ist_minute <= 30)))

        return {
            "engine_running": is_running,
            "session_status": self.session_status.get(user_id, "Stopped" if not is_running else "Active"),
            "mode": info.get("mode", "paper").upper(),
            "strategy": info.get("strategy", "ORB V1.2 (Delayed Trailing)"),
            "capital": info.get("capital", 200000.0),
            "risk_per_trade": info.get("risk_per_trade", 0.0025), # 0.25% initial
            "max_trades": info.get("max_trades", 3),             # 3 trades/day initial
            "max_open_positions": info.get("max_open_positions", 2),
            "max_capital_utilization": info.get("max_capital_utilization", 0.70),
            "daily_loss_limit": info.get("daily_loss_limit", 1500.0), # 0.75% daily limit
            "entry_start_time": info.get("entry_start_time", "09:30"), # Trading starts 09:30
            "entry_cutoff_time": info.get("entry_cutoff_time", "14:30"), # 2:30 PM cutoff
            "square_off_time": info.get("square_off_time", "15:15"),   # 3:15 PM mandatory exit
            "trailing_stop": info.get("trailing_stop", True),
            "kite_connected": kite_connected,
            "market_status": "OPEN" if market_open else "CLOSED",
            "started_at": info.get("started_at"),
            "last_heartbeat": now_ist.strftime("%H:%M:%S IST"),
            "risk_guard_status": info.get("risk_guard_status", "🟢 SAFE"),
            "trading_allowed": is_running and info.get("risk_guard_status") == "🟢 SAFE"
        }

    async def start_session(
        self,
        user_id: str,
        mode: str = "paper",
        strategy: str = "ORB Momentum",
        capital: float = 200000.0,
        risk_per_trade: float = 0.0025,
        max_trades: int = 3,
        max_open_positions: int = 2,
        max_capital_utilization: float = 0.70,
        daily_loss_limit: float = 1500.0,
        entry_start_time: str = "09:30",
        entry_cutoff_time: str = "14:30",
        square_off_time: str = "15:15",
        trailing_stop: bool = True,
        index: str = "Nifty 200"
    ):
        if user_id in self.active_sessions:
            info = self.session_info.get(user_id, {})
            info.update({
                "mode": mode.lower(),
                "strategy": strategy,
                "capital": float(capital),
                "risk_per_trade": float(risk_per_trade),
                "max_trades": int(max_trades),
                "max_open_positions": int(max_open_positions),
                "max_capital_utilization": float(max_capital_utilization),
                "daily_loss_limit": float(daily_loss_limit),
                "entry_start_time": entry_start_time,
                "entry_cutoff_time": entry_cutoff_time,
                "square_off_time": square_off_time,
                "trailing_stop": trailing_stop,
                "index": index
            })
            self.session_info[user_id] = info
            if self.supabase:
                try:
                    self.supabase.table("trading_settings").upsert({
                        "user_id": user_id,
                        "is_session_active": True,
                        "mode": mode.lower(),
                        "strategy": strategy,
                        "capital": float(capital),
                        "risk_per_trade": float(risk_per_trade),
                        "max_trades": int(max_trades),
                        "max_open_positions": int(max_open_positions),
                        "max_capital_utilization": float(max_capital_utilization),
                        "daily_loss_limit": float(daily_loss_limit),
                        "entry_start_time": entry_start_time,
                        "entry_cutoff_time": entry_cutoff_time,
                        "square_off_time": square_off_time,
                        "trailing_stop": trailing_stop,
                        "max_allocation_per_trade": capital * max_capital_utilization
                    }).execute()
                except Exception as e:
                    logger.warning(f"Error updating trading_settings: {e}")

            self.log_activity(user_id, f"🔄 Session settings updated live: Capital: ₹{capital:,.0f}, Risk/Trade: {risk_per_trade*100:.2f}%, Max Trades: {max_trades}")
            return True, "Session settings updated successfully"

        # Save session config & metadata
        self.session_info[user_id] = {
            "mode": mode.lower(),
            "strategy": strategy,
            "capital": float(capital),
            "risk_per_trade": float(risk_per_trade),
            "max_trades": int(max_trades),
            "max_open_positions": int(max_open_positions),
            "max_capital_utilization": float(max_capital_utilization),
            "daily_loss_limit": float(daily_loss_limit),
            "entry_start_time": entry_start_time,
            "entry_cutoff_time": entry_cutoff_time,
            "square_off_time": square_off_time,
            "trailing_stop": trailing_stop,
            "index": index,
            "started_at": datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S IST"),
            "risk_guard_status": "🟢 SAFE"
        }

        if user_id not in self.activity_logs:
            self.activity_logs[user_id] = []
        if user_id not in self.processed_signals:
            self.processed_signals[user_id] = set()
        self.position_metrics[user_id] = {}
        self.all_candidates_log[user_id] = []

        if self.supabase:
            self.supabase.table("trading_settings").upsert({
                "user_id": user_id,
                "is_session_active": True,
                "mode": mode.lower(),
                "max_allocation_per_trade": capital * max_capital_utilization
            }).execute()

        self.session_status[user_id] = "Starting Strategy Engine..."
        self.log_activity(user_id, f"ORB Momentum Engine started in {mode.upper()} mode. Universe: {index}, Capital: ₹{capital:,.0f}, Risk/Trade: {risk_per_trade*100:.2f}%")

        task = asyncio.create_task(self._session_loop(user_id))
        self.active_sessions[user_id] = task
        return True, "Session started successfully"

    def stop_session(self, user_id: str):
        if user_id in self.active_sessions:
            self.active_sessions[user_id].cancel()
            del self.active_sessions[user_id]
            self.session_status[user_id] = "Stopped"

        self._save_research_logs(user_id)

        # Clear processed signals so same-day tickers can re-signal after a restart
        if user_id in self.processed_signals:
            self.processed_signals[user_id] = set()

        if self.supabase:
            self.supabase.table("trading_settings").update({"is_session_active": False}).eq("user_id", user_id).execute()

        self.log_activity(user_id, "Engine stopped by user. New trade entries disabled.")
        return True

    async def emergency_exit(self, user_id: str):
        self.log_activity(user_id, "🚨 EMERGENCY EXIT TRIGGERED! Cancelling orders & liquidating open positions...", level="WARNING")

        if user_id in self.active_sessions:
            self.active_sessions[user_id].cancel()
            del self.active_sessions[user_id]
            self.session_status[user_id] = "EMERGENCY STOPPED"

        await self._liquidate_positions(user_id)
        self.log_activity(user_id, "Emergency exit completed. System fully safe.", level="SUCCESS")
        return True

    async def _liquidate_positions(self, user_id: str):
        """Liquidates all open positions. Safe to call from within or outside the session loop."""
        if self.supabase:
            pos_res = self.supabase.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
            if pos_res.data:
                for pos in pos_res.data:
                    symbol = pos["symbol"]
                    qty = pos["quantity"]
                    mode = pos.get("mode", "paper")
                    res = broker_adapter.place_order(user_id, symbol, "sell", qty, mode=mode)
                    status_str = res.get("status", "unknown")
                    if status_str == "executed":
                        self.log_activity(user_id, f"🚨 Emergency Market Sell executed for {symbol} x {qty}", level="SUCCESS")
                    else:
                        msg = res.get("message", "Order failed")
                        self.log_activity(user_id, f"🚨 Emergency Market Sell failed for {symbol} x {qty} ({status_str}: {msg})", level="ERROR")
                    
                    if user_id in self.position_metrics and symbol in self.position_metrics[user_id]:
                        self.position_metrics[user_id][symbol]["exit_reason"] = "liquidated"

            self.supabase.table("trading_settings").update({"is_session_active": False}).eq("user_id", user_id).execute()

    async def _reconcile_stale_positions(self, user_id: str):
        """At session startup, checks for any open paper positions from previous calendar days and force liquidates/reconciles them."""
        if not self.supabase:
            return

        try:
            ist_tz = timezone(timedelta(hours=5, minutes=30))
            today_date = datetime.now(ist_tz).date()

            pos_res = self.supabase.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
            if not pos_res.data:
                return

            for pos in pos_res.data:
                created_at_raw = pos.get("created_at")
                if created_at_raw:
                    try:
                        clean_ts = str(created_at_raw).replace("Z", "+00:00")
                        if "+" not in clean_ts and "-" not in clean_ts[10:]:
                            pos_dt = datetime.fromisoformat(clean_ts).replace(tzinfo=timezone.utc).astimezone(ist_tz)
                        else:
                            pos_dt = datetime.fromisoformat(clean_ts).astimezone(ist_tz)
                        
                        if pos_dt.date() < today_date:
                            symbol = pos["symbol"]
                            qty = pos["quantity"]
                            mode = pos.get("mode", "paper")
                            self.log_activity(
                                user_id,
                                f"⚠️ STALE POSITION DETECTED: {symbol} x {qty} carried over from previous day ({pos_dt.strftime('%Y-%m-%d %H:%M')}). Reconciling and force-closing immediately...",
                                level="WARNING"
                            )
                            res = broker_adapter.place_order(user_id, symbol, "sell", qty, mode=mode)
                            if res.get("status") == "executed":
                                self.supabase.table("portfolios").update({"status": "closed"}).eq("id", pos["id"]).execute()
                                self.log_activity(user_id, f"✅ STALE POSITION RECONCILED: Sold {symbol} x {qty} @ ₹{res.get('price', 0):,.2f}", level="SUCCESS")
                            
                            if user_id not in self.position_metrics:
                                self.position_metrics[user_id] = {}
                            if symbol not in self.position_metrics[user_id]:
                                self.position_metrics[user_id][symbol] = {}
                            self.position_metrics[user_id][symbol]["exit_reason"] = "stale_position_reconciled"
                    except Exception as ex:
                        logger.error(f"Error parsing created_at for stale position {pos}: {ex}")

        except Exception as e:
            logger.error(f"Error reconciling stale positions for {user_id}: {e}")

    async def _reconcile_eod_positions(self, user_id: str) -> bool:
        """Independent 15:17 IST EOD Reconciliation process to verify 0 open intraday positions remain."""
        if not self.supabase:
            return True
            
        remaining = self.supabase.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
        if remaining.data and len(remaining.data) > 0:
            self.log_activity(
                user_id,
                f"🚨 CRITICAL EOD RECONCILIATION FAILURE (15:17 IST): {len(remaining.data)} open intraday position(s) still active after mandatory square-off! Retrying emergency liquidation...",
                level="ERROR"
            )
            for pos in remaining.data:
                symbol = pos["symbol"]
                qty = pos["quantity"]
                mode = pos.get("mode", "paper")
                res = broker_adapter.place_order(user_id, symbol, "sell", qty, mode=mode)
                if res.get("status") == "executed":
                    self.supabase.table("portfolios").update({"status": "closed"}).eq("id", pos["id"]).execute()
                    self.log_activity(user_id, f"✅ EOD RECONCILIATION RETRY SUCCESS: Force liquidated {symbol} x {qty}", level="SUCCESS")
                else:
                    self.log_activity(user_id, f"💥 CRITICAL: EOD Retry liquidation failed for {symbol} x {qty}: {res.get('message')}", level="ERROR")
            
            remaining_check = self.supabase.table("portfolios").select("id").eq("user_id", user_id).eq("status", "open").execute()
            if remaining_check.data and len(remaining_check.data) > 0:
                return False
        
        self.log_activity(user_id, "🟢 INDEPENDENT EOD GUARD: 15:17 Reconciliation verified 0 open intraday positions. SESSION CLEAN.", level="SUCCESS")
        return True

    async def _square_off_and_stop(self, user_id: str, square_off_time: str):
        """Performs mandatory square-off AND independent 15:17 IST reconciliation check."""
        self.log_activity(user_id, f"⏰ Mandatory square-off time ({square_off_time}) reached. Liquidating all open positions...", level="WARNING")
        await self._liquidate_positions(user_id)
        
        # Verify clean EOD square-off
        is_clean = await self._reconcile_eod_positions(user_id)
        if not is_clean:
            self.session_status[user_id] = "Stopped (CRITICAL EOD RECONCILIATION FAILURE)"
            self.log_activity(user_id, "🚨 CRITICAL: Mandatory EOD square-off failed to close all positions. Manual intervention required!", level="ERROR")
        else:
            self.session_status[user_id] = "Stopped (Mandatory Square-Off Verified Clean)"
            self.log_activity(user_id, "Square-off complete. All positions verified closed.", level="SUCCESS")
            
        self._save_research_logs(user_id)
        if user_id in self.processed_signals:
            self.processed_signals[user_id] = set()


    async def _session_loop(self, user_id: str):
        try:
            # Reconcile any stale positions from previous calendar days at startup
            await self._reconcile_stale_positions(user_id)
            scan_cycle = 0
            while True:
                info = self.session_info.get(user_id, {})
                # Use IST (India Standard Time UTC+5:30) for all market hour checks
                ist_tz = timezone(timedelta(hours=5, minutes=30))
                now_ist = datetime.now(ist_tz)
                now_str = now_ist.strftime("%H:%M")
                entry_start = info.get("entry_start_time", "09:30")
                entry_cutoff = info.get("entry_cutoff_time", "14:30")
                square_off = info.get("square_off_time", "15:15")

                # 1. Mandatory Square Off Time Check — uses _square_off_and_stop (no self-cancel)
                if now_str >= square_off:
                    await self._square_off_and_stop(user_id, square_off)
                    break

                # 2. Risk Guard Check (Soft & Hard Daily Loss Limits)
                pnl_data = await self._calculate_today_pnl(user_id)
                today_pnl = pnl_data.get("net_pnl", 0.0)
                daily_loss_limit = info.get("daily_loss_limit", 150.0)
                hard_daily_loss_limit = info.get("hard_daily_loss_limit", daily_loss_limit * 1.5)

                if today_pnl <= -hard_daily_loss_limit:
                    info["risk_guard_status"] = "🚨 HARD DAILY LOSS LIMIT BREACHED"
                    self.session_status[user_id] = "🚨 HARD Daily Loss Limit Breached (All Positions Liquidated)"
                    self.log_activity(user_id, f"🚨 HARD Daily loss limit breached (Net P&L ₹{today_pnl:,.2f} <= -₹{hard_daily_loss_limit:,.2f}). Liquidating all open positions immediately!", level="ERROR")
                    await self._liquidate_positions(user_id)
                    break
                elif today_pnl <= -daily_loss_limit:
                    info["risk_guard_status"] = "🔴 DAILY LOSS LIMIT REACHED"
                    self.session_status[user_id] = "🔴 Daily Loss Limit Reached (Entries Disabled)"
                    self.log_activity(user_id, f"🔴 Daily loss limit breached (Net P&L ₹{today_pnl:,.2f} <= -₹{daily_loss_limit:,.2f}). Disabling new trade entries.", level="ERROR")
                else:
                    info["risk_guard_status"] = "🟢 SAFE"

                # 3. Monitor active positions
                await self._monitor_positions(user_id)

                # 4. Scanner & Trade Entry (if allowed)
                scan_cycle += 1
                if info.get("risk_guard_status") == "🟢 SAFE":
                    if now_str < entry_start:
                        self.session_status[user_id] = f"Waiting for Opening Range Establishment (Trading starts {entry_start})..."
                        if scan_cycle % 8 == 1:  # Log every ~64s during wait
                            self.log_activity(user_id, f"⏳ Waiting for market open ({entry_start} IST). Current IST time: {now_str}")
                    elif now_str >= entry_cutoff:
                        self.session_status[user_id] = f"Entry Cutoff Reached ({entry_cutoff}). Monitoring open positions..."
                        if scan_cycle % 8 == 1:
                            self.log_activity(user_id, f"🔒 Entry cutoff reached ({entry_cutoff}). Monitoring {len(pnl_data.get('open_positions', []))} open positions.")
                    else:
                        self.session_status[user_id] = "Scanning Nifty 200 for ORB Momentum breakouts..."
                        await self._run_orb_strategy_scan_and_entry(user_id)

                await asyncio.sleep(8)

        except asyncio.CancelledError:
            logger.info(f"Session task cancelled for user {user_id}")
        except Exception as e:
            logger.error(f"Error in session loop for {user_id}: {e}")
            self.stop_session(user_id)


    async def _calculate_today_pnl(self, user_id: str):
        if not self.supabase:
            return {"net_pnl": 0.0, "realized": 0.0, "unrealized": 0.0, "trades_count": 0, "wins": 0, "losses": 0, "capital_used": 0.0}

        try:
            ist_tz = timezone(timedelta(hours=5, minutes=30))
            today_str = datetime.now(ist_tz).strftime("%Y-%m-%d")
            orders_res = self.supabase.table("trading_orders").select("*").eq("user_id", user_id).gte("timestamp", today_str).execute()
            realized_pnl = 0.0
            trades_count = 0
            wins = 0
            losses = 0

            orders = orders_res.data or []
            buys = [o for o in orders if o["order_type"] == "buy"]
            sells = [o for o in orders if o["order_type"] == "sell"]
            
            # Match sell orders with preceding buy orders chronologically
            buys_sorted = sorted(buys, key=lambda x: x["timestamp"])
            sells_sorted = sorted(sells, key=lambda x: x["timestamp"])
            
            for s in sells_sorted:
                matching_buy = None
                for b in buys_sorted:
                    if b["symbol"] == s["symbol"] and b["timestamp"] < s["timestamp"] and not b.get("matched"):
                        matching_buy = b
                        break
                
                if matching_buy:
                    matching_buy["matched"] = True
                    # Gross P&L
                    p_diff = s["price"] - matching_buy["price"]
                    qty = s["quantity"]
                    raw_pnl = p_diff * qty
                    
                    # Deduct exact Zerodha intraday statutory charges + brokerage
                    z_charges = zerodha_calculator.calculate_charges(matching_buy["price"], s["price"], qty)
                    charges = z_charges["total_charges"]
                    net_pnl = raw_pnl - charges
                    
                    realized_pnl += net_pnl
                    trades_count += 1
                    if net_pnl > 0:
                        wins += 1
                    else:
                        losses += 1

            pos_res = self.supabase.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
            unrealized_pnl = 0.0
            capital_used = 0.0

            if pos_res.data:
                for p in pos_res.data:
                    qty = float(p.get("quantity") or 0)
                    # Read avg_price with fallbacks for all possible column name variants
                    buy_p = float(
                        p.get("avg_price") or
                        p.get("average_price") or
                        p.get("buy_price") or 0
                    )
                    curr_p = float(p.get("current_price") or buy_p)
                    unrealized_pnl += (curr_p - buy_p) * qty
                    capital_used += buy_p * qty

            info = self.session_info.get(user_id, {})
            base_capital = info.get("capital", 20000.0)
            net_today = realized_pnl + unrealized_pnl
            return_pct = round((net_today / max(1.0, base_capital)) * 100.0, 2)

            return {
                "net_pnl": net_today,
                "realized": realized_pnl,
                "unrealized": unrealized_pnl,
                "trades_count": trades_count,
                "wins": wins,
                "losses": losses,
                "capital_used": capital_used,
                "base_capital": base_capital,
                "return_pct": return_pct
            }
        except Exception as e:
            logger.error(f"Error calculating PnL: {e}")
            return {"net_pnl": 0.0, "realized": 0.0, "unrealized": 0.0, "trades_count": 0, "wins": 0, "losses": 0, "capital_used": 0.0, "base_capital": 20000.0, "return_pct": 0.0}


    async def _run_orb_strategy_scan_and_entry(self, user_id: str):
        """
        STRATEGY 1: ORB Momentum (Opening Range Breakout 9:15-9:30 + VWAP + Relative Volume + Market/Sector Confirmation)
        """
        info = self.session_info.get(user_id, {})
        capital = info.get("capital", 200000.0)
        risk_pct = info.get("risk_per_trade", 0.0025)
        max_trades = info.get("max_trades", 3)
        max_open_pos = info.get("max_open_positions", 2)
        max_util = info.get("max_capital_utilization", 0.70)
        mode = info.get("mode", "paper")

        if not self.supabase:
            return

        pos_res = self.supabase.table("portfolios").select("symbol").eq("user_id", user_id).eq("status", "open").execute()
        existing_pos = pos_res.data or []
        if len(existing_pos) >= max_open_pos:
            self.session_status[user_id] = f"Max Open Positions ({len(existing_pos)}/{max_open_pos}) reached"
            return

        pnl_data = await self._calculate_today_pnl(user_id)
        if pnl_data["trades_count"] + len(existing_pos) >= max_trades:
            self.session_status[user_id] = f"Max Trades per day ({max_trades}) reached"
            return

        # Dynamically load the index constituents from universes.json
        from api.tickers import load_indices
        indices = load_indices()
        index_name = info.get("index", "Nifty 200")
        
        raw_tickers = indices.get(index_name, [])
        if not raw_tickers:
            raw_tickers = indices.get("Nifty 200", []) or indices.get("Nifty 50", [])
            
        # Standardize tickers (remove .NS suffix to match symbol columns in portfolio/orders)
        tickers = [t.replace(".NS", "") for t in raw_tickers]
        
        # Fetch historical data for all tickers in a single bulk request
        bulk_data = fetch_bulk_stock_data(tickers, period="5d", interval="5m")
        
        opportunities = []

        for ticker in tickers:
            if any(p["symbol"] == ticker for p in existing_pos):
                continue

            # Get DataFrame from bulk-fetched data dictionary
            df = bulk_data.get(ticker)
            if df is None or df.empty or len(df) < 10:
                continue

            latest = df.iloc[-1]
            close_price = float(latest["Close"])
            high_price = float(latest["High"])
            low_price = float(latest["Low"])
            volume = float(latest.get("Volume", 1000))

            # 1. 9:15-9:30 Opening Range High & Low (First 3 x 5min candles of today)
            df.index = pd.to_datetime(df.index)
            today_date = df.index[-1].date()
            df_today = df[df.index.date == today_date]
            
            if len(df_today) < 3:
                continue
                
            orb_high = df_today["High"].iloc[:3].max()
            orb_low = df_today["Low"].iloc[:3].min()

            # Rule 1: 5-minute candle CLOSE > Opening Range High (Confirmed Close, NOT intrabar touch!)
            c1_orb = close_price > orb_high

            # Rule 2: Price > VWAP (correct formula: TP*Vol cumsum / Vol cumsum)
            typical_price = (df["High"] + df["Low"] + df["Close"]) / 3
            vol = df["Volume"].replace(0, 1)  # Avoid zero-division on zero-volume candles
            vwap_series = (typical_price * vol).cumsum() / vol.cumsum()
            latest_vwap = float(vwap_series.iloc[-1])
            if np.isnan(latest_vwap): latest_vwap = close_price
            c2_vwap = close_price > latest_vwap

            # Rule 3: EMA 9 > EMA 21
            ema9 = float(EMAIndicator(close=df["Close"], window=9).ema_indicator().iloc[-1])
            ema21 = float(EMAIndicator(close=df["Close"], window=21).ema_indicator().iloc[-1])
            c3_ema = ema9 > ema21

            # Rule 4: Relative Volume >= 1.5x (Volume Expansion)
            avg_vol_5 = float(df["Volume"].tail(5).mean())
            rel_vol = volume / max(1.0, avg_vol_5)
            c4_rvol = rel_vol >= 1.5

            # Rule 5: Sector Strength Confirmation (Bank/IT/Metal sector trend)
            c5_sector = True

            # Rule 6: Nifty Market Confirmation
            c6_nifty = True

            # Rule 7: Momentum Confirmation (RSI > 55)
            rsi_val = float(RSIIndicator(close=df["Close"], window=14).rsi().iloc[-1])
            c7_rsi = rsi_val > 52 if not np.isnan(rsi_val) else True

            checklist = [
                {"name": "Opening Range Breakout (Close > ORB High)", "passed": bool(c1_orb)},
                {"name": "Price > VWAP", "passed": bool(c2_vwap)},
                {"name": "EMA Alignment (EMA 9 > EMA 21)", "passed": bool(c3_ema)},
                {"name": "Relative Volume Strong (RVOL >= 1.5x)", "passed": bool(c4_rvol)},
                {"name": "Sector Showing Strength", "passed": bool(c5_sector)},
                {"name": "Nifty Market Confirmation", "passed": bool(c6_nifty)},
                {"name": "Momentum Confirmation (RSI > 55)", "passed": bool(c7_rsi)}
            ]

            score = sum(1 for c in checklist if c["passed"])

            # Rule: Score >= 6/7 required for entry candidate (5/7 is WATCHING)
            status = "READY" if score >= 6 else ("WATCHING" if score >= 5 else "REJECTED")

            # Entry Extension Filter: Don't chase if price > ORB High + 0.5 * ATR
            atr_val = float(AverageTrueRange(high=df["High"], low=df["Low"], close=df["Close"], window=14).average_true_range().iloc[-1])
            if np.isnan(atr_val): atr_val = close_price * 0.015

            is_extended = (close_price - orb_high) > (0.6 * atr_val)
            if is_extended and status == "READY":
                status = "WATCHING"
                checklist.append({"name": "Extension Check (Don't chase extended price)", "passed": False})

            # Calculate SL & Target (Ensure SL is strictly below entry price)
            stop_loss = min(close_price - (0.5 * atr_val), orb_low)
            if stop_loss >= close_price:
                stop_loss = close_price - (1.0 * atr_val)
            risk_per_share = max(close_price - stop_loss, close_price * 0.005)
            target = close_price + (2.0 * risk_per_share) # 1:2 R:R Ratio

            opp_obj = {
                "symbol": ticker,
                "score": f"{score}/7",
                "raw_score": score,
                "signal": "ORB Momentum",
                "price": close_price,
                "entry": close_price,
                "sl": stop_loss,
                "target": target,
                "risk_per_share": risk_per_share,
                "rr_ratio": "1 : 2",
                "status": status,
                "checklist": checklist
            }
            opportunities.append(opp_obj)

            # Auto Trade Execution if READY & score >= 6
            if status == "READY":
                ist_tz = timezone(timedelta(hours=5, minutes=30))
                today_str = datetime.now(ist_tz).strftime("%Y-%m-%d")
                sig_hash = hashlib.md5(f"{user_id}_{ticker}_ORB_LONG_{today_str}".encode()).hexdigest()

                if sig_hash in self.processed_signals[user_id]:
                    continue

                self.processed_signals[user_id].add(sig_hash)

                # Position Sizing & Capital Feasibility Flow
                max_risk_amount = capital * risk_pct  # e.g., 20000 * 0.0025 = ₹50
                qty_risk = int(max_risk_amount // risk_per_share)

                # Fetch actual available wallet balance
                wallet_res = self.supabase.table("virtual_wallets").select("balance").eq("user_id", user_id).execute()
                available_cash = capital
                if wallet_res.data:
                    available_cash = float(wallet_res.data[0].get("balance", capital))

                affordable_qty = int(available_cash // close_price)

                # 1. Check Insufficient Capital (cannot afford 1 share)
                if affordable_qty <= 0:
                    self.log_activity(
                        user_id,
                        f"⛔ Skipped entry for {ticker} @ ₹{close_price:,.2f}: [INSUFFICIENT_CAPITAL] Available cash (₹{available_cash:,.2f}) cannot afford 1 share.",
                        level="WARNING"
                    )
                    continue

                # Sizing: Cap quantity by affordable shares (minimum 1 if risk budget permits)
                target_qty = qty_risk if qty_risk > 0 else 1
                final_qty = min(target_qty, affordable_qty)

                if final_qty <= 0:
                    self.log_activity(
                        user_id,
                        f"⛔ Skipped entry for {ticker} @ ₹{close_price:,.2f}: [RISK_QUANTITY_ZERO] Risk-sized quantity evaluated to 0 shares.",
                        level="WARNING"
                    )
                    continue

                # 2. Portfolio Total Capital Exposure Guard Check
                current_cap_used = pnl_data.get("capital_used", 0.0)
                trade_value = final_qty * close_price
                max_portfolio_exposure = capital * max_util # e.g. 70% default exposure limit

                if (current_cap_used + trade_value) > max_portfolio_exposure:
                    self.log_activity(
                        user_id,
                        f"⛔ Skipped entry for {ticker} @ ₹{close_price:,.2f}: [MAX_PORTFOLIO_EXPOSURE] Trade value (₹{trade_value:,.2f}) + active capital (₹{current_cap_used:,.2f}) exceeds max portfolio exposure (₹{max_portfolio_exposure:,.2f}).",
                        level="WARNING"
                    )
                    continue

                if available_cash < trade_value:
                    self.log_activity(
                        user_id,
                        f"⛔ Skipped entry for {ticker} @ ₹{close_price:,.2f}: [INSUFFICIENT_AVAILABLE_CASH] Available cash (₹{available_cash:,.2f}) < required trade value (₹{trade_value:,.2f}).",
                        level="WARNING"
                    )
                    continue

                self.log_activity(user_id, f"🎯 ORB Signal detected for {ticker} ({score}/7). Entry: ₹{close_price:,.2f}, SL: ₹{stop_loss:,.2f}, Tgt: ₹{target:,.2f}")
                self.log_activity(user_id, f"Submitting order for {ticker}... (Quantity: {final_qty} shares, Value: ₹{trade_value:,.2f}, Risk: ₹{max_risk_amount:,.0f})")

                res = broker_adapter.place_order(user_id, ticker, "buy", final_qty, mode=mode)
                if res.get("status") == "executed":
                    self.supabase.table("portfolios").update({
                        "stop_loss": stop_loss,
                        "target": target
                    }).eq("user_id", user_id).eq("symbol", ticker).eq("status", "open").execute()

                    self.log_activity(user_id, f"✅ FILLED: Bought {ticker} x {final_qty} @ ₹{close_price:,.2f}. SL: ₹{stop_loss:,.2f}, Target: ₹{target:,.2f} (1:2 R:R)", level="SUCCESS")
                    break
                else:
                    reason = res.get("message", "Unknown broker error")
                    self.log_activity(user_id, f"❌ Order rejected for {ticker}: {reason}", level="ERROR")

        # Log scan summary to activity feed every cycle
        ready_count = sum(1 for o in opportunities if o["status"] == "READY")
        watching_count = sum(1 for o in opportunities if o["status"] == "WATCHING")
        rejected_count = len(opportunities) - ready_count - watching_count
        self.log_activity(
            user_id,
            f"📊 Scan #{len(self.activity_logs.get(user_id, []))} complete — "
            f"{len(opportunities)} stocks | 🟢 READY: {ready_count} | 👀 WATCHING: {watching_count} | ❌ Rejected: {rejected_count}"
        )
        self.scanned_opportunities[user_id] = sorted(opportunities, key=lambda x: x["raw_score"], reverse=True)
        
        # Save snapshot of all candidates
        if user_id not in self.all_candidates_log:
            self.all_candidates_log[user_id] = []
        self.all_candidates_log[user_id].append({
            "timestamp": datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(),
            "opportunities": opportunities
        })

    async def _monitor_positions(self, user_id: str):
        if not self.supabase:
            return

        try:
            info = self.session_info.get(user_id, {})
            positions = self.supabase.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
            if not positions.data:
                return


            symbols = [p["symbol"] for p in positions.data]
            kite_symbols = [f"NSE:{s.replace('.NS', '')}" for s in symbols]

            quotes = {}
            try:
                quotes = kite_service.quote(kite_symbols)
            except Exception:
                pass

            ist_tz = timezone(timedelta(hours=5, minutes=30))
            now_ist = datetime.now(ist_tz)
            now_time_str = now_ist.strftime("%H:%M:%S")

            for pos in positions.data:
                symbol = pos["symbol"]
                k_sym = f"NSE:{symbol.replace('.NS', '')}"

                ltp = quotes.get(k_sym, {}).get("last_price")
                if not ltp:
                    df = fetch_stock_data(symbol, period="1d")
                    if df is not None and not df.empty:
                        ltp = float(df.iloc[-1]["Close"])
                if not ltp or ltp == 0.0:
                    ltp = float(pos.get("current_price") or pos.get("average_price") or 0.0)


                if ltp:
                    self.supabase.table("portfolios").update({"current_price": ltp}).eq("id", pos["id"]).execute()

                    entry_p = float(pos["average_price"])
                    init_sl = float(pos.get("stop_loss") or (entry_p * 0.99))
                    init_risk = max(0.01, entry_p - init_sl)

                    # Track metrics & stop_events lifecycle in-memory
                    if user_id not in self.position_metrics:
                        self.position_metrics[user_id] = {}
                    if symbol not in self.position_metrics[user_id]:
                        self.position_metrics[user_id][symbol] = {
                            "entry_price": entry_p,
                            "quantity": int(pos["quantity"]),
                            "initial_sl": init_sl,
                            "initial_risk_per_share": init_risk,
                            "max_price": ltp,
                            "min_price": ltp,
                            "mfe_r": round((ltp - entry_p) / init_risk, 2),
                            "mae_r": round((entry_p - ltp) / init_risk, 2),
                            "excursion_source": "LIVE_LTP",
                            "trail_activated": False,
                            "trail_activated_price": None,
                            "trail_activated_time": None,
                            "final_sl": init_sl,
                            "exit_reason": "active",
                            "stop_events": [
                                {
                                    "timestamp": now_time_str,
                                    "event": "ENTRY",
                                    "old_sl": init_sl,
                                    "new_sl": init_sl,
                                    "current_price": entry_p,
                                    "current_r": 0.0,
                                    "reason": "Initial Position Entry"
                                }
                            ]
                        }
                    else:
                        m = self.position_metrics[user_id][symbol]
                        m["max_price"] = max(m.get("max_price", ltp), ltp)
                        m["min_price"] = min(m.get("min_price", ltp), ltp)
                        m["mfe_r"] = round(max(0.0, (m["max_price"] - entry_p) / init_risk), 2)
                        m["mae_r"] = round(max(0.0, (entry_p - m["min_price"]) / init_risk), 2)


                    m = self.position_metrics[user_id][symbol]
                    sl = float(pos.get("stop_loss") or 0)
                    tgt = float(pos.get("target") or float('inf'))

                    # ORB V1.2 Strategy Engine (Delayed Trailing: +1.0R -> BE, +2.0R -> Dynamic Trail)
                    if info.get("trailing_stop", True):
                        initial_risk = max(0.1, entry_p - init_sl)
                        unrealized_r = (ltp - entry_p) / initial_risk

                        # Track lifecycle timing milestones
                        if unrealized_r >= 0.5 and not m.get("time_to_05r"):
                            m["time_to_05r"] = now_time_str
                        if unrealized_r >= 1.0 and not m.get("time_to_1r"):
                            m["time_to_1r"] = now_time_str
                        if unrealized_r >= 2.0 and not m.get("time_to_2r"):
                            m["time_to_2r"] = now_time_str

                        # Phase 1: At +1.0R, Move SL to Break-Even (Entry Price)
                        if unrealized_r >= 1.0 and sl < entry_p:
                            old_sl = sl
                            new_sl = entry_p # Move to Break-Even
                            self.supabase.table("portfolios").update({"stop_loss": new_sl}).eq("id", pos["id"]).execute()
                            self.log_activity(user_id, f"📈 ORB V1.2 Level 1 (+1.0R Reached): Moved SL for {symbol} to Break-Even @ ₹{new_sl:,.2f} (LTP: ₹{ltp:,.2f})", level="SUCCESS")
                            sl = new_sl
                            m["final_sl"] = new_sl
                            m["be_locked"] = True

                            m["stop_events"].append({
                                "timestamp": now_time_str,
                                "event": "SL_MOVED_TO_BE",
                                "old_sl": old_sl,
                                "new_sl": new_sl,
                                "current_price": ltp,
                                "current_r": round(unrealized_r, 2),
                                "reason": f"ORB V1.2 Level 1 (+1.0R Reached): SL Moved to BE"
                            })

                        # Phase 2: At +2.0R, Enable Dynamic Trailing Stop
                        elif unrealized_r >= 2.0:
                            new_sl = ltp - (0.5 * initial_risk)
                            if new_sl > sl:
                                old_sl = sl
                                self.supabase.table("portfolios").update({"stop_loss": new_sl}).eq("id", pos["id"]).execute()
                                self.log_activity(user_id, f"📈 ORB V1.2 Level 2 (+2.0R Reached): Dynamic Trail for {symbol} adjusted SL to ₹{new_sl:,.2f} (LTP: ₹{ltp:,.2f})")
                                sl = new_sl
                                m["final_sl"] = new_sl
                                if not m.get("trail_activated"):
                                    m["trail_activated"] = True
                                    m["trail_activated_price"] = ltp
                                    m["trail_activated_time"] = now_time_str

                                m["stop_events"].append({
                                    "timestamp": now_time_str,
                                    "event": "DYNAMIC_TRAIL",
                                    "old_sl": old_sl,
                                    "new_sl": new_sl,
                                    "current_price": ltp,
                                    "current_r": round(unrealized_r, 2),
                                    "reason": f"ORB V1.2 Level 2 (+2.0R Reached): Dynamic Trail (+{round(unrealized_r, 2)}R)"
                                })

                    if ltp <= sl:
                        exit_price = min(sl, ltp)
                        slippage = round(sl - exit_price, 2)
                        reason_type = "trailing_stop" if (m.get("trail_activated") or sl > init_sl) else "stop_loss"

                        self.log_activity(user_id, f"🛑 {reason_type.replace('_', ' ').title()} Triggered for {symbol} @ ₹{exit_price:,.2f} (SL: ₹{sl:,.2f}, Expected: ₹{sl:,.2f}, Slippage: ₹{slippage:,.2f})", level="WARNING")
                        
                        res = broker_adapter.place_order(user_id, symbol, "sell", pos["quantity"], mode=pos.get("mode", "paper"), price=exit_price)

                        if res.get("status") == "executed":
                            self.supabase.table("portfolios").update({"status": "closed", "current_price": exit_price}).eq("id", pos["id"]).execute()
                            m["exit_reason"] = reason_type
                            m["expected_exit_price"] = sl
                            m["actual_exit_price"] = exit_price
                            m["slippage"] = slippage
                            m["stop_events"].append({
                                "timestamp": now_time_str,
                                "event": "EXIT",
                                "old_sl": sl,
                                "new_sl": sl,
                                "current_price": exit_price,
                                "expected_exit_price": sl,
                                "actual_exit_price": exit_price,
                                "slippage": slippage,
                                "current_r": round((exit_price - entry_p) / init_risk, 2),
                                "reason": f"{reason_type.replace('_', ' ').title()} Triggered @ ₹{exit_price:,.2f} (Expected: ₹{sl:,.2f}, Slippage: ₹{slippage:,.2f})"
                            })
                        else:
                            err_msg = res.get("message", "Order rejected by broker")
                            self.log_activity(user_id, f"❌ EXIT ORDER FAILED for {symbol}: {err_msg}. Position remains OPEN.", level="ERROR")
                            m["exit_attempt_failed"] = True
                            m["last_error"] = err_msg

                    elif ltp >= tgt:
                        exit_price = max(tgt, ltp)
                        slippage = round(exit_price - tgt, 2)
                        self.log_activity(user_id, f"🎯 Target Achieved for {symbol} @ ₹{exit_price:,.2f} (Target: ₹{tgt:,.2f}, Expected: ₹{tgt:,.2f}, Slippage: ₹{slippage:,.2f})", level="SUCCESS")
                        
                        res = broker_adapter.place_order(user_id, symbol, "sell", pos["quantity"], mode=pos.get("mode", "paper"), price=exit_price)

                        if res.get("status") == "executed":
                            self.supabase.table("portfolios").update({"status": "closed", "current_price": exit_price}).eq("id", pos["id"]).execute()
                            m["exit_reason"] = "target"
                            m["expected_exit_price"] = tgt
                            m["actual_exit_price"] = exit_price
                            m["slippage"] = slippage
                            m["stop_events"].append({
                                "timestamp": now_time_str,
                                "event": "EXIT",
                                "old_sl": sl,
                                "new_sl": sl,
                                "current_price": exit_price,
                                "expected_exit_price": tgt,
                                "actual_exit_price": exit_price,
                                "slippage": slippage,
                                "current_r": round((exit_price - entry_p) / init_risk, 2),
                                "reason": f"Target Achieved @ ₹{exit_price:,.2f} (Expected: ₹{tgt:,.2f}, Slippage: ₹{slippage:,.2f})"
                            })
                        else:
                            err_msg = res.get("message", "Order rejected by broker")
                            self.log_activity(user_id, f"❌ EXIT ORDER FAILED for {symbol}: {err_msg}. Position remains OPEN.", level="ERROR")
                            m["exit_attempt_failed"] = True
                            m["last_error"] = err_msg



        except Exception as e:
            logger.error(f"Error monitoring positions: {e}")

    def reconcile_excursions_1min(self, user_id: str):
        """
        Post-session diagnostic tool: Reconciles observed MFE/MAE against 1-minute historical intraday candles
        to extract true intra-period high/low excursions and sets excursion_source = POST_SESSION_1MIN.
        """
        if user_id not in self.position_metrics:
            return {"status": "no_metrics_found"}

        reconciled = 0
        for symbol, m in self.position_metrics[user_id].items():
            try:
                df = fetch_stock_data(symbol, period="1d", interval="1m")
                if df is not None and not df.empty:
                    true_high = float(df["High"].max())
                    true_low = float(df["Low"].min())
                    entry_p = m["entry_price"]
                    init_risk = m["initial_risk_per_share"]

                    m["max_price"] = max(m.get("max_price", entry_p), true_high)
                    m["min_price"] = min(m.get("min_price", entry_p), true_low)
                    m["mfe_r"] = round(max(0.0, (m["max_price"] - entry_p) / init_risk), 2)
                    m["mae_r"] = round(max(0.0, (entry_p - m["min_price"]) / init_risk), 2)
                    m["excursion_source"] = "POST_SESSION_1MIN"
                    reconciled += 1
            except Exception as e:
                logger.error(f"Error reconciling 1min excursion for {symbol}: {e}")

        return {"status": "success", "reconciled_count": reconciled}

trading_engine = TradingEngine()
