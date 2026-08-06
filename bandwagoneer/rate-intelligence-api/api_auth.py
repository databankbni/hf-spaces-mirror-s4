"""API key store and FastAPI auth helpers for rate-intelligence-api."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import Header, HTTPException

MASTER_KEY_ID = "__master__"
API_KEY_HEADER = "X-API-Key"
DEFAULT_STORE_PATH = Path("/data/api_keys/store.json")
HF_FALLBACK_STORE_PATH = Path("/tmp/api_keys/store.json")


def _resolve_store_path() -> Path:
    """Oracle mounts /data/api_keys; HF free tier uses /tmp for writable key store."""
    env_path = os.environ.get("API_KEY_STORE_PATH", "").strip()
    if env_path:
        return Path(env_path)
    for candidate in (DEFAULT_STORE_PATH, HF_FALLBACK_STORE_PATH):
        try:
            candidate.parent.mkdir(parents=True, exist_ok=True)
            probe = candidate.parent / ".write_probe"
            probe.write_text("ok")
            probe.unlink(missing_ok=True)
            return candidate
        except OSError:
            continue
    return HF_FALLBACK_STORE_PATH


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def _generate_child_key() -> str:
    return f"ri_{secrets.token_hex(24)}"


@dataclass(frozen=True)
class AuthContext:
    role: Literal["master", "child"]
    key_id: str
    label: str


class KeyStore:
    def __init__(self, store_path: Path | None = None) -> None:
        if store_path is not None:
            self.store_path = store_path
        else:
            self.store_path = _resolve_store_path()
        self.store_path.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> dict[str, Any]:
        if not self.store_path.is_file():
            return {"keys": {}}
        try:
            data = json.loads(self.store_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {"keys": {}}
        if not isinstance(data, dict):
            return {"keys": {}}
        keys = data.get("keys")
        if not isinstance(keys, dict):
            data["keys"] = {}
        return data

    def _save(self, data: dict[str, Any]) -> None:
        tmp = self.store_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tmp.replace(self.store_path)

    def master_key_configured(self) -> bool:
        return bool(os.environ.get("RATE_INTEL_MASTER_KEY", "").strip())

    def _is_master_key(self, raw_key: str) -> bool:
        master = os.environ.get("RATE_INTEL_MASTER_KEY", "")
        if not master:
            return False
        return secrets.compare_digest(raw_key, master)

    def authenticate(self, raw_key: str | None) -> AuthContext:
        if not raw_key:
            raise HTTPException(status_code=401, detail="Missing API key")
        if self._is_master_key(raw_key):
            return AuthContext(role="master", key_id=MASTER_KEY_ID, label="master")

        key_hash = _hash_key(raw_key)
        data = self._load()
        for key_id, record in data.get("keys", {}).items():
            if not isinstance(record, dict):
                continue
            if record.get("revoked_at"):
                continue
            stored = str(record.get("key_hash") or "")
            if stored and secrets.compare_digest(stored, key_hash):
                return AuthContext(
                    role="child",
                    key_id=str(key_id),
                    label=str(record.get("label") or key_id),
                )
        raise HTTPException(status_code=401, detail="Invalid API key")

    def create_child_key(self, label: str) -> dict[str, Any]:
        label_s = (label or "").strip() or "unnamed"
        raw_key = _generate_child_key()
        key_id = uuid.uuid4().hex[:12]
        data = self._load()
        data.setdefault("keys", {})[key_id] = {
            "label": label_s,
            "key_hash": _hash_key(raw_key),
            "created_at": _utc_now_iso(),
            "revoked_at": None,
            "quote_count": 0,
        }
        self._save(data)
        return {"key_id": key_id, "api_key": raw_key, "label": label_s}

    def list_keys(self, *, include_revoked: bool = False) -> list[dict[str, Any]]:
        data = self._load()
        rows: list[dict[str, Any]] = []
        for key_id, record in sorted(data.get("keys", {}).items()):
            if not isinstance(record, dict):
                continue
            revoked_at = record.get("revoked_at")
            if revoked_at and not include_revoked:
                continue
            rows.append(
                {
                    "key_id": key_id,
                    "label": record.get("label"),
                    "created_at": record.get("created_at"),
                    "revoked_at": revoked_at,
                    "quote_count": int(record.get("quote_count") or 0),
                    "active": revoked_at is None,
                }
            )
        return rows

    def revoke_key(self, key_id: str) -> dict[str, Any]:
        data = self._load()
        keys = data.get("keys", {})
        if key_id not in keys or not isinstance(keys[key_id], dict):
            raise HTTPException(status_code=404, detail="API key not found")
        if keys[key_id].get("revoked_at"):
            return {
                "key_id": key_id,
                "revoked_at": keys[key_id].get("revoked_at"),
                "already_revoked": True,
            }
        keys[key_id]["revoked_at"] = _utc_now_iso()
        self._save(data)
        return {"key_id": key_id, "revoked_at": keys[key_id]["revoked_at"], "already_revoked": False}

    def increment_quote_count(self, auth: AuthContext) -> None:
        data = self._load()
        keys = data.setdefault("keys", {})
        if auth.role == "master":
            master_rec = keys.setdefault(
                MASTER_KEY_ID,
                {
                    "label": "master",
                    "key_hash": None,
                    "created_at": _utc_now_iso(),
                    "revoked_at": None,
                    "quote_count": 0,
                },
            )
            master_rec["quote_count"] = int(master_rec.get("quote_count") or 0) + 1
            self._save(data)
            return

        record = keys.get(auth.key_id)
        if not isinstance(record, dict):
            return
        record["quote_count"] = int(record.get("quote_count") or 0) + 1
        self._save(data)

    def usage_summary(self) -> dict[str, Any]:
        return {"keys": self.list_keys(include_revoked=True)}


_key_store: Optional[KeyStore] = None


def get_key_store() -> KeyStore:
    global _key_store
    if _key_store is None:
        _key_store = KeyStore()
    return _key_store


def require_quote_auth(
    x_api_key: str | None = Header(default=None, alias=API_KEY_HEADER),
) -> AuthContext:
    store = get_key_store()
    if not store.master_key_configured():
        raise HTTPException(status_code=503, detail="API authentication not configured")
    return store.authenticate(x_api_key)


def require_master_auth(
    x_api_key: str | None = Header(default=None, alias=API_KEY_HEADER),
) -> AuthContext:
    auth = require_quote_auth(x_api_key)
    if auth.role != "master":
        raise HTTPException(status_code=403, detail="Master API key required")
    return auth
