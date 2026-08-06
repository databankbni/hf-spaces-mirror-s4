"""
handlers/callbacks.py
======================
Xử lý MỌI sự kiện bấm nút (callback_query): xác nhận xóa/hủy, lưu AI reply,
xem chi tiết ghi chú, đánh dấu hoàn thành.

Đây là nơi bạn sửa khi thêm loại nút bấm mới - không ảnh hưởng tới phần
xử lý tin nhắn văn bản (notes_commands.py, chat.py) hay voice (voice.py).
"""

import logging
import telegram_client
import db_service
from . import helpers
from . import state

logger = logging.getLogger("handlers.callbacks")


async def handle_callback_query(callback_query: dict):
    """Xử lý khi người dùng bấm bất kỳ nút nào (điều phối theo tiền tố callback_data)."""
    data = callback_query.get("data", "")
    callback_id = callback_query.get("id")
    chat_id = callback_query["message"]["chat"]["id"]
    message_id = callback_query["message"]["message_id"]

    try:
        if data.startswith("del_yes:"):
            await _handle_del_yes(chat_id, message_id, callback_id, data)
        elif data.startswith("del_no:"):
            await _handle_del_no(chat_id, message_id, callback_id)
        elif data.startswith("save_ai:"):
            await _handle_save_ai(chat_id, message_id, callback_id, data)
        elif data.startswith("view_note:"):
            await _handle_view_note(chat_id, message_id, callback_id, data)
        elif data.startswith("done_note:"):
            await _handle_done_note(chat_id, message_id, callback_id, data)
        elif data.startswith("confirm_del:"):
            await _handle_confirm_del(chat_id, message_id, callback_id, data)
        else:
            await telegram_client.answer_callback_query(callback_id)

    except Exception as e:
        logger.error(f"Lỗi khi xử lý callback_query: {e}")
        await telegram_client.answer_callback_query(callback_id, text="Có lỗi xảy ra")


async def _handle_del_yes(chat_id, message_id, callback_id, data):
    note_id = int(data.split(":", 1)[1])
    success = db_service.delete_note(chat_id, note_id)

    await telegram_client.answer_callback_query(callback_id, text="Đã xóa" if success else "Không tìm thấy")

    result_text = (
        f"✅ Đã xóa ghi chú #{note_id}." if success
        else f"Không tìm thấy #{note_id} (có thể đã xóa trước đó)."
    )
    await telegram_client.edit_message_text(chat_id, message_id, result_text, remove_keyboard=True)


async def _handle_del_no(chat_id, message_id, callback_id):
    await telegram_client.answer_callback_query(callback_id, text="Đã hủy")
    await telegram_client.edit_message_text(chat_id, message_id, "Đã hủy thao tác xóa.", remove_keyboard=True)


async def _handle_save_ai(chat_id, message_id, callback_id, data):
    key = data.split(":", 1)[1]
    content = state.pending_ai_replies.pop(key, None)

    if content is None:
        await telegram_client.answer_callback_query(callback_id, text="Nội dung đã hết hạn, không lưu được")
        return

    note_id = db_service.save_note(chat_id, content, category="ai_chat", note_type="note")
    await telegram_client.answer_callback_query(callback_id, text="Đã lưu!")

    await telegram_client.edit_message_text(
        chat_id, message_id, f"{content}\n\n💾 Đã lưu vào bộ nhớ (#{note_id})", remove_keyboard=True
    )


async def _handle_view_note(chat_id, message_id, callback_id, data):
    note_id = int(data.split(":", 1)[1])
    note = db_service.get_note_by_id(chat_id, note_id)

    if not note:
        await telegram_client.answer_callback_query(callback_id, text="Không tìm thấy ghi chú")
        return

    await telegram_client.answer_callback_query(callback_id)

    action_buttons = []
    if not note["is_done"]:
        action_buttons.append({"text": "✅ Đánh dấu xong", "callback_data": f"done_note:{note_id}"})
    action_buttons.append({"text": "🗑 Xóa", "callback_data": f"confirm_del:{note_id}"})

    await telegram_client.edit_message_text(
        chat_id, message_id, helpers.note_detail_text(note), inline_keyboard=[action_buttons]
    )


async def _handle_done_note(chat_id, message_id, callback_id, data):
    note_id = int(data.split(":", 1)[1])
    success = db_service.mark_done(chat_id, note_id)

    await telegram_client.answer_callback_query(callback_id, text="Đã xong!" if success else "Không tìm thấy")

    if success:
        note = db_service.get_note_by_id(chat_id, note_id)
        await telegram_client.edit_message_text(
            chat_id, message_id, helpers.note_detail_text(note),
            inline_keyboard=[[{"text": "🗑 Xóa", "callback_data": f"confirm_del:{note_id}"}]]
        )


async def _handle_confirm_del(chat_id, message_id, callback_id, data):
    note_id = int(data.split(":", 1)[1])
    note = db_service.get_note_by_id(chat_id, note_id)

    if not note:
        await telegram_client.answer_callback_query(callback_id, text="Không tìm thấy ghi chú")
        return

    await telegram_client.answer_callback_query(callback_id)
    await telegram_client.edit_message_text(
        chat_id,
        message_id,
        f"Bạn có chắc muốn xóa ghi chú này không?\n{helpers.format_note_line(note)}",
        inline_keyboard=helpers.delete_confirm_keyboard(note_id)
    )