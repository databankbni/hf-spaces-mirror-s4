# ARS Nepal Backend - Docker Deployment
# Single backend for both local dev and Hugging Face Spaces
# Build: docker build -t ars-backend .
# Run:   docker run -p 7860:7860 ars-backend

FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    libmagic1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY config/ ./config/
COPY models/ ./models/
COPY routes/ ./routes/
COPY services/ ./services/
COPY utils/ ./utils/
COPY middleware/ ./middleware/
COPY jobs/ ./jobs/
COPY recommendation/ ./recommendation/
COPY migrations/ ./migrations/
COPY tests/ ./tests/
COPY app.py .
COPY config.py .
COPY __init__.py .
COPY wsgi.py .
COPY pyproject.toml .
COPY startup.sh .

# Make startup script executable
RUN chmod +x startup.sh

# HF Spaces uses port 7860 (overridable via env)
ENV PORT=7860
ENV HOST=0.0.0.0
ENV FLASK_ENV=production
ENV SKIP_ENV_VALIDATION=1

EXPOSE 7860

# Run with startup script that:
# 1. Generates .env from HF Space secrets → picked up by load_dotenv()
# 2. Runs database migrations (idempotent)
# 3. Starts gunicorn with security middleware, rate limiting, and token blacklist
CMD ["./startup.sh"]
