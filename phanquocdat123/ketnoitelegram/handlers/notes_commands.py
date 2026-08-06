"""
handlers/notes_commands.py
===========================
Toàn bộ lệnh liên quan tới GHI CHÚ: lưu, xem, tìm, đánh dấu hoàn thành, xóa.
Đây là nơi bạn sẽ sửa nhiều nhất khi thêm/đổi cách quản lý ghi chú
(ví dụ thêm lệnh mới, đổi cú pháp /luu...) - không ảnh hưởng tới
phần voice (voice.py), chat AI (chat.py), hay xử lý nút bấm (callbacks.py).

Lưu ý: xử lý nút bấm xác nhận xóa (Đồng ý/Hủy) nằm ở callbacks.py,
vì đó là phản hồi cho callback_query chứ không phải tin nhắn văn bản.
"""

import telegram_client
import db_service
from . import helpers


async def handle_start_command(chat_id: int):
    await telegram_client.send_message(
        chat_id,
        "Xin chào! Mình là trợ lý AI + Second Brain của bạn.\n\n"
        "Bạn có thể nhắn tự nhiên:\n"
        "• \"Lưu Mua sữa vào chiều mai\"\n"
        "• \"Xóa 3\" hoặc \"Xóa mua sữa\" (mình sẽ hỏi xác nhận trước)\n"
        "• Trò chuyện bình thường - nếu câu trả lời hữu ích, bấm nút 💾 để lưu lại\n"
        "• Gửi voice message - mình sẽ nghe và hiểu như gõ chữ vậy\n\n"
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

    category, content = helpers.parse_category(raw_content)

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
    lines.extend(helpers.format_note_line(note) for note in notes)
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
    keyboard = [[{"text": helpers.note_button_label(note), "callback_data": f"view_note:{note['id']}"}] for note in notes]

    await telegram_client.send_message_with_keyboard(
        chat_id,
        f"🔍 Tìm thấy {len(notes)} ghi chú khớp '{keyword}'. Bấm để xem chi tiết:",
        keyboard
    )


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
            f"Bạn có chắc muốn xóa ghi chú này không?\n{helpers.format_note_line(note)}",
            helpers.delete_confirm_keyboard(note_id)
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
            f"Bạn có chắc muốn xóa ghi chú này không?\n{helpers.format_note_line(note)}",
            helpers.delete_confirm_keyboard(note["id"])
        )
        return

    # Nhiều kết quả khớp - liệt kê, để người dùng chỉ định rõ id
    lines = [f"Có {len(notes)} ghi chú khớp với '{keyword}'. Hãy nhắn 'Xóa #<id>' để xóa đúng cái bạn muốn:"]
    lines.extend(helpers.format_note_line(note) for note in notes)
    await telegram_client.send_message(chat_id, "\n".join(lines))