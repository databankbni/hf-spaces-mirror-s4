"""
Database Migration - Create/Update sounds table and update videos table
Adds fingerprint-based deduplication columns to sounds table,
adds sound_id, hls_manifest_url, and processing_status to videos table.

This migration is designed to run against Supabase (PostgreSQL).
It uses the supabase_service client to execute SQL via RPC,
or can be run directly in the Supabase SQL Editor.

Usage:
    python -m migrations.create_sounds_table
    
    Or copy the SQL from get_migration_sql() and run in Supabase SQL Editor.
"""

import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.database import supabase_service


def get_sounds_table_sql():
    """
    SQL to create the sounds table with all required columns and indexes.
    Uses CREATE TABLE IF NOT EXISTS and ADD COLUMN IF NOT EXISTS for idempotency.
    """
    return """
    -- Create sounds table if it doesn't exist
    CREATE TABLE IF NOT EXISTS sounds (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        title TEXT NOT NULL,
        audio_url TEXT NOT NULL,
        cover_url TEXT,
        fingerprint TEXT NOT NULL,
        duration NUMERIC NOT NULL DEFAULT 0,
        used_count INTEGER NOT NULL DEFAULT 1,
        creator_id UUID REFERENCES users(id),
        category TEXT,
        is_trending BOOLEAN NOT NULL DEFAULT false,
        is_blocked BOOLEAN NOT NULL DEFAULT false,
        is_licensed BOOLEAN NOT NULL DEFAULT false,
        is_original BOOLEAN NOT NULL DEFAULT false,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT unique_fingerprint UNIQUE (fingerprint)
    );

    -- Create indexes on sounds table
    CREATE INDEX IF NOT EXISTS idx_sounds_fingerprint ON sounds(fingerprint);
    CREATE INDEX IF NOT EXISTS idx_sounds_trending ON sounds(is_trending) WHERE is_trending = true;
    CREATE INDEX IF NOT EXISTS idx_sounds_blocked ON sounds(is_blocked);
    CREATE INDEX IF NOT EXISTS idx_sounds_category ON sounds(category);
    CREATE INDEX IF NOT EXISTS idx_sounds_creator ON sounds(creator_id);
    """


def get_videos_table_sql():
    """
    SQL to alter the videos table with sound_id, hls_manifest_url, and processing_status.
    """
    return """
    -- Add sound_id column to videos table (FK to sounds)
    ALTER TABLE videos ADD COLUMN IF NOT EXISTS sound_id UUID REFERENCES sounds(id);

    -- Add hls_manifest_url column to videos table
    ALTER TABLE videos ADD COLUMN IF NOT EXISTS hls_manifest_url TEXT;

    -- Add processing_status column to videos table
    ALTER TABLE videos ADD COLUMN IF NOT EXISTS processing_status TEXT DEFAULT 'pending';

    -- Create index on videos.sound_id
    CREATE INDEX IF NOT EXISTS idx_videos_sound_id ON videos(sound_id);
    """


def get_migration_sql():
    """Get the complete migration SQL for running in Supabase SQL Editor."""
    return get_sounds_table_sql() + "\n" + get_videos_table_sql()


def migrate_sounds_table():
    """Create/update the sounds table with fingerprint deduplication columns."""
    if supabase_service is None:
        print("✗ Supabase service client not initialized")
        return False

    sql = get_sounds_table_sql()
    try:
        # Execute via Supabase RPC (requires a helper function in Supabase)
        # If exec_sql RPC is not available, run the SQL directly in Supabase SQL Editor
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ Sounds table migration completed!")
        return True
    except Exception as e:
        print(f"⚠️  Could not execute via RPC: {e}")
        print("   Run the following SQL directly in Supabase SQL Editor:")
        print("=" * 60)
        print(sql)
        print("=" * 60)
        return False


def migrate_videos_table():
    """Add sound_id, hls_manifest_url, and processing_status to videos table."""
    if supabase_service is None:
        print("✗ Supabase service client not initialized")
        return False

    sql = get_videos_table_sql()
    try:
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ Videos table migration completed!")
        return True
    except Exception as e:
        print(f"⚠️  Could not execute via RPC: {e}")
        print("   Run the following SQL directly in Supabase SQL Editor:")
        print("=" * 60)
        print(sql)
        print("=" * 60)
        return False


def run_all_migrations():
    """Run all database migrations for the sound extraction system."""
    print("Starting Sound Extraction System migrations...")
    print("=" * 60)

    sounds_ok = migrate_sounds_table()
    print()
    videos_ok = migrate_videos_table()

    print()
    print("=" * 60)
    if sounds_ok and videos_ok:
        print("All migrations completed successfully!")
    else:
        print("Some migrations could not be executed via RPC.")
        print("Please run the SQL manually in the Supabase SQL Editor.")
        print()
        print("Complete migration SQL:")
        print("=" * 60)
        print(get_migration_sql())
        print("=" * 60)


if __name__ == "__main__":
    run_all_migrations()
