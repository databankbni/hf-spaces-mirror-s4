"""
كل الوصول لبيانات Animewitcher عبر Firestore REST API العام
(بدون مصادقة، تماماً مثل الكود الأصلي بـ Kotlin).
"""
from urllib.parse import quote

import httpx
from cachetools import TTLCache

FIRESTORE_PROJECT_ID = "animewitcher-1c66d"
FIRESTORE_BASE = (
    f"https://firestore.googleapis.com/v1/projects/{FIRESTORE_PROJECT_ID}"
    f"/databases/(default)/documents"
)

# TTL caches لتقليل الحمل على السيرفر (الفكرة الأساسية لمنع الكراش تحت الضغط)
_anime_cache: TTLCache = TTLCache(maxsize=1000, ttl=1800)      # 30 دقيقة
_episodes_cache: TTLCache = TTLCache(maxsize=1000, ttl=1800)   # 30 دقيقة
_servers_cache: TTLCache = TTLCache(maxsize=2000, ttl=900)     # 15 دقيقة
_words_cache: TTLCache = TTLCache(maxsize=200, ttl=86400)      # يوم كامل (نادراً ما تتغير)


def _s(fields: dict, key: str):
    return fields.get(key, {}).get("stringValue")


def _i(fields: dict, key: str):
    v = fields.get(key, {}).get("integerValue")
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _b(fields: dict, key: str, default: bool = False) -> bool:
    return fields.get(key, {}).get("booleanValue", default)


def _quality_int(quality) -> int:
    if not quality:
        return 0
    digits = "".join(c for c in str(quality) if c.isdigit())
    return int(digits) if digits else 0


async def get_anime_detail(client: httpx.AsyncClient, anime_id: str) -> dict:
    if anime_id in _anime_cache:
        return _anime_cache[anime_id]

    url = f"{FIRESTORE_BASE}/anime_list/{quote(anime_id, safe='')}"
    result = {"name": anime_id, "poster_uri": None, "story": None, "tags": [], "year": None, "state": None}
    try:
        res = await client.get(url)
        if res.status_code == 200:
            fields = res.json().get("fields", {})
            details_fields = fields.get("details", {}).get("mapValue", {}).get("fields", {})
            tags_values = fields.get("tags", {}).get("arrayValue", {}).get("values", [])
            tags = [t.get("stringValue") for t in tags_values if t.get("stringValue")]
            result = {
                "name": _s(fields, "name") or anime_id,
                "poster_uri": _s(fields, "poster_uri"),
                "story": _s(fields, "story"),
                "tags": tags,
                "year": _i(details_fields, "year"),
                "state": _s(details_fields, "state"),
            }
    except Exception:
        pass

    _anime_cache[anime_id] = result
    return result


async def get_episodes(client: httpx.AsyncClient, anime_id: str) -> list:
    if anime_id in _episodes_cache:
        return _episodes_cache[anime_id]

    base_url = f"{FIRESTORE_BASE}/anime_list/{quote(anime_id, safe='')}/episodes"
    episodes = []
    next_page = None
    page_count = 0

    try:
        while True:
            url = f"{base_url}?pageSize=300"
            if next_page:
                url += f"&pageToken={next_page}"
            res = await client.get(url)
            if res.status_code != 200:
                break
            data = res.json()
            for doc in data.get("documents", []):
                doc_id = doc.get("name", "").rsplit("/", 1)[-1]
                fields = doc.get("fields", {})
                number = _i(fields, "number") or (len(episodes) + 1)
                episodes.append(
                    {
                        "id": doc_id,
                        "name": _s(fields, "name"),
                        "number": number,
                        "image": _s(fields, "image"),
                    }
                )
            next_page = data.get("nextPageToken")
            page_count += 1
            if not next_page or page_count > 20:
                break
    except Exception:
        pass

    episodes.sort(key=lambda e: e["number"])
    _episodes_cache[anime_id] = episodes
    return episodes


def _parse_servers_values(values: list) -> list:
    servers = []
    for v in values:
        fields = v.get("mapValue", {}).get("fields", {})
        name = _s(fields, "name")
        link = _s(fields, "link")
        if not name or not link:
            continue
        servers.append(
            {
                "name": name,
                "link": link,
                "quality": _s(fields, "quality"),
                "original_link": _s(fields, "original_link"),
            }
        )
    return servers


async def get_servers(client: httpx.AsyncClient, anime_id: str, episode_id: str) -> list:
    cache_key = f"{anime_id}:{episode_id}"
    if cache_key in _servers_cache:
        return _servers_cache[cache_key]

    enc_anime = quote(anime_id, safe="")
    enc_ep = quote(episode_id, safe="")

    # المحاولة الأولى: مستند servers2/all_servers (الأحدث بالموقع)
    try:
        doc_url = f"{FIRESTORE_BASE}/anime_list/{enc_anime}/episodes/{enc_ep}/servers2/all_servers"
        res = await client.get(doc_url)
        if res.status_code == 200:
            fields = res.json().get("fields", {})
            values = fields.get("servers", {}).get("arrayValue", {}).get("values", [])
            servers = _parse_servers_values(values)
            if servers:
                servers.sort(key=lambda s: _quality_int(s.get("quality")), reverse=True)
                _servers_cache[cache_key] = servers
                return servers
    except Exception:
        pass

    # المحاولة الثانية (احتياطية): مجموعة servers القديمة
    servers = []
    try:
        coll_url = f"{FIRESTORE_BASE}/anime_list/{enc_anime}/episodes/{enc_ep}/servers"
        res = await client.get(coll_url)
        if res.status_code == 200:
            for doc in res.json().get("documents", []):
                fields = doc.get("fields", {})
                name = _s(fields, "name")
                link = _s(fields, "link")
                if name and link and _b(fields, "visible", True):
                    servers.append(
                        {
                            "name": name,
                            "link": link,
                            "quality": _s(fields, "quality"),
                            "original_link": _s(fields, "original_link"),
                        }
                    )
            servers.sort(key=lambda s: _quality_int(s.get("quality")), reverse=True)
    except Exception:
        pass

    _servers_cache[cache_key] = servers
    return servers


async def get_server_words(client: httpx.AsyncClient, server_name: str) -> dict:
    if server_name in _words_cache:
        return _words_cache[server_name]

    url = f"{FIRESTORE_BASE}/Settings/servers/servers/{quote(server_name, safe='')}"
    words = {"word1": None, "word2": None, "word3": None, "word4": None}
    try:
        res = await client.get(url)
        if res.status_code == 200:
            fields = res.json().get("fields", {})
            words = {
                "word1": _s(fields, "word1"),
                "word2": _s(fields, "word2"),
                "word3": _s(fields, "word3"),
                "word4": _s(fields, "word4"),
            }
    except Exception:
        pass

    _words_cache[server_name] = words
    return words
