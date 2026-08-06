/**
 * cleaner.js — Server-side Auto Garbage Collector
 * ================================================
 * ใส่ใน server.js:  require('./cleaner')(rooms, matchQueue, matchQueue2v2, io);
 *
 * ทำงานอัตโนมัติ:
 *  - ทุก  5 วิ  → ล้าง room ที่ว่างหรือค้าง + trim unit/projectile arrays ที่ dead
 *  - ทุก 30 วิ  → ล้าง matchQueue ที่ socket หลุด + log สรุปสถานะ
 *  - ทุก  2 นาที → force-close room ที่ไม่ active เกิน 5 นาที
 */

'use strict';

const TICK_FAST   =  5_000;   // 5 วิ — trim dead units / proj ใน room ที่ playing
const TICK_MED    = 30_000;   // 30 วิ — queue cleanup + log
const TICK_SLOW   = 120_000;  // 2 นาที — force-close ซอมบี้ rooms

const ROOM_IDLE_TIMEOUT = 5 * 60_000;  // 5 นาที ไม่มี activity → force close
const MAX_PROJ_STALE    = 600;          // [v3.0] เพิ่มจาก 500 รองรับ 125+ units
const MAX_DEAD_UNITS    = 50;           // [v3.0] เพิ่มจาก 30 รองรับการต่อสู้ขนาดใหญ่

module.exports = function startCleaner(rooms, matchQueue, matchQueue2v2, io) {

    // ── FAST TICK (5s) ────────────────────────────────────────────────────────
    setInterval(() => {
        const now = Date.now();

        for (const rid in rooms) {
            const room = rooms[rid];
            if (!room) continue;

            // 1. ห้องรอ (waiting) ที่ไม่มีคนเชื่อมต่อเกิน 60 วิ → ลบ
            if (room.status === 'waiting') {
                const connected = room.players.filter(p => !p.isBot && p.connected).length;
                if (connected === 0) {
                    if (!room._emptyAt) room._emptyAt = now;
                    if (now - room._emptyAt > 60_000) {
                        _deleteRoom(rooms, rid, io);
                        continue;
                    }
                } else {
                    room._emptyAt = null;
                }
            }

            if (room.status !== 'playing') continue;

            // 1b. ห้อง playing ที่ไม่มีผู้เล่นจริงเหลือ (มีแต่ AI) → ยุบใน 30 วิ
            const humanPlaying = room.players.filter(p => !p.isBot && p.connected).length;
            if (humanPlaying === 0) {
                if (!room._allBotAt) room._allBotAt = now;
                if (now - room._allBotAt > 30_000) {
                    console.log(`[CLEANER] Closing all-bot room: ${rid}`);
                    try { io.to(rid).emit('error_msg', 'Room closed due to no players'); } catch(e) {}
                    _deleteRoom(rooms, rid, io);
                    continue;
                }
            } else {
                room._allBotAt = null; // reset ถ้ามีคนกลับมา
            }

            // 2. Flush dead units — ถ้าค้างเกิน MAX_DEAD_UNITS ใน array
            const deadCount = room.units ? room.units.filter(u => u.dead).length : 0;
            if (deadCount > MAX_DEAD_UNITS && room.units) {
                room.units = room.units.filter(u => !u.dead);
            }

            // 3. Trim stale projectiles (เกิน cap)
            if (room.projectiles && room.projectiles.length > MAX_PROJ_STALE) {
                room.projectiles.splice(0, room.projectiles.length - MAX_PROJ_STALE);
            }

            // 4. ล้าง effects ที่ overflow (ไม่ควรเกิด แต่safety net)
            if (room.effects && room.effects.length > 200) {
                room.effects.splice(0, room.effects.length - 80);
            }

            // 5. _pendingRemoved ที่อาจค้าง
            if (room._pendingRemoved && room._pendingRemoved.length > 200) {
                room._pendingRemoved = [];
            }

            // 6. อัปเดต lastActivity
            room._lastActivity = now;
        }
    }, TICK_FAST);


    // ── MED TICK (30s) ────────────────────────────────────────────────────────
    setInterval(() => {
        const now = Date.now();

        // 1. ล้าง matchQueue ของ socket ที่หลุดไปแล้ว
        _cleanQueue(matchQueue,   io);
        _cleanQueue(matchQueue2v2, io);

        // 2. Log สรุปสถานะ
        const roomIds = Object.keys(rooms);
        const playing  = roomIds.filter(id => rooms[id].status === 'playing').length;
        const waiting  = roomIds.filter(id => rooms[id].status === 'waiting').length;
        const finished = roomIds.filter(id => rooms[id].status === 'finished').length;
        const totalUnits = roomIds.reduce((s, id) => s + ((rooms[id].units || []).filter(u => !u.dead).length), 0);
        const totalProj  = roomIds.reduce((s, id) => s + ((rooms[id].projectiles || []).length), 0);

        console.log(
            `[CLEANER] rooms=${roomIds.length} (play:${playing} wait:${waiting} fin:${finished})` +
            ` | units=${totalUnits} proj=${totalProj}` +
            ` | queue1v1=${matchQueue.length} queue2v2=${matchQueue2v2.length}`
        );

    }, TICK_MED);


    // ── SLOW TICK (2 min) ─────────────────────────────────────────────────────
    setInterval(() => {
        const now = Date.now();

        for (const rid in rooms) {
            const room = rooms[rid];
            if (!room) continue;
            if (room.status !== 'playing') continue;

            // Force-close room ที่ไม่มี activity นาน เกินไป (คือ game loop ไม่ได้รัน หรือ client ทิ้งไว้)
            const lastAct = room._lastActivity || room._startTime || now;
            if (now - lastAct > ROOM_IDLE_TIMEOUT) {
                console.warn(`[CLEANER] Force-close idle room: ${rid} (idle ${Math.round((now-lastAct)/1000)}s)`);
                try {
                    io.to(rid).emit('error_msg', 'Room closed due to inactivity');
                } catch(e) {}
                _deleteRoom(rooms, rid, io);
            }

            // Force-clear _unitMap ที่อาจโตขึ้นเรื่อยๆ (125×2 sides + skeletons)
            if (room._unitMap && room._unitMap.size > 600) {
                room._unitMap.clear();
            }
        }

    }, TICK_SLOW);


    // ── Helpers ───────────────────────────────────────────────────────────────
    function _deleteRoom(rooms, rid, io) {
        const room = rooms[rid];
        if (!room) return;
        // ล้างข้อมูลก่อน delete ให้ GC เก็บได้ทันที
        room.units        = [];
        room.projectiles  = [];
        room.effects      = [];
        room.players      = [];
        if (room._unitMap) { room._unitMap.clear(); room._unitMap = null; }
        if (room.voteTimer) { clearTimeout(room.voteTimer); room.voteTimer = null; }
        delete rooms[rid];
    }

    function _cleanQueue(queue, io) {
        if (!queue || !queue.length) return;
        for (let i = queue.length - 1; i >= 0; i--) {
            const entry = queue[i];
            const sock = io.sockets.sockets.get(entry.id);
            if (!sock || !sock.connected) {
                queue.splice(i, 1);
            }
        }
    }

    console.log('[CLEANER] Auto garbage collector started ✅');
};
