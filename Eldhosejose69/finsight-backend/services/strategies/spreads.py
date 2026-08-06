from typing import Dict, Any, List
import math
from services.strategies.base import OptionStrategy
from services.event_types import Signal, PortfolioState
from services.pricing_models.black_scholes import norm_cdf

class BullCallSpread(OptionStrategy):
    @property
    def name(self) -> str:
        return "Bull Call Spread"

    @property
    def difficulty(self) -> str:
        return "Advanced"

    def evaluate(self, signal: Signal, portfolio: PortfolioState, config: Dict[str, Any]) -> Dict[str, Any]:
        spot = signal.indicator_values.get("price", 100.0)
        iv = signal.indicator_values.get("iv", 0.20)
        dte = config.get("dte", 30)
        r = config.get("risk_free_rate", 0.07)
        lot_size = config.get("lot_size", 250)

        # Bull Call Spread: Bullish with low/medium IV
        score = 0
        audit = {}

        # ML Score (Weight: 30)
        ml_contrib = min(30, max(0, int(signal.ml_score * 30)))
        score += ml_contrib
        audit["ML Score"] = ml_contrib

        # RSI(2) (Weight: 20)
        rsi_val = signal.indicator_values.get("rsi_2", 50.0)
        rsi_contrib = 20 if rsi_val < 30 else 10
        score += rsi_contrib
        audit["RSI(2) Low"] = rsi_contrib

        # EMA200 (Weight: 15)
        above_ema = signal.indicator_values.get("above_ema200", 1.0)
        ema_contrib = 15 if above_ema == 1.0 else 5
        score += ema_contrib
        audit["EMA200 Trend"] = ema_contrib

        # IV Favorable (Weight: 15) - Spreads are good in medium IV
        iv_contrib = 15 if 0.15 <= iv <= 0.25 else 5
        score += iv_contrib
        audit["IV Medium Favorable"] = iv_contrib

        # Market Regime (Weight: 20) - Bull/Range
        regime = signal.regime.lower()
        regime_contrib = 20 if "bull" in regime else (10 if "sideway" in regime else 5)
        score += regime_contrib
        audit["Market Regime"] = regime_contrib

        recommend = score >= 60 and signal.direction == "bullish"
        action = "buy" if recommend else ("hold" if score >= 45 else "avoid")

        # Strikes: Buy ATM, Sell OTM (+5%)
        buy_strike = round(spot / 50.0) * 50.0
        sell_strike = round((spot * 1.05) / 50.0) * 50.0
        if sell_strike <= buy_strike:
            sell_strike = buy_strike + 50.0

        t = dte / 365.0
        
        # Calculate Buy Option Premium
        d1_buy = (math.log(spot / buy_strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
        d2_buy = d1_buy - iv * math.sqrt(t)
        buy_premium = spot * norm_cdf(d1_buy) - buy_strike * math.exp(-r * t) * norm_cdf(d2_buy)

        # Calculate Sell Option Premium
        d1_sell = (math.log(spot / sell_strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
        d2_sell = d1_sell - iv * math.sqrt(t)
        sell_premium = spot * norm_cdf(d1_sell) - sell_strike * math.exp(-r * t) * norm_cdf(d2_sell)

        net_premium = max(0.50, buy_premium - sell_premium)
        max_profit = (sell_strike - buy_strike - net_premium) * lot_size
        max_loss = net_premium * lot_size

        expected_return_pct = (max_profit / max_loss) * 100.0 if max_loss > 0 else 0.0
        pop_pct = int(norm_cdf(d2_buy) * 100) + 5
        pop_pct = min(90, max(10, pop_pct))

        return {
            "recommend": recommend,
            "confidence": score,
            "action": action,
            "strikes": [buy_strike, sell_strike],
            "expected_return": expected_return_pct,
            "worst_case": -100.0,
            "probability_of_profit": pop_pct,
            "risk_rating": "Medium",
            "audit_context": {
                "score_breakdown": audit,
                "reason": f"Bullish setup. Bull call spread limits max risk to premium net debit of ₹{net_premium:.2f} per share while locking in a potential {expected_return_pct:.1f}% return."
            }
        }

    def requirements(self, spot: float, lot_size: int) -> Dict[str, Any]:
        return {
            "capital_required": 10000.0,  # net debit buffer
            "collateral_required": 0.0,
            "margin_type": "Net Debit"
        }

    def risk_profile(self, spot: float, strikes: List[float], premium: float, lot_size: int) -> Dict[str, Any]:
        buy_strike = strikes[0]
        sell_strike = strikes[1]
        max_loss = premium * lot_size  # premium represents net debit here
        max_profit = (sell_strike - buy_strike - premium) * lot_size
        return {
            "max_loss": max_loss,
            "max_profit": max_profit,
            "breakeven": buy_strike + premium
        }


class BearPutSpread(OptionStrategy):
    @property
    def name(self) -> str:
        return "Bear Put Spread"

    @property
    def difficulty(self) -> str:
        return "Advanced"

    def evaluate(self, signal: Signal, portfolio: PortfolioState, config: Dict[str, Any]) -> Dict[str, Any]:
        spot = signal.indicator_values.get("price", 100.0)
        iv = signal.indicator_values.get("iv", 0.20)
        dte = config.get("dte", 30)
        r = config.get("risk_free_rate", 0.07)
        lot_size = config.get("lot_size", 250)

        # Bear Put Spread: Bearish with low/medium IV
        score = 0
        audit = {}

        # ML Score (Weight: 30)
        ml_contrib = min(30, max(0, int((1 - signal.ml_score) * 30)))
        score += ml_contrib
        audit["ML Bearish Score"] = ml_contrib

        # RSI(2) (Weight: 20)
        rsi_val = signal.indicator_values.get("rsi_2", 50.0)
        rsi_contrib = 20 if rsi_val > 70 else 10
        score += rsi_contrib
        audit["RSI(2) High"] = rsi_contrib

        # EMA200 (Weight: 15)
        above_ema = signal.indicator_values.get("above_ema200", 1.0)
        ema_contrib = 15 if above_ema == 0.0 else 5
        score += ema_contrib
        audit["EMA200 Trend"] = ema_contrib

        # IV Favorable (Weight: 15)
        iv_contrib = 15 if 0.15 <= iv <= 0.25 else 5
        score += iv_contrib
        audit["IV Medium Favorable"] = iv_contrib

        # Market Regime (Weight: 20) - Bear/Range
        regime = signal.regime.lower()
        regime_contrib = 20 if "bear" in regime or "panic" in regime else 5
        score += regime_contrib
        audit["Market Regime"] = regime_contrib

        recommend = score >= 60 and signal.direction == "bearish"
        action = "buy" if recommend else ("hold" if score >= 45 else "avoid")

        # Strikes: Buy ATM, Sell OTM (-5%)
        buy_strike = round(spot / 50.0) * 50.0
        sell_strike = round((spot * 0.95) / 50.0) * 50.0
        if sell_strike >= buy_strike:
            sell_strike = buy_strike - 50.0

        t = dte / 365.0
        
        # Calculate Buy Option Premium (Put)
        d1_buy = (math.log(spot / buy_strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
        d2_buy = d1_buy - iv * math.sqrt(t)
        buy_premium = buy_strike * math.exp(-r * t) * norm_cdf(-d2_buy) - spot * norm_cdf(-d1_buy)

        # Calculate Sell Option Premium (Put)
        d1_sell = (math.log(spot / sell_strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
        d2_sell = d1_sell - iv * math.sqrt(t)
        sell_premium = sell_strike * math.exp(-r * t) * norm_cdf(-d2_sell) - spot * norm_cdf(-d1_sell)

        net_premium = max(0.50, buy_premium - sell_premium)
        max_profit = (buy_strike - sell_strike - net_premium) * lot_size
        max_loss = net_premium * lot_size

        expected_return_pct = (max_profit / max_loss) * 100.0 if max_loss > 0 else 0.0
        pop_pct = int(norm_cdf(-d2_buy) * 100) + 5
        pop_pct = min(90, max(10, pop_pct))

        return {
            "recommend": recommend,
            "confidence": score,
            "action": action,
            "strikes": [buy_strike, sell_strike],
            "expected_return": expected_return_pct,
            "worst_case": -100.0,
            "probability_of_profit": pop_pct,
            "risk_rating": "Medium",
            "audit_context": {
                "score_breakdown": audit,
                "reason": f"Bearish setup. Bear put spread limits max risk to premium net debit of ₹{net_premium:.2f} per share, offering a potential {expected_return_pct:.1f}% return."
            }
        }

    def requirements(self, spot: float, lot_size: int) -> Dict[str, Any]:
        return {
            "capital_required": 10000.0,
            "collateral_required": 0.0,
            "margin_type": "Net Debit"
        }

    def risk_profile(self, spot: float, strikes: List[float], premium: float, lot_size: int) -> Dict[str, Any]:
        buy_strike = strikes[0]
        sell_strike = strikes[1]
        max_loss = premium * lot_size
        max_profit = (buy_strike - sell_strike - premium) * lot_size
        return {
            "max_loss": max_loss,
            "max_profit": max_profit,
            "breakeven": buy_strike - premium
        }
