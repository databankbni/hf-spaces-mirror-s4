import requests
import json
import os

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'en-US,en;q=0.9',
    'Accept': 'application/json, text/plain, */*',
    'Referer': 'https://www.nseindia.com/market-data/live-equity-market?symbol=NIFTY%2050'
}

# The NSE API requires a session cookie which is usually obtained by visiting the main page first
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

def get_session():
    """Visits the main page to get cookies"""
    try:
        print("Obtaining NSE session cookies...")
        SESSION.get("https://www.nseindia.com", timeout=5)
    except Exception as e:
        print(f"Error getting session: {e}")

def fetch_index_constituents(index_symbol):
    """Fetches symbols for a given index from NSE API"""
    url = f"https://www.nseindia.com/api/equity-stockIndices?index={index_symbol.replace(' ', '%20')}"
    try:
        response = SESSION.get(url, timeout=5)
        if response.status_code == 200:
            data = response.json()
            # The first item in 'data' is the index itself, constituents follow
            symbols = [item['symbol'] + ".NS" for item in data['data'][1:] if 'symbol' in item]
            return symbols
        elif response.status_code == 403:
            print(f"  Access Denied (403) for {index_symbol}. NSE might be blocking the request.")
            return []
        else:
            print(f"Failed to fetch {index_symbol}: {response.status_code}")
            return []
    except Exception as e:
        print(f"Error fetching {index_symbol}: {e}")
        return []

import glob

def fetch_from_local_csv(index_name):
    """Parses local NSE CSV files if present in the root directory"""
    patterns = {
        "Nifty 50": "MW-NIFTY-50-*.csv",
        "Nifty Bank": "MW-NIFTY-BANK-*.csv",
        "Nifty 500": "MW-NIFTY-500-*.csv",
        "Nifty IT": "MW-NIFTY-IT-*.csv"
    }
    
    pattern = patterns.get(index_name)
    if not pattern: return None
        
    current_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(os.path.dirname(current_dir))
    
    files = glob.glob(os.path.join(root_dir, pattern))
    if not files: return None
        
    latest_file = max(files, key=os.path.getmtime)
    print(f"  Found local CSV: {os.path.basename(latest_file)}")
    
    try:
        with open(latest_file, mode='r', encoding='utf-8-sig') as f:
            return parse_csv_content(f.read())
    except Exception as e:
        print(f"  Error reading {latest_file}: {e}")
        return None

def parse_csv_content(content):
    """Common parser for CSV content from file or string"""
    import csv
    import io
    
    symbols = []
    try:
        f = io.StringIO(content)
        reader = csv.DictReader(f)
        for row in reader:
            symbol = row.get('SYMBOL') or row.get('Symbol')
            if symbol and symbol.strip():
                clean_sym = symbol.strip().replace('"', '').replace(',', '')
                # Avoid index names themselves
                if clean_sym and not clean_sym.startswith('NIFTY') and not clean_sym.startswith('BANK'):
                    symbols.append(clean_sym + ".NS")
        return symbols
    except Exception as e:
        print(f"  Error parsing CSV: {e}")
        return None

def update_tickers_from_csv(index_name, content):
    """Updates a single index from uploaded CSV content"""
    symbols = parse_csv_content(content)
    if symbols:
        # Load current data
        current_dir = os.path.dirname(os.path.abspath(__file__))
        data_dir = os.path.join(os.path.dirname(current_dir), "data")
        output_path = os.path.join(data_dir, "index_constituents.json")
        
        results = {}
        if os.path.exists(output_path):
            with open(output_path, "r") as f:
                results = json.load(f)
        
        results[index_name] = symbols
        
        os.makedirs(data_dir, exist_ok=True)
        with open(output_path, "w") as f:
            json.dump(results, f, indent=4)
        return results
    return None

def update_tickers():
    from .kite_service import kite_service
    # If Kite is active, try to refresh instruments list first
    if kite_service.kite and kite_service.kite.access_token:
        try:
            kite_service.load_instruments()
        except Exception:
            pass

    get_session()
    
    # HARDCODED FALLBACKS (Priority 3)
    # These ensure the app works even if NSE is 100% blocked
    FALLBACKS = {
        "Nifty 50": ["ADANIENT.NS", "ADANIPORTS.NS", "APOLLOHOSP.NS", "ASIANPAINT.NS", "AXISBANK.NS", "BAJAJ-AUTO.NS", "BAJFINANCE.NS", "BAJAJFINSV.NS", "BPCL.NS", "BHARTIARTL.NS", "BRITANNIA.NS", "CIPLA.NS", "COALINDIA.NS", "DIVISLAB.NS", "DRREDDY.NS", "EICHERMOT.NS", "GRASIM.NS", "HCLTECH.NS", "HDFCBANK.NS", "HDFCLIFE.NS", "HEROMOTOCO.NS", "HINDALCO.NS", "HINDUNILVR.NS", "ICICIBANK.NS", "ITC.NS", "INDUSINDBK.NS", "INFY.NS", "JSWSTEEL.NS", "KOTAKBANK.NS", "LTIM.NS", "LT.NS", "M&M.NS", "MARUTI.NS", "NTPC.NS", "NESTLEIND.NS", "ONGC.NS", "POWERGRID.NS", "RELIANCE.NS", "SBILIFE.NS", "SBIN.NS", "SUNPHARMA.NS", "TCS.NS", "TATACONSUM.NS", "TATAMOTORS.NS", "TATASTEEL.NS", "TECHM.NS", "TITAN.NS", "ULTRACEMCO.NS", "UPL.NS", "WIPRO.NS"],
        "Nifty Bank": ["AUBANK.NS", "AXISBANK.NS", "BANDHANBNK.NS", "FEDERALBNK.NS", "HDFCBANK.NS", "ICICIBANK.NS", "IDFCFIRSTB.NS", "INDUSINDBK.NS", "KOTAKBANK.NS", "PNB.NS", "RBLBANK.NS", "SBIN.NS"],
        "US Tech (Nasdaq)": ["AAPL", "MSFT", "AMZN", "NVDA", "META", "GOOGL", "TSLA", "AVGO", "COST", "ADBE"]
    }

    indices_to_fetch = {
        "Nifty 50": "NIFTY 50",
        "Nifty Bank": "NIFTY BANK",
        "Nifty 500": "NIFTY 500",
        "Nifty IT": "NIFTY IT"
    }
    
    results = {}
    for name, symbol in indices_to_fetch.items():
        print(f"Syncing {name}...")
        
        symbols = None
        # Priority 1: Check for local CSV files
        symbols = fetch_from_local_csv(name)
        
        # Priority 2: Fetch from NSE API
        if not symbols:
            symbols = fetch_index_constituents(symbol)
            if symbols:
                print(f"  Fetched from NSE API")
        
        # Priority 3: Hardcoded Fallback
        if not symbols and name in FALLBACKS:
            print(f"  Using hardcoded fallback for {name}")
            symbols = FALLBACKS[name]
        
        if symbols:
            results[name] = symbols
            print(f"  Final count: {len(symbols)} symbols")
    
    if results:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        data_dir = os.path.join(os.path.dirname(current_dir), "data")
        os.makedirs(data_dir, exist_ok=True)
        
        output_path = os.path.join(data_dir, "index_constituents.json")
        with open(output_path, "w") as f:
            json.dump(results, f, indent=4)
        print(f"Updated {output_path} successfully!")
        return results
    return None

if __name__ == "__main__":
    update_tickers()
