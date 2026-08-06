"""In-process, per-session conversation memory.

Simple and dependency-free — suitable for a single-container Space. Swap for
Redis if you later run multiple replicas. Keeps only the recent turns to bound
context size and cost.
"""
import threading
import time
import config

_store = {}          # session_id -> {"messages": [...], "ts": float}
_lock = threading.Lock()
_TTL = 60 * 60 * 6   # forget idle sessions after 6h


def _gc():
    now = time.time()
    dead = [k for k, v in _store.items() if now - v["ts"] > _TTL]
    for k in dead:
        _store.pop(k, None)


def get(session_id):
    with _lock:
        _gc()
        return list(_store.get(session_id, {}).get("messages", []))


def append(session_id, user_msg, assistant_msg):
    """Store one clean user/assistant turn (tool traffic is not persisted)."""
    with _lock:
        entry = _store.setdefault(session_id, {"messages": [], "ts": time.time()})
        entry["messages"].append({"role": "user", "content": user_msg})
        entry["messages"].append({"role": "assistant", "content": assistant_msg})
        # keep last N turns (2 messages per turn)
        max_msgs = config.MAX_HISTORY_TURNS * 2
        entry["messages"] = entry["messages"][-max_msgs:]
        entry["ts"] = time.time()


def reset(session_id):
    with _lock:
        _store.pop(session_id, None)
