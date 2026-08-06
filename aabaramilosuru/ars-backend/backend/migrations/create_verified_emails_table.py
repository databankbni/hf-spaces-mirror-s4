"""
Database Migration - Create verified_emails table for persistent email verification.

Stores email verification state across server restarts so users don't lose
their OTP verification if the server restarts between OTP and registration.

Usage:
    python -m migrations.create_verified_emails_table

    Or copy the SQL from get_migration_sql() and run in Supabase SQL Editor.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.database import supabase_service


def get_verified_emails_table_sql():
    return """
    CREATE TABLE IF NOT EXISTS verified_emails (
        id BIGSERIAL PRIMARY KEY,
        email TEXT NOT NULL,
        expires_at BIGINT NOT NULL,
        used BOOLEAN NOT NULL DEFAULT false,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE INDEX IF NOT EXISTS idx_verified_emails_email ON verified_emails(email, used);
    CREATE INDEX IF NOT EXISTS idx_verified_emails_expires ON verified_emails(expires_at)
        WHERE used = false;
    """


def get_migration_sql():
    return get_verified_emails_table_sql()


def migrate_verified_emails_table():
    if supabase_service is None:
        print("✗ Supabase service client not initialized")
        return False

    sql = get_verified_emails_table_sql()
    try:
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ verified_emails table migration completed!")
        return True
    except Exception as e:
        print(f"⚠️  Could not execute via RPC: {e}")
        print("   Run the following SQL directly in Supabase SQL Editor:")
        print("=" * 60)
        print(sql)
        print("=" * 60)
        return False


def run_migration():
    print("Starting verified_emails table migration...")
    print("=" * 60)
    ok = migrate_verified_emails_table()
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
