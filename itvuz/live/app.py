import os
import base64
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import Response, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Private IPTV Proxy")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

channels = {}
channel_names = {}

def encode_id(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip("=")

def decode_id(code: str) -> str:
    padding = '=' * (4 - len(code) % 4)
    return base64.urlsafe_b64decode(code + padding).decode()

def load_channels():
    global channels, channel_names
    # 1. Secret-dan ma'lumotni olish
    encoded_data = os.getenv("CHANNELS_M3U", "")
    
    if not encoded_data:
        print("Xatolik: CHANNELS_M3U secret topilmadi!")
        return

    try:
        # 2. Agar secret Base64 formatda bo'lsa (tavsiya etiladi)
        # Agar oddiy matn bo'lsa, base64.b64decode qismini olib tashlang
        m3u8_data = base64.b64decode(encoded_data).decode('utf-8')
    except:
        # 3. Agar base64 bo'lmasa, oddiy matn deb qabul qilish
        m3u8_data = encoded_data

    lines = m3u8_data.strip().splitlines()
    ch_id = 1
    for i in range(len(lines)):
        if lines[i].startswith("#EXTINF"):
            name = lines[i].split(",")[-1].strip()
            if i + 1 < len(lines):
                url = lines[i+1].strip()
                channels[str(ch_id)] = url
                channel_names[str(ch_id)] = name
                ch_id += 1
    print(f"Muvaffaqiyatli yuklandi: {len(channels)} ta kanal.")

@app.on_event("startup")
async def startup_event():
    load_channels()

@app.get("/playlist.m3u8")
async def get_playlist(request: Request):
    proxy_base = str(request.base_url).rstrip("/")
    lines = ["#EXTM3U"]
    for ch_id, name in channel_names.items():
        encoded = encode_id(ch_id)
        lines.append(f'#EXTINF:-1 tvg-id="{ch_id}",{name}')
        lines.append(f"{proxy_base}/play/{encoded}")
    return Response(content="\n".join(lines), media_type="application/x-mpegurl")

@app.get("/play/{encoded_id}")
async def play_channel(encoded_id: str):
    try:
        ch_id = decode_id(encoded_id)
        target_url = channels.get(ch_id)
        if not target_url:
            raise HTTPException(status_code=404)
        return RedirectResponse(url=target_url)
    except:
        raise HTTPException(status_code=400)

@app.get("/")
async def root():
    return {"status": "ok", "loaded": len(channels)}