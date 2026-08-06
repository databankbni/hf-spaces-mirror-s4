"""Aggressive result cache for DokterAI.

Uses Redis when REDIS_URL is configured (shared + persistent across replicas),
otherwise falls back to a thread-safe in-process TTL cache. The in-process
cache is enough for a single-container HF Space; point REDIS_URL at an external
Redis (e.g. Upstash) later and it upgrades transparently — no code change.
"""
import hashlib
import json
import threading
import time

import config

_redis = None
_mem = {}
_lock = threading.Lock()


def _init_redis():
    global _redis
    if config.REDIS_URL:
        try:
            import redis  # lazy: only needed when configured
            client = redis.from_url(config.REDIS_URL, decode_responses=True,
                                    socket_timeout=2, socket_connect_timeout=2)
            client.ping()
            _redis = client
            print("[cache] backend = Redis")
            return
        except Exception as e:  # pragma: no cover
            print(f"[cache] Redis unavailable ({e}); using in-memory cache")
    else:
        print("[cache] backend = in-memory (set REDIS_URL to share/persist)")


_init_redis()


def _key(namespace, value):
    h = hashlib.sha256(value.encode("utf-8")).hexdigest()[:32]
    return f"dokterai:{namespace}:{h}"


def get(namespace, value):
    k = _key(namespace, value)
    if _redis is not None:
        try:
            raw = _redis.get(k)
            return json.loads(raw) if raw else None
        except Exception:
            pass
    with _lock:
        item = _mem.get(k)
        if not item:
            return None
        expires, data = item
        if expires < time.time():
            _mem.pop(k, None)
            return None
        return data


def set(namespace, value, data, ttl=None):
    ttl = ttl or config.CACHE_TTL
    k = _key(namespace, value)
    if _redis is not None:
        try:
            _redis.setex(k, ttl, json.dumps(data))
            return
        except Exception:
            pass
    with _lock:
        _mem[k] = (time.time() + ttl, data)
        if len(_mem) > 5000:  # opportunistic cleanup of expired entries
            now = time.time()
            for kk in [kk for kk, (e, _) in list(_mem.items()) if e < now]:
                _mem.pop(kk, None)
