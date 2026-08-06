import os
import time
import logging
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from retrieval import generate_answer, collection

# =============================================================================
# 1. LOGGING
# =============================================================================
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("alhikam-api")

# =============================================================================
# 2. INISIALISASI FASTAPI
# =============================================================================
app = FastAPI(title="RAG Al-Hikam Smart API")

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    logger.info(f"{request.url.path} selesai dalam {process_time:.4f} detik")
    return response

# CORS origin diambil dari environment variable ALLOWED_ORIGINS, dipisah koma.
# Contoh di platform hosting: ALLOWED_ORIGINS=https://alhikam.vercel.app,https://alhikam.id
# Kalau env tidak diset, fallback ke "*" supaya development lokal tetap gampang.
raw_origins = os.getenv("ALLOWED_ORIGINS", "*")
allowed_origins = [o.strip() for o in raw_origins.split(",")] if raw_origins != "*" else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# =============================================================================
# 3. FILTER KATA KOTOR
# =============================================================================
BANNED_WORDS = [
    "anjing", "tolol", "goblok", "bangsat", "bajingan",
    "peler", "memek", "kontol", "bego", "setan", "brengsek"
]

def is_clean(text: str) -> bool:
    return not any(word in text.lower() for word in BANNED_WORDS)

# =============================================================================
# 4. REQUEST MODEL
# =============================================================================
class ChatRequest(BaseModel):
    message: str
    history: list = []
    debug: bool = True

# =============================================================================
# 5. ENDPOINT UTAMA
# =============================================================================
# CATATAN PENTING: endpoint ini sengaja "def" biasa, bukan "async def".
# generate_answer() di retrieval.py isinya full blocking (query Qdrant,
# prediksi CrossEncoder, call Groq). Kalau dipasang di dalam "async def"
# tanpa threadpool, event loop FastAPI tertahan total selama proses itu
# jalan, dan request user lain harus antre satu-satu.
# Dengan "def" biasa, FastAPI otomatis menjalankan fungsi ini di thread
# terpisah (starlette threadpool), jadi beberapa user bisa diproses
# bersamaan selama resource CPU/RAM server cukup.
@app.post("/chat")
def chat_endpoint(request: ChatRequest):
    user_input = request.message.strip()

    if not is_clean(user_input):
        return {
            "status": "success",
            "answer": "Mohon maaf, silakan gunakan bahasa yang sopan agar kami dapat memberikan informasi yang Anda butuhkan secara maksimal."
        }

    if not user_input:
        return {
            "status": "success",
            "answer": "Mohon maaf, pertanyaan Anda kosong. Silakan ketik pertanyaan Anda."
        }

    try:
        t_start = time.time()

        if request.debug:
            jawaban, konteks, debug_info = generate_answer(user_input, request.history, debug=True)
        else:
            jawaban, konteks = generate_answer(user_input, request.history)
            debug_info = None

        t_total = time.time() - t_start
        logger.info(f"generate_answer selesai dalam {t_total:.4f}s")

        response_data = {
            'status': 'success',
            'answer': jawaban,
            'contexts': [c.strip() for c in konteks.split('---') if c.strip()]
        }

        if debug_info is not None:
            response_data['debug'] = debug_info

        return response_data

    except Exception as e:
        logger.error(f"ERROR SYSTEM: {str(e)}")
        raise HTTPException(status_code=500, detail="Terjadi kesalahan pada server.")

# =============================================================================
# 6. HEALTH CHECK
# =============================================================================
# Dipakai platform hosting (Render/Railway/Fly.io) buat cek apakah container
# sudah siap menerima trafik. Juga "def" biasa, alasan sama seperti di atas.
@app.get("/health")
def health_check():
    try:
        count = collection.count(collection_name="alhikam_data").count
        return {"status": "ok", "total_dokumen": count}
    except Exception as e:
        return {"status": "error", "detail": str(e)}


if __name__ == "__main__":
    import uvicorn
    # Render, Railway, dan Fly.io inject PORT lewat environment variable,
    # dan container harus bind ke 0.0.0.0 supaya bisa diakses dari luar
    # container. host="127.0.0.1" HANYA jalan untuk akses lokal di mesinmu
    # sendiri, healthcheck platform hosting akan gagal terus kalau dipakai
    # apa adanya di production.
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)