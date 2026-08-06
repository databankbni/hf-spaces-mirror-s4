/**
 * renderer.js — PixiJS Instanced Renderer v3.0
 * ==============================================
 * Sprite-based instanced rendering:
 *  - Shared circle texture + sprite.tint  → 1-2 GPU draw calls for ALL units
 *  - Single HP batch Graphics             → 4 GPU draw calls for ALL HP bars
 *  - Single overlay batch Graphics        → 3 GPU draw calls for stun/shield/aim
 *  - Grouped projectile batch Graphics    → ~6 draw calls (one per color)
 *  Total: ~15 GPU draw calls vs 2000+ before
 */

'use strict';

import {
    WORLD_W, WORLD_H,
    UNIT_ICONS, UNIT_ICON_URLS, SPRITE_URLS, SPRITE_LAYOUTS,
    session, world, survival, economy, viewport,
} from './state.js';
import { on, Events, updateViewport } from './network.js';

// ── Manual sprite frame coords ────────────────────────────────────────────────
const _MORTAR_FRAMES = [
    {sx:87,  sy:182, sw:242, sh:207},
    {sx:378, sy:169, sw:264, sh:222},
    {sx:704, sy:99,  sw:344, sh:303},
    {sx:1086,sy:68,  sw:386, sh:364},
    {sx:1507,sy:49,  sw:406, sh:383},
];
const _CUSCHER_FRAMES = [
    {sx:45,  sy:153, sw:164, sh:188},
    {sx:237, sy:115, sw:228, sh:264},
    {sx:504, sy:83,  sw:312, sh:325},
    {sx:834, sy:65,  sw:345, sh:365},
    {sx:1212,sy:66,  sw:352, sh:362},
    {sx:1608,sy:84,  sw:347, sh:340},
];
const _BASE = 'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/TowerEffect/';
const _DIE  = 'https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/';

// ── Unit visual config ────────────────────────────────────────────────────────
const UNIT_COLORS = {
    sword:0x3b82f6, bow:0x22c55e, tank:0x6b7280, mage:0xa855f7,
    assassin:0x818cf8, cannon:0xf97316, healer:0xec4899, sniper:0x06b6d4,
    pyro:0xef4444, freeze:0x93c5fd, exclusioner:0xfbbf24,
    necromancer:0x4ade80, skeleton:0x9ca3af, warlock:0x8b5cf6,
    mortar:0xf59e0b, jester:0xc026d3, hacker:0x00ff88,
    _zombie:0x16a34a, _boss:0xff2222,
};
const UNIT_SIZES = {
    sword:14, bow:12, tank:18, mage:14, assassin:12,
    cannon:18, healer:13, sniper:13, pyro:14, freeze:13,
    exclusioner:15, necromancer:15, skeleton:11, warlock:14,
    mortar:16, jester:20, hacker:13,
};
const PROJ_COLORS = {
    bow:0x86efac, mage:0xc084fc, cannon:0xfb923c, sniper:0xfde047,
    freeze:0xbae6fd, exclusioner:0xfcd34d, mortar:0xf97316,
    pyro:0xf87171, default:0xffffff,
};

// ── Unit emojis ───────────────────────────────────────────────────────────────
const EMOJI_MAP = {
    sword:'⚔️', bow:'🏹', tank:'🛡️', mage:'🔮', assassin:'🥷',
    cannon:'💣', healer:'⚕️', sniper:'🔫', pyro:'🔥', freeze:'❄️',
    exclusioner:'🪓', necromancer:'🧙', skeleton:'💀', warlock:'⚡',
    mortar:'💥', jester:'🎭', hacker:'💻',
};
const UACT_ATTACK = 2;
const UACT_STUN   = 3;

// ── Module state ──────────────────────────────────────────────────────────────
let app           = null;
let _stage        = null;
let _mapLayer     = null;
let _unitLayer    = null;
let _emojiLayer   = null;  // PIXI.Text emojis above each unit
let _hpBatch      = null;
let _overlayBatch = null;
let _projBatch    = null;
let _fxLayer      = null;
let _hackerBeams  = null; // hacker beam links drawn each frame

// Shared textures (created once, reused)
let _circleTexture = null;
let _tankTexture   = null;
let _bossTexture   = null;

// Unit map: id → {sp, emojiTxt, _type, _side, _maxHp, _hp, _sz, _col, _boss, _cx, _cy, _stun, _shield, _aiming, _attacking}
const _units   = new Map();
const _sprPool = [];       // recycled Sprites
const _txtPool = [];       // recycled PIXI.Text for emojis
const SP_MAX   = 300;
const TXT_MAX  = 300;

// Interpolation: id → {tx,ty,sx,sy,t}
const _interp  = new Map();
const TICK_MS  = 50;
const SNAP_SQ  = 120*120;

// AOE rings
const _aoeRings = [];

// Icon sprite pool (replaces emoji text on units)
const _iconPool = [];
const ICON_MAX  = 300;

// FX sprite-sheet animation
let _fxCanvas    = null;
let _fxCtx       = null;
const SPRITE_CACHE = {};
const FRAME_CACHE  = {};
const SP_POOL_SIZE = 64;
const _statePool   = [];
const _activeAnims = [];
let _rafRunning    = false;
// [FIX] Track positions that already have a die animation playing (cell key → expiry time)
// Prevents multiple overlapping die animations at same spot that look like looping
const _dieCooldownMap = new Map();

for (let _i=0; _i<SP_POOL_SIZE; _i++) {
    _statePool.push({ url:'', frames:null, frame:0, frameStart:0, frameCount:0,
        dx:0, dy:0, dw:80, dh:80, flip:false, msPerFrame:50, nextAt:0, angleDeg:null });
}
const _sGet = () => _statePool.length > 0 ? _statePool.pop() : null;
const _sReturn = s => { s.angleDeg=null; _statePool.push(s); };

// ─── initRenderer ─────────────────────────────────────────────────────────────
export function initRenderer(canvasContainer) {
    app = new PIXI.Application({
        resizeTo:        canvasContainer,
        backgroundColor: 0x111820,  // matches new map background
        antialias:       false,
        powerPreference: 'high-performance',
        resolution:      Math.min(window.devicePixelRatio || 1, 2),
        autoDensity:     true,
    });

    canvasContainer.appendChild(app.view);
    app.view.style.cssText = 'position:absolute;top:0;left:0;width:100%;height:100%;';
    app.view.id = 'pixi-canvas';

    _stage        = app.stage;
    _mapLayer     = new PIXI.Container(); _stage.addChild(_mapLayer);
    _unitLayer    = new PIXI.Container(); _stage.addChild(_unitLayer);
    _emojiLayer   = new PIXI.Container(); _stage.addChild(_emojiLayer);  // above units
    _hpBatch      = new PIXI.Graphics();  _stage.addChild(_hpBatch);
    _overlayBatch = new PIXI.Graphics();  _stage.addChild(_overlayBatch);
    _projBatch    = new PIXI.Graphics();  _stage.addChild(_projBatch);
    _hackerBeams  = new PIXI.Graphics();  _stage.addChild(_hackerBeams); // hacker link beams
    _fxLayer      = new PIXI.Container(); _stage.addChild(_fxLayer);

    _buildTextures();
    _initFxCanvas(canvasContainer);
    _drawMap();

    on(Events.WORLD_UPDATE, _onWorldUpdate);
    on(Events.GAME_START,   _onGameStart);

    app.ticker.add(_tick);
    setInterval(_syncViewport, 500);
    setInterval(_autoCleanup,  2000);  // aggressive GC every 2s

    return app;
}

// ─── Build shared unit textures with visual depth ─────────────────────────────
function _buildTextures() {
    // ── CIRCLE — outer glow + body + shadow bottom + bright highlight top ──────
    const cg = new PIXI.Graphics();
    // Outer soft halo
    cg.lineStyle(4, 0xffffff, 0.18);
    cg.drawCircle(0, 0, 17);
    // Main filled body
    cg.lineStyle(2.5, 0xffffff, 0.9);
    cg.beginFill(0xffffff, 0.88);
    cg.drawCircle(0, 0, 14);
    cg.endFill();
    // Bottom shadow hemisphere (depth)
    cg.beginFill(0x000000, 0.32);
    cg.drawEllipse(0, 5, 11, 8);
    cg.endFill();
    // Top highlight crescent (3D effect)
    cg.beginFill(0xffffff, 0.60);
    cg.drawEllipse(-2, -5, 7, 5);
    cg.endFill();
    _circleTexture = app.renderer.generateTexture(cg, {
        resolution: 1,
        region: new PIXI.Rectangle(-22,-22,44,44),
    });
    cg.destroy();

    // ── TANK — circle like other units (just bigger) ──────────────────────────
    // Reuse circle texture; tank's larger size comes from UNIT_SIZES[tank]=18 scale
    _tankTexture = _circleTexture;

    // ── BOSS (diamond — spiky, high contrast) ─────────────────────────────────
    const bg = new PIXI.Graphics();
    // Outer danger ring
    bg.lineStyle(3, 0xffffff, 0.18);
    bg.drawCircle(0, 0, 22);
    // Diamond body
    bg.lineStyle(2.5, 0xffffff, 1.0);
    bg.beginFill(0xffffff, 0.92);
    bg.drawPolygon([0,-19, 16,0, 0,19, -16,0]);
    bg.endFill();
    // Shadow bottom half
    bg.beginFill(0x000000, 0.35);
    bg.drawPolygon([0,0, 16,0, 0,19, -16,0]);
    bg.endFill();
    // Top highlight
    bg.beginFill(0xffffff, 0.55);
    bg.drawPolygon([-5,-19, 16,0, 0,-8, -16,0]);
    bg.endFill();
    _bossTexture = app.renderer.generateTexture(bg, {
        resolution: 1,
        region: new PIXI.Rectangle(-27,-27,54,54),
    });
    bg.destroy();
}

// ─── Map drawing ──────────────────────────────────────────────────────────────
function _drawMap() {
    _mapLayer.removeChildren();

    // ── Full background ────────────────────────────────────────────────────────
    const bg = new PIXI.Graphics();
    bg.beginFill(0x111820);
    bg.drawRect(0, 0, WORLD_W, WORLD_H);
    bg.endFill();
    _mapLayer.addChild(bg);

    // ── Battle zone (slightly lighter band in the middle) ─────────────────────
    const BZ_Y = WORLD_H * 0.25;
    const BZ_H = WORLD_H * 0.50;

    const zone = new PIXI.Graphics();
    zone.beginFill(0x1a2232);
    zone.drawRect(0, BZ_Y, WORLD_W, BZ_H);
    zone.endFill();
    _mapLayer.addChild(zone);

    // Subtle grid on battle zone
    const grid = new PIXI.Graphics();
    grid.lineStyle(1, 0x243040, 0.5);
    for (let x=200; x<WORLD_W; x+=200) {
        grid.moveTo(x, BZ_Y); grid.lineTo(x, BZ_Y+BZ_H);
    }
    for (let y=BZ_Y+BZ_H/4; y<BZ_Y+BZ_H; y+=BZ_H/4) {
        grid.moveTo(0, y); grid.lineTo(WORLD_W, y);
    }
    _mapLayer.addChild(grid);

    // Top and bottom border lines (gray)
    const borderTop = new PIXI.Graphics();
    borderTop.lineStyle(2, 0x4a5568, 0.8);
    borderTop.moveTo(0, BZ_Y); borderTop.lineTo(WORLD_W, BZ_Y);
    _mapLayer.addChild(borderTop);

    const borderBot = new PIXI.Graphics();
    borderBot.lineStyle(2, 0x4a5568, 0.8);
    borderBot.moveTo(0, BZ_Y+BZ_H); borderBot.lineTo(WORLD_W, BZ_Y+BZ_H);
    _mapLayer.addChild(borderBot);

    // ── Center divider — the signature gray line ───────────────────────────────
    const cx = WORLD_W/2, cy = BZ_Y + BZ_H/2;

    // Glow behind
    const cglow = new PIXI.Graphics();
    cglow.lineStyle(12, 0x94a3b8, 0.08);
    cglow.moveTo(cx, BZ_Y); cglow.lineTo(cx, BZ_Y+BZ_H);
    _mapLayer.addChild(cglow);

    // Main gray line
    const cline = new PIXI.Graphics();
    cline.lineStyle(2, 0x94a3b8, 0.55);
    cline.moveTo(cx, BZ_Y); cline.lineTo(cx, BZ_Y+BZ_H);
    _mapLayer.addChild(cline);

    // Center diamond marker
    const dm = new PIXI.Graphics();
    dm.lineStyle(1, 0x94a3b8, 0.6);
    dm.beginFill(0x94a3b8, 0.1);
    dm.drawPolygon([cx,cy-14, cx+10,cy, cx,cy+14, cx-10,cy]);
    dm.endFill();
    _mapLayer.addChild(dm);

    // ── Map border — visible frame around the battle area ─────────────────────
    const border = new PIXI.Graphics();
    border.lineStyle(3, 0x4a5568, 0.9);
    border.drawRect(1, 1, WORLD_W-2, WORLD_H-2);
    // Inner corner accents
    border.lineStyle(2, 0x667eea, 0.5);
    const cs = 30; // corner size
    [[0,0,1,0,0,1],[WORLD_W,0,-1,0,0,1],[0,WORLD_H,1,0,0,-1],[WORLD_W,WORLD_H,-1,0,0,-1]].forEach(([x,y,dx1,dy1,dx2,dy2])=>{
        border.moveTo(x+dx1*cs,y); border.lineTo(x,y); border.lineTo(x,y+dy2*cs);
    });
    _mapLayer.addChild(border);

    // ── Bases ─────────────────────────────────────────────────────────────────
    _drawBase(80,           WORLD_H/2, 0x3b82f6, 'left');
    _drawBase(WORLD_W-80,   WORLD_H/2, 0xef4444, 'right');
}

function _drawBase(x, y, color, side) {
    const c = new PIXI.Container();
    c.name = `base_${side}`;
    c.position.set(x, y);
    const body = new PIXI.Graphics();
    body.lineStyle(3, color, 0.85);
    body.beginFill(color, 0.2);
    body.drawRoundedRect(-32,-44,64,88,10);
    body.endFill();
    c.addChild(body);
    const hpBg = new PIXI.Graphics();
    hpBg.beginFill(0x111820);
    hpBg.drawRoundedRect(-30,48,60,9,4);
    hpBg.endFill();
    hpBg.name='hpBg';
    c.addChild(hpBg);
    const hpFill = new PIXI.Graphics();
    hpFill.name='hpFill';
    hpFill.position.set(-30,48);
    _baseHp(hpFill, 60, color);
    c.addChild(hpFill);
    const icon = new PIXI.Text('🏰', new PIXI.TextStyle({fontSize:30}));
    icon.anchor.set(0.5);
    c.addChild(icon);
    _mapLayer.addChild(c);
}

function _baseHp(g, w, color) {
    g.clear();
    g.beginFill(color, 0.9);
    g.drawRoundedRect(0,0,Math.max(0,w),9,4);
    g.endFill();
}

function _updateBases() {
    const b = world.bases;
    for (const side of ['left','right']) {
        const c = _mapLayer.getChildByName(`base_${side}`);
        if (!c) continue;
        const f = c.getChildByName('hpFill');
        if (!f) continue;
        const pct = Math.max(0, Math.min(1, (b[side]||0)/1000));
        _baseHp(f, 60*pct, side==='left'?0x3b82f6:0xef4444);
    }
}

// ─── Sprite pool ──────────────────────────────────────────────────────────────
function _sprGet(tex) {
    if (_sprPool.length > 0) {
        const sp = _sprPool.pop();
        sp.texture = tex;
        sp.visible = true;
        sp.alpha   = 1;
        sp.scale.set(1);
        return sp;
    }
    return new PIXI.Sprite(tex);
}
function _sprReturn(sp) {
    if (!sp) return;
    if (sp.parent) sp.parent.removeChild(sp);
    sp.visible = false;
    if (_sprPool.length < SP_MAX) _sprPool.push(sp);
    else sp.destroy();
}

// ─── Emoji text pool ──────────────────────────────────────────────────────────
const _emojiStyle = new PIXI.TextStyle({ fontFamily:'Segoe UI Emoji,Apple Color Emoji,sans-serif', fontSize:18, align:'center' });

function _txtGet(emoji) {
    let t;
    if (_txtPool.length > 0) {
        t = _txtPool.pop();
        t.text    = emoji;
        t.visible = true;
        t.alpha   = 1;
    } else {
        t = new PIXI.Text(emoji, _emojiStyle);
        t.anchor.set(0.5);
    }
    return t;
}
function _txtReturn(t) {
    if (!t) return;
    if (t.parent) t.parent.removeChild(t);
    t.visible = false;
    if (_txtPool.length < TXT_MAX) _txtPool.push(t);
    else t.destroy();
}

// ─── Icon sprite pool (unit icons above circles) ──────────────────────────────
function _iconGet(type) {
    const url = UNIT_ICON_URLS[type];
    if (!url) return null;
    const tex = PIXI.Texture.from(url);
    let s;
    if (_iconPool.length > 0) {
        s = _iconPool.pop();
        s.texture = tex;
        s.visible = true;
        s.alpha   = 1;
    } else {
        s = new PIXI.Sprite(tex);
        s.anchor.set(0.5);
    }
    s.width  = 26;
    s.height = 26;
    return s;
}
function _iconReturn(s) {
    if (!s) return;
    if (s.parent) s.parent.removeChild(s);
    s.visible = false;
    if (_iconPool.length < ICON_MAX) _iconPool.push(s);
    else s.destroy({ texture: false }); // don't destroy shared cached texture
}

// ─── Unit management ──────────────────────────────────────────────────────────
function _getOrCreateUnit(uid, utype, uside, uisBoss) {
    if (_units.has(uid)) return _units.get(uid);

    const sz  = UNIT_SIZES[utype] || 14;
    const isSurvival = session.mode === 'survival';
    const col = uisBoss ? UNIT_COLORS._boss
              : (uside === 'right' ? 
                    (isSurvival ? (UNIT_COLORS._zombie || 0x16a34a) : (UNIT_COLORS[utype] || 0xef4444))
                  : (UNIT_COLORS[utype] || 0x3b82f6));

    const tex = uisBoss ? (_bossTexture||_circleTexture)
              : (utype==='tank' ? (_tankTexture||_circleTexture) : _circleTexture);

    const sp = _sprGet(tex);
    sp.anchor.set(0.5);
    sp.scale.set(sz/14);
    sp.tint = col;
    _unitLayer.addChild(sp);

    const emoji = uisBoss ? '👹' : (EMOJI_MAP[utype] || '?');
    // Use icon sprite for known unit types; fallback to emoji Text for boss / unknown
    let et;
    let _usesIcon = false;
    if (!uisBoss && UNIT_ICON_URLS[utype]) {
        et = _iconGet(utype);
        if (et) { _usesIcon = true; _emojiLayer.addChild(et); }
    }
    if (!et) {
        et = _txtGet(emoji);
        et.scale.set(1.0);
        _emojiLayer.addChild(et);
    }

    const u = { sp, et,
                _type:utype, _side:uside, _maxHp:_getMaxHp(utype),
                _hp:1, _sz:sz, _col:col, _boss:uisBoss,
                _cx:0, _cy:0, _stun:false, _shield:false, _aiming:false,
                _usesIcon };
    _units.set(uid, u);
    return u;
}

function _getMaxHp(t) {
    return {sword:45,bow:22,tank:350,mage:30,assassin:55,cannon:65,healer:35,
            sniper:30,pyro:45,freeze:28,exclusioner:70,necromancer:40,
            skeleton:25,warlock:55,mortar:55,hacker:35,jester:999}[t] || 50;
}

function _removeUnit(uid) {
    const u = _units.get(uid);
    if (!u) return;
    _sprReturn(u.sp);
    if (u._usesIcon) _iconReturn(u.et);
    else _txtReturn(u.et);
    _units.delete(uid);
    _interp.delete(uid);
}

function _updateUnit(uid, data) {
    const [,utype,uside,ux,uy,uhp,uact,aimTgt,,ushield,,uisBoss,uisHacked] = data;
    const u = _getOrCreateUnit(uid, utype, uside, !!uisBoss);
    if (!u) return;

    const prev = _interp.get(uid);
    if (!prev) {
        u.sp.position.set(ux,uy); u._cx=ux; u._cy=uy;
        _interp.set(uid, {tx:ux,ty:uy,sx:ux,sy:uy,t:Date.now()});
    } else {
        const dx=ux-prev.tx, dy=uy-prev.ty;
        if (dx*dx+dy*dy > SNAP_SQ) {
            u.sp.position.set(ux,uy); u._cx=ux; u._cy=uy;
            prev.tx=prev.sx=ux; prev.ty=prev.sy=uy;
        } else if (dx||dy) {
            prev.sx=u.sp.x; prev.sy=u.sp.y;
            prev.tx=ux; prev.ty=uy; prev.t=Date.now();
        }
    }

    u._hp       = uhp;
    u._stun     = (uact===UACT_STUN || uact==='stun');
    u._shield   = (utype==='mage' && !!ushield);
    u._aiming   = (utype==='sniper' && aimTgt!=null);
    u._isHacked = !!uisHacked;
    // Hacker: aimTgt encodes comma-separated linked target IDs
    if (utype === 'hacker') {
        u._hackerLinks = (aimTgt && typeof aimTgt === 'string')
            ? aimTgt.split(',').filter(Boolean)
            : (aimTgt ? [aimTgt] : []);
    }
}

// ─── HP batch (single Graphics, 4 draw calls total) ──────────────────────────
function _drawHpBatch() {
    _hpBatch.clear();
    if (_units.size===0) return;

    const bg=[], grn=[], yel=[], red=[];
    for (const [,u] of _units) {
        if (!u.sp.visible) continue;
        bg.push(u);
        u._pct = Math.max(0, Math.min(1, u._hp/u._maxHp));
        (u._pct>0.5?grn:u._pct>0.25?yel:red).push(u);
    }

    _hpBatch.beginFill(0x1c2128, 0.88);
    for (const u of bg) _hpBatch.drawRect(u._cx-u._sz, u._cy+u._sz+3, u._sz*2, 4);
    _hpBatch.endFill();

    _hpBatch.beginFill(0x4ade80);
    for (const u of grn) _hpBatch.drawRect(u._cx-u._sz, u._cy+u._sz+3, u._sz*2*u._pct, 4);
    _hpBatch.endFill();

    _hpBatch.beginFill(0xfbbf24);
    for (const u of yel) _hpBatch.drawRect(u._cx-u._sz, u._cy+u._sz+3, u._sz*2*u._pct, 4);
    _hpBatch.endFill();

    _hpBatch.beginFill(0xef4444);
    for (const u of red) _hpBatch.drawRect(u._cx-u._sz, u._cy+u._sz+3, u._sz*2*u._pct, 4);
    _hpBatch.endFill();
}

// ─── Overlay batch (stun/shield/aim) ─────────────────────────────────────────
function _drawOverlayBatch() {
    _overlayBatch.clear();
    let hasStun=false, hasShield=false, hasAim=false;
    for (const [,u] of _units) {
        if (u._stun)   hasStun   = true;
        if (u._shield) hasShield = true;
        if (u._aiming) hasAim    = true;
    }

    if (hasStun) {
        _overlayBatch.lineStyle(2, 0xfbbf24, 0.9);
        for (const [,u] of _units) if (u._stun) _overlayBatch.drawCircle(u._cx, u._cy, u._sz+5);
    }
    if (hasShield) {
        // Pulsing shield — oscillates alpha and radius at 2Hz like old shieldPulse CSS
        const pulse = 0.5 + 0.5 * Math.sin(Date.now() / 250);  // 0..1 oscillating
        const ringAlpha = 0.45 + 0.50 * pulse;
        const ringR = 5 + 3 * pulse;
        _overlayBatch.lineStyle(2.5, 0xffffff, ringAlpha);
        for (const [,u] of _units) if (u._shield) _overlayBatch.drawCircle(u._cx, u._cy, u._sz + ringR);
        // Inner glow fill
        _overlayBatch.lineStyle(0);
        _overlayBatch.beginFill(0xffffff, 0.06 * pulse);
        for (const [,u] of _units) if (u._shield) _overlayBatch.drawCircle(u._cx, u._cy, u._sz + ringR);
        _overlayBatch.endFill();
    }
    if (hasAim) {
        _overlayBatch.lineStyle(1, 0xfde047, 0.85);
        for (const [,u] of _units) {
            if (!u._aiming) continue;
            const r=u._sz;
            _overlayBatch.drawCircle(u._cx, u._cy, r+7);
            _overlayBatch.moveTo(u._cx-r-12,u._cy); _overlayBatch.lineTo(u._cx-r-3,u._cy);
            _overlayBatch.moveTo(u._cx+r+3, u._cy); _overlayBatch.lineTo(u._cx+r+12,u._cy);
            _overlayBatch.moveTo(u._cx,u._cy-r-12); _overlayBatch.lineTo(u._cx,u._cy-r-3);
            _overlayBatch.moveTo(u._cx,u._cy+r+3);  _overlayBatch.lineTo(u._cx,u._cy+r+12);
        }
    }
    _overlayBatch.lineStyle(0);

    // ── Hacked units: rotating green "01" orbit ring ──────────────────────────
    const now = Date.now();
    for (const [,u] of _units) {
        if (!u._isHacked) continue;
        // Pulsing green ring
        const hp = 0.5 + 0.5 * Math.sin(now / 200);
        _overlayBatch.lineStyle(2, 0x00ff88, 0.5 + 0.4 * hp);
        _overlayBatch.drawCircle(u._cx, u._cy, u._sz + 5 + hp * 2);
        // Draw 4 rotating "01" text dots using small green squares as particles
        _overlayBatch.lineStyle(0);
        for (let p = 0; p < 4; p++) {
            const ang = (now / 500 + p * Math.PI / 2);
            const px = u._cx + Math.cos(ang) * (u._sz + 9);
            const py = u._cy + Math.sin(ang) * (u._sz + 9);
            _overlayBatch.beginFill(p % 2 === 0 ? 0x00ff88 : 0x00cc66, 0.85);
            _overlayBatch.drawRect(px - 2, py - 2, 4, 4);
            _overlayBatch.endFill();
        }
    }
}

// ─── Projectile batch — balanced visuals + perf (single pass per type) ────────
// Strategy: draw glow layer first (all types together), then core layer.
// Two total beginFill passes keeps draw calls ~4 regardless of projectile count.
function _updateProjectiles(projList) {
    _projBatch.clear();
    if (!projList || projList.length===0) return;

    // Config per type: [glowColor, glowAlpha, glowR, coreColor, coreR, shape, borderColor]
    // shape: 'circle' | 'rect' | 'roundedRect'
    const CFG = {
        bow:         { gc:0x86efac, ga:0.30, gr:8,  cc:0xffffff, cr:5, sh:'circle', bc:0x000000 },
        mage:        { gc:0xa29bfe, ga:0.35, gr:11, cc:0xa29bfe, cr:6, sh:'circle', bc:null     },
        cannon:      { gc:null,             cc:0x333333, cr:8, sh:'circle', bc:0x000000 },
        mortar:      { gc:0xe67e22, ga:0.35, gr:13, cc:0xe67e22, cr:7, sh:'circle', bc:0xc0392b },
        cuscher:     { gc:0x74b9ff, ga:0.25, gr:9,  cc:0x74b9ff, cr:5, sh:'circle', bc:0x0652dd },
        sniper:      { gc:0xfde047, ga:0.22, gr:9,  cc:0xfde047, cr:null, sh:'rect'              },
        freeze:      { gc:0x88d8ff, ga:0.30, gr:10, cc:0x88d8ff, cr:5, sh:'circle', bc:null     },
        exclusioner: { gc:0xffffff, ga:0.15, gr:11, cc:0xc0c0c0, cr:null, sh:'roundedRect', bc:0x888888 },
        pyro:        { gc:0xff4500, ga:0.28, gr:12, cc:0xff6b35, cr:null, sh:'pyro'              },
        healer:      { gc:0x4ade80, ga:0.25, gr:9,  cc:0x4ade80, cr:6, sh:'circle', bc:null     },
        warlock:     { gc:0x8b5cf6, ga:0.30, gr:11, cc:0xc4b5fd, cr:5, sh:'circle', bc:null     },
    };

    // Group by type
    const byType = new Map();
    for (const p of projList) {
        const t = p[2];
        if (!byType.has(t)) byType.set(t, []);
        byType.get(t).push(p);
    }

    // Pass 1 — glow halos (low alpha, larger radius)
    for (const [ptype, ps] of byType) {
        const c = CFG[ptype];
        if (!c || !c.gc) continue;
        _projBatch.beginFill(c.gc, c.ga);
        for (const p of ps) _projBatch.drawCircle(p[0], p[1], c.gr);
        _projBatch.endFill();
    }

    // Pass 2 — cores (opaque, per shape)
    for (const [ptype, ps] of byType) {
        const c = CFG[ptype] || {};
        const cc = c.cc || 0xffffff;

        if (c.bc != null) _projBatch.lineStyle(2, c.bc, 0.85);
        else              _projBatch.lineStyle(0);

        if (ptype === 'sniper') {
            _projBatch.beginFill(cc, 1.0);
            for (const p of ps) _projBatch.drawRect(p[0]-14, p[1]-2, 28, 4);
            _projBatch.endFill();
            // Bright center streak
            _projBatch.lineStyle(0);
            _projBatch.beginFill(0xffffff, 0.85);
            for (const p of ps) _projBatch.drawRect(p[0]-10, p[1]-1, 20, 2);
            _projBatch.endFill();
        } else if (ptype === 'pyro') {
            _projBatch.lineStyle(0);
            _projBatch.beginFill(cc, 1.0);
            for (const p of ps) _projBatch.drawRoundedRect(p[0]-8, p[1]-4, 16, 8, 4);
            _projBatch.endFill();
            _projBatch.beginFill(0xffd700, 0.85);
            for (const p of ps) _projBatch.drawRoundedRect(p[0]-5, p[1]-2, 7, 4, 2);
            _projBatch.endFill();
        } else if (ptype === 'exclusioner') {
            _projBatch.beginFill(cc, 1.0);
            for (const p of ps) _projBatch.drawRoundedRect(p[0]-7, p[1]-7, 14, 14, 3);
            _projBatch.endFill();
        } else if (c.cr) {
            _projBatch.beginFill(cc, 1.0);
            for (const p of ps) _projBatch.drawCircle(p[0], p[1], c.cr);
            _projBatch.endFill();
        } else {
            // Fallback circle
            _projBatch.lineStyle(0);
            _projBatch.beginFill(cc, 0.9);
            for (const p of ps) _projBatch.drawCircle(p[0], p[1], 5);
            _projBatch.endFill();
        }
        _projBatch.lineStyle(0);
    }

    // Pass 3 — white specular highlights on glowing orbs only (mage, warlock, freeze)
    for (const [ptype, ps] of byType) {
        if (ptype !== 'mage' && ptype !== 'warlock' && ptype !== 'freeze') continue;
        _projBatch.beginFill(0xffffff, 0.75);
        for (const p of ps) _projBatch.drawCircle(p[0]-1, p[1]-1, 2);
        _projBatch.endFill();
    }
}

// ─── AOE rings ────────────────────────────────────────────────────────────────
const _AOE_COLORS = {
    cannon:0xfb923c, mortar:0xf97316, mage:0xc084fc, mage_blast:0xa855f7,
    impact:0xffa500, healer:0x4ade80, pyro:0xef4444, freeze:0xbae6fd,
    cuscher:0x74b9ff, assassin:0xff4757, warlock:0x8b5cf6,
};

function _spawnAoeRing(fx) {
    const col = _AOE_COLORS[fx.t] || 0xffffff;
    const r   = fx.r || 30;
    const g   = new PIXI.Graphics();
    g.lineStyle(2, col, 0.8);
    g.beginFill(col, 0.15);
    g.drawCircle(fx.x, fx.y, r);
    g.endFill();
    g._expireAt = Date.now() + 400;
    _fxLayer.addChild(g);
    _aoeRings.push(g);
}

// ─── Hacker beam links ─────────────────────────────────────────────────────


// ─── Hacker beam links ────────────────────────────────────────────────────────
// Each hacker unit stores _hackerLinks: array of target unit IDs it's linking to
// Beams are animated: pulsing opacity + scan effect drawn each tick
function _drawHackerBeams() {
    if (!_hackerBeams) return;
    _hackerBeams.clear();
    const now = Date.now();
    for (const [, u] of _units) {
        if (u._type !== 'hacker' || !u._hackerLinks || u._hackerLinks.length === 0) continue;
        for (const targetId of u._hackerLinks) {
            const t = _units.get(targetId);
            if (!t) continue;
            const pulse = 0.55 + 0.45 * Math.sin(now / 180 + u._cx * 0.01);
            const alpha = Math.max(0.3, pulse);
            const col   = u._side === 'left' ? 0x00ff88 : 0xff4488;
            // Glow outer line
            _hackerBeams.lineStyle(3, col, alpha * 0.4);
            _hackerBeams.moveTo(u._cx, u._cy);
            _hackerBeams.lineTo(t._cx, t._cy);
            // Core line
            _hackerBeams.lineStyle(1.5, 0xffffff, alpha * 0.9);
            _hackerBeams.moveTo(u._cx, u._cy);
            _hackerBeams.lineTo(t._cx, t._cy);
            // Moving scan dot along beam
            const prog = ((now / 600) % 1);
            const sx = u._cx + (t._cx - u._cx) * prog;
            const sy = u._cy + (t._cy - u._cy) * prog;
            _hackerBeams.lineStyle(0);
            _hackerBeams.beginFill(0x00ffcc, alpha);
            _hackerBeams.drawCircle(sx, sy, 3);
            _hackerBeams.endFill();
        }
    }
}

function _tickAoeRings() {
    const now = Date.now();
    for (let i=_aoeRings.length-1; i>=0; i--) {
        const r = _aoeRings[i];
        r.alpha = Math.max(0, (r._expireAt-now)/400 * 0.8);
        if (now >= r._expireAt) {
            if (r.parent) r.parent.removeChild(r);
            r.destroy();
            _aoeRings.splice(i,1);
        }
    }
}

// ─── Main ticker ──────────────────────────────────────────────────────────────
function _tick() {
    const now = Date.now();

    for (const [uid, iv] of _interp) {
        const u = _units.get(uid);
        if (!u || !u.sp) continue;
        const t = Math.min((now-iv.t)/TICK_MS, 1);
        const x = iv.sx + (iv.tx-iv.sx)*t;
        const y = iv.sy + (iv.ty-iv.sy)*t;
        u.sp.position.set(x, y);
        u._cx=x; u._cy=y;

        // ALWAYS keep sprite fully visible — NEVER change alpha (prevents flicker)
        u.sp.visible = true;
        u.sp.alpha   = 1;

        // Emoji centered in circle
        if (u.et) { u.et.position.set(x, y); u.et.visible=true; u.et.alpha=1; }

        // Scale constant — no attack visual change
        u.sp.scale.set(u._sz / 14);

        // Stun = golden tint; hacked = black; otherwise normal color
        u.sp.tint = u._isHacked ? 0x000000 : (u._stun ? 0xffd700 : u._col);
    }

    // ── Kick raf loop ถ้ามียูนิตถูกแฮกแต่ loop หยุดอยู่ (หลังจาก float/glow หมด) ──
    if (!_rafRunning) {
        for (const [,u] of _units) {
            if (u._isHacked) { _rafRunning = true; requestAnimationFrame(_rafLoop); break; }
        }
    }

    _drawHpBatch();
    _drawOverlayBatch();
    _drawHackerBeams();
    _tickAoeRings();
    _syncFxCanvas();
}

// ─── World update handler ─────────────────────────────────────────────────────
function _onWorldUpdate(d) {
    _updateBases();

    if (d.u) {
        for (const data of d.u) _updateUnit(data[0], data);
    }
    if (d.removed) {
        for (const id of d.removed) _removeUnit(id);
    }
    if (d.aliveFull) {
        const alive = new Set(d.aliveFull);
        for (const uid of [..._units.keys()]) {
            if (!alive.has(uid)) _removeUnit(uid);
        }
    }
    if (d.proj) _updateProjectiles(d.proj);
    if (d.fx)   _dispatchEffects(d.fx);
}

// ─── Game start handler ───────────────────────────────────────────────────────
function _onGameStart() {
    for (const uid of [..._units.keys()]) _removeUnit(uid);
    _interp.clear();
    _projBatch.clear();
    _hpBatch.clear();
    _overlayBatch.clear();
    if (_hackerBeams) _hackerBeams.clear();
    _aoeRings.forEach(r=>{ if(r.parent) r.parent.removeChild(r); r.destroy(); });
    _aoeRings.length = 0;
    _activeAnims.forEach(s=>_sReturn(s));
    _activeAnims.length = 0;
    if (_fxCtx) _fxCtx.clearRect(0, 0, WORLD_W, WORLD_H);
    _drawMap();
}

// ─── Effect dispatcher ────────────────────────────────────────────────────────
function _dispatchEffects(fxList) {
    if (!fxList || fxList.length===0) return;
    // [FULL QUALITY] No budget cap — all effects play at full quality
    // Performance maintained by: SP_POOL_SIZE limit on active anims, LOD frame-skip, fx dedup in server+worker
    let sc = 0; // still track count for pool overflow protection (SP_POOL_SIZE=64)

    for (const f of fxList) {
        const isR = f.s==='right';

        if (f.type==='dmg') {
            _spawnFloatText('-'+f.val, f.x, f.y-20, '#ff4444', 'dmg'); continue;
        }
        if (f.type==='heal') {
            // Show +HP number
            _spawnFloatText('+'+f.val, f.x, f.y-30, '#4ade80', 'heal');
            // Green glow on the healed unit — find unit size from _units map if available
            const _healUnit = [..._units.values()].find(u => Math.abs(u._cx-f.x)<20 && Math.abs(u._cy-f.y)<20);
            _spawnHealGlow(f.x, f.y, _healUnit ? _healUnit._sz : 14);
            continue;
        }
        if (f.type==='text') {
            _spawnFloatText(f.val, f.x, f.y-30, f.color||'#fff', 'txt'); continue;
        }
        if (f.type==='warp') {
            _spawnFloatText('💨', f.x, f.y, '#fff', 'txt'); continue;
        }
        if (f.type==='hacked') {
            // Burst of "0" and "1" float upward from the converted unit
            const bits = ['0','1','0','1','01','10','0','1'];
            for (let _bi = 0; _bi < bits.length; _bi++) {
                const ox = (Math.random() - 0.5) * 40;
                const oy = (Math.random() - 0.5) * 20;
                _spawnFloatText(bits[_bi], f.x + ox, f.y + oy - 10, '#00ff88', 'txt');
            }
            _spawnFloatText('⬛HACK', f.x, f.y - 35, '#00ff88', 'txt');
            continue;
        }

        // Hacker beam link update — update _hackerLinks on the hacker unit
        if (f.type==='hacker_link') {
            const hUnit = _units.get(f.hackerId);
            if (hUnit) {
                hUnit._hackerLinks = (f.links || []).map((l, i) => ({
                    targetId: l.targetId,
                    phase: i * 2.1, // stagger phases so beams pulse differently
                }));
            }
            continue;
        }

        if (f.type==='aoe') {
            const bigSprite = ['cannon','mortar','mage','mage_blast','impact','cuscher'].includes(f.t);
            if (bigSprite && sc < SP_POOL_SIZE) {
                if      (f.t==='cannon')   { spawnEffect(_BASE+'CannonAttack.png?download=true',f.x,f.y,{dw:130,dh:130,msPerFrame:45,cols:13,rows:1,flip:isR}); sc++; }
                else if (f.t==='mortar')   { spawnEffect(_DIE+'MortarAttack.png?download=true',f.x,f.y,{dw:150,dh:120,msPerFrame:55,manualFrames:_MORTAR_FRAMES,flip:isR}); sc++; }
                else if (f.t==='cuscher')  { spawnEffect(_DIE+'Cuscher.png?download=true',f.x,f.y,{dw:110,dh:88,msPerFrame:50,manualFrames:_CUSCHER_FRAMES,flip:isR}); sc++; }
                else if (f.t==='mage'||f.t==='mage_blast') { spawnEffect(_BASE+'MageAttack.png?download=true',f.x,f.y,{dw:80,dh:80,msPerFrame:50,cols:9,rows:1}); sc++; }
                else if (f.t==='impact')   { spawnEffect(_BASE+'TankImpact.png?download=true',f.x,f.y,{dw:90,dh:90,msPerFrame:45,cols:7,rows:1,flip:isR}); sc++; }
            } else if (f.t !== 'healer' && f.t !== 'warlock' && f.t !== 'assassin') {
                // [FIX] skip: healer (ใช้ heal glow), warlock (รก), assassin (รก)
                _spawnAoeRing(f);
            }
            continue;
        }

        if (sc >= SP_POOL_SIZE) continue; // pool exhausted — skip remaining
        if      (f.type==='die')              {
            // [FIX] maxFrames:15 = first row only (15×40ms = 600ms), prevents perceived looping
            // DieEffect.png is 15×9=135 frames which at 40ms = 5.4s — far too long, causing TTL kill + restart loop
            // [FIX2] cooldown per 40px cell — prevent same-spot die animation spam
            const _dieCellKey = `${(f.x/40)|0},${(f.y/40)|0}`;
            const _dieNow = Date.now();
            if (!_dieCooldownMap.has(_dieCellKey) || _dieNow > _dieCooldownMap.get(_dieCellKey)) {
                _dieCooldownMap.set(_dieCellKey, _dieNow + 700); // 700ms cooldown per cell
                spawnEffect(_DIE+'DieEffect.png?download=true',f.x,f.y,{dw:70,dh:60,msPerFrame:40,cols:15,rows:9,maxFrames:15}); sc++;
            }
        }
        else if (f.type==='melee_slash')      { spawnEffect(_BASE+'MeleeSlash.png?download=true',f.x,f.y,{dw:80,dh:80,msPerFrame:45,cols:7,rows:1,angle:f.angleDeg??null,flip:isR}); sc++; }
        else if (f.type==='bow_hit')          {
            // cols=5, rows=3, frame=94x83 — slightly more square than before
            spawnEffect(_BASE+'ArcherAttack.png?download=true',f.x,f.y,{dw:68,dh:56,msPerFrame:45,cols:5,rows:3,flip:isR}); sc++;
        }
        else if (f.type==='necro_summon')     { spawnEffect(_BASE+'NecroSummom.png?download=true',f.x,f.y,{dw:100,dh:100,msPerFrame:50,cols:13,rows:1,flip:isR}); sc++; }
        else if (f.type==='mage_shield')      { spawnEffect(_BASE+'MageShieldBreak.png?download=true',f.x,f.y,{dw:90,dh:90,msPerFrame:45,cols:14,rows:1}); sc++; }
        else if (f.type==='assassin_smoke')   { spawnEffect(_BASE+'AssasinSmoke.png?download=true',f.x,f.y,{dw:60,dh:60,msPerFrame:50,cols:12,rows:1,flip:isR}); sc++; }
        else if (f.type==='assassin_blink')   {
            // [UPDATED] New sprite: 5 cols × 4 rows = 20 frames, frame=77x76 (near square)
            spawnEffect(_BASE+'Assasinblink.png?download=true',f.x,f.y,{dw:78,dh:78,msPerFrame:50,cols:5,rows:4}); sc++;
        }
        else if (f.type==='tank_impact')      { spawnEffect(_BASE+'TankImpact.png?download=true',f.x,f.y,{dw:90,dh:90,msPerFrame:45,cols:7,rows:1,angle:f.angleDeg??null,flip:isR}); sc++; }
        else if (f.type==='tank_impact_effect'){ spawnEffect(_BASE+'TankImpactEffect.png?download=true',f.x,f.y,{dw:110,dh:110,msPerFrame:45,cols:11,rows:1,angle:f.angleDeg??null,flip:isR}); sc++; }
        else if (f.type==='warlock_shock')    { spawnEffect(_BASE+'WarlockShock.png?download=true',f.x,f.y,{dw:100,dh:100,msPerFrame:45,cols:7,rows:1,flip:isR}); sc++; }
    }
}

// ─── Canvas-based float numbers + heal glow (world coordinates) ──────────────
// Everything drawn on fxCanvas — no DOM positioning needed.
// fxCanvas gets CSS transform (translate+scale) applied automatically,
// so world coordinates always map correctly regardless of zoom or device.

const _canvasFloats = [];   // {text, x, y, vy, color, size, startMs, durMs, bold}
const _canvasGlows  = [];   // {x, y, r, startMs, durMs}

function _spawnFloatText(text, wx, wy, color, type='txt') {
    if (!_fxCtx) return;
    const isDmg  = type === 'dmg';
    const isHeal = type === 'heal';
    const jx = isDmg ? (Math.random() * 16 - 8) : 0;
    _canvasFloats.push({
        text,
        x:    wx + jx,
        y:    wy - 15,
        vy:   isDmg ? 0.7 : 0.8,   // [FIX] ลดจาก 1.4/1.6 → ไม่ทะลุแมพ
        color,
        size: isDmg ? 15 : isHeal ? 14 : 13,
        startMs: performance.now(),
        durMs:   isDmg ? 750 : isHeal ? 850 : 900,
        bold: isDmg || isHeal,
    });
    if (!_rafRunning) { _rafRunning = true; requestAnimationFrame(_rafLoop); }
}

function _spawnHealGlow(wx, wy, sz) {
    if (!_fxCtx) return;
    _canvasGlows.push({
        x: wx, y: wy,
        r: sz + 7,
        startMs: performance.now(),
        durMs: 700,
    });
    if (!_rafRunning) { _rafRunning = true; requestAnimationFrame(_rafLoop); }
}

function _drawCanvasOverlays(now) {
    if (!_fxCtx) return;

    // ── Heal glows ────────────────────────────────────────────────────────────
    for (let i = _canvasGlows.length - 1; i >= 0; i--) {
        const g = _canvasGlows[i];
        const t = (now - g.startMs) / g.durMs;   // 0 → 1
        if (t >= 1) { _canvasGlows.splice(i, 1); continue; }

        // Pulse: brightest at t=0.35, fades out after
        const alpha = t < 0.35
            ? t / 0.35                    // ramp up
            : 1 - (t - 0.35) / 0.65;     // ramp down
        const glowR = g.r + t * 4;        // ring expands slightly

        _fxCtx.save();
        _fxCtx.globalAlpha = Math.max(0, alpha * 0.9);
        _fxCtx.strokeStyle = '#4ade80';
        _fxCtx.lineWidth   = 2.5;
        _fxCtx.shadowColor = '#4ade80';
        _fxCtx.shadowBlur  = 10 * alpha;
        _fxCtx.beginPath();
        _fxCtx.arc(g.x, g.y, glowR, 0, Math.PI * 2);
        _fxCtx.stroke();
        _fxCtx.restore();
    }

    // ── Hacked unit binary orbit ("0101" สีเขียวหมุนรอบตัว) ─────────────────────
    // วาดตัวเลข 0/1 หมุนรอบยูนิตที่ถูกแฮก พร้อม glow สีเขียว
    for (const [, u] of _units) {
        if (!u._isHacked) continue;

        const BITS    = ['0','1','0','1','1','0','1','0'];
        const COUNT   = BITS.length;
        const RADIUS  = (u._sz || 13) + 15;        // วงโคจรห่างจากขอบยูนิต 15px
        const ROT     = now / 900;                  // ความเร็วหมุน (ยิ่งน้อยยิ่งช้า)
        const PULSE   = 0.70 + 0.30 * Math.sin(now / 260);  // กระพริบ alpha

        _fxCtx.save();
        _fxCtx.font         = 'bold 11px "Courier New",monospace';
        _fxCtx.textAlign    = 'center';
        _fxCtx.textBaseline = 'middle';
        _fxCtx.shadowColor  = '#00ff88';
        _fxCtx.shadowBlur   = 8;

        for (let i = 0; i < COUNT; i++) {
            const ang = ROT + (i / COUNT) * Math.PI * 2;
            const px  = u._cx + Math.cos(ang) * RADIUS;
            const py  = u._cy + Math.sin(ang) * RADIUS;

            // สลับสีระหว่าง 0 (เขียวสด) กับ 1 (เขียวอ่อน) เพื่อให้แยกออก
            const isOne  = BITS[i] === '1';
            _fxCtx.globalAlpha = PULSE * (isOne ? 1.0 : 0.75);
            _fxCtx.fillStyle   = isOne ? '#00ff88' : '#00cc66';
            _fxCtx.fillText(BITS[i], px, py);
        }

        // วาดวงแหวนบาง ๆ รอบนอกของ orbit เพิ่มความสวยงาม
        _fxCtx.globalAlpha  = PULSE * 0.35;
        _fxCtx.strokeStyle  = '#00ff88';
        _fxCtx.lineWidth    = 1;
        _fxCtx.shadowBlur   = 4;
        _fxCtx.beginPath();
        _fxCtx.arc(u._cx, u._cy, RADIUS + 4, 0, Math.PI * 2);
        _fxCtx.stroke();

        _fxCtx.restore();
    }

    for (let i = _canvasFloats.length - 1; i >= 0; i--) {
        const f = _canvasFloats[i];
        const elapsed = now - f.startMs;
        const t = elapsed / f.durMs;       // 0 → 1
        if (t >= 1) { _canvasFloats.splice(i, 1); continue; }

        // Bounce: fast up at start, slow at top
        const yOff  = -f.vy * elapsed * (1 - t * 0.6);
        // Scale: pop from 1.3 → 1.0 in first 20%, then stay
        const scale = t < 0.2 ? (1.3 - t / 0.2 * 0.3) : 1.0;
        // Alpha: full until 60%, then fade
        const alpha = t < 0.6 ? 1.0 : 1.0 - (t - 0.6) / 0.4;

        const cx = f.x;
        const cy = f.y + yOff;

        _fxCtx.save();
        _fxCtx.globalAlpha = Math.max(0, alpha);
        _fxCtx.font        = `${f.bold ? '800' : '700'} ${f.size}px Kanit,sans-serif`;
        _fxCtx.textAlign   = 'center';
        _fxCtx.textBaseline = 'middle';
        _fxCtx.translate(cx, cy);
        _fxCtx.scale(scale, scale);
        // Drop shadow
        _fxCtx.shadowColor = 'rgba(0,0,0,0.85)';
        _fxCtx.shadowBlur  = 4;
        _fxCtx.shadowOffsetX = 1;
        _fxCtx.shadowOffsetY = 1;
        _fxCtx.fillStyle   = f.color;
        _fxCtx.fillText(f.text, 0, 0);
        _fxCtx.restore();
    }
}

// ─── FX canvas (sprite sheet animations) ─────────────────────────────────────
function _initFxCanvas(container) {
    if (_fxCanvas) _fxCanvas.remove();
    _fxCanvas = document.createElement('canvas');
    _fxCanvas.width  = WORLD_W;
    _fxCanvas.height = WORLD_H;
    _fxCanvas.style.cssText = `position:absolute;top:0;left:0;width:${WORLD_W}px;height:${WORLD_H}px;` +
        'pointer-events:none;z-index:20;transform-origin:0 0;';
    _fxCanvas.id = 'fx-canvas';
    (container || document.getElementById('pixi-wrap') || document.body).appendChild(_fxCanvas);
    _fxCtx = _fxCanvas.getContext('2d');
}

function _syncFxCanvas() {
    if (!_fxCanvas) return;
    _fxCanvas.style.transform = `translate3d(${viewport.x}px,${viewport.y}px,0) scale(${viewport.scale})`;
}

function _preloadSprite(url) {
    if (SPRITE_CACHE[url]) return;
    SPRITE_CACHE[url] = null;
    fetch(url).then(r=>r.blob()).then(b=>createImageBitmap(b))
        .then(bmp=>{ SPRITE_CACHE[url]=bmp; })
        .catch(()=>{ const i=new Image(); i.crossOrigin='anonymous';
            i.onload=()=>{SPRITE_CACHE[url]=i;}; i.src=url; });
}

function _buildFramesFx(url, cols, rows) {
    const k=url+'|'+cols+'|'+rows;
    if (FRAME_CACHE[k]) return FRAME_CACHE[k];
    const img=SPRITE_CACHE[url]; if (!img) return null;
    const iw=img.naturalWidth||img.width||0, ih=img.naturalHeight||img.height||0;
    if (!iw||!ih) return null;
    const sw=iw/cols, sh=ih/rows, fr=[];
    for (let r=0;r<rows;r++) for (let c=0;c<cols;c++) fr.push({sx:c*sw,sy:r*sh,sw,sh});
    FRAME_CACHE[k]=fr; return fr;
}

function _rafLoop(now) {
    if (!_fxCtx) { _rafRunning=false; return; }

    let _hasHacked = false;
    for (const [,u] of _units) { if (u._isHacked) { _hasHacked = true; break; } }
    const hasWork = _activeAnims.length > 0 || _canvasFloats.length > 0 || _canvasGlows.length > 0 || _hasHacked;
    if (!hasWork) {
        _rafRunning=false;
        _fxCtx.clearRect(0,0,WORLD_W,WORLD_H);
        return;
    }
    _fxCtx.clearRect(0,0,WORLD_W,WORLD_H);
    const lod = _activeAnims.length>32?2:_activeAnims.length>16?1:0;

    for (let i=_activeAnims.length-1; i>=0; i--) {
        const s=_activeAnims[i];
        // ── Hard TTL: kill any anim that has been running > 3s (prevents infinite loop)
        if (!s._startTime) s._startTime = now;
        if (now - s._startTime > 3000) {
            _sReturn(s); _activeAnims.splice(i,1); continue;
        }
        // ── Normal frame completion check
        if (s.frame >= s.frameStart + s.frameCount) {
            _sReturn(s); _activeAnims.splice(i,1); continue;
        }
        _drawFxFrame(s);
        if (now >= s.nextAt) {
            s.frame += (1+lod);
            s.nextAt = now + s.msPerFrame;
        }
    }

    // Draw heal glows + float numbers on top of sprites
    _drawCanvasOverlays(now);

    let _stillHacked = false;
    for (const [,u] of _units) { if (u._isHacked) { _stillHacked = true; break; } }
    const stillHasWork = _activeAnims.length > 0 || _canvasFloats.length > 0 || _canvasGlows.length > 0 || _stillHacked;
    if (stillHasWork) requestAnimationFrame(_rafLoop);
    else { _rafRunning=false; _fxCtx.clearRect(0,0,WORLD_W,WORLD_H); }
}

function _drawFxFrame(s) {
    if (!_fxCtx||!s.frames) return;
    const f=s.frames[Math.min(s.frame,s.frames.length-1)];
    const img=SPRITE_CACHE[s.url]; if (!img||!f) return;
    try {
        if (s.angleDeg!=null) {
            _fxCtx.save(); _fxCtx.translate(s.dx,s.dy); _fxCtx.rotate(s.angleDeg*Math.PI/180);
            _fxCtx.drawImage(img,f.sx,f.sy,f.sw,f.sh,-s.dw/2,-s.dh/2,s.dw,s.dh);
            _fxCtx.restore();
        } else if (s.flip) {
            _fxCtx.save(); _fxCtx.translate(s.dx,s.dy); _fxCtx.scale(-1,1);
            _fxCtx.drawImage(img,f.sx,f.sy,f.sw,f.sh,-s.dw/2,-s.dh/2,s.dw,s.dh);
            _fxCtx.restore();
        } else {
            _fxCtx.drawImage(img,f.sx,f.sy,f.sw,f.sh,s.dx-s.dw/2,s.dy-s.dh/2,s.dw,s.dh);
        }
    } catch(e) {}
}

export function setOwnerNames() {} // no-op kept for import compat

// Called from network/state when world_update contains hackerLinks data
export function updateHackerLinks(linksMap) {
    // linksMap: { [hackerId]: [targetId1, targetId2, ...] }
    if (!linksMap) return;
    for (const [hackerId, targets] of Object.entries(linksMap)) {
        const u = _units.get(hackerId);
        if (u) u._hackerLinks = targets;
    }
}

export function spawnEffect(url, x, y, opts={}) {
    const { flip=false, angle=null, dw=80, dh=80, msPerFrame=45,
            cols=1, rows=1, manualFrames=null, _retries=0, maxFrames=null } = opts;
    if (!_fxCtx) return;
    if (_activeAnims.length >= SP_POOL_SIZE) return;
    _preloadSprite(url);
    const frames = manualFrames || _buildFramesFx(url, cols, rows);
    if (!frames) {
        if (_retries >= 3) return;  // max 3 retries — prevents freeze
        setTimeout(()=>spawnEffect(url,x,y,{...opts,_retries:_retries+1}), 200);
        return;
    }
    const s = _sGet(); if (!s) return;
    s.url=url; s.frames=frames; s.frameStart=0;
    // [FIX] maxFrames: limit animation to N frames (e.g. first row of DieEffect) to prevent looping/long play
    s.frameCount = (maxFrames != null) ? Math.min(maxFrames, frames.length) : frames.length;
    s.frame=0;
    s.dx=x; s.dy=y; s.dw=dw; s.dh=dh; s.flip=!!flip; s.msPerFrame=msPerFrame; s.nextAt=0;
    s.angleDeg=angle; s._startTime=0;  // will be set on first rafLoop tick
    _activeAnims.push(s);
    if (!_rafRunning) { _rafRunning=true; requestAnimationFrame(_rafLoop); }
}

// ─── Camera ───────────────────────────────────────────────────────────────────
export function initCamera(canvasWrap, side) {
    const MIN_SCALE=0.15, MAX_SCALE=1.5;
    const vw=canvasWrap.clientWidth||window.innerWidth;
    const vh=canvasWrap.clientHeight||window.innerHeight;
    const initScale=Math.max(0.15, Math.min(1.0, Math.min(vw/WORLD_W, vh/WORLD_H)));

    viewport.scale=initScale;
    viewport.x = side==='right' ? -(WORLD_W*initScale-vw) : 0;
    viewport.y = -(WORLD_H*initScale-vh)/2;
    _applyCamera();

    let isDragging=false, lastDist=0, startX=0, startY=0;
    const PAD_X=600, PAD_Y=300;
    const clamp=()=>{
        const minX=vw-WORLD_W*viewport.scale, minY=vh-WORLD_H*viewport.scale;
        viewport.x=Math.max(minX-PAD_X, Math.min(PAD_X, viewport.x));
        viewport.y=Math.max(minY-PAD_Y, Math.min(PAD_Y, viewport.y));
        _applyCamera();
    };

    canvasWrap.addEventListener('touchstart',e=>{
        if (e.touches.length===1){isDragging=true;startX=e.touches[0].clientX-viewport.x;startY=e.touches[0].clientY-viewport.y;}
        else if(e.touches.length===2){isDragging=false;lastDist=Math.hypot(e.touches[0].clientX-e.touches[1].clientX,e.touches[0].clientY-e.touches[1].clientY);}
    },{passive:false});
    canvasWrap.addEventListener('touchmove',e=>{
        e.preventDefault();
        if(e.touches.length===1&&isDragging){viewport.x=e.touches[0].clientX-startX;viewport.y=e.touches[0].clientY-startY;clamp();}
        else if(e.touches.length===2){const d=Math.hypot(e.touches[0].clientX-e.touches[1].clientX,e.touches[0].clientY-e.touches[1].clientY);if(lastDist){viewport.scale=Math.min(MAX_SCALE,Math.max(MIN_SCALE,viewport.scale+(d-lastDist)*0.005));clamp();}lastDist=d;}
    },{passive:false});
    canvasWrap.addEventListener('touchend',()=>{isDragging=false;lastDist=0;});
    canvasWrap.addEventListener('mousedown',e=>{isDragging=true;startX=e.clientX-viewport.x;startY=e.clientY-viewport.y;});
    window.addEventListener('mousemove',e=>{if(!isDragging)return;viewport.x=e.clientX-startX;viewport.y=e.clientY-startY;clamp();});
    window.addEventListener('mouseup',()=>{isDragging=false;});
    canvasWrap.addEventListener('wheel',e=>{e.preventDefault();viewport.scale=Math.min(MAX_SCALE,Math.max(MIN_SCALE,viewport.scale-Math.sign(e.deltaY)*0.1));clamp();},{passive:false});
    window.addEventListener('resize',clamp);
}

function _applyCamera() {
    if (!app||!_stage) return;
    _stage.position.set(viewport.x, viewport.y);
    _stage.scale.set(viewport.scale);
}

function _syncViewport() {
    if (!session.rid) return;
    const sc=viewport.scale||1;
    updateViewport({l:(-viewport.x)/sc,r:(window.innerWidth-viewport.x)/sc,
                   t:(-viewport.y)/sc,b:(window.innerHeight-viewport.y)/sc,scale:sc});
}

// ─── Warmup ───────────────────────────────────────────────────────────────────
export function warmupTextures() {
    for (const url of Object.values(SPRITE_URLS)) _preloadSprite(url);
    if (_fxCtx) {
        // [FIX] Pre-draw EVERY sprite sheet at a 1x1 off-screen position to force
        // browser decode + GPU texture upload BEFORE first real use.
        // Without this, the first melee_slash/die/etc call causes a 50-100ms stutter
        // as the browser decodes the PNG for the first time mid-frame.
        const _doWarmup = () => {
            if (!_fxCtx) return;
            const layouts = [
                // [url, cols, rows]
                [_BASE+'MeleeSlash.png?download=true', 7, 1],
                [_BASE+'ArcherAttack.png?download=true', 5, 3],
                [_BASE+'AssasinSmoke.png?download=true', 12, 1],
                [_BASE+'Assasinblink.png?download=true', 5, 4],  // [UPDATED] 5×4 rows
                [_BASE+'CannonAttack.png?download=true', 13, 1],
                [_BASE+'MageAttack.png?download=true', 9, 1],
                [_BASE+'MageShieldBreak.png?download=true', 14, 1],
                [_BASE+'NecroSummom.png?download=true', 13, 1],
                [_BASE+'TankImpact.png?download=true', 7, 1],
                [_BASE+'TankImpactEffect.png?download=true', 11, 1],
                [_BASE+'WarlockShock.png?download=true', 7, 1],
                [_DIE+'DieEffect.png?download=true', 15, 9],
                [_DIE+'MortarAttack.png?download=true', 1, 1],   // manualFrames
                [_DIE+'Cuscher.png?download=true', 1, 1],        // manualFrames
            ];
            for (const [url, cols, rows] of layouts) {
                const img = SPRITE_CACHE[url];
                if (!img) continue;
                try {
                    // Draw frame 0 of each sheet to an off-screen coordinate (-9999)
                    // This forces GPU decode without affecting visible canvas
                    const sw = (img.naturalWidth || img.width) / cols;
                    const sh = (img.naturalHeight || img.height) / rows;
                    _fxCtx.drawImage(img, 0, 0, sw, sh, -9999, -9999, 1, 1);
                    // Also build frame cache so first spawnEffect call is instant
                    _buildFramesFx(url, cols, rows);
                } catch(e) {}
            }
            _fxCtx.clearRect(0, 0, WORLD_W, WORLD_H);
        };
        // Retry pattern: attempt immediately + retry at 500ms + 1500ms
        // (images may still be loading when warmup is called)
        setTimeout(_doWarmup, 100);
        setTimeout(_doWarmup, 600);
        setTimeout(_doWarmup, 1800);
    }
}

// ─── Auto cleanup every 2s — safe GC only ────────────────────────────────────
function _autoCleanup() {
    if (!app) return;
    const now = Date.now();

    // 1. Kill zombie anims that are stuck (TTL guard)
    for (let i=_activeAnims.length-1; i>=0; i--) {
        const s=_activeAnims[i];
        if (s._startTime && now - s._startTime > 3500) {
            _sReturn(s); _activeAnims.splice(i,1);
        }
    }
    if (_activeAnims.length===0 && _fxCtx) _fxCtx.clearRect(0,0,WORLD_W,WORLD_H);

    // 2. Sweep interp targets with no matching unit
    for (const [uid] of _interp) { if (!_units.has(uid)) _interp.delete(uid); }

    // 3. Expire AOE rings
    _tickAoeRings();

    // 4. Trim sprite/text/icon pools to cap (prevents memory growth)
    while (_sprPool.length > SP_MAX) { const s=_sprPool.pop(); if(s)s.destroy(); }
    while (_txtPool.length > TXT_MAX) { const t=_txtPool.pop(); if(t)t.destroy(); }
    while (_iconPool.length > ICON_MAX) { const i=_iconPool.pop(); if(i)i.destroy({texture:false}); }

    // NOTE: DO NOT sweep _unitLayer or _emojiLayer children here —
    // _removeUnit already handles cleanup properly and sweeping causes flicker
}

// ─── Destroy ─────────────────────────────────────────────────────────────────
export function destroyRenderer() {
    if (!app) return;
    app.ticker.remove(_tick);
    for (const uid of [..._units.keys()]) _removeUnit(uid);
    _units.clear(); _interp.clear();
    _emojiLayer.removeChildren();
    if (_hackerBeams) { _hackerBeams.clear(); }
    _aoeRings.forEach(r=>{if(r.parent)r.parent.removeChild(r);r.destroy();});
    _aoeRings.length=0;
    _activeAnims.forEach(s=>_sReturn(s)); _activeAnims.length=0;
    while (_sprPool.length>0) { const s=_sprPool.pop(); if(s)s.destroy(); }
    while (_txtPool.length>0) { const t=_txtPool.pop(); if(t)t.destroy(); }
    while (_iconPool.length>0) { const i=_iconPool.pop(); if(i)i.destroy({texture:false}); }
    if (_circleTexture){_circleTexture.destroy();_circleTexture=null;}
    if (_tankTexture)  {_tankTexture.destroy();  _tankTexture=null;  }
    if (_bossTexture)  {_bossTexture.destroy();  _bossTexture=null;  }
    if (_fxCanvas) { _fxCanvas.remove(); _fxCanvas=null; _fxCtx=null; }
    _canvasFloats.length = 0;
    _canvasGlows.length  = 0;
    app.destroy(true,{children:true,texture:true,baseTexture:true});
    app=null;
}
