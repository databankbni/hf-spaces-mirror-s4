"""
ARS Nepal - Messaging Routes (Direct Messages)

Conversations, messages, read receipts, and message notifications.
1:1 conversations with canonical (user1_id < user2_id) ordering.

Requires the `create_messaging_tables` migration (conversations/messages).
"""

import logging
from datetime import datetime, timezone

from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from config.database import supabase_service
from utils.response import success, error, handle_errors

logger = logging.getLogger(__name__)

messages_bp = Blueprint("messages", __name__)


def _canonical_pair(a, b):
    """Return (lower, higher) so a 1:1 conversation has one canonical row."""
    return (a, b) if a < b else (b, a)


def _user_profile(user_id):
    """Fetch the public profile fields used in conversation/message payloads."""
    try:
        res = (
            supabase_service.table("users")
            .select("id, username, display_name, avatar_small_url, avatar_medium_url, is_verified")
            .eq("id", user_id)
            .single()
            .execute()
        )
        u = res.data or {}
        return {
            "id": u.get("id"),
            "username": u.get("username"),
            "display_name": u.get("display_name") or u.get("username"),
            "avatar_url": u.get("avatar_medium_url") or u.get("avatar_small_url"),
            "is_verified": u.get("is_verified", False),
        }
    except Exception as e:
        logger.warning(f"Failed to fetch profile for {user_id}: {e}")
        return {"id": user_id}


def _notify_message(receiver_id, sender_name, conversation_id, preview):
    """Create an in-app notification row for a new message."""
    try:
        notification_type = "message"
        supabase_service.table("notifications").insert(
            {
                "user_id": receiver_id,
                "type": notification_type,
                "title": "New message",
                "message": f"{sender_name}: {preview}",
                "data": {"conversation_id": str(conversation_id)},
                "is_read": False,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        ).execute()
    except Exception as e:
        logger.warning(f"Failed to create message notification: {e}")


@messages_bp.route("/conversations", methods=["GET"])
@jwt_required()
@handle_errors
def list_conversations():
    """List the authenticated user's conversations (most recent first)."""
    user_id = str(get_jwt_identity())

    res = (
        supabase_service.table("conversations")
        .select("*")
        .or_(f"user1_id.eq.{user_id},user2_id.eq.{user_id}")
        .order("last_message_at", desc=True)
        .limit(100)
        .execute()
    )

    conversations = []
    for c in res.data or []:
        other_id = c["user2_id"] if c["user1_id"] == user_id else c["user1_id"]
        other = _user_profile(other_id)

        # Unread count for this user
        unread = 0
        try:
            cnt = (
                supabase_service.table("messages")
                .select("id", count="exact")
                .eq("conversation_id", c["id"])
                .eq("receiver_id", user_id)
                .eq("is_read", False)
                .execute()
            )
            unread = cnt.count or 0
        except Exception:
            pass

        conversations.append(
            {
                "id": c["id"],
                "user": other,
                "last_message": c.get("last_message", ""),
                "last_sender_id": c.get("last_sender_id"),
                "last_message_at": c.get("last_message_at"),
                "unread_count": unread,
                "created_at": c.get("created_at"),
            }
        )

    return success({"conversations": conversations})


@messages_bp.route("/conversations", methods=["POST"])
@jwt_required()
@handle_errors
def get_or_create_conversation():
    """Get-or-create a 1:1 conversation with another user."""
    user_id = str(get_jwt_identity())
    data = request.get_json() or {}
    other_id = str(data.get("user_id", ""))

    if not other_id:
        return error("user_id is required", 400)
    if other_id == user_id:
        return error("Cannot message yourself", 400)

    # Verify the other user exists
    try:
        exists = (
            supabase_service.table("users")
            .select("id")
            .eq("id", other_id)
            .single()
            .execute()
        )
    except Exception:
        return error("User not found", 404)
    if not exists.data:
        return error("User not found", 404)

    u1, u2 = _canonical_pair(user_id, other_id)

    res = (
        supabase_service.table("conversations")
        .select("*")
        .eq("user1_id", u1)
        .eq("user2_id", u2)
        .execute()
    )

    if res.data:
        convo = res.data[0]
    else:
        insert_res = (
            supabase_service.table("conversations")
            .insert({"user1_id": u1, "user2_id": u2})
            .execute()
        )
        convo = insert_res.data[0] if insert_res.data else {}

    other = _user_profile(other_id)
    return success(
        {
            "id": convo["id"],
            "user": other,
            "created_at": convo.get("created_at"),
        }
    )


@messages_bp.route("/conversations/<conversation_id>", methods=["GET"])
@jwt_required()
@handle_errors
def get_conversation(conversation_id):
    """Get a conversation + the other user's profile."""
    user_id = str(get_jwt_identity())

    res = (
        supabase_service.table("conversations")
        .select("*")
        .eq("id", conversation_id)
        .single()
        .execute()
    )
    if not res.data:
        return error("Conversation not found", 404)

    c = res.data
    if c["user1_id"] != user_id and c["user2_id"] != user_id:
        return error("Not authorized", 403)

    other_id = c["user2_id"] if c["user1_id"] == user_id else c["user1_id"]
    return success(
        {
            "id": c["id"],
            "user": _user_profile(other_id),
            "last_message": c.get("last_message"),
            "last_message_at": c.get("last_message_at"),
        }
    )


@messages_bp.route("/conversations/<conversation_id>/messages", methods=["GET"])
@jwt_required()
@handle_errors
def list_messages(conversation_id):
    """List messages in a conversation, newest-first paginated."""
    user_id = str(get_jwt_identity())

    before = request.args.get("before")
    limit = min(request.args.get("limit", 50, type=int), 100)

    res = (
        supabase_service.table("conversations")
        .select("user1_id, user2_id")
        .eq("id", conversation_id)
        .single()
        .execute()
    )
    if not res.data:
        return error("Conversation not found", 404)
    c = res.data
    if c["user1_id"] != user_id and c["user2_id"] != user_id:
        return error("Not authorized", 403)

    query = (
        supabase_service.table("messages")
        .select("*")
        .eq("conversation_id", conversation_id)
    )
    if before:
        query = query.lt("created_at", before)
    messages_res = query.order("created_at", desc=True).limit(limit).execute()

    msgs = [
        {
            "id": m["id"],
            "conversation_id": m["conversation_id"],
            "sender_id": m["sender_id"],
            "receiver_id": m["receiver_id"],
            "content": m.get("content", ""),
            "message_type": m.get("message_type", "text"),
            "media_url": m.get("media_url"),
            "is_read": m.get("is_read", False),
            "created_at": m.get("created_at"),
        }
        for m in (messages_res.data or [])
    ]
    msgs.reverse()  # oldest → newest

    return success({"messages": msgs})


@messages_bp.route("/conversations/<conversation_id>/messages", methods=["POST"])
@jwt_required()
@handle_errors
def send_message(conversation_id):
    """Send a message in a conversation."""
    user_id = str(get_jwt_identity())
    data = request.get_json() or {}

    content = (data.get("content") or "").strip()
    message_type = data.get("message_type", "text")
    media_url = data.get("media_url")

    if message_type == "text" and not content:
        return error("Message content is required", 400)
    if message_type not in ("text", "image", "video", "voice", "system"):
        return error("Invalid message type", 400)

    res = (
        supabase_service.table("conversations")
        .select("*")
        .eq("id", conversation_id)
        .single()
        .execute()
    )
    if not res.data:
        return error("Conversation not found", 404)
    c = res.data
    if c["user1_id"] != user_id and c["user2_id"] != user_id:
        return error("Not authorized", 403)

    receiver_id = c["user2_id"] if c["user1_id"] == user_id else c["user1_id"]

    msg_res = (
        supabase_service.table("messages")
        .insert(
            {
                "conversation_id": conversation_id,
                "sender_id": user_id,
                "receiver_id": receiver_id,
                "content": content,
                "message_type": message_type,
                "media_url": media_url,
                "is_read": False,
            }
        )
        .execute()
    )
    msg = msg_res.data[0] if msg_res.data else {}

    # Update conversation last-message fields
    try:
        supabase_service.table("conversations").update(
            {
                "last_message": content if content else f"[{message_type}]",
                "last_sender_id": user_id,
                "last_message_at": datetime.now(timezone.utc).isoformat(),
            }
        ).eq("id", conversation_id).execute()
    except Exception as e:
        logger.warning(f"Failed to update conversation last_message: {e}")

    # Notify the receiver
    me = _user_profile(user_id)
    preview = content if content else f"[{message_type}]"
    _notify_message(receiver_id, me.get("display_name") or me.get("username") or "User", conversation_id, preview[:100])

    return success(
        {
            "id": msg.get("id"),
            "conversation_id": conversation_id,
            "sender_id": user_id,
            "receiver_id": receiver_id,
            "content": msg.get("content", ""),
            "message_type": message_type,
            "media_url": media_url,
            "is_read": False,
            "created_at": msg.get("created_at"),
        },
        message="Message sent",
    )


@messages_bp.route("/conversations/<conversation_id>/read", methods=["PUT"])
@jwt_required()
@handle_errors
def mark_conversation_read(conversation_id):
    """Mark all messages in a conversation as read for the current user."""
    user_id = str(get_jwt_identity())

    res = (
        supabase_service.table("conversations")
        .select("user1_id, user2_id")
        .eq("id", conversation_id)
        .single()
        .execute()
    )
    if not res.data:
        return error("Conversation not found", 404)
    c = res.data
    if c["user1_id"] != user_id and c["user2_id"] != user_id:
        return error("Not authorized", 403)

    now = datetime.now(timezone.utc).isoformat()
    (
        supabase_service.table("messages")
        .update({"is_read": True, "read_at": now})
        .eq("conversation_id", conversation_id)
        .eq("receiver_id", user_id)
        .eq("is_read", False)
        .execute()
    )

    return success({"conversation_id": conversation_id, "marked_read": True})


@messages_bp.route("/messages/<message_id>", methods=["DELETE"])
@jwt_required()
@handle_errors
def delete_message(message_id):
    """Delete a message the user sent (or any message in their conversation)."""
    user_id = str(get_jwt_identity())

    res = (
        supabase_service.table("messages")
        .select("*")
        .eq("id", message_id)
        .single()
        .execute()
    )
    if not res.data:
        return error("Message not found", 404)
    msg = res.data
    if msg["sender_id"] != user_id and msg["receiver_id"] != user_id:
        return error("Not authorized", 403)

    (
        supabase_service.table("messages")
        .delete()
        .eq("id", message_id)
        .execute()
    )

    return success(message="Message deleted")
