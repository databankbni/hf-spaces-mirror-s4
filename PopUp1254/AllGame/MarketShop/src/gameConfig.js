'use strict';
/**
 * gameConfig.js — MarketShop game constants
 * ===========================================
 * ทุกอย่างที่ balance ได้ (ราคา ของ อัปเกรด) รวมไว้ที่นี่ที่เดียว
 */

const WORLD_W = 1000;
const WORLD_H = 700;

// ── Item Catalog ──────────────────────────────────────────────────────────
// แต่ละไอเทมมีราคาต้นทุน (cost) และราคาขาย (price) เริ่มต้น
const ITEM_CATALOG = {
    apple:   { name: 'แอปเปิ้ล',   icon: '🍎', cost: 5,  price: 10, restockTime: 4000 },
    bread:   { name: 'ขนมปัง',     icon: '🍞', cost: 8,  price: 16, restockTime: 5000 },
    milk:    { name: 'นม',         icon: '🥛', cost: 10, price: 20, restockTime: 6000 },
    fish:    { name: 'ปลา',        icon: '🐟', cost: 15, price: 32, restockTime: 7000 },
    egg:     { name: 'ไข่',        icon: '🥚', cost: 6,  price: 12, restockTime: 4500 },
    veggie:  { name: 'ผัก',        icon: '🥦', cost: 7,  price: 14, restockTime: 4000 },
    meat:    { name: 'เนื้อ',      icon: '🥩', cost: 20, price: 42, restockTime: 8000 },
    cheese:  { name: 'ชีส',        icon: '🧀', cost: 12, price: 25, restockTime: 6000 },
};

// ── Shelf Slots (fixed positions in the shop layout) ──────────────────────
// ตำแหน่งชั้นวางของแบบตายตัวในร้าน (top-down coordinates)
const SHELF_SLOTS = [
    { id: 'shelf_1', x: 150, y: 150, itemType: 'apple'  },
    { id: 'shelf_2', x: 150, y: 280, itemType: 'bread'  },
    { id: 'shelf_3', x: 150, y: 410, itemType: 'milk'   },
    { id: 'shelf_4', x: 350, y: 150, itemType: 'fish'   },
    { id: 'shelf_5', x: 350, y: 280, itemType: 'egg'    },
    { id: 'shelf_6', x: 350, y: 410, itemType: 'veggie' },
    { id: 'shelf_7', x: 550, y: 150, itemType: 'meat'   },
    { id: 'shelf_8', x: 550, y: 280, itemType: 'cheese' },
];

const SHELF_CAPACITY = 10; // ของสูงสุดต่อชั้นวาง

// ── Storage / Delivery zone ───────────────────────────────────────────────
const STORAGE_ZONE = { x: 60, y: 550, w: 120, h: 100 };
const DELIVERY_INTERVAL = 15000; // ของใหม่มาส่งทุก 15 วิ (เติมใน storage ให้ไปหยิบไปวางเชล)
const DELIVERY_QTY = 6;

// ── Checkout counters ─────────────────────────────────────────────────────
const CHECKOUT_SLOTS = [
    { id: 'checkout_1', x: 750, y: 200 },
    { id: 'checkout_2', x: 750, y: 400 },
];

// ── Customers ──────────────────────────────────────────────────────────────
const CUSTOMER_SPAWN_POINT = { x: 950, y: 300 };
const CUSTOMER_EXIT_POINT  = { x: 980, y: 300 };
const CUSTOMER_SPEED = 90; // px/s
const CUSTOMER_SPAWN_INTERVAL_BASE = 6000; // ms ลดลงเมื่อ shop level สูงขึ้น
const CUSTOMER_PATIENCE = 25000; // ms ก่อนลูกค้าหมดความอดทนแล้วเดินออก (ไม่ซื้อ)
const CUSTOMER_MAX_WANT_ITEMS = 3; // ลูกค้าต้องการสูงสุดกี่ชนิดต่อครั้ง

// ── Player ────────────────────────────────────────────────────────────────
const PLAYER_SPEED = 160; // px/s
const PLAYER_CARRY_CAPACITY = 5; // จำนวนของสูงสุดที่ถืออุ้มได้ต่อครั้ง

// ── Shop Upgrades ──────────────────────────────────────────────────────────
// ระดับที่ 0 = เริ่มต้น เพิ่ม index เพื่ออัปเกรด
const SHOP_UPGRADES = {
    checkoutSpeed: {
        name: 'ความเร็วแคชเชียร์',
        levels: [1.0, 1.3, 1.7, 2.2, 3.0],
        costs:  [0, 150, 400, 900, 2000],
    },
    customerSpawn: {
        name: 'ความถี่ลูกค้า',
        levels: [1.0, 1.2, 1.45, 1.75, 2.1],
        costs:  [0, 200, 500, 1100, 2400],
    },
    shelfCapacity: {
        name: 'ความจุชั้นวาง',
        levels: [10, 15, 22, 32, 45],
        costs:  [0, 180, 450, 1000, 2200],
    },
    carryCapacity: {
        name: 'ความจุตะกร้า',
        levels: [5, 7, 10, 14, 18],
        costs:  [0, 120, 320, 750, 1600],
    },
};

const MAX_UPGRADE_LEVEL = 4; // index สูงสุดของทุก upgrade array (5 levels: 0-4)

const STARTING_MONEY = 200;

module.exports = {
    WORLD_W, WORLD_H,
    ITEM_CATALOG,
    SHELF_SLOTS, SHELF_CAPACITY,
    STORAGE_ZONE, DELIVERY_INTERVAL, DELIVERY_QTY,
    CHECKOUT_SLOTS,
    CUSTOMER_SPAWN_POINT, CUSTOMER_EXIT_POINT, CUSTOMER_SPEED,
    CUSTOMER_SPAWN_INTERVAL_BASE, CUSTOMER_PATIENCE, CUSTOMER_MAX_WANT_ITEMS,
    PLAYER_SPEED, PLAYER_CARRY_CAPACITY,
    SHOP_UPGRADES, MAX_UPGRADE_LEVEL,
    STARTING_MONEY,
};
