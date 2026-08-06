import os, json, shutil, datetime
from pathlib import Path

WS_DIR = Path("/app/data")
BACKUP_DIR = Path("/app/backup")
BACKUP_DIR.mkdir(exist_ok=True)

def create_backup():
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = f"openclaw_backup_{timestamp}"
    backup_path = BACKUP_DIR / backup_name
    backup_path.mkdir(exist_ok=True)
    
    files_to_backup = [
        "connections.json",
        "alerts.json",
        "installed_plugins.json",
        ".model",
    ]
    
    dirs_to_backup = [
        "memory",
        "workspace",
        "user_memory",
        "user_tasks",
        "user_skills",
        "plugins",
        "workspace_files",
    ]
    
    for f in files_to_backup:
        src = WS_DIR / f
        if src.exists():
            shutil.copy2(src, backup_path / f)
    
    for d in dirs_to_backup:
        src = WS_DIR / d
        if src.exists():
            shutil.copytree(src, backup_path / d, dirs_exist_ok=True)
    
    config = {
        "backup_time": timestamp,
        "models": {
            "nemotron-120b": "nvidia/nemotron-3-super-120b-a12b:free",
            "gpt-oss-120b": "openai/gpt-oss-120b:free",
            "qwen3-coder": "qwen/qwen3-coder:free",
            "nemotron-ultra": "nvidia/nemotron-3-ultra-550b-a55b:free",
            "llama-3.3-70b": "meta-llama/llama-3.3-70b-instruct:free",
            "gemma-4-31b": "google/gemma-4-31b-it:free",
            "hermes-405b": "nousresearch/hermes-3-llama-3.1-405b:free",
        },
        "secrets_needed": [
            "OPENROUTER_API_KEY",
            "TELEGRAM_BOT_TOKEN",
            "CLOUDFLARE_PROXY_URL",
        ],
    }
    
    with open(backup_path / "config.json", "w") as f:
        json.dump(config, f, indent=2)
    
    readme = f"""# OpenClaw Telegram Bot Backup
Created: {timestamp}

## Restore Instructions

### On New VPS:
1. Install Docker: `curl -fsSL https://get.docker.com | sh`
2. Clone the bot: `git clone https://huggingface.co/spaces/abbasyk60/ai-telegram-bot`
3. Copy backup files to the bot directory
4. Set environment variables:
   ```
   export OPENROUTER_API_KEY=your_key
   export TELEGRAM_BOT_TOKEN=your_token
   export CLOUDFLARE_PROXY_URL=your_proxy_url
   ```
5. Build and run: `docker build -t openclaw . && docker run -d -p 7860:7860 openclaw`

### On HF Space:
1. Go to https://huggingface.co/spaces/abbasyk60/ai-telegram-bot
2. Settings → Secrets → Add:
   - OPENROUTER_API_KEY
   - TELEGRAM_BOT_TOKEN
   - CLOUDFLARE_PROXY_URL
3. The Space will auto-rebuild

## Files Included
- connections.json — GitHub and service connections
- alerts.json — Price alerts
- installed_plugins.json — Installed plugins
- .model — Selected AI model
- memory/ — Chat history
- user_memory/ — Persistent memory
- user_tasks/ — Task lists
- user_skills/ — Learned skills
- plugins/ — Custom plugins
- workspace_files/ — File workspace
"""
    
    with open(backup_path / "README.md", "w") as f:
        f.write(readme)
    
    archive_name = f"/app/backup/{backup_name}.tar.gz"
    shutil.make_archive(f"/app/backup/{backup_name}", "gztar", backup_path)
    
    return archive_name, backup_name

if __name__ == "__main__":
    archive, name = create_backup()
    print(f"Backup created: {archive}")
    print(f"Backup name: {name}")
