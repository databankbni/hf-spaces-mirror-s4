import json
import os
import yfinance as yf
import time
from pathlib import Path
import random

# Paths
BASE_DIR = Path(r"d:\10.ANTIGRAVITY\Stock Mobile\backend")
CONSTITUENTS_PATH = BASE_DIR / "data" / "index_constituents.json"
OUTPUT_PATH = BASE_DIR / "data" / "sector_industry_mapping.json"

def main():
    print("Loading constituents...")
    with open(CONSTITUENTS_PATH, "r") as f:
        data = json.load(f)
    
    # Collect all unique tickers
    all_tickers = set()
    for index_name, tickers in data.items():
        all_tickers.update(tickers)
    
    tickers_list = list(all_tickers)
    print(f"Found {len(tickers_list)} unique tickers. Fetching data via yfinance...")
    
    # Load existing mapping to resume if it failed midway
    full_data = {"metadata": {}, "mappings": {}}
    if OUTPUT_PATH.exists():
        try:
            with open(OUTPUT_PATH, "r") as f:
                full_data = json.load(f)
                if "mappings" not in full_data:
                    full_data = {"metadata": {}, "mappings": full_data}
        except Exception:
            pass
            
    mapping = full_data.get("mappings", {})
            
    # Remove already fetched tickers
    tickers_list = [t for t in tickers_list if t not in mapping or mapping[t].get("sector") == "Other"]
    print(f"{len(tickers_list)} tickers remaining to fetch.")
    
    for i, ticker_symbol in enumerate(tickers_list):
        print(f"[{i+1}/{len(tickers_list)}] Fetching {ticker_symbol}...")
        try:
            ticker = yf.Ticker(ticker_symbol)
            info = ticker.info
            mapping[ticker_symbol] = {
                "sector": info.get("sector", "Other"),
                "industry": info.get("industry", "Other"),
                "longName": info.get("longName", ticker_symbol)
            }
            # Save incrementally
            from datetime import datetime
            full_data["metadata"] = {
                "generated_at": datetime.utcnow().isoformat() + "Z",
                "source": "yfinance"
            }
            full_data["mappings"] = mapping
            with open(OUTPUT_PATH, "w") as f:
                json.dump(full_data, f, indent=4)
                
            # Random sleep to avoid rate limits (1 to 3 seconds)
            time.sleep(random.uniform(1.0, 3.0))
            
        except Exception as e:
            print(f"Failed to fetch info for {ticker_symbol}: {e}")
            mapping[ticker_symbol] = {
                "sector": "Other",
                "industry": "Other",
                "longName": ticker_symbol
            }
            # Longer sleep on failure
            time.sleep(5)
            
    print(f"Successfully cached mapping to {OUTPUT_PATH}")

if __name__ == "__main__":
    main()
