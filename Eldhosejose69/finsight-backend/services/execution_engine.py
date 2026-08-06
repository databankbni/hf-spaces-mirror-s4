import logging
from datetime import datetime
from typing import Dict, Any, List
from database import supabase_client
from services.risk_engine import risk_engine

logger = logging.getLogger(__name__)

class ExecutionEngine:
    def __init__(self):
        self.supabase = supabase_client

    def execute_option_order(
        self,
        user_id: str,
        contract_symbol: str,
        order_type: str,  # 'buy' or 'sell'
        quantity: int,
        price: float,
        vega: float = 0.0,
        mode: str = "paper",  # 'paper' or 'live'
        risk_profile: str = "balanced"  # 'conservative', 'balanced', 'aggressive'
    ) -> Dict[str, Any]:
        """
        Executes a paper or live options trade.
        """
        if mode == "live":
            # For live execution, forward to broker connection
            # We enforce risk controls even for live orders.
            risk = risk_engine.validate_option_order(user_id, contract_symbol, quantity, price, vega)
            if not risk["allowed"]:
                return {"status": "rejected", "message": risk["reason"]}
            
            # Forward to broker adapter placeholder
            from services.broker_adapter import BrokerAdapter
            adapter = BrokerAdapter()
            return adapter.place_order(user_id, contract_symbol, order_type, quantity, mode="live")

        # --- PAPER TRADING EXECUTION PATH ---
        if not self.supabase:
            return {"status": "error", "message": "Database disconnected"}

        try:
            # 1. Run Risk Checks
            risk = risk_engine.validate_option_order(user_id, contract_symbol, quantity, price, vega)
            if not risk["allowed"]:
                return {"status": "rejected", "message": risk["reason"]}

            # 2. Retrieve Contract metadata from option_contracts
            contract_res = self.supabase.table("option_contracts").select("*").eq("symbol", contract_symbol).execute()
            if not contract_res.data:
                # If metadata not found, auto-insert standard mock contract for sandbox
                lot_size = 250 if "NIFTY" in contract_symbol else 125
                ins_res = self.supabase.table("option_contracts").insert({
                    "symbol": contract_symbol,
                    "underlying": contract_symbol.split("26")[0], # mock parsing
                    "expiry": "2026-07-26",
                    "strike": 22000.0,
                    "instrument_type": "CE" if "CE" in contract_symbol else "PE",
                    "lot_size": lot_size
                }).execute()
                contract = ins_res.data[0]
            else:
                contract = contract_res.data[0]

            # 3. Retrieve wallet balance
            wallet_res = self.supabase.table("virtual_wallets").select("*").eq("user_id", user_id).execute()
            if not wallet_res.data:
                return {"status": "error", "message": "Virtual wallet not found"}
            
            wallet = wallet_res.data[0]
            balance = float(wallet["balance"])
            lot_size = contract["lot_size"]
            total_premium = price * quantity * lot_size
            transaction_cost = 20.0  # flat brokerage

            if order_type.lower() == "buy":
                if balance < (total_premium + transaction_cost):
                    return {"status": "rejected", "message": "Insufficient virtual balance"}

                # Deduct balance
                new_balance = balance - (total_premium + transaction_cost)
                self.supabase.table("virtual_wallets").update({"balance": new_balance}).eq("id", wallet["id"]).execute()

                # Log Transaction
                self.supabase.table("virtual_transactions").insert({
                    "wallet_id": wallet["id"],
                    "amount": total_premium + transaction_cost,
                    "transaction_type": "trade_buy"
                }).execute()

                # Create Open Position
                self.supabase.table("option_positions").insert({
                    "user_id": user_id,
                    "contract_id": contract["id"],
                    "quantity": quantity,
                    "average_price": price,
                    "current_price": price,
                    "status": "open",
                    "mode": "paper",
                    "stop_loss": self._get_default_stop_loss(price, risk_profile),
                    "target": self._get_default_target(price, risk_profile),
                    "iv": contract.get("iv", 0.20)
                }).execute()

                # Log Order History
                self.supabase.table("option_orders").insert({
                    "user_id": user_id,
                    "contract_id": contract["id"],
                    "order_type": "buy",
                    "status": "executed",
                    "price": price,
                    "quantity": quantity,
                    "mode": "paper"
                }).execute()

                return {
                    "status": "executed",
                    "message": f"Paper BUY executed: {quantity} lots of {contract_symbol} at ₹{price:.2f}"
                }

            else:  # 'sell' (closing position)
                # Query open position
                pos_res = self.supabase.table("option_positions")\
                    .select("*")\
                    .eq("user_id", user_id)\
                    .eq("contract_id", contract["id"])\
                    .eq("status", "open")\
                    .execute()
                
                if not pos_res.data:
                    return {"status": "error", "message": "No open position to sell"}

                position = pos_res.data[0]
                entry_val = float(position["average_price"]) * quantity * lot_size
                exit_val = price * quantity * lot_size
                pnl = exit_val - entry_val

                # Add to cash balance
                new_balance = balance + (exit_val - transaction_cost)
                self.supabase.table("virtual_wallets").update({"balance": new_balance}).eq("id", wallet["id"]).execute()

                # Log P&L Transaction
                self.supabase.table("virtual_transactions").insert({
                    "wallet_id": wallet["id"],
                    "amount": abs(pnl),
                    "transaction_type": "trade_profit" if pnl >= 0 else "trade_loss"
                }).execute()

                # Update Position to closed
                self.supabase.table("option_positions").update({
                    "status": "closed",
                    "current_price": price,
                    "realized_pnl": pnl,
                    "updated_at": datetime.utcnow().isoformat()
                }).eq("id", position["id"]).execute()

                # Log Order History
                self.supabase.table("option_orders").insert({
                    "user_id": user_id,
                    "contract_id": contract["id"],
                    "order_type": "sell",
                    "status": "executed",
                    "price": price,
                    "quantity": quantity,
                    "mode": "paper"
                }).execute()

                return {
                    "status": "executed",
                    "message": f"Paper SELL executed: Closed {quantity} lots of {contract_symbol} at ₹{price:.2f}. P&L: ₹{pnl:.2f}"
                }

        except Exception as e:
            logger.error(f"Error executing options paper trade: {e}")
            return {"status": "error", "message": f"Execution error: {str(e)}"}

    def monitor_and_execute_exits(self, user_id: str, current_contract_prices: Dict[str, float]) -> None:
        """
        Runs position monitoring. Automatically closes open positions
        if they cross their profit target or stop loss limits.
        """
        if not self.supabase:
            return

        try:
            # Query open paper positions
            pos_res = self.supabase.table("option_positions").select("*, option_contracts(symbol)").eq("user_id", user_id).eq("status", "open").execute()
            
            for pos in pos_res.data:
                symbol = pos["option_contracts"]["symbol"]
                current_price = current_contract_prices.get(symbol)
                
                if current_price is None:
                    continue

                # Reprice position in database
                self.supabase.table("option_positions").update({
                    "current_price": current_price,
                    "unrealized_pnl": (current_price - float(pos["average_price"])) * float(pos["quantity"]) * 250.0  # assumed lot
                }).eq("id", pos["id"]).execute()

                # Check Targets / Stops
                avg_price = float(pos["average_price"])
                stop_loss = float(pos.get("stop_loss") or 0.0)
                target = float(pos.get("target") or 99999.0)

                # For BUY positions:
                # Target hit: current_price >= target
                # Stop loss hit: current_price <= stop_loss
                if current_price >= target or current_price <= stop_loss:
                    reason = "Target Hit" if current_price >= target else "Stop Loss Hit"
                    logger.info(f"Auto-exit triggered for {symbol} position. Reason: {reason}.")
                    self.execute_option_order(
                        user_id=user_id,
                        contract_symbol=symbol,
                        order_type="sell",
                        quantity=pos["quantity"],
                        price=current_price,
                        mode="paper"
                    )
        except Exception as e:
            logger.error(f"Error in options exit monitoring: {e}")

    def _get_default_stop_loss(self, entry_price: float, risk_profile: str) -> float:
        profile = risk_profile.lower()
        if profile == "conservative":
            return entry_price * 0.80  # 20% stop loss
        elif profile == "balanced":
            return entry_price * 0.75  # 25% stop loss
        return entry_price * 0.60      # 40% stop loss for aggressive

    def _get_default_target(self, entry_price: float, risk_profile: str) -> float:
        profile = risk_profile.lower()
        if profile == "conservative":
            return entry_price * 1.30  # 30% profit target
        elif profile == "balanced":
            return entry_price * 1.50  # 50% profit target
        return entry_price * 2.00      # 100% target for aggressive

# Singleton instance
execution_engine = ExecutionEngine()
