"""
Database Migration - Add is_front_camera column to videos and upload_sessions tables.
Tracks whether a video was recorded with the front-facing camera.

The chunked-upload pipeline persists `is_front_camera` on both tables, but the
live Supabase schema predates that column. Without it, every upload was saved
to drafts because the insert failed with "column ... does not exist".

The backend now degrades gracefully via utils/db_compat.insert_compat(), so this
migration is optional for uploads to work — but run it to persist the flag.

Usage:
    python -m migrations.add_front_camera_column

    Or copy get_migration_sql() into the Supabase SQL Editor.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.database import supabase_service


def get_migration_sql():
    return """
    ALTER TABLE videos
        ADD COLUMN IF NOT EXISTS is_front_camera BOOLEAN NOT NULL DEFAULT FALSE;

    ALTER TABLE upload_sessions
        ADD COLUMN IF NOT EXISTS is_front_camera BOOLEAN NOT NULL DEFAULT FALSE;
    """


def run_migration():
    sql = get_migration_sql()
    try:
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ is_front_camera migration completed!")
        return True
    except Exception as e:
        print(f"⚠️  Could not execute via RPC: {e}")
        print("   Run the following SQL directly in Supabase SQL Editor:")
        print("=" * 60)
        print(sql)
        print("=" * 60)
        return False


if __name__ == "__main__":
    run_migration()
