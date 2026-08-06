"""
ai_service.py
=============
Module này CHỈ chịu trách nhiệm tạo câu trả lời AI (hiện dùng Gemini).
Không biết gì về Telegram - chỉ nhận text đầu vào, trả về text đầu ra.

Sau này khi bạn nâng cấp thêm SQLite/ChromaDB/RAG, đây là nơi để mở rộng
(ví dụ: truy vấn ChromaDB trước, rồi nhét kết quả vào prompt gửi Gemini),
mà không cần đụng tới telegram_client.py hay main.py.
"""

import logging
import httpx
import config

logger = logging.getLogger("ai_service")

# Lưu lịch sử hội thoại đơn giản theo chat_id (trong RAM, mất khi restart Space)
# TODO: sau này có thể thay bằng SQLite để lưu bền vững
_chat_history = {}


def _get_history(chat_id: int):
    return _chat_history.get(chat_id, [])


def _save_turn(chat_id: int, user_text: str, reply_text: str):
    history = _get_history(chat_id)
    history.append({"role": "user", "text": user_text})
    history.append({"role": "model", "text": reply_text})
    _chat_history[chat_id] = history[-(config.MAX_HISTORY_TURNS * 2):]


async def generate_reply(chat_id: int, user_text: str) -> str:
    """
    Nhận tin nhắn của user, trả về câu trả lời do Gemini tạo ra.
    Có giữ ngữ cảnh hội thoại gần nhất theo chat_id.
    """
    if not config.GEMINI_API_KEY:
        logger.error("Chưa cấu hình GEMINI_API_KEY!")
        return "Xin lỗi, hệ thống AI chưa được cấu hình (thiếu GEMINI_API_KEY)."

    history = _get_history(chat_id)

    contents = []
    for turn in history:
        contents.append({"role": turn["role"], "parts": [{"text": turn["text"]}]})
    contents.append({"role": "user", "parts": [{"text": user_text}]})

    payload = {
        "contents": contents,
        "systemInstruction": {
            "parts": [{
                "text": (
                    "Bạn là trợ lý AI cá nhân (Second Brain) của Dat, "
                    "trả lời bằng tiếng Việt, ngắn gọn, tự nhiên, thân thiện."
                )
            }]
        }
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                config.GEMINI_URL,
                params={"key": config.GEMINI_API_KEY},
                json=payload
            )
            data = resp.json()

            if resp.status_code != 200:
                logger.error(f"Gemini lỗi status={resp.status_code}: {data}")
                return "Xin lỗi, mình gặp lỗi khi gọi AI. Thử lại sau nhé."

            reply_text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            _save_turn(chat_id, user_text, reply_text)
            return reply_text

    except Exception as e:
        logger.error(f"Lỗi khi gọi Gemini: {e}")
        return "Xin lỗi, mình không kết nối được với AI lúc này. Thử lại sau nhé."


async def transcribe_audio(base64_audio: str, mime_type: str = "audio/ogg") -> str:
    """
    Chuyển file âm thanh (base64) thành văn bản, dùng chính Gemini (hỗ trợ audio input),
    không cần thêm dịch vụ speech-to-text riêng.
    """
    if not config.GEMINI_API_KEY:
        logger.error("Chưa cấu hình GEMINI_API_KEY!")
        return ""

    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": "Hãy chuyển đoạn âm thanh này thành văn bản tiếng Việt chính xác. Chỉ trả về đúng nội dung lời nói, không thêm giải thích hay ký hiệu gì khác."},
                {"inline_data": {"mime_type": mime_type, "data": base64_audio}}
            ]
        }]
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                config.GEMINI_URL,
                params={"key": config.GEMINI_API_KEY},
                json=payload
            )
            data = resp.json()

            if resp.status_code != 200:
                logger.error(f"Gemini lỗi khi transcribe status={resp.status_code}: {data}")
                return ""

            return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    except Exception as e:
        logger.error(f"Lỗi khi transcribe audio: {e}")
        return ""