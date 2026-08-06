FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir fastapi uvicorn requests

COPY . /app
WORKDIR /app
RUN chmod +x /app/start.sh

EXPOSE 7860

CMD ["/app/start.sh"]
