from dataclasses import dataclass, field
from typing import Dict, Optional
from datetime import datetime

@dataclass
class MarketBar:
    date: str
    symbol: str
    open: float
    high: float
    low: float
    close: float
    volume: int

@dataclass
class Signal:
    date: str
    symbol: str
    ml_score: float
    regime: str
    direction: str  # 'bullish', 'bearish', 'neutral'
    indicator_values: Dict[str, float] = field(default_factory=dict)

@dataclass
class Order:
    order_id: str
    symbol: str
    order_type: str  # 'buy', 'sell'
    quantity: int
    price: float
    mode: str = "paper"  # 'paper' or 'live'
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

@dataclass
class Fill:
    order_id: str
    symbol: str
    quantity: int
    fill_price: float
    fill_timestamp: str
    slippage: float = 0.0
    brokerage: float = 0.0

@dataclass
class Position:
    symbol: str
    quantity: int
    entry_price: float
    current_price: float = 0.0
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0
    theta_decay: float = 0.0
    iv: float = 0.0
    opened_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

@dataclass
class PortfolioState:
    cash: float
    positions: Dict[str, Position] = field(default_factory=dict)
    total_value: float = 0.0
