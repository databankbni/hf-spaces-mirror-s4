/**
 * main.js — Entry Point
 * ======================
 * Boot sequence:
 * 1. Init UI (inject CSS, build DOM)
 * 2. Init Socket (connect, bind events)
 * 3. Load assets (sprite sheets via SW cache)
 * 4. Warmup GPU (textures + unit pool)
 * 5. Init Renderer (PixiJS) on game start
 * 6. Wire camera on game start
 */

'use strict';

import { initUI, toScreen, updateLoadProgress, onAssetsReady, returnToMenu, showGameLoading, _toast } from './ui.js';
import { initSocket, on, Events }                                                      from './network.js';
import { initRenderer, initCamera, warmupTextures, destroyRenderer, spawnEffect, setOwnerNames } from './renderer.js';
import { SPRITE_URLS, SPRITE_LAYOUTS, session, economy, resetSession }               from './state.js';

// ─── Globals exposed for HTML onclick (legacy compat) ────────────────────────
window.returnToMenu = returnToMenu;

// ─── Boot ─────────────────────────────────────────────────────────────────────
(async function boot() {

    // 1. Init UI — injects CSS + builds HTML skeleton
    initUI();

    // 2. Init Socket — connect to server
    initSocket();

    // 3. Load all sprite assets
    await _loadAssets();

    // 4. Warmup done — show menu
    onAssetsReady();

    // 5. Wire game start → init renderer
    on(Events.GAME_START,     _onGameStart);
    on(Events.REJOIN_SUCCESS, _onRejoinSuccess);
    on(Events.GAME_OVER,      _onAnyGameOver);
    on(Events.GAME_OVER_SURVIVAL, _onAnyGameOver);
    // Keep unit labels fresh when players join/leave mid-game
    on(Events.PLAYERS_UPDATE, d => { if (d && d.players) setOwnerNames(d.players); });

})().catch(error => {
    console.error('[BOOT] Unable to start the game', error);
    if (typeof window.__showTowerBootError === 'function') {
        window.__showTowerBootError(error && error.message ? error.message : 'startup error');
    }
});

// ─── Asset Loading ────────────────────────────────────────────────────────────
let _pixiApp = null;

async function _loadAssets() {
    const urls   = Object.values(SPRITE_URLS);
    const total  = urls.length;
    let loaded   = 0;

    updateLoadProgress(0, 'กำลังโหลด assets...');

    await Promise.allSettled(urls.map(url => {
        return new Promise(resolve => {
            // Try cache first (Service Worker)
            const img = new Image();
            img.crossOrigin = 'anonymous';
            let settled = false;
            const finish = () => {
                if (settled) return;
                settled = true;
                clearTimeout(timeoutId);
                loaded++;
                updateLoadProgress(Math.round((loaded/total)*90), _filename(url));
                resolve();
            };
            const timeoutId = setTimeout(finish, 12000);
            img.onload  = finish;
            img.onerror = finish;
            img.src = url;
        });
    }));

    // Final 10% = GPU warmup
    updateLoadProgress(90, '🔥 เตรียม GPU...');
    // Small delay so browser paints progress
    await _sleep(80);

    // Pre-init fxCanvas for warmup (hidden canvas)
    _prewarmOffscreen();
    updateLoadProgress(100, '✅ พร้อม!');
    await _sleep(200);
}

function _prewarmOffscreen() {
    // Draw frame 0 of every sprite to a 1×1 offscreen canvas → forces GPU upload
    const c = document.createElement('canvas');
    c.width = c.height = 1;
    const ctx = c.getContext('2d');
    Object.values(SPRITE_URLS).forEach(url => {
        const img = new Image();
        img.crossOrigin = 'anonymous';
        img.onload = () => {
            try { ctx.drawImage(img, 0, 0, 1, 1); } catch(e) {}
        };
        img.src = url;
    });
}

function _filename(url) {
    return url.split('/').pop().split('?')[0];
}

function _sleep(ms) {
    return new Promise(r => setTimeout(r, ms));
}

// ─── Game Start — Init Renderer ───────────────────────────────────────────────
function _onGameStart(data) {
    if (session.mySide) economy._mySide = session.mySide;
    // Populate owner name map so renderer can label player units
    if (data && data.players) setOwnerNames(data.players);

    // Show pre-game loading overlay while we init renderer + warmup GPU
    showGameLoading(async () => {
        _ensureRenderer();
        // Camera — wait 2 frames for PixiJS canvas + resizeTo to settle
        await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        const canvas = document.getElementById('pixi-canvas');
        const wrap   = document.getElementById('pixi-wrap');
        if (canvas && wrap) initCamera(wrap, session.mySide);
        warmupTextures();
    });
}

function _onRejoinSuccess(data) {
    if (data.status !== 'playing') return;
    if (session.mySide) economy._mySide = session.mySide;
    if (data && data.players) setOwnerNames(data.players);

    showGameLoading(async () => {
        _ensureRenderer();
        await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
        const canvas = document.getElementById('pixi-canvas');
        const wrap   = document.getElementById('pixi-wrap');
        if (canvas && wrap) initCamera(wrap, session.mySide);
        warmupTextures();
    });
}

function _ensureRenderer() {
    // Destroy old renderer if exists (clean slate every game)
    if (_pixiApp) {
        destroyRenderer();
        _pixiApp = null;
    }
    const wrap = document.getElementById('pixi-wrap');
    if (!wrap) return;
    _pixiApp = initRenderer(wrap);
}

// ─── Game Over — Destroy Renderer ────────────────────────────────────────────
function _onAnyGameOver() {
    // Keep renderer alive for 3s (game over screen still visible)
    // returnToMenu() → destroyRenderer() called explicitly
    setTimeout(() => {
        if (!session.isPlaying && _pixiApp) {
            destroyRenderer();
            _pixiApp = null;
        }
    }, 3500);
}

// ─── Override returnToMenu to also destroy renderer ───────────────────────────
const _origReturn = window.returnToMenu;
window.returnToMenu = function() {
    if (_pixiApp) {
        destroyRenderer();
        _pixiApp = null;
    }
    resetSession();
    _origReturn();
};
