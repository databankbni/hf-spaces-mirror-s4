"""
إضافة Stremio لموقع Animewitcher.

المسارات:
  GET /manifest.json
  GET /catalog/{type}/{id}.json
  GET /catalog/{type}/{id}/{extra}.json     (بحث/تصفح بالصفحات)
  GET /meta/{type}/{id}.json
  GET /stream/{type}/{id}.json
"""
from contextlib import asynccontextmanager
from typing import Optional
from urllib.parse import parse_qsl, unquote

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .algolia import get_recent, search_series
from .firestore_client import get_anime_detail, get_episodes, get_servers
from .resolvers import resolve_server

http_client: Optional[httpx.AsyncClient] = None

BROWSER_UA = (
    "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global http_client
    http_client = httpx.AsyncClient(timeout=20.0, headers={"User-Agent": BROWSER_UA})
    yield
    await http_client.aclose()


app = FastAPI(lifespan=lifespan)

# ستريميو يتطلب CORS مفتوح على كل ردود الأضافة
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

MANIFEST = {
    "id": "com.mo7ammed64.animewitcher",
    "version": "1.0.0",
    "name": "أنمي ويتشر",
    "description": "مشاهدة الأنمي المترجم من موقع Animewitcher مباشرة داخل Stremio",
    "resources": ["catalog", "meta", "stream"],
    "types": ["series", "movie"],
    "idPrefixes": ["aw::"],
    "catalogs": [
        {
            "type": "series",
            "id": "aw_series",
            "name": "أنمي ويتشر - مسلسلات",
            "extra": [{"name": "search"}, {"name": "skip"}],
        },
        {
            "type": "movie",
            "id": "aw_movies",
            "name": "أنمي ويتشر - أفلام",
            "extra": [{"name": "search"}, {"name": "skip"}],
        },
    ],
}


def make_id(kind: str, anime_id: str, episode_id: Optional[str] = None) -> str:
    if episode_id:
        return f"aw::{kind}::{anime_id}::{episode_id}"
    return f"aw::{kind}::{anime_id}"


def parse_id(id_str: str):
    parts = id_str.split("::")
    if len(parts) == 3:
        _, kind, anime_id = parts
        return kind, anime_id, None
    if len(parts) == 4:
        _, kind, anime_id, episode_id = parts
        return kind, anime_id, episode_id
    return None, None, None


def hit_to_preview(hit: dict, kind: str) -> dict:
    anime_id = hit.get("anime_id") or hit.get("objectID")
    return {
        "id": make_id(kind, anime_id),
        "type": kind,
        "name": hit.get("name", ""),
        "poster": hit.get("poster_uri"),
    }


@app.get("/manifest.json")
async def manifest():
    return MANIFEST


@app.get("/catalog/{type}/{id}.json")
@app.get("/catalog/{type}/{id}/{extra}.json")
async def catalog(type: str, id: str, extra: str = ""):
    params = dict(parse_qsl(unquote(extra)))
    search = params.get("search")
    skip = int(params.get("skip", 0) or 0)

    if search:
        hits = await search_series(http_client, search)
    else:
        hits = await get_recent(http_client, skip)

    metas = []
    for hit in hits:
        hit_type = "movie" if hit.get("type") == "movie" else "series"
        if hit_type != type:
            continue
        metas.append(hit_to_preview(hit, hit_type))

    return {"metas": metas}


@app.get("/meta/{type}/{id}.json")
async def meta(type: str, id: str):
    kind, anime_id, _ = parse_id(id)
    if not anime_id:
        return {"meta": {}}

    detail = await get_anime_detail(http_client, anime_id)
    episodes = await get_episodes(http_client, anime_id)

    meta_obj = {
        "id": id,
        "type": type,
        "name": detail.get("name", anime_id),
        "poster": detail.get("poster_uri"),
        "background": detail.get("poster_uri"),
        "description": detail.get("story"),
        "genres": detail.get("tags", []),
    }
    if detail.get("year"):
        meta_obj["releaseInfo"] = str(detail["year"])

    if type == "series":
        meta_obj["videos"] = [
            {
                "id": make_id(kind, anime_id, ep["id"]),
                "title": ep.get("name") or f"الحلقة {ep['number']}",
                "season": 1,
                "episode": ep["number"],
                "thumbnail": ep.get("image") or detail.get("poster_uri"),
            }
            for ep in episodes
        ]

    return {"meta": meta_obj}


@app.get("/stream/{type}/{id}.json")
async def stream(type: str, id: str):
    kind, anime_id, episode_id = parse_id(id)
    if not anime_id:
        return {"streams": []}

    if not episode_id:
        # فيلم: نأخذ العنصر الوحيد بقائمة "الحلقات" كملف المشاهدة
        episodes = await get_episodes(http_client, anime_id)
        if not episodes:
            return {"streams": []}
        episode_id = episodes[0]["id"]

    servers = await get_servers(http_client, anime_id, episode_id)

    streams = []
    for server in servers:
        try:
            url = await resolve_server(http_client, server)
        except Exception:
            url = None
        if not url or url.strip().startswith("<"):
            continue
        quality = server.get("quality") or ""
        streams.append(
            {
                "url": url,
                "name": "أنمي ويتشر",
                "title": f"{server.get('name', 'Server')} {quality}".strip(),
            }
        )

    return {"streams": streams}
