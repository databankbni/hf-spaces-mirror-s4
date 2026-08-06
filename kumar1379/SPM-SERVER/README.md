---
title: SPM Control Server
emoji: 🚂
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# SPM License / Control Server

Backend for the ONLINE version of the SPM Analysis app. The app checks in on
startup; this server returns whether the device is allowed, plus pushed admin
thresholds and master-file version. See `DEPLOY.md` for control instructions.

Endpoints: `POST /checkin`, `GET /master/{file}`, `GET/POST /admin/*` (token-gated).
