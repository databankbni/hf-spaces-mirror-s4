#!/bin/bash
# ===========================================================================
# Xentra PDF Service — Entrypoint
# ===========================================================================
# Validates required environment variables and starts the FastAPI app.
# ===========================================================================

set -e

cd /app

echo "==> Xentra PDF Service starting..."
echo "==> Python: $(python --version)"
echo "==> Working dir: $(pwd)"

# ── Validate critical environment variables ─────────────────────────────
missing=0

for var in BACKEND_URL REQUEST_SIGNING_SECRET WEBHOOK_SECRET BOT_WEBHOOK_URL PDF_SERVICE_SECRET; do
  if [ -z "${!var}" ]; then
    echo "WARNING: $var is not set"
    missing=1
  fi
done

if [ "$missing" -eq 1 ]; then
  echo ""
  echo "==> Some environment variables are missing. The service will start"
  echo "    but certain features may not work correctly."
  echo ""
fi

# ── Pre-warm pip cache / validate dependencies ──────────────────────────
echo "==> Validating Python dependencies..."
python -c "import fastapi, uvicorn, reportlab; print('All core dependencies OK')" 2>/dev/null || {
  echo "ERROR: Missing Python dependencies. Check requirements.txt."
  exit 1
}

# ── Test backend connectivity ──────────────────────────────────────────
if [ -n "$BACKEND_URL" ]; then
  echo "==> Testing backend connectivity..."
  # Fetch the health endpoint (unauthenticated, fast response)
  HEALTH_URL="${BACKEND_URL}health/"
  HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 5 --max-time 10 "$HEALTH_URL" 2>/dev/null || echo "000")
  if [ "$HTTP_CODE" = "200" ]; then
    echo "    ✅ Backend reachable (HTTP $HTTP_CODE)"
  elif [ "$HTTP_CODE" = "000" ]; then
    echo "    ⚠️  Backend unreachable (connection failed) at $HEALTH_URL"
    echo "    PDF generation will fail — backend must be reachable."
  else
    # Non-200 but reachable (e.g. 301 redirect, 403, 500) — server is alive
    echo "    ⚠️  Backend reachable but returned HTTP $HTTP_CODE at $HEALTH_URL"
  fi
else
  echo "WARNING: BACKEND_URL is not set — skipping backend connectivity test"
fi

# ── Test bot webhook connectivity ──────────────────────────────────────
# The bot's /webhook/pdf-result only accepts POST, so GET returns 405.
# Any non-000 response means the bot is alive and reachable.
if [ -n "$BOT_WEBHOOK_URL" ]; then
  echo "==> Testing bot webhook connectivity..."
  HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" --connect-timeout 5 --max-time 10 "$BOT_WEBHOOK_URL" 2>/dev/null || echo "000")
  if [ "$HTTP_CODE" = "405" ]; then
    echo "    ✅ Bot webhook reachable (HTTP 405 — endpoint exists, POST-only as expected)"
  elif [ "$HTTP_CODE" = "200" ] || [ "$HTTP_CODE" = "404" ] || [ "$HTTP_CODE" = "401" ] || [ "$HTTP_CODE" = "403" ]; then
    echo "    ✅ Bot webhook reachable (HTTP $HTTP_CODE)"
  elif [ "$HTTP_CODE" = "000" ]; then
    echo "    ⚠️  Bot webhook unreachable at $BOT_WEBHOOK_URL"
    echo "    PDF result callbacks will fail."
  else
    echo "    ⚠️  Bot webhook reachable but unexpected response (HTTP $HTTP_CODE)"
  fi
else
  echo "WARNING: BOT_WEBHOOK_URL is not set — skipping bot connectivity test"
fi

echo ""

# ── Start the service ───────────────────────────────────────────────────
echo "==> Starting uvicorn on 0.0.0.0:7860..."
exec uvicorn app:app \
  --host 0.0.0.0 \
  --port 7860 \
  --workers 1 \
  --log-level info \
  --no-access-log
