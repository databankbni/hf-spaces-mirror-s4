from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, FileResponse, Response
import feed
import os
import threading


HLS_DIR      = "/tmp/hls"
CHANNEL_ID   = "ZTV Tony-Jaa"
CHANNEL_NAME = "ZTV Tony-Jaa"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan — startup va shutdown uchun (on_event eski usul)."""
    def feed_supervisor():
        import time
        while True:
            try:
                print("🚀 feed.stream() ishga tushdi")
                feed.stream()
                print("⚠️ feed.stream() kutilmaganda tugadi — 3s dan keyin qayta ishga tushadi")
            except Exception as e:
                print(f"❌ feed.stream() xatolik bilan to'xtadi: {e} — 3s dan keyin qayta ishga tushadi")
            time.sleep(3)

    t = threading.Thread(target=feed_supervisor, daemon=True)
    t.start()
    print("🚀 feed_supervisor thread boshlandi")
    yield
    # shutdown — hech narsa qilishning hojati yo'q (daemon=True)


app = FastAPI(lifespan=lifespan)


@app.get("/nowplaying")
def now_playing():
    return feed.current_title


@app.get("/health")
def health():
    return {"status": "ok"}


def _xml_escape(text: str) -> str:
    return (text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;"))


@app.get("/epg.xml")
def epg_xml():
    schedule = feed.get_schedule()
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<!DOCTYPE tv SYSTEM "xmltv.dtd">',
        '<tv generator-info-name="KinoEfir">',
        f'  <channel id="{CHANNEL_ID}">',
        f'    <display-name>{_xml_escape(CHANNEL_NAME)}</display-name>',
        '  </channel>',
    ]
    for prog in schedule:
        start = prog["start"].strftime("%Y%m%d%H%M%S +0000")
        stop  = prog["stop"].strftime("%Y%m%d%H%M%S +0000")
        title = _xml_escape(prog["title"])
        icon = _xml_escape(prog.get("logo", ""))
        desc = _xml_escape(prog.get("desc", ""))
        trailer = prog.get("trailer", "")
        prog_attrs = f'start="{start}" stop="{stop}" channel="{CHANNEL_ID}"'
        if trailer:
            prog_attrs += f' trailer="{_xml_escape(trailer)}"'
        lines.append(f'  <programme {prog_attrs}>')
        lines.append(f'    <title lang="uz">{title}</title>')
        if desc:
            lines.append(f'    <desc lang="uz">{desc}</desc>')
        if icon:
            lines.append(f'    <icon src="{icon}"/>')
        lines.append('  </programme>')
    lines.append('</tv>')
    xml = "\n".join(lines)
    return Response(
        content=xml,
        media_type="application/xml",
        headers={"Cache-Control": "no-cache, no-store"}
    )


@app.get("/playlist.m3u")
def playlist_m3u(request: Request):
    base = str(request.base_url).rstrip("/")
    content = (
        f'#EXTM3U url-tvg="{base}/epg.xml"\n'
        f'#EXTINF:-1 tvg-id="{CHANNEL_ID}" tvg-name="{CHANNEL_NAME}" group-title="ZTV Cinema",{CHANNEL_NAME}\n'
        f'{base}/hls/stream.m3u8\n'
    )
    return Response(
        content=content,
        media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache, no-store"}
    )


@app.get("/hls/stream.m3u8")
def serve_m3u8():
    path = f"{HLS_DIR}/stream.m3u8"
    if not os.path.exists(path):
        return Response(status_code=404)
    with open(path) as f:
        content = f.read()
    fixed_lines = []
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.endswith(".ts") and not stripped.startswith("http"):
            seg_name = os.path.basename(stripped)
            fixed_lines.append(f"/hls/{seg_name}")
        else:
            fixed_lines.append(line)
    fixed = "\n".join(fixed_lines)
    return Response(
        content=fixed,
        media_type="application/vnd.apple.mpegurl",
        headers={"Cache-Control": "no-cache, no-store"}
    )


@app.get("/hls/{seg_name}")
def serve_segment(seg_name: str):
    if not seg_name.endswith(".ts"):
        return Response(status_code=404)
    path = f"{HLS_DIR}/{seg_name}"
    if not os.path.exists(path):
        return Response(status_code=404)
    return FileResponse(path, media_type="video/mp2t",
                        headers={"Cache-Control": "no-cache"})


@app.get("/", response_class=HTMLResponse)
async def index():
    with open("/app/index.html", encoding="utf-8") as f:
        html = f.read()
    return HTMLResponse(html)