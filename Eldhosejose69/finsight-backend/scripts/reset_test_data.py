import sys
import os

# Add backend to path so we can import modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import supabase_client
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def reset_data():
    try:
        if not supabase_client:
            logger.error("Supabase client not initialized. Check your .env file.")
            return

        # 1. Clear Virtual Wallets (this will cascade delete virtual_transactions)
        logger.info("Clearing virtual_wallets and transactions...")
        supabase_client.table("virtual_wallets").delete().neq("id", "00000000-0000-0000-0000-000000000000").execute()

        # 2. Clear Portfolios
        logger.info("Clearing portfolios...")
        supabase_client.table("portfolios").delete().neq("id", "00000000-0000-0000-0000-000000000000").execute()

        # 3. Clear Trading Orders
        logger.info("Clearing trading_orders...")
        supabase_client.table("trading_orders").delete().neq("id", "00000000-0000-0000-0000-000000000000").execute()

        logger.info("SUCCESS: All Vaults, Transactions, Portfolios, and Orders have been cleared!")
        logger.info("Please refresh your browser.")

    except Exception as e:
        logger.error(f"Failed to reset data: {e}")

if __name__ == "__main__":
    reset_data()
