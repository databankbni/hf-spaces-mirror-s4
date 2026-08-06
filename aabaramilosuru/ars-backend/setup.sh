#!/bin/bash
# ARS Nepal - Quick Setup & Verification Script
# Run this to check everything is configured correctly

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🔍 ARS Nepal - Setup Verification"
echo "=================================="
echo ""

# 1. Check .env exists
echo -e "${YELLOW}1. Checking .env file...${NC}"
if [ -f "${SCRIPT_DIR}/.env" ]; then
    echo -e "${GREEN}   ✅ .env file exists${NC}"
    # Check critical vars
    source "${SCRIPT_DIR}/.env" 2>/dev/null
    [ -n "$SUPABASE_URL" ] && echo -e "${GREEN}   ✅ SUPABASE_URL set${NC}" || echo -e "${RED}   ❌ SUPABASE_URL missing${NC}"
    [ -n "$R2_ACCESS_KEY" ] && echo -e "${GREEN}   ✅ R2_ACCESS_KEY set${NC}" || echo -e "${RED}   ❌ R2_ACCESS_KEY missing${NC}"
    [ -n "$JWT_SECRET_KEY" ] && echo -e "${GREEN}   ✅ JWT_SECRET_KEY set${NC}" || echo -e "${RED}   ❌ JWT_SECRET_KEY missing${NC}"
else
    echo -e "${RED}   ❌ .env file missing! Copy .env.example to .env and fill in values${NC}"
fi
echo ""

# 2. Check Python venv
echo -e "${YELLOW}2. Checking Python environment...${NC}"
if [ -d "${SCRIPT_DIR}/backend/venv" ]; then
    echo -e "${GREEN}   ✅ Virtual environment exists${NC}"
else
    echo -e "${RED}   ❌ No venv found. Run: cd backend && python -m venv venv && source venv/bin/activate && pip install -r requirements.txt${NC}"
fi
echo ""

# 3. Check mobile env.json
echo -e "${YELLOW}3. Checking mobile app config...${NC}"
if [ -f "${SCRIPT_DIR}/mobile/env.json" ]; then
    API_URL=$(python3 -c "import json; print(json.load(open('${SCRIPT_DIR}/mobile/env.json')).get('API_BASE_URL',''))" 2>/dev/null)
    if echo "$API_URL" | grep -q "YOUR_SERVER_IP"; then
        echo -e "${RED}   ❌ mobile/env.json still has placeholder! Set your actual server IP${NC}"
        echo -e "${YELLOW}   Edit mobile/env.json → change YOUR_SERVER_IP to your computer's IP${NC}"
    else
        echo -e "${GREEN}   ✅ API_BASE_URL: $API_URL${NC}"
    fi
else
    echo -e "${RED}   ❌ mobile/env.json missing${NC}"
fi
echo ""

# 4. Check Flutter dependencies
echo -e "${YELLOW}4. Checking Flutter dependencies...${NC}"
if command -v flutter &> /dev/null; then
    echo -e "${GREEN}   ✅ Flutter found${NC}"
    echo -e "${YELLOW}   Running flutter pub get...${NC}"
    (cd "${SCRIPT_DIR}/mobile" && flutter pub get 2>&1 | tail -3)
else
    echo -e "${YELLOW}   ⚠️  Flutter not in PATH (needed for mobile app only)${NC}"
fi
echo ""

# 5. Try starting backend
echo -e "${YELLOW}5. Testing backend startup...${NC}"
if [ -f "${SCRIPT_DIR}/backend/venv/bin/python" ]; then
    RESULT=$(cd "${SCRIPT_DIR}/backend" && ./venv/bin/python -c "
import sys
sys.path.insert(0, '.')
try:
    from config import get_config
    print('config OK')
except Exception as e:
    print(f'config FAIL: {e}')
try:
    from routes.admin import admin_auth_bp
    print('admin routes OK')
except Exception as e:
    print(f'admin routes FAIL: {e}')
try:
    from routes.user import register_user_routes
    print('user routes OK')
except Exception as e:
    print(f'user routes FAIL: {e}')
" 2>&1)
    echo "$RESULT" | while read line; do
        if echo "$line" | grep -q "OK"; then
            echo -e "${GREEN}   ✅ $line${NC}"
        else
            echo -e "${RED}   ❌ $line${NC}"
        fi
    done
else
    echo -e "${YELLOW}   ⚠️  Skipping (no venv)${NC}"
fi
echo ""

echo "=================================="
echo "📋 To run the app:"
echo "   1. Edit .env with your Supabase + R2 credentials"
echo "   2. Edit mobile/env.json with your server IP"
echo "   3. Run: ./run.sh"
echo "   4. In another terminal: cd mobile && flutter run"
echo ""
