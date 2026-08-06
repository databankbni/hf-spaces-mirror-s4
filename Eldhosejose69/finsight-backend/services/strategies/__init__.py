from services.strategies.base import OptionStrategy
from services.strategies.plugins import BuyCall, BuyPut, CoveredCall, CashSecuredPut
from services.strategies.spreads import BullCallSpread, BearPutSpread

ALL_STRATEGIES = [
    BuyCall(),
    BuyPut(),
    CoveredCall(),
    CashSecuredPut(),
    BullCallSpread(),
    BearPutSpread()
]

def get_strategy_by_name(name: str) -> OptionStrategy:
    for s in ALL_STRATEGIES:
        if s.name.lower() == name.lower():
            return s
    raise ValueError(f"Strategy '{name}' not found.")
