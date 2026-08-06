import os

# ============================================
# TELEGRAM
# ============================================
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
APPS_SCRIPT_RELAY_URL = os.environ.get("APPS_SCRIPT_RELAY_URL", "")

# ============================================
# GEMINI
# ============================================
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"

# ============================================
# LƯU TRỮ BỀN VỮNG (SQLite + HF Dataset Hub)
# ============================================
#   HF_TOKEN         : Access Token (quyền Write) - https://huggingface.co/settings/tokens
#   HF_DATASET_REPO  : tên dataset, dạng "username/ten-dataset"
HF_TOKEN = os.environ.get("HF_TOKEN", "")
HF_DATASET_REPO = os.environ.get("HF_DATASET_REPO", "")

# ============================================
# HÀNH VI CHUNG
# ============================================
MAX_HISTORY_TURNS = 10  # số lượt hội thoại gần nhất giữ lại mỗi chat