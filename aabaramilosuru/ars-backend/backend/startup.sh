#!/bin/bash
# ARS Nepal Backend - HF Spaces Startup Script
# Generates .env from environment variables (HF Space Secrets) at runtime
# so the app's load_dotenv() picks them up properly.

set -e

# ── Generate .env from runtime environment ──────────────────────────────
# Only write vars that are actually set — skip empty ones.

ENV_FILE="/app/.env"

cat > "$ENV_FILE" << 'ENVEOF'
# ── Auto-generated from HF Space secrets ─────────────────────────────────
ENVEOF

# Core
if [ -n "$SECRET_KEY" ]; then echo "SECRET_KEY=$SECRET_KEY" >> "$ENV_FILE"; fi
if [ -n "$JWT_SECRET_KEY" ]; then echo "JWT_SECRET_KEY=$JWT_SECRET_KEY" >> "$ENV_FILE"; fi

# Supabase
if [ -n "$SUPABASE_URL" ]; then echo "SUPABASE_URL=$SUPABASE_URL" >> "$ENV_FILE"; fi
if [ -n "$SUPABASE_KEY" ]; then echo "SUPABASE_KEY=$SUPABASE_KEY" >> "$ENV_FILE"; fi
if [ -n "$SUPABASE_SERVICE_KEY" ]; then echo "SUPABASE_SERVICE_KEY=$SUPABASE_SERVICE_KEY" >> "$ENV_FILE"; fi

# Cloudflare R2
if [ -n "$R2_ACCOUNT_ID" ]; then echo "R2_ACCOUNT_ID=$R2_ACCOUNT_ID" >> "$ENV_FILE"; fi
if [ -n "$R2_ACCESS_KEY" ]; then echo "R2_ACCESS_KEY=$R2_ACCESS_KEY" >> "$ENV_FILE"; fi
if [ -n "$R2_SECRET_KEY" ]; then echo "R2_SECRET_KEY=$R2_SECRET_KEY" >> "$ENV_FILE"; fi
if [ -n "$R2_BUCKET_NAME" ]; then echo "R2_BUCKET_NAME=${R2_BUCKET_NAME:-ars}" >> "$ENV_FILE"; fi
if [ -n "$R2_ENDPOINT" ]; then echo "R2_ENDPOINT=$R2_ENDPOINT" >> "$ENV_FILE"; fi
if [ -n "$R2_PUBLIC_URL" ]; then echo "R2_PUBLIC_URL=$R2_PUBLIC_URL" >> "$ENV_FILE"; fi

# OTP / Email (Resend) — from HF Space Variables and Secrets
if [ -n "$RESEND_API_KEY" ]; then echo "RESEND_API_KEY=$RESEND_API_KEY" >> "$ENV_FILE"; fi
if [ -n "$RESEND_FROM_EMAIL" ]; then echo "RESEND_FROM_EMAIL=$RESEND_FROM_EMAIL" >> "$ENV_FILE"; fi

# Google
if [ -n "$GOOGLE_CLIENT_ID" ]; then echo "GOOGLE_CLIENT_ID=$GOOGLE_CLIENT_ID" >> "$ENV_FILE"; fi

# AI
if [ -n "$AI_BASE_URL" ]; then echo "AI_BASE_URL=$AI_BASE_URL" >> "$ENV_FILE"; fi
if [ -n "$AI_API_KEY" ]; then echo "AI_API_KEY=$AI_API_KEY" >> "$ENV_FILE"; fi
if [ -n "$AI_MODEL" ]; then echo "AI_MODEL=${AI_MODEL:-deepseek-v3.2}" >> "$ENV_FILE"; fi

# Recommendation
if [ -n "$RECOMMEND_REDIS_HOST" ]; then echo "RECOMMEND_REDIS_HOST=$RECOMMEND_REDIS_HOST" >> "$ENV_FILE"; fi
if [ -n "$RECOMMEND_REDIS_PORT" ]; then echo "RECOMMEND_REDIS_PORT=${RECOMMEND_REDIS_PORT:-6379}" >> "$ENV_FILE"; fi
if [ -n "$RECOMMEND_REDIS_PASSWORD" ]; then echo "RECOMMEND_REDIS_PASSWORD=$RECOMMEND_REDIS_PASSWORD" >> "$ENV_FILE"; fi

# Deployment
if [ -n "$PORT" ]; then echo "PORT=$PORT" >> "$ENV_FILE"; fi
if [ -n "$HOST" ]; then echo "HOST=$HOST" >> "$ENV_FILE"; fi
if [ -n "$FLASK_ENV" ]; then echo "FLASK_ENV=$FLASK_ENV" >> "$ENV_FILE"; fi
if [ -n "$SKIP_ENV_VALIDATION" ]; then echo "SKIP_ENV_VALIDATION=$SKIP_ENV_VALIDATION" >> "$ENV_FILE"; fi

echo "✓ .env generated at $ENV_FILE"

# ── Start gunicorn ───────────────────────────────────────────────────────
echo "Starting ARS Nepal backend on port ${PORT:-7860}..."
exec gunicorn \
    --bind "0.0.0.0:${PORT:-7860}" \
    --workers 2 \
    --threads 4 \
    --timeout 120 \
    --access-logfile - \
    --error-logfile - \
    wsgi:app
