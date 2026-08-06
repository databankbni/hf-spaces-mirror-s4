import uuid
import logging
from typing import Dict, Any, List, Callable
from services.event_bus import EventBus
from services.event_types import MarketBar, Signal, Order, Fill, Position, PortfolioState

logger = logging.getLogger(__name__)

class VirtualFillSimulator:
    """
    Listens to 'Order' events and simulates order fills based on current market bar,
    applying spread, slippage, and brokerage models.
    """
    def __init__(self, event_bus: EventBus, get_current_bar: Callable[[str], MarketBar], config: Dict[str, Any]):
        self.event_bus = event_bus
        self.get_current_bar = get_current_bar
        self.config = config
        self.event_bus.subscribe("order", self.on_order)

    def on_order(self, order: Order) -> None:
        current_bar = self.get_current_bar(order.symbol)
        if not current_bar:
            logger.warning(f"No market bar available to fill order for {order.symbol}")
            return

        # Simple Fill model: fill at close price of the current bar (or open of next)
        # Apply slippage and spread models from configuration
        slippage_pct = self.config.get("slippage_pct", 0.05) / 100.0  # e.g., 0.05% slippage
        spread_pct = self.config.get("spread_pct", 0.02) / 100.0      # bid-ask spread
        
        base_price = current_bar.close
        
        # Apply execution delay/slippage direction
        if order.order_type == "buy":
            fill_price = base_price * (1.0 + slippage_pct + 0.5 * spread_pct)
        else:
            fill_price = base_price * (1.0 - slippage_pct - 0.5 * spread_pct)

        # Calculate Brokerage / Commission
        # E.g., Zerodha pricing model: flat Rs. 20 or 0.03% (whichever is lower) for equity intraday,
        # or flat Rs. 20 for F&O contracts.
        commission_model = self.config.get("commission_model", "zerodha")
        if commission_model == "zerodha":
            # Assume option trade flat fee
            brokerage = 20.0
        else:
            # Percentage based
            brokerage = max(0.0, fill_price * order.quantity * 0.0005)

        fill_event = Fill(
            order_id=order.order_id,
            symbol=order.symbol,
            quantity=order.quantity,
            fill_price=fill_price,
            fill_timestamp=order.timestamp,
            slippage=base_price * slippage_pct,
            brokerage=brokerage
        )

        logger.debug(f"Virtual order filled: {order.order_type} {order.quantity} {order.symbol} @ {fill_price:.2f}")
        self.event_bus.publish("fill", fill_event)


class VirtualPortfolioManager:
    """
    Subscribes to 'Fill' events and manages cash, open positions,
    and portfolio valuation during simulation.
    """
    def __init__(self, event_bus: EventBus, initial_cash: float):
        self.event_bus = event_bus
        self.state = PortfolioState(cash=initial_cash, positions={})
        self.event_bus.subscribe("fill", self.on_fill)

    def on_fill(self, fill: Fill) -> None:
        # We need to determine if we are buying or selling by keeping track of orders.
        # However, for simplicity we can infer it or we can pass order details.
        # In a robust bus, we match order_id. Let's lookup order details or infer from position.
        pass

    def process_fill_direct(self, fill: Fill, order_type: str) -> None:
        """Process fill with explicit order type."""
        trade_value = fill.fill_price * fill.quantity
        transaction_cost = fill.brokerage

        if order_type == "buy":
            # Deduct cash
            self.state.cash -= (trade_value + transaction_cost)
            
            if fill.symbol not in self.state.positions:
                self.state.positions[fill.symbol] = Position(
                    symbol=fill.symbol,
                    quantity=fill.quantity,
                    entry_price=fill.fill_price,
                    opened_at=fill.fill_timestamp
                )
            else:
                pos = self.state.positions[fill.symbol]
                total_qty = pos.quantity + fill.quantity
                avg_price = ((pos.entry_price * pos.quantity) + trade_value) / total_qty
                pos.quantity = total_qty
                pos.entry_price = avg_price
        else:  # 'sell'
            if fill.symbol in self.state.positions:
                pos = self.state.positions[fill.symbol]
                # Add to cash
                self.state.cash += (trade_value - transaction_cost)
                
                # Update P&L
                pnl = (fill.fill_price - pos.entry_price) * fill.quantity
                pos.realized_pnl += pnl
                
                # Reduce quantity
                pos.quantity -= fill.quantity
                if pos.quantity <= 0:
                    del self.state.positions[fill.symbol]
            else:
                logger.warning(f"Attempted to sell {fill.symbol} but no open position exists.")

    def update_valuation(self, current_prices: Dict[str, float]) -> None:
        """Recalculates current open positions unrealized P&L and total portfolio value."""
        total_pos_value = 0.0
        for symbol, pos in self.state.positions.items():
            if symbol in current_prices:
                pos.current_price = current_prices[symbol]
                pos.unrealized_pnl = (pos.current_price - pos.entry_price) * pos.quantity
                total_pos_value += pos.current_price * pos.quantity
            else:
                total_pos_value += pos.entry_price * pos.quantity
        
        self.state.total_value = self.state.cash + total_pos_value


class BacktesterEngine:
    """
    Main Event-Driven Backtesting Simulator.
    Loads data, drives the event loop, and collects historical trade logs.
    """
    def __init__(self, initial_cash: float = 100000.0):
        self.initial_cash = initial_cash
        self.event_bus = EventBus()
        self.portfolio_manager = VirtualPortfolioManager(self.event_bus, initial_cash)
        self.current_bar_cache: Dict[str, MarketBar] = {}
        
        # Instantiate fill simulator
        self.fill_simulator = None
        self._current_orders: Dict[str, Order] = {}

    def get_current_bar(self, symbol: str) -> MarketBar:
        return self.current_bar_cache.get(symbol)

    def run_replayer(
        self,
        symbol: str,
        bars: List[MarketBar],
        signal_generator: Callable[[MarketBar], Signal],
        strategy_executor: Callable[[Signal, PortfolioState, EventBus], None],
        config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Runs the simulation by feeding MarketBars sequentially.
        """
        # Hook order tracker to process fills correctly
        self._current_orders.clear()
        
        def track_order(order: Order):
            self._current_orders[order.order_id] = order
        
        def handle_fill(fill: Fill):
            order = self._current_orders.get(fill.order_id)
            if order:
                self.portfolio_manager.process_fill_direct(fill, order.order_type)
                
        self.event_bus.subscribe("order", track_order)
        self.event_bus.subscribe("fill", handle_fill)

        # Initialize components after subscription hooks are in place to prevent race condition
        self.fill_simulator = VirtualFillSimulator(self.event_bus, self.get_current_bar, config)

        # Performance history cache
        equity_curve: List[float] = []
        timestamps: List[str] = []

        logger.info(f"Starting simulation for {symbol} over {len(bars)} bars.")

        for bar in bars:
            # 1. Update current bar cache
            self.current_bar_cache[symbol] = bar
            
            # 2. Publish Market Bar Event
            self.event_bus.publish("market_bar", bar)
            
            # 3. Generate Signal
            sig = signal_generator(bar)
            self.event_bus.publish("signal", sig)
            
            # 4. Strategy evaluation (may publish Order events)
            strategy_executor(sig, self.portfolio_manager.state, self.event_bus)
            
            # 5. Valuation update
            self.portfolio_manager.update_valuation({symbol: bar.close})
            
            equity_curve.append(self.portfolio_manager.state.total_value)
            timestamps.append(bar.date)

        final_val = self.portfolio_manager.state.total_value
        return {
            "initial_cash": self.initial_cash,
            "final_value": final_val,
            "total_return_pct": ((final_val - self.initial_cash) / self.initial_cash) * 100.0,
            "equity_curve": equity_curve,
            "timestamps": timestamps
        }

    def run_monte_carlo(
        self,
        symbol: str,
        bars: List[MarketBar],
        signal_generator: Callable[[MarketBar], Signal],
        strategy_executor: Callable[[Signal, PortfolioState, EventBus], None],
        config: Dict[str, Any],
        mode: str = "quick"
    ) -> Dict[str, Any]:
        """
        Runs multi-mode Monte Carlo simulations by introducing randomized variables:
        slippage fluctuations, fill delays, bid-ask spread shifts, and overnight gaps.
        """
        import numpy as np
        import random

        # Set iteration count based on mode
        mode_lower = mode.lower()
        if mode_lower == "quick":
            iterations = 100
        elif mode_lower == "standard":
            iterations = 500
        elif mode_lower == "research":
            iterations = 2000
        else:  # stress
            iterations = 10000

        results = []
        base_slippage = config.get("slippage_pct", 0.05)

        for i in range(iterations):
            # 1. Timing shift (random offset entry timing ±1 bar)
            offset = random.choice([-1, 0, 1])
            if offset > 0 and len(bars) > 1:
                run_bars = bars[offset:]
            elif offset < 0 and len(bars) > 1:
                run_bars = bars[:offset]
            else:
                run_bars = bars

            # 2. Perturb Config (Slippage and Spread variance)
            sim_config = config.copy()
            sim_config["slippage_pct"] = max(0.001, np.random.normal(base_slippage, 0.02))
            sim_config["spread_pct"] = max(0.001, np.random.normal(config.get("spread_pct", 0.02), 0.01))

            # Run replayer for this iteration
            engine = BacktesterEngine(self.initial_cash)
            res = engine.run_replayer(symbol, run_bars, signal_generator, strategy_executor, sim_config)
            results.append(res["total_return_pct"])

        results = np.array(results)
        expected_return = float(np.mean(results))
        worst_case = float(np.percentile(results, 5))
        best_case = float(np.percentile(results, 95))
        
        # 95% Confidence Interval (2.5th to 97.5th percentiles)
        ci_lower = float(np.percentile(results, 2.5))
        ci_upper = float(np.percentile(results, 97.5))

        return {
            "mode": mode_lower,
            "iterations": iterations,
            "expected_return": expected_return,
            "worst_case": worst_case,
            "best_case": best_case,
            "confidence_interval": (ci_lower, ci_upper),
            "distribution": results.tolist()
        }

    def run_walk_forward(
        self,
        symbol: str,
        bars: List[MarketBar],
        signal_generator: Callable[[MarketBar], Signal],
        strategy_executor: Callable[[Signal, PortfolioState, EventBus], None],
        config: Dict[str, Any],
        train_days: int = 365,
        validate_days: int = 90,
        advance_days: int = 30
    ) -> Dict[str, Any]:
        """
        Runs Walk-Forward Optimization (rolling out-of-sample testing windows)
        to evaluate strategy decay and parameter robustness.
        """
        # Assume daily bars (1 bar = 1 calendar/trading day)
        n = len(bars)
        results = []
        
        start_idx = 0
        while start_idx + train_days + validate_days <= n:
            train_bars = bars[start_idx : start_idx + train_days]
            val_bars = bars[start_idx + train_days : start_idx + train_days + validate_days]

            # In a real quant platform, you would optimize parameters on train_bars here.
            # For simplicity, we execute the strategy on out-of-sample val_bars
            engine = BacktesterEngine(self.initial_cash)
            val_res = engine.run_replayer(symbol, val_bars, signal_generator, strategy_executor, config)
            
            results.append({
                "window_start": val_bars[0].date,
                "window_end": val_bars[-1].date,
                "return_pct": val_res["total_return_pct"]
            })

            start_idx += advance_days

        return {
            "train_days": train_days,
            "validate_days": validate_days,
            "advance_days": advance_days,
            "windows": results
        }
