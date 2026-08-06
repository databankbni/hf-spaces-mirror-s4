import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from database import supabase_client
from config import settings
from services.strategies import ALL_STRATEGIES
from services.event_types import Signal, PortfolioState
from services.market_regime import detect_market_regime
from services.feature_store import feature_store

logger = logging.getLogger(__name__)

# Strategy Profiles defining how factor weights are scaled or configured
STRATEGY_PROFILES = {
    "swing": {
        "ml_weight": 1.0,
        "rsi_weight": 1.0,
        "trend_weight": 1.0,
        "volume_weight": 1.0,
        "market_weight": 1.0,
        "iv_weight": 1.0
    },
    "aggressive": {
        "ml_weight": 1.3,
        "rsi_weight": 1.2,
        "trend_weight": 1.0,
        "volume_weight": 1.0,
        "market_weight": 1.2,
        "iv_weight": 0.5
    },
    "income": {
        "ml_weight": 0.5,
        "rsi_weight": 0.5,
        "trend_weight": 0.8,
        "volume_weight": 0.5,
        "market_weight": 1.0,
        "iv_weight": 1.8
    }
}

class StrategyEngine:
    def __init__(self):
        self.supabase = supabase_client
        self.strategies = ALL_STRATEGIES

    def get_portfolio_state(self, user_id: str) -> PortfolioState:
        """Retrieves user stock holdings to check options writing eligibility."""
        portfolio = PortfolioState(cash=0.0, positions={})
        if not self.supabase:
            return portfolio
            
        try:
            # Get open positions from portfolios table
            res = self.supabase.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
            for item in res.data:
                symbol = item["symbol"]
                portfolio.positions[symbol] = Position(
                    symbol=symbol,
                    quantity=item["quantity"],
                    entry_price=float(item["average_price"]),
                    current_price=float(item.get("current_price", item["average_price"]))
                )
        except Exception as e:
            logger.error(f"Error fetching portfolio for strategy_engine: {e}")
            
        return portfolio

    def select_best_strategy(
        self,
        symbol: str,
        user_id: str,
        indicators: Dict[str, float],
        profile_name: str = "swing"
    ) -> List[Dict[str, Any]]:
        """
        Evaluates all option strategy plugins on a stock signal
        and returns recommended options actions.
        """
        # 1. Fetch current market regime
        SYMBOL_MAP = {
            "NIFTY": "^NSEI",
            "BANKNIFTY": "^NSEBANK",
            "NIFTY100": "^CNX100",
            "NIFTY200": "^CNX200",
            "NIFTY500": "MONIFTY500.NS",
            "FINNIFTY": "NIFTY_FIN_SERVICE.NS",
            "MIDCPNIFTY": "^NSEMDCP50",
            "RELIANCE": "RELIANCE.NS",
            "TCS": "TCS.NS"
        }
        ticker = SYMBOL_MAP.get(symbol.upper(), "^NSEI")
        regime_data = detect_market_regime(ticker)
        market_regime = regime_data.get("regime", "Sideways")

        # 2. Get user portfolio state
        portfolio = self.get_portfolio_state(user_id)

        # 3. Detect stock direction from indicators/ML score
        ml_score = indicators.get("ml_score", 0.5)
        if ml_score >= 0.70:
            direction = "bullish"
        elif ml_score <= 0.35:
            direction = "bearish"
        else:
            direction = "neutral"

        # 4. Construct Signal
        date_str = datetime.utcnow().date().isoformat()
        signal = Signal(
            date=date_str,
            symbol=symbol,
            ml_score=ml_score,
            regime=market_regime,
            direction=direction,
            indicator_values=indicators
        )

        # Cache features in Feature Store
        feature_store.save_features(symbol, date_str, indicators)

        recommendations = []
        config = {
            "dte": 30,
            "risk_free_rate": 0.07,
            "lot_size": indicators.get("lot_size", 250)
        }

        # 5. Evaluate each strategy
        for strategy in self.strategies:
            try:
                res = strategy.evaluate(signal, portfolio, config)
                
                # Apply Strategy Profile Multipliers to the confidence score
                prof = STRATEGY_PROFILES.get(profile_name.lower(), STRATEGY_PROFILES["swing"])
                score_breakdown = res["audit_context"]["score_breakdown"]
                
                adjusted_score = 0
                adjusted_breakdown = {}
                
                # Apply weights
                for factor, val in score_breakdown.items():
                    factor_lower = factor.lower()
                    weight = 1.0
                    if "ml" in factor_lower:
                        weight = prof["ml_weight"]
                    elif "rsi" in factor_lower:
                        weight = prof["rsi_weight"]
                    elif "ema" in factor_lower:
                        weight = prof["trend_weight"]
                    elif "vol" in factor_lower:
                        weight = prof["volume_weight"]
                    elif "market" in factor_lower:
                        weight = prof["market_weight"]
                    elif "iv" in factor_lower:
                        weight = prof["iv_weight"]
                        
                    wt_val = int(val * weight)
                    adjusted_score += wt_val
                    adjusted_breakdown[factor] = wt_val
                    
                adjusted_score = min(100, adjusted_score)
                res["confidence"] = adjusted_score
                res["audit_context"]["score_breakdown"] = adjusted_breakdown
                
                # Re-check cutoff based on adjusted score
                res["recommend"] = adjusted_score >= 60 and res["action"] in ["buy", "sell"]
                
                # Generate AI Narrative Explanation
                from services.ai_narrative import generate_strategy_narrative
                ai_reason = generate_strategy_narrative(symbol, strategy.name, adjusted_score, indicators)
                res["audit_context"]["reason"] = ai_reason
                
                # Retrieve requirements and risk details
                reqs = strategy.requirements(signal.indicator_values.get("price", 100.0), config["lot_size"])
                risk = strategy.risk_profile(
                    signal.indicator_values.get("price", 100.0),
                    res["strikes"],
                    res["expected_return"],  # placeholder premium
                    config["lot_size"]
                )

                rec_item = {
                    "strategy_name": strategy.name,
                    "difficulty": strategy.difficulty,
                    "recommend": res["recommend"],
                    "confidence": res["confidence"],
                    "action": res["action"],
                    "strikes": res["strikes"],
                    "expected_return": res["expected_return"],
                    "worst_case": res["worst_case"],
                    "probability_of_profit": res["probability_of_profit"],
                    "risk_rating": res["risk_rating"],
                    "capital_required": reqs["capital_required"],
                    "max_loss": risk["max_loss"],
                    "max_profit": risk["max_profit"],
                    "breakeven": risk["breakeven"],
                    "audit_context": res["audit_context"],
                    "versions": {
                        "signal_engine_version": settings.SIGNAL_ENGINE_VERSION,
                        "strategy_engine_version": settings.STRATEGY_ENGINE_VERSION,
                        "pricing_engine_version": settings.PRICING_ENGINE_VERSION,
                        "backtest_engine_version": settings.BACKTEST_ENGINE_VERSION
                    }
                }

                # 6. Save audit trail history in database
                if self.supabase and res["recommend"]:
                    self._save_audit_trail(user_id, symbol, rec_item)

                recommendations.append(rec_item)
            except Exception as e:
                logger.error(f"Error evaluating strategy {strategy.name} on {symbol}: {e}")

        # Sort recommendations by confidence score descending
        return sorted(recommendations, key=lambda x: x["confidence"], reverse=True)

    def _save_audit_trail(self, user_id: str, symbol: str, rec: Dict[str, Any]) -> None:
        try:
            self.supabase.table("option_strategy_history").insert({
                "date": datetime.utcnow().isoformat(),
                "underlying": symbol,
                "strategy": rec["strategy_name"],
                "confidence": rec["confidence"],
                "expected_return": rec["expected_return"],
                "worst_case": rec["worst_case"],
                "pop_pct": rec["probability_of_profit"],
                "risk_rating": rec["risk_rating"],
                "iv_regime": "high" if rec["confidence"] > 70 else "medium", # inferred
                "market_regime": detect_market_regime().get("regime", "Sideways"),
                "entry_premium": 0.0, # Filled at entry time
                "exit_premium": 0.0,
                "audit_context": rec["audit_context"],
                "signal_engine_version": rec["versions"]["signal_engine_version"],
                "strategy_engine_version": rec["versions"]["strategy_engine_version"],
                "pricing_engine_version": rec["versions"]["pricing_engine_version"],
                "backtest_engine_version": rec["versions"]["backtest_engine_version"]
            }).execute()
        except Exception as e:
            logger.error(f"Failed database audit trail logging: {e}")

# Helper placeholder class for imports
class Position:
    def __init__(self, symbol: str, quantity: int, entry_price: float, current_price: float):
        self.symbol = symbol
        self.quantity = quantity
        self.entry_price = entry_price
        self.current_price = current_price

# Singleton instance
strategy_engine = StrategyEngine()
