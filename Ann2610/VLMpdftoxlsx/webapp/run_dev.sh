#!/bin/bash
cd "$(dirname "$0")"
exec /Users/tranhien/3.PDFtoxlsx/.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000
