"""
handlers/state.py
==================
State tạm dùng chung giữa chat.py (ghi) và callbacks.py (đọc/xóa).
Tách riêng file này để 2 module đó không cần import lẫn nhau (tránh phụ thuộc vòng).

Lưu ý: đây là RAM tạm thời, mất khi Space restart - chấp nhận được vì
chỉ cần tồn tại trong thời gian ngắn (từ lúc AI trả lời tới lúc người dùng bấm nút Lưu).
"""

# key: mã ngắn (uuid) -> nội dung AI đã trả lời, chờ người dùng bấm nút "💾 Lưu"
pending_ai_replies = {}