# ARS Nepal Backend - Hugging Face Spaces Deployment
# Uses the backend/Dockerfile for the actual build

FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    libmagic1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copy backend requirements first for caching
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy entire backend
COPY backend/config/ ./config/
COPY backend/models/ ./models/
COPY backend/routes/ ./routes/
COPY backend/services/ ./services/
COPY backend/utils/ ./utils/
COPY backend/middleware/ ./middleware/
COPY backend/jobs/ ./jobs/
COPY backend/recommendation/ ./recommendation/
COPY backend/migrations/ ./migrations/
COPY backend/tests/ ./tests/
COPY backend/app.py .
COPY backend/config.py .
COPY backend/__init__.py .
COPY backend/wsgi.py .
COPY backend/pyproject.toml .
COPY backend/startup.sh .

# Make startup script executable
RUN chmod +x startup.sh

# HF Spaces uses port 7860
ENV PORT=7860
ENV HOST=0.0.0.0
ENV FLASK_ENV=production
ENV SKIP_ENV_VALIDATION=1

EXPOSE 7860

CMD ["./startup.sh"]
