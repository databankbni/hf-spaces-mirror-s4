# ARS Nepal - TikTok Clone 🎬🇳🇵

> Complete TikTok-clone backend and admin panel for ARS Nepal

## 🚀 Quick Start

### Backend (Flask)
```bash
cd backend
pip install -r requirements.txt
python app.py
```
Server runs at `http://localhost:5000`

### Frontend (Admin Panel)
```bash
# Backend runs automatically serves frontend
# Go to http://localhost:5000
```

## 📱 APIs (70+ Endpoints)

### Auth
- `/api/auth/register` - Register
- `/api/auth/login` - Login
- `/api/auth/me` - Get current user

### Users
- `/api/users` - List users
- `/api/users/<id>/follow` - Follow user
- `/api/users/<id>/block` - Block user

### Videos
- `/api/videos` - Video feed
- `/api/videos/<id>/like` - Like
- `/api/videos/<id>/save` - Save

### ... and more!

## 🖥️ Admin Panel

Access at: `http://localhost:5000`

Login: `<set via env variables>`

## 🧠 HuggingFace AI

API Key: `<set via HF_SPACE_SECRETS>`
Username: `aabaramilosuru`

## 📦 Tech Stack

- Flask (Backend)
- Supabase (Database)
- HTML/CSS/JS (Frontend)
- HuggingFace (AI)

## 🌐 Hosting

### HuggingFace Spaces
```bash
# Push to HF
git push https://huggingface.co/spaces/aabaramilosuru/ars-nepal main
```

### Custom Domain
- Backend: `api.arsnepal.com`
- Admin: `admin.arsnepal.com`

## 📄 API Documentation

See `USER_APP_API.md` for complete API docs