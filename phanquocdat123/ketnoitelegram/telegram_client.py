"""
telegram_client.py
==================
Module này CHỈ chịu trách nhiệm giao tiếp với Telegram (qua Apps Script relay).
Không chứa logic xử lý nội dung tin nhắn - việc đó thuộc về ai_service.py / task xử lý riêng.

Nếu sau này bạn đổi cách kết nối Telegram (ví dụ bỏ relay, gọi thẳng, hoặc
đổi sang polling), CHỈ cần sửa file này, không ảnh hưởng gì tới phần AI/logic khác.
"""

import logging
import httpx
import config

logger = logging.getLogger("telegram_client")


async def call_telegram_via_relay(telegram_method: str, params: dict):
    """
    Gọi 1 method bất kỳ của Telegram Bot API thông qua Apps Script relay.
    (HF Space không gọi thẳng ra api.telegram.org được - bị ConnectTimeout,
    nên phải đi vòng qua Apps Script.)
    """
    if not config.APPS_SCRIPT_RELAY_URL:
        logger.error("Chưa cấu hình APPS_SCRIPT_RELAY_URL!")
        return None

    payload = {
        "telegram_method": telegram_method,
        "params": params
    }

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        try:
            resp = await client.post(config.APPS_SCRIPT_RELAY_URL, json=payload)
            logger.info(f"Relay call {telegram_method}: status={resp.status_code}")
            return resp.json()
        except Exception as e:
            logger.error(f"Lỗi khi gọi relay ({telegram_method}): {e}")
            return None


async def send_message(chat_id: int, text: str):
    """Gửi tin nhắn văn bản tới 1 chat."""
    result = await call_telegram_via_relay("sendMessage", {"chat_id": chat_id, "text": text})
    logger.info(f"Kết quả gửi tin tới {chat_id}: {result}")
    return result


async def send_message_with_keyboard(chat_id: int, text: str, inline_keyboard: list):
    """
    Gửi tin nhắn kèm nút bấm (inline keyboard).
    inline_keyboard dạng: [[{"text": "...", "callback_data": "..."}, ...], ...]
    """
    result = await call_telegram_via_relay("sendMessage", {
        "chat_id": chat_id,
        "text": text,
        "reply_markup": {"inline_keyboard": inline_keyboard}
    })
    logger.info(f"Kết quả gửi tin kèm nút tới {chat_id}: {result}")
    return result


async def answer_callback_query(callback_query_id: str, text: str = None):
    """Xác nhận đã nhận sự kiện bấm nút (tắt icon loading trên nút cho người dùng)."""
    params = {"callback_query_id": callback_query_id}
    if text:
        params["text"] = text
    return await call_telegram_via_relay("answerCallbackQuery", params)


async def edit_message_text(chat_id: int, message_id: int, text: str, inline_keyboard: list = None, remove_keyboard: bool = False):
    """
    Sửa lại nội dung 1 tin nhắn đã gửi trước đó.
    - remove_keyboard=True: xóa hẳn nút bấm cũ
    - inline_keyboard=[[...]]: thay bằng bộ nút mới
    - Không truyền gì cả: giữ nguyên nút cũ, chỉ đổi text
    """
    params = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text
    }
    if remove_keyboard:
        params["reply_markup"] = {"inline_keyboard": []}
    elif inline_keyboard is not None:
        params["reply_markup"] = {"inline_keyboard": inline_keyboard}

    return await call_telegram_via_relay("editMessageText", params)


async def set_webhook(url: str):
    """Đăng ký webhook URL với Telegram."""
    return await call_telegram_via_relay(
        "setWebhook", {"url": url, "drop_pending_updates": True}
    )


async def get_webhook_info():
    """Lấy thông tin webhook hiện tại (để debug)."""
    return await call_telegram_via_relay("getWebhookInfo", {})


async def delete_webhook():
    """Xóa webhook hiện tại (dùng khi muốn chuyển sang polling hoặc đổi bot)."""
    return await call_telegram_via_relay("deleteWebhook", {})


async def get_me():
    """Lấy thông tin bot hiện tại (dùng để test relay)."""
    return await call_telegram_via_relay("getMe", {})


async def get_file_path(file_id: str):
    """Lấy file_path từ file_id (bước 1 để tải file voice/audio/ảnh...)."""
    result = await call_telegram_via_relay("getFile", {"file_id": file_id})
    if result and result.get("ok"):
        return result["result"]["file_path"]
    logger.error(f"Không lấy được file_path cho file_id={file_id}: {result}")
    return None


async def download_file_base64(file_path: str):
    """Tải nội dung file về dạng base64 (qua relay, vì HF Space không gọi thẳng Telegram được)."""
    result = await call_telegram_via_relay("downloadFile", {"file_path": file_path})
    if result and result.get("ok"):
        return result.get("file_base64")
    logger.error(f"Không tải được file {file_path}: {result}")
    return None