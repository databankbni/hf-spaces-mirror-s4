"""
handlers/voice.py
==================
Xử lý voice/audio message: tải file (qua Apps Script relay) -> nhận diện
giọng nói bằng Gemini -> chuyển kết quả qua router để xử lý y hệt như
nếu người dùng gõ đúng văn bản đó (lưu/xóa/chat...).

Sửa file này khi muốn đổi cách xử lý âm thanh (ví dụ đổi engine STT),
không ảnh hưởng tới phần lệnh ghi chú hay chat AI.
"""

import telegram_client
import ai_service


async def handle_voice_message(chat_id: int, message: dict, process_text_message_fn):
    """
    process_text_message_fn: hàm router.process_text_message được truyền vào
    (tránh import vòng giữa voice.py và router.py).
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
    await process_text_message_fn(chat_id, transcribed_text)