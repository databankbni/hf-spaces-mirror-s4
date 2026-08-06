'use strict';
/**
 * network.js — Socket.io client for MarketShop
 * ================================================
 * คำนวณ base path จาก URL ของโมดูลนี้เอง เหมือน TowerAttackRemaster/public/src/network.js
 * เพื่อให้ socket.io path ตรงกับ server ไม่ว่าจะรันแบบ standalone หรือ mounted ใต้ /market
 */

let socket = null;
const _listeners = {};

export function on(event, cb) {
    if (!_listeners[event]) _listeners[event] = [];
    _listeners[event].push(cb);
}

function _emit(event, data) {
    (_listeners[event] || []).forEach(cb => cb(data));
}

export function initSocket() {
    let basePath = '';
    try {
        const modUrl = new URL('.', import.meta.url); // .../public/src/
        const p = modUrl.pathname.replace(/\/src\/?$/, '');
        basePath = p === '/' ? '' : p;
    } catch (e) {
        basePath = '';
    }

    socket = io({
        path: `${basePath}/socket.io`,
        reconnection: true,
        reconnectionAttempts: Infinity,
        reconnectionDelay: 1000,
        reconnectionDelayMax: 5000,
        timeout: 20000,
    });

    socket.on('connect', () => _emit('connected'));
    socket.on('disconnect', () => _emit('disconnected'));
    socket.on('joined', (data) => _emit('joined', data));
    socket.on('player_joined', (data) => _emit('player_joined', data));
    socket.on('player_left', (data) => _emit('player_left', data));
    socket.on('state_update', (data) => _emit('state_update', data));

    return socket;
}

export function moveTo(x, y) {
    if (socket) socket.emit('move_to', { x, y });
}

export function pickupStorage(itemType) {
    if (socket) socket.emit('pickup_storage', itemType);
}

export function stockShelf(shelfId) {
    if (socket) socket.emit('stock_shelf', shelfId);
}

export function buyUpgrade(key) {
    if (socket) socket.emit('buy_upgrade', key);
}

export function getSocket() {
    return socket;
}
