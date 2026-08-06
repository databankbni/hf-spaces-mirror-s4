import logging
from typing import Dict, Any
import httpx
from config import settings

logger = logging.getLogger(__name__)

def generate_strategy_narrative(
    symbol: str,
    strategy_name: str,
    confidence: int,
    indicators: Dict[str, Any],
    api_key: str = None
) -> str:
    """
    Generates a professional quants narrative explaining why a specific
    option strategy is recommended.
    Uses LLM API if api_key is configured, otherwise falls back to a robust
    deterministic template engine.
    """
    # Try to load API key from settings if not passed
    if not api_key:
        api_key = getattr(settings, "OPENAI_API_KEY", None) or getattr(settings, "LLM_API_KEY", None)

    spot = indicators.get("price", 100.0)
    iv = indicators.get("iv", 0.20)
    rsi_2 = indicators.get("rsi_2", 50.0)
    ml_score = indicators.get("ml_score", 0.50)
    above_ema = indicators.get("above_ema200", 1.0)
    
    # 1. LLM API Integration (if key is present)
    if api_key:
        try:
            logger.info("Generating AI explanation using LLM API...")
            prompt = (
                f"You are an options trading specialist. Write a 3-sentence explanation for why the option strategy "
                f"'{strategy_name}' is recommended for {symbol}. Current parameters: Stock Price: {spot}, Implied Volatility: {iv*100:.1f}%, "
                f"RSI(2): {rsi_2:.1f}, ML Trend Score: {ml_score*100:.0f}/100, and is trading {'above' if above_ema == 1.0 else 'below'} the 200 EMA. "
                f"Focus on the math: why this strategy is selected (e.g. buying is cheap due to low IV, or selling is good due to high IV). "
                f"Do not give explicit financial advice; explain the parameters."
            )
            
            # Request to OpenAI API compatibility endpoint
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 150,
                "temperature": 0.3
            }
            
            with httpx.Client(timeout=10.0) as client:
                res = client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
                if res.status_code == 200:
                    data = res.json()
                    return data["choices"][0]["message"]["content"].strip()
                else:
                    logger.warning(f"LLM API returned status {res.status_code}. Falling back to template.")
        except Exception as e:
            logger.error(f"Failed to generate LLM explanation: {e}. Falling back to template.")

    # 2. Deterministic Template Fallback Engine
    strat_lower = strategy_name.lower()
    
    if "buy ATM call" in strategy_name or "buy" in strat_lower and "call" in strat_lower:
        return (
            f"{symbol} is trading {'above' if above_ema == 1.0 else 'below'} its 200 EMA with strong momentum (ML Score: {ml_score*100:.0f}/100). "
            f"The short-term RSI(2) stands at {rsi_2:.1f}, indicating a recent pullback. Implied Volatility (IV) remains relatively low at {iv*100:.1f}%, "
            f"making option premiums inexpensive. Buying an at-the-money Call option offers leveraged bullish exposure with defined maximum risk."
        )
        
    elif "buy ATM put" in strategy_name or "buy" in strat_lower and "put" in strat_lower:
        return (
            f"{symbol} exhibits bearish technical momentum (ML Score: {ml_score*100:.0f}/100) and is trading {'below' if above_ema == 0.0 else 'above'} its 200 EMA. "
            f"The RSI(2) of {rsi_2:.1f} indicates an overbought condition. Because Implied Volatility is low ({iv*100:.1f}%), Put option premiums "
            f"are relatively cheap, offering an excellent leveraged short setup with bounded risk."
        )
        
    elif "covered call" in strat_lower:
        return (
            f"{symbol} is trading in a consolidation range with stable momentum (ML Score: {ml_score*100:.0f}/100). "
            f"Implied Volatility is elevated at {iv*100:.1f}%, which inflates option premiums. Selling a slightly out-of-the-money Call option "
            f"allows you to collect attractive rental yield (Theta decay) against your existing stock position."
        )
        
    elif "cash-secured put" in strat_lower or "secured put" in strat_lower:
        return (
            f"{symbol} is in a steady uptrend (above 200 EMA) but experiencing a minor dip (RSI(2): {rsi_2:.1f}). "
            f"Because Implied Volatility is elevated ({iv*100:.1f}%), Put premiums are highly favorable for sellers. Writing a Cash-Secured Put "
            f"offers high Probability of Profit ({confidence - 10}%) to either acquire the stock at a discount or retain the premium."
        )
        
    elif "spread" in strat_lower:
        type_str = "Bull Call" if "call" in strat_lower else "Bear Put"
        return (
            f"{symbol} displays a defined {'bullish' if 'call' in strat_lower else 'bearish'} bias. "
            f"By executing a {type_str} Spread, you buy one option and write a further out-of-the-money option. This reduces the net debit "
            f"cost and mitigates Implied Volatility risk ({iv*100:.1f}%), establishing a defined-risk trade with a higher probability of profit."
        )

    # General Fallback
    return (
        f"Strategy '{strategy_name}' is recommended for {symbol} based on a multi-factor confidence score of {confidence}/100. "
        f"This decision incorporates current Spot Price of ₹{spot:.2f}, Implied Volatility of {iv*100:.1f}%, and short-term RSI(2) of {rsi_2:.1f}."
    )
