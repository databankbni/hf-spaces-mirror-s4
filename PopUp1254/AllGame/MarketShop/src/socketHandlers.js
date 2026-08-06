'use strict';
/**
 * socketHandlers.js — MarketShop socket.io event bindings
 * ==========================================================
 * รับ action จาก client: move, pickup_from_storage, stock_shelf, buy_upgrade
 */

const {
    getOrCreateRoom, addPlayer, removePlayer, DEFAULT_ROOM_ID,
} = require('./roomManager');
const {
    SHELF_SLOTS,
    SHOP_UPGRADES, MAX_UPGRADE_LEVEL,
} = require('./gameConfig');
const { startGameLoop, serializeRoom } = require('./gameLoop');

const _roomLoops = new Map(); // roomId -> stopFn

function _carryCapacity(room) {
    const lvl = room.shop.upgrades.carryCapacity || 0;
    return SHOP_UPGRADES.carryCapacity.levels[lvl];
}

function _shelfCapacity(room) {
    const lvl = room.shop.upgrades.shelfCapacity || 0;
    return SHOP_UPGRADES.shelfCapacity.levels[lvl];
}

function attachSocketHandlers(io) {
    io.on('connection', (socket) => {
        const room = getOrCreateRoom(DEFAULT_ROOM_ID);
        const roomChannel = `room:${room.id}`;

        socket.join(roomChannel);
        const player = addPlayer(room, socket.id, socket.handshake.auth?.name);

        socket.emit('joined', {
            playerId: socket.id,
            room: serializeRoom(room),
        });
        socket.to(roomChannel).emit('player_joined', { player });

        if (!_roomLoops.has(room.id)) {
            const stop = startGameLoop(room, io, roomChannel);
            _roomLoops.set(room.id, stop);
        }

        // ── Player movement (click-to-move) ──────────────────────────────
        socket.on('move_to', (pos) => {
            const p = room.players[socket.id];
            if (!p || typeof pos?.x !== 'number' || typeof pos?.y !== 'number') return;
            p.targetX = Math.max(0, Math.min(1000, pos.x));
            p.targetY = Math.max(0, Math.min(700, pos.y));
            p.moving = true;
        });

        // ── Pickup items from storage (หยิบของจากคลังสินค้า) ─────────────────────
        socket.on('pickup_storage', (itemType) => {
            const p = room.players[socket.id];
            if (!p) return;
            const cap = _carryCapacity(room);
            if (p.carrying.length >= cap) return;
            const qty = room.shop.storage[itemType] || 0;
            if (qty <= 0) return;
            room.shop.storage[itemType] = qty - 1;
            p.carrying.push(itemType);
        });

        // ── Stock item onto a shelf (เติมชั้น) ───────────────────────────
        socket.on('stock_shelf', (shelfId) => {
            const p = room.players[socket.id];
            if (!p) return;
            const slot = SHELF_SLOTS.find(s => s.id === shelfId);
            const shelf = room.shop.shelves[shelfId];
            if (!p || !slot || !shelf) return;

            const idx = p.carrying.indexOf(slot.itemType);
            if (idx === -1) return; // ไม่ได้ถือของชนิดนี้อยู่

            const cap = _shelfCapacity(room);
            if (shelf.stock >= cap) return;

            p.carrying.splice(idx, 1);
            shelf.stock++;
        });

        // ── Buy a shop upgrade ────────────────────────────────────────────
        socket.on('buy_upgrade', (key) => {
            const upgradeDef = SHOP_UPGRADES[key];
            if (!upgradeDef) return;
            const room2 = room;
            const curLevel = room2.shop.upgrades[key] || 0;
            if (curLevel >= MAX_UPGRADE_LEVEL) return;
            const nextCost = upgradeDef.costs[curLevel + 1];
            if (room2.shop.money < nextCost) return;
            room2.shop.money -= nextCost;
            room2.shop.upgrades[key] = curLevel + 1;
        });

        socket.on('disconnect', () => {
            removePlayer(room, socket.id);
            socket.to(roomChannel).emit('player_left', { playerId: socket.id });
        });
    });
}

module.exports = { attachSocketHandlers };
