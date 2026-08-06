#!/bin/bash

echo "Starting OpenClaw gateway..."

# Configure OpenClaw
openclaw config set gateway.mode local || true
openclaw config set agents.defaults.model moonshot/kimi-k2.6 || true

# Install Kimi Claw using the official installer
if ! openclaw plugins list 2>/dev/null | grep -q "kimi-claw"; then
    echo "Installing Kimi Claw..."
    curl -fsSL https://cdn.kimi.com/kimi-claw/claw-install.sh -o /tmp/kimi-install.sh
    chmod +x /tmp/kimi-install.sh
    bash /tmp/kimi-install.sh --bot-token km_b_prod_wIbRjzCeM4KFgxI10Thd8jTu2TDUY2Kx || true
    rm -f /tmp/kimi-install.sh
fi

# Enable Kimi Claw
openclaw plugins enable kimi-claw || true

# Start gateway in foreground (required for containers)
openclaw gateway &
GATEWAY_PID=$!

echo "OpenClaw gateway started (PID: $GATEWAY_PID)"

# Wait for gateway to be ready
sleep 5

# Start Telegram bot
echo "Starting Telegram bot..."
python bot.py &
BOT_PID=$!

echo "Telegram bot started (PID: $BOT_PID)"

# Keep both processes running
wait $BOT_PID $GATEWAY_PID
