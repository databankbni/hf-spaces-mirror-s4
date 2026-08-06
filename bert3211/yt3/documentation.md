# yt3 — YouTube Music Search & Streaming

**Version: 3.2.0** · Last updated: July 2026

---

## What this project is

A Hugging Face Space that lets you search for songs on YouTube and stream
them as audio without downloading anything to your own device. The first time
a song is played, the server downloads its audio from YouTube via the RAPIDAPI
ecosystem, converts it to MP3, and uploads it permanently to a TG Drive CDN
backend. Every play after that is served instantly from that CDN — no
re-downloading ever.

All access to the search and streaming endpoints is **authenticated via API
keys stored in CockroachDB**. Keys are managed through the admin panel.

---

## Architecture overview (v3.2.0)

```
Browser / API Client
        │
        ▼
FastAPI (app.py)  ←── CockroachDB (API key validation, 30s cache)
  │   │   │
  │   │   └── /api/search          ← DDGS YouTube search
  │   │   └── /api/search-by-itunes ← iTunes Music API metadata
  │   │   └── /api/dbstream        ← TG Drive CDN cache + RAPIDAPI download chain
  │   │
  │   └── /admin  (PIN + Pillow captcha gate)
  │   └── /player (PIN + Pillow captcha session gate — tester only)
  └── /      (public server status page, no auth)
```

---

## How the core flow works

### 1. Search (`/api/search`)

Runs the query against YouTube via DuckDuckGo's video search (`ddgs` library).
Results are filtered to:
- YouTube URLs only
- Duration 2–7 minutes
- Non-lyric / non-full-album / non-cover titles

Sorted by view count descending. Returns slim JSON with title, URL, uploader,
duration, views, thumbnail.

**This is an authenticated endpoint** — requires a valid API key.

### 2. iTunes Metadata Lookup (`/api/search-by-itunes`) — NEW in v3.2.0

Queries the iTunes Search API (`itunes.apple.com/search`) for clean, structured
track metadata before querying YouTube. Returns artist name, track title, album,
genre, release year, duration, album artwork URL, and iTunes preview URL.

Use this to get the exact `"Artist - Title"` string before calling `/api/search`
for better YouTube match quality.

**This is an authenticated endpoint** — requires a valid API key.

### 3. Play (`/api/dbstream`)

The core "play" action. **ALWAYS** checks the TG Drive CDN cache first by
video ID — this deduplication logic is the architectural backbone of the service
and must never be bypassed:

1. **Cache hit** → return CDN URL immediately (`status: "cached"`). No download.
2. **Cache miss** → download from YouTube via RAPIDAPI ecosystem (`yt-search-and-download-mp3`
   RapidAPI) → upload to TG Drive backend using the `TG_APIKEY` credential →
   return the new permanent CDN URL (`status: "uploaded"`).

Downloaded MP3 files are deleted from local disk immediately after upload.
Playback always streams from the CDN.

**This is an authenticated endpoint** — requires a valid API key.

---

## Endpoints

### `GET /api/search`

Search YouTube for videos matching a query.

**Auth**: `X-API-Key: tg-...` header **or** `?apikey=tg-...` query parameter.
**Concurrency**: Semaphore(1) — one search runs at a time (prevents IP bans).

| Param | Type | Required | Notes |
|---|---|---|---|
| `q` | string | yes | Search query |
| `max_results` | int | no | 1–20, default 10 |
| `mode` | string | no | `"By Title"` (default) or contains `"artist"` for artist filter |

**Response (200)**
```json
{
  "query": "Hindia Evaluasi",
  "mode": "By Title",
  "count": 3,
  "elapsed_time_seconds": 0.842,
  "results": [
    {
      "title":     "Hindia - Evaluasi (Official Music Video)",
      "url":       "https://www.youtube.com/watch?v=cWrSjCZ5AeE",
      "uploader":  "Hindia",
      "publisher": "YouTube",
      "duration":  "3:31",
      "views":     50686296,
      "published": "2020-04-06",
      "embed_url": "https://www.youtube.com/embed/cWrSjCZ5AeE",
      "thumbnail": "https://..."
    }
  ]
}
```

**Response (401)** — missing or invalid API key.

---

### `GET /api/search-by-itunes` — NEW in v3.2.0

Query the iTunes Music API for clean track metadata.

**Auth**: `X-API-Key` header or `?apikey=` query parameter.

| Param | Type | Required | Notes |
|---|---|---|---|
| `q` | string | yes | Artist, song title, or album name |
| `limit` | int | no | 1–50, default 20 |

**Response (200)**
```json
{
  "query": "Hindia",
  "count": 5,
  "elapsed_time_seconds": 0.312,
  "results": [
    {
      "artist":      "Hindia",
      "title":       "Evaluasi",
      "album":       "Selamat Ulang Tahun",
      "genre":       "Alternative",
      "year":        "2020",
      "duration":    "3:31",
      "artwork":     "https://is1-ssl.mzstatic.com/image/thumb/.../300x300bb.jpg",
      "preview_url": "https://audio-ssl.itunes.apple.com/...preview.m4a",
      "itunes_id":   1234567890
    }
  ]
}
```

**Response (401)** — invalid/missing API key.
**Response (502)** — iTunes API unreachable or returned error.

---

### `GET /api/dbstream`

Resolve a playable CDN URL for a YouTube video ID.

**Auth**: `X-API-Key` header or `?apikey=` query parameter.
**Concurrency**: Semaphore(2) — max 2 simultaneous download+upload pipelines.

| Param | Type | Required | Notes |
|---|---|---|---|
| `id` | string | yes | YouTube video ID (11 chars) |
| `title` | string | first-play only | Must supply on cache miss to trigger download; returns 404 if absent |
| `artist` | string | no | Artist / uploader name |
| `duration` | string | no | Duration string e.g. `"3:31"` |

**Response (200 — cached)**
```json
{
  "ok": true,
  "video_id": "cWrSjCZ5AeE",
  "cdn_url": "https://cdn.stream-api.2bd.net/stream/28?hash=6887cd",
  "title": "Hindia - Evaluasi",
  "artist": "Hindia",
  "duration": "3:31",
  "status": "cached",
  "elapsed_time_seconds": 0.041
}
```

**Response (200 — uploaded)**
```json
{
  "ok": true,
  "video_id": "cWrSjCZ5AeE",
  "cdn_url": "https://cdn.stream-api.2bd.net/stream/29?hash=abc",
  "title": "Hindia - Evaluasi",
  "artist": "Hindia",
  "duration": "3:31",
  "status": "uploaded",
  "elapsed_time_seconds": 48.372
}
```

**Response (404)** — not cached, title not provided.
**Response (502)** — upload succeeded but TG Drive returned no CDN URL.
**Response (500)** — download or upload pipeline failure.
**Response (401)** — invalid/missing API key.

---

### `GET /api/health`

Public liveness check. Also returns non-sensitive system telemetry used by the
server status page at `/`. No authentication required.

**Response (200)**
```json
{
  "status": "ok",
  "version": "3.2.0",
  "uptime_seconds": 3601.2,
  "active_keys": 3,
  "total_requests": 842,
  "system": {
    "available": true,
    "cpu_percent": 12.4,
    "mem_total_mb": 16000.0,
    "mem_used_mb": 13900.8,
    "mem_percent": 86.9,
    "disk_total_gb": 50.0,
    "disk_used_gb": 18.3,
    "disk_percent": 36.6
  },
  "endpoints": [
    { "endpoint": "GET /api/dbstream", "count": 420, "errors": 2, "avg_ms": 4812.0 }
  ]
}
```

---

### `GET /api/admin/stats`

Full endpoint metrics and live system stats for the admin panel.
**Auth**: `?token=<ADMIN_TOKEN>` (query parameter). Returns 401 if wrong.

**Response shape**
```json
{
  "ok": true,
  "uptime_seconds": 3601.2,
  "total_requests": 842,
  "total_errors": 4,
  "endpoints": [
    {
      "endpoint": "GET /api/search",
      "count": 100, "errors": 1, "avg_ms": 340.2,
      "last_hit": 1783587106.8, "requests_last_5min": 4
    }
  ],
  "system": {
    "available": true,
    "cpu_percent": 12.4, "cpu_count": 4,
    "mem_total_mb": 16000.0, "mem_used_mb": 13900.8, "mem_percent": 86.9,
    "disk_total_gb": 50.0, "disk_used_gb": 18.3, "disk_percent": 36.6,
    "process_rss_mb": 312.4, "process_cpu_percent": 2.1
  },
  "storage": { "stored_tracks": 312, "cache_entries": 58 },
  "config": {
    "tg_apikey_from_env": true,
    "tg_stream_key_from_env": false,
    "rapidapi_keys_available": 2,
    "admin_token_from_env": true,
    "active_api_keys": 3
  }
}
```

---

### `GET /api/admin/captcha`

Returns a fresh image captcha for admin/player login.
No authentication required (token is consumed on validation).

**Response**
```json
{
  "token": "abc123…",
  "image": "data:image/png;base64,iVBORw0KGgoAAAANS…"
}
```

If Pillow is unavailable, `"image"` is `null` and `"fallback_expr": "7 + 4 = ?"` is included.

---

### `POST /api/admin/login`

Validate admin PIN + captcha for admin panel access.

**Body**
```json
{ "pin": "yourpin", "captcha_token": "abc123…", "captcha_answer": "11" }
```

**Response (200)**: `{"ok": true}`
**Response (401)**: wrong PIN or captcha.

---

### `POST /api/player/login` — NEW in v3.2.0

Validate PIN + captcha for the secured `/player` tester access.
On success, sets a server-side `yt3_player` cookie (HTTPOnly, 1-hour TTL).

**Body**
```json
{ "pin": "yourpin", "captcha_token": "abc123…", "captcha_answer": "11" }
```

**Response (200)**: `{"ok": true}` + Set-Cookie header.
**Response (401)**: wrong PIN or captcha.

---

### `GET /api/admin/keys`

List all API keys in CockroachDB. Auth: `?token=<ADMIN_TOKEN>`.

**Response**
```json
{
  "ok": true,
  "keys": [
    {
      "key": "tg-abc…",
      "label": "my-app",
      "active": true,
      "calls": 820,
      "uploads": 14,
      "created_at": "2026-07-16T10:00:00+00:00"
    }
  ]
}
```

---

### `POST /api/admin/keys`

Create a new API key. **Body**: `{"token": "<ADMIN_TOKEN>", "label": "my-label"}`.

**Response (200)**
```json
{ "ok": true, "key": "tg-<40 hex chars>", "label": "my-label" }
```

---

### `DELETE /api/admin/keys/{key}`

Deactivate (soft-delete) an API key. Auth: `?token=<ADMIN_TOKEN>`.
Also immediately evicts the 30-second in-memory cache entry for that key.

**Response (200)**: `{"ok": true, "deactivated": "tg-abc…"}`

---

## Pages

### `GET /` — Server Status (v3.2.0, replaces Gradio UI)

A lightweight, public, no-auth server status dashboard. Displays:
- Server name, version, operational badge
- Live uptime, total request count, active API keys
- RAM usage (% prominently), CPU %, Disk %
- Top endpoint breakdown table

Auto-refreshes every 10 seconds via fetch to `/api/health`. Contains no
sensitive data. No Gradio dependency — pure HTML/JS inline in `app.py`.

> **Note**: The Gradio UI that previously served at `/` has been permanently
> removed in v3.2.0. The DDGS YouTube search and iTunes integration are now
> accessible exclusively through the REST API.

---

### `GET /player` — Secured Tester Player (v3.2.0, new session gate)

Standalone music search + play page for internal testing. **No longer public.**

**Access flow**:
1. First visit (no valid session): browser receives a login gate HTML page.
   User enters the `ADMIN_TOKEN` PIN and solves a Pillow-generated image captcha.
2. Gate calls `POST /api/player/login` with `{pin, captcha_token, captcha_answer}`.
3. On success: server creates a server-side session (1-hour TTL), sets
   `yt3_player` cookie (HTTPOnly), responds `{"ok": true}`.
4. Browser reloads; server detects valid cookie → serves the full player HTML.
5. Server injects `window.PLAYER_API_KEY` (the bootstrap/first active key) into
   the HTML so the player's fetch calls to `/api/search` and `/api/dbstream`
   are properly authenticated.

Session expiry: 1 hour. On expiry, the gate is shown again.

The player itself features:
- YouTube search via `/api/search`
- Spotify-style player bar with seek, play/pause, volume, mute
- Loading skeleton cards
- Error/retry handling with toast notifications
- Keyboard shortcut: Space = play/pause

---

### `GET /admin` — Admin Dashboard

Admin panel. Gated by PIN + Pillow image captcha (same `ADMIN_TOKEN` as `/player`).
Session stored in `sessionStorage` (tab-scoped, not persisted across closes).

**Dashboard sections**:
- **Stat cards**: Requests, Errors, Uptime, Active Keys, RapidAPI Keys,
  **RAM** (prominent `XX.X%` percentage with used/total MB sub-label), CPU %, Disk %
- **Endpoint Breakdown**: hit count, errors, avg latency, requests last 5 min
- **API Key Manager** *(new in v3.2.0)*: live list of all CockroachDB keys
  with label, status, call/upload counts, creation date, and per-key Revoke button;
  plus a "Generate Key" form that creates a new `tg-` prefixed key instantly
- **Configuration**: health checks for `TG_APIKEY`, `TG_STREAM_API_KEY`,
  RapidAPI env count, `ADMIN_TOKEN` from env, active keys count

Auto-refreshes stats every 10 seconds. Key list refreshes after generate/revoke.

---

## Configuration (environment / repository secrets)

Set in HF Space **Settings → Repository secrets**.

| Secret | Required | Purpose |
|---|---|---|
| `TG_APIKEY` | **yes — primary** | Authentication token for all TG Drive storage/upload requests. New in v3.2.0 — takes priority over `TG_STREAM_API_KEY`. |
| `TG_STREAM_API_KEY` | legacy fallback | Older name for the TG Drive auth key. Still accepted if `TG_APIKEY` is absent. |
| `ADMIN_TOKEN` | **yes** | PIN for `/admin` dashboard and `/player` tester access. Also seeds the auto-bootstrap API key on first startup. Falls back to hardcoded default if unset — **always set this**. |
| `COCKROACH_DSN` | optional override | Full PostgreSQL DSN for the CockroachDB cluster. Defaults to the configured cluster in `db.py`. Override only if rotating credentials. |
| `RAPIDAPI_KEY` | recommended | Primary RapidAPI key for `yt-search-and-download-mp3.p.rapidapi.com`. |
| `RAPIDAPI_KEY_1` … `RAPIDAPI_KEY_5` | optional | Additional RapidAPI keys for fallback rotation. |

### Key resolution order

```
TG_APIKEY  →  TG_STREAM_API_KEY  →  hardcoded fallback (logs a warning)
```

### Bootstrap API key

On first startup (empty `api_keys` table in CockroachDB), the server
auto-creates a deterministic API key derived from `ADMIN_TOKEN` via SHA-256:
```
key = "tg-" + sha256("bootstrap:" + ADMIN_TOKEN)[:40]
```
The key prefix is printed in the startup log as a WARNING. This ensures the
API is always usable after a cold start. Subsequent starts with keys already
in the DB skip this step.

---

## Log filtering (v3.2.0)

Logging is deliberately aggressive. The rule:

> INFO-level messages are only emitted when a request is actively processing
> inside `/api/search` or `/api/dbstream`. All other INFO logs (framework
> heartbeats, DB health-check pings, background thread messages) are silenced.

WARNING and ERROR level messages always pass through unconditionally.

This is implemented via a Python `logging.Filter` keyed on a `contextvars.ContextVar`
that is set by the FastAPI HTTP middleware at the start of each request and reset
after it completes. The uvicorn access and error loggers are set to WARNING.

---

## Concurrency model

| Layer | Mechanism | Limit | Purpose |
|---|---|---|---|
| Search | `asyncio.Semaphore(1)` | 1 concurrent | Prevent DuckDuckGo IP rate-limit bans |
| Download/Upload | `asyncio.Semaphore(2)` | 2 concurrent | Cap simultaneous RAPIDAPI+TG Drive pipelines |
| Blocking I/O | `run_in_executor(None, ...)` | thread pool | Never block the asyncio event loop |

---

## Download chain

The sole supported downloader is `_download_via_ytmp3api()`:
- API: `yt-search-and-download-mp3.p.rapidapi.com/mp3`
- Tries all available RAPIDAPI keys in order
- Returns path to a local temp MP3 file on success
- File is deleted immediately after TG Drive upload

All legacy scrapers (Invidious, Node.js/bun, pytubefix, yt-dlp) were removed
in v4.0 and are absent from this codebase.

---

## Hourly log flusher

A background daemon thread clears the in-memory `_endpoint_stats` defaultdict
every 3600 seconds (1 hour). This prevents RAM growth in long-running containers
from accumulated per-endpoint hit records.

---

## API key lifecycle

```
create_key(label)          → INSERT INTO api_keys → "tg-<40 hex>"
validate_api_key(key)      → 30s memory cache → SELECT from CockroachDB
increment_calls(key)       → fire-and-forget UPDATE (calls/uploads counters)
deactivate_key(key)        → UPDATE active=FALSE + evict memory cache
```

Cache TTL: 30 seconds. Revoked keys take effect in ≤ 30 seconds on all nodes
(cache eviction is immediate on the node that processes the revoke).

---

## CockroachDB schema

```sql
CREATE TABLE IF NOT EXISTS api_keys (
    key         TEXT PRIMARY KEY,
    label       TEXT        NOT NULL DEFAULT '',
    active      BOOLEAN     NOT NULL DEFAULT TRUE,
    calls       INT         NOT NULL DEFAULT 0,
    uploads     INT         NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

CA certificate for `sslmode=verify-full` is downloaded at container build time
by the Dockerfile:
```
curl -o /root/.postgresql/root.crt \
  'https://cockroachlabs.cloud/clusters/43a15a91-59e7-4622-aef2-5cd1917d9460/cert'
```

---

## Captcha system

All protected login routes (`/api/admin/login`, `/api/player/login`) require a
Pillow-generated distorted image captcha:

- Random math expression (+, -, ×) with result range 0–225
- 220×72 px dark background, random arc/line/dot noise
- Per-character rotation (−18°…+18°) and vertical jitter (−6…+6 px)
- Gaussian blur (radius 0.7) to defeat simple OCR
- Single-use token with 5-minute TTL stored in-process
- Fallback to plain-text expression if Pillow import fails

---

## Removed features (v3.2.0 vs earlier)

| Feature | Status | Notes |
|---|---|---|
| Gradio UI (`/`) | **Removed** | Replaced with static server status page |
| `/api/tgstream` | Removed in v4.0 | Renamed to `/api/dbstream` |
| Invidious downloader | Removed in v4.0 | RAPIDAPI-only chain |
| Node.js / bun downloader | Removed in v4.0 | — |
| pytubefix downloader | Removed in v4.0 | — |
| yt-dlp downloader | Removed in v4.0 | — |
| Public `/player` | **Secured** | Now requires PIN + captcha session |
| `/api/download`, `/api/audioplay`, `/api/stream/{id}`, `/api/tgtest` | Removed in v4.0 | Dead endpoints |
