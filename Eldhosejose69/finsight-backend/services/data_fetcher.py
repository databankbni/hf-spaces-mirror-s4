from yahooquery import Ticker
import pandas as pd
import logging
import time
from datetime import datetime, timedelta
from .kite_service import kite_service

logger = logging.getLogger(__name__)

def _clean_symbol(ticker_symbol: str) -> str:
    """Removes .NS suffix and maps Yahoo index symbols to Kite symbols"""
    mapping = {
        "^NSEI": "NIFTY 50",
        "^BSESN": "SENSEX",
        "^NSEBANK": "NIFTY BANK",
        "^CNXIT": "NIFTY IT"
    }
    if ticker_symbol in mapping:
        return mapping[ticker_symbol]
    return ticker_symbol.replace(".NS", "").replace(".BO", "")

def fetch_stock_data(ticker_symbol: str, period: str = "1y", interval: str = "1d") -> pd.DataFrame | None:
    """
    Fetches historical stock data. Prioritizes Kite Connect, falls back to yahooquery.
    """
    # 1. Try Kite Connect
    if kite_service.kite and kite_service.kite.access_token:
        try:
            trading_symbol = _clean_symbol(ticker_symbol)
            token = kite_service.get_instrument_token(trading_symbol)
            
            if token:
                # Map period to days
                days_map = {"1y": 365, "1mo": 30, "3mo": 90, "6mo": 180, "5d": 5, "5y": 1825, "max": 3650}
                days = days_map.get(period, 365)
                
                to_date = datetime.now()
                from_date = to_date - timedelta(days=days)
                
                # Map yahooquery style interval to Kite style
                kite_interval_map = {
                    "1m": "minute",
                    "3m": "3minute",
                    "5m": "5minute",
                    "15m": "15minute",
                    "30m": "30minute",
                    "60m": "60minute",
                    "1d": "day"
                }
                k_interval = kite_interval_map.get(interval, "day")
                
                records = kite_service.historical_data(
                    token, 
                    from_date=from_date, 
                    to_date=to_date, 
                    interval=k_interval
                )
                
                if records:
                    df = pd.DataFrame(records)
                    df.set_index('date', inplace=True)
                    # Rename columns to match existing format
                    df.rename(columns={
                        'open': 'Open',
                        'high': 'High',
                        'low': 'Low',
                        'close': 'Close',
                        'volume': 'Volume'
                    }, inplace=True)
                    return df
        except Exception as e:
            logger.error(f"Kite fetch failed for {ticker_symbol}, falling back: {e}")

    # 2. Fallback to yahooquery
    try:
        time.sleep(0.3) # Gentle rate limiting
        yahoo_symbol = ticker_symbol if (ticker_symbol.endswith('.NS') or ticker_symbol.endswith('.BO') or ticker_symbol.startswith('^')) else f"{ticker_symbol}.NS"
        t = Ticker(yahoo_symbol, asynchronous=False)
        df = t.history(period=period, interval=interval)
        
        if df.empty or isinstance(df, dict):
            logger.warning(f"No data found for {ticker_symbol} (Yahoo symbol: {yahoo_symbol})")
            return None
            
        if isinstance(df.index, pd.MultiIndex):
            df = df.xs(yahoo_symbol)
            
        column_map = {
            'open': 'Open',
            'high': 'High',
            'low': 'Low',
            'close': 'Close',
            'volume': 'Volume',
            'adjclose': 'Adj Close'
        }
        df = df.rename(columns=column_map)
        return df
    except Exception as e:
        logger.error(f"Error fetching data for {ticker_symbol}: {e}")
        return None

def fetch_stock_info(ticker_symbol: str) -> dict | None:
    """
    Fetches fundamental info for a stock.
    Kite doesn't provide extensive fundamental data like Yahoo, 
    so we mostly keep Yahoo for this or merge basic Kite quote info.
    """
    # 1. Get basic info from Kite if available
    kite_info = {}
    if kite_service.kite and kite_service.kite.access_token:
        try:
            trading_symbol = _clean_symbol(ticker_symbol)
            quote = kite_service.quote([f"NSE:{trading_symbol}"])
            if f"NSE:{trading_symbol}" in quote:
                q = quote[f"NSE:{trading_symbol}"]
                kite_info = {
                    "currentPrice": q.get("last_price"),
                    "previousClose": q.get("ohlc", {}).get("close"),
                    "open": q.get("ohlc", {}).get("open"),
                    "high": q.get("ohlc", {}).get("high"),
                    "low": q.get("ohlc", {}).get("low"),
                    "volume": q.get("volume"),
                }
        except Exception as e:
            logger.warning(f"Kite quote failed for {ticker_symbol}: {e}")

    # 2. Get full info from Yahoo
    try:
        t = Ticker(ticker_symbol, asynchronous=False)
        all_info = t.all_modules
        if ticker_symbol in all_info:
            info = all_info[ticker_symbol]
            if not isinstance(info, dict): return None if not kite_info else kite_info
                
            summary = info.get('summaryDetail', {})
            price = info.get('financialData', {})
            stats = info.get('defaultKeyStatistics', {})
            profile = info.get('assetProfile', {})
            
            extracted = {}
            for d in [summary, price, stats, profile]:
                for k, v in d.items():
                    if isinstance(v, dict):
                        extracted[k] = v.get('raw', v.get('fmt'))
                    else:
                        extracted[k] = v
            
            extracted['shortName'] = info.get('quoteType', {}).get('shortName', ticker_symbol)
            
            # Merge Kite info (more real-time) over Yahoo
            if kite_info:
                extracted.update(kite_info)
            else:
                extracted['currentPrice'] = extracted.get('currentPrice', extracted.get('previousClose', 0))
            
            return extracted

        return None if not kite_info else kite_info
    except Exception as e:
        logger.error(f"Error fetching info for {ticker_symbol}: {e}")
        return None if not kite_info else kite_info


def fetch_bulk_prices(ticker_symbols: list[str]) -> dict[str, float]:
    """
    Fetches current prices for multiple tickers.
    Optimized for Kite LTP (Last Traded Price) for maximum speed.
    """
    # 1. Try Kite Connect (Live Data)
    if kite_service.kite and getattr(kite_service.kite, 'access_token', None):
        try:
            kite_symbols = [f"NSE:{_clean_symbol(s)}" for s in ticker_symbols]
            # .ltp() is significantly faster than .quote() for just prices
            ltp_data = kite_service.kite.ltp(kite_symbols)
            prices = {}
            for s in ticker_symbols:
                ks = f"NSE:{_clean_symbol(s)}"
                if ks in ltp_data:
                    prices[s] = ltp_data[ks].get("last_price")
            if prices:
                return prices
        except Exception as e:
            logger.error(f"Kite bulk price fetch failed: {e}")

    # 2. Fallback to Yahoo (15-Minute Delayed Data)
    logger.warning("Kite disconnected or failed. Falling back to DELAYED Yahoo data.")
    try:
        t = Ticker(ticker_symbols, asynchronous=False)
        all_info = t.price
        prices = {}
        for symbol, info in all_info.items():
            if isinstance(info, dict):
                price = info.get('regularMarketPrice')
                if price is not None:
                    prices[symbol] = price
        return prices
    except Exception as e:
        logger.error(f"Error fetching bulk prices: {e}")
        return {}


def fetch_bulk_stock_data(ticker_symbols: list[str], period: str = "5d", interval: str = "5m") -> dict[str, pd.DataFrame]:
    """
    Fetches historical stock data for multiple symbols in bulk using yahooquery.
    Returns a dictionary mapping clean symbols to DataFrames.
    """
    if not ticker_symbols:
        return {}

    try:
        # Standardize symbols for Yahoo Finance (.NS suffix)
        yahoo_symbols = [
            s if (s.endswith('.NS') or s.endswith('.BO') or s.startswith('^')) else f"{s}.NS"
            for s in ticker_symbols
        ]

        logger.info(f"Fetching bulk historical data for {len(yahoo_symbols)} symbols (period={period}, interval={interval})...")
        t = Ticker(yahoo_symbols, asynchronous=True)
        df = t.history(period=period, interval=interval)

        results = {}
        if df is None or df.empty:
            logger.warning("Bulk history fetch returned empty DataFrame.")
            return {}

        # Standardize columns
        column_map = {
            'open': 'Open',
            'high': 'High',
            'low': 'Low',
            'close': 'Close',
            'volume': 'Volume',
            'adjclose': 'Adj Close'
        }
        df = df.rename(columns=column_map)

        # Split MultiIndex DataFrame by symbol
        if isinstance(df.index, pd.MultiIndex):
            for clean_sym, yahoo_sym in zip(ticker_symbols, yahoo_symbols):
                try:
                    sub_df = df.xs(yahoo_sym)
                    if not sub_df.empty:
                        results[clean_sym] = sub_df
                except KeyError:
                    pass
        else:
            if len(ticker_symbols) == 1:
                results[ticker_symbols[0]] = df

        logger.info(f"Successfully extracted data for {len(results)} symbols.")
        return results
    except Exception as e:
        logger.error(f"Error in fetch_bulk_stock_data: {e}")
        return {}


