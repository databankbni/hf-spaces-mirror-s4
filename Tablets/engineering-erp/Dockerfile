FROM python:3.11-slim AS builder

ARG GITHUB_REPO=Ahmed-Gaffer/ahmed-engineering-erp
ARG GITHUB_BRANCH=main
ARG CACHE_BUST=bda2e6049c7c
ARG CACHE_BUST=unknown

# Install git + node
RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl ca-certificates \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && rm -rf /var/lib/apt/lists/*

# Cache bust: force git clone to rerun when CACHE_BUST changes
RUN echo "Build: ${CACHE_BUST}"

# Clone from private GitHub repo using build-time secret
RUN --mount=type=secret,id=gh_token,mode=0444,required=true \
    git clone --depth 1 --branch ${GITHUB_BRANCH} \
    https://$(cat /run/secrets/gh_token)@github.com/${GITHUB_REPO}.git /app \
    && rm -rf /app/.git

# Build frontend
WORKDIR /app/frontend
RUN npm ci && npm run build

# Install Python dependencies
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Runtime stage — clean, no token anywhere
FROM python:3.11-slim

WORKDIR /app

COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY --from=builder /app /app

RUN mkdir -p /app/uploads

EXPOSE 7860
ENV SECRET_KEY=""
ENV PYTHONPATH=/app/backend
CMD ["sh", "-c", "if [ -z \"$SECRET_KEY\" ]; then export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))'); fi && cd /app/backend && python init_db.py && exec uvicorn app.main:app --host 0.0.0.0 --port 7860"]
