@echo off
REM ============================================================
REM  TradeX Desktop launcher (Windows)
REM  Runs the whole app locally: LOCAL_MODE (no login, unlimited),
REM  MT5 broker connection, and YouTube links work (residential IP).
REM ============================================================
cd /d "%~dp0"

echo Installing dependencies (first run only)...
python -m pip install -q -r requirements.txt
python -m pip install -q MetaTrader5

if not exist ".env" (
  echo LOCAL_MODE=1> .env
  echo ANTHROPIC_API_KEY=>> .env
  echo.
  echo  A .env file was just created. Open it, paste your Anthropic API key
  echo  after ANTHROPIC_API_KEY=  then run this launcher again.
  echo.
  pause
  exit /b
)

echo Starting TradeX on http://localhost:7860 ...
start "" http://localhost:7860
cd backend
python -m uvicorn main:app --host 127.0.0.1 --port 7860
