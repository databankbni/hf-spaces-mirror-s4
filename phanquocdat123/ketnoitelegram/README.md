---
title: Telegram Bot Webhook
emoji: 🤖
colorFrom: blue
colorTo: green
sdk: docker
pinned: false
---

# Telegram Bot Webhook trên Hugging Face Space

Bot FastAPI nhận webhook trực tiếp từ Telegram, không qua Apps Script relay.

## Cấu hình

1. Vào **Settings** của Space này → **Variables and secrets**
2. Thêm secret: `TELEGRAM_BOT_TOKEN` = token bot của bạn

## Sau khi deploy xong

Space sẽ có URL dạng: `https://<username>-<space-name>.hf.space`

### Bước 1: Set webhook (chỉ cần chạy 1 lần)

Mở trình duyệt, dán link sau (thay `<space-url>` bằng URL Space thật của bạn):

```
https://<space-url>/set_webhook?url=https://<space-url>/webhook
```

Kết quả trả về phải có `"ok": true`.

### Bước 2: Kiểm tra webhook đã đúng chưa

```
https://<space-url>/webhook_info
```

Xem `url` có khớp đúng `/webhook` của Space này không, và không có `last_error_message`.

### Bước 3: Test

Gửi tin nhắn cho bot trên Telegram, bot sẽ trả lời "Đã nhận: <nội dung>".
Xem log trực tiếp trong tab **Logs** của Space để debug.

## Xóa webhook (nếu cần quay lại polling)

```
https://<space-url>/delete_webhook
```