from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timezone, timedelta
from database import supabase_client
from services.trading_engine import trading_engine
from services.orb_lab_engine import orb_lab_engine
from services.zerodha_charges import zerodha_calculator
from api.routes import get_current_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

class IntradaySessionStartRequest(BaseModel):
    mode: str = "paper"
    strategy: str = "ORB Momentum"
    capital: float = 200000.0
    risk_per_trade: float = 0.0025
    max_trades: int = 3
    max_open_positions: int = 2
    max_capital_utilization: float = 0.70
    daily_loss_limit: float = 1500.0
    entry_start_time: str = "09:30"
    entry_cutoff_time: str = "14:30"
    square_off_time: str = "15:15"
    trailing_stop: bool = True

class IntradayBacktestRequest(BaseModel):
    capital: float = 200000.0
    risk_per_trade: float = 0.0025
    rvol_threshold: float = 1.5
    min_score: int = 6
    rr_target: float = 2.0
    slippage_pct: float = 0.0005
    dataset_split: str = "IN-SAMPLE"

@router.post("/lab/backtest")
def run_lab_backtest(req: IntradayBacktestRequest, current_user: dict = Depends(get_current_user)):
    res = orb_lab_engine.run_backtest(
        capital=req.capital,
        risk_per_trade=req.risk_per_trade,
        rvol_threshold=req.rvol_threshold,
        min_score=req.min_score,
        rr_target=req.rr_target,
        slippage_pct=req.slippage_pct,
        dataset_split=req.dataset_split
    )
    return {"status": "success", "results": res}

@router.get("/session/status")
def get_session_status(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    status_data = trading_engine.get_session_status(user_id)
    return {"status": "success", "session": status_data}

@router.post("/session/start")
async def start_session(req: IntradaySessionStartRequest, current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    success, msg = await trading_engine.start_session(
        user_id=user_id,
        mode=req.mode,
        strategy=req.strategy,
        capital=req.capital,
        risk_per_trade=req.risk_per_trade,
        max_trades=req.max_trades,
        max_open_positions=req.max_open_positions,
        max_capital_utilization=req.max_capital_utilization,
        daily_loss_limit=req.daily_loss_limit,
        entry_start_time=req.entry_start_time,
        entry_cutoff_time=req.entry_cutoff_time,
        square_off_time=req.square_off_time,
        trailing_stop=req.trailing_stop
    )
    if success:
        return {"status": "success", "message": msg}
    raise HTTPException(status_code=400, detail=msg)

@router.post("/session/stop")
def stop_session(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    trading_engine.stop_session(user_id)
    return {"status": "success", "message": "Trading engine stopped (New entries disabled)"}

@router.post("/session/emergency_exit")
async def emergency_exit(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    await trading_engine.emergency_exit(user_id)
    return {"status": "success", "message": "Emergency exit completed. Positions squared off."}

@router.get("/intraday/summary")
async def get_intraday_summary(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    session_status = trading_engine.get_session_status(user_id)
    pnl_data = await trading_engine._calculate_today_pnl(user_id)
    
    positions = []
    if supabase_client:
        pos_res = supabase_client.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
        if pos_res.data:
            positions = pos_res.data

    today_trades = []
    if supabase_client:
        ist_tz = timezone(timedelta(hours=5, minutes=30))
        today_str = datetime.now(ist_tz).strftime("%Y-%m-%d")
        ord_res = supabase_client.table("trading_orders").select("*").eq("user_id", user_id).gte("timestamp", today_str).order("timestamp", desc=False).execute()
        if ord_res.data:
            raw_trades = ord_res.data

            def clean_symbol(s):
                return str(s or "").replace(".NS", "").replace("NSE:", "").strip().upper()

            for t in raw_trades:
                t["_clean_sym"] = clean_symbol(t.get("symbol"))

            buys = [o for o in raw_trades if (o.get("order_type") or o.get("transaction_type") or "").lower() == "buy"]
            sells = [o for o in raw_trades if (o.get("order_type") or o.get("transaction_type") or "").lower() == "sell"]

            for s in sells:
                matching_buy = None
                for b in buys:
                    if b["_clean_sym"] == s["_clean_sym"] and not b.get("_matched"):
                        matching_buy = b
                        break

                if matching_buy:
                    matching_buy["_matched"] = True
                    buy_price = float(matching_buy.get("price") or 0)
                    sell_price = float(s.get("price") or 0)
                    qty = int(s.get("quantity") or 1)

                    s["entry_price"] = buy_price
                    s["exit_price"] = sell_price

                    raw_pnl = (sell_price - buy_price) * qty
                    z_res = zerodha_calculator.calculate_charges(buy_price, sell_price, qty)
                    charges = z_res["total_charges"]
                    s["pnl"] = round(raw_pnl - charges, 2)
                    s["charges"] = charges
                    s["charges_version"] = z_res["version"]

                    # Attach diagnostic position metrics (MFE, MAE, stop_events)
                    sym_key = s.get("symbol", "").replace(".NS", "").upper()
                    p_metrics = trading_engine.position_metrics.get(user_id, {}).get(sym_key, {})
                    s["mfe_r"] = p_metrics.get("mfe_r", 0.0)
                    s["mae_r"] = p_metrics.get("mae_r", 0.0)
                    s["excursion_source"] = p_metrics.get("excursion_source", "LIVE_LTP")
                    s["trail_activated"] = p_metrics.get("trail_activated", False)
                    s["stop_events"] = p_metrics.get("stop_events", [])

            for t in raw_trades:
                t.pop("_clean_sym", None)
                t.pop("_matched", None)

            # Sort descending for display (newest first)
            today_trades = list(reversed(raw_trades))

    return {
        "status": "success",
        "charges_version": zerodha_calculator.VERSION,
        "session": session_status,
        "performance": {
            "today_pnl": pnl_data.get("net_pnl", 0.0),
            "today_pnl_pct": (pnl_data.get("net_pnl", 0.0) / float(session_status.get("capital") or 20000.0)) * 100,
            "trades": pnl_data.get("trades_count", 0),
            "wins": pnl_data.get("wins", 0),
            "losses": pnl_data.get("losses", 0),
            "capital_used": pnl_data.get("capital_used", 0.0),
            "available_capital": max(0.0, float(session_status.get("capital") or 20000.0) - pnl_data.get("capital_used", 0.0)),
            "max_risk": float(session_status.get("capital") or 20000.0) * float(session_status.get("risk_per_trade", 0.0025)),
            "gross_profit": max(0.0, pnl_data.get("realized", 0.0))
        },
        "open_positions": positions,
        "today_trades": today_trades
    }

@router.get("/intraday/opportunities")
def get_opportunities(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    opps = trading_engine.get_opportunities(user_id)
    return {"status": "success", "opportunities": opps}

@router.get("/intraday/logs")
def get_logs(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    logs = trading_engine.get_activity_logs(user_id)
    return {"status": "success", "logs": logs}

@router.post("/intraday/reconcile_excursions")
def reconcile_excursions(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    res = trading_engine.reconcile_excursions_1min(user_id)
    return res

@router.get("/intraday/audit")
def get_intraday_audit(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    user_id = current_user['id']
    if not supabase_client:
        return {
            "status": "success", 
            "summary": {
                "total_pnl": 0.0, "total_gross_pnl": 0.0, "total_charges": 0.0,
                "total_capital_used": 0.0, "win_rate": 0.0, "gross_win_rate": 0.0,
                "total_trades": 0, "wins": 0, "losses": 0, "closed_trades": 0
            }, 
            "day_wise_pnl": [], 
            "trades": []
        }

    try:
        query = supabase_client.table("trading_orders")\
            .select("*")\
            .eq("user_id", user_id)\
            .eq("status", "executed")
        
        if start_date:
            query = query.gte("timestamp", f"{start_date}T00:00:00Z")
        if end_date:
            query = query.lte("timestamp", f"{end_date}T23:59:59Z")

        orders_res = query.order("timestamp", desc=True).execute()
        orders = orders_res.data or []
        
        groups = {}
        for o in orders:
            dt = o["timestamp"][:10]
            sym = o["symbol"]
            key = (dt, sym)
            if key not in groups:
                groups[key] = []
            groups[key].append(o)
            
        completed_trades = []
        for (dt, sym), order_list in groups.items():
            buys = [o for o in order_list if o["order_type"] == "buy"]
            sells = [o for o in order_list if o["order_type"] == "sell"]
            
            buys.reverse()
            sells.reverse()
            
            for s in sells:
                matching_buy = None
                for b in buys:
                    if b["timestamp"] <= s["timestamp"] and not b.get("matched"):
                        matching_buy = b
                        break
                
                if matching_buy:
                    matching_buy["matched"] = True
                    buy_price = float(matching_buy["price"])
                    sell_price = float(s["price"])
                    qty = int(s["quantity"])
                    capital_used = buy_price * qty
                    gross_pnl = (sell_price - buy_price) * qty
                    z_charges = zerodha_calculator.calculate_charges(buy_price, sell_price, qty)
                    charges = z_charges["total_charges"]
                    net_pnl = gross_pnl - charges

                    if net_pnl > 0:
                        net_status = "WIN"
                    elif gross_pnl > 0 and net_pnl <= 0:
                        net_status = "FEE DRAG LOSS"
                    elif gross_pnl < 0:
                        net_status = "LOSS"
                    else:
                        net_status = "NEUTRAL"

                    completed_trades.append({
                        "id": s["id"],
                        "symbol": sym,
                        "date": dt,
                        "buy_time": matching_buy["timestamp"],
                        "sell_time": s["timestamp"],
                        "quantity": qty,
                        "buy_price": buy_price,
                        "sell_price": sell_price,
                        "capital_used": round(capital_used, 2),
                        "gross_pnl": round(gross_pnl, 2),
                        "charges": round(charges, 2),
                        "net_pnl": round(net_pnl, 2),
                        "pnl": round(net_pnl, 2),
                        "mode": s.get("mode", "paper"),
                        "status": "closed",
                        "net_status": net_status
                    })
                else:
                    qty = int(s.get("quantity") or 1)
                    sell_p = float(s.get("price") or 0.0)
                    raw_pnl = float(s.get("pnl") or 0.0)
                    buy_p = sell_p - (raw_pnl / qty) if qty > 0 else sell_p
                    capital_used = buy_p * qty
                    z_charges = zerodha_calculator.calculate_charges(buy_p, sell_p, qty)
                    charges = z_charges["total_charges"]
                    net_pnl = raw_pnl - charges

                    if net_pnl > 0:
                        net_status = "WIN"
                    elif raw_pnl > 0 and net_pnl <= 0:
                        net_status = "FEE DRAG LOSS"
                    elif raw_pnl < 0:
                        net_status = "LOSS"
                    else:
                        net_status = "NEUTRAL"

                    completed_trades.append({
                        "id": s["id"],
                        "symbol": sym,
                        "date": dt,
                        "buy_time": None,
                        "sell_time": s["timestamp"],
                        "quantity": qty,
                        "buy_price": round(buy_p, 2),
                        "sell_price": sell_p,
                        "capital_used": round(capital_used, 2),
                        "gross_pnl": round(raw_pnl, 2),
                        "charges": round(charges, 2),
                        "net_pnl": round(net_pnl, 2),
                        "pnl": round(net_pnl, 2),
                        "mode": s.get("mode", "paper"),
                        "status": "closed",
                        "net_status": net_status
                    })
                    
            for b in buys:
                if not b.get("matched"):
                    qty = int(b.get("quantity") or 1)
                    buy_p = float(b.get("price") or 0.0)
                    completed_trades.append({
                        "id": b["id"],
                        "symbol": sym,
                        "date": dt,
                        "buy_time": b["timestamp"],
                        "sell_time": None,
                        "quantity": qty,
                        "buy_price": buy_p,
                        "sell_price": None,
                        "capital_used": round(buy_p * qty, 2),
                        "gross_pnl": 0.0,
                        "charges": 0.0,
                        "net_pnl": 0.0,
                        "pnl": 0.0,
                        "mode": b.get("mode", "paper"),
                        "status": "open",
                        "net_status": "OPEN"
                    })
                    
        completed_trades.sort(key=lambda x: x["sell_time"] or x["buy_time"] or "", reverse=True)
        
        closed_trades = [t for t in completed_trades if t["status"] == "closed"]
        total_closed = len(closed_trades)
        
        total_gross_pnl = sum(t["gross_pnl"] for t in closed_trades)
        total_charges = sum(t["charges"] for t in closed_trades)
        total_net_pnl = sum(t["net_pnl"] for t in closed_trades)
        total_capital_used = sum(t["capital_used"] for t in completed_trades)

        net_wins_count = len([t for t in closed_trades if t["net_pnl"] > 0])
        gross_wins_count = len([t for t in closed_trades if t["gross_pnl"] > 0])
        losses_count = len([t for t in closed_trades if t["net_pnl"] <= 0])
        
        net_win_rate = (net_wins_count / total_closed * 100) if total_closed > 0 else 0.0
        gross_win_rate = (gross_wins_count / total_closed * 100) if total_closed > 0 else 0.0
        
        summary = {
            "total_pnl": round(total_net_pnl, 2),
            "total_gross_pnl": round(total_gross_pnl, 2),
            "total_charges": round(total_charges, 2),
            "total_capital_used": round(total_capital_used, 2),
            "win_rate": round(net_win_rate, 1),
            "gross_win_rate": round(gross_win_rate, 1),
            "total_trades": len(orders),
            "closed_trades": total_closed,
            "wins": net_wins_count,
            "gross_wins": gross_wins_count,
            "losses": losses_count
        }
        
        day_groups = {}
        for t in completed_trades:
            d = t["date"]
            if d not in day_groups:
                day_groups[d] = {"date": d, "pnl": 0.0, "gross_pnl": 0.0, "charges": 0.0, "trades_count": 0, "wins": 0, "losses": 0, "capital_used": 0.0}
            
            day_groups[d]["trades_count"] += 1
            day_groups[d]["capital_used"] += float(t.get("capital_used") or 0)
            if t["status"] == "closed":
                day_groups[d]["pnl"] += t["net_pnl"]
                day_groups[d]["gross_pnl"] += t["gross_pnl"]
                day_groups[d]["charges"] += t["charges"]
                if t["net_pnl"] > 0:
                    day_groups[d]["wins"] += 1
                else:
                    day_groups[d]["losses"] += 1
                    
        day_wise_pnl = sorted(list(day_groups.values()), key=lambda x: x["date"], reverse=True)
        
        return {
            "status": "success",
            "summary": summary,
            "day_wise_pnl": day_wise_pnl,
            "trades": completed_trades
        }
    except Exception as e:
        logger.error(f"Error compiling intraday audit: {e}")
        raise HTTPException(status_code=500, detail=str(e))

class ManualExitRequest(BaseModel):
    symbol: str

@router.post("/positions/exit")
async def exit_position(req: ManualExitRequest, current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    from services.broker_adapter import broker_adapter
    
    if supabase_client:
        pos_res = supabase_client.table("portfolios").select("*").eq("user_id", user_id).eq("symbol", req.symbol).eq("status", "open").execute()
        if pos_res.data:
            pos = pos_res.data[0]
            res = broker_adapter.place_order(user_id, req.symbol, "sell", pos["quantity"], mode=pos.get("mode", "paper"))
            trading_engine.log_activity(user_id, f"Manual Exit executed for {req.symbol} ({res.get('status')})")
            return {"status": "success", "message": f"Position {req.symbol} exited"}

    return {"status": "error", "message": "Position not found"}

@router.get("/wallet")
def get_wallet(current_user: dict = Depends(get_current_user)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
    
    user_id = current_user['id']
    res = supabase_client.table("virtual_wallets").select("*").eq("user_id", user_id).execute()
    if not res.data:
        ins = supabase_client.table("virtual_wallets").insert({"user_id": user_id, "balance": 200000.00}).execute()
        wallet = ins.data[0]
    else:
        wallet = res.data[0]
        
    tx_res = supabase_client.table("virtual_transactions").select("*").eq("wallet_id", wallet["id"]).order("timestamp", desc=True).limit(20).execute()
    
    return {
        "balance": wallet["balance"],
        "transactions": tx_res.data
    }

@router.get("/portfolio")
def get_auto_portfolio(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    res = supabase_client.table("portfolios").select("*").eq("user_id", user_id).order("created_at", desc=True).execute()
    return {"status": "success", "positions": res.data}

@router.get("/orders")
def get_orders(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    res = supabase_client.table("trading_orders").select("*").eq("user_id", user_id).order("timestamp", desc=True).execute()
    return {"status": "success", "orders": res.data}

@router.get("/settings")
def get_settings(current_user: dict = Depends(get_current_user)):
    user_id = current_user['id']
    res = supabase_client.table("trading_settings").select("*").eq("user_id", user_id).execute()
    if not res.data:
        ins = supabase_client.table("trading_settings").insert({"user_id": user_id, "mode": "paper", "max_allocation_per_trade": 500}).execute()
        return ins.data[0]
    return res.data[0]
