'use strict';
/**
 * roomManager.js — MarketShop room + shop state
 * ================================================
 * MVP: room เดียว (ทุกคน co-op ร้านเดียวกัน) แต่เขียนเป็น Map เผื่อขยายเป็นหลาย room ทีหลัง
 */

const {
    SHELF_SLOTS, SHELF_CAPACITY,
    STORAGE_ZONE,
    STARTING_MONEY,
    SHOP_UPGRADES, MAX_UPGRADE_LEVEL,
} = require('./gameConfig');

// rooms: Map<roomId, RoomState>
const rooms = new Map();

const DEFAULT_ROOM_ID = 'main'; // MVP: room เดียวสำหรับทุกคน

function createShopState() {
    const shelves = {};
    for (const slot of SHELF_SLOTS) {
        shelves[slot.id] = { itemType: slot.itemType, stock: SHELF_CAPACITY, x: slot.x, y: slot.y };
    }

    const upgrades = {};
    for (const key in SHOP_UPGRADES) upgrades[key] = 0; // ทุก upgrade เริ่มที่ level 0

    return {
        money: STARTING_MONEY,
        shelves,
        storage: {}, // { itemType: qty } ของที่ถูกส่งมาแล้วรอคนหยิบไปวางเชล
        upgrades,
        customers: {}, // { customerId: CustomerState }
        checkouts: {}, // { checkoutId: { queue: [customerId], busy: bool } }
        stats: { served: 0, missed: 0, totalRevenue: 0 },
    };
}

function getOrCreateRoom(roomId = DEFAULT_ROOM_ID) {
    if (!rooms.has(roomId)) {
        rooms.set(roomId, {
            id: roomId,
            players: {}, // { socketId: PlayerState }
            shop: createShopState(),
            createdAt: Date.now(),
        });
    }
    return rooms.get(roomId);
}

const PLAYER_COLORS = ['#ff6b6b', '#4ecdc4', '#ffd93d', '#a78bfa', '#6bcB77', '#ff9f43', '#54a0ff', '#ee5a6f'];
function addPlayer(room, socketId, name) {
    room.players[socketId] = {
        id: socketId,
        name: name || `Player${Object.keys(room.players).length + 1}`,
        x: 500, y: 500,
        targetX: 500, targetY: 500,
        moving: false,
        carrying: [], // array of itemType strings ที่ถืออยู่
        color: PLAYER_COLORS[Object.keys(room.players).length % PLAYER_COLORS.length],
    };
    return room.players[socketId];
}

function removePlayer(room, socketId) {
    delete room.players[socketId];
}

module.exports = {
    rooms,
    DEFAULT_ROOM_ID,
    getOrCreateRoom,
    addPlayer,
    removePlayer,
    createShopState,
    MAX_UPGRADE_LEVEL,
};
