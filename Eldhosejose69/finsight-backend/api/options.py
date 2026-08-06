from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from api.routes import get_current_user
from services.market_regime import detect_market_regime
from services.analytics import calculate_expected_move, calculate_max_pain, run_scenario_analysis
from services.strategy_engine import strategy_engine
from services.execution_engine import execution_engine
from services.backtester_engine import BacktesterEngine, MarketBar, Signal
from services.event_types import PortfolioState, Order
import uuid

router = APIRouter()

# --- Pydantic Models ---
class OptionTradeRequest(BaseModel):
    contract_symbol: str
    order_type: str  # 'buy' or 'sell'
    quantity: int
    price: float
    vega: float = 0.0
    mode: str = "paper"
    risk_profile: str = "balanced"

class ScenarioRequest(BaseModel):
    spot: float
    strike: float
    dte: int
    r: float = 0.07
    iv: float
    option_type: str
    spot_shift_pct: float
    iv_shift_pct: float
    days_shifted: int

class BacktestRequest(BaseModel):
    symbol: str
    strategy_name: str
    profile_name: str = "swing"
    monte_carlo_mode: Optional[str] = None  # 'quick', 'standard', 'research', 'stress'
    walk_forward: bool = False
    train_days: int = 365
    validate_days: int = 90
    advance_days: int = 30

# --- Ticker Mapping ---
SYMBOL_MAP = {
    "NIFTY": "^NSEI",
    "BANKNIFTY": "^NSEBANK",
    "NIFTY100": "^CNX100",
    "NIFTY200": "^CNX200",
    "NIFTY500": "MONIFTY500.NS",
    "FINNIFTY": "NIFTY_FIN_SERVICE.NS",
    "MIDCPNIFTY": "^NSEMDCP50",
    "RELIANCE": "RELIANCE.NS",
    "TCS": "TCS.NS"
}

# --- Endpoints ---

@router.get("/chain")
def get_option_chain(symbol: str = "NIFTY"):
    """
    Returns the option chain (strike list, expected move, PCR, and Max Pain).
    (Simulated/Fetched from cached instruments & standard pricing models).
    """
    ticker = SYMBOL_MAP.get(symbol.upper(), "^NSEI")
    regime_data = detect_market_regime(ticker)
    spot = regime_data.get("index_price", 22000.0)
    
    # Generate mock option chain values surrounding the spot price
    strikes = [round((spot + offset) / 50.0) * 50.0 for offset in range(-500, 550, 50)]
    
    # Calculate Expected Move (assume 20% volatility for Nifty ATM)
    exp_move = calculate_expected_move(spot, 0.20, 30)
    
    # Calculate Max Pain
    max_pain = calculate_max_pain(strikes, [1000 - i * 50 for i in range(len(strikes))], [50 + i * 50 for i in range(len(strikes))])
    
    # Establish lot sizes
    if "NIFTY" in symbol.upper():
        lot_size = 250
    elif "BANK" in symbol.upper():
        lot_size = 125
    else:
        lot_size = 100

    expiries = ["2026-07-26"]

    chain_data = []
    for strike in strikes:
        # CE Data
        ce_price = max(0.5, spot - strike) if spot > strike else max(0.5, 50 / (strike - spot + 1))
        # PE Data
        pe_price = max(0.5, strike - spot) if strike > spot else max(0.5, 50 / (spot - strike + 1))
        
        chain_data.append({
            "strike": strike,
            "CE": {
                "ltp": float(ce_price),
                "oi": int((spot - strike) * 100) if spot > strike else 500,
                "delta": 0.50,
                "theta": -12.50,
                "vega": 4.50
            },
            "PE": {
                "ltp": float(pe_price),
                "oi": int((strike - spot) * 100) if strike > spot else 500,
                "delta": -0.50,
                "theta": -12.50,
                "vega": 4.50
            }
        })

    return {
        "symbol": symbol,
        "spot": spot,
        "expected_move": exp_move,
        "max_pain": max_pain,
        "pcr": 1.15,
        "lot_size": lot_size,
        "expiries": expiries,
        "chain": chain_data
    }

@router.get("/recommendations")
def get_recommendations(symbol: str = "NIFTY", profile: str = "swing", current_user: dict = Depends(get_current_user)):
    """
    Returns strategic option recommendations for a stock/index.
    """
    user_id = current_user["id"]
    ticker = SYMBOL_MAP.get(symbol.upper(), "^NSEI")
    regime_data = detect_market_regime(ticker)
    spot = regime_data.get("index_price", 22000.0)
    sma200 = regime_data.get("sma200") or (spot * 0.98)
    
    # Establish lot sizes: standard index lots vs typical share lots
    if "NIFTY" in symbol.upper():
        lot_size = 250
    elif "BANK" in symbol.upper():
        lot_size = 125
    else:
        lot_size = 100 # Default equity option contract lot size

    # Mock stock indicators input for demonstration with dynamic prices
    indicators = {
        "price": spot,
        "iv": 0.18 + (regime_data.get("volatility_20d", 0.0) * 5), # Scale IV from regime
        "rsi_2": 22.4 if "NIFTY" in symbol.upper() else 45.0,
        "ml_score": 0.72 if spot > sma200 else 0.45,
        "above_ema200": 1.0 if spot > sma200 else 0.0,
        "volume_surge": 1.0,
        "lot_size": lot_size
    }
    
    recs = strategy_engine.select_best_strategy(symbol, user_id, indicators, profile)
    return {
        "symbol": symbol,
        "profile": profile,
        "recommendations": recs
    }

@router.post("/scenario")
def run_scenario(req: ScenarioRequest):
    """
    Calculates option price and Greeks shifts.
    """
    return run_scenario_analysis(
        spot=req.spot,
        strike=req.strike,
        dte=req.dte,
        r=req.r,
        iv=req.iv,
        option_type=req.option_type,
        spot_shift_pct=req.spot_shift_pct,
        iv_shift_pct=req.iv_shift_pct,
        days_shifted=req.days_shifted
    )

@router.post("/trade")
def place_trade(req: OptionTradeRequest, current_user: dict = Depends(get_current_user)):
    """
    Places paper or live option orders.
    """
    user_id = current_user["id"]
    res = execution_engine.execute_option_order(
        user_id=user_id,
        contract_symbol=req.contract_symbol,
        order_type=req.order_type,
        quantity=req.quantity,
        price=req.price,
        vega=req.vega,
        mode=req.mode,
        risk_profile=req.risk_profile
    )
    if res.get("status") in ["error", "rejected"]:
        raise HTTPException(status_code=400, detail=res.get("message", "Order failed"))
    return res

# --- Backtester Background worker ---
def run_async_backtest(task_id: str, req: BacktestRequest):
    try:
        backtest_jobs[task_id] = {"status": "running", "progress": 10, "result": None}
        
        # Generate mock price bars for options backtest simulation
        # In production, we retrieve this from services.data_fetcher
        import numpy as np
        dates = [f"2026-06-{i:02d}" for i in range(1, 25)]
        
        bars = []
        for i, date in enumerate(dates):
            close = 22000.0 + np.sin(i / 3.0) * 400.0 + np.random.normal(0, 50)
            bars.append(MarketBar(
                date=date,
                symbol=req.symbol,
                open=close - 20,
                high=close + 50,
                low=close - 30,
                close=close,
                volume=1500000
            ))

        backtest_jobs[task_id]["progress"] = 40

        # Create backtester engine
        backtester = BacktesterEngine(initial_cash=100000.0)
        
        # Simple signal generators and strategies runner stubs
        def mock_sig(bar):
            # Bullish signal if close is rising
            score = 0.80 if bar.close > bar.open else 0.40
            direction = "bullish" if score >= 0.70 else "bearish"
            return Signal(bar.date, bar.symbol, score, "Bull" if score >= 0.70 else "Bear", direction, {"price": bar.close, "rsi_2": 20.0, "iv": 0.20})
            
        def mock_strat(sig, portfolio, bus):
            # Place order on day 1 if no open position
            if not portfolio.positions and sig.ml_score >= 0.70:
                bus.publish("order", Order(
                    order_id=str(uuid.uuid4()),
                    symbol=sig.symbol,
                    order_type="buy",
                    quantity=1,
                    price=sig.indicator_values["price"]
                ))
            elif portfolio.positions and sig.ml_score < 0.70:
                bus.publish("order", Order(
                    order_id=str(uuid.uuid4()),
                    symbol=sig.symbol,
                    order_type="sell",
                    quantity=1,
                    price=sig.indicator_values["price"]
                ))

        config = {
            "slippage_pct": 0.05,
            "spread_pct": 0.02,
            "commission_model": "zerodha"
        }

        # Run Walk-Forward or Monte Carlo if requested
        if req.walk_forward:
            backtest_jobs[task_id]["progress"] = 70
            res = backtester.run_walk_forward(req.symbol, bars, mock_sig, mock_strat, config, req.train_days, req.validate_days, req.advance_days)
        elif req.monte_carlo_mode:
            backtest_jobs[task_id]["progress"] = 70
            res = backtester.run_monte_carlo(req.symbol, bars, mock_sig, mock_strat, config, req.monte_carlo_mode)
        else:
            backtest_jobs[task_id]["progress"] = 70
            res = backtester.run_replayer(req.symbol, bars, mock_sig, mock_strat, config)

        backtest_jobs[task_id] = {
            "status": "completed",
            "progress": 100,
            "result": res
        }
    except Exception as e:
        backtest_jobs[task_id] = {
            "status": "failed",
            "progress": 100,
            "error": str(e)
        }

@router.post("/backtest")
def start_backtest(req: BacktestRequest, background_tasks: BackgroundTasks):
    """
    Starts a configuration-driven backtesting run (Walk-Forward or Monte Carlo)
    as a background task.
    """
    task_id = str(uuid.uuid4())
    background_tasks.add_task(run_async_backtest, task_id, req)
    return {"task_id": task_id, "status": "enqueued"}

@router.get("/backtest/status/{task_id}")
def get_backtest_status(task_id: str):
    """
    Retrieves the status and outcome metrics of a backtesting job.
    """
    job = backtest_jobs.get(task_id)
    if not job:
        raise HTTPException(status_code=404, detail="Backtest task not found")
    return job
