import os
import sys
import json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import supabase_client

def main():
    print("=== 1. TRADING ORDERS TODAY (2026-07-24) ===")
    orders_today = supabase_client.table('trading_orders').select('*').gte('timestamp', '2026-07-24T00:00:00Z').order('timestamp').execute()
    print(json.dumps(orders_today.data, indent=2, default=str))

    print("\n=== 2. ALL TRADING ORDERS RECENT (2026-07-23 & 2026-07-24) ===")
    orders_recent = supabase_client.table('trading_orders').select('*').gte('timestamp', '2026-07-23T00:00:00Z').order('timestamp').execute()
    print(json.dumps(orders_recent.data, indent=2, default=str))

    print("\n=== 3. PORTFOLIOS / POSITIONS ===")
    portfolios = supabase_client.table('portfolios').select('*').execute()
    print(json.dumps(portfolios.data, indent=2, default=str))

    print("\n=== 4. VIRTUAL TRANSACTIONS TODAY (2026-07-24) ===")
    tx_today = supabase_client.table('virtual_transactions').select('*').gte('timestamp', '2026-07-24T00:00:00Z').order('timestamp').execute()
    print(json.dumps(tx_today.data, indent=2, default=str))

    print("\n=== 5. VIRTUAL TRANSACTIONS ALL (REENT) ===")
    tx_all = supabase_client.table('virtual_transactions').select('*').gte('timestamp', '2026-07-23T00:00:00Z').order('timestamp').execute()
    print(json.dumps(tx_all.data, indent=2, default=str))

    print("\n=== 6. VIRTUAL WALLET BALANCE ===")
    wallet = supabase_client.table('virtual_wallets').select('*').execute()
    print(json.dumps(wallet.data, indent=2, default=str))

if __name__ == '__main__':
    main()
