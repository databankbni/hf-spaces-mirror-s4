import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services.zerodha_charges import zerodha_calculator

def test_calculator():
    print("Testing ZerodhaChargesCalculator Version:", zerodha_calculator.VERSION)
    
    # Test 1: BAJAJ-AUTO (1 share @ 11115.50 BUY, 11230.00 SELL)
    res_bajaj = zerodha_calculator.calculate_charges(11115.50, 11230.00, 1)
    print("\nBAJAJ-AUTO (1 share @ 11115.50 / 11230.00):")
    print("  Brokerage:", res_bajaj['brokerage'])
    print("  STT:", res_bajaj['stt'])
    print("  Txn Charges:", res_bajaj['txn_charges'])
    print("  SEBI Charges:", res_bajaj['sebi_charges'])
    print("  GST:", res_bajaj['gst'])
    print("  Stamp Duty:", res_bajaj['stamp_duty'])
    print("  TOTAL CHARGES:", res_bajaj['total_charges'])
    assert res_bajaj['total_charges'] > 0

    # Test 2: BPCL (31 shares @ 315.95 BUY, 316.15 SELL)
    res_bpcl = zerodha_calculator.calculate_charges(315.95, 316.15, 31)
    print("\nBPCL (31 shares @ 315.95 / 316.15):")
    print("  TOTAL CHARGES:", res_bpcl['total_charges'])

    # Test 3: BOSCHLTD (1 share @ 41580.00 BUY, 41580.00 SELL)
    res_bosch = zerodha_calculator.calculate_charges(41580.00, 41580.00, 1)
    print("\nBOSCHLTD (1 share @ 41580.00 / 41580.00):")
    print("  Brokerage (max 20 per leg):", res_bosch['brokerage'])
    print("  TOTAL CHARGES:", res_bosch['total_charges'])

if __name__ == '__main__':
    test_calculator()
