# Algory Blue — Hugging Face Docker Space.
# FastAPI + the genetic strategy-factory engine, served on HF's port 7860.
FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Media tools for YouTube/Instagram/web ingestion in the Builder (link mode).
# yt-dlp comes from pip, not the nightly standalone binary: the nightly bundles
# its own interpreter and TLS stack, and that build fails the YouTube handshake
# through our residential proxy with SSL UNEXPECTED_EOF while the pip release
# succeeds through the same proxy with the same flags. Pinned deliberately —
# tracking nightly means a build that works today can break with no change here.
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .

# HF serves on 7860. The engine auto-starts a campaign on import of backend.main:app.
EXPOSE 7860
WORKDIR /app/backend
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]
