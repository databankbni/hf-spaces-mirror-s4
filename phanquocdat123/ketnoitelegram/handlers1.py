"""
handlers.py
===========
Module này chứa LOGIC NGHIỆP VỤ: nhận 1 update Telegram, quyết định làm gì,
rồi gọi telegram_client để gửi trả lời.

Hỗ trợ 2 cách ra lệnh song song:

1. Lệnh slash (chính xác, không nhầm lẫn):
   /luu <nội dung>              - lưu ghi chú
   /luu [category] <nội dung>   - lưu ghi chú kèm phân loại
   /task <nội dung>             - lưu 1 việc cần làm
   /done <id>                   - đánh dấu hoàn thành
   /xem                         - xem 5 ghi chú gần nhất
   /tim <từ khóa>                - tìm ghi chú theo từ khóa

2. Ngôn ngữ tự nhiên (tiện hơn khi gõ nhanh):
   "Lưu <nội dung>"             - tương đương /luu
   "Ghi nhớ <nội dung>"         - tương đương /luu
   "Xóa <id hoặc từ khóa>"      - hỏi xác nhận bằng nút bấm trước khi xóa thật
"""

import logging
import re
import uuid
import telegram_client
import ai_service
import db_service

logger = logging.getLogger("handlers")

# Lưu tạm nội dung AI vừa trả lời, chờ người dùng bấm nút "💾 Lưu" (nếu muốn)
# key: mã ngắn -> nội dung. Mất khi Space restart (chấp nhận được vì chỉ cần dùng trong phiên ngắn).
_pending_ai_replies = {}

# [category] ở đầu chuỗi, ví dụ: "[công việc] Họp lúc 3h"
CATEGORY_PATTERN = re.compile(r"^\[([^\]]+)\]\s*(.*)$", re.DOTALL)

# Nhận diện câu tự nhiên bắt đầu bằng "lưu"/"ghi nhớ"/"xóa" (không phân biệt hoa thường)
SAVE_NATURAL_PATTERN = re.compile(r"^(lưu|ghi nhớ)\s+(.+)$", re.IGNORECASE | re.DOTALL)
DELETE_NATURAL_PATTERN = re.compile(r"^(xóa|xoá)\s+(.+)$", re.IGNORECASE | re.DOTALL)


def _parse_category(text: str):
    """Trả về (category, content_còn_lại). Nếu không có [category], trả về ('general', text)."""
    match = CATEGORY_PATTERN.match(text.strip())
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return "general", text.strip()


def _format_note_line(note: dict) -> str:
    status_icon = "✅" if note.get("is_done") else ("📌" if note.get("note_type") == "task" else "📝")
    category = note.get("category", "general")
    return f"{status_icon} #{note['id']} [{category}]: {note['content']}"


def _delete_confirm_keyboard(note_id: int):
    return [[
        {"text": "✅ Đồng ý xóa", "callback_data": f"del_yes:{note_id}"},
        {"text": "❌ Hủy", "callback_data": f"del_no:{note_id}"},
    ]]


# ============================================
# CÁC LỆNH CƠ BẢN
# ============================================
async def handle_start_command(chat_id: int):
    await telegram_client.send_message(
        chat_id,
        "Xin chào! Mình là trợ lý AI + Second Brain của bạn.\n\n"
        "Bạn có thể nhắn tự nhiên:\n"
        "• \"Lưu Mua sữa vào chiều mai\"\n"
        "• \"Xóa 3\" hoặc \"Xóa mua sữa\" (mình sẽ hỏi xác nhận trước)\n"
        "• Trò chuyện bình thường - nếu câu trả lời hữu ích, bấm nút 💾 để lưu lại\n\n"
        "Hoặc dùng lệnh:\n"
        "/luu, /luu [category] <nội dung>, /task <nội dung>\n"
        "/done <id>\n"
        "/xem - xem 5 ghi chú gần nhất\n"
        "/xem <category> - xem theo category, ví dụ: /xem ai_chat\n"
        "/tim <từ khóa> - tìm theo nội dung\n"
        "/danhmuc - xem danh sách category đang có"
    )


async def handle_save(chat_id: int, raw_content: str, note_type: str = "note"):
    """Lưu ghi chú - dùng chung cho cả lệnh /luu và câu tự nhiên."""
    if not raw_content.strip():
        await telegram_client.send_message(
            chat_id,
            "Bạn cần nhập nội dung, ví dụ:\n"
            "Lưu Mua sữa vào chiều mai\n"
            "Lưu [công việc] Họp lúc 3h chiều"
        )
        return

    category, content = _parse_category(raw_content)

    if not content:
        await telegram_client.send_message(chat_id, "Thiếu nội dung sau phần [category].")
        return

    note_id = db_service.save_note(chat_id, content, category=category, note_type=note_type)
    icon = "📌" if note_type == "task" else "📝"
    await telegram_client.send_message(chat_id, f"{icon} Đã lưu #{note_id} [{category}]: {content}")


async def handle_done_command(chat_id: int, text: str):
    arg = text[len("/done"):].strip()

    if not arg.isdigit():
        await telegram_client.send_message(chat_id, "Dùng đúng cú pháp: /done <id>, ví dụ: /done 3")
        return

    note_id = int(arg)
    success = db_service.mark_done(chat_id, note_id)

    if success:
        await telegram_client.send_message(chat_id, f"✅ Đã đánh dấu hoàn thành #{note_id}")
    else:
        await telegram_client.send_message(chat_id, f"Không tìm thấy ghi chú #{note_id} của bạn.")


async def handle_view_command(chat_id: int, category: str = None):
    notes = db_service.get_recent_notes(chat_id, limit=5, category=category)

    if not notes:
        if category:
            await telegram_client.send_message(chat_id, f"Không có ghi chú nào thuộc category '{category}'.")
        else:
            await telegram_client.send_message(chat_id, "Bạn chưa có ghi chú nào. Thử nhắn: Lưu <nội dung>")
        return

    header = f"📒 5 ghi chú gần nhất [{category}]:" if category else "📒 5 ghi chú gần nhất:"
    lines = [header]
    lines.extend(_format_note_line(note) for note in notes)
    await telegram_client.send_message(chat_id, "\n".join(lines))


async def handle_categories_command(chat_id: int):
    """Xử lý /danhmuc - liệt kê các category đang có kèm số lượng."""
    categories = db_service.get_categories(chat_id)

    if not categories:
        await telegram_client.send_message(chat_id, "Bạn chưa có ghi chú nào.")
        return

    lines = ["🗂 Các category hiện có:"]
    lines.extend(f"• {c['category']} ({c['total']} ghi chú)" for c in categories)
    lines.append("\nDùng: /xem <category> để xem riêng từng loại.")
    await telegram_client.send_message(chat_id, "\n".join(lines))


def _note_button_label(note: dict) -> str:
    """Tạo nhãn ngắn gọn cho nút bấm (Telegram giới hạn độ dài nút, nên cắt bớt nội dung)."""
    status_icon = "✅" if note.get("is_done") else ("📌" if note.get("note_type") == "task" else "📝")
    content = note["content"]
    if len(content) > 35:
        content = content[:35] + "…"
    return f"{status_icon} #{note['id']}: {content}"


def _note_detail_text(note: dict) -> str:
    return (
        f"{_format_note_line(note)}\n\n"
        f"🗂 Category: {note.get('category', 'general')}\n"
        f"🕒 Tạo lúc: {note['created_at']}\n"
        f"🔄 Cập nhật: {note['updated_at']}"
    )


async def handle_search_command(chat_id: int, text: str):
    """Xử lý /tim <từ khóa> - hiện kết quả dạng NÚT BẤM để chọn xem chi tiết, đỡ phải gõ lại."""
    keyword = text[len("/tim"):].strip()

    if not keyword:
        await telegram_client.send_message(chat_id, "Bạn cần nhập từ khóa sau /tim, ví dụ: /tim sữa")
        return

    notes = db_service.search_notes(chat_id, keyword, limit=10)

    if not notes:
        await telegram_client.send_message(chat_id, f"Không tìm thấy ghi chú nào chứa '{keyword}'.")
        return

    # Mỗi ghi chú là 1 dòng nút riêng, bấm vào để xem chi tiết
    keyboard = [[{"text": _note_button_label(note), "callback_data": f"view_note:{note['id']}"}] for note in notes]

    await telegram_client.send_message_with_keyboard(
        chat_id,
        f"🔍 Tìm thấy {len(notes)} ghi chú khớp '{keyword}'. Bấm để xem chi tiết:",
        keyboard
    )


# ============================================
# XÓA GHI CHÚ - CÓ XÁC NHẬN BẰNG NÚT BẤM
# ============================================
async def handle_delete_natural(chat_id: int, remainder: str):
    """
    Xử lý câu 'Xóa <...>'. remainder có thể là:
    - 1 con số / '#<số>' -> xóa đúng ghi chú đó (sau khi xác nhận)
    - 1 từ khóa -> tìm ghi chú khớp, nếu đúng 1 kết quả thì hỏi xác nhận,
      nếu nhiều kết quả thì liệt kê để người dùng chọn theo id
    """
    remainder = remainder.strip()
    if remainder.startswith("#"):
        remainder = remainder[1:].strip()

    if remainder.isdigit():
        note_id = int(remainder)
        note = db_service.get_note_by_id(chat_id, note_id)

        if not note:
            await telegram_client.send_message(chat_id, f"Không tìm thấy ghi chú #{note_id}.")
            return

        await telegram_client.send_message_with_keyboard(
            chat_id,
            f"Bạn có chắc muốn xóa ghi chú này không?\n{_format_note_line(note)}",
            _delete_confirm_keyboard(note_id)
        )
        return

    # Không phải số -> coi như từ khóa, tìm trước khi xóa
    keyword = remainder
    notes = db_service.search_notes(chat_id, keyword, limit=10)

    if not notes:
        await telegram_client.send_message(chat_id, f"Không tìm thấy ghi chú nào chứa '{keyword}' để xóa.")
        return

    if len(notes) == 1:
        note = notes[0]
        await telegram_client.send_message_with_keyboard(
            chat_id,
            f"Bạn có chắc muốn xóa ghi chú này không?\n{_format_note_line(note)}",
            _delete_confirm_keyboard(note["id"])
        )
        return

    # Nhiều kết quả khớp - liệt kê, để người dùng chỉ định rõ id
    lines = [f"Có {len(notes)} ghi chú khớp với '{keyword}'. Hãy nhắn 'Xóa #<id>' để xóa đúng cái bạn muốn:"]
    lines.extend(_format_note_line(note) for note in notes)
    await telegram_client.send_message(chat_id, "\n".join(lines))


async def handle_callback_query(callback_query: dict):
    """Xử lý khi người dùng bấm nút (Đồng ý xóa / Hủy)."""
    data = callback_query.get("data", "")
    callback_id = callback_query.get("id")
    chat_id = callback_query["message"]["chat"]["id"]
    message_id = callback_query["message"]["message_id"]

    try:
        if data.startswith("del_yes:"):
            note_id = int(data.split(":", 1)[1])
            success = db_service.delete_note(chat_id, note_id)

            await telegram_client.answer_callback_query(callback_id, text="Đã xóa" if success else "Không tìm thấy")

            result_text = (
                f"✅ Đã xóa ghi chú #{note_id}." if success
                else f"Không tìm thấy #{note_id} (có thể đã xóa trước đó)."
            )
            await telegram_client.edit_message_text(chat_id, message_id, result_text, remove_keyboard=True)

        elif data.startswith("del_no:"):
            await telegram_client.answer_callback_query(callback_id, text="Đã hủy")
            await telegram_client.edit_message_text(chat_id, message_id, "Đã hủy thao tác xóa.", remove_keyboard=True)

        elif data.startswith("save_ai:"):
            key = data.split(":", 1)[1]
            content = _pending_ai_replies.pop(key, None)

            if content is None:
                await telegram_client.answer_callback_query(callback_id, text="Nội dung đã hết hạn, không lưu được")
                return

            note_id = db_service.save_note(chat_id, content, category="ai_chat", note_type="note")
            await telegram_client.answer_callback_query(callback_id, text="Đã lưu!")

            # Giữ nguyên nội dung cũ, chỉ thêm dòng xác nhận, bỏ nút đi (không truyền reply_markup = xóa nút)
            await telegram_client.edit_message_text(
                chat_id, message_id, f"{content}\n\n💾 Đã lưu vào bộ nhớ (#{note_id})", remove_keyboard=True
            )

        elif data.startswith("view_note:"):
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
                chat_id, message_id, _note_detail_text(note), inline_keyboard=[action_buttons]
            )

        elif data.startswith("done_note:"):
            note_id = int(data.split(":", 1)[1])
            success = db_service.mark_done(chat_id, note_id)

            await telegram_client.answer_callback_query(callback_id, text="Đã xong!" if success else "Không tìm thấy")

            if success:
                note = db_service.get_note_by_id(chat_id, note_id)
                await telegram_client.edit_message_text(
                    chat_id, message_id, _note_detail_text(note),
                    inline_keyboard=[[{"text": "🗑 Xóa", "callback_data": f"confirm_del:{note_id}"}]]
                )

        elif data.startswith("confirm_del:"):
            note_id = int(data.split(":", 1)[1])
            note = db_service.get_note_by_id(chat_id, note_id)

            if not note:
                await telegram_client.answer_callback_query(callback_id, text="Không tìm thấy ghi chú")
                return

            await telegram_client.answer_callback_query(callback_id)
            await telegram_client.edit_message_text(
                chat_id,
                message_id,
                f"Bạn có chắc muốn xóa ghi chú này không?\n{_format_note_line(note)}",
                inline_keyboard=_delete_confirm_keyboard(note_id)
            )

        else:
            await telegram_client.answer_callback_query(callback_id)

    except Exception as e:
        logger.error(f"Lỗi khi xử lý callback_query: {e}")
        await telegram_client.answer_callback_query(callback_id, text="Có lỗi xảy ra")


async def handle_default_message(chat_id: int, text: str):
    """Xử lý tin nhắn thông thường - gọi AI để trả lời, kèm nút 'Lưu' để lưu lại nếu cần."""
    reply_text = await ai_service.generate_reply(chat_id, text)

    # Lưu tạm nội dung, sinh mã ngắn để gắn vào nút bấm
    key = uuid.uuid4().hex[:8]
    _pending_ai_replies[key] = reply_text

    await telegram_client.send_message_with_keyboard(
        chat_id,
        reply_text,
        [[{"text": "💾 Lưu vào bộ nhớ", "callback_data": f"save_ai:{key}"}]]
    )


async def handle_voice_message(chat_id: int, message: dict):
    """
    Xử lý voice/audio message: tải file -> nhận diện giọng nói bằng Gemini
    -> xử lý y hệt như nếu người dùng gõ đúng văn bản đó (lưu/xóa/chat...).
    """
    voice = message.get("voice") or message.get("audio")
    file_id = voice["file_id"]
    mime_type = voice.get("mime_type", "audio/ogg")

    file_path = await telegram_client.get_file_path(file_id)
    if not file_path:
        await telegram_client.send_message(chat_id, "Xin lỗi, mình không tải được file giọng nói. Thử lại nhé.")
        return

    base64_data = await telegram_client.download_file_base64(file_path)
    if not base64_data:
        await telegram_client.send_message(chat_id, "Xin lỗi, mình không tải được nội dung file giọng nói.")
        return

    transcribed_text = await ai_service.transcribe_audio(base64_data, mime_type)

    if not transcribed_text:
        await telegram_client.send_message(chat_id, "Xin lỗi, mình không nhận diện được nội dung giọng nói. Thử nói lại rõ hơn nhé.")
        return

    await telegram_client.send_message(chat_id, f"🎙️ Đã nghe: \"{transcribed_text}\"")

    # Xử lý y hệt như nếu người dùng gõ tay đúng văn bản này
    await process_text_message(chat_id, transcribed_text)


async def process_text_message(chat_id: int, text: str):
    """
    Phân loại và xử lý 1 đoạn văn bản (dù đến từ gõ tay hay từ giọng nói đã transcribe).
    Tách riêng hàm này để dùng chung cho cả 2 nguồn.
    """
    stripped = text.strip()

    # --- Ưu tiên nhận diện ngôn ngữ tự nhiên trước ---
    save_match = SAVE_NATURAL_PATTERN.match(stripped)
    delete_match = DELETE_NATURAL_PATTERN.match(stripped)

    if save_match:
        await handle_save(chat_id, save_match.group(2))
    elif delete_match:
        await handle_delete_natural(chat_id, delete_match.group(2))
    # --- Sau đó mới tới các lệnh slash ---
    elif stripped == "/start":
        await handle_start_command(chat_id)
    elif stripped.startswith("/luu"):
        await handle_save(chat_id, text[len("/luu"):], note_type="note")
    elif stripped.startswith("/task"):
        await handle_save(chat_id, text[len("/task"):], note_type="task")
    elif stripped.startswith("/done"):
        await handle_done_command(chat_id, text)
    elif stripped.startswith("/xem"):
        category_arg = stripped[len("/xem"):].strip()
        await handle_view_command(chat_id, category=category_arg or None)
    elif stripped.startswith("/tim"):
        await handle_search_command(chat_id, text)
    elif stripped == "/danhmuc":
        await handle_categories_command(chat_id)
    else:
        await handle_default_message(chat_id, text)


# ============================================
# ĐIỂM VÀO CHÍNH
# ============================================
async def process_update(update: dict):
    """
    Nhận 1 update Telegram (tin nhắn, voice, hoặc bấm nút), phân loại và xử lý.
    Chạy NỀN (background task) do main.py gọi, không chặn response webhook.
    """
    try:
        # Trường hợp người dùng bấm nút (callback_query)
        if "callback_query" in update:
            await handle_callback_query(update["callback_query"])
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
            await handle_voice_message(chat_id, message)
            return

        text = message.get("text", "")
        if not text:
            logger.info("Update không có text/voice/audio hỗ trợ, bỏ qua.")
            return

        logger.info(f"Xử lý tin nhắn: '{text}' từ chat_id={chat_id}, user={from_user.get('first_name')}")
        await process_text_message(chat_id, text)

    except Exception as e:
        logger.error(f"Lỗi khi xử lý update: {e}")