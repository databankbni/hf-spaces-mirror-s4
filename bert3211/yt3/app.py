import sys
import os
import re
import logging
import traceback
import json
import urllib.request
import urllib.parse
import gradio as gr
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(__file__))
from ddgs import DDGS

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("video_search")

EXCLUDE_TITLE_KEYWORDS = [
    "lirik lagu", "full album", "spotify", "live at",
    "cover", "lirik terjemahan", "live recorded", "live from",
    "di balik layar", "behind the scene",
]
MIN_DURATION_SECONDS   = 2 * 60   # 2 minutes
MAX_DURATION_SECONDS   = 7 * 60   # 7 minutes


# ── helpers ───────────────────────────────────────────────────────────────────

def parse_viewcount(v):
    try:
        raw = (v.get("statistics") or {}).get("viewCount") or v.get("viewCount") or 0
        return int(str(raw).replace(",", "").replace(".", "").strip() or 0)
    except Exception:
        return 0


def is_youtube(url: str) -> bool:
    return "youtube.com" in url or "youtu.be" in url


OFFICIAL_LYRIC_PHRASES = {"official lyric video", "official lirik video"}

def is_excluded_title(title: str) -> bool:
    t = title.lower()
    is_official_lyric = any(p in t for p in OFFICIAL_LYRIC_PHRASES)

    # "video lyric" → block unless official
    if "video lyric" in t and not is_official_lyric:
        return True
    # "lirik" → block unless part of "official lirik video"
    if "lirik" in t and not is_official_lyric:
        return True
    # "lyrics" → block unless part of "official lyric video"
    if "lyrics" in t and not is_official_lyric:
        return True

    return any(kw in t for kw in EXCLUDE_TITLE_KEYWORDS)


def parse_duration_seconds(v) -> int:
    """Parse duration from DDGS result. Handles 'MM:SS', 'H:MM:SS', or raw int seconds."""
    dur = v.get("duration", "") or ""
    try:
        if isinstance(dur, (int, float)):
            return int(dur)
        dur = str(dur).strip()
        if not dur:
            return 0
        parts = dur.split(":")
        if len(parts) == 2:       # MM:SS
            return int(parts[0]) * 60 + int(parts[1])
        if len(parts) == 3:       # H:MM:SS
            return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])
        return int(dur)           # raw seconds string
    except Exception:
        return 0


def format_ms(ms) -> str:
    try:
        s = int(ms) // 1000
        return f"{s // 60}:{s % 60:02d}"
    except Exception:
        return ""


# ── iTunes search ─────────────────────────────────────────────────────────────

def search_itunes(itunes_query: str):
    logger.info("search_itunes | query=%r", itunes_query)

    if not itunes_query or not itunes_query.strip():
        return gr.update(choices=[], value=None), {}, "Please enter an artist or song name."

    try:
        params = urllib.parse.urlencode({
            "term":   itunes_query.strip(),
            "media":  "music",
            "entity": "song",
            "limit":  20,
        })
        req = urllib.request.Request(
            f"https://itunes.apple.com/search?{params}",
            headers={"User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read().decode())

        tracks = data.get("results", [])
        if not tracks:
            return gr.update(choices=[], value=None), {}, f"No iTunes results for **{itunes_query}**."

        choices    = []
        track_meta = {}

        for t in tracks:
            artist   = t.get("artistName", "Unknown Artist")
            title    = t.get("trackName",  "Unknown Title")
            album    = t.get("collectionName", "")
            genre    = t.get("primaryGenreName", "")
            year     = (t.get("releaseDate", "") or "")[:4]
            ms       = t.get("trackTimeMillis", 0)
            duration = format_ms(ms) if ms else ""
            img      = (t.get("artworkUrl100") or "").replace("100x100", "300x300")

            # label used for display AND as the search query
            label = f"{artist} - {title}"

            # deduplicate
            base, idx = label, 1
            while label in track_meta:
                label = f"{base} ({idx})"
                idx += 1

            choices.append(label)
            track_meta[label] = {
                "artist": artist, "title": title, "album": album,
                "genre": genre, "year": year, "duration": duration, "img": img,
            }

        logger.info("iTunes: %d tracks", len(choices))
        return (
            gr.update(choices=choices, value=None),
            track_meta,
            f"✅ Found **{len(choices)}** tracks — click one to search YouTube.",
        )

    except Exception as e:
        logger.error("search_itunes FAILED | %s", e)
        logger.error(traceback.format_exc())
        return gr.update(choices=[], value=None), {}, f"❌ iTunes error: {str(e)}"


# ── iTunes card detail HTML ───────────────────────────────────────────────────

def build_itunes_card(meta: dict) -> str:
    if not meta:
        return ""
    img      = meta.get("img", "")
    artist   = meta.get("artist", "")
    title    = meta.get("title", "")
    album    = meta.get("album", "")
    genre    = meta.get("genre", "")
    year     = meta.get("year", "")
    duration = meta.get("duration", "")

    pills = "".join(
        f'<span style="font-size:11px;background:#0f3460;color:#a0c4ff;'
        f'padding:3px 10px;border-radius:20px;margin:2px">{icon} {val}</span>'
        for icon, val in [("💿", album), ("📅", year), ("🎸", genre), ("⏱", duration)]
        if val
    )
    return f"""
    <div style="display:flex;align-items:center;gap:16px;
      background:linear-gradient(135deg,#1a1a2e,#16213e);
      border:2px solid #e94560;border-radius:14px;
      padding:14px 18px;color:#eee;margin:8px 0">
      <img src="{img}"
           onerror="this.src='https://placehold.co/80x80/1a1a2e/aaa?text=♪'"
           style="width:80px;height:80px;border-radius:10px;object-fit:cover;
                  flex-shrink:0;box-shadow:0 4px 14px rgba(233,69,96,.4)"/>
      <div style="flex:1;min-width:0">
        <div style="font-size:17px;font-weight:800;color:#fff;
          white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{title}</div>
        <div style="font-size:13px;color:#a0aec0;margin-top:2px">{artist}</div>
        <div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:8px">{pills}</div>
      </div>
    </div>"""


# ── Video search helpers (DDG direct → Bing fallback) ────────────────────────
# DDGS .videos() is blocked on HF Spaces IPs so we bypass the library
# entirely.  Results are returned in the same field format that DDGS used,
# so the rest of search_videos() works completely unchanged.

def _ddg_videos_direct(q: str, n: int) -> list[dict]:
    """Direct DDG video search — bypasses the DDGS library entirely.

    Replicates the exact browser flow:
      1. GET https://duckduckgo.com?q=<query>  →  extract vqd token
      2. GET https://duckduckgo.com/v.js?q=...&vqd=...&o=json
         →  JSON with results[] matching the old DDGS .videos() field schema
    """
    try:
        import primp
        client = primp.Client(impersonate="chrome_127", impersonate_os="win", timeout=15)

        r1 = client.get("https://duckduckgo.com", params={"q": q})
        if r1.status_code != 200:
            logger.warning("DDG VQD page: HTTP %d for %r", r1.status_code, q)
            return []

        vqd_m = re.search(r'vqd="([^"]+)"', r1.text) \
             or re.search(r"vqd='([^']+)'",  r1.text) \
             or re.search(r'vqd=([\d-]+)',    r1.text)
        if not vqd_m:
            logger.warning("DDG VQD not found for %r", q)
            return []
        vqd = vqd_m.group(1)

        r2 = client.get(
            "https://duckduckgo.com/v.js",
            params={"l": "us-en", "o": "json", "q": q,
                    "vqd": vqd, "f": "", "p": "-1"},
            headers={"Referer": "https://duckduckgo.com/"},
        )
        if r2.status_code != 200:
            logger.warning("DDG v.js: HTTP %d for %r", r2.status_code, q)
            return []

        results = r2.json().get("results", [])
        logger.info("DDG direct: %d results for %r", len(results), q)
        return results[:n] if n else results

    except Exception as exc:
        logger.warning("DDG direct error (%r): %s", q, exc)
        return []


def _parse_views_str(s: str) -> int:
    """Convert Bing view-count strings like '30.6K', '1.1M' to int."""
    s = (s or "").strip().upper().replace(",", "")
    try:
        if s.endswith("K"): return int(float(s[:-1]) * 1_000)
        if s.endswith("M"): return int(float(s[:-1]) * 1_000_000)
        if s.endswith("B"): return int(float(s[:-1]) * 1_000_000_000)
        return int(float(s))
    except (ValueError, AttributeError):
        return 0


def _bing_search_youtube(q: str, n: int) -> list[dict]:
    """Bing video-search fallback — returns dicts in the same schema as DDGS.

    Each Bing video card has:
      mmeta="{...}"   → murl (YouTube URL), turl (thumbnail)
      aria-label="TITLE from YouTube · Duration: N min N sec · VIEWS views
                  · uploaded on DATE · uploaded by UPLOADER · Click to play."
    """
    try:
        import primp
        client = primp.Client(impersonate="chrome_127", impersonate_os="win", timeout=15)
        r = client.get("https://www.bing.com/videos/search", params={"q": q, "form": "QBLH"})
        if r.status_code != 200:
            logger.warning("Bing: HTTP %d for %r", r.status_code, q)
            return []
        html = r.text
    except Exception as exc:
        logger.warning("Bing request error: %s", exc)
        return []

    mmeta_re = re.compile(r'mmeta="(\{[^"]+\})"')
    cards: list[tuple[int, str, str, str]] = []
    for m in mmeta_re.finditer(html):
        try:
            blob = json.loads(m.group(1).replace("&quot;", '"').replace("&amp;", "&"))
            murl = blob.get("murl", "")
            if not is_youtube(murl):
                continue
            vm = re.search(r"v=([\w-]{11})", murl)
            if not vm:
                continue
            vid  = vm.group(1)
            turl = blob.get("turl", "") or f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
            cards.append((m.end(), vid, murl, turl))
        except Exception:
            continue

    aria_re   = re.compile(r'aria-label="([^"]{20,800}from YouTube[^"]{5,600})"')
    aria_list = [(m.start(), m.group(1)) for m in aria_re.finditer(html)]

    seen:    set[str]   = set()
    results: list[dict] = []

    for (card_end, vid, murl, turl) in cards:
        if len(results) >= n:
            break
        if vid in seen:
            continue

        label = ""
        for (apos, alabel) in aria_list:
            if card_end < apos < card_end + 2000:
                label = alabel
                break
        if not label:
            continue

        seen.add(vid)

        tm    = re.match(r"^(.+?) from YouTube", label)
        title = tm.group(1) if tm else ""

        dm       = re.search(r"Duration:\s+([\d\w\s]+?)(?:\s+·|\s*$)", label)
        duration = ""
        if dm:
            dr = dm.group(1)
            hm = re.search(r"(\d+)\s+hours?",  dr)
            mm = re.search(r"(\d+)\s+minutes?", dr)
            sm = re.search(r"(\d+)\s+seconds?", dr)
            h  = int(hm.group(1)) if hm else 0
            mi = int(mm.group(1)) if mm else 0
            s  = int(sm.group(1)) if sm else 0
            duration = f"{h}:{mi:02d}:{s:02d}" if h else f"{mi}:{s:02d}"

        views = 0
        vm2   = re.search(r"·\s+([\d.,KkMmBb]+)\s+views", label)
        if vm2:
            views = _parse_views_str(vm2.group(1))

        published = ""
        pm = re.search(r"uploaded on\s+(.+?)(?:\s+·|\s*$)", label)
        if pm:
            pub_raw = pm.group(1).strip()
            try:
                from datetime import datetime as _dt
                published = _dt.strptime(pub_raw, "%b %d, %Y").strftime("%Y-%m-%d")
            except ValueError:
                published = pub_raw

        um       = re.search(r"uploaded by\s+(.+?)(?:\s+·\s*Click|\s*Click|\s*$)", label)
        uploader = um.group(1).strip() if um else ""

        # Return in DDGS-compatible field schema so search_videos works unchanged
        results.append({
            "content":    murl,
            "title":      title,
            "uploader":   uploader,
            "duration":   duration,
            "images":     {"large": turl},
            "embed_url":  f"https://www.youtube.com/embed/{vid}",
            "publisher":  "Bing",
            "statistics": {"viewCount": views},
            "published":  published,
        })

    logger.info("Bing: %d results for %r", len(results), q)
    return results


# ── DDGS video search ─────────────────────────────────────────────────────────

def search_videos(query, max_results, filter_mode="🔍 By Title"):
    logger.info("search_videos | query=%r max_results=%s mode=%s", query, max_results, filter_mode)

    if not query or not query.strip():
        return "Please enter a search query.", ""

    q = query.strip()
    q_lower = q.lower()
    by_artist = "Artist" in (filter_mode or "")

    try:
        fetch_count = max(int(max_results) * 5, 80)
        logger.debug("Fetching up to %d raw results from DDGS", fetch_count)

        # DDG direct (VQD → v.js) — same field schema as old DDGS .videos()
        raw = _ddg_videos_direct(q, fetch_count)
        if not raw:
            logger.warning("DDG direct returned 0 — falling back to Bing for %r", q)
            raw = _bing_search_youtube(q, fetch_count)

        logger.info("Raw results: %d | query=%r", len(raw), q)

        yt_only = [v for v in raw if is_youtube(v.get("content", v.get("url", "")))]

        # ── By Artist mode: keep only videos whose uploader matches query ──────
        if by_artist:
            yt_only = [
                v for v in yt_only
                if q_lower in (v.get("uploader") or "").lower()
            ]

        filtered = []
        for v in yt_only:
            if is_excluded_title(v.get("title", "")):
                continue
            secs = parse_duration_seconds(v)
            if secs == 0 or not (MIN_DURATION_SECONDS <= secs <= MAX_DURATION_SECONDS):
                continue
            filtered.append(v)

        # ── sort ─────────────────────────────────────────────────────────────
        # By Title mode:
        #   Priority A: title contains query  → official music video > lyric > rest, by views
        #   Priority B: no title match        → official music video > lyric > rest, by views
        # By Artist mode: already pre-filtered by uploader, just tier + views
        def sort_tier(v):
            t     = v.get("title", "").lower()
            views = parse_viewcount(v)

            if "official music video" in t or "official musik video" in t:
                tier = 1
            elif "official lyric video" in t or "official lirik video" in t:
                tier = 2
            else:
                tier = 3

            # title-match gets priority slot 0; non-match gets slot 1
            title_match = 0 if q_lower in t else 1

            return (title_match, tier, -views)

        filtered.sort(key=sort_tier)
        results = filtered[:int(max_results)]

        logger.info(
            "Final results: %d (raw=%d yt=%d after_filter=%d)",
            len(results), len(raw), len(yt_only), len(filtered),
        )

        if not results:
            msg = (
                f"No results for **{query}** "
                f"(fetched {len(raw)}, {len(yt_only)} on YouTube, "
                f"{len(filtered)} after filters).\n\n"
                f"Filters active: duration **2–7 minutes**, "
                f"no *Lirik Lagu / Full Album / Spotify / Live At / Video Lyric* in title."
            )
            return msg, "[]"

        raw_json = json.dumps(results, indent=2, ensure_ascii=False)

        # ── group by uploader ─────────────────────────────────────────────────
        groups   = {}   # uploader → [videos]
        no_name  = "(Unknown Uploader)"

        for v in results:
            key = (v.get("uploader") or "").strip() or no_name
            groups.setdefault(key, []).append(v)

        # order groups by the highest view count in each group (desc)
        sorted_groups = sorted(
            groups.items(),
            key=lambda kv: max(parse_viewcount(v) for v in kv[1]),
            reverse=True,
        )

        lines   = []
        counter = 1

        for uploader_name, videos in sorted_groups:
            # ── first card (highest views in this group) ──────────────────────
            for idx, v in enumerate(videos):
                title       = v.get("title", "No title")
                url         = v.get("content", v.get("url", ""))
                duration    = v.get("duration", "")
                published   = (v.get("published", "") or "")[:10]
                provider    = v.get("provider", "")
                description = (v.get("description", "") or "")[:150]
                views       = parse_viewcount(v)
                embed_url   = v.get("embed_url", "")
                images      = v.get("images") or {}
                thumb       = images.get("large") or images.get("medium") or images.get("small") or ""

                lines.append(f"### #{counter} — {title}")
                lines.append(f"👁 **Views:** {views:,}")
                lines.append(f"👤 **Uploader:** {uploader_name}")
                if duration:    lines.append(f"⏱ **Duration:** {duration}")
                if published:   lines.append(f"📅 **Published:** {published}")
                if provider:    lines.append(f"🔍 **Provider:** {provider}")
                if url:         lines.append(f"🔗 **Link:** [{url}]({url})")
                if embed_url:   lines.append(f"▶ **Embed:** [{embed_url}]({embed_url})")
                if thumb:       lines.append(f"🖼 **Thumbnail:** [{thumb}]({thumb})")
                if description: lines.append(f"> {description}...")
                lines.append("")
                counter += 1

            # ── group footer: show label only when uploader has >1 video ─────
            if len(videos) > 1:
                lines.append(
                    f"> 📂 **{uploader_name}** — {len(videos)} videos above"
                )
                lines.append("")

            lines.append("---")
            lines.append("")

        return "\n".join(lines), raw_json

    except Exception as e:
        logger.error("search_videos FAILED | query=%r | error=%s", query, e)
        logger.error(traceback.format_exc())
        return f"❌ Error: {str(e)}", ""


# ── iTunes click → copy to search box + run DDGS ─────────────────────────────

def on_track_select(selection: str, track_meta: dict, max_results: int):
    logger.info("on_track_select | selection=%r", selection)

    if not selection:
        return "", gr.update(), "", ""

    meta        = track_meta.get(selection, {})
    detail_card = build_itunes_card(meta)

    # selection is already "Artist - Title" — paste it directly and search
    summary, raw_json = search_videos(selection, max_results)

    # return: itunes card, search box value, ddgs summary, ddgs raw json
    return detail_card, gr.update(value=selection), summary, raw_json


# ── UI ────────────────────────────────────────────────────────────────────────

CSS = "footer { display:none !important; }"

with gr.Blocks(title="Video Search — ddgs", theme=gr.themes.Soft(), css=CSS) as demo:

    gr.Markdown("# 🎬 Video Search via DuckDuckGo")

    # ── iTunes panel ──────────────────────────────────────────────────────────
    with gr.Accordion("🎵 Search by iTunes (optional)", open=False):
        gr.Markdown(
            "Search a song on **iTunes** → click a result → "
            "it auto-fills the search box and runs the YouTube search."
        )
        with gr.Row():
            itunes_query = gr.Textbox(
                label="iTunes Search",
                placeholder="e.g. Hindia, Mahalini, Taylor Swift...",
                scale=5,
            )
            itunes_btn = gr.Button("Search iTunes 🎵", variant="secondary", scale=1)

        itunes_status = gr.Markdown("")
        track_meta_state = gr.State({})

        track_radio = gr.Radio(
            label="Click a track to search YouTube ↓",
            choices=[], value=None,
        )
        itunes_card = gr.HTML(value="")

    gr.Markdown("---")

    # ── Main DDGS search ──────────────────────────────────────────────────────
    gr.Markdown(
        "Only **YouTube** videos, sorted by **view count**. "
        "Titles with *full album / full movie* are filtered out."
    )

    with gr.Row():
        query_box = gr.Textbox(
            label="Search Query",
            placeholder="e.g. Hindia - Evaluasi, Taylor Swift, sial mahalini",
            scale=5,
        )
        max_results = gr.Slider(
            label="Max Results",
            minimum=1, maximum=20, value=10, step=1, scale=1,
        )

    with gr.Row():
        filter_mode = gr.Radio(
            choices=["🔍 By Title", "👤 By Artist"],
            value="🔍 By Title",
            label="Filter Mode",
            info=(
                "By Title: auto-detects artist/title matches, prioritises official videos. "
                "By Artist: only shows videos whose uploader name contains your query."
            ),
        )

    search_btn = gr.Button("🔍 Search", variant="primary")

    with gr.Tabs():
        with gr.Tab("📋 Results Summary"):
            summary_output = gr.Markdown()
        with gr.Tab("📦 Raw JSON Response"):
            json_output = gr.Code(language="json")

    # ── wiring ────────────────────────────────────────────────────────────────

    # iTunes search → populate radio list
    itunes_btn.click(
        fn=search_itunes,
        inputs=[itunes_query],
        outputs=[track_radio, track_meta_state, itunes_status],
    )
    itunes_query.submit(
        fn=search_itunes,
        inputs=[itunes_query],
        outputs=[track_radio, track_meta_state, itunes_status],
    )

    # Track click → show card + copy to search box + run DDGS search
    track_radio.change(
        fn=on_track_select,
        inputs=[track_radio, track_meta_state, max_results],
        outputs=[itunes_card, query_box, summary_output, json_output],
    )

    # Manual DDGS search
    search_btn.click(
        fn=search_videos,
        inputs=[query_box, max_results, filter_mode],
        outputs=[summary_output, json_output],
    )
    query_box.submit(
        fn=search_videos,
        inputs=[query_box, max_results, filter_mode],
        outputs=[summary_output, json_output],
    )

# ── FastAPI app + REST API ────────────────────────────────────────────────────

app = FastAPI(title="Video Search API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/api/search", summary="Search YouTube videos via DuckDuckGo")
def api_search(
    q: str = Query(..., description="Search query, e.g. 'Mahalini - Sial'"),
    max_results: int = Query(10, ge=1, le=20, description="Number of results (1–20)"),
    mode: str = Query("By Title", description="Filter mode: 'By Title' or 'By Artist'"),
):
    """
    Search YouTube videos.

    - **q**: search query (artist name, song title, etc.)
    - **max_results**: how many results to return (1–20, default 10)
    - **mode**: `By Title` (default) or `By Artist`

    Returns a JSON object with `count` and `results` array.
    Each result contains: title, url, uploader, duration, views, published,
    embed_url, thumbnail.
    """
    logger.info("API /api/search | q=%r max=%s mode=%s", q, max_results, mode)

    filter_mode = "👤 By Artist" if "artist" in mode.lower() else "🔍 By Title"
    _, raw_json = search_videos(q, max_results, filter_mode)

    try:
        results = json.loads(raw_json) if raw_json else []
    except Exception:
        results = []

    # Return a clean, slim version of each result
    slim = []
    for v in results:
        images = v.get("images") or {}
        slim.append({
            "title":     v.get("title", ""),
            "url":       v.get("content", v.get("url", "")),
            "uploader":  v.get("uploader", ""),
            "publisher": v.get("publisher", ""),
            "duration":  v.get("duration", ""),
            "views":     parse_viewcount(v),
            "published": (v.get("published", "") or "")[:10],
            "embed_url": v.get("embed_url", ""),
            "thumbnail": (
                images.get("large")
                or images.get("medium")
                or images.get("small")
                or ""
            ),
        })

    return JSONResponse({"query": q, "mode": mode, "count": len(slim), "results": slim})


@app.get("/api/health", summary="Health check")
def api_health():
    return {"status": "ok"}


# Mount Gradio UI onto FastAPI (served at root /)
app = gr.mount_gradio_app(app, demo, path="/")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting server on 0.0.0.0:7860")
    uvicorn.run(app, host="0.0.0.0", port=7860)
