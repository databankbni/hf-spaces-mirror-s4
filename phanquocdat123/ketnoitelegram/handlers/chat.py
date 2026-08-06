"""
handlers/chat.py
=================
Xử lý tin nhắn TRÒ CHUYỆN THƯỜNG (không khớp lệnh/ngôn ngữ tự nhiên nào khác)
- gọi AI trả lời, kèm nút "💾 Lưu vào bộ nhớ" để người dùng lưu lại nếu thấy hữu ích.

Sửa file này khi muốn đổi cách AI trả lời (ví dụ thêm RAG/ChromaDB sau này),
không ảnh hưởng tới phần lệnh ghi chú (notes_commands.py) hay voice (voice.py).
"""

import uuid
import telegram_client
import ai_service
from . import state


async def handle_default_message(chat_id: int, text: str):
    """Xử lý tin nhắn thông thường - gọi AI để trả lời, kèm nút 'Lưu' để lưu lại nếu cần."""
    reply_text = await ai_service.generate_reply(chat_id, text)

    # Lưu tạm nội dung, sinh mã ngắn để gắn vào nút bấm
    key = uuid.uuid4().hex[:8]
    state.pending_ai_replies[key] = reply_text

    await telegram_client.send_message_with_keyboard(
        chat_id,
        reply_text,
        [[{"text": "💾 Lưu vào bộ nhớ", "callback_data": f"save_ai:{key}"}]]
    )