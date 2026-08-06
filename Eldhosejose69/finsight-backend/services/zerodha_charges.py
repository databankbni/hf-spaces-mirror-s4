"""
Centralized Zerodha Equity Intraday Charges Calculator
Version: ZERODHA_EQ_INTRADAY_2026_07
Authoritative calculator for Paper Trading, Strategy Lab, and Post-Session Audits.
"""

class ZerodhaChargesCalculator:
    VERSION = "ZERODHA_EQ_INTRADAY_2026_07"

    @staticmethod
    def calculate_charges(buy_price: float, sell_price: float, quantity: int) -> dict:
        """
        Calculates exact Indian Equity Intraday transaction charges according to Zerodha specifications:
        - Brokerage: 0.03% or ₹20 per executed order leg, whichever is lower
        - STT: 0.025% on sell side turnover
        - Exchange Txn Charges (NSE): 0.00307% of total turnover
        - SEBI Charges: 0.0001% (₹10 per crore)
        - GST: 18% on (Brokerage + Exchange Txn Charges + SEBI Charges)
        - Stamp Duty: 0.003% on buy turnover
        """
        buy_turnover = float(buy_price) * int(quantity)
        sell_turnover = float(sell_price) * int(quantity)
        total_turnover = buy_turnover + sell_turnover

        # 1. Brokerage (Max ₹20 per leg)
        brokerage_buy = min(20.0, buy_turnover * 0.0003)
        brokerage_sell = min(20.0, sell_turnover * 0.0003)
        total_brokerage = brokerage_buy + brokerage_sell

        # 2. STT (0.025% on Sell side)
        stt = sell_turnover * 0.00025

        # 3. Exchange Transaction Charges (0.00307% NSE)
        txn_charges = total_turnover * 0.0000307

        # 4. SEBI Turnover Charges (0.0001%)
        sebi_charges = total_turnover * 0.000001

        # 5. GST (18% on Brokerage + Txn Charges + SEBI Charges)
        gst_taxable_base = total_brokerage + txn_charges + sebi_charges
        gst = gst_taxable_base * 0.18

        # 6. Stamp Duty (0.003% on Buy side)
        stamp_duty = buy_turnover * 0.00003

        total_charges = total_brokerage + stt + txn_charges + sebi_charges + gst + stamp_duty

        return {
            "version": ZerodhaChargesCalculator.VERSION,
            "buy_turnover": round(buy_turnover, 2),
            "sell_turnover": round(sell_turnover, 2),
            "total_turnover": round(total_turnover, 2),
            "brokerage": round(total_brokerage, 4),
            "stt": round(stt, 4),
            "txn_charges": round(txn_charges, 4),
            "sebi_charges": round(sebi_charges, 4),
            "gst": round(gst, 4),
            "stamp_duty": round(stamp_duty, 4),
            "total_charges": round(total_charges, 2)
        }

zerodha_calculator = ZerodhaChargesCalculator()
