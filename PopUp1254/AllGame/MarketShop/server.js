'use strict';
/**
 * server.js — MarketShop entry point
 * =====================================
 * เหมือน pattern ของ TowerAttackRemaster/server.js: dual-mode
 *  - standalone: `node server.js` → listen() เอง
 *  - mounted: ถูก require จาก portal server.js (global.__MARKET_BASE_PATH__ / __MARKET_HTTP_SERVER__ ถูก set ก่อน)
 */

const express = require('express');
const http = require('http');
const { Server } = require('socket.io');
const path = require('path');

const { attachSocketHandlers } = require('./src/socketHandlers');

const BASE_PATH = global.__MARKET_BASE_PATH__ || '';
const SOCKET_PATH = `${BASE_PATH}/socket.io`;

const app = express();
const server = global.__MARKET_HTTP_SERVER__ || http.createServer(app);
const io = new Server(server, { cors: { origin: '*' }, path: SOCKET_PATH });

app.disable('x-powered-by');
app.use(express.static(path.join(__dirname, 'public'), {
    setHeaders(res, filePath) {
        if (/\.(?:html|js)$/i.test(filePath)) {
            res.setHeader('Cache-Control', 'no-cache, must-revalidate');
        }
    },
}));

app.get('/healthz', (_req, res) => {
    res.status(200).json({ ok: true });
});

attachSocketHandlers(io);

if (require.main === module) {
    const PORT = process.env.PORT || 7860; // Hugging Face uses 7860
    server.listen(PORT, () => console.log(`[Market] Standalone server on ${PORT} (base='${BASE_PATH || '/'}')`));
} else {
    console.log(`[Market] Mounted module ready (base='${BASE_PATH}', socket path='${SOCKET_PATH}')`);
}

module.exports = { app, server, io, BASE_PATH, SOCKET_PATH };
