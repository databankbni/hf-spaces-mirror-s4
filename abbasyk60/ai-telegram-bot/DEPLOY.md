# OpenClaw Telegram Bot - VPS Setup

## One-Click Install (Recommended)

SSH into your Ubuntu VPS and run:

```bash
# Download and run setup
git clone https://huggingface.co/spaces/abbasyk60/ai-telegram-bot /opt/openclaw
cd /opt/openclaw

# Create your config file
cat > .env << 'EOF'
OPENROUTER_API_KEY=your_key_here
TELEGRAM_BOT_TOKEN=your_token_here
CLOUDFLARE_PROXY_URL=https://tg-proxy.zartaj.xyz
BASE_URL=http://localhost:7860
EOF

# Edit with your actual keys
nano .env

# Build and run
docker build -t openclaw .
docker run -d --name openclaw --restart unless-stopped -p 7860:7860 --env-file .env -v /opt/openclaw-data:/app/data openclaw
```

## Or Use Docker Compose

```bash
git clone https://huggingface.co/spaces/abbasyk60/ai-telegram-bot /opt/openclaw
cd /opt/openclaw
nano .env  # Add your keys
docker-compose up -d
```

## Quick Deploy Script

```bash
bash quick-deploy.sh
```

## Management Commands

```bash
# View logs
docker logs -f openclaw

# Restart
docker restart openclaw

# Stop
docker stop openclaw

# Start
docker start openclaw

# Update
cd /opt/openclaw && git pull && docker build -t openclaw . && docker restart openclaw

# Check status
curl http://localhost:7860
```

## Required API Keys

| Key | Where to get |
|---|---|
| OPENROUTER_API_KEY | https://openrouter.ai/keys |
| TELEGRAM_BOT_TOKEN | @BotFather on Telegram |
| CLOUDFLARE_PROXY_URL | Already configured: https://tg-proxy.zartaj.xyz |

## Backup & Restore

```bash
# Create backup
docker exec openclaw python3 /app/backup.py

# Restore backup
docker exec openclaw python3 /app/restore.py /app/backup/backup_name.tar.gz
```

## Firewall (if needed)

```bash
# Allow HTTP
ufw allow 7860/tcp
ufw enable
```
