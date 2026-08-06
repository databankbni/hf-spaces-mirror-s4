import math
from typing import Tuple

def norm_cdf(x: float) -> float:
    """Cumulative distribution function for the standard normal distribution."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def norm_pdf(x: float) -> float:
    """Probability density function for the standard normal distribution."""
    return (1.0 / math.sqrt(2.0 * math.pi)) * math.exp(-0.5 * x * x)

def calculate_option_price_and_greeks(
    s: float,  # Spot price of underlying asset
    k: float,  # Strike price of option
    t: float,  # Time to expiration in years (e.g. 10/365)
    r: float,  # Risk-free interest rate (e.g. 0.07 for 7%)
    sigma: float,  # Volatility of underlying asset (e.g. 0.20 for 20%)
    option_type: str  # 'CE' (Call) or 'PE' (Put)
) -> Tuple[float, float, float, float]:  # Price, Delta, Theta (per year), Vega (per 1% vol change)
    """
    Calculates the option theoretical price and Greeks (Delta, Theta, Vega)
    using the Black-Scholes-Merton model.
    Returns: (Price, Delta, Theta_per_day, Vega_per_1pct_vol)
    """
    # Safeguard bounds
    s = max(0.01, s)
    k = max(0.01, k)
    t = max(0.0001, t)  # Avoid division by zero
    sigma = max(0.0001, sigma)
    option_type = option_type.upper()

    d1 = (math.log(s / k) + (r + 0.5 * sigma * sigma) * t) / (sigma * math.sqrt(t))
    d2 = d1 - sigma * math.sqrt(t)

    # Calculate price
    if option_type == 'CE':
        price = s * norm_cdf(d1) - k * math.exp(-r * t) * norm_cdf(d2)
        delta = norm_cdf(d1)
        # Theta for Call
        term1 = -(s * norm_pdf(d1) * sigma) / (2 * math.sqrt(t))
        term2 = -r * k * math.exp(-r * t) * norm_cdf(d2)
        theta = term1 + term2
    elif option_type == 'PE':
        price = k * math.exp(-r * t) * norm_cdf(-d2) - s * norm_cdf(-d1)
        delta = norm_cdf(d1) - 1.0
        # Theta for Put
        term1 = -(s * norm_pdf(d1) * sigma) / (2 * math.sqrt(t))
        term2 = r * k * math.exp(-r * t) * norm_cdf(-d2)
        theta = term1 + term2
    else:
        raise ValueError("Option type must be 'CE' or 'PE'")

    # Vega is identical for Calls and Puts
    vega_raw = s * math.sqrt(t) * norm_pdf(d1)
    
    # Standardize Theta to per-day decay
    theta_per_day = theta / 365.0
    
    # Standardize Vega to per 1% change in volatility
    vega_per_1pct = vega_raw / 100.0

    return max(0.0, price), delta, theta_per_day, vega_per_1pct

def calculate_implied_volatility(
    market_price: float,
    s: float,
    k: float,
    t: float,
    r: float,
    option_type: str,
    low_vol: float = 0.0001,
    high_vol: float = 4.0,
    max_iterations: int = 100,
    tolerance: float = 0.0001
) -> float:
    """
    Solves for Implied Volatility (IV) using the Bisection Method.
    Returns the decimal volatility (e.g. 0.2245 for 22.45% IV).
    """
    option_type = option_type.upper()
    
    # Calculate price at extreme low volatility
    low_price, _, _, _ = calculate_option_price_and_greeks(s, k, t, r, low_vol, option_type)
    if market_price <= low_price:
        return low_vol

    # Calculate price at extreme high volatility
    high_price, _, _, _ = calculate_option_price_and_greeks(s, k, t, r, high_vol, option_type)
    if market_price >= high_price:
        return high_vol

    # Bisection search loop
    mid_vol = 0.20  # Default starter mid
    for _ in range(max_iterations):
        mid_vol = 0.5 * (low_vol + high_vol)
        mid_price, _, _, _ = calculate_option_price_and_greeks(s, k, t, r, mid_vol, option_type)
        
        diff = mid_price - market_price
        if abs(diff) < tolerance:
            return mid_vol
            
        if diff > 0:
            high_vol = mid_vol
        else:
            low_vol = mid_vol
            
    return mid_vol
