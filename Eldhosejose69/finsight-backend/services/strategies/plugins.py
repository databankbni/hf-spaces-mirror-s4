from typing import Dict, Any, List
import math
from services.strategies.base import OptionStrategy
from services.event_types import Signal, PortfolioState
from services.pricing_models.black_scholes import norm_cdf

class BuyCall(OptionStrategy):
    @property
    def name(self) -> str:
        return "Buy ATM Call"

    @property
    def difficulty(self) -> str:
        return "Beginner"

    def evaluate(self, signal: Signal, portfolio: PortfolioState, config: Dict[str, Any]) -> Dict[str, Any]:
        spot = signal.indicator_values.get("price", 100.0)
        iv = signal.indicator_values.get("iv", 0.20)
        pcr = signal.indicator_values.get("pcr", 1.0)
        dte = config.get("dte", 30)
        r = config.get("risk_free_rate", 0.07)

        # 1. Multi-factor Confidence Scorer
        score = 0
        audit = {}

        # Factor A: ML Score (Weight: 30)
        ml_contrib = min(30, max(0, int(signal.ml_score * 30)))
        score += ml_contrib
        audit["ML Score"] = ml_contrib

        # Factor B: RSI(2) Oversold (Weight: 20)
        rsi_val = signal.indicator_values.get("rsi_2", 50.0)
        rsi_contrib = 0
        if rsi_val < 15:
            rsi_contrib = 20
        elif rsi_val < 30:
            rsi_contrib = 10
        score += rsi_contrib
        audit["RSI(2) Oversold"] = rsi_contrib

        # Factor C: EMA200 Trend (Weight: 15)
        above_ema = signal.indicator_values.get("above_ema200", 1.0)
        ema_contrib = 15 if above_ema == 1.0 else 0
        score += ema_contrib
        audit["EMA200 Trend"] = ema_contrib

        # Factor D: Volume Confirmation (Weight: 10)
        vol_surge = signal.indicator_values.get("volume_surge", 0.0)
        vol_contrib = 10 if vol_surge == 1.0 else 0
        score += vol_contrib
        audit["Volume Surge"] = vol_contrib

        # Factor E: Market Regime (Weight: 15)
        regime = signal.regime.lower()
        regime_contrib = 0
        if "bull" in regime:
            regime_contrib = 15
        elif "sideway" in regime or "range" in regime:
            regime_contrib = 5
        score += regime_contrib
        audit["Market Regime"] = regime_contrib

        # Factor F: IV Favorability (Weight: 10)
        # Buying calls is favored in Low IV
        iv_contrib = 0
        if iv < 0.15:
            iv_contrib = 10
        elif iv < 0.25:
            iv_contrib = 5
        score += iv_contrib
        audit["IV Favorable"] = iv_contrib

        # Strategy decision
        recommend = score >= 60 and signal.direction == "bullish"
        action = "buy" if recommend else ("hold" if score >= 45 else "avoid")

        # Estimate Premium ATM
        strike = round(spot / 50.0) * 50.0  # nearest 50 strike
        t = dte / 365.0
        d1 = (math.log(spot / strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
        d2 = d1 - iv * math.sqrt(t)
        
        # Black-Scholes estimate
        call_premium = spot * norm_cdf(d1) - strike * math.exp(-r * t) * norm_cdf(d2)
        call_premium = max(0.50, call_premium)

        # Expected Move
        exp_move = spot * iv * math.sqrt(t)
        expected_spot = spot + exp_move
        expected_value = max(0.0, expected_spot - strike)
        expected_return_pct = ((expected_value - call_premium) / call_premium) * 100.0

        # Probability of Profit (POP) is approx norm_cdf(d2)
        pop_pct = int(norm_cdf(d2) * 100)

        return {
            "recommend": recommend,
            "confidence": score,
            "action": action,
            "strikes": [strike],
            "expected_return": expected_return_pct,
            "worst_case": -100.0,
            "probability_of_profit": pop_pct,
            "risk_rating": "High",
            "audit_context": {
                "score_breakdown": audit,
                "reason": f"Bullish underlying trend with confidence score {score}/100. Low Implied Volatility ({iv * 100:.1f}%) makes Call buying cheap."
            }
        }

    def requirements(self, spot: float, lot_size: int) -> Dict[str, Any]:
        return {
            "capital_required": 10000.0,  # Estimated premium buffer
            "collateral_required": 0.0,
            "margin_type": "None"
        }

    def risk_profile(self, spot: float, strikes: List[float], premium: float, lot_size: int) -> Dict[str, Any]:
        strike = strikes[0]
        max_loss = premium * lot_size
        return {
            "max_loss": max_loss,
            "max_profit": "Unlimited",
            "breakeven": strike + premium
        }


class BuyPut(OptionStrategy):
    @property
    def name(self) -> str:
        return "Buy ATM Put"

    @property
    def difficulty(self) -> str:
        return "Beginner"

    def evaluate(self, signal: Signal, portfolio: PortfolioState, config: Dict[str, Any]) -> Dict[str, Any]:
        spot = signal.indicator_values.get("price", 100.0)
        iv = signal.indicator_values.get("iv", 0.20)
        dte = config.get("dte", 30)
        r = config.get("risk_free_rate", 0.07)

        # Multi-factor Confidence
        score = 0
        audit = {}

        # ML Score (Weight: 30)
        ml_contrib = min(30, max(0, int((1 - signal.ml_score) * 30)))  # Higher score for bearish ML
        score += ml_contrib
        audit["ML Bearish Score"] = ml_contrib

        # RSI(2) Overbought (Weight: 20)
        rsi_val = signal.indicator_values.get("rsi_2", 50.0)
        rsi_contrib = 20 if rsi_val > 85 else (10 if rsi_val > 70 else 0)
        score += rsi_contrib
        audit["RSI(2) Overbought"] = rsi_contrib

        # EMA200 Trend (Weight: 15)
        above_ema = signal.indicator_values.get("above_ema200", 1.0)
        ema_contrib = 15 if above_ema == 0.0 else 0  # Below EMA is bearish
        score += ema_contrib
        audit["EMA200 Bearish Trend"] = ema_contrib

        # Volume Confirmation (Weight: 10)
        vol_surge = signal.indicator_values.get("volume_surge", 0.0)
        vol_contrib = 10 if vol_surge == 1.0 else 0
        score += vol_contrib
        audit["Volume Surge"] = vol_contrib

        # Market Regime (Weight: 15)
        regime = signal.regime.lower()
        regime_contrib = 15 if "bear" in regime or "panic" in regime else (5 if "sideway" in regime else 0)
        score += regime_contrib
        audit["Market Regime"] = regime_contrib

        # IV Favorability (Weight: 10)
        iv_contrib = 10 if iv < 0.15 else (5 if iv < 0.25 else 0)
        score += iv_contrib
        audit["IV Favorable"] = iv_contrib

        recommend = score >= 60 and signal.direction == "bearish"
        action = "buy" if recommend else ("hold" if score >= 45 else "avoid")

        strike = round(spot / 50.0) * 50.0
        t = dte / 365.0
        d1 = (math.log(spot / strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
        d2 = d1 - iv * math.sqrt(t)

        put_premium = strike * math.exp(-r * t) * norm_cdf(-d2) - spot * norm_cdf(-d1)
        put_premium = max(0.50, put_premium)

        exp_move = spot * iv * math.sqrt(t)
        expected_spot = spot - exp_move
        expected_value = max(0.0, strike - expected_spot)
        expected_return_pct = ((expected_value - put_premium) / put_premium) * 100.0

        # POP for Put is approx norm_cdf(-d2)
        pop_pct = int(norm_cdf(-d2) * 100)

        return {
            "recommend": recommend,
            "confidence": score,
            "action": action,
            "strikes": [strike],
            "expected_return": expected_return_pct,
            "worst_case": -100.0,
            "probability_of_profit": pop_pct,
            "risk_rating": "High",
            "audit_context": {
                "score_breakdown": audit,
                "reason": f"Bearish outlook on underlying. Buying ATM Put is favorable due to lower Implied Volatility ({iv * 100:.1f}%)."
            }
        }

    def requirements(self, spot: float, lot_size: int) -> Dict[str, Any]:
        return {
            "capital_required": 10000.0,
            "collateral_required": 0.0,
            "margin_type": "None"
        }

    def risk_profile(self, spot: float, strikes: List[float], premium: float, lot_size: int) -> Dict[str, Any]:
        strike = strikes[0]
        max_loss = premium * lot_size
        return {
            "max_loss": max_loss,
            "max_profit": (strike - premium) * lot_size,
            "breakeven": strike - premium
        }


class CoveredCall(OptionStrategy):
    @property
    def name(self) -> str:
        return "Covered Call"

    @property
    def difficulty(self) -> str:
        return "Intermediate"

    def evaluate(self, signal: Signal, portfolio: PortfolioState, config: Dict[str, Any]) -> Dict[str, Any]:
        spot = signal.indicator_values.get("price", 100.0)
        iv = signal.indicator_values.get("iv", 0.20)
        symbol = signal.symbol
        dte = config.get("dte", 30)
        r = config.get("risk_free_rate", 0.07)
        lot_size = config.get("lot_size", 250)

        # Covered Call is only available if user holds >= lot_size of underlying
        user_qty = 0
        if portfolio and symbol in portfolio.positions:
            user_qty = portfolio.positions[symbol].quantity
        
        eligible = user_qty >= lot_size

        score = 0
        audit = {}

        # ML Score (Weight: 30) - Neutral/bullish is good
        ml_contrib = 20 if 0.4 <= signal.ml_score <= 0.75 else (10 if signal.ml_score > 0.75 else 5)
        score += ml_contrib
        audit["ML Scoring"] = ml_contrib

        # RSI(2) Favorable (Weight: 20)
        rsi_val = signal.indicator_values.get("rsi_2", 50.0)
        rsi_contrib = 20 if 40 <= rsi_val <= 70 else 10
        score += rsi_contrib
        audit["RSI(2) Neutral"] = rsi_contrib

        # EMA200 Trend (Weight: 15)
        above_ema = signal.indicator_values.get("above_ema200", 1.0)
        ema_contrib = 15 if above_ema == 1.0 else 5
        score += ema_contrib
        audit["EMA200 Trend"] = ema_contrib

        # IV Favorable (Weight: 15) - High IV makes premiums expensive to sell!
        iv_contrib = 15 if iv > 0.25 else (10 if iv > 0.18 else 5)
        score += iv_contrib
        audit["IV High Yield"] = iv_contrib

        # Market Regime (Weight: 20) - Sideways/Bullish
        regime = signal.regime.lower()
        regime_contrib = 20 if "sideway" in regime or "range" in regime else (15 if "bull" in regime else 5)
        score += regime_contrib
        audit["Market Regime"] = regime_contrib

        recommend = score >= 60 and eligible
        action = "sell" if recommend else ("hold" if score >= 45 else "avoid")

        # Covered Call uses OTM strike (approx 4-5% out of the money)
        otm_strike = round((spot * 1.05) / 50.0) * 50.0
        t = dte / 365.0
        
        # Calculate OTM call premium
        d1 = (math.log(spot / otm_strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
        d2 = d1 - iv * math.sqrt(t)
        call_premium = spot * norm_cdf(d1) - otm_strike * math.exp(-r * t) * norm_cdf(d2)
        call_premium = max(0.50, call_premium)

        total_premium = call_premium * lot_size
        monthly_yield_pct = (total_premium / (spot * lot_size)) * 100.0

        # POP for Covered Call (probability that stock stays below strike or profit is positive)
        # It's high because we make profit even if stock stays flat or moves slightly down (within premium range).
        pop_pct = int((1.0 - norm_cdf(d2)) * 100) + 10  # adjust for premium cushion
        pop_pct = min(95, pop_pct)

        return {
            "recommend": recommend,
            "confidence": score,
            "action": action,
            "strikes": [otm_strike],
            "expected_return": monthly_yield_pct,
            "worst_case": -15.0,  # stock drops
            "probability_of_profit": pop_pct,
            "risk_rating": "Low",
            "audit_context": {
                "score_breakdown": audit,
                "eligible": eligible,
                "user_holding_qty": user_qty,
                "required_qty": lot_size,
                "reason": f"Underlying in neutral range with High IV ({iv * 100:.1f}%). Excellent premium-selling opportunity to earn {monthly_yield_pct:.2f}% monthly rental yield."
            }
        }

    def requirements(self, spot: float, lot_size: int) -> Dict[str, Any]:
        return {
            "capital_required": spot * lot_size,  # must own the shares
            "collateral_required": spot * lot_size,
            "margin_type": "Underlying Shares"
        }

    def risk_profile(self, spot: float, strikes: List[float], premium: float, lot_size: int) -> Dict[str, Any]:
        otm_strike = strikes[0]
        max_profit = (otm_strike - spot + premium) * lot_size
        return {
            "max_loss": (spot - premium) * lot_size, # If stock goes to zero
            "max_profit": max_profit,
            "breakeven": spot - premium
        }


class CashSecuredPut(OptionStrategy):
    @property
    def name(self) -> str:
        return "Cash-Secured Put"

    @property
    def difficulty(self) -> str:
        return "Advanced"

    def evaluate(self, signal: Signal, portfolio: PortfolioState, config: Dict[str, Any]) -> Dict[str, Any]:
        spot = signal.indicator_values.get("price", 100.0)
        iv = signal.indicator_values.get("iv", 0.20)
        dte = config.get("dte", 30)
        r = config.get("risk_free_rate", 0.07)
        lot_size = config.get("lot_size", 250)

        # CSP is bullish/neutral with high IV
        score = 0
        audit = {}

        # ML Score (Weight: 30) - Bullish to Neutral
        ml_contrib = 25 if 0.5 <= signal.ml_score <= 0.8 else (10 if signal.ml_score > 0.8 else 5)
        score += ml_contrib
        audit["ML Scoring"] = ml_contrib

        # RSI(2) (Weight: 20)
        rsi_val = signal.indicator_values.get("rsi_2", 50.0)
        rsi_contrib = 20 if rsi_val < 30 else 10
        score += rsi_contrib
        audit["RSI(2) Low"] = rsi_contrib

        # IV (Weight: 20) - Sell expensive premium
        iv_contrib = 20 if iv > 0.25 else (10 if iv > 0.18 else 5)
        score += iv_contrib
        audit["IV High Yield"] = iv_contrib

        # Market Regime (Weight: 30) - Bull/Range
        regime = signal.regime.lower()
        regime_contrib = 30 if "bull" in regime or "sideway" in regime or "range" in regime else 5
        score += regime_contrib
        audit["Market Regime"] = regime_contrib

        recommend = score >= 65
        action = "sell" if recommend else ("hold" if score >= 50 else "avoid")

        # CSP strike: OTM strike (approx 4-5% down)
        otm_strike = round((spot * 0.95) / 50.0) * 50.0
        t = dte / 365.0
        
        # Calculate OTM put premium
        d1 = (math.log(spot / otm_strike) + (r + 0.5 * iv * iv) * t) / (iv * math.sqrt(t))
        d2 = d1 - iv * math.sqrt(t)
        put_premium = otm_strike * math.exp(-r * t) * norm_cdf(-d2) - spot * norm_cdf(-d1)
        put_premium = max(0.50, put_premium)

        total_premium = put_premium * lot_size
        return_pct = (total_premium / (otm_strike * lot_size)) * 100.0
        pop_pct = int((1.0 - norm_cdf(-d2)) * 100) + 5
        pop_pct = min(95, pop_pct)

        return {
            "recommend": recommend,
            "confidence": score,
            "action": action,
            "strikes": [otm_strike],
            "expected_return": return_pct,
            "worst_case": -10.0,
            "probability_of_profit": pop_pct,
            "risk_rating": "Medium",
            "audit_context": {
                "score_breakdown": audit,
                "reason": f"Slightly bullish underlying with High IV ({iv * 100:.1f}%). Cash-secured put yields {return_pct:.2f}% premium return with high probability of profit ({pop_pct}%)."
            }
        }

    def requirements(self, spot: float, lot_size: int) -> Dict[str, Any]:
        return {
            "capital_required": spot * 0.95 * lot_size,  # Strike cash block
            "collateral_required": spot * 0.95 * lot_size,
            "margin_type": "Cash Blocked"
        }

    def risk_profile(self, spot: float, strikes: List[float], premium: float, lot_size: int) -> Dict[str, Any]:
        strike = strikes[0]
        max_loss = (strike - premium) * lot_size
        return {
            "max_loss": max_loss,
            "max_profit": premium * lot_size,
            "breakeven": strike - premium
        }
