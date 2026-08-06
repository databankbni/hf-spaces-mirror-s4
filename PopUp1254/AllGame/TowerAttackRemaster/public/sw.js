/**
 * sw.js — Service Worker (Browser Background Cleaner)
 * =====================================================
 * วางไว้ที่ /public/sw.js
 * ลงทะเบียนใน index.html ด้วย:
 *   if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');
 *
 * หน้าที่:
 *  1. Cache static assets (sprites/sounds) ให้โหลดเร็วขึ้น ไม่ต้อง fetch ซ้ำ
 *  2. ล้าง cache เก่าอัตโนมัติเมื่อมี version ใหม่
 *  3. ส่ง message กลับ client เพื่อบอกว่า assets พร้อมแล้ว
 */

'use strict';

const CACHE_NAME    = 'battlewar-v5';
const CACHE_VERSION = 5;

// Assets ที่ cache ได้ (static ไม่เปลี่ยน)
const STATIC_ASSETS = [
    // Sprite sheets
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/ArcherAttack.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/AssasinSmoke.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/Assasinblink.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/CannonAttack.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/MageAttack.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/MageShieldBreak.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/MeleeSlash.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/NecroSummom.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/TankImpact.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/TankImpactEffect.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/WarlockShock.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/DieEffect.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/MortarAttack.png?download=true',
    'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Cuscher.png?download=true',
    // Font
    'https://fonts.googleapis.com/css2?family=Kanit:wght@300;600&display=swap',
];

// ── Install: cache assets ทันทีที่ SW ติดตั้ง ──────────────────────────────
self.addEventListener('install', event => {
    console.log(`[SW] Installing ${CACHE_NAME}`);
    event.waitUntil(
        caches.open(CACHE_NAME).then(cache => {
            // cache แบบ best-effort (ถ้า fail บาง url ก็ข้ามไป)
            return Promise.allSettled(
                STATIC_ASSETS.map(url =>
                    cache.add(url).catch(e => console.warn(`[SW] Cache miss: ${url.split('/').pop()}`, e.message))
                )
            );
        }).then(() => {
            console.log(`[SW] Assets cached ✅`);
            // skipWaiting: activate ทันที ไม่รอ tab ปิด
            return self.skipWaiting();
        })
    );
});

// ── Activate: ล้าง cache version เก่า ────────────────────────────────────────
self.addEventListener('activate', event => {
    console.log(`[SW] Activating ${CACHE_NAME}`);
    event.waitUntil(
        caches.keys().then(keys =>
            Promise.all(
                keys
                    .filter(k => k !== CACHE_NAME)  // เก็บแค่ version ล่าสุด
                    .map(k => {
                        console.log(`[SW] Deleting old cache: ${k}`);
                        return caches.delete(k);
                    })
            )
        ).then(() => self.clients.claim()) // ควบคุม tab ทั้งหมดทันที
    );
});

// ── Fetch: cache-first สำหรับ sprite, network-first สำหรับ HTML/socket ──────
self.addEventListener('fetch', event => {
    const url = event.request.url;

    // ❌ ไม่ cache: Socket.io, API calls, HTML page
    if (url.includes('/socket.io') ||
        url.includes('/api/')      ||
        event.request.method !== 'GET') {
        return; // ปล่อยผ่านไปยัง network ปกติ
    }

    // ✅ Sprite images — cache-first (เร็วมาก ไม่ต้อง fetch ซ้ำ)
    if (url.includes('huggingface.co') && url.includes('.png')) {
        event.respondWith(
            caches.match(event.request).then(cached => {
                if (cached) return cached;
                // ไม่มีใน cache → fetch แล้ว cache ไว้
                return fetch(event.request).then(response => {
                    if (response.ok) {
                        const clone = response.clone();
                        caches.open(CACHE_NAME).then(c => c.put(event.request, clone));
                    }
                    return response;
                });
            })
        );
        return;
    }

    // ✅ Fonts — cache-first
    if (url.includes('fonts.googleapis.com') || url.includes('fonts.gstatic.com')) {
        event.respondWith(
            caches.match(event.request).then(cached => cached || fetch(event.request))
        );
        return;
    }

    // อื่นๆ → network ปกติ
});

// ── Message handler: รับคำสั่งจาก client ─────────────────────────────────────
self.addEventListener('message', event => {
    const { type } = event.data || {};

    // 'CLEAR_CACHE' — ล้าง cache ทั้งหมด (ใช้ตอน dev หรือ force refresh)
    if (type === 'CLEAR_CACHE') {
        caches.keys().then(keys =>
            Promise.all(keys.map(k => caches.delete(k)))
        ).then(() => {
            console.log('[SW] All caches cleared');
            event.source.postMessage({ type: 'CACHE_CLEARED' });
        });
        return;
    }

    // 'CHECK_ASSETS' — เช็คว่า assets ครบหรือยัง
    if (type === 'CHECK_ASSETS') {
        caches.open(CACHE_NAME).then(cache => cache.keys()).then(keys => {
            event.source.postMessage({
                type: 'ASSETS_STATUS',
                cached: keys.length,
                total: STATIC_ASSETS.length,
                ready: keys.length >= STATIC_ASSETS.length * 0.8, // 80% ถือว่าพร้อม
            });
        });
        return;
    }
});
