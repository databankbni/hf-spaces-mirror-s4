#!/usr/bin/env bash
# ============================================================
#  TradeX Desktop launcher (macOS / Linux)
#  LOCAL_MODE (no login, unlimited) + YouTube links work (residential IP).
#  MT5 is Windows-only; on mac/linux the BROKER tab shows "unavailable",
#  everything else (builder, engine, backtests, Monte Carlo) works.
# ============================================================
set -e
cd "$(dirname "$0")"

echo "Installing dependencies (first run only)..."
python3 -m pip install -q -r requirements.txt
# MetaTrader5 is Windows-only — install it only there.
python3 - <<'PY' 2>/dev/null || true
import platform, subprocess, sys
if platform.system() == "Windows":
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "MetaTrader5"])
PY

if [ ! -f .env ]; then
  printf "LOCAL_MODE=1\nANTHROPIC_API_KEY=\n" > .env
  echo "Created .env — paste your Anthropic API key after ANTHROPIC_API_KEY= then re-run."
  exit 0
fi

( sleep 2 && (command -v open >/dev/null 2>&1 && open http://localhost:7860 || \
   (command -v xdg-open >/dev/null 2>&1 && xdg-open http://localhost:7860)) ) &
cd backend
exec python3 -m uvicorn main:app --host 127.0.0.1 --port 7860
