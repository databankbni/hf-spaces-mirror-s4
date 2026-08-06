/**
 * game.worker.js — Web Worker: World Update Processor
 * =====================================================
 * วางที่ /public/src/game.worker.js
 *
 * รับ raw world_update packet จาก Main Thread
 * ทำงานหนักทั้งหมดบน Worker Thread:
 *   - Parse + validate unit array
 *   - Compute unitCounts per type/side
 *   - Compute economy values
 *   - Compute survival wave info
 *   - Diff dead units (removed list)
 *   - Spatial dedup ของ effect list
 *
 * ส่งผลลัพธ์ที่สะอาดกลับ Main Thread ด้วย Transferable (zero-copy)
 *
 * Main Thread ทำแค่:
 *   - รับ processed data
 *   - อัปเดต state
 *   - สั่ง PixiJS render
 */

'use strict';

// ─── Constants (copied เพราะ Worker ไม่ import ES module ได้ตรงๆ) ────────────
const UNIT_DEFAULT_LIMITS = {
    sword:8, bow:6, tank:4, mage:5, assassin:4,
    cannon:3, healer:3, sniper:3, pyro:4, freeze:4,
    exclusioner:3, necromancer:2, warlock:4, mortar:3,
};

const UNIT_BASE_COSTS = {
    sword:50, bow:80, tank:195, mage:215, assassin:155,
    cannon:375, healer:115, sniper:270, pyro:215, freeze:200,
    exclusioner:340, necromancer:390, warlock:295, mortar:420,
};

// ─── Worker State ─────────────────────────────────────────────────────────────
let _mySide = 'left';
let _mode   = '1v1';

// [FIX] Persistent unit state across ticks — key: id → {type, side}
// Server ส่ง d.u แบบ DELTA (เฉพาะ unit ที่เปลี่ยน) ไม่ใช่ full list
// ถ้า diff จาก delta → unit ที่อยู่นิ่งจะถูกคิดว่าตายไป → unit กระพริบ + count ลด
const _unitStateMap = new Map();

// ─── Message Handler ──────────────────────────────────────────────────────────
self.onmessage = function(e) {
    const { type, data } = e.data;

    switch (type) {

        // CONFIG — ตั้งค่า side + mode ก่อนเกมเริ่ม
        case 'CONFIG':
            _mySide = data.mySide || 'left';
            _mode   = data.mode   || '1v1';
            _unitStateMap.clear();
            break;

        // RESET — เคลียร์ state ระหว่างรอบ
        case 'RESET':
            _mySide = 'left';
            _mode   = '1v1';
            _unitStateMap.clear();
            break;

        // PROCESS — world_update packet หลัก
        case 'PROCESS':
            _processPacket(data);
            break;
    }
};

// ─── Main Processing ──────────────────────────────────────────────────────────
function _processPacket(d) {
    const t0 = performance.now();

    // ── 1. Unit processing ─────────────────────────────────────────────────────
    // d.u เป็น DELTA — เฉพาะ unit ที่เปลี่ยนแปลงใน tick นี้เท่านั้น
    // ต้องอัปเดต _unitStateMap ด้วย delta แล้วนับจาก Map ทั้งหมด ไม่ใช่จาก d.u
    const units = d.u || [];

    // อัปเดต persistent map ด้วย unit ที่ changed (new or updated)
    for (let i = 0; i < units.length; i++) {
        const u = units[i];
        // format: [id, type, side, x, y, hp, action, aimTarget, color, shield, owner, isBoss]
        _unitStateMap.set(u[0], { type: u[1], side: u[2] });
    }

    // ── 2. Apply removals — ใช้แค่ d.removed จาก server เท่านั้น ────────────
    // [FIX] ลบ diff logic เดิมออก เพราะ d.u เป็น delta ไม่ใช่ full list
    // การ diff จาก delta ทำให้ unit ที่อยู่นิ่ง (ไม่เปลี่ยน) ถูกคิดว่าตายไป
    const removed = d.removed || [];
    for (const id of removed) {
        _unitStateMap.delete(id);
    }

    // ── 2b. Sync กับ aliveFull ทุก 3 วิ — ลบ unit ที่ server ไม่รู้จักแล้ว ──
    if (d.aliveFull) {
        const aliveSet = new Set(d.aliveFull);
        for (const id of _unitStateMap.keys()) {
            if (!aliveSet.has(id)) _unitStateMap.delete(id);
        }
    }

    // ── 3. Compute unitCounts จาก persistent Map ทั้งหมด (ถูกต้อง 100%) ─────
    // [FIX] ถ้า server ส่ง myUnitCounts (owner-based) → ใช้เลย ถูกที่สุด
    // Fallback: นับจาก _unitStateMap ตาม side (อาจรวม unit ของผู้เล่นอื่นบน side เดียวกัน)
    let unitCounts;
    if (d.myUnitCounts && Object.keys(d.myUnitCounts).length >= 0) {
        unitCounts = d.myUnitCounts; // server-authoritative per-player count
    } else {
        unitCounts = {};
        for (const [, v] of _unitStateMap) {
            if (v.side === _mySide) {
                unitCounts[v.type] = (unitCounts[v.type] || 0) + 1;
            }
        }
    }

    // ── 3. Economy values ──────────────────────────────────────────────────────
    const economy = {
        energy:        d.myEng       ?? 0,
        maxEnergy:     d.myMaxEng    ?? 300,
        level:         d.myLvl       ?? 0,
        cooldowns:     d.myCds       ?? {},
        unitCosts:     d.costs       ?? {},
        unitLimits:    d.limits      ?? {},
        sideUnitCount: d.sideUnitCount ?? 0,
        maxSideUnits:  d.maxSideUnits  ?? 150,
        unitCounts,
    };

    // ── 4. Survival ────────────────────────────────────────────────────────────
    const survival = _mode === 'survival' ? {
        wave:            d.wave            ?? 0,
        zombiesLeft:     d.zombiesLeft      ?? 0,
        nextWaveSec:     d.nextWaveSec      ?? 0,
        waveDeadlineSec: d.waveDeadlineSec  ?? 0,
        waveDeadlineMax: d.waveDeadlineMax  ?? 60,
        isBossWave:      d.isBossWave       ?? false,
    } : null;

    // ── 5. Effects dedup + budget pre-filter ──────────────────────────────────
    const rawFx = d.fx || [];
    const fx    = _processFx(rawFx, units.length);

    // ── 6. Build result ────────────────────────────────────────────────────────
    const result = {
        // Pass-through (renderer needs these raw)
        u:         units,
        proj:      d.proj    || [],
        b:         d.b       || { left: 1000, right: 1000 },
        aliveFull: d.aliveFull || null,
        removed,
        fx,
        // Processed
        economy,
        survival,
        _processingMs: performance.now() - t0,
    };

    // Post back — no Transferable needed for JSON-style objects
    self.postMessage({ type: 'RESULT', data: result });
}

// ─── Effect pre-filter ────────────────────────────────────────────────────────
function _processFx(rawFx, unitCount) {
    if (!rawFx || rawFx.length === 0) return [];

    // Budget based on unit count
    const spriteBudget = unitCount > 80 ? 4
                       : unitCount > 60 ? 6
                       : 12;
    const cssBudget    = rawFx.length > 30 ? 4
                       : rawFx.length > 20 ? 8
                       : 99;

    // DMG batch (merge nearby damage numbers into one)
    const dmgBatch = {};
    const cellSz   = 40;
    for (const f of rawFx) {
        if (f.type !== 'dmg') continue;
        const k = `${(f.x / cellSz) | 0},${(f.y / cellSz) | 0}`;
        if (dmgBatch[k]) dmgBatch[k].v += f.val;
        else dmgBatch[k] = { x: f.x, y: f.y, v: f.val, _merged: true };
    }

    const out    = [];
    let sprites  = 0;
    let cssCount = 0;
    const dmgEmitted = new Set();

    for (const f of rawFx) {
        // DMG: emit merged version once per cell
        if (f.type === 'dmg') {
            const k = `${(f.x / cellSz) | 0},${(f.y / cellSz) | 0}`;
            if (!dmgEmitted.has(k) && dmgBatch[k]) {
                out.push({ type: 'dmg', x: dmgBatch[k].x, y: dmgBatch[k].y, val: dmgBatch[k].v });
                dmgEmitted.add(k);
            }
            continue;
        }

        // Heal — skip under load
        if (f.type === 'heal') {
            if (unitCount < 60 && cssCount < cssBudget) { out.push(f); cssCount++; }
            continue;
        }

        // Text/warp — always keep (important feedback)
        if (f.type === 'text' || f.type === 'warp') {
            out.push(f); cssCount++;
            continue;
        }

        // Priority 1: melee/bow/die (always within budget+3)
        if (f.type === 'die'  && sprites < spriteBudget + 2) { out.push(f); sprites++; continue; }
        if (f.type === 'bow_hit' && sprites < spriteBudget + 2) { out.push(f); sprites++; continue; }
        if (f.type === 'melee_slash' && sprites < spriteBudget + 3) { out.push(f); sprites++; continue; }

        // AOE rings — CSS budget
        if (f.type === 'aoe') {
            const isBigSprite = ['cannon','mortar','mage','mage_blast','impact','cuscher'].includes(f.t);
            if (isBigSprite) {
                if (sprites < spriteBudget) { out.push(f); sprites++; }
            } else {
                if (cssCount < cssBudget) { out.push(f); cssCount++; }
            }
            continue;
        }

        // Priority 3: special sprites
        if (sprites < spriteBudget) { out.push(f); sprites++; }
    }

    return out;
}
