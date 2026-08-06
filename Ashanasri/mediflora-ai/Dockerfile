# MediFlora AI - Hugging Face Spaces (Docker SDK) image
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    USE_TF=0 \
    TRANSFORMERS_NO_TF=1 \
    HF_HOME=/home/user/.cache/huggingface \
    PORT=7860 \
    GREEN_CURE_LLM_MODEL=meta-llama/llama-4-scout-17b-16e-instruct \
    GREEN_CURE_LLM_FALLBACK_MODEL=llama-3.3-70b-versatile \
    GREEN_CURE_REWRITE_MODEL=meta-llama/llama-4-scout-17b-16e-instruct \
    GREEN_CURE_USE_LLM_REWRITE=1 \
    GREEN_CURE_LLM_BASE_URL=https://api.groq.com/openai/v1 \
    GREEN_CURE_USE_LLM_FOR_INTERVIEW=1 \
    GREEN_CURE_USE_LLM_FOR_FINAL=1 \
    GREEN_CURE_MAX_NEW_TOKENS=900 \
    GREEN_CURE_TEMPERATURE=0.3 \
    GREEN_CURE_LLM_TIMEOUT=60 \
    GREEN_CURE_RETRIEVAL_K=4 \
    GREEN_CURE_CONTEXT_CHARS_PER_CHUNK=700 \
    GREEN_CURE_INDEX_DIR=./vector_store_local_v4 \
    GREEN_CURE_PROCESSED_DIR=./data/processed \
    GREEN_CURE_HF_OFFLINE=0
# GREEN_CURE_LLM_API_KEY is injected at runtime from the Space Secret.

# HF Spaces expects a non-root user with UID 1000.
RUN useradd -m -u 1000 user
WORKDIR /home/user/app

# ---- Python dependencies (CPU-only torch to keep the image small) ----
COPY --chown=user requirements-hf.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
        -r requirements-hf.txt

# ---- Pre-download the embedding model so it is baked into the image ----
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')"

# ---- Application code + data + vector store ----
COPY --chown=user src ./src
COPY --chown=user data ./data
COPY --chown=user vector_store_local_v4 ./vector_store_local_v4

USER user

# HF injects secrets as env vars at runtime (set GREEN_CURE_LLM_API_KEY as a
# Space Secret). Serve on 7860, the port HF Spaces exposes.
EXPOSE 7860
CMD ["sh", "-c", "uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
