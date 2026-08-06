'use strict';
/**
 * renderer.js — Canvas 2D top-down renderer for MarketShop
 * ============================================================
 * ใช้ Entity Interpolation with Buffer:
 * แทนที่จะวาดตำแหน่งล่าสุดที่ได้รับตรงๆ (ทำให้กระตุกเพราะ server ส่งแค่ ~10 ครั้ง/วิ)
 * หรือ lerp-to-latest ธรรมดา (ลื่นขึ้นแต่ยังมีอาการ "ไล่ตาม" เพราะ target เปลี่ยนตลอด)
 * เราเก็บ snapshot ตำแหน่งย้อนหลังไว้ใน buffer (state.js) แล้ว "ย้อนเวลา" กลับไป
 * INTERP_DELAY_MS เพื่อวาดจากสองจุดในอดีตที่ครอบเวลานั้นพอดี — ผลคือเคลื่อนไหวลื่นสนิท
 * คงที่ทุกเฟรม ไม่มีการเร่ง/หน่วงเลย แลกกับ latency คงที่ที่มองเห็น ~100-150ms
 */

import { WORLD_W, WORLD_H, SHELF_SLOTS, STORAGE_ZONE, CHECKOUT_SLOTS, ITEM_CATALOG, room, snapshotBuffer } from './state.js';

let canvas, ctx;
let scale = 1, offsetX = 0, offsetY = 0;

// ── Entity interpolation settings ───────────────────────────────────────────
// ย้อนเวลากลับไปเท่านี้ก่อนวาด ต้องมากกว่าช่วงห่างระหว่าง snapshot ของ server
// (server ส่งทุก 100ms ดังนั้น 120-150ms กันเหนียวพอดี ไม่บ่อยเกินจนขาด buffer)
const INTERP_DELAY_MS = 120;

function _lerp(a, b, t) {
    return a + (b - a) * t;
}

// หา 2 snapshot ใน buffer ที่ครอบเวลา renderTime พอดี แล้ว lerp ตำแหน่งของทุก entity
// คืนค่า { players: {id:{x,y,...}}, customers: {id:{x,y,...}} } พร้อมพิกัดที่ lerp แล้ว
function _interpolatedState() {
    const n = snapshotBuffer.length;
    if (n === 0) return { players: {}, customers: {} };
    if (n === 1) {
        const s = snapshotBuffer[0];
        return { players: s.players || {}, customers: s.customers || {} };
    }

    const renderTime = performance.now() - INTERP_DELAY_MS;

    // ถ้า renderTime เก่ากว่า snapshot แรกสุดใน buffer (เพิ่ง join ใหม่ๆ) ใช้ตัวเก่าสุดตรงๆ
    if (renderTime <= snapshotBuffer[0].t) {
        const s = snapshotBuffer[0];
        return { players: s.players || {}, customers: s.customers || {} };
    }

    // หาคู่ snapshot [older, newer] ที่ renderTime อยู่ระหว่างกลาง
    let older = snapshotBuffer[n - 2];
    let newer = snapshotBuffer[n - 1];
    for (let i = 0; i < n - 1; i++) {
        if (snapshotBuffer[i].t <= renderTime && renderTime <= snapshotBuffer[i + 1].t) {
            older = snapshotBuffer[i];
            newer = snapshotBuffer[i + 1];
            break;
        }
    }

    // ถ้า renderTime ใหม่กว่า snapshot ล่าสุด (buffer ตามไม่ทัน/network ช้า) ใช้ตัวล่าสุดตรงๆ
    if (renderTime >= newer.t) {
        return { players: newer.players || {}, customers: newer.customers || {} };
    }

    const span = newer.t - older.t;
    const t = span > 0 ? (renderTime - older.t) / span : 1;

    const players = _lerpEntities(older.players, newer.players, t);
    const customers = _lerpEntities(older.customers, newer.customers, t);
    return { players, customers };
}

// lerp ตำแหน่ง x/y ของแต่ละ entity ที่มีอยู่ใน "newer" (ใช้ newer เป็นแหล่งข้อมูล non-positional
// เช่น name, color, carrying, state เพราะเป็นข้อมูลล่าสุด ไม่ต้อง interpolate)
function _lerpEntities(olderMap, newerMap, t) {
    const result = {};
    if (!newerMap) return result;
    for (const id in newerMap) {
        const n = newerMap[id];
        const o = olderMap && olderMap[id];
        if (o) {
            result[id] = { ...n, x: _lerp(o.x, n.x, t), y: _lerp(o.y, n.y, t) };
        } else {
            // entity เพิ่ง spawn ใหม่ ไม่มีใน snapshot เก่า — ใช้ตำแหน่งปัจจุบันตรงๆ ไม่มีอะไรให้ lerp
            result[id] = n;
        }
    }
    return result;
}

export function initRenderer() {
    canvas = document.getElementById('gameCanvas');
    ctx = canvas.getContext('2d');
    _resize();
    window.addEventListener('resize', _resize);
}

function _resize() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
    scale = Math.min(canvas.width / WORLD_W, canvas.height / WORLD_H) * 0.94;
    offsetX = (canvas.width - WORLD_W * scale) / 2;
    offsetY = (canvas.height - WORLD_H * scale) / 2;
}

export function screenToWorld(sx, sy) {
    return { x: (sx - offsetX) / scale, y: (sy - offsetY) / scale };
}

function _drawShelf(slot) {
    const shelf = room.shop?.shelves?.[slot.id];
    const stock = shelf ? shelf.stock : 0;
    const item = ITEM_CATALOG[slot.itemType];

    ctx.fillStyle = '#8b5e3c';
    ctx.fillRect(slot.x - 45, slot.y - 30, 90, 60);
    ctx.strokeStyle = '#5c3d20';
    ctx.lineWidth = 3;
    ctx.strokeRect(slot.x - 45, slot.y - 30, 90, 60);

    ctx.font = '28px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(item ? item.icon : '?', slot.x, slot.y + 8);

    ctx.fillStyle = stock > 0 ? '#2ecc71' : '#e74c3c';
    ctx.font = 'bold 13px Kanit';
    ctx.fillText(`${stock}`, slot.x, slot.y + 40);
}

function _drawStorage() {
    ctx.fillStyle = 'rgba(120,90,50,.5)';
    ctx.fillRect(STORAGE_ZONE.x, STORAGE_ZONE.y, STORAGE_ZONE.w, STORAGE_ZONE.h);
    ctx.strokeStyle = '#5c3d20';
    ctx.lineWidth = 2;
    ctx.strokeRect(STORAGE_ZONE.x, STORAGE_ZONE.y, STORAGE_ZONE.w, STORAGE_ZONE.h);
    ctx.fillStyle = '#fff';
    ctx.font = '11px Kanit';
    ctx.textAlign = 'center';
    ctx.fillText('คลังสินค้า', STORAGE_ZONE.x + STORAGE_ZONE.w / 2, STORAGE_ZONE.y - 6);

    const items = Object.entries(room.shop?.storage || {}).filter(([, q]) => q > 0);
    items.forEach(([itemType, qty], i) => {
        const item = ITEM_CATALOG[itemType];
        const ix = STORAGE_ZONE.x + 16 + (i % 4) * 26;
        const iy = STORAGE_ZONE.y + 24 + Math.floor(i / 4) * 26;
        ctx.font = '16px sans-serif';
        ctx.fillText(item ? item.icon : '?', ix, iy);
        ctx.font = '9px Kanit';
        ctx.fillText(`${qty}`, ix, iy + 12);
    });
}

function _drawCheckout(slot) {
    const co = room.shop?.checkouts?.[slot.id];
    ctx.fillStyle = co?.busy ? '#e67e22' : '#3498db';
    ctx.fillRect(slot.x - 30, slot.y - 20, 60, 40);
    ctx.fillStyle = '#fff';
    ctx.font = '18px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('💳', slot.x, slot.y + 6);
    if (co && co.queueLen > 0) {
        ctx.font = '11px Kanit';
        ctx.fillText(`คิว ${co.queueLen}`, slot.x, slot.y + 32);
    }
}

function _drawCustomer(c) {
    ctx.fillStyle = c.state.startsWith('leaving') ? '#95a5a6' : '#e91e63';
    ctx.beginPath();
    ctx.arc(c.x, c.y, 12, 0, Math.PI * 2);
    ctx.fill();
    ctx.font = '14px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('🙂', c.x, c.y + 5);
}

function _drawPlayer(p, isMe) {
    ctx.fillStyle = p.color || '#4ecdc4';
    ctx.beginPath();
    ctx.arc(p.x, p.y, 14, 0, Math.PI * 2);
    ctx.fill();
    if (isMe) {
        ctx.strokeStyle = '#fff';
        ctx.lineWidth = 3;
        ctx.stroke();
    }
    ctx.fillStyle = '#fff';
    ctx.font = '10px Kanit';
    ctx.fillText(p.name, p.x, p.y - 20);

    // แสดงของที่ถืออยู่เป็นไอคอนเล็กเหนือหัว
    if (p.carrying && p.carrying.length) {
        ctx.font = '12px sans-serif';
        p.carrying.slice(0, 5).forEach((itemType, i) => {
            const item = ITEM_CATALOG[itemType];
            ctx.fillText(item ? item.icon : '?', p.x - 16 + i * 8, p.y - 30);
        });
    }
}

export function render() {
    if (!ctx) return;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#dff0d8';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.setTransform(scale, 0, 0, scale, offsetX, offsetY);

    // Floor border
    ctx.strokeStyle = '#a8d5a8';
    ctx.lineWidth = 4;
    ctx.strokeRect(0, 0, WORLD_W, WORLD_H);

    SHELF_SLOTS.forEach(_drawShelf);
    _drawStorage();
    CHECKOUT_SLOTS.forEach(_drawCheckout);

    const { players, customers } = _interpolatedState();

    Object.values(customers).forEach(_drawCustomer);
    Object.entries(players).forEach(([id, p]) => _drawPlayer(p, id === room.myId));
}
