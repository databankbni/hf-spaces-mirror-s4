"""
Database Migration - Create password_reset_tokens table for secure password reset.

Stores bcrypt-hashed reset tokens with 1-hour expiry to support the
forgot-password / reset-password flow.

Usage:
    python -m migrations.create_password_reset_tokens_table

    Or copy the SQL from get_migration_sql() and run in Supabase SQL Editor.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.database import supabase_service


def get_password_reset_tokens_table_sql():
    return """
    CREATE TABLE IF NOT EXISTS password_reset_tokens (
        id BIGSERIAL PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        email TEXT NOT NULL,
        token_hash TEXT NOT NULL,
        expires_at TIMESTAMPTZ NOT NULL,
        used BOOLEAN NOT NULL DEFAULT false,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE INDEX IF NOT EXISTS idx_password_reset_email ON password_reset_tokens(email);
    CREATE INDEX IF NOT EXISTS idx_password_reset_user ON password_reset_tokens(user_id);
    CREATE INDEX IF NOT EXISTS idx_password_reset_expires ON password_reset_tokens(expires_at)
        WHERE used = false;
    """


def get_migration_sql():
    return get_password_reset_tokens_table_sql()


def migrate_password_reset_tokens_table():
    if supabase_service is None:
        print("✗ Supabase service client not initialized")
        return False

    sql = get_password_reset_tokens_table_sql()
    try:
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ password_reset_tokens table migration completed!")
        return True
    except Exception as e:
        print(f"⚠️  Could not execute via RPC: {e}")
        print("   Run the following SQL directly in Supabase SQL Editor:")
        print("=" * 60)
        print(sql)
        print("=" * 60)
        return False


def run_migration():
    print("Starting password_reset_tokens table migration...")
    print("=" * 60)
    ok = migrate_password_reset_tokens_table()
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
