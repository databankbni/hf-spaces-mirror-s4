import math
from typing import List, Dict, Any, Tuple
from services.pricing_models.pricing_cache import pricing_cache

def calculate_expected_move(spot: float, iv: float, dte: int) -> float:
    """
    Calculates the 1-standard-deviation Expected Move (+/- %) for an underlying asset.
    Expected Move = Spot * IV * sqrt(DTE / 365)
    """
    if dte <= 0:
        return 0.0
    # iv is input as decimal (e.g. 0.22)
    return spot * iv * math.sqrt(dte / 365.0)

def calculate_max_pain(strikes: List[float], call_oi: List[int], put_oi: List[int]) -> float:
    """
    Calculates the Max Pain strike price.
    This is the strike price that minimizes the total payout value of options at expiration.
    """
    if not strikes or len(strikes) != len(call_oi) or len(strikes) != len(put_oi):
        return 0.0 if not strikes else strikes[len(strikes) // 2]

    min_payout = float('inf')
    max_pain_strike = strikes[0]

    for target_strike in strikes:
        payout = 0.0
        for i in range(len(strikes)):
            strike = strikes[i]
            c_oi = call_oi[i]
            p_oi = put_oi[i]

            # Call Payout: if close > strike, option seller pays (close - strike)
            if target_strike > strike:
                payout += (target_strike - strike) * c_oi
            
            # Put Payout: if close < strike, option seller pays (strike - close)
            if target_strike < strike:
                payout += (strike - target_strike) * p_oi

        if payout < min_payout:
            min_payout = payout
            max_pain_strike = target_strike

    return max_pain_strike

def run_scenario_analysis(
    spot: float,
    strike: float,
    dte: int,
    r: float,
    iv: float,
    option_type: str,
    spot_shift_pct: float,  # e.g. -5.0 for -5%
    iv_shift_pct: float,    # e.g. 10.0 for +10% IV
    days_shifted: int       # e.g. 3 days passed
) -> Dict[str, Any]:
    """
    Simulates a 'What-If' scenario.
    Calculates the new premium, delta, theta, vega, and P&L % of the option
    if the underlying shifts, IV shifts, and time elapsed.
    """
    # 1. Base price and greeks
    t_base = dte / 365.0
    base_price, base_delta, base_theta, base_vega = pricing_cache.get_price_and_greeks(
        spot, strike, t_base, r, iv, option_type
    )

    # 2. Shift parameters
    new_spot = spot * (1.0 + spot_shift_pct / 100.0)
    new_iv = iv * (1.0 + iv_shift_pct / 100.0)
    new_dte = max(0, dte - days_shifted)
    t_new = new_dte / 365.0

    # 3. Calculate new values
    if new_dte == 0:
        # Option expired. Value is intrinsic value only. Greeks are zero.
        if option_type.upper() == 'CE':
            new_price = max(0.0, new_spot - strike)
        else:
            new_price = max(0.0, strike - new_spot)
        new_delta = 0.0
        new_theta = 0.0
        new_vega = 0.0
    else:
        new_price, new_delta, new_theta, new_vega = pricing_cache.get_price_and_greeks(
            new_spot, strike, t_new, r, new_iv, option_type
        )

    # P&L Calculations
    pnl_absolute = new_price - base_price
    pnl_pct = (pnl_absolute / base_price * 100.0) if base_price > 0 else 0.0

    return {
        "base_price": base_price,
        "base_delta": base_delta,
        "base_theta": base_theta,
        "base_vega": base_vega,
        "new_spot": new_spot,
        "new_iv": new_iv,
        "new_price": new_price,
        "new_delta": new_delta,
        "new_theta": new_theta,
        "new_vega": new_vega,
        "pnl_absolute": pnl_absolute,
        "pnl_pct": pnl_pct
    }
