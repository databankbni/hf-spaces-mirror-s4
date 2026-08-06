FROM python:3.11-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql postgresql-contrib curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL https://github.com/qdrant/qdrant/releases/download/v1.12.5/qdrant-x86_64-unknown-linux-gnu.tar.gz \
    | tar xz -C /usr/local/bin qdrant

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN chmod +x start.sh

ENV DATABASE_URL=postgresql+asyncpg://lifestylo:lifestylo@127.0.0.1:5432/lifestylo \
    QDRANT_URL=http://127.0.0.1:6333

EXPOSE 7860

CMD ["./start.sh"]
