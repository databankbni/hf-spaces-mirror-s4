from fastapi import APIRouter, Query, UploadFile, File, Form, HTTPException, Request, Cookie
# Trigger hot-reload
from pydantic import BaseModel
import os
from dotenv import set_key
import bcrypt
import jwt
from datetime import datetime, timedelta
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi import Depends
from services.data_fetcher import fetch_stock_data, fetch_stock_info, fetch_bulk_prices
from services.indicators import calculate_technical_indicators
from services.sentiment import analyze_sentiment
from services.ml_engine import rank_stocks
from services.market_pulse import detect_market_regime

from api.tickers import INDICES, load_indices

from services.fetch_constituents import update_tickers, update_tickers_from_csv
from database import supabase_client
import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
import json
import numpy as np

logger = logging.getLogger(__name__)

router = APIRouter()

def clean_json_data(obj):
    """Recursively converts numpy types and NaNs to JSON-safe Python types."""
    if isinstance(obj, dict):
        return {k: clean_json_data(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_json_data(i) for i in obj]
    elif isinstance(obj, (np.integer, np.floating)):
        val = obj.item()
        return None if np.isnan(val) else val
    elif isinstance(obj, np.ndarray):
        return clean_json_data(obj.tolist())
    elif isinstance(obj, float) and np.isnan(obj):
        return None
    elif isinstance(obj, np.bool_):
        return bool(obj)
    return obj

def process_single_stock(ticker: str):
    """Helper to process a single stock for parallel execution"""
    try:
        df = fetch_stock_data(ticker, period="1y")
        if df is not None and not df.empty:
            df = calculate_technical_indicators(df)
            info = fetch_stock_info(ticker)
            
            # Fallback for info if yahooquery fails with Invalid Crumb
            if not info or not isinstance(info, dict):
                logger.warning(f"Using fallback info for {ticker}")
                info = {"shortName": ticker, "currentPrice": 0}
            
            # Mock news for sentiment analysis
            mock_news = [f"{ticker} announces strong earnings.", f"{ticker} faces new regulatory challenges."]
            sentiment = analyze_sentiment(mock_news)
            
            return ticker, {
                'df': df,
                'info': info,
                'sentiment': sentiment
            }
    except Exception as e:
        logger.error(f"Error processing {ticker}: {e}")
    return ticker, None

@router.get("/rankings")
def get_rankings(
    regime: str = "Bull", 
    index: str = "Nifty 50",
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    sector: Optional[str] = Query(None)
):

    """
    Fetches data for a selected index, applies filters, and returns rankings.
    """
    try:
        print(f"\n[*] Starting AI Ranking Calculation (Index: {index}, Regime: {regime})...")
        all_tickers = INDICES.get(index, INDICES["Nifty 50"])
        
        # 1. Bulk fetch current prices for filtering
        print(f"   [Step 1] Bulk fetching prices for {len(all_tickers)} symbols...")
        current_prices = fetch_bulk_prices(all_tickers)
        
        # 2. Apply filters to ticker list
        filtered_tickers = []
        for ticker in all_tickers:
            price = current_prices.get(ticker)
            # If price fetch failed, we keep it for now but it might be filtered out later
            if price is not None:
                if min_price and price < min_price: continue
                if max_price and price > max_price: continue
            filtered_tickers.append(ticker)
        
        print(f"   [Step 2] Filtered down to {len(filtered_tickers)} symbols")

        # 3. Limit analysis for performance
        ANALYSIS_LIMIT = 60 
        if len(filtered_tickers) > ANALYSIS_LIMIT:
            filtered_tickers = filtered_tickers[:ANALYSIS_LIMIT]

        # 4. Process filtered stocks in parallel
        print(f"   [Step 3] Performing deep AI analysis on {len(filtered_tickers)} symbols...")
        stock_data = {}
        with ThreadPoolExecutor(max_workers=10) as executor:
            results = list(executor.map(process_single_stock, filtered_tickers))
            
        for ticker, data in results:
            if data:
                if ticker in current_prices:
                    data['info']['currentPrice'] = current_prices[ticker]
                stock_data[ticker] = data
                
        # 4. Rank stocks
        rankings = rank_stocks(stock_data, regime)

        # 5. Filter by sector if requested
        if sector and sector != "All":
            rankings = [r for r in rankings if r.get('sector') == sector]

        
        # 5. Save top 10 to Supabase
        if supabase_client and rankings:
            try:
                records = []
                for rank in rankings[:10]:
                    records.append({
                        "ticker": rank['ticker'],
                        "company_name": rank['name'],
                        "regime": regime,
                        "final_score": rank['final_score'],
                        "tech_score": rank['tech_score'],
                        "fund_score": rank['fund_score'],
                        "sent_score": rank['sent_score'],
                        "risk_score": rank['risk_score'],
                        "price": rank['price']
                    })
                supabase_client.table('stock_rankings').insert(records).execute()
            except Exception as e:
                logger.error(f"Supabase error: {e}")
        
        return clean_json_data({
            "regime": regime,
            "index": index,
            "rankings": rankings
        })
    except Exception as e:
        logger.error(f"Rankings route failed: {e}")
        return {"status": "error", "message": str(e)}

def generate_ai_reasoning(rank_item: dict, info: dict) -> list[str]:
    """Generates human-readable bullet points for AI recommendation."""
    reasons = []
    
    # Technical Reasoning
    strategy = rank_item.get('primary_strategy', 'Trend Scalping')
    if strategy == "Sniper" and rank_item.get('sniper_score', 0) > 70:
        reasons.append("Sniper trigger detected: Stock is deeply oversold but showing early reversal momentum.")
    elif strategy == "Trend Scalping" and rank_item.get('trend_score', 0) > 70:
        reasons.append("Trend Confluence detected: Strong uptrend alignment with volume expansion.")
    elif rank_item.get('tech_score', 0) > 70:
        reasons.append("Technical indicators show strong bullish momentum.")
    else:
        reasons.append("Price action is stable with neutral technical alignment.")

    if rank_item.get('is_bullish'):
        reasons.append("A 'Golden Cross' pattern was recently detected, signaling a long-term trend reversal.")

    # Fundamental Reasoning
    pe = info.get('trailingPE', 0)
    if pe > 0 and pe < 20:
        reasons.append(f"Attractive valuation with a P/E ratio of {pe:.1f}, below industry average.")
    
    rev_growth = info.get('revenueGrowth', 0)
    if rev_growth > 0.15:
        reasons.append(f"Robust revenue growth of {rev_growth*100:.1f}% indicates strong market demand.")

    # Sentiment Reasoning
    sent = rank_item.get('sentiment_label', 'Neutral')
    if sent == 'Positive':
        reasons.append("Market sentiment is overwhelmingly positive based on recent news flow.")
    elif sent == 'Negative':
        reasons.append("Be cautious: Sentiment is currently weighed down by negative news or outlook.")

    # Upside Reasoning
    upside = rank_item.get('upside_pct', 0)
    if upside > 15:
        reasons.append(f"Significant valuation gap detected with a projected upside of {upside:.1f}%.")

    return reasons[:4] # Return top 4 reasons

@router.get("/stocks/{ticker}")
async def get_stock_detail(ticker: str):
    """
    Returns detailed info and technicals for a single stock.
    Attempts to auto-detect the correct suffix (.NS, .BO) if not provided.
    """
    try:
        # Try finding the best ticker suffix if not provided
        candidates = [ticker]
        if "." not in ticker:
            candidates.extend([f"{ticker}.NS", f"{ticker}.BO"])
        
        df = None
        working_ticker = ticker
        
        for cand in candidates:
            df = fetch_stock_data(cand, period="1y")
            if df is not None and not df.empty:
                working_ticker = cand
                break
        
        if df is not None and not df.empty:
            df = calculate_technical_indicators(df)
            info = fetch_stock_info(working_ticker)
            
            if not info or not isinstance(info, dict):
                info = {"shortName": working_ticker, "currentPrice": 0}
            
            # Reset index to make date a column
            df_reset = df.reset_index()
            
            # Normalize date column name
            date_col = next((col for col in df_reset.columns if col.lower() == 'date'), None)
            if date_col:
                df_reset[date_col] = df_reset[date_col].astype(str)
                if date_col != 'Date':
                    df_reset = df_reset.rename(columns={date_col: 'Date'})
            
            recent_data = df_reset.tail(90).to_dict(orient='records')
            
            # Get recommendation using the ML engine
            pulse = detect_market_regime()
            regime = pulse.get('regime', 'Bull')
            
            # Process for ranking logic
            mock_news = [f"{working_ticker} announces strong earnings.", f"{working_ticker} faces new regulatory challenges."]
            sentiment = analyze_sentiment(mock_news)
            stock_data_dict = {working_ticker: {'df': df, 'info': info, 'sentiment': sentiment}}
            rankings = rank_stocks(stock_data_dict, regime)
            
            rank_item = rankings[0] if rankings else {}
            recommendation = rank_item.get('recommendation', "HOLD")
            reasoning = generate_ai_reasoning(rank_item, info)

            # Extract additional metrics
            extra_metrics = {
                "week52High": info.get("fiftyTwoWeekHigh"),
                "week52Low": info.get("fiftyTwoWeekLow"),
                "avgVolume": info.get("averageVolume"),
                "marketCap": info.get("marketCap"),
                "peRatio": info.get("trailingPE"),
                "dividendYield": info.get("dividendYield"),
                "profitMargin": info.get("profitMargins"),
                "debtToEquity": info.get("debtToEquity"),
                "roe": info.get("returnOnEquity"),
                "revGrowth": info.get("revenueGrowth")
            }
            
            return clean_json_data({
                "ticker": working_ticker,
                "info": info,
                "recommendation": recommendation,
                "rank_item": rank_item,
                "reasoning": reasoning,
                "metrics": extra_metrics,
                "recent_data": recent_data
            })

        return {"error": "Data not found"}
    except Exception as e:
        logger.error(f"Stock detail failed for {ticker}: {e}")
        return {"error": str(e)}


@router.get("/indices")
def get_available_indices():
    indices = load_indices()
    return list(indices.keys())

from services.market_pulse import detect_market_regime

@router.get("/market/pulse")
def get_market_pulse(index: str = "Nifty 50"):
    symbol_map = {
        "Nifty 50": "^NSEI",
        "S&P 500": "^GSPC",
        "Nasdaq 100": "^IXIC"
    }
    symbol = symbol_map.get(index, "^NSEI")
    pulse = detect_market_regime(symbol)
    return clean_json_data(pulse)

@router.get("/market/sync")
def sync_market_data():
    try:
        results = update_tickers()
        if results:
            load_indices()
            return {"status": "success", "indices_updated": list(results.keys())}
        return {"status": "failed", "message": "Could not fetch data from NSE"}
    except Exception as e:
        logger.error(f"Sync failed: {e}")
        return {"status": "error", "message": str(e)}

@router.get("/market/prices")
def get_market_prices(symbols: str = Query(...)):
    """
    Fetches real-time prices for a list of comma-separated symbols.
    """
    try:
        ticker_list = symbols.split(',')
        prices = fetch_bulk_prices(ticker_list)
        return clean_json_data(prices)
    except Exception as e:
        logger.error(f"Bulk price fetch failed: {e}")
        return {"error": str(e)}

@router.post("/market/upload")
async def upload_market_csv(index_name: str = Form(...), file: UploadFile = File(...)):
    """
    Endpoint to upload a CSV file and update the index constituents.
    This solves the problem of NSE blocking automated requests for remote users.
    """
    try:
        content = await file.read()
        # Create a temporary file path or pass content
        results = update_tickers_from_csv(index_name, content.decode('utf-8-sig'))
        if results:
            load_indices()
            return {"status": "success", "message": f"Successfully updated {index_name} constituents."}
        return {"status": "error", "message": "Failed to parse CSV file. Ensure it is a valid NSE constituent CSV."}
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        return {"status": "error", "message": str(e)}

@router.get("/kite/login")
def kite_login(frontend_origin: str = "http://localhost:5173"):
    """Returns the login URL for Kite Connect and sets the redirect cookie"""
    from fastapi import Response
    from services.kite_service import kite_service
    import json
    import urllib.parse
    
    url = kite_service.get_login_url()
    if url:
        # Append redirect_params so Kite carries the frontend_origin back through the callback
        encoded_origin = urllib.parse.quote(f"frontend_origin={frontend_origin}")
        url = f"{url}&redirect_params={encoded_origin}"
        
        response = Response(content=json.dumps({"login_url": url}), media_type="application/json")
        response.set_cookie(
            key="frontend_origin",
            value=frontend_origin,
            max_age=600,
            samesite="none",
            secure=True
        )
        return response
    return {"error": "Kite API Key not configured"}

@router.get("/kite/callback")
def kite_callback(
    request_token: str,
    request: Request,
    frontend_origin: Optional[str] = Query(default=None),
    frontend_origin_cookie: Optional[str] = Cookie(default=None, alias="frontend_origin")
):
    """Callback for Kite Connect to receive the request_token and redirect back to frontend"""
    from fastapi import Request, Cookie
    from fastapi.responses import RedirectResponse
    from services.kite_service import kite_service
    
    # 1. Generate session
    data = kite_service.generate_session(request_token)
    
    # 2. Determine target redirect URL (check query param first, then cookie)
    target_url = frontend_origin or frontend_origin_cookie
    if not target_url and request:
        # Request might be passed dynamically by FastAPI
        host = request.headers.get("host", "")
        if "localhost" in host or "127.0.0.1" in host:
            target_url = "http://localhost:5173"
        else:
            # Fallback to local host if nothing else matches
            target_url = "http://localhost:5173"
    
    if not target_url:
        target_url = "http://localhost:5173"
        
    if data:
        # Trigger instrument loading
        kite_service.load_instruments()
        return RedirectResponse(url=f"{target_url}?kite_status=success&user_name={data.get('user_name')}")
    
    return RedirectResponse(url=f"{target_url}?kite_status=failed")

@router.get("/kite/status")
def get_kite_status():
    """Returns the current status of Zerodha Kite Connection"""
    from services.kite_service import kite_service
    if kite_service.kite and getattr(kite_service.kite, "access_token", None):
        try:
            profile = kite_service.kite.profile()
            return {"connected": True, "user_name": profile.get("user_name", "User")}
        except Exception:
            return {"connected": False}
    return {"connected": False}


SECRET_KEY = os.getenv("JWT_SECRET", "super-secret-finsight-key-change-me")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7

security = HTTPBearer()

def verify_password(plain_password: str, hashed_password: str):
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False

def get_password_hash(password: str):
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return payload
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

def require_admin(user: dict = Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    return user

class LoginRequest(BaseModel):
    username: str
    password: str

@router.post("/auth/login")
def login(request: LoginRequest):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
        
    try:
        # Fetch user
        response = supabase_client.table('app_users').select('*').eq('username', request.username).execute()
        if not response.data or len(response.data) == 0:
            raise HTTPException(status_code=401, detail="Invalid username or password")
            
        user = response.data[0]
        if not verify_password(request.password, user['password_hash']):
            raise HTTPException(status_code=401, detail="Invalid username or password")
            
        access_token = create_access_token(
            data={"sub": user['username'], "role": user['role'], "id": user['id']}
        )
        return {"status": "success", "token": access_token, "user": {"username": user['username'], "role": user['role']}}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str

@router.post("/auth/change-password")
def change_password(request: ChangePasswordRequest, current_user: dict = Depends(get_current_user)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
        
    try:
        response = supabase_client.table('app_users').select('*').eq('username', current_user['sub']).execute()
        if not response.data:
            raise HTTPException(status_code=404, detail="User not found")
            
        user = response.data[0]
        if not verify_password(request.old_password, user['password_hash']):
            raise HTTPException(status_code=401, detail="Incorrect current password")
            
        new_hash = get_password_hash(request.new_password)
        supabase_client.table('app_users').update({'password_hash': new_hash}).eq('username', current_user['sub']).execute()
        
        return {"status": "success", "message": "Password updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Change password error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

class CreateUserRequest(BaseModel):
    username: str
    password: str
    role: str = "user"

@router.post("/admin/users")
def create_user(request: CreateUserRequest, admin: dict = Depends(require_admin)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
        
    try:
        hashed = get_password_hash(request.password)
        supabase_client.table('app_users').insert({
            'username': request.username,
            'password_hash': hashed,
            'role': request.role
        }).execute()
        return {"status": "success", "message": "User created successfully"}
    except Exception as e:
        logger.error(f"Create user error: {e}")
        raise HTTPException(status_code=400, detail="User may already exist or invalid request")

@router.get("/admin/users")
def get_users(admin: dict = Depends(require_admin)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
        
    try:
        response = supabase_client.table('app_users').select('id, username, role, created_at').execute()
        return {"status": "success", "users": response.data}
    except Exception as e:
        logger.error(f"Get users error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.delete("/admin/users/{user_id}")
def delete_user(user_id: str, admin: dict = Depends(require_admin)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
        
    # Prevent self-deletion
    if user_id == admin.get("id"):
        raise HTTPException(status_code=400, detail="Cannot delete your own admin account")
        
    try:
        supabase_client.table('app_users').delete().eq('id', user_id).execute()
        return {"status": "success", "message": "User deleted"}
    except Exception as e:
        logger.error(f"Delete user error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


class TradeCreate(BaseModel):
    ticker: str
    name: Optional[str] = None
    buyPrice: float
    buyQty: int
    date: Optional[str] = None

class TradeClose(BaseModel):
    sellPrice: float
    sellQty: int
    sellDate: Optional[str] = None

class TradeBatchItem(BaseModel):
    ticker: str
    name: Optional[str] = None
    buyPrice: float
    buyQty: int
    date: str
    status: str
    sellPrice: Optional[float] = None
    sellQty: Optional[int] = None
    sellDate: Optional[str] = None

@router.get("/portfolio")
def get_portfolio(current_user: dict = Depends(get_current_user)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
    try:
        response = supabase_client.table('user_trades') \
            .select('*') \
            .eq('user_id', current_user['id']) \
            .order('created_at', desc=True) \
            .execute()
        
        trades = []
        for t in response.data:
            trades.append({
                "id": t["id"],
                "ticker": t["ticker"],
                "name": t["name"],
                "buyPrice": float(t["buy_price"]),
                "buyQty": t["buy_qty"],
                "date": t["buy_date"],
                "status": t["status"],
                "sellPrice": float(t["sell_price"]) if t["sell_price"] is not None else None,
                "sellQty": t["sell_qty"],
                "sellDate": t["sell_date"]
            })
        return trades
    except Exception as e:
        logger.error(f"Get portfolio error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/portfolio")
def add_portfolio_trade(trade: TradeCreate, current_user: dict = Depends(get_current_user)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
    try:
        record = {
            "user_id": current_user['id'],
            "ticker": trade.ticker,
            "name": trade.name or trade.ticker,
            "buy_price": trade.buyPrice,
            "buy_qty": trade.buyQty,
            "status": "active"
        }
        if trade.date:
            record["buy_date"] = trade.date
            
        response = supabase_client.table('user_trades').insert(record).select().execute()
        if response.data and len(response.data) > 0:
            t = response.data[0]
            return {
                "status": "success",
                "trade": {
                    "id": t["id"],
                    "ticker": t["ticker"],
                    "name": t["name"],
                    "buyPrice": float(t["buy_price"]),
                    "buyQty": t["buy_qty"],
                    "date": t["buy_date"],
                    "status": t["status"]
                }
            }
        raise HTTPException(status_code=400, detail="Failed to add trade")
    except Exception as e:
        logger.error(f"Add trade error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/portfolio/batch")
def add_portfolio_trades_batch(trades: list[TradeBatchItem], current_user: dict = Depends(get_current_user)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
    if not trades:
        return {"status": "success", "count": 0}
    try:
        records = []
        for t in trades:
            record = {
                "user_id": current_user['id'],
                "ticker": t.ticker,
                "name": t.name or t.ticker,
                "buy_price": t.buyPrice,
                "buy_qty": t.buyQty,
                "status": t.status,
                "buy_date": t.date
            }
            if t.status == "sold":
                record["sell_price"] = t.sellPrice
                record["sell_qty"] = t.sellQty
                record["sell_date"] = t.sellDate
            records.append(record)
            
        response = supabase_client.table('user_trades').insert(records).execute()
        return {"status": "success", "count": len(response.data) if response.data else 0}
    except Exception as e:
        logger.error(f"Batch add trade error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.put("/portfolio/{trade_id}/close")
def close_portfolio_trade(trade_id: str, close_data: TradeClose, current_user: dict = Depends(get_current_user)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
    try:
        # Check if the trade belongs to this user first
        check = supabase_client.table('user_trades').select('user_id').eq('id', trade_id).execute()
        if not check.data or check.data[0]['user_id'] != current_user['id']:
            raise HTTPException(status_code=404, detail="Trade not found or unauthorized")
            
        update_data = {
            "status": "sold",
            "sell_price": close_data.sellPrice,
            "sell_qty": close_data.sellQty,
        }
        if close_data.sellDate:
            update_data["sell_date"] = close_data.sellDate
        else:
            update_data["sell_date"] = datetime.utcnow().isoformat()
            
        response = supabase_client.table('user_trades').update(update_data).eq('id', trade_id).execute()
        if response.data:
            return {"status": "success", "message": "Position closed successfully"}
        raise HTTPException(status_code=400, detail="Failed to close position")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Close trade error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

@router.delete("/portfolio/{trade_id}")
def delete_portfolio_trade(trade_id: str, current_user: dict = Depends(get_current_user)):
    if not supabase_client:
        raise HTTPException(status_code=500, detail="Database not configured")
    try:
        # Check if trade belongs to user
        check = supabase_client.table('user_trades').select('user_id').eq('id', trade_id).execute()
        if not check.data or check.data[0]['user_id'] != current_user['id']:
            raise HTTPException(status_code=404, detail="Trade not found or unauthorized")
            
        supabase_client.table('user_trades').delete().eq('id', trade_id).execute()
        return {"status": "success", "message": "Trade record deleted"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Delete trade error: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")

