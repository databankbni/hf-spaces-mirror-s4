"""
main.py
=======
Điểm vào của ứng dụng. Chỉ chịu trách nhiệm:
- Định nghĩa route FastAPI
- Nhận webhook Telegram, dedup, đẩy sang handlers.py xử lý nền
- Cung cấp vài endpoint tiện ích để test/debug

Logic nghiệp vụ nằm ở handlers.py.
Giao tiếp với Telegram nằm ở telegram_client.py.
Gọi AI nằm ở ai_service.py.
"""

import logging
import asyncio
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import config
import telegram_client
import ai_service
import handlers
import db_service

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

app = FastAPI()

_last_update_id = None


@app.on_event("startup")
async def startup_event():
    """Tải notes.db từ HF Dataset Hub về (nếu có) rồi khởi tạo bảng."""
    logger.info("Đang khởi tạo database...")
    db_service.download_db_from_hub()
    db_service.init_db()
    logger.info("Database sẵn sàng.")


# ============================================
# ENDPOINT WEBHOOK - TELEGRAM GỌI VÀO ĐÂY
# ============================================
@app.post("/webhook")
async def telegram_webhook(request: Request):
    global _last_update_id

    try:
        update = await request.json()
    except Exception as e:
        logger.error(f"Lỗi parse JSON: {e}")
        return JSONResponse(content={"ok": True}, status_code=200)

    update_id = update.get("update_id")
    logger.info(f"Nhận update_id={update_id}")

    if update_id is not None and update_id == _last_update_id:
        logger.info(f"Update trùng lặp (update_id={update_id}), bỏ qua.")
        return JSONResponse(content={"ok": True}, status_code=200)
    _last_update_id = update_id

    # Trả 200 ngay lập tức, xử lý thật chạy nền (không chặn response)
    asyncio.create_task(handlers.process_update(update))

    return JSONResponse(content={"ok": True}, status_code=200)


# ============================================
# ENDPOINT SỨC KHỎE / THÔNG TIN
# ============================================
@app.get("/")
async def root():
    return {
        "status": "Bot đang chạy",
        "webhook_path": "/webhook",
        "relay_configured": bool(config.APPS_SCRIPT_RELAY_URL),
        "gemini_configured": bool(config.GEMINI_API_KEY),
        "gemini_model": config.GEMINI_MODEL,
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


# ============================================
# ENDPOINT TIỆN ÍCH - QUẢN LÝ WEBHOOK
# ============================================
@app.get("/set_webhook")
async def set_webhook_endpoint(url: str):
    return await telegram_client.set_webhook(url)


@app.get("/webhook_info")
async def webhook_info_endpoint():
    return await telegram_client.get_webhook_info()


@app.get("/delete_webhook")
async def delete_webhook_endpoint():
    return await telegram_client.delete_webhook()


# ============================================
# ENDPOINT TEST
# ============================================
@app.get("/test_relay")
async def test_relay():
    """Test xem relay Telegram có hoạt động không."""
    return await telegram_client.get_me()


@app.get("/test_gemini")
async def test_gemini():
    """Test xem Gemini có gọi được không (dùng chat_id giả 0)."""
    reply = await ai_service.generate_reply(0, "Chào bạn, bạn là ai?")
    return {"reply": reply}


@app.get("/test_db")
async def test_db():
    """Test xem SQLite + đồng bộ HF Dataset Hub có hoạt động không."""
    test_chat_id = 0
    note_id = db_service.save_note(test_chat_id, "Ghi chú test có category", category="test", note_type="note")
    notes = db_service.get_recent_notes(test_chat_id, limit=3)
    return {"saved_note_id": note_id, "recent_notes": notes}