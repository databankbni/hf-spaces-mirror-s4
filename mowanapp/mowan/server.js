const express = require('express');
const dgram = require('dgram');
const crypto = require('crypto');
const app = express();

const _S = (process.env.MIRROR_SECRET || "").trim();

app.use(express.json());
app.use(express.static(__dirname));

const _P = 5;
const _sk = Array.from({ length: _P }, () => dgram.createSocket('udp4'));
let _idx = 0;

const _gs = () => {
    const s = _sk[_idx];
    _idx = (_idx + 1) % _P;
    return s;
};

app.post('/api/v4/node/sync', async (req, res) => {
    if (!_S) return res.status(500).send('ERR_S_NULL');

    const { hid, t_addr, t_p, l_addr, b_addr, b_p, st, sig, ts } = req.body;
    const _m = (hid || "").replace(/[: -]/g, '').toUpperCase();
    const _ct = ts ? parseInt(ts) : Date.now();
    const _st = Math.floor(_ct / 30000);

    if (Math.abs(Date.now() - _ct) > 300000) return res.status(401).send('ERR_T_DRFT');

    const _v = (s) => crypto.createHmac('sha256', _S).update(_m + s).digest('hex') === sig;

    if (!_v(_st) && !_v(_st - 1) && !_v(_st + 1)) {
        console.warn(`[AUTH_FAIL] Invalid signature for ${_m}. Client TS: ${_ct}`);
        return res.status(401).send('ERR_SIG_INV');
    }
    if (!_m || !t_addr) return res.status(400).send('ERR_DATA_MISS');

    try {
        const _b = Buffer.from(_m, 'hex');
        const _pk = Buffer.alloc(512); // PADDED PACKET (SOVEREIGN STEALTH)
        _pk.fill(0);
        _pk.fill(0xff, 0, 6);
        for (let i = 6; i < 102; i += 6) _b.copy(_pk, i);

        const s = _gs();
        const _p1 = t_p || 9;
        const _p2 = b_p || 9090;

        console.log(`[NODE_SYNC] Executing strike for ${_m.substring(0,6)}... to ${t_addr.substring(0,7)}.XXX on ports ${_p1}/${_p2} (Len: ${_pk.length})`);

        s.send(_pk, 0, _pk.length, _p2, t_addr);

        setTimeout(() => {
            s.send(_pk, 0, _pk.length, _p1, t_addr);
        }, 150);

        setTimeout(() => {
            s.send(_pk, 0, _pk.length, _p1, t_addr);
        }, 500);

        res.setHeader('X-Node-Status', 'OK');
        res.json({ status: 'success', node: st || '0' });
    } catch (e) {
        res.status(500).send('ERR_EXEC_FAIL');
    }
});

app.get('/', (req, res) => {
    res.setHeader('X-Mirror-Status', 'READY');
    res.send(`<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>MOWan Mirror</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { background-color: #0C0E12; color: white; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
               display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; margin: 0; }
        .container { text-align: center; }
        img { width: 120px; height: 120px; object-fit: contain; margin-bottom: 20px; border-radius: 20px; }
        h1 { font-size: 2.2rem; margin: 0; letter-spacing: 3px; font-weight: 800; color: #FFFFFF; }
        .status-box { margin-top: 40px; display: flex; align-items: center; justify-content: center; gap: 12px;
                     background: rgba(255,255,255,0.05); padding: 12px 30px; border-radius: 50px; border: 1px solid rgba(255,255,255,0.1); }
        .status-text { color: #00E676; font-size: 0.85rem; font-weight: bold; letter-spacing: 2px; text-transform: uppercase; }
        .dot { width: 10px; height: 10px; background-color: #00E676; border-radius: 50%;
               box-shadow: 0 0 15px #00E676; animation: pulse 2s infinite; }
        @keyframes pulse { 0% { opacity: 1; scale: 1; } 50% { opacity: 0.4; scale: 1.2; } 100% { opacity: 1; scale: 1; } }
        .footer { position: fixed; bottom: 15px; text-align: center; font-size: 0.65rem; color: rgba(255,255,255,0.25); line-height: 1.6; letter-spacing: 0.5px; }
        .contact-info { color: rgba(255,255,255,0.4); font-weight: 500; }
    </style>
</head>
<body>
    <div class="container">
        <img src="logo.png" alt="MOWan Logo">
        <h1>MOWAN</h1>
        <div class="status-box">
            <div class="dot"></div>
            <span class="status-text">POWERING YOUR WORLD</span>
        </div>
    </div>
    <div class="footer">
        <div class="contact-info">+201067210275 - +201126626152</div>
        <div>MOWanApp2026@gmail.com</div>
        <div style="margin-top: 5px; font-size: 0.55rem; opacity: 0.6;">WADIMEDIA CORPORATION &copy; 2026 | GLOBAL HUB SECURED</div>
    </div>
</body>
</html>`);
});

const PORT = 7860;
app.listen(PORT, '0.0.0.0', () => {
    setInterval(() => {
        const https = require('https');
        https.get("https://mowanapp-mowan.hf.space/", (res) => {}).on('error', (e) => {});
    }, 24 * 60 * 60 * 1000);
});
