# Use official Python lightweight image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV HOME=/home/user
ENV PATH=/home/user/.local/bin:$PATH

# Create a non-root user for Hugging Face security
RUN useradd -m -u 1000 user
USER user
WORKDIR $HOME/app

# Install system dependencies (as root)
USER root
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*
USER user

# Copy requirements and install python dependencies
# Note: We use --no-cache-dir to keep the image small
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy the model download script and run it
COPY --chown=user download_models.py .
RUN python download_models.py

# Copy the rest of the backend code
COPY --chown=user . .

# Hugging Face Spaces expects port 7860
EXPOSE 7860

# Command to run the application using uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]
