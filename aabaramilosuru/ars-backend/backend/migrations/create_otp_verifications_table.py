"""
Database Migration - Create otp_verifications table for OTP email verification.

Creates the otp_verifications table to store bcrypt-hashed OTP codes
with expiry, attempt tracking, IP rate limiting, and resend cooldown.

Usage:
    python -m migrations.create_otp_verifications_table

    Or copy the SQL from get_migration_sql() and run in Supabase SQL Editor.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.database import supabase_service


def get_otp_verifications_table_sql():
    return """
    CREATE TABLE IF NOT EXISTS otp_verifications (
        id BIGSERIAL PRIMARY KEY,
        email TEXT NOT NULL,
        otp_hash TEXT NOT NULL,
        expires_at TIMESTAMPTZ NOT NULL,
        attempts INTEGER NOT NULL DEFAULT 0,
        max_attempts INTEGER NOT NULL DEFAULT 3,
        used BOOLEAN NOT NULL DEFAULT false,
        ip_address TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE INDEX IF NOT EXISTS idx_otp_email_used ON otp_verifications(email, used);
    CREATE INDEX IF NOT EXISTS idx_otp_expires ON otp_verifications(expires_at)
        WHERE used = false;
    CREATE INDEX IF NOT EXISTS idx_otp_ip_created ON otp_verifications(ip_address, created_at);
    """


def get_migration_sql():
    return get_otp_verifications_table_sql()


def migrate_otp_verifications_table():
    if supabase_service is None:
        print("✗ Supabase service client not initialized")
        return False

    sql = get_otp_verifications_table_sql()
    try:
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ otp_verifications table migration completed!")
        return True
    except Exception as e:
        print(f"⚠️  Could not execute via RPC: {e}")
        print("   Run the following SQL directly in Supabase SQL Editor:")
        print("=" * 60)
        print(sql)
        print("=" * 60)
        return False


def run_migration():
    print("Starting otp_verifications table migration...")
    print("=" * 60)
    ok = migrate_otp_verifications_table()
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
