import os

# --- ENV LOADER ---
def load_env():
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        print(f"[*] Found .env file at {env_path}, loading keys...")
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    if "=" in line:
                        key, val = line.split("=", 1)
                        # Strip spaces and single/double quotes
                        clean_key = key.strip()
                        clean_val = val.strip().strip("'\"")
                        os.environ[clean_key] = clean_val
                        print(f"[+] Loaded key: {clean_key} (length: {len(clean_val)})")
    else:
        print("[!] .env file not found. Relying on system environment variables.")

# Run loader
load_env()

def get_env_robust(key):
    # Try exact uppercase
    val = os.environ.get(key.upper())
    if val is not None:
        return val.strip().strip("'\"")
    # Try exact lowercase
    val = os.environ.get(key.lower())
    if val is not None:
        return val.strip().strip("'\"")
    # Case-insensitive search in all environment keys
    for k, v in os.environ.items():
        if k.upper() == key.upper():
            return v.strip().strip("'\"")
    return None

# --- TELEGRAM API CREDENTIALS ---
api_id_val = get_env_robust("API_ID")
API_HASH = get_env_robust("API_HASH")
BOT_TOKEN = get_env_robust("BOT_TOKEN")

if not api_id_val or not API_HASH or not BOT_TOKEN:
    missing = []
    if not api_id_val: missing.append("API_ID")
    if not API_HASH: missing.append("API_HASH")
    if not BOT_TOKEN: missing.append("BOT_TOKEN")
    raise ValueError(f"Configuration Error: Missing required environment variable(s): {', '.join(missing)}. Please set them in your .env file or Hugging Face Space secrets.")

try:
    API_ID = int(api_id_val)
except ValueError:
    raise ValueError(f"Configuration Error: API_ID must be a valid integer, got '{api_id_val}'. Please check your quotes and values.")

# --- BOT DIRECTORIES ---
DOWNLOADS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")
SESSION_NAME = "vision_course_session"
