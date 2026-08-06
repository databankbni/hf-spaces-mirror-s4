"""
التعامل مع Algolia الخاص بموقع Animewitcher.
نفس منطق getMainPage/search بالكود الأصلي (Kotlin) لكن بايثون + httpx.
"""
import json
from urllib.parse import quote

import httpx
from cachetools import TTLCache

from .firestore_client import FIRESTORE_BASE

DEFAULT_APP_ID = "5UIU27G8CZ"
DEFAULT_API_KEY = "ef06c5ee4a0d213c011694f18861805c"

# مفاتيح Algolia الحالية (تُحدَّث تلقائياً من Firestore عند الحاجة)
_keys = {"app_id": DEFAULT_APP_ID, "api_key": DEFAULT_API_KEY}
_keys_ttl = TTLCache(maxsize=1, ttl=3600)  # نعيد التحقق كل ساعة كحد أقصى


async def _refresh_keys(client: httpx.AsyncClient) -> None:
    if "checked" in _keys_ttl:
        return
    _keys_ttl["checked"] = True  # نمنع محاولات متكررة حتى لو فشلت
    try:
        res = await client.get(f"{FIRESTORE_BASE}/Settings")
        if res.status_code != 200:
            return
        data = res.json()
        for doc in data.get("documents", []):
            fields = doc.get("fields", {})
            search_settings = (
                fields.get("search_settings", {}).get("mapValue", {}).get("fields")
            )
            if not search_settings:
                continue
            app_id = search_settings.get("app_id_v3", {}).get("stringValue")
            api_key = search_settings.get("api_key", {}).get("stringValue")
            if app_id and api_key:
                _keys["app_id"] = app_id
                _keys["api_key"] = api_key
                return
    except Exception:
        # نكمل بالمفاتيح الافتراضية لو فشل التحديث
        pass


def _headers() -> dict:
    return {
        "X-Algolia-Application-Id": _keys["app_id"],
        "X-Algolia-API-Key": _keys["api_key"],
        "User-Agent": "Algolia for Android (3.27.0); Android (13)",
        "Content-Type": "application/json; charset=UTF-8",
    }


def _url(index: str) -> str:
    return f"https://{_keys['app_id']}-dsn.algolia.net/1/indexes/{index}/query"


async def _query(client: httpx.AsyncClient, index: str, params: str) -> list:
    await _refresh_keys(client)
    try:
        res = await client.post(_url(index), json={"params": params}, headers=_headers())
        if res.status_code != 200:
            return []
        return res.json().get("hits", [])
    except Exception:
        return []


async def get_recent(client: httpx.AsyncClient, skip: int = 0, page_size: int = 30) -> list:
    page = max(skip, 0) // page_size
    attrs = quote(json.dumps(["objectID", "name", "poster_uri", "path", "type", "anime_id"]))
    params = f"attributesToRetrieve={attrs}&hitsPerPage={page_size}&page={page}&query="
    return await _query(client, "recent", params)


async def search_series(client: httpx.AsyncClient, query: str) -> list:
    attrs = quote(
        json.dumps(
            [
                "objectID",
                "name",
                "poster_uri",
                "type",
                "details",
                "tags",
                "story",
                "english_title",
                "_highlightResult",
            ]
        )
    )
    q = quote(query)
    params = f"attributesToRetrieve={attrs}&hitsPerPage=50&page=0&query={q}"
    return await _query(client, "series", params)
