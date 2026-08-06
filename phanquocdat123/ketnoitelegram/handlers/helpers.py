"""
handlers/helpers.py
====================
Các hàm tiện ích dùng chung cho nhiều file khác trong package handlers/:
parse [category], format hiển thị ghi chú, tạo bàn phím xác nhận xóa.

Đây là nơi CHỈ chứa hàm thuần túy (không gọi Telegram/DB), nên rất an toàn
để sửa mà không lo ảnh hưởng logic nghiệp vụ ở nơi khác.
"""

import re

# [category] ở đầu chuỗi, ví dụ: "[công việc] Họp lúc 3h"
CATEGORY_PATTERN = re.compile(r"^\[([^\]]+)\]\s*(.*)$", re.DOTALL)

# Nhận diện câu tự nhiên bắt đầu bằng "lưu"/"ghi nhớ"/"xóa" (không phân biệt hoa thường)
SAVE_NATURAL_PATTERN = re.compile(r"^(lưu|ghi nhớ)\s+(.+)$", re.IGNORECASE | re.DOTALL)
DELETE_NATURAL_PATTERN = re.compile(r"^(xóa|xoá)\s+(.+)$", re.IGNORECASE | re.DOTALL)


def parse_category(text: str):
    """Trả về (category, content_còn_lại). Nếu không có [category], trả về ('general', text)."""
    match = CATEGORY_PATTERN.match(text.strip())
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return "general", text.strip()


def format_note_line(note: dict) -> str:
    """1 dòng ngắn gọn thể hiện 1 ghi chú, dùng trong danh sách."""
    status_icon = "✅" if note.get("is_done") else ("📌" if note.get("note_type") == "task" else "📝")
    category = note.get("category", "general")
    return f"{status_icon} #{note['id']} [{category}]: {note['content']}"


def note_button_label(note: dict) -> str:
    """Nhãn ngắn gọn cho nút bấm (Telegram giới hạn độ dài, nên cắt bớt nội dung)."""
    status_icon = "✅" if note.get("is_done") else ("📌" if note.get("note_type") == "task" else "📝")
    content = note["content"]
    if len(content) > 35:
        content = content[:35] + "…"
    return f"{status_icon} #{note['id']}: {content}"


def note_detail_text(note: dict) -> str:
    """Nội dung chi tiết đầy đủ của 1 ghi chú, dùng khi bấm xem chi tiết."""
    return (
        f"{format_note_line(note)}\n\n"
        f"🗂 Category: {note.get('category', 'general')}\n"
        f"🕒 Tạo lúc: {note['created_at']}\n"
        f"🔄 Cập nhật: {note['updated_at']}"
    )


def delete_confirm_keyboard(note_id: int):
    """Bàn phím 2 nút Đồng ý/Hủy khi hỏi xác nhận xóa."""
    return [[
        {"text": "✅ Đồng ý xóa", "callback_data": f"del_yes:{note_id}"},
        {"text": "❌ Hủy", "callback_data": f"del_no:{note_id}"},
    ]]