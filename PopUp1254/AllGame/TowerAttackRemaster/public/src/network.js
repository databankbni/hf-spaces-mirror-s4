/**
 * network.js — Socket.io Client Handler
 * ========================================
 * จัดการ socket ทั้งหมด แยกจาก renderer และ UI
 * ใช้ EventEmitter pattern เพื่อให้ renderer/ui subscribe ได้
 */

'use strict';

import {
    myPid, session, economy, world, survival, buffState, ui,
    viewport, connection, resetSession, applyWorldUpdate,
    UNIT_BASE_COSTS, UNIT_SPAWN_CDS, UNIT_DEFAULT_LIMITS, MAX_ENERGY_LEVELS, UPGRADE_COSTS
} from './state.js';

// ─── Internal EventBus ────────────────────────────────────────────────────────
const _listeners = {};

export const Events = {
    // Connection
    CONNECTED:          'connected',
    DISCONNECTED:       'disconnected',
    FREEZE:             'freeze',           // connection lost > 12s

    // Room / Lobby
    ROOM_CREATED:       'room_created',
    JOIN_SUCCESS:       'join_success',
    LOBBY_UPDATE:       'lobby_update',
    ROOM_CODE_CHANGE:   'room_code_change',
    AUTO_TIMER:         'auto_timer',
    MATCH_FOUND:        'match_found',
    ERROR:              'error',

    // Game
    GAME_START:         'game_start',
    WORLD_UPDATE:       'world_update',
    GAME_OVER:          'game_over',
    GAME_OVER_SURVIVAL: 'game_over_survival',
    REJOIN_SUCCESS:     'rejoin_success',
    AUTO_UPGRADE:       'auto_upgrade',
    AUTO_SPAWN_STATUS:  'auto_spawn_status',

    // Survival
    SURVIVAL_WAVE:      'survival_wave',
    JESTER_BUFF:        'jester_buff',
    VOTE_START:         'vote_start',
    VOTE_UPDATE:        'vote_update',
    VOTE_END:           'vote_end',
    ENDLESS_VOTE_START: 'endless_vote_start',
    ENDLESS_VOTE_UPDATE:'endless_vote_update',
    ENDLESS_VOTE_END:   'endless_vote_end',
    ENDLESS_START:      'endless_start',

    // Chat
    CHAT_MSG:           'chat_msg',
    ACTIVE_ROOMS:       'active_rooms',
    PLAYERS_UPDATE:     'players_update',
    ROOM_PLAYERS:       'room_players',
};

export function on(event, fn) {
    if (!_listeners[event]) _listeners[event] = [];
    _listeners[event].push(fn);
}

export function off(event, fn) {
    if (!_listeners[event]) return;
    _listeners[event] = _listeners[event].filter(f => f !== fn);
}

function _emit(event, data) {
    if (!_listeners[event]) return;
    for (const fn of _listeners[event]) {
        try { fn(data); } catch(e) { console.error(`[NET] Event ${event} handler error:`, e); }
    }
}

// ─── Web Worker Setup ────────────────────────────────────────────────────────
let _worker = null;
let _workerReady = false;

function _initWorker() {
    try {
        _worker = new Worker('/src/game.worker.js');
        _workerReady = true;
        _worker.onmessage = (e) => {
            if (e.data.type !== 'RESULT') return;
            const processed = e.data.data;
            // Apply processed data to state
            applyWorldUpdate(processed);
            // Emit to renderer/ui with processed data
            _emit(Events.WORLD_UPDATE, processed);
        };
        _worker.onerror = (err) => {
            console.warn('[WORKER] Error — falling back to Main Thread:', err.message);
            _workerReady = false;
            _worker = null;
        };
        console.log('[WORKER] game.worker.js started ✅');
    } catch(e) {
        console.warn('[WORKER] Not supported, using Main Thread:', e.message);
        _workerReady = false;
        _worker = null;
    }
}

// ─── Socket Setup ─────────────────────────────────────────────────────────────
let socket = null;
let _pendingUpdate = null;
let _rafUpdatePending = false;

export function initSocket() {
    // [PORTAL] คำนวณ base path จาก URL ของโมดูลนี้เอง (import.meta.url) เช่น http://host/tower/src/network.js
    // เพื่อหา socket.io path ที่ตรงกับ server (เช่น /tower/socket.io) โดยไม่ต้อง hardcode
    let basePath = '';
    try {
        const modUrl = new URL('.', import.meta.url); // .../public/src/
        const p = modUrl.pathname.replace(/\/src\/?$/, ''); // ตัด '/src/' ท้ายออก → ได้ base ('' หรือ '/tower')
        basePath = p === '/' ? '' : p;
    } catch (e) {
        basePath = '';
    }

    socket = io({
        path: `${basePath}/socket.io`,
        reconnection:          true,
        reconnectionAttempts:  Infinity,
        reconnectionDelay:     1000,
        reconnectionDelayMax:  5000,
        timeout:               20000,
    });

    _bindSocketEvents();
    _startFreezeWatchdog();
    _initWorker(); // start Web Worker

    // Auto-rejoin on load
    window.addEventListener('load', () => {
        if (localStorage.getItem('intentional_exit') === '1') {
            localStorage.removeItem('intentional_exit');
            return;
        }
        setTimeout(() => { if (myPid) socket.emit('check_rejoin', myPid); }, 500);
    });

    // Page visibility — pause/resume
    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') {
            if (connection.lastUpdateTime > 0) connection.lastUpdateTime = Date.now();
            if (!socket.connected) socket.connect();
            if (session.rid && socket.connected) {
                setTimeout(() => { if (session.rid) socket.emit('check_rejoin', myPid); }, 800);
            }
        }
    });

    return socket;
}

// ─── Freeze Watchdog ──────────────────────────────────────────────────────────
function _startFreezeWatchdog() {
    connection.lastUpdateTime = Date.now();
    if (connection.freezeInterval) clearInterval(connection.freezeInterval);
    connection.freezeInterval = setInterval(() => {
        if (connection.lastUpdateTime === 0) return;
        const elapsed = Date.now() - connection.lastUpdateTime;
        _emit(Events.FREEZE, { frozen: elapsed > 12000 });
    }, 3000);
}

export function stopFreezeWatchdog() {
    connection.lastUpdateTime = 0;
    if (connection.freezeInterval) {
        clearInterval(connection.freezeInterval);
        connection.freezeInterval = null;
    }
    _emit(Events.FREEZE, { frozen: false });
}

// ─── Socket Event Bindings ────────────────────────────────────────────────────
function _bindSocketEvents() {

    socket.on('connect', () => {
        if (connection.freezeInterval) connection.lastUpdateTime = Date.now();
        if (session.rid) {
            setTimeout(() => { if (session.rid) socket.emit('check_rejoin', myPid); }, 300);
        }
        _emit(Events.CONNECTED);
    });

    socket.on('disconnect', () => {
        _emit(Events.DISCONNECTED);
    });

    // ── Lobby ──────────────────────────────────────────────────────────────────
    socket.on('room_created', d => {
        session.rid  = d.roomId;
        session.mode = d.mode || '1v1';
        _emit(Events.ROOM_CREATED, d);
    });

    socket.on('join_success', d => {
        session.rid  = d.roomId;
        session.mode = d.mode || session.mode;
        _emit(Events.JOIN_SUCCESS, d);
    });

    socket.on('update_lobby', d => {
        if (d.mode) session.mode = d.mode;
        // Find my side
        const me = d.players.find(p => p.id === socket.id);
        if (me) session.mySide = me.side;
        _emit(Events.LOBBY_UPDATE, d);
    });

    socket.on('auto_match_timer', d => {
        _emit(Events.AUTO_TIMER, d);
    });

    socket.on('error_msg', msg => {
        _emit(Events.ERROR, { msg });
    });

    socket.on('room_code_changed', d => {
        _emit(Events.ROOM_CODE_CHANGE, d);
    });

    // ── Game Start ─────────────────────────────────────────────────────────────
    socket.on('start_game', d => {
        session.mode      = d.mode;
        session.isPlaying = true;
        session.isSandbox = (d.mode === 'sandbox');
        const me = d.players.find(p => p.id === socket.id);
        if (me) {
            session.mySide     = me.side;
            economy._mySide    = me.side;
            if (d.mode === 'sandbox') session.sandboxSide = me.side;
        }
        // Configure worker with side + mode
        if (_worker && _workerReady) {
            _worker.postMessage({ type: 'CONFIG', data: { mySide: session.mySide, mode: d.mode } });
        }
        connection.lastUpdateTime = Date.now();
        _emit(Events.GAME_START, d);
    });

    // ── World Update (20 TPS from server) ─────────────────────────────────────
    socket.on('world_update', d => {
        connection.lastUpdateTime = Date.now();

        if (_worker && _workerReady) {
            // ── WORKER PATH — send to worker, result comes back via onmessage ──
            // Keep only latest packet (skip if worker still processing)
            _worker.postMessage({ type: 'PROCESS', data: d });
        } else {
            // ── FALLBACK — Main Thread (same as before) ──
            _pendingUpdate = d;
            if (!_rafUpdatePending) {
                _rafUpdatePending = true;
                requestAnimationFrame(() => {
                    _rafUpdatePending = false;
                    if (_pendingUpdate) {
                        applyWorldUpdate(_pendingUpdate);
                        _emit(Events.WORLD_UPDATE, _pendingUpdate);
                        _pendingUpdate = null;
                    }
                });
            }
        }
    });

    // ── Game Over ──────────────────────────────────────────────────────────────
    socket.on('game_over', d => {
        stopFreezeWatchdog();
        const won = d.winner === session.mySide;
        _emit(Events.GAME_OVER, { ...d, won });
    });

    socket.on('game_over_survival', d => {
        stopFreezeWatchdog();
        _emit(Events.GAME_OVER_SURVIVAL, d);
    });

    // ── Rejoin ─────────────────────────────────────────────────────────────────
    socket.on('rejoin_success', d => {
        session.rid       = d.roomId;
        session.mode      = d.mode;
        session.isPlaying = (d.status === 'playing');
        if (d.mySide) { session.mySide = d.mySide; economy._mySide = d.mySide; }
        session.isSandbox = (d.mode === 'sandbox');
        connection.lastUpdateTime = Date.now();
        // [FIX] Reset stale economy so old cooldowns/counts don't block spawn/upgrade
        // Server will send correct values in next world_update tick
        if (d.status === 'playing') {
            economy.energy        = 50;
            economy.level         = 0;
            economy.cooldowns     = {};
            economy.unitCounts    = {};
            economy.unitLimits    = {};
            economy.unitCosts     = {};
            economy.sideUnitCount = 0;
            // [FIX] Reset worker _unitStateMap — ป้องกัน unit counts เก่าค้างจาก session ก่อนหน้า
            if (_worker && _workerReady) {
                _worker.postMessage({ type: 'RESET' });
                // Re-config ทันทีหลัง reset เพื่อให้ worker รู้ side + mode ของห้องใหม่
                _worker.postMessage({ type: 'CONFIG', data: { mySide: d.mySide || 'left', mode: d.mode || '1v1' } });
            }
        }
        _emit(Events.REJOIN_SUCCESS, d);
    });

    // ── Auto ───────────────────────────────────────────────────────────────────
    socket.on('auto_upgrade', d => {
        _emit(Events.AUTO_UPGRADE, d);
    });

    socket.on('auto_status', d => {
        ui.autoSpawn = d.isAuto;
        _emit(Events.AUTO_SPAWN_STATUS, d);
    });

    // ── Survival ───────────────────────────────────────────────────────────────
    socket.on('survival_wave', d => {
        survival.wave        = d.wave;
        survival.zombiesLeft = d.count;
        _emit(Events.SURVIVAL_WAVE, d);
    });

    socket.on('jester_buff', d => {
        _emit(Events.JESTER_BUFF, d);
    });

    socket.on('survival_vote_start', d => {
        buffState.isVoting        = true;
        buffState.votedId         = null;
        buffState.currentVoteWave = d.wave || 1;
        _emit(Events.VOTE_START, d);
    });

    socket.on('survival_vote_update', d => {
        _emit(Events.VOTE_UPDATE, d);
    });

    socket.on('survival_vote_end', d => {
        buffState.isVoting = false;
        buffState.history.push({
            icon: d.buffIcon,
            name: d.buffName,
            desc: d.buffDesc,
            wave: buffState.currentVoteWave,
        });
        _emit(Events.VOTE_END, d);
    });

    // ── Wave Deadline ────────────────────────────────────────────────────────────
    socket.on('wave_deadline', d => {
        // Handled via world_update packet waveDeadlineSec/waveDeadlineMax
        // This event is just a notification — no action needed
    });

    // ── Chat ───────────────────────────────────────────────────────────────────
    socket.on('chat_msg', d => {
        _emit(Events.CHAT_MSG, d);
    });

    socket.on('active_rooms', list => {
        _emit(Events.ACTIVE_ROOMS, list);
    });

    socket.on('players_update', d => {
        _emit(Events.PLAYERS_UPDATE, d);
    });

    socket.on('room_players', d => {
        _emit(Events.ROOM_PLAYERS, d);
    });
    // [NEW] Auto-bot spawn float event
    socket.on('wave_clear_bonus', d => {
        _emit('wave_clear_bonus', d);
    });

    socket.on('endless_vote_start', d => { _emit(Events.ENDLESS_VOTE_START, d); });
    socket.on('endless_vote_update', d => { _emit(Events.ENDLESS_VOTE_UPDATE, d); });
    socket.on('endless_vote_end', d => { _emit(Events.ENDLESS_VOTE_END, d); });
    socket.on('endless_start', d => { _emit(Events.ENDLESS_START, d); });
socket.on('surv_speed_vote_update', d => { _emit('surv_speed_vote_update', d); });
socket.on('surv_speed_applied', d => { _emit('surv_speed_applied', d); });
socket.on('card_upgraded', d => { _emit('card_upgraded', d); });

    socket.on('energy_surge', d => { _emit('energy_surge', d); });
socket.on('auto_spawn_float', d => {
        _emit('auto_spawn_float', d);
    });
}

// ─── Emit Helpers (ให้ UI/renderer เรียกใช้) ─────────────────────────────────

export function castSurvSpeedVote(speed) {
socket.emit('surv_speed_vote', { roomId: session.rid, speed });
}

export function upgradeCard(type) {
socket.emit('upgrade_card', { roomId: session.rid, type });
}

export function castEndlessVote(roomId, choice) {
    socket.emit('endless_vote_cast', { roomId, choice });
}

export function createRoom(name, mode, difficulty) {
    // [FIX] ออกจากห้องเก่าก่อนเสมอ เพื่อป้องกัน pid ค้างในหลายห้อง
    if (session.rid) socket.emit('exit_game', session.rid);
    socket.emit('create_room', { name, mode, difficulty, pid: myPid });
}

export function joinRoom(roomId, name) {
    socket.emit('join_room', { roomId, name, pid: myPid });
}

export function setReady() {
    socket.emit('toggle_ready', session.rid);
}

export function selectSide(side) {
    socket.emit('select_side', { roomId: session.rid, side });
}

export function selectColor(color) {
    socket.emit('select_color', { roomId: session.rid, color });
}

export function startGame() {
    socket.emit('start_game', session.rid);
}

export function startSurvival() {
    socket.emit('start_survival', session.rid);
}

export function findMatch(name) {
    if (session.rid) socket.emit('exit_game', session.rid);
    socket.emit('find_match', { name, pid: myPid });
}

export function findMatch2v2(name) {
    if (session.rid) socket.emit('exit_game', session.rid);
    socket.emit('find_match_2v2', { name, pid: myPid });
}

export function cancelMatch() {
    socket.emit('cancel_match');
}

export function exitGame() {
    if (session.rid) socket.emit('exit_game', session.rid);
    localStorage.setItem('intentional_exit', '1');
    stopFreezeWatchdog();
    // Reset worker state
    if (_worker && _workerReady) _worker.postMessage({ type: 'RESET' });
    resetSession();
}

/**
 * spawnUnit — สั่ง spawn unit
 * ตรวจ cooldown + energy + limit ก่อนส่ง
 * return: 'ok' | 'cooldown' | 'energy' | 'limit'
 */
export function spawnUnit(type, forceSide = null) {
    const side = forceSide || session.sandboxSide;

    // Check cooldown
    const cd = economy.cooldowns[type] || 0;
    if (cd > 0) return 'cooldown';

    // Check limit
    const limit = economy.unitLimits[type] ?? UNIT_DEFAULT_LIMITS[type] ?? 3;
    const count = economy.unitCounts[type] || 0;
    if (count >= limit) return 'limit';

    // Check energy (skip in sandbox)
    if (!session.isSandbox) {
        const cost = economy.unitCosts[type] ?? UNIT_BASE_COSTS[type] ?? 999;
        if (economy.energy < cost) return 'energy';
        // Optimistic deduction
        economy.energy -= cost;
    }

    // Optimistic cooldown
    const cdMs = UNIT_SPAWN_CDS[type] || 2000;
    economy.cooldowns[type] = cdMs;

    socket.emit('spawn_request', {
        roomId: session.rid,
        type,
        side: session.isSandbox ? side : null,
    });

    return 'ok';
}

export function upgradeEnergy() {
 if (economy.level >= 5) return false;
 const cost = UPGRADE_COSTS[economy.level];
 if (economy.energy < cost) return false;
 economy.energy -= cost;
 economy.level = Math.min(5, (economy.level || 0) + 1);
 economy.maxEnergy = MAX_ENERGY_LEVELS[economy.level] || economy.maxEnergy;
 socket.emit('upgrade_energy', { roomId: session.rid });
 return true;
}

export function toggleAutoSpawn() {
    socket.emit('toggle_auto', { roomId: session.rid });
}

export function toggleSandboxSide() {
    session.sandboxSide = session.sandboxSide === 'left' ? 'right' : 'left';
    return session.sandboxSide;
}

export function castVote(buffId) {
    buffState.votedId = buffId;
    socket.emit('cast_vote', { roomId: session.rid, buffId });
}

export function votePopupClosed() {
    socket.emit('vote_popup_closed', session.rid);
}

export function sendChat(msg) {
    socket.emit('send_chat', { roomId: session.rid, msg });
}

export function changeRoomCode(newCode) {
    socket.emit('change_room_code', { roomId: session.rid, newCode });
}

export function updateViewport(bounds) {
    if (!session.rid || !socket.connected) return;
    socket.emit('update_viewport', bounds);
}

export function checkRejoin() {
    socket.emit('check_rejoin', myPid);
}

export function joinGame(roomId, name, side, color, slotIdx) {
    socket.emit('join_game', { roomId: roomId.trim().toUpperCase(), name, side, color, slotIdx, pid: myPid });
}

export function getActiveRooms() {
    if (socket && socket.connected) socket.emit('get_active_rooms');
}

export function getRoomPlayers(roomId) {
    if (socket && socket.connected) socket.emit('get_room_players', roomId);
}

// [NEW] Deck & Upgrade Network Functions
export function setLoadout(loadoutArray) {
    if (!session.rid) return;
    session.loadout = loadoutArray;
    socket.emit('set_loadout', { roomId: session.rid, loadout: loadoutArray });
}

export function upgradeUnitCard(type) {
    if (!session.rid) return;
    socket.emit('upgrade_unit_card', { roomId: session.rid, type });
}

// ─── Getters ─────────────────────────────────────────────────────────────────
export function getSocketId() {
    return socket ? socket.id : null;
}

export function isConnected() {
    return socket && socket.connected;
}
