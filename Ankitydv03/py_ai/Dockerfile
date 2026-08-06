FROM python:3.10-slim

WORKDIR /app

# Install system dependencies for ChromaDB
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create persistent directories
RUN mkdir -p /tmp/platopy_chroma /tmp/platopy_feedback

# Set environment variables
ENV PORT=7860
ENV CHROMA_PERSIST_DIR=/tmp/platopy_chroma
ENV FEEDBACK_DIR=/tmp/platopy_feedback

# Expose port
EXPOSE 7860

# Run with gunicorn
CMD ["gunicorn", "--bind", "0.0.0.0:7860", "--timeout", "120", "--workers", "1", "ml_service:app"]