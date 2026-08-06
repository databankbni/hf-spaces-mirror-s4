FROM python:3.11-slim

WORKDIR /app

# libgl/mupdf cần vài thư viện hệ thống để render PDF
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY webapp/requirements.txt /app/webapp/requirements.txt
RUN pip install --no-cache-dir -r /app/webapp/requirements.txt

COPY dossier_pipeline_v2 /app/dossier_pipeline_v2
COPY webapp /app/webapp

WORKDIR /app/webapp
ENV JOBS_DIR=/app/webapp/jobs
ENV TEMPLATE_PATH=/app/webapp/template/Template.xlsx

EXPOSE 8000
# QUAN TRỌNG: giữ đúng 1 worker process (xem giải thích trong app.py) —
# RateLimiter chặn lỗi 429 là in-process, tăng --workers sẽ làm mất tác dụng.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
