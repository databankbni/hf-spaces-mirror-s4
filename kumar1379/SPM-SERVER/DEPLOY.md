# SPM License / Control Server — Deploy Guide

## What this is
A small server the ONLINE version of the SPM app checks in with on startup.
You control every user by editing `users.json` (or calling the `/admin` endpoints).

## Files
- `server.py`        — the server app (FastAPI)
- `users.json`       — your control data (auto-created on first run; edit by hand)
- `master_files/`    — drop master Excel files here to distribute
- `requirements.txt` — dependencies

---

## 1. Test it locally first

```
cd "C:\Users\Admin\Documents\SPM_SERVER"
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000/  → should show {"service": "...", "status": "ok"}.
Test a check-in:
```
curl -X POST http://localhost:8000/checkin -H "content-type: application/json" -d "{\"hwid\":\"EXAMPLE-HWID-0000\"}"
```

---

## 2. Deploy free on Render.com

1. Put this folder in a GitHub repo (e.g. `spm-server`).
2. Go to https://render.com → sign up (free) → **New → Web Service**.
3. Connect the GitHub repo.
4. Settings:
   - **Environment:** Python 3
   - **Build command:** `pip install -r requirements.txt`
   - **Start command:** `uvicorn server:app --host 0.0.0.0 --port $PORT`
5. **Environment variables** → add `ADMIN_TOKEN` = a long random secret (this gates the /admin endpoints).
6. Deploy. Render gives you a public URL like `https://spm-server-xxxx.onrender.com`.
7. Put THAT URL into the app (the online version's SERVER_URL constant).

**Free-tier note:** the service sleeps after ~15 min idle and wakes on the next
request (~30s cold start). The app's check-in uses a generous timeout to handle this.

---

## 3. How you control users day-to-day

### Option A — hand-edit users.json, then redeploy / restart
Add an entry per device (HWID = the Device ID the user reads from their app):

```json
"AB12-CD34-EF56-GH78": {
  "allowed": true,
  "name": "Salem CLI",
  "expires": "",
  "thresholds": {},
  "master_version": null,
  "message": ""
}
```

- `allowed: false`  → disables that user (app refuses to open)
- `expires: "2026-12-31"` → app stops working after that date
- `thresholds: {...}` → per-user overrides of the admin values (merged over `_defaults`)
- `message: "..."` → popup shown to that user

### Option B — call the admin endpoints (no redeploy)
```
curl -X POST https://YOUR-URL/admin/disable/AB12-CD34-EF56-GH78 -H "x-admin-token: YOUR_ADMIN_TOKEN"
curl -X POST https://YOUR-URL/admin/enable/AB12-CD34-EF56-GH78  -H "x-admin-token: YOUR_ADMIN_TOKEN"
```

### Push new admin thresholds to everyone
Edit `_defaults.thresholds` in `users.json`. Next check-in, every app loads them.

### Push a new master file
1. Drop the new file in `master_files/` (e.g. `master_active.xlsx`).
2. Bump `_defaults.master_version` (e.g. 1 → 2).
3. Apps with an older version download the new file on next startup.

---

## Endpoints
- `POST /checkin`            {hwid, app_version} → allowed/thresholds/master info  (apps call this)
- `GET  /master/{filename}`  download a master file
- `GET  /admin/users`        (x-admin-token) list all users
- `POST /admin/set_user`     (x-admin-token) create/replace a user
- `POST /admin/disable/{hwid}` / `/admin/enable/{hwid}`  (x-admin-token)
