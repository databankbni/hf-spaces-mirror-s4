#!/bin/bash

# ============================================================
# ARS Nepal - Start Script
# ============================================================

echo "🎬 Starting ARS Nepal..."
echo ""

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

# Resolve script directory (works from anywhere)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ============================================================
# 📁 ENVIRONMENT SETUP
# ============================================================
echo -e "${YELLOW}1️⃣ Loading environment...${NC}"

export FLASK_ENV=${FLASK_ENV:-"development"}

ENV_FILE="${SCRIPT_DIR}/.env"
if [ -f "$ENV_FILE" ]; then
    echo -e "${GREEN}   ✅ Loading .env${NC}"
    while IFS= read -r line || [ -n "$line" ]; do
        [[ "$line" =~ ^#.*$ ]] && continue
        [[ -z "$line" ]] && continue
        export "$line" 2>/dev/null
    done < "$ENV_FILE"
else
    echo -e "${YELLOW}   ⚠️  No .env file found. Copy .env.example to .env${NC}"
fi

# ============================================================
# 🎯 IP DETECTION
# ============================================================
echo -e "${YELLOW}2️⃣ Detecting network...${NC}"

CURRENT_IP=$(hostname -I 2>/dev/null | awk '{print $1}')
IP_ADDR="${PREFERRED_IP:-${CURRENT_IP:-127.0.0.1}}"

if [ -z "$IP_ADDR" ] || [ "$IP_ADDR" = " " ]; then
    IP_ADDR="127.0.0.1"
    echo -e "${YELLOW}   ⚠️  WARNING: Could not detect IP address, falling back to 127.0.0.1${NC}"
else
    echo -e "${GREEN}   ✅ Using IP: ${IP_ADDR}${NC}"
fi

# ============================================================
# 🔧 CLEANUP
# ============================================================
echo -e "${YELLOW}3️⃣ Cleaning up existing processes...${NC}"
lsof -i :5000 2>/dev/null | grep python | awk '{print $2}' | xargs kill -9 2>/dev/null || true
sleep 1

# ============================================================
# 🚀 START BACKEND
# ============================================================
echo -e "${YELLOW}4️⃣ Starting Backend...${NC}"

BACKEND_HOST=${HOST:-"0.0.0.0"}
BACKEND_PORT=${PORT:-"5000"}
BACKEND_URL="http://${IP_ADDR}:${BACKEND_PORT}"
BACKEND_DIR="${SCRIPT_DIR}/backend"
ADMIN_DIR="${SCRIPT_DIR}/admin"

export FLASK_APP="app.py"
export PYTHONPATH="${BACKEND_DIR}:$PYTHONPATH"

echo -e "${BLUE}   Host: ${BACKEND_HOST}, Port: ${BACKEND_PORT}, Env: ${FLASK_ENV}${NC}"

if [ "$FLASK_ENV" = "production" ]; then
    echo -e "${GREEN}   🏭 Starting with Gunicorn${NC}"
    "${BACKEND_DIR}/venv/bin/gunicorn" \
        --bind "${BACKEND_HOST}:${BACKEND_PORT}" \
        --workers 4 \
        --threads 2 \
        --timeout 120 \
        --chdir "${BACKEND_DIR}" \
        app:app > /tmp/flask.log 2>&1 &
else
    echo -e "${GREEN}   🛠️  Starting Flask dev server${NC}"
    "${BACKEND_DIR}/venv/bin/python" "${BACKEND_DIR}/app.py" > /tmp/flask.log 2>&1 &
fi

sleep 5

if curl -s "http://localhost:${BACKEND_PORT}/api/health" > /dev/null 2>&1; then
    echo -e "${GREEN}   ✅ Backend running on ${BACKEND_URL}${NC}"
else
    echo -e "${RED}   ❌ Backend failed to start!${NC}"
    tail -10 /tmp/flask.log
fi

# ============================================================
# 📊 SUMMARY
# ============================================================
echo ""
echo -e "${GREEN}🎉 ARS Nepal Ready!${NC}"
echo ""
echo "   Environment: ${FLASK_ENV}"
echo "   Backend API: ${BACKEND_URL}"
echo "   Admin Panel: ${BACKEND_URL} (served from ${ADMIN_DIR})"
echo "   Health:      ${BACKEND_URL}/api/health"
echo ""
echo "   Press Ctrl+C to stop"
echo ""

# ============================================================
# 🛑 CLEANUP
# ============================================================
cleanup() {
    echo ""
    echo -e "${YELLOW}🛑 Stopping...${NC}"
    lsof -i :${BACKEND_PORT} 2>/dev/null | grep -E "(python|gunicorn)" | awk '{print $2}' | xargs kill -9 2>/dev/null || true
    echo -e "${GREEN}✅ Stopped${NC}"
}

trap cleanup EXIT INT TERM
wait
