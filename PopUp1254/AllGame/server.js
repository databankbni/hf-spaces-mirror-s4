'use strict';
/**
 * server.js — AGamePortal entry point
 * ======================================
 * Express เดียว รวมทุกเกมไว้ใน process เดียว เพื่อ deploy เป็น Hugging Face Space เดียว
 *
 * Routes:
 *   /         -> หน้ารวมเกม (game selection portal)
 *   /tower/*  -> TowerAttackRemaster (Express app ที่ mount เข้ามา)
 *   /market/* -> MarketShop (Express app ที่ mount เข้ามา)
 *
 * วิธี mount เกมลูก:
 *   1. สร้าง http.Server ตัวเดียว ก่อน (เพื่อให้ทุก socket.io namespace ผูกกับเซิร์ฟเวอร์เดียวกัน)
 *   2. ตั้ง global.__X_BASE_PATH__ + global.__X_HTTP_SERVER__ ก่อน require() เกมนั้นๆ
 *   3. require() server.js ของเกม — มันจะ export { app } โดยไม่ listen() เอง (เพราะ require.main !== module)
 *   4. app.use(basePath, gameApp) เข้ากับ portal app หลัก
 */

const express = require('express');
const http = require('http');
const path = require('path');

const portalApp = express();
const server = http.createServer(portalApp);

portalApp.disable('x-powered-by');

// ── Health check (ใช้เช็ค Hugging Face Space ว่ารันอยู่ไหม) ──────────────────────
portalApp.get('/healthz', (_req, res) => {
    res.status(200).json({ ok: true, games: ['tower', 'market'] });
});

// ── Mount TowerAttackRemaster ที่ /tower ─────────────────────────────────────
global.__TOWER_BASE_PATH__ = '/tower';
global.__TOWER_HTTP_SERVER__ = server;
const towerModule = require('./TowerAttackRemaster/server.js');
portalApp.use('/tower', towerModule.app);

// ── Mount MarketShop ที่ /market ───────────────────────────────────────────
global.__MARKET_BASE_PATH__ = '/market';
global.__MARKET_HTTP_SERVER__ = server;
const marketModule = require('./MarketShop/server.js');
portalApp.use('/market', marketModule.app);

// ── Portal home page (หน้ารวมเกม — static จาก public/) ─────────────────────────
portalApp.use(express.static(path.join(__dirname, 'public'), {
    setHeaders(res, filePath) {
        if (/\.(?:html|js)$/i.test(filePath)) {
            res.setHeader('Cache-Control', 'no-cache, must-revalidate');
        }
    },
}));

const PORT = process.env.PORT || 7860; // Hugging Face uses 7860
server.listen(PORT, () => {
    console.log(`[Portal] Listening on ${PORT}`);
    console.log(`[Portal] Routes: /  /tower  /market  /healthz`);
});
