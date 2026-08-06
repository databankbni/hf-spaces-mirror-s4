---
title: Rate Intelligence API
emoji: 💲
colorFrom: red
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# Rate Intelligence API — HuggingFace Space (backup)

Production FastAPI wrapper for `PriceModelV2`. Port **7860**.

## Endpoints

- `GET  /health` — `{"status":"ok", "host_role":"hf_backup", ...}`
- `POST /api/quote` — CRM quote body (returns 422 for inop/enclosed)

## Environment

| Host | OSRM_URL |
|------|----------|
| Oracle VM (primary) | `http://osrm-server:5000/route/v1/driving/...` (major-roads) |
| HF Space (backup) | unset → public `router.project-osrm.org` + haversine fallback |

Short urban hauls (<50 mi) may report different mileage between hosts — expected failover behavior.
