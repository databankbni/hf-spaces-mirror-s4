'use strict';
/**
 * main.js — MarketShop client boot
 * ===================================
 * 1. Init socket
 * 2. Init renderer
 * 3. Bind click-to-move + interaction (หยิบจาก storage / เติมชั้น)
 * 4. Render loop
 */

import { initSocket, on, moveTo, pickupStorage, stockShelf } from './network.js';
import { initRenderer, render, screenToWorld } from './renderer.js';
import { initUI, updateHUD, hideLoadScreen, showActionPrompt, findInteractionAt } from './ui.js';
import { room, pushSnapshot } from './state.js';

function boot() {
    initRenderer();
    initUI();

    const socket = initSocket();

    on('connected', () => {
        room.myId = socket.id;
        hideLoadScreen();
    });

    on('joined', (data) => {
        room.myId = data.playerId;
        room.players = data.room.players;
        room.shop = data.room.shop;
    });

    on('state_update', (data) => {
        room.players = data.players;
        room.shop = data.shop;
        pushSnapshot(data.players, data.shop?.customers || {});
        updateHUD();
    });

    on('player_joined', () => {});
    on('player_left', () => {});

    _bindInput(socket);
    _loop();
}

function _bindInput() {
    const canvas = document.getElementById('gameCanvas');

    canvas.addEventListener('pointerdown', (e) => {
        const rect = canvas.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        const { x: wx, y: wy } = screenToWorld(sx, sy);

        const interaction = findInteractionAt(wx, wy);
        if (interaction?.type === 'storage') {
            // เลือกหยิบของชนิดแรกที่มีใน storage (MVP: หยิบอัตโนมัติชนิดแรกที่มีสต็อก > 0)
            const shop = room.shop;
            if (shop) {
                const available = Object.entries(shop.storage || {}).find(([, q]) => q > 0);
                if (available) pickupStorage(available[0]);
            }
        } else if (interaction?.type === 'shelf') {
            stockShelf(interaction.target.id);
        }

        moveTo(wx, wy);
    });
}

function _loop() {
    render();
    requestAnimationFrame(_loop);
}

boot();
