"""
handlers/router.py
====================
Điểm vào DUY NHẤT của package handlers/ (main.py chỉ gọi router.process_update).

File này CHỈ làm nhiệm vụ điều phối: nhận update Telegram, xác định loại
(bấm nút / voice / văn bản / lệnh gì), rồi gọi đúng module chuyên trách.
Không chứa logic nghiệp vụ chi tiết - logic thật nằm ở:
  - notes_commands.py : lưu/xem/tìm/xóa/đánh dấu ghi chú
  - chat.py           : trò chuyện AI thường
  - voice.py          : xử lý voice/audio message
  - callbacks.py      : xử lý khi bấm nút

Nhờ tách vậy, sửa logic ở 1 module không ảnh hưởng các module còn lại.
"""

import logging
from . import helpers
from . import notes_commands
from . import chat
from . import voice
from . import callbacks

logger = logging.getLogger("handlers.router")


async def process_text_message(chat_id: int, text: str):
    """
    Phân loại và xử lý 1 đoạn văn bản (dù đến từ gõ tay hay từ giọng nói đã transcribe).
    """
    stripped = text.strip()

    # --- Ưu tiên nhận diện ngôn ngữ tự nhiên trước ---
    save_match = helpers.SAVE_NATURAL_PATTERN.match(stripped)
    delete_match = helpers.DELETE_NATURAL_PATTERN.match(stripped)

    if save_match:
        await notes_commands.handle_save(chat_id, save_match.group(2))
    elif delete_match:
        await notes_commands.handle_delete_natural(chat_id, delete_match.group(2))
    # --- Sau đó mới tới các lệnh slash ---
    elif stripped == "/start":
        await notes_commands.handle_start_command(chat_id)
    elif stripped.startswith("/luu"):
        await notes_commands.handle_save(chat_id, text[len("/luu"):], note_type="note")
    elif stripped.startswith("/task"):
        await notes_commands.handle_save(chat_id, text[len("/task"):], note_type="task")
    elif stripped.startswith("/done"):
        await notes_commands.handle_done_command(chat_id, text)
    elif stripped.startswith("/xem"):
        category_arg = stripped[len("/xem"):].strip()
        await notes_commands.handle_view_command(chat_id, category=category_arg or None)
    elif stripped.startswith("/tim"):
        await notes_commands.handle_search_command(chat_id, text)
    elif stripped == "/danhmuc":
        await notes_commands.handle_categories_command(chat_id)
    else:
        await chat.handle_default_message(chat_id, text)


async def process_update(update: dict):
    """
    Nhận 1 update Telegram (tin nhắn, voice, hoặc bấm nút), phân loại và xử lý.
    Chạy NỀN (background task) do main.py gọi, không chặn response webhook.
    """
    try:
        # Trường hợp người dùng bấm nút (callback_query)
        if "callback_query" in update:
            await callbacks.handle_callback_query(update["callback_query"])
            return

        message = update.get("message")
        if not message:
            logger.info("Update không chứa 'message' hay 'callback_query', bỏ qua.")
            return

        chat_id = message["chat"]["id"]
        from_user = message.get("from", {})

        # Trường hợp voice/audio message - chuyển giọng nói thành text trước
        if message.get("voice") or message.get("audio"):
            logger.info(f"Nhận voice/audio message từ chat_id={chat_id}, user={from_user.get('first_name')}")
            await voice.handle_voice_message(chat_id, message, process_text_message)
            return

        text = message.get("text", "")
        if not text:
            logger.info("Update không có text/voice/audio hỗ trợ, bỏ qua.")
            return

        logger.info(f"Xử lý tin nhắn: '{text}' từ chat_id={chat_id}, user={from_user.get('first_name')}")
        await process_text_message(chat_id, text)

    except Exception as e:
        logger.error(f"Lỗi khi xử lý update: {e}")