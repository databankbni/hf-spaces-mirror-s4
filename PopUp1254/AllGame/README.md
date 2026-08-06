---
title: AllGame
emoji: 🎮
colorFrom: blue
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
---

# AllGame — Portal เกมรวม

เว็บพอร์ทัลเดียวที่รวมมินิเกมหลายตัวไว้ใน Express server เดียว (deploy เป็น Hugging Face Space เดียว)

## เกมที่มีในพอร์ทัลนี้
- **TowerAttackRemaster** — mount ที่ `/tower`
- **MarketShop** — mount ที่ `/market`

## Routes
- `/` — หน้ารวมเกม (game selection portal)
- `/tower` — Tower Attack Remaster
- `/market` — Market Shop
- `/healthz` — health check

## รันแบบ local
```bash
npm install
npm start
```

เซิร์ฟเวอร์จะรันที่ port ที่กำหนดใน `process.env.PORT` (ค่าเริ่มต้น 7860)
