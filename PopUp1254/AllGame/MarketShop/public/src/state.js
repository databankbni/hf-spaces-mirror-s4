'use strict';
/**
 * state.js — Client-side game config mirror + current room state cache
 * ========================================================================
 * ค่าคงที่ที่ client ต้องรู้เพื่อ render และ hit-test — ต้องตรงกับ src/gameConfig.js ฝั่ง server
 */

export const WORLD_W = 1000;
export const WORLD_H = 700;

export const ITEM_CATALOG = {
    apple:  { name: 'แอปเปิ้ล', icon: '🍎' },
    bread:  { name: 'ขนมปัง',   icon: '🍞' },
    milk:   { name: 'นม',       icon: '🥛' },
    fish:   { name: 'ปลา',      icon: '🐟' },
    egg:    { name: 'ไข่',      icon: '🥚' },
    veggie: { name: 'ผัก',      icon: '🥦' },
    meat:   { name: 'เนื้อ',     icon: '🥩' },
    cheese: { name: 'ชีส',      icon: '🧀' },
};

export const SHELF_SLOTS = [
    { id: 'shelf_1', x: 150, y: 150, itemType: 'apple'  },
    { id: 'shelf_2', x: 150, y: 280, itemType: 'bread'  },
    { id: 'shelf_3', x: 150, y: 410, itemType: 'milk'   },
    { id: 'shelf_4', x: 350, y: 150, itemType: 'fish'   },
    { id: 'shelf_5', x: 350, y: 280, itemType: 'egg'    },
    { id: 'shelf_6', x: 350, y: 410, itemType: 'veggie' },
    { id: 'shelf_7', x: 550, y: 150, itemType: 'meat'   },
    { id: 'shelf_8', x: 550, y: 280, itemType: 'cheese' },
];

export const STORAGE_ZONE = { x: 60, y: 550, w: 120, h: 100 };

export const CHECKOUT_SLOTS = [
    { id: 'checkout_1', x: 750, y: 200 },
    { id: 'checkout_2', x: 750, y: 400 },
];

export const SHOP_UPGRADES = {
    checkoutSpeed: { name: 'ความเร็วแคชเชียร์', costs: [0, 150, 400, 900, 2000] },
    customerSpawn: { name: 'ความถี่ลูกค้า',     costs: [0, 200, 500, 1100, 2400] },
    shelfCapacity: { name: 'ความจุชั้นวาง',     costs: [0, 180, 450, 1000, 2200] },
    carryCapacity: { name: 'ความจุตะกร้า',      costs: [0, 120, 320, 750, 1600] },
};

export const MAX_UPGRADE_LEVEL = 4;

// ── Mutable current-room snapshot (อัปเดตทุกครั้งที่ state_update มาถึง) ──────
export const room = {
    myId: null,
    players: {},
    shop: null, // จะถูก set จาก state_update
};

// ── Snapshot buffer สำหรับ entity interpolation ─────────────────────────────
// เก็บ snapshot ตำแหน่งย้อนหลังไม่กี่ค่า พร้อม timestamp ฝั่ง client ตอนได้รับ
// renderer.js จะย้อนเวลากลับไปเล็กน้อยแล้ว lerp ระหว่าง 2 snapshot ที่ครอบช่วงเวลานั้น
// ทำให้เคลื่อนไหวลื่นคงที่ ไม่มีอาการเร่ง/หน่วงแบบ lerp-to-latest ธรรมดา
export const snapshotBuffer = [];
const MAX_BUFFER_SIZE = 20; // ~2 วิ ที่ 10 snapshot/วิ ก็เกินพอแล้ว

export function pushSnapshot(players, customers) {
    snapshotBuffer.push({ t: performance.now(), players, customers });
    if (snapshotBuffer.length > MAX_BUFFER_SIZE) snapshotBuffer.shift();
}
