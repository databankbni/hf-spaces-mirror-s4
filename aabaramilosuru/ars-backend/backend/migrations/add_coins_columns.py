"""
Database Migration - Add gold/silver coin balances and phone to users.

Adds the following columns to the `users` table:
  - gold_coins   INTEGER NOT NULL DEFAULT 0  (premium/reward coin balance)
  - silver_coins INTEGER NOT NULL DEFAULT 0  (daily/earned coin balance)
  - phone        TEXT                        (linked phone number)

The mobile wallet and profile read/write these values through the backend,
which persists them directly to Supabase.

Usage:
    python -m migrations.add_coins_columns

    Or copy the SQL from get_migration_sql() and run in Supabase SQL Editor.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.database import supabase_service


def get_coins_columns_sql():
    return """
    -- Gold & silver coin balances for the wallet
    ALTER TABLE users
        ADD COLUMN IF NOT EXISTS gold_coins INTEGER NOT NULL DEFAULT 0;

    ALTER TABLE users
        ADD COLUMN IF NOT EXISTS silver_coins INTEGER NOT NULL DEFAULT 0;

    -- Linked phone number (account section)
    ALTER TABLE users
        ADD COLUMN IF NOT EXISTS phone TEXT;
    """


def get_migration_sql():
    return get_coins_columns_sql()


def migrate_coins_columns():
    if supabase_service is None:
        print("✗ Supabase service client not initialized")
        return False

    sql = get_coins_columns_sql()
    try:
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ gold_coins / silver_coins / phone columns migration completed!")
        return True
    except Exception as e:
        print(f"⚠️  Could not execute via RPC: {e}")
        print("   Run the following SQL directly in Supabase SQL Editor:")
        print("=" * 60)
        print(sql)
        print("=" * 60)
        return False


def run_migration():
    print("Starting users columns migration...")
    print("=" * 60)
    ok = migrate_coins_columns()
    print()
    print("=" * 60)
    if ok:
        print("Migration completed successfully!")
    else:
        print("Migration could not be executed via RPC.")
        print("Please run the SQL manually in the Supabase SQL Editor.")
        print()
        print("Complete migration SQL:")
        print("=" * 60)
        print(get_migration_sql())
        print("=" * 60)


if __name__ == "__main__":
    run_migration()
