from abc import ABC, abstractmethod
from typing import Dict, Any, List
from services.event_types import Signal, PortfolioState, MarketBar

class OptionStrategy(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the strategy."""
        pass

    @property
    @abstractmethod
    def difficulty(self) -> str:
        """Difficulty level: 'Beginner', 'Intermediate', or 'Advanced'."""
        pass

    @abstractmethod
    def evaluate(self, signal: Signal, portfolio: PortfolioState, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluates the current market signal and portfolio state.
        Returns:
            Dict containing:
                "recommend": bool,
                "confidence": int (0-100),
                "action": str ("buy", "sell", "hold", "avoid"),
                "strikes": List[float],
                "expected_return": float,
                "worst_case": float,
                "probability_of_profit": float,
                "risk_rating": str ("Low", "Medium", "High"),
                "audit_context": Dict[str, Any]
        """
        pass

    @abstractmethod
    def requirements(self, spot: float, lot_size: int) -> Dict[str, Any]:
        """
        Returns capital and collateral requirements for executing the strategy.
        """
        pass

    @abstractmethod
    def risk_profile(self, spot: float, strikes: List[float], premium: float, lot_size: int) -> Dict[str, Any]:
        """
        Returns strategy risk metrics: Max Loss, Max Profit, Break-even points.
        """
        pass
