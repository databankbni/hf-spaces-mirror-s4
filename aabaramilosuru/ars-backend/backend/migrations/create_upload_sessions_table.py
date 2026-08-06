"""
Database Migration - Create upload_sessions table for chunked upload support.

Creates the upload_sessions table to track chunked upload progress with
resumable upload capability and session expiration.

Usage:
    python -m migrations.create_upload_sessions_table

    Or copy the SQL from get_migration_sql() and run in Supabase SQL Editor.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.database import supabase_service


def get_upload_sessions_table_sql():
    return """
    CREATE TABLE IF NOT EXISTS upload_sessions (
        id TEXT PRIMARY KEY,
        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        filename TEXT NOT NULL,
        file_size BIGINT NOT NULL,
        total_chunks INTEGER NOT NULL,
        received_chunks INTEGER[] NOT NULL DEFAULT '{}',
        checksum TEXT NOT NULL,
        description TEXT DEFAULT '',
        sound_id UUID REFERENCES sounds(id),
        privacy TEXT NOT NULL DEFAULT 'public',
        allow_comments BOOLEAN NOT NULL DEFAULT true,
        status TEXT NOT NULL DEFAULT 'in_progress'
            CHECK (status IN ('in_progress', 'completed', 'expired', 'failed')),
        is_front_camera BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        expires_at TIMESTAMPTZ NOT NULL,
        completed_at TIMESTAMPTZ,
        video_id UUID REFERENCES videos(id)
    );

    CREATE INDEX IF NOT EXISTS idx_upload_sessions_user ON upload_sessions(user_id);
    CREATE INDEX IF NOT EXISTS idx_upload_sessions_status ON upload_sessions(status);
    CREATE INDEX IF NOT EXISTS idx_upload_sessions_expires ON upload_sessions(expires_at)
        WHERE status = 'in_progress';
    """


def get_migration_sql():
    return get_upload_sessions_table_sql()


def migrate_upload_sessions_table():
    if supabase_service is None:
        print("✗ Supabase service client not initialized")
        return False

    sql = get_upload_sessions_table_sql()
    try:
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ upload_sessions table migration completed!")
        return True
    except Exception as e:
        print(f"⚠️  Could not execute via RPC: {e}")
        print("   Run the following SQL directly in Supabase SQL Editor:")
        print("=" * 60)
        print(sql)
        print("=" * 60)
        return False


def run_migration():
    print("Starting upload_sessions table migration...")
    print("=" * 60)
    ok = migrate_upload_sessions_table()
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
