/**
 * state.js — Centralized Game State
 * ===================================
 * Single source of truth สำหรับ client ทั้งหมด
 * ทุก module import จากที่นี่ ไม่มี global variable กระจาย
 */

'use strict';

// ─── Persistent ID (localStorage) ────────────────────────────────────────────
let _pid = localStorage.getItem('battle_uuid');
if (!_pid) {
    _pid = 'p_' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('battle_uuid', _pid);
}
export const myPid = _pid;

// ─── Game Session State ───────────────────────────────────────────────────────
export const session = {
loadout: [],
    rid:          null,   // room id
    mySide:       null,   // 'left' | 'right'
    mode:         '1v1',  // '1v1' | '2v2' | 'survival' | 'bot' | 'sandbox'
    isSandbox:    false,
    sandboxSide:  'left',
    isPlaying:    false,
};

// ─── Player Economy ───────────────────────────────────────────────────────────
export const economy = {
cardLevels: {},
    energy:       0,
    maxEnergy:    300,
    level:        0,       // energy upgrade level 0-5
    cooldowns:    {},      // type → remaining ms
    unitCounts:   {},      // type → current count on my side
    _mySide:      null,    // set from session.mySide on game start
    unitLimits:   {},      // type → effective limit (with buffs)
    unitCosts:    {},      // type → effective cost (with buffs)
    sideUnitCount: 0,
    maxSideUnits:  150,    // [v4] เพิ่มเป็น 150
};

// ─── World State (latest from server) ────────────────────────────────────────
export const world = {
    units:        [],     // latest unit array from server
    projectiles:  [],     // latest projectile array
    effects:      [],     // latest fx array
    bases:        { left: 1000, right: 1000 },
    removed:      [],     // unit IDs removed this tick
    aliveFull:    null,
};

// ─── Survival State ───────────────────────────────────────────────────────────
export const survival = {
    wave:             0,
    zombiesLeft:      0,
    nextWaveSec:      0,
    waveDeadlineSec:  0,
    waveDeadlineMax:  60,
    isBossWave:       false,
};

// ─── Buff System ─────────────────────────────────────────────────────────────
export const buffState = {
    history:          [],   // { icon, name, desc, wave }
    currentVoteWave:  1,
    votedId:          null,
    isVoting:         false,
};

// ─── UI / Quality ─────────────────────────────────────────────────────────────
export const ui = {
    quality:          'high',   // 'high' | 'low' | 'ultra'
    autoSpawn:        false,
    pendingAction:    null,     // action waiting for quality choice
    lastCastTime:     0,
};

// ─── Camera / Viewport ────────────────────────────────────────────────────────
export const viewport = {
    x:      0,
    y:      0,
    scale:  1,
};

// ─── Watchdog / Connection ────────────────────────────────────────────────────
export const connection = {
    lastUpdateTime:     0,
    freezeInterval:     null,
    isReconnecting:     false,
};

// ─── RESET ────────────────────────────────────────────────────────────────────
/**
 * resetSession — เรียกทุกครั้งที่กลับเมนู
 * ล้าง state ทั้งหมดกลับสู่ default
 */
export function resetSession() {
    // session
    session.rid         = null;
    session.mySide      = null;
    session.mode        = '1v1';
    session.isSandbox   = false;
    session.sandboxSide = 'left';
    session.isPlaying   = false;

    // economy
    economy.energy       = 0;
    economy.maxEnergy    = 300;
    economy.level        = 0;
    economy.cooldowns    = {};
    economy.unitCounts   = {};
    economy._mySide      = null;
    economy.unitLimits   = {};
    economy.unitCosts    = {};
    economy.sideUnitCount = 0;
    economy.maxSideUnits  = 150; // [v4]

    // world
    world.units        = [];
    world.projectiles  = [];
    world.effects      = [];
    world.bases        = { left: 1000, right: 1000 };
    world.removed      = [];
    world.aliveFull    = null;

    // survival
    survival.wave            = 0;
    survival.zombiesLeft     = 0;
    survival.nextWaveSec     = 0;
    survival.waveDeadlineSec = 0;
    survival.waveDeadlineMax = 60;
    survival.isBossWave      = false;

    // buff
    buffState.history         = [];
    buffState.currentVoteWave = 1;
    buffState.votedId         = null;
    buffState.isVoting        = false;

    // ui
    ui.autoSpawn   = false;
    ui.lastCastTime = 0;

    // viewport
    viewport.x     = 0;
    viewport.y     = 0;
    viewport.scale = 1;

    // connection
    connection.lastUpdateTime  = 0;
    connection.isReconnecting  = false;
}

/**
 * applyWorldUpdate — อัปเดต world state จาก server packet
 */
export function applyWorldUpdate(d) {
    // d can come from Worker (pre-processed) or raw packet (fallback Main Thread)
    if (d.u)       world.units        = d.u;
    if (d.proj)    world.projectiles   = d.proj;
    if (d.fx)      world.effects       = d.fx;
    if (d.b)       world.bases         = d.b;
    if (d.removed) world.removed       = d.removed;
    if (d.aliveFull) world.aliveFull   = d.aliveFull;

    // ── Economy — worker sends d.economy, fallback sends raw fields ──
    if (d.economy) {
        // Worker pre-processed path (faster)
        const ec = d.economy;
        if (ec.energy       !== undefined) economy.energy        = ec.energy;
        if (ec.maxEnergy    !== undefined) economy.maxEnergy     = ec.maxEnergy;
        if (ec.level        !== undefined) economy.level         = ec.level;
        if (ec.cooldowns)                  economy.cooldowns     = ec.cooldowns;
        if (ec.unitCosts)                  economy.unitCosts     = ec.unitCosts;
        if (ec.unitLimits)                 economy.unitLimits    = ec.unitLimits;
        if (ec.sideUnitCount !== undefined) economy.sideUnitCount = ec.sideUnitCount;
        if (ec.maxSideUnits  !== undefined) economy.maxSideUnits  = ec.maxSideUnits;
        if (ec.unitCounts)                 economy.unitCounts    = ec.unitCounts;
    } else {
        // Raw packet fallback path (Main Thread)
        if (d.myEng    !== undefined) economy.energy        = d.myEng;
        if (d.myMaxEng !== undefined) economy.maxEnergy     = d.myMaxEng;
        if (d.myLvl    !== undefined) economy.level         = d.myLvl;
        if (d.myCds)                  economy.cooldowns     = d.myCds;
        if (d.costs)                  economy.unitCosts     = d.costs;
        if (d.limits)                 economy.unitLimits    = d.limits;
        if (d.sideUnitCount !== undefined) economy.sideUnitCount = d.sideUnitCount;
        if (d.maxSideUnits  !== undefined) economy.maxSideUnits  = d.maxSideUnits;
        // [FIX] Use server-authoritative per-player counts when available
        if (d.myUnitCounts) {
            economy.unitCounts = d.myUnitCounts;
        } else if (d.u) {
            // Fallback: compute from delta (less accurate with multi-player on same side)
            const _counts = {};
            const _side   = economy._mySide;
            for (let _i = 0; _i < d.u.length; _i++) {
                const _u = d.u[_i];
                if (_u[2] === _side) { const _t = _u[1]; _counts[_t] = (_counts[_t]||0)+1; }
            }
            economy.unitCounts = _counts;
        }
    }

    // ── Survival — worker sends d.survival ──
    if (d.survival) {
        const sv = d.survival;
        if (sv.wave            !== undefined) survival.wave            = sv.wave;
        if (sv.zombiesLeft     !== undefined) survival.zombiesLeft     = sv.zombiesLeft;
        if (sv.nextWaveSec     !== undefined) survival.nextWaveSec     = sv.nextWaveSec;
        if (sv.waveDeadlineSec !== undefined) survival.waveDeadlineSec = sv.waveDeadlineSec;
        if (sv.waveDeadlineMax !== undefined) survival.waveDeadlineMax = sv.waveDeadlineMax;
        if (sv.isBossWave      !== undefined) survival.isBossWave      = sv.isBossWave;
    } else {

        // Raw fallback survival path
        if (session.mode === 'survival') {
            if (d.wave              !== undefined) survival.wave            = d.wave;
            if (d.zombiesLeft       !== undefined) survival.zombiesLeft     = d.zombiesLeft;
            if (d.nextWaveSec       !== undefined) survival.nextWaveSec     = d.nextWaveSec;
            if (d.waveDeadlineSec   !== undefined) survival.waveDeadlineSec = d.waveDeadlineSec;
            if (d.waveDeadlineMax   !== undefined) survival.waveDeadlineMax = d.waveDeadlineMax;
            if (d.isBossWave        !== undefined) survival.isBossWave      = d.isBossWave;
        }
    }
}

// ─── CONSTANTS (shared across all modules) ───────────────────────────────────
export const WORLD_W = 1600;
export const WORLD_H = 900;

export const MAX_ENERGY_LEVELS = [300, 450, 600, 800, 1000, 1500];
export const UPGRADE_COSTS     = [100, 180, 280, 400, 600];

// [NEW] ราคาอัปเกรดการ์ดหน่วย (Lv.0→1, 1→2, ... 4→5) ต้องตรงกับ UNIT_UPGRADE_COSTS ฝั่ง server.js
export const UNIT_UPGRADE_COSTS = [50, 120, 250, 500, 1000];

// [NEW] สีกรอบการ์ดตามระดับ (index 0 = Lv.0 ... index 5 = Lv.5)
export const CARD_LEVEL_COLORS = ['#8b949e', '#3fb950', '#58a6ff', '#bc8cff', '#f0883e', '#e3b341'];

export const UNIT_ICONS = {
    sword:       '⚔️',
    bow:         '🏹',
    tank:        '🛡️',
    mage:        '🔮',
    assassin:    '🥷',
    cannon:      '💣',
    healer:      '⚕️',
    sniper:      '🔫',
    pyro:        '🔥',
    freeze:      '❄️',
    exclusioner: '🪓',
    necromancer: '🧙',
    skeleton:    '💀',
    warlock:     '⚡',
    mortar:      '💣💥',
    jester:      '🎭',
    hacker:      '💻',
};

const _ICON_BASE = 'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/';
export const UNIT_ICON_URLS = {
    sword:       _ICON_BASE + 'Sword.png?download=true',
    bow:         _ICON_BASE + 'Archer.png?download=true',
    tank:        _ICON_BASE + 'Tank.png?download=true',
    mage:        _ICON_BASE + 'Mage.png?download=true',
    assassin:    _ICON_BASE + 'Assasin.png?download=true',
    cannon:      _ICON_BASE + 'Cannon.png?download=true',
    healer:      _ICON_BASE + 'Heal.png?download=true',
    sniper:      _ICON_BASE + 'Sniper.png?download=true',
    pyro:        _ICON_BASE + 'Pyromancer.png?download=true',
    freeze:      _ICON_BASE + 'Freezer.png?download=true',
    exclusioner: _ICON_BASE + 'Exclusioner.png?download=true',
    necromancer: _ICON_BASE + 'Necromanser.png?download=true',
    warlock:     _ICON_BASE + 'Warlock.png?download=true',
    mortar:      _ICON_BASE + 'Mortar.png?download=true',
    hacker:      _ICON_BASE + 'Hacker.png?download=true',
};

export const UNIT_NAMES = {
    sword:       'Sword',
    bow:         'Archer',
    tank:        'Tank',
    mage:        'Mage',
    assassin:    'Assassin',
    cannon:      'Cannon',
    healer:      'Healer',
    sniper:      'Sniper',
    pyro:        'Pyro',
    freeze:      'Freeze',
    exclusioner: 'Exclusioner',
    necromancer: 'Necro',
    skeleton:    'Skeleton',
    warlock:     'Warlock',
    mortar:      'Mortar',
    hacker:      'Hacker',
};

export const UNIT_DEFAULT_LIMITS = {
    sword: 8, bow: 6, tank: 4, mage: 5, assassin: 4,
    cannon: 3, healer: 3, sniper: 3, pyro: 4, freeze: 4,
    exclusioner: 3, necromancer: 2, warlock: 4, mortar: 3, hacker: 2,
};

export const UNIT_SPAWN_CDS = {
    sword: 1500, bow: 2000, tank: 3500, mage: 3000,
    assassin: 2500, cannon: 3500, healer: 2500, sniper: 4500,
    pyro: 3000, freeze: 2500, exclusioner: 3500,
    necromancer: 4000, warlock: 3000, mortar: 3500, hacker: 5000,
};

export const UNIT_BASE_COSTS = {
    sword: 50, bow: 80, tank: 195, mage: 215, assassin: 155,
    cannon: 375, healer: 115, sniper: 270, pyro: 215, freeze: 200,
    exclusioner: 340, necromancer: 390, warlock: 295, mortar: 420, hacker: 600,
};

export const SPAWNABLE_TYPES = [
    'sword','bow','tank','healer','assassin','mage','warlock',
    'sniper','cannon','pyro','freeze','exclusioner','necromancer','mortar','hacker',
];

// Sprite sheet URLs
const _BASE = 'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/';
const _DIE  = 'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/';

export const SPRITE_URLS = {
    archerAttack:     _BASE + 'ArcherAttack.png?download=true',
    assassinSmoke:    _BASE + 'AssasinSmoke.png?download=true',
    assassinBlink:    _BASE + 'Assasinblink.png?download=true',
    cannonAttack:     _BASE + 'CannonAttack.png?download=true',
    mageAttack:       _BASE + 'MageAttack.png?download=true',
    mageShield:       _BASE + 'MageShieldBreak.png?download=true',
    meleeSlash:       _BASE + 'MeleeSlash.png?download=true',
    necroSummon:      _BASE + 'NecroSummom.png?download=true',
    tankImpact:       _BASE + 'TankImpact.png?download=true',
    tankImpactEffect: _BASE + 'TankImpactEffect.png?download=true',
    warlockShock:     _BASE + 'WarlockShock.png?download=true',
    dieEffect:        _DIE  + 'DieEffect.png?download=true',
    mortarAttack:     _DIE  + 'MortarAttack.png?download=true',
    cuscher:          _DIE  + 'Cuscher.png?download=true',
};

export const SPRITE_LAYOUTS = {
    archerAttack:     { cols: 5,  rows: 3 },  // 470×248 → frame 94×83
    assassinSmoke:    { cols: 12, rows: 1 },
    assassinBlink:    { cols: 5,  rows: 4 },  // [UPDATED] 387×303 → frame 77×76
    cannonAttack:     { cols: 13, rows: 1 },
    mageAttack:       { cols: 9,  rows: 1 },
    mageShield:       { cols: 14, rows: 1 },
    meleeSlash:       { cols: 7,  rows: 1 },
    necroSummon:      { cols: 13, rows: 1 },
    tankImpact:       { cols: 7,  rows: 1 },
    tankImpactEffect: { cols: 11, rows: 1 },
    warlockShock:     { cols: 7,  rows: 1 },
    dieEffect:        { cols: 15, rows: 9 },
    mortarAttack:     { cols: 5,  rows: 1 },  // [UPDATED] 2000×500 → frame 400×500
    cuscher:          { cols: 7,  rows: 1 },  // [UPDATED] 2000×500 → frame 286×500
};
