'use strict';
/**
 * gameLoop.js — MarketShop main simulation tick
 * ================================================
 * รันทุก TICK_MS: อัปเดตตำแหน่งลูกค้า/ผู้เล่น, spawn ลูกค้าใหม่, ตรวจ checkout queue,
 * ส่งของเข้า storage ตามรอบ delivery แล้ว broadcast state ให้ทุก client ใน room
 */

const {
    ITEM_CATALOG, SHELF_SLOTS,
    CUSTOMER_SPAWN_POINT, CUSTOMER_EXIT_POINT, CUSTOMER_SPEED,
    CUSTOMER_SPAWN_INTERVAL_BASE, CUSTOMER_PATIENCE, CUSTOMER_MAX_WANT_ITEMS,
    CHECKOUT_SLOTS,
    DELIVERY_INTERVAL, DELIVERY_QTY,
    SHOP_UPGRADES,
} = require('./gameConfig');

const TICK_MS = 100; // 10 ticks/sec — เพียงพอสำหรับเกมจัดการร้าน ไม่ต้องเนียนเท่าเกมแอคชั่น

let _customerSeq = 0;

function _pickWantItems() {
    const keys = Object.keys(ITEM_CATALOG);
    const n = 1 + Math.floor(Math.random() * CUSTOMER_MAX_WANT_ITEMS);
    const want = {};
    for (let i = 0; i < n; i++) {
        const item = keys[Math.floor(Math.random() * keys.length)];
        want[item] = (want[item] || 0) + 1;
    }
    return want;
}

function _spawnCustomer(shop) {
    const id = `c${++_customerSeq}`;
    shop.customers[id] = {
        id,
        x: CUSTOMER_SPAWN_POINT.x,
        y: CUSTOMER_SPAWN_POINT.y,
        state: 'shopping', // shopping -> queueing -> checkout -> leaving
        want: _pickWantItems(),
        collected: {},
        spawnedAt: Date.now(),
        targetShelf: null,
        targetCheckout: null,
    };
}

function _findNearestShelfWithItem(shop, itemType) {
    let best = null, bestDist = Infinity;
    for (const slot of SHELF_SLOTS) {
        if (slot.itemType !== itemType) continue;
        const shelf = shop.shelves[slot.id];
        if (!shelf || shelf.stock <= 0) continue;
        best = slot; break; // MVP: เอาอันแรกที่มีของพอ
    }
    return best;
}

function _dist(ax, ay, bx, by) {
    return Math.hypot(ax - bx, ay - by);
}

function _moveToward(entity, tx, ty, speed, dtSec) {
    const dx = tx - entity.x, dy = ty - entity.y;
    const d = Math.hypot(dx, dy);
    if (d < 2) { entity.x = tx; entity.y = ty; return true; }
    const step = speed * dtSec;
    if (step >= d) { entity.x = tx; entity.y = ty; return true; }
    entity.x += (dx / d) * step;
    entity.y += (dy / d) * step;
    return false;
}

function _upgradeMul(shop, key) {
    const lvl = shop.upgrades[key] || 0;
    return SHOP_UPGRADES[key].levels[lvl];
}

function _tickCustomers(shop, dtSec) {
    const spawnMul = _upgradeMul(shop, 'customerSpawn');
    for (const id in shop.customers) {
        const c = shop.customers[id];
        const now = Date.now();

        if (c.state === 'shopping') {
            // หาของที่ยังขาด
            const missing = Object.keys(c.want).find(k => (c.collected[k] || 0) < c.want[k]);
            if (!missing) {
                c.state = 'queueing';
                continue;
            }
            if (now - c.spawnedAt > CUSTOMER_PATIENCE) {
                c.state = 'leaving_angry';
                continue;
            }
            const shelf = _findNearestShelfWithItem(shop, missing);
            if (!shelf) {
                // ของหมด รอ (อาจถูกเติมจาก storage ทีหลัง)
                continue;
            }
            const arrived = _moveToward(c, shelf.x, shelf.y, CUSTOMER_SPEED, dtSec);
            if (arrived) {
                // หยิบของจากชั้น (auto — ผู้เล่นมีหน้าที่เติมของขึ้นชั้น ไม่ใช่หยิบให้ลูกค้า)
                const shelfState = shop.shelves[shelf.id];
                if (shelfState && shelfState.stock > 0) {
                    shelfState.stock--;
                    c.collected[missing] = (c.collected[missing] || 0) + 1;
                }
            }
        } else if (c.state === 'queueing') {
            // เดินไป checkout ที่คิวสั้นสุด
            if (c.targetCheckout == null) {
                let best = null, bestLen = Infinity;
                for (const slot of CHECKOUT_SLOTS) {
                    const co = shop.checkouts[slot.id];
                    const len = co ? co.queue.length : 0;
                    if (len < bestLen) { bestLen = len; best = slot; }
                }
                if (best) {
                    c.targetCheckout = best.id;
                    shop.checkouts[best.id].queue.push(id);
                }
            }
            const slot = CHECKOUT_SLOTS.find(s => s.id === c.targetCheckout);
            if (slot) {
                const co = shop.checkouts[slot.id];
                const myIndex = co.queue.indexOf(id);
                const tx = slot.x, ty = slot.y + myIndex * 30; // เข้าคิวเรียงหลังกัน
                const arrived = _moveToward(c, tx, ty, CUSTOMER_SPEED, dtSec);
                if (arrived && myIndex === 0 && !co.busy) {
                    c.state = 'checkout';
                    co.busy = true;
                    c.checkoutStartedAt = now;
                }
            }
        } else if (c.state === 'checkout') {
            const slot = CHECKOUT_SLOTS.find(s => s.id === c.targetCheckout);
            const co = shop.checkouts[slot.id];
            const checkoutSpeedMul = _upgradeMul(shop, 'checkoutSpeed');
            const CHECKOUT_DURATION = 2500 / checkoutSpeedMul;
            if (now - c.checkoutStartedAt >= CHECKOUT_DURATION) {
                // จ่ายเงิน
                let total = 0;
                for (const itemType in c.want) {
                    total += (ITEM_CATALOG[itemType]?.price || 0) * c.want[itemType];
                }
                shop.money += total;
                shop.stats.served++;
                shop.stats.totalRevenue += total;
                co.queue.shift();
                co.busy = false;
                c.state = 'leaving_happy';
            }
        } else if (c.state === 'leaving_happy' || c.state === 'leaving_angry') {
            const arrived = _moveToward(c, CUSTOMER_EXIT_POINT.x, CUSTOMER_EXIT_POINT.y, CUSTOMER_SPEED, dtSec);
            if (c.state === 'leaving_angry' && c.targetCheckout) {
                const co = shop.checkouts[c.targetCheckout];
                if (co) {
                    const idx = co.queue.indexOf(id);
                    if (idx >= 0) co.queue.splice(idx, 1);
                }
            }
            if (arrived) {
                if (c.state === 'leaving_angry') shop.stats.missed++;
                delete shop.customers[id];
            }
        }
    }
}

function _tickPlayers(room, dtSec) {
    const { PLAYER_SPEED } = require('./gameConfig');
    for (const pid in room.players) {
        const p = room.players[pid];
        if (p.moving) {
            const arrived = _moveToward(p, p.targetX, p.targetY, PLAYER_SPEED, dtSec);
            if (arrived) p.moving = false;
        }
    }
}

/**
 * เริ่ม simulation loop สำหรับ room เดียว คืนฟังก์ชัน stop() เผื่อต้องปิด room
 */
function startGameLoop(room, io, roomChannel) {
    for (const slot of CHECKOUT_SLOTS) {
        room.shop.checkouts[slot.id] = { queue: [], busy: false };
    }

    let lastTick = Date.now();
    let lastSpawn = Date.now();
    let lastDelivery = Date.now();

    const interval = setInterval(() => {
        const now = Date.now();
        const dtSec = (now - lastTick) / 1000;
        lastTick = now;

        const shop = room.shop;
        const spawnMul = _upgradeMul(shop, 'customerSpawn');
        const spawnInterval = CUSTOMER_SPAWN_INTERVAL_BASE / spawnMul;

        if (now - lastSpawn > spawnInterval && Object.keys(shop.customers).length < 12) {
            _spawnCustomer(shop);
            lastSpawn = now;
        }

        if (now - lastDelivery > DELIVERY_INTERVAL) {
            const items = Object.keys(ITEM_CATALOG);
            const itemType = items[Math.floor(Math.random() * items.length)];
            shop.storage[itemType] = (shop.storage[itemType] || 0) + DELIVERY_QTY;
            lastDelivery = now;
        }

        _tickCustomers(shop, dtSec);
        _tickPlayers(room, dtSec);

        io.to(roomChannel).emit('state_update', serializeRoom(room));
    }, TICK_MS);

    return () => clearInterval(interval);
}

function serializeRoom(room) {
    return {
        players: room.players,
        shop: {
            money: room.shop.money,
            shelves: room.shop.shelves,
            storage: room.shop.storage,
            upgrades: room.shop.upgrades,
            customers: room.shop.customers,
            checkouts: Object.fromEntries(
                Object.entries(room.shop.checkouts).map(([k, v]) => [k, { queueLen: v.queue.length, busy: v.busy }])
            ),
            stats: room.shop.stats,
        },
    };
}

module.exports = { startGameLoop, serializeRoom, TICK_MS };
