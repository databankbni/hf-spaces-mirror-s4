import os
import sys
import json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database import supabase_client
from services.zerodha_charges import ZerodhaChargesCalculator

def main():

    print("=== FULL RECONCILIATION FOR 2026-07-24 ===")
    
    # 1. Orders today
    orders = supabase_client.table('trading_orders').select('*').gte('timestamp', '2026-07-24T00:00:00Z').execute().data
    print("Today's Orders:", json.dumps(orders, indent=2))
    
    # 2. Virtual Transactions today
    txs = supabase_client.table('virtual_transactions').select('*').gte('timestamp', '2026-07-24T00:00:00Z').order('timestamp').execute().data
    print("\nToday's Virtual Transactions:", json.dumps(txs, indent=2))

    # 3. Portfolios created/updated today or open
    ports = supabase_client.table('portfolios').select('*').gte('updated_at', '2026-07-23T00:00:00Z').execute().data
    print("\nRecent Portfolios:", json.dumps(ports, indent=2))

    # Calculate Zerodha charges for TATACONSUM: 10 shares buy @ 1110.20, sell @ 1087.60 (Loss -226.00)
    tc_charges = ZerodhaChargesCalculator.calculate_charges(1110.20, 1087.60, 10)
    print("\nCalculated Zerodha Charges for TATACONSUM (Buy 1110.20, Sell 1087.60, 10 Qty):")
    print(json.dumps(tc_charges, indent=2))

    # Calculate Zerodha charges for SONACOMS: 4 shares buy @ 726.05, sell @ 718.05 (Loss -32.00)
    s_charges = ZerodhaChargesCalculator.calculate_charges(726.05, 718.05, 4)
    print("\nCalculated Zerodha Charges for SONACOMS (Buy 726.05, Sell 718.05, 4 Qty):")
    print(json.dumps(s_charges, indent=2))


if __name__ == '__main__':
    main()
