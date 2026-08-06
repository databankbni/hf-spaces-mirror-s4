import logging
from typing import Dict, Any, List
from database import supabase_client

logger = logging.getLogger(__name__)

# Default risk limits configuration
RISK_LIMITS = {
    "max_portfolio_heat": 0.20,      # Max 20% of total equity allocated to options premium
    "max_sector_exposure_pct": 0.30, # Max 30% exposure in a single sector
    "max_positions_per_sector": 3,   # Max 3 open option positions in same sector
    "daily_loss_limit": 5000.0,      # Max ₹5,000 loss per day
    "max_vega_pct": 0.05             # Max Vega exposure relative to portfolio value
}

class RiskEngine:
    def __init__(self):
        self.supabase = supabase_client

    def validate_option_order(
        self,
        user_id: str,
        symbol: str,
        quantity: int,
        premium: float,
        vega: float,
        sector: str = "Technology"
    ) -> Dict[str, Any]:
        """
        Validates if an option order complies with the system risk parameters.
        Returns: {"allowed": bool, "reason": str}
        """
        if not self.supabase:
            return {"allowed": True, "reason": "Database offline - skipping risk checks"}

        try:
            # 1. Fetch virtual wallet state
            wallet_res = self.supabase.table("virtual_wallets").select("*").eq("user_id", user_id).execute()
            if not wallet_res.data:
                return {"allowed": False, "reason": "Virtual wallet not found"}
            
            wallet = wallet_res.data[0]
            balance = float(wallet["balance"])
            order_cost = premium * quantity

            # 2. Check Portfolio Heat (Position Sizing)
            # Find current open positions total value
            pos_res = self.supabase.table("option_positions").select("*").eq("user_id", user_id).eq("status", "open").execute()
            open_positions = pos_res.data
            
            current_allocated = sum(float(p["quantity"]) * float(p.get("current_price") or p["average_price"]) for p in open_positions)
            total_portfolio_value = balance + current_allocated
            
            if (current_allocated + order_cost) > (total_portfolio_value * RISK_LIMITS["max_portfolio_heat"]):
                return {
                    "allowed": False,
                    "reason": f"Risk Block: Order cost ₹{order_cost:.2f} exceeds the max portfolio heat limit of {RISK_LIMITS['max_portfolio_heat']*100}%."
                }

            # 3. Check Sector Concentration
            # Retrieve sector mapping from database or default to input
            sector_counts = 0
            for pos in open_positions:
                pos_symbol = pos.get("symbol", "")
                # Quick lookup if we store symbol details or query. Assume simple string matching sector
                # For high fidelity, we'd query stock details.
                if pos.get("sector") == sector:
                    sector_counts += 1

            if (sector_counts + 1) > RISK_LIMITS["max_positions_per_sector"]:
                return {
                    "allowed": False,
                    "reason": f"Risk Block: Sector '{sector}' has {sector_counts} active positions, exceeding the sector concentration limit ({RISK_LIMITS['max_positions_per_sector']} positions)."
                }

            # 4. Check Daily Loss Limit
            # Sum realized losses today in virtual transactions
            today_str = datetime.utcnow().date().isoformat()
            tx_res = self.supabase.table("virtual_transactions")\
                .select("*")\
                .eq("wallet_id", wallet["id"])\
                .gte("timestamp", today_str)\
                .execute()
                
            daily_loss = 0.0
            for tx in tx_res.data:
                if tx["transaction_type"] in ["trade_loss"]:
                    daily_loss += abs(float(tx["amount"]))

            if daily_loss >= RISK_LIMITS["daily_loss_limit"]:
                return {
                    "allowed": False,
                    "reason": f"Risk Block: Daily realized loss of ₹{daily_loss:.2f} has hit the daily risk circuit limit (₹{RISK_LIMITS['daily_loss_limit']:.2f})."
                }

            # 5. Check Vega Exposure
            total_vega = sum(float(p.get("vega", 0)) * float(p["quantity"]) for p in open_positions)
            order_vega = vega * quantity
            if (total_vega + order_vega) > (total_portfolio_value * RISK_LIMITS["max_vega_pct"]):
                return {
                    "allowed": False,
                    "reason": "Risk Block: Vega exposure threshold exceeded."
                }

            return {"allowed": True, "reason": "Risk check: Passed"}

        except Exception as e:
            logger.error(f"Error in risk_engine validation: {e}")
            return {"allowed": False, "reason": f"Error running risk validations: {str(e)}"}

# Singleton instance
risk_engine = RiskEngine()

# Placeholder import helper
from datetime import datetime
