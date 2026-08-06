"""
Database Migration - Create messaging (DM), saved videos, and device token tables.

Creates:
  conversations      — 1:1 DM pairs (canonical user ordering via a unique pair)
  messages           — DM messages (text/media, read receipts)
  saved_videos       — user's saved/favorite videos
  device_tokens      — FCM push notification tokens per user

Usage:
    python -m migrations.create_messaging_tables

    Or copy get_migration_sql() into the Supabase SQL Editor.
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config.database import supabase_service


def get_migration_sql():
    return """
    CREATE TABLE IF NOT EXISTS conversations (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user1_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        user2_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        last_message TEXT,
        last_sender_id UUID REFERENCES users(id) ON DELETE SET NULL,
        last_message_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT conversations_pair_unique UNIQUE (user1_id, user2_id),
        CONSTRAINT conversations_order_ck CHECK (user1_id < user2_id)
    );

    CREATE INDEX IF NOT EXISTS idx_conversations_user1 ON conversations(user1_id);
    CREATE INDEX IF NOT EXISTS idx_conversations_user2 ON conversations(user2_id);

    CREATE TABLE IF NOT EXISTS messages (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        conversation_id UUID NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        sender_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        receiver_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        content TEXT NOT NULL DEFAULT '',
        message_type TEXT NOT NULL DEFAULT 'text'
            CHECK (message_type IN ('text', 'image', 'video', 'voice', 'system')),
        media_url TEXT,
        is_read BOOLEAN NOT NULL DEFAULT false,
        read_at TIMESTAMPTZ,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE INDEX IF NOT EXISTS idx_messages_conversation
        ON messages(conversation_id, created_at DESC);

    CREATE TABLE IF NOT EXISTS saved_videos (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        video_id UUID NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT saved_videos_unique UNIQUE (user_id, video_id)
    );

    CREATE INDEX IF NOT EXISTS idx_saved_videos_user ON saved_videos(user_id, created_at DESC);

    CREATE TABLE IF NOT EXISTS device_tokens (
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        token TEXT NOT NULL,
        platform TEXT NOT NULL DEFAULT 'android',
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        CONSTRAINT device_tokens_token_unique UNIQUE (token)
    );

    CREATE INDEX IF NOT EXISTS idx_device_tokens_user ON device_tokens(user_id);
    """


def run_migration():
    sql = get_migration_sql()
    try:
        supabase_service.rpc("exec_sql", {"query": sql}).execute()
        print("✓ messaging tables migration completed!")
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
