from typing import Tuple, Dict
from services.pricing_models.black_scholes import calculate_option_price_and_greeks as raw_calc

class PricingCache:
    def __init__(self):
        # Cache for (rounded_inputs) -> (price, delta, theta, vega)
        self._price_greeks_cache: Dict[Tuple[float, float, float, float, float, str], Tuple[float, float, float, float]] = {}

    def get_price_and_greeks(
        self,
        s: float,
        k: float,
        t: float,
        r: float,
        sigma: float,
        option_type: str
    ) -> Tuple[float, float, float, float]:
        """
        Retrieves pricing and Greeks from cache if present;
        otherwise calculates and caches it.
        """
        # Round keys to allow effective caching of float parameters
        key = (
            round(s, 2),
            round(k, 2),
            round(t, 5),
            round(r, 4),
            round(sigma, 4),
            option_type.upper()
        )
        
        if key not in self._price_greeks_cache:
            price, delta, theta, vega = raw_calc(s, k, t, r, sigma, option_type)
            self._price_greeks_cache[key] = (price, delta, theta, vega)
            
        return self._price_greeks_cache[key]

    def clear(self):
        """Clears the cache memory."""
        self._price_greeks_cache.clear()

# Singleton instance
pricing_cache = PricingCache()
