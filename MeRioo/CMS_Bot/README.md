---
title: Xentra PDF Service
emoji: 📄
colorFrom: indigo
colorTo: green
sdk: docker
pinned: false
---

# Xentra PDF Service

Microservice for rendering Xentra transcript and agreement PDFs.

Built with **FastAPI** + **ReportLab**, deployed as a Docker container on Hugging Face Spaces.

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check (returns service version & uptime) |
| `POST` | `/generate` | Generate a PDF (transcript or agreement) |

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `BACKEND_URL` | Yes | Xentra backend API base URL |
| `REQUEST_SIGNING_SECRET` | Yes | HMAC signing secret for backend auth |
| `WEBHOOK_SECRET` | Yes | Token sent as `X-Webhook-Token` header |
| `BOT_WEBHOOK_URL` | Yes | Callback URL to deliver generated PDFs to the bot |
| `PDF_SERVICE_SECRET` | Yes | Shared secret for callback authentication |
| `PDF_GENERATION_TIMEOUT` | No | Max seconds for PDF generation (default: 60) |
| `MAX_CONCURRENT_JOBS` | No | Max parallel PDF jobs (default: 2) |
| `LOGO_CACHE_TTL` | No | Logo cache TTL in seconds (default: 7200) |
