# Hugging Face Spaces (Docker SDK) runs this. HF expects the app on port 7860.
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# HF Spaces routes traffic to port 7860.
EXPOSE 7860

# Start the SPM control server.
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "7860"]
