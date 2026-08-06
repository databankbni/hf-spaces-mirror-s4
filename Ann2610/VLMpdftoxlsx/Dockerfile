# Dockerfile RIÊNG cho Hugging Face Spaces (SDK: Docker) — đặt ở gốc repo vì
# HF mặc định tìm Dockerfile tại đây. Nội dung giống webapp/Dockerfile
# (dùng cho Oracle Cloud/VPS), chỉ khác cổng: HF Spaces mặc định expose cổng
# 7860. Nếu deploy Oracle Cloud/VPS, dùng webapp/Dockerfile qua
# deploy/docker-compose.yml, KHÔNG dùng file này.
#
# tesseract-ocr + tesseract-ocr-vie: pipeline_v3 (đang dùng, xem webapp/app.py)
# gọi thẳng binary "tesseract -l vie+eng" qua subprocess (không phải thư viện
# pip) để OCR chữ IN trước khi cần đến VLM — KHÔNG cài 2 gói này thì mọi
# trang sẽ rơi vào nhánh "OCR thất bại", pipeline vẫn chạy nhưng gọi VLM cho
# MỌI trang thay vì chỉ ~5-8 lượt/hồ sơ như thiết kế.
#
# Stage "extractor": thư mục nguồn "codex đề xuất" có dấu + khoảng trắng —
# buildkit của HF từng lỗi parse ("unexpected end of statement while looking
# for matching double-quote") khi COPY thẳng path đó theo cú pháp Dockerfile.
# Né bằng cách copy nguyên repo vào stage tạm rồi dùng RUN cp với glob shell
# ("codex*/pipeline_v3") — bash xử lý Unicode/khoảng trắng ổn định hơn nhiều
# so với lexer của Dockerfile. Stage cuối chỉ COPY --from=extractor các file
# đã được chuẩn hoá tên (không dấu, không khoảng trắng), nên không lặp lại lỗi.
FROM python:3.11-slim AS extractor
WORKDIR /src
COPY . .
RUN mkdir -p /out/pipeline_v3 /out/webapp \
    && cp -r /src/codex*/pipeline_v3/. /out/pipeline_v3/ \
    && cp -r /src/webapp/. /out/webapp/

FROM python:3.11-slim
ARG BUILD_COMMIT=unknown

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    tesseract-ocr \
    tesseract-ocr-vie \
    && rm -rf /var/lib/apt/lists/*

COPY --from=extractor /out/webapp/requirements.txt /app/webapp/requirements.txt
RUN pip install --no-cache-dir -r /app/webapp/requirements.txt

COPY --from=extractor /out/pipeline_v3 /app/pipeline_v3
COPY --from=extractor /out/webapp /app/webapp

WORKDIR /app/webapp
ENV JOBS_DIR=/app/webapp/jobs
ENV TEMPLATE_PATH=/app/webapp/template/Template.xlsx
ENV MAX_PDF_WORKERS=1
ENV VLM_MAX_CONCURRENT=2
ENV VLM_RETRIES=1
ENV PV3_DEADLINE_SEC=420
ENV PV3_COMPLETENESS=0
ENV BUILD_COMMIT=${BUILD_COMMIT}

EXPOSE 7860
# Lưu ý: KHÔNG có ổ đĩa bền trên HF Spaces free -> thư mục jobs/ (PDF/Excel
# tạm) sẽ mất mỗi lần Space khởi động lại — khớp sẵn thiết kế "xoá sau khi
# tải về" nên không phải vấn đề, trừ khi Space restart đúng lúc có job dở.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860", "--workers", "1"]
