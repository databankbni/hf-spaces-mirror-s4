---
title: ARS Nepal Backend
emoji: 🎬
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 7860
---

# ARS Nepal Backend

Deployed on Hugging Face Spaces.

## Environment Secrets Required

Set these in Space Settings → Repository Secrets:

- `SECRET_KEY`
- `JWT_SECRET_KEY`
- `SUPABASE_URL`
- `SUPABASE_KEY`
- `SUPABASE_SERVICE_KEY`
- `R2_ACCOUNT_ID`
- `R2_ACCESS_KEY`
- `R2_SECRET_KEY`
- `R2_BUCKET_NAME`
- `R2_ENDPOINT`
- `R2_PUBLIC_URL`
- `RESEND_API_KEY` (or SMTP_EMAIL + SMTP_APP_PASSWORD)
- `GOOGLE_CLIENT_ID`

## API Endpoints

- `GET /api/health` - Health check
- `GET /` - Admin panel or API info
- All routes under `/api/*`
