from database import supabase_client
from services.kite_service import kite_service
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class BrokerAdapter:
    def __init__(self):
        self.supabase = supabase_client

    def place_order(self, user_id: str, symbol: str, order_type: str, quantity: int, mode: str = "paper", price: float = None):
        logger.info(f"Placing {mode} {order_type} order for {quantity} {symbol}")
        
        # 1. Standardize symbols for exchange/Kite, Yahoo, and DB matching
        exchange = "NSE"
        clean_symbol = symbol.split(":")[-1].replace(".NS", "").replace(".BO", "")
        kite_symbol = f"{exchange}:{clean_symbol}"
        
        ltp = float(price) if price is not None and float(price) > 0 else 0.0
        try:
            if not ltp or ltp == 0.0:
                quotes = {}
                try:
                    quotes = kite_service.quote([kite_symbol])
                except Exception as e:
                    logger.warning(f"Kite quote failed in broker_adapter: {e}")
                    
                if quotes and kite_symbol in quotes:
                    ltp = quotes[kite_symbol].get("last_price", 0.0)
                
                if not ltp or ltp == 0.0:
                    logger.warning(f"Could not fetch LTP from Kite for {kite_symbol}. Falling back to Yahoo Finance.")
                    from services.data_fetcher import fetch_stock_data
                    df = fetch_stock_data(clean_symbol, period="5d")
                    if df is not None and not df.empty:
                        ltp = float(df.iloc[-1]["Close"])
                    else:
                        logger.warning(f"Yahoo Finance fetch failed for {clean_symbol}.")

            
            # Fallback to database portfolio price for paper trade liquidation/manual exit if price fetch failed
            if (not ltp or ltp == 0.0) and mode == "paper":
                logger.warning(f"LTP fetch failed for {clean_symbol}. Attempting database portfolio price fallback.")
                if self.supabase:
                    portfolio_res = self.supabase.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
                    matching = [p for p in (portfolio_res.data or []) if p.get("symbol", "").split(":")[-1].replace(".NS", "").replace(".BO", "") == clean_symbol]
                    if matching:
                        ltp = float(matching[0].get("current_price") or matching[0].get("average_price") or matching[0].get("avg_price") or 0.0)
                        if ltp > 0:
                            logger.info(f"Successfully fell back to database price of ₹{ltp:,.2f} for {clean_symbol}.")
            
            if (not ltp or ltp == 0.0) and mode == "paper" and order_type.lower() == "sell":
                # Ultimate paper sell fallback: default to 1.0 or entry price to guarantee liquidation completes
                logger.warning(f"Using Emergency fallback price for paper sell on {clean_symbol}.")
                ltp = 1.0
            elif not ltp or ltp == 0.0:
                logger.error(f"Cannot fetch LTP for {clean_symbol} from any source. Aborting order.")
                return {"status": "error", "message": f"Could not fetch live price for {clean_symbol}. Order aborted."}
        except Exception as e:
            logger.error(f"Error in broker_adapter quote fetching: {e}")
            return {"status": "error", "message": f"Price fetch error: {e}"}

        total_value = ltp * quantity

        if mode == "paper":
            return self._execute_paper_order(user_id, clean_symbol, order_type, quantity, ltp, total_value)
        else:
            return self._execute_live_order(user_id, clean_symbol, order_type, quantity, ltp)

    def _execute_paper_order(self, user_id: str, symbol: str, order_type: str, quantity: int, price: float, total_value: float):
        if not self.supabase:
            return {"status": "error", "message": "Supabase not connected"}

        try:
            # Check virtual wallet balance
            wallet_res = self.supabase.table("virtual_wallets").select("*").eq("user_id", user_id).execute()
            if not wallet_res.data:
                w_create = self.supabase.table("virtual_wallets").insert({"user_id": user_id, "balance": 20000.0}).execute()
                wallet = w_create.data[0]
            else:
                wallet = wallet_res.data[0]

            current_balance = float(wallet["balance"])

            if order_type.lower() == "buy":
                if current_balance < total_value:
                    return {"status": "rejected", "message": "Insufficient virtual balance"}
                
                # Deduct balance
                new_balance = current_balance - total_value
                self.supabase.table("virtual_wallets").update({"balance": new_balance}).eq("id", wallet["id"]).execute()
                
                # Log transaction
                self.supabase.table("virtual_transactions").insert({
                    "wallet_id": wallet["id"],
                    "amount": total_value,
                    "transaction_type": "trade_buy"
                }).execute()

                # Record Order — uses order_type for engine P&L queries
                self.supabase.table("trading_orders").insert({
                    "user_id": user_id,
                    "symbol": symbol,
                    "order_type": "buy",
                    "status": "executed",
                    "price": price,
                    "quantity": quantity,
                    "mode": "paper"
                }).execute()

                # Add to Portfolio — average_price is the correct column name in the database
                self.supabase.table("portfolios").insert({
                    "user_id": user_id,
                    "symbol": symbol,
                    "quantity": quantity,
                    "average_price": price,
                    "current_price": price,
                    "status": "open",
                    "mode": "paper"
                }).execute()
                
                return {"status": "executed", "price": price, "quantity": quantity, "message": "Paper BUY order executed"}

            elif order_type.lower() == "sell":
                # Find open position using normalized symbol matching
                portfolio_res = self.supabase.table("portfolios").select("*").eq("user_id", user_id).eq("status", "open").execute()
                matching_positions = [
                    p for p in (portfolio_res.data or []) 
                    if p.get("symbol", "").split(":")[-1].replace(".NS", "").replace(".BO", "") == symbol
                ]
                if not matching_positions:
                    return {"status": "rejected", "message": f"No open position found to sell for {symbol}"}
                
                position = matching_positions[0]
                
                # Add balance
                new_balance = current_balance + total_value
                self.supabase.table("virtual_wallets").update({"balance": new_balance}).eq("id", wallet["id"]).execute()
                
                # Read buy price — handle all possible column name variants
                buy_price_val = float(
                    position.get("avg_price") or
                    position.get("average_price") or
                    position.get("buy_price") or 0
                )
                buy_value = buy_price_val * int(position.get("quantity", quantity))
                sell_value = total_value
                pnl = sell_value - buy_value

                # Realistic Intraday (MIS) transaction charges
                # STT: only on sell side at 0.025% for intraday
                stt = sell_value * 0.00025
                txn = (buy_value + sell_value) * 0.0000345   # NSE exchange transaction charge
                gst = (txn) * 0.18                            # 18% GST on txn charges
                sebi = (buy_value + sell_value) * 0.000001    # SEBI turnover fee
                stamp = buy_value * 0.00003                   # Stamp duty on buy (intraday)
                total_charges = stt + txn + gst + sebi + stamp
                net_pnl = pnl - total_charges

                # Log the trade result
                self.supabase.table("virtual_transactions").insert({
                    "wallet_id": wallet["id"],
                    "amount": pnl,
                    "transaction_type": "trade_sell_profit" if pnl >= 0 else "trade_sell_loss"
                }).execute()

                # Log the charges separately
                self.supabase.table("virtual_transactions").insert({
                    "wallet_id": wallet["id"],
                    "amount": -total_charges,
                    "transaction_type": "trade_charges"
                }).execute()

                # Deduct charges from balance
                new_balance -= total_charges
                self.supabase.table("virtual_wallets").update({"balance": new_balance}).eq("id", wallet["id"]).execute()

                # Record Order — uses order_type for engine P&L queries
                self.supabase.table("trading_orders").insert({
                    "user_id": user_id,
                    "symbol": symbol,
                    "order_type": "sell",
                    "status": "executed",
                    "price": price,
                    "quantity": quantity,
                    "mode": "paper"
                }).execute()



                # Update Portfolio
                self.supabase.table("portfolios").update({
                    "status": "closed",
                    "current_price": price
                }).eq("id", position["id"]).execute()

                return {"status": "executed", "price": price, "pnl": pnl, "message": "Paper SELL order executed"}

        except Exception as e:
            logger.error(f"Error executing paper order: {e}")
            return {"status": "error", "message": str(e)}

    def _execute_live_order(self, user_id: str, symbol: str, order_type: str, quantity: int, current_price: float):
        # Placeholder for real Kite API call
        # e.g., kite_service.kite.place_order(variety=kite.VARIETY_REGULAR, exchange=kite.EXCHANGE_NSE, tradingsymbol=symbol, transaction_type=kite.TRANSACTION_TYPE_BUY, quantity=quantity, product=kite.PRODUCT_CNC, order_type=kite.ORDER_TYPE_MARKET)
        logger.warning("LIVE ORDER PLACEMENT IS NOT FULLY IMPLEMENTED YET. Simulating failure to protect capital.")
        return {"status": "rejected", "message": "Live trading not yet fully activated for safety."}

broker_adapter = BrokerAdapter()
