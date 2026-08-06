/**
 * ui.js — Modern Clean UI System
 * ================================
 * Menu, Lobby, HUD, Modals ทั้งหมด
 * Design: Minimal, Clean, อ่านง่าย — ไม่ glassmorphism
 * ใช้ CSS custom properties + vanilla DOM (เบาสุด ไม่ต้องการ framework)
 */

'use strict';

// ─── i18n ─────────────────────────────────────────────────────────────────────
let _lang = 'th'; // 'th' | 'en'

const I18N = {
    // ── Menu ──────────────────────────────────────────────────────────────────
    'menu.pname.ph':    { th:'ชื่อผู้เล่น...', en:'Player name...' },
    'menu.rcode.ph':    { th:'รหัสห้อง...',   en:'Room code...' },
    'menu.sub.1v1':     { th:'สร้างห้อง',      en:'Create room' },
    'menu.sub.2v2':     { th:'ทีม 2 คน',       en:'Team 2 players' },
    'menu.sub.surv':    { th:'สู้ซอมบี้',      en:'Fight zombies' },
    'menu.sub.sbox':    { th:'ทดสอบ',          en:'Test mode' },
    'menu.diff.easy':   { th:'ง่าย',           en:'Easy' },
    'menu.diff.normal': { th:'ปกติ',           en:'Normal' },
    'menu.diff.hard':   { th:'ยาก',            en:'Hard' },
    'menu.btn.join':    { th:'🚪 เข้า',        en:'🚪 Join' },
    'menu.btn.midjoin': { th:'🎮 เข้าร่วมระหว่างเล่น', en:'🎮 Join mid-game' },
    // ── Match screen ──────────────────────────────────────────────────────────
    'match.searching':  { th:'กำลังหาคู่...', en:'Searching for match...' },
    'match.cancel':     { th:'ยกเลิก',         en:'Cancel' },
    // ── Lobby ─────────────────────────────────────────────────────────────────
    'lobby.title':      { th:'🏰 ห้องรอ',      en:'🏰 Waiting Room' },
    'lobby.code':       { th:'รหัส:',          en:'Code:' },
    'lobby.teaml':      { th:'ทีมซ้าย 🔵',    en:'Left Team 🔵' },
    'lobby.teamr':      { th:'ทีมขวา 🔴',     en:'Right Team 🔴' },
    'lobby.ready':      { th:'✔ พร้อม',        en:'✔ Ready' },
    'lobby.autostart':  { th:'เกมจะเริ่มใน',   en:'Game starts in' },
    'lobby.back':       { th:'← กลับ',         en:'← Back' },
    // ── Quality modal ─────────────────────────────────────────────────────────
    'qual.title':       { th:'🖥️ เลือกกราฟิก', en:'🖥️ Select Graphics' },
    'qual.hint':        { th:'มือถือแนะนำ Low — PC แนะนำ High', en:'Mobile: Low recommended — PC: High recommended' },
    'qual.high.desc':   { th:'เอฟเฟกต์ครบ — PC / มือถือแรง',     en:'Full effects — PC / high-end mobile' },
    'qual.low.desc':    { th:'ลด Effect ทั้งหมด — ลดแล็คมือถือ', en:'Reduce all effects — smoother on mobile' },
    'qual.ultra.title': { th:'Ultra Save (ประหยัดสูงสุด)',        en:'Ultra Save (Max Performance)' },
    'qual.ultra.desc':  { th:'ตัดทุก Effect — render ทุก 2 frame',en:'No effects — render every 2 frames' },
    // ── Guide modal ───────────────────────────────────────────────────────────
    'guide.title':      { th:'📖 คู่มือ — สถิติยูนิต', en:'📖 Guide — Unit Stats' },
    'guide.close':      { th:'✕ ปิด',             en:'✕ Close' },
    'guide.th.unit':    { th:'ยูนิต',              en:'Unit' },
    'guide.th.range':   { th:'พิสัย',              en:'Range' },
    'guide.th.price':   { th:'ราคา',               en:'Price' },
    'guide.th.note':    { th:'หมายเหตุ',           en:'Notes' },
    // ── Mid-join modal ────────────────────────────────────────────────────────
    'mj.title':         { th:'🎮 เข้าร่วมระหว่างเล่น', en:'🎮 Join Mid-Game' },
    'mj.active':        { th:'เกมที่กำลังเล่นอยู่',  en:'Active games' },
    'mj.or':            { th:'— หรือใส่รหัสห้อง —',  en:'— or enter room code —' },
    'mj.code.ph':       { th:'รหัสห้อง...',          en:'Room code...' },
    'mj.search':        { th:'ค้นหา →',             en:'Search →' },
    'mj.name.ph':       { th:'ชื่อผู้เล่น...',       en:'Player name...' },
    'mj.back':          { th:'← กลับ',              en:'← Back' },
    'mj.confirm':       { th:'เข้าร่วม ✓',           en:'Join ✓' },
    // ── Game HUD ─────────────────────────────────────────────────────────────
    'hud.exit':         { th:'🚪 ออก',             en:'🚪 Exit' },
    'hud.guide':        { th:'📖 คู่มือ',           en:'📖 Guide' },
    'hud.sandbox.ctrl': { th:'ฝั่งที่ควบคุม:',     en:'Controlling:' },
    'hud.sandbox.swap': { th:'⇄ สลับ',             en:'⇄ Swap' },
    'hud.buff':         { th:'⚡ บัพ',              en:'⚡ Buff' },
    'hud.freeze.msg':   { th:'การเชื่อมต่อขาดหาย...', en:'Connection lost...' },
    'hud.freeze.reload':{ th:'🔄 รีโหลด',           en:'🔄 Reload' },
    'hud.chat.ph':      { th:'พิมพ์...',            en:'Type...' },
    'hud.chat.send':    { th:'ส่ง',                 en:'Send' },
    'hud.nextwave':     { th:'⏳ เวฟใหม่ใน',        en:'⏳ Next wave in' },
    // ── Game loading overlay ──────────────────────────────────────────────────
    'gl.entering':      { th:'⚔️ กำลังเข้าสู่สนามรบ...', en:'⚔️ Entering battlefield...' },
    'gl.assets':        { th:'เตรียม assets...',    en:'Preparing assets...' },
    // ── Endless vote ──────────────────────────────────────────────────────────
    'ev.title':         { th:'ผ่าน 30 เวฟแล้ว! เล่นต่อ?', en:'Wave 30 cleared! Continue?' },
    'ev.desc':          { th:'หากเล่นต่อเข้าสู่', en:'Continue to' },
    'ev.desc2':         { th:'— ยากขึ้นไม่มีที่สิ้นสุด', en:'— endlessly increasing difficulty' },
    'ev.desc3':         { th:'หากไม่เล่นต่อ เกมจะจบทันที', en:'If you quit, the game ends immediately' },
    'ev.yes':           { th:'✅ เล่นต่อ (Endless)', en:'✅ Continue (Endless)' },
    'ev.no':            { th:'❌ จบเกม',            en:'❌ End Game' },
    // ── Vote modal ────────────────────────────────────────────────────────────
    'vote.title':       { th:'⚔️ เลือกบัพ!',        en:'⚔️ Choose a Buff!' },
    // ── Game over ─────────────────────────────────────────────────────────────
    'go.return':        { th:'🏠 กลับหน้าหลัก',     en:'🏠 Return to Menu' },
    // ── Buff log ──────────────────────────────────────────────────────────────
    'bl.title':         { th:'⚡ บัพที่ได้รับ',     en:'⚡ Acquired Buffs' },
    'bl.close':         { th:'✖ ปิด',              en:'✖ Close' },
    'bl.empty':         { th:'ยังไม่มีบัพ',         en:'No buffs yet' },
    // ── [NEW] Lobby ready/start buttons ────────────────────────────────────────
    'lobby.readyBtn':    { th:'✔ พร้อม', en:'✔ Ready' },
    'lobby.startBtn':    { th:'▶ เริ่มเกม', en:'▶ Start Game' },
    'lobby.startSandbox':{ th:'▶ เริ่ม Sandbox', en:'▶ Start Sandbox' },
    'lobby.waitOthers':  { th:'⏳ รอผู้เล่นอื่น...', en:'⏳ Waiting for others...' },
    'lobby.armyTitle':   { th:'🎒 กองทัพของคุณ (Loadout)', en:'🎒 Your Army (Loadout)' },
    'lobby.newPlayer':   { th:'ผู้เล่นใหม่', en:'New Player' },
    // ── [NEW] In-game dock / cards ──────────────────────────────────────
    'dock.upgradeBtn':   { th:'อัปเกรด', en:'Upgrade' },
    'dock.upgradeMax':   { th:'✔', en:'✔' },
    'dock.cardInfo':     { th:'i', en:'i' },
    'dock.cardInfoTitle':{ th:'ดูสถานะการ์ด', en:'View card status' },
    'dock.energyMax':    { th:'⬆️ MAX', en:'⬆️ MAX' },
    // ── [NEW] Confirm / Prompt dialogs ──────────────────────────────────
    'dlg.exitConfirm':   { th:'ออกจากเกม?', en:'Exit game?' },
    'dlg.newRoomCode':   { th:'ใส่รหัสห้องใหม่ (5 ตัวอักษร A-Z 0-9):', en:'Enter new room code (5 chars A-Z 0-9):' },
    // ── [NEW] Toast messages ─────────────────────────────────────────
    't.enterRoomCode':   { th:'ใส่รหัสห้องก่อน', en:'Enter a room code first' },
    't.roomCodeChanged': { th:'🔑 รหัสห้องเปลี่ยนเป็น', en:'🔑 Room code changed to' },
    't.waveClear':       { th:'✅ Wave {wave} Clear! +{amount} ⚡', en:'✅ Wave {wave} Clear! +{amount} ⚡' },
    't.cardUpgraded':    { th:'⬆️ {name} อัปเกรดเป็น Lv.{level}!', en:'⬆️ {name} upgraded to Lv.{level}!' },
    't.roomCodeCopied':  { th:'คัดลอกรหัสห้องแล้ว!', en:'Room code copied!' },
    't.roomCode5Chars':  { th:'รหัสต้องมี 5 ตัวอักษร', en:'Code must be 5 characters' },
    't.needLoadout':     { th:'⚠️ กรุณาเลือกตัวละครอย่างน้อย 1 ตัวก่อนกดพร้อม', en:'⚠️ Select at least 1 unit before ready' },
    't.rejoinSuccess':   { th:'✅ กลับเข้าเกมสำเร็จ!', en:'✅ Rejoined game!' },
    't.energyUpgraded':  { th:'⬆️ อัปเกรดพลังงาน → Lv.{level} (ความจุ+regen)', en:'⬆️ Energy upgraded → Lv.{level} (capacity+regen)' },
    't.energyMaxed':     { th:'พลังงานอัปเกรดเต็มระดับแล้ว', en:'Energy already at max level' },
    't.energyNotEnough': { th:'พลังงานไม่พอ (ต้องการ {cost} ⚡)', en:'Not enough energy (need {cost} ⚡)' },
    't.cardUpgrading':   { th:'⏳ กำลังอัปเกรดการ์ด...', en:'⏳ Upgrading card...' },
    't.jesterBoss':      { th:'🎭 JESTER BOSS! จัดการมันก่อน!', en:'🎭 JESTER BOSS! Take it down first!' },
    't.bossWave':        { th:'💀 BOSS WAVE!', en:'💀 BOSS WAVE!' },
    't.jesterArmor':     { th:'🛡️ ซอมบี้เกราะ+50%', en:'🛡️ Zombie armor+50%' },
    't.jesterDamage':    { th:'⚔️ ซอมบี้ดาเมจ+50%', en:'⚔️ Zombie damage+50%' },
    't.jesterSpeed':     { th:'💨 ซอมบี้เร็ว+50%', en:'💨 Zombie speed+50%' },
    't.endlessEnter':    { th:'🔥 เข้าสู่ Endless Mode!', en:'🔥 Entering Endless Mode!' },
    't.gameOverGood':    { th:'🏁 จบเกม — ยอดเยี่ยม!', en:'🏁 Game over — well played!' },
    't.speedNormal':     { th:'ปกติ', en:'Normal' },
    't.speedFast':       { th:'เร็ว x2', en:'Fast x2' },
    't.speedFaster':     { th:'เร็วมาก x3', en:'Very Fast x3' },
    't.speedLabel':      { th:'⏱️ ความเร็ว', en:'⏱️ Speed' },
    't.speedVotePopup':  { th:'มีคนกดเร่งความเร็ว!', en:'Someone voted to speed up!' },
    // ── [NEW] Card upgrade title/tooltip ────────────────────────────────
    'card.maxed':        { th:'{name}: อัปเกรดเต็มระดับแล้ว (Max Lv.5)', en:'{name}: Already at max level (Max Lv.5)' },
    'card.upgradeTip':   { th:'อัปเกรด {name} → Lv.{lvl} (ใช้ {cost} ⚡)', en:'Upgrade {name} → Lv.{lvl} (uses {cost} ⚡)' },
    'card.upgradeNeed':  { th:'ต้องการ {cost} ⚡ เพื่ออัปเกรดเป็น Lv.{lvl} (พลังงานไม่พอ)', en:'Need {cost} ⚡ to upgrade to Lv.{lvl} (not enough energy)' },
    'card.upgradeErr':   { th:'พลังงานไม่พออัปเกรด (ต้องการ {cost})', en:'Not enough energy (need {cost})' },
};

/** Get translated string for given key */
function _t(key) {
    const entry = I18N[key];
    if (!entry) return key;
    return entry[_lang] || entry.th;
}

/** Get translated string with {placeholder} substitution, e.g. _tf('t.waveClear', {wave:5, amount:50}) */
function _tf(key, vars) {
    let str = _t(key);
    if (!vars) return str;
    for (const k in vars) {
        str = str.replaceAll(`{${k}}`, vars[k]);
    }
    return str;
}

/** Apply current language to all data-i18n / data-i18n-ph elements */
function _applyLang() {
    document.querySelectorAll('[data-i18n]').forEach(el => {
        const key = el.dataset.i18n;
        // Preserve child elements (like <strong>, <span>)
        if (el.children.length === 0) {
            el.textContent = _t(key);
        } else {
            // Only update text nodes that are direct children
            for (const node of el.childNodes) {
                if (node.nodeType === 3 /* TEXT_NODE */ && node.textContent.trim()) {
                    // we set a data-text attribute as fallback
                    node.textContent = _t(key);
                    break;
                }
            }
        }
    });
    document.querySelectorAll('[data-i18n-ph]').forEach(el => {
        el.placeholder = _t(el.dataset.i18nPh);
    });
    // Update lang toggle button label
    const btn = document.getElementById('btn-lang');
    if (btn) btn.textContent = _lang === 'th' ? '🌐 EN' : '🌐 ไทย';
}

function _toggleLang() {
    _lang = _lang === 'th' ? 'en' : 'th';
    _applyLang();
}

import {
 session, economy, survival, buffState, ui,
 SPAWNABLE_TYPES, UNIT_ICONS, UNIT_ICON_URLS, UNIT_NAMES, UNIT_BASE_COSTS, UNIT_SPAWN_CDS,
 UNIT_DEFAULT_LIMITS, MAX_ENERGY_LEVELS, UPGRADE_COSTS, UNIT_UPGRADE_COSTS, CARD_LEVEL_COLORS,
} from './state.js';

import {
 on, off, Events,
 createRoom, joinRoom, setReady, selectSide, selectColor,
 startGame, startSurvival, findMatch, findMatch2v2, cancelMatch,
 exitGame, spawnUnit, toggleAutoSpawn, toggleSandboxSide, setLoadout, upgradeUnitCard, upgradeEnergy,
 castVote, votePopupClosed, sendChat, changeRoomCode, checkRejoin, castEndlessVote,
 castSurvSpeedVote,
 joinGame, getActiveRooms, getRoomPlayers,
 getSocketId,
} from './network.js';

// ─── Unit Thematic Colors ─────────────────────────────────────────────────────
const UNIT_COLORS = {
    sword:       '#ff6b6b',   // blood red — melee warrior
    bow:         '#74b9ff',   // sky blue — ranged archer
    tank:        '#b2bec3',   // silver — heavy armor
    mage:        '#a29bfe',   // lavender — arcane magic
    assassin:    '#fd79a8',   // hot pink — shadow stealth
    cannon:      '#fdcb6e',   // golden amber — explosive
    healer:      '#55efc4',   // teal — restoration
    sniper:      '#00cec9',   // cyan — precision long range
    pyro:        '#e17055',   // burnt orange — fire
    freeze:      '#0984e3',   // ice blue — cryo
    exclusioner: '#ff7675',   // crimson — executioner
    necromancer: '#6c5ce7',   // deep purple — undead
    warlock:     '#e056fd',   // magenta — dark magic
    mortar:      '#e55039',   // dark red — artillery
    hacker:      '#00e676',   // matrix green — cyber
};

// ─── CSS Injection ────────────────────────────────────────────────────────────
const CSS = `
:root {
  --bg:        #0d1117;
  --surface:   #161b22;
  --surface2:  #21262d;
  --border:    #30363d;
  --text:      #e6edf3;
  --text-muted:#8b949e;
  --accent:    #58a6ff;
  --green:     #3fb950;
  --red:       #f85149;
  --yellow:    #d29922;
  --purple:    #bc8cff;
  --radius:    10px;
  --gap:       12px;
}
*{box-sizing:border-box;margin:0;padding:0;-webkit-tap-highlight-color:transparent;user-select:none}
body{font-family:'Kanit',system-ui,sans-serif;background:var(--bg);color:var(--text);overflow:hidden;height:100vh;width:100vw}

/* ── Screens ── */
.screen{display:none;position:fixed;inset:0;z-index:100}
.screen.active{display:flex}

/* ── Loading Screen ── */
#loadScreen{
  background:linear-gradient(-45deg,#0d0d1a,#1a1040,#0d1f3c,#1a0d2e);
  background-size:400% 400%;animation:bgAnim 18s ease infinite;
  flex-direction:column;align-items:center;justify-content:center;gap:20px;
}
#loadScreen .load-title{font-size:2rem;font-weight:700;letter-spacing:3px;
  background:linear-gradient(135deg,#fff 0%,#ffd700 50%,#fff 100%);
  background-clip:text;-webkit-background-clip:text;color:transparent;
  filter:drop-shadow(0 0 12px rgba(255,215,0,.5));
}
#loadScreen .load-sub{font-size:.78rem;color:rgba(255,215,0,.6);letter-spacing:4px;text-transform:uppercase;font-weight:700}
.load-bar-wrap{width:260px;height:5px;background:rgba(255,255,255,.1);border-radius:99px;overflow:hidden}
.load-bar{height:100%;width:0%;background:linear-gradient(90deg,#4facfe,#ffd700);border-radius:99px;transition:width .15s ease}

/* ── Menu Screen ── */
#menuScreen{
  position:relative;
  background:linear-gradient(-45deg,#0d0d1a,#1a1040,#0d1f3c,#1a0d2e,#0d1a2e,#1a1040);
  background-size:400% 400%;
  animation:bgAnim 18s ease infinite;
  flex-direction:column;align-items:center;justify-content:center;gap:0;overflow:hidden;
}
@keyframes bgAnim{
  0%{background-position:0% 50%}
  50%{background-position:100% 50%}
  100%{background-position:0% 50%}
}
#menuScreen::before{
  content:'';position:fixed;inset:0;
  background:
    radial-gradient(circle at 15% 85%,rgba(88,101,242,.22) 0%,transparent 45%),
    radial-gradient(circle at 85% 15%,rgba(235,69,158,.18) 0%,transparent 45%),
    radial-gradient(circle at 50% 50%,rgba(79,140,254,.08) 0%,transparent 40%),
    radial-gradient(circle at 75% 75%,rgba(67,233,123,.07) 0%,transparent 35%);
  pointer-events:none;z-index:0;
}
.menu-glow-orb{
  position:fixed;border-radius:50%;pointer-events:none;z-index:0;
  filter:blur(60px);opacity:.13;animation:orbFloat 20s ease-in-out infinite;
}
@keyframes orbFloat{
  0%,100%{transform:translate(0,0)}
  33%{transform:translate(30px,-20px)}
  66%{transform:translate(-20px,30px)}
}
.menu-particle{
  position:fixed;width:3px;height:3px;background:rgba(255,255,255,.6);
  border-radius:50%;pointer-events:none;z-index:1;
  animation:floatPart 10s ease-in-out infinite;box-shadow:0 0 4px rgba(255,255,255,.4);
}
@keyframes floatPart{
  0%,100%{transform:translateY(0) translateX(0);opacity:.6}
  33%{transform:translateY(-30px) translateX(12px);opacity:.9}
  66%{transform:translateY(-55px) translateX(-8px);opacity:.4}
}
.menu-card{
  position:relative;z-index:2;
  background:rgba(13,17,23,.75);
  border:1px solid rgba(255,255,255,.12);
  border-radius:24px;padding:32px 30px;width:min(360px,94vw);
  display:flex;flex-direction:column;gap:14px;
  box-shadow:0 25px 60px rgba(0,0,0,.6),0 0 80px rgba(88,101,242,.12),inset 0 1px 0 rgba(255,255,255,.1);
  backdrop-filter:blur(24px);-webkit-backdrop-filter:blur(24px);
}
.menu-title{
  font-size:2rem;font-weight:700;text-align:center;letter-spacing:3px;
  background:linear-gradient(135deg,#fff 0%,#ffd700 50%,#fff 100%);
  background-clip:text;-webkit-background-clip:text;color:transparent;
  text-shadow:none;animation:titlePulse 3s ease-in-out infinite;
}
@keyframes titlePulse{
  0%,100%{filter:drop-shadow(0 0 6px rgba(255,215,0,.4))}
  50%{filter:drop-shadow(0 0 18px rgba(255,215,0,.8))}
}
.menu-badge{
  font-size:.65rem;color:rgba(255,215,0,.7);text-align:center;
  letter-spacing:4px;text-transform:uppercase;margin-top:-10px;font-weight:700;
}
.inp{
  background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.18);
  border-radius:10px;color:#fff;padding:11px 14px;font-size:.95rem;
  font-family:inherit;width:100%;transition:all .2s;
}
.inp:focus{outline:none;border-color:rgba(255,215,0,.6);background:rgba(255,255,255,.1);box-shadow:0 0 0 3px rgba(255,215,0,.12)}
.inp::placeholder{color:rgba(255,255,255,.35)}
.divider{height:1px;background:rgba(255,255,255,.1);margin:2px 0}
.btn{
  border:1px solid rgba(255,255,255,.2);border-radius:10px;
  padding:11px 16px;font-family:inherit;font-size:.9rem;font-weight:700;cursor:pointer;
  transition:all .3s cubic-bezier(.175,.885,.32,1.275);
  display:flex;align-items:center;justify-content:center;gap:8px;
  letter-spacing:.5px;position:relative;overflow:hidden;
  backdrop-filter:blur(5px);-webkit-backdrop-filter:blur(5px);
}
.btn::before{
  content:'';position:absolute;top:0;left:-100%;width:100%;height:100%;
  background:linear-gradient(90deg,transparent,rgba(255,255,255,.15),transparent);
  transition:.5s;
}
.btn:hover::before{left:100%}
.btn:hover{transform:translateY(-2px) scale(1.03);filter:brightness(1.15);box-shadow:0 8px 25px rgba(0,0,0,.4)}
.btn:active{transform:scale(.96)}
.btn-primary{background:linear-gradient(135deg,#3b82f6,#1d4ed8);box-shadow:0 4px 15px rgba(37,99,235,.35)}
.btn-secondary{background:rgba(255,255,255,.08);color:#fff}
.btn-green{background:linear-gradient(135deg,#22c55e,#15803d);color:#000;box-shadow:0 4px 12px rgba(34,197,94,.3)}
.btn-red{background:linear-gradient(135deg,#ef4444,#b91c1c);box-shadow:0 4px 12px rgba(220,38,38,.3)}
.btn-purple{background:linear-gradient(135deg,#a855f7,#7c3aed);box-shadow:0 4px 12px rgba(168,85,247,.3)}
.btn-full{width:100%}
.row{display:flex;gap:8px}
.row .btn{flex:1}
.mode-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.mode-btn{
  background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);
  border-radius:12px;padding:16px 10px;cursor:pointer;text-align:center;
  transition:all .25s cubic-bezier(.175,.885,.32,1.275);
  display:flex;flex-direction:column;align-items:center;gap:6px;
  position:relative;overflow:hidden;
}
.mode-btn::before{
  content:'';position:absolute;inset:0;opacity:0;
  background:linear-gradient(135deg,rgba(255,215,0,.12),rgba(88,101,242,.12));
  transition:opacity .25s;
}
.mode-btn:hover::before{opacity:1}
.mode-btn:hover{border-color:rgba(255,215,0,.45);transform:translateY(-2px) scale(1.03);box-shadow:0 8px 24px rgba(0,0,0,.4)}
.mode-btn:active{transform:scale(.96)}
.mode-btn .m-icon{font-size:1.6rem;line-height:1}
.mode-btn .m-label{font-size:.78rem;font-weight:700;color:#e6edf3}
.mode-btn .m-sub{font-size:.65rem;color:rgba(255,255,255,.45)}
/* Mode button themed colors */
.mode-btn.m-1v1{border-color:rgba(59,130,246,.35);background:rgba(37,99,235,.12)}
.mode-btn.m-1v1:hover{border-color:rgba(59,130,246,.7);box-shadow:0 8px 24px rgba(37,99,235,.35)}
.mode-btn.m-1v1 .m-label{color:#93c5fd}
.mode-btn.m-2v2{border-color:rgba(168,85,247,.35);background:rgba(124,58,237,.12)}
.mode-btn.m-2v2:hover{border-color:rgba(168,85,247,.7);box-shadow:0 8px 24px rgba(124,58,237,.35)}
.mode-btn.m-2v2 .m-label{color:#c4b5fd}
.mode-btn.m-survival{border-color:rgba(34,197,94,.35);background:rgba(21,128,61,.12)}
.mode-btn.m-survival:hover{border-color:rgba(34,197,94,.7);box-shadow:0 8px 24px rgba(34,197,94,.35)}
.mode-btn.m-survival .m-label{color:#86efac}
.mode-btn.m-sandbox{border-color:rgba(245,158,11,.35);background:rgba(180,83,9,.12)}
.mode-btn.m-sandbox:hover{border-color:rgba(245,158,11,.7);box-shadow:0 8px 24px rgba(245,158,11,.35)}
.mode-btn.m-sandbox .m-label{color:#fcd34d}
.diff-row{display:flex;gap:6px}
.diff-btn{
  flex:1;padding:9px;border-radius:10px;border:1px solid rgba(255,255,255,.15);
  background:rgba(255,255,255,.06);color:rgba(255,255,255,.7);font-family:inherit;
  font-size:.78rem;font-weight:700;cursor:pointer;transition:all .2s;text-align:center;
}
.diff-btn[data-diff="easy"]{border-color:rgba(96,165,250,.3);color:rgba(147,197,253,.8)}
.diff-btn[data-diff="easy"]:hover{background:rgba(59,130,246,.2);border-color:rgba(96,165,250,.6);color:#bfdbfe}
.diff-btn[data-diff="easy"].active{background:linear-gradient(135deg,rgba(59,130,246,.35),rgba(96,165,250,.25));color:#93c5fd;border-color:rgba(96,165,250,.7);box-shadow:0 0 12px rgba(59,130,246,.3)}
.diff-btn[data-diff="normal"]{border-color:rgba(52,211,153,.3);color:rgba(110,231,183,.8)}
.diff-btn[data-diff="normal"]:hover{background:rgba(16,185,129,.2);border-color:rgba(52,211,153,.6);color:#6ee7b7}
.diff-btn[data-diff="normal"].active{background:linear-gradient(135deg,rgba(16,185,129,.35),rgba(52,211,153,.25));color:#6ee7b7;border-color:rgba(52,211,153,.7);box-shadow:0 0 12px rgba(16,185,129,.3)}
.diff-btn[data-diff="hard"]{border-color:rgba(239,68,68,.3);color:rgba(252,165,165,.8)}
.diff-btn[data-diff="hard"]:hover{background:rgba(220,38,38,.25);border-color:rgba(239,68,68,.6);color:#fca5a5}
.diff-btn[data-diff="hard"].active{background:linear-gradient(135deg,rgba(220,38,38,.4),rgba(239,68,68,.3));color:#fca5a5;border-color:rgba(239,68,68,.8);box-shadow:0 0 14px rgba(239,68,68,.4)}
select.inp option{background:#1a1a2e}

/* ── Lobby Screen ── */
#lobbyScreen{
  background:linear-gradient(-45deg,#0d0d1a,#1a1040,#0d1f3c);
  background-size:400% 400%;animation:bgAnim 18s ease infinite;
  flex-direction:column;align-items:center;justify-content:center;gap:16px;padding:16px;
}
.lobby-card{
  background:rgba(13,17,23,.8);border:1px solid rgba(255,255,255,.12);
  border-radius:20px;padding:22px;width:min(520px,96vw);
  display:flex;flex-direction:column;gap:14px;
  box-shadow:0 25px 60px rgba(0,0,0,.6),inset 0 1px 0 rgba(255,255,255,.08);
  backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);
}
.lobby-header{display:flex;align-items:center;justify-content:space-between}
.lobby-title{font-size:1.1rem;font-weight:700}
.room-code-box{background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:6px 12px;font-size:.8rem;color:var(--text-muted);display:flex;align-items:center;gap:6px}
.room-code-box span{color:var(--accent);font-weight:700;letter-spacing:1px}
.teams-row{display:flex;gap:12px}
.team-col{flex:1;background:var(--surface2);border-radius:8px;padding:12px;min-height:80px}
.team-col h4{font-size:.78rem;color:var(--text-muted);font-weight:600;margin-bottom:8px;text-transform:uppercase;letter-spacing:1px}
.player-chip{display:flex;align-items:center;gap:8px;padding:6px 8px;border-radius:6px;margin-bottom:4px;background:rgba(255,255,255,.04)}
.player-chip .p-dot{width:10px;height:10px;border-radius:50%}
.player-chip .p-name{font-size:.85rem;font-weight:600;flex:1}
.player-chip .p-status{font-size:.75rem;color:var(--text-muted)}
.color-row{display:flex;flex-wrap:wrap;gap:8px;padding:4px 0}
.color-dot{width:26px;height:26px;border-radius:50%;cursor:pointer;border:2px solid transparent;transition:transform .15s,border-color .15s}
.color-dot:hover{transform:scale(1.15)}
.color-dot.selected{border-color:var(--text)}
.color-dot.disabled{opacity:.35;pointer-events:none}
.ready-row{display:flex;gap:8px}
.auto-timer{text-align:center;font-size:.8rem;color:var(--text-muted)}
.auto-timer strong{color:var(--accent)}

/* ── Matching Screen ── */
#matchScreen{
  background:linear-gradient(-45deg,#0d0d1a,#1a1040,#0d1f3c);
  background-size:400% 400%;animation:bgAnim 18s ease infinite;
  flex-direction:column;align-items:center;justify-content:center;gap:20px;
}
.match-spinner{width:52px;height:52px;border:3px solid rgba(255,255,255,.15);border-top-color:#ffd700;border-radius:50%;animation:spin .8s linear infinite;box-shadow:0 0 20px rgba(255,215,0,.25)}
@keyframes spin{to{transform:rotate(360deg)}}
.match-text{color:rgba(255,255,255,.7);font-size:.9rem;letter-spacing:1px}

/* ── Game Screen ── */
#gameScreen{background:#0d0d1a;position:relative}
#pixi-wrap{
  position:fixed;
  top:44px;       /* below HUD top */
  left:0;right:0;
  bottom:86px;    /* above HUD bottom dock */
  overflow:hidden;
  background:#0d0d1a;
}
@media(max-width:600px){
  #pixi-wrap{bottom:96px}
}

/* ── HUD Top ── */
#hud-top{
  position:fixed;top:0;left:0;right:0;z-index:500;height:44px;
  display:flex;align-items:center;padding:0 12px;gap:10px;
  background:rgba(13,17,23,.95);
  border-bottom:1px solid rgba(88,166,255,.2);
  backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);
  box-shadow:0 2px 20px rgba(0,0,0,.4),0 1px 0 rgba(88,166,255,.1);
}
.hud-base{display:flex;align-items:center;gap:6px;flex:1}
.hud-base.right{justify-content:flex-end}
.base-name{
  font-size:.78rem;font-weight:700;color:var(--text-muted);
  max-width:90px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
}
.base-hp-wrap{
  flex:1;max-width:120px;height:6px;
  background:rgba(255,255,255,.08);border-radius:99px;overflow:hidden;
  box-shadow:inset 0 1px 2px rgba(0,0,0,.4);
}
.base-hp-fill{height:100%;border-radius:99px;transition:width .2s ease;box-shadow:0 0 6px currentColor}
#hud-center{display:flex;flex-direction:column;align-items:center;gap:2px}
.btn-exit-hud{
  background:rgba(248,81,73,.12);border:1px solid rgba(248,81,73,.35);
  color:var(--red);padding:5px 12px;border-radius:8px;font-size:.75rem;font-weight:700;
  cursor:pointer;transition:all .2s;font-family:inherit;
}
.btn-exit-hud:hover{background:var(--red);color:#fff;box-shadow:0 0 12px rgba(248,81,73,.4)}

/* ── HUD Bottom (Dock) ── */
#hud-bot{position:fixed;bottom:0;left:0;right:0;z-index:500;padding:5px 8px;background:rgba(13,17,23,.95);border-top:1px solid var(--border);backdrop-filter:blur(6px)}
.energy-upg-row{display:flex;align-items:center;justify-content:center;gap:10px;margin-bottom:6px}
/* [UPDATE] ปุ่มอัปเกรดพลังงาน ─ ขยายใหญ่ขึ้นให้กดง่ายและเห็นชัด (เดิมไม่มี CSS กำหนดเลย ใช้ default browser button) */
.energy-upg-btn{
  font-family:inherit;font-size:.95rem;font-weight:800;
  padding:8px 22px;border-radius:10px;
  background:#3a2f00;border:2px solid rgba(255,215,0,.65);color:#ffd700;
  cursor:pointer;transition:all .15s;box-shadow:0 2px 8px rgba(0,0,0,.5);
}
.energy-upg-btn:hover:not(:disabled){background:#4d3f00;transform:scale(1.05)}
.energy-upg-btn:disabled{opacity:.5;cursor:not-allowed}
.energy-upg-btn.affordable{background:#1a4d2e;border-color:#3fb950;color:#56d364}
.energy-upg-btn.affordable:hover{background:#215e3a}
.energy-row{display:flex;align-items:center;gap:8px;margin-bottom:6px;position:relative}
.energy-bar-wrap{flex:1;height:14px;background:var(--surface2);border-radius:99px;overflow:hidden;min-width:60px;position:relative}
.energy-bar-fill{height:100%;background:linear-gradient(90deg,#3fb950,#56d364);border-radius:99px;transition:width .4s cubic-bezier(.25,.46,.45,.94),background .3s ease;will-change:width}
.energy-bar-fill.at-max{background:linear-gradient(90deg,#ef4444,#b91c1c) !important}
.energy-text{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);font-size:.7rem;color:#fff;white-space:nowrap;text-shadow:0 1px 2px rgba(0,0,0,.9);font-weight:700;pointer-events:none;z-index:1}
.energy-text strong{color:#fff}
/* [UPDATE] ย้ายตัวนับ limit ตัวละคร (งานที่เพิ่มเรื่อยๆ) จากการลอยกึ่งกลางบังหลอดพลังงาน มาอยู่ข้างปุ่มอัปเกรดพลังงานแทน (ใน .energy-upg-row) */
.unit-count-text{font-size:.8rem;font-weight:700;color:var(--text-muted);white-space:nowrap;padding:3px 10px;background:rgba(13,17,23,.85);border-radius:6px;border:1px solid rgba(255,255,255,.15)}
.dock{display:flex;flex-wrap:wrap;column-gap:4px;row-gap:16px;padding-bottom:2px;padding-top:34px;justify-content:center}
.card{background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:6px 4px 4px;width:66px;display:flex;flex-direction:column;align-items:center;gap:1px;cursor:pointer;position:relative;transition:border-color .15s,opacity .15s,filter .2s;flex-shrink:0}
.card:hover{border-color:var(--accent)}
.card:active{transform:scale(.95)}
.card.disabled{opacity:.45;pointer-events:none}
.card .c-icon{width:40px;height:40px;object-fit:contain;display:block;image-rendering:auto}
.card .c-name{font-size:.52rem;color:var(--text-muted);font-weight:700;line-height:1;text-align:center;width:100%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;letter-spacing:-.01em}
.card .c-cost{font-size:.68rem;color:var(--accent);font-weight:700}
.card .c-limit{font-size:.6rem;color:var(--text-muted)}
.card-cd{position:absolute;inset:0;background:rgba(13,17,23,.8);border-radius:8px;display:none;align-items:center;justify-content:center;font-size:.85rem;font-weight:700;color:var(--red)}
.card-cd.active{display:flex}
.card.auto-card.on{border-color:var(--green)}
.card.at-limit{opacity:.4;filter:grayscale(.6)}
.card.on-cooldown .c-icon{opacity:.6}
.card.auto-card.on .c-icon::after{content:'✓';font-size:.6rem;color:var(--green);position:absolute;top:3px;right:4px}
/* ── At unit limit → red border + background ── */
.card.unit-maxed{
  border-color:#ef4444 !important;
  background:rgba(239,68,38,.15) !important;
  box-shadow:none;
}
/* ── All units at cap → dim all unit cards ── */
.card.at-capacity{
  opacity:.35 !important;
  filter:grayscale(.7) brightness(.5) !important;
  pointer-events:none !important;
  border-color:#ef4444 !important;
  background:rgba(239,68,38,.12) !important;
}
/* ── Energy too low to spawn → dim only spawn-related card content.
   Keep the info button and upgrade tooltip fully usable because card upgrades
   have their own cost and must not depend on the unit's spawn cost. ── */
.card.no-energy{cursor:not-allowed}
.card.no-energy .c-icon,
.card.no-energy .c-name,
.card.no-energy .c-cost,
.card.no-energy .c-limit,
.card.no-energy .c-cardlv{filter:brightness(.35) saturate(.4)}
.card.no-energy .c-cost{color:var(--red)}
.card.no-energy .card-info-btn,
.card.no-energy .card-tooltip{filter:none;opacity:initial}
.card.no-energy .card-tooltip:not(.show){opacity:0}

/* ── [NEW] กรอบการ์ดเปลี่ยนสีตามระดับ (Lv.0-5) ── กำหนดผ่าน inline style ที่ _applyCardLevelStyle() ── */
.card{border-width:2px}
/* ── [NEW] Info button ─ คลิกเปิด/ปิด tooltip สถานะ มุมขวาบนของการ์ด ───────── */
.card-info-btn{
  position:absolute;top:-6px;right:-6px;
  width:16px;height:16px;border-radius:99px;
  background:var(--surface2,#1c2128);border:1px solid var(--border);
  display:flex;align-items:center;justify-content:center;
  font-size:.55rem;font-weight:700;color:var(--text-muted);
  cursor:pointer;z-index:3;line-height:1;
  transition:background .15s,color .15s,transform .15s;
}
.card-info-btn:hover{background:var(--accent);color:#fff;transform:scale(1.1)}
.card-info-btn.active{background:var(--accent);color:#fff}

/* ── [NEW] Card level badge ─ ป้ายลอยแสดงสถานะระดับ มุมซ้ายบนของการ์ด ───────────── */
.c-cardlv{
  position:absolute;top:-6px;left:-6px;
  min-width:16px;height:16px;padding:0 3px;
  display:none;align-items:center;justify-content:center;
  border-radius:99px;background:var(--purple,#bc8cff);
  color:#1a1024;font-family:inherit;font-size:.52rem;font-weight:700;line-height:1;
  box-shadow:0 1px 4px rgba(0,0,0,.5);z-index:2;pointer-events:none;
}
.c-cardlv.show{display:flex}

/* ── [UPDATE] ปุ่มอัปเกรดการ์ด ─ เปลี่ยนจากไอคอนลูกศรเป็นคำว่า "อัปเกรด" แทน กะทัดรัดอ่านง่ายขึ้น ───────── */
.c-upg-btn{
  position:absolute;top:-14px;left:50%;transform:translateX(-50%);
  min-width:52px;height:18px;padding:0 6px;
  display:none;align-items:center;justify-content:center;
  border-radius:99px;background:#3a2f00;border:1.5px solid rgba(255,215,0,.65);
  color:#ffd700;font-family:inherit;font-size:.5rem;font-weight:800;line-height:1;white-space:nowrap;
  cursor:pointer;z-index:4;box-shadow:0 2px 6px rgba(0,0,0,.6);
  transition:background .15s,border-color .15s,color .15s,transform .15s;
}
.c-upg-btn.affordable{background:#1a4d2e;border-color:#3fb950;color:#56d364}
.c-upg-btn.affordable:hover{background:#215e3a;transform:translateX(-50%) scale(1.08)}
.c-upg-btn.show{display:flex}
.c-upg-btn:hover:not(:disabled){background:#4d3f00;transform:translateX(-50%) scale(1.08)}
.c-upg-btn:disabled{opacity:.45;cursor:not-allowed}
.c-upg-btn.maxed{background:rgba(227,179,65,.25);border-color:var(--yellow,#e3b341);color:var(--yellow,#e3b341);cursor:default}
/* ── [UPDATE] ป้ายราคาอัปเกรด ─ ย้ายมาอยู่เหนือปุ่มอัปเกรดโดยตรง (กึ่งกลางด้านบนสุด) ───────── */
.c-upg-alert{
  position:absolute;top:-30px;left:50%;transform:translateX(-50%);
  min-width:20px;height:16px;padding:0 4px;
  display:none;align-items:center;justify-content:center;
  border-radius:99px;background:rgba(13,17,23,.95);border:1px solid rgba(255,255,255,.25);
  color:#e6edf3;font-family:inherit;font-size:.58rem;font-weight:700;line-height:1;white-space:nowrap;
  box-shadow:0 1px 4px rgba(0,0,0,.6);z-index:2;pointer-events:none;
}
.c-upg-alert.show{display:flex}
.c-upg-alert.affordable{background:rgba(26,77,46,.95);border-color:#3fb950;color:#56d364}

/* ── [NEW] Card tooltip ─ เปิด/ปิดด้วยการคลิก .card-info-btn (ป็อบอัพกรอบลอยด้านบนการ์ด) ───────── */
.card-tooltip{
  position:absolute;bottom:calc(100% + 8px);left:50%;transform:translateX(-50%) translateY(4px);
  min-width:180px;max-width:220px;padding:10px 12px;border-radius:8px;
  background:rgba(13,17,23,.98);border:1px solid var(--border);
  box-shadow:0 8px 24px rgba(0,0,0,.6);
  font-size:.65rem;line-height:1.5;color:#fff;text-align:left;
  white-space:normal;pointer-events:auto;z-index:1000;
  opacity:0;visibility:hidden;transition:opacity .15s,transform .15s;
}
.card-tooltip.show{opacity:1;visibility:visible;transform:translateX(-50%) translateY(0)}
.card-tooltip .tt-title{font-weight:700;color:var(--accent);margin-bottom:4px;font-size:.75rem}
.card-tooltip .tt-row{display:flex;justify-content:space-between;gap:10px;margin-bottom:2px}
.card-tooltip .tt-row span:last-child{color:var(--text-muted);font-weight:600}
.card-tooltip .tt-row.tt-lv span:last-child{color:var(--purple,#bc8cff)}
/* [FIX] เอาปุ่มม่วงใน tooltip ออก ─ การอัปเกรดทำผ่านปุ่มบนหัวการ์ด (.c-upg-btn) เท่านั้น tooltip โชว์เฉพาะ state */
.card-tooltip .tt-upgrade-hint{
  margin-top:8px;padding:6px 8px;border-radius:6px;text-align:center;
  font-size:.68rem;font-weight:700;background:rgba(255,255,255,.05);color:var(--text-muted);
}
.card-tooltip .tt-upgrade-hint.ready{background:rgba(63,185,80,.15);color:#56d364}
/* ── Shake on failed spawn ── */
@keyframes cardShake{0%,100%{transform:translateX(0)}20%{transform:translateX(-5px)}40%{transform:translateX(5px)}60%{transform:translateX(-4px)}80%{transform:translateX(3px)}}
.card.spawn-fail{animation:cardShake .35s ease-out}

/* ── Floating spawn image ── */
@keyframes spawnFloat{
  0%  {transform:translateY(0) scale(1);   opacity:1}
  60% {transform:translateY(-55px) scale(1.3); opacity:.9}
  100%{transform:translateY(-90px) scale(.8);  opacity:0}
}
.spawn-float{
  position:fixed;pointer-events:none;z-index:9990;
  line-height:1;
  animation:spawnFloat .85s cubic-bezier(.25,.46,.45,.94) forwards;
}

/* ── Countdown / Timer animations ── */
@keyframes timerPulse{0%,100%{transform:scale(1);opacity:1}50%{transform:scale(1.18);opacity:.85}}
@keyframes timerUrgent{0%,100%{transform:scale(1);color:var(--red)}50%{transform:scale(1.25);color:#ff8080}}
@keyframes timerTick{0%{transform:translateY(-3px);opacity:0}30%{opacity:1}80%{opacity:1}100%{transform:translateY(0);opacity:1}}
@keyframes waveIn{0%{transform:scale(1.4) translateX(-50%);opacity:0}100%{transform:scale(1) translateX(-50%);opacity:1}}
@keyframes barShrink{from{width:100%}to{width:0%}}
.timer-tick{animation:timerTick .18s ease-out}
.timer-urgent{animation:timerUrgent .5s ease-in-out infinite}

/* ── Survival HUD (top-right panel) ── */
#survHud{
  position:fixed;top:52px;right:10px;
  background:rgba(13,17,23,.92);
  border:1px solid rgba(63,185,80,.6);
  border-radius:12px;padding:10px 16px;z-index:400;display:none;
  min-width:130px;backdrop-filter:blur(8px);
  box-shadow:0 0 20px rgba(63,185,80,.15),inset 0 1px 0 rgba(255,255,255,.06);
  animation:fadeSlideIn .3s ease;
}
@keyframes fadeSlideIn{from{opacity:0;transform:translateX(12px)}to{opacity:1;transform:translateX(0)}}
#survHud .wave-label{font-size:.68rem;color:rgba(63,185,80,.7);font-weight:700;letter-spacing:1px;text-transform:uppercase;margin-bottom:2px}
#survHud .wave-no{font-size:1.5rem;font-weight:900;color:#3fb950;line-height:1;margin-bottom:4px}
#survHud .zombie-ct{font-size:.82rem;color:var(--text-muted);font-weight:600}
#waveTimerWrap{
  position:fixed;top:56px;left:50%;transform:translateX(-50%);
  z-index:400;display:none;text-align:center;min-width:180px;
  background:rgba(13,17,23,.88);border:1px solid rgba(255,255,255,.1);
  border-radius:10px;padding:6px 14px;backdrop-filter:blur(6px);
}
#waveTimerLabel{font-size:.72rem;color:var(--yellow);margin-bottom:4px;font-weight:700}
#waveTimerBar{height:6px;background:var(--surface2);border-radius:99px;overflow:hidden;width:160px;margin:0 auto}
#waveTimerFill{height:100%;background:var(--green);border-radius:99px;transition:width .25s linear}

/* ── Modals ── */
.modal-overlay{position:fixed;inset:0;background:rgba(0,0,0,.82);z-index:1000;display:none;align-items:center;justify-content:center;padding:16px;backdrop-filter:blur(4px)}
.modal-overlay.active{display:flex;animation:modalIn .25s ease}
@keyframes modalIn{from{opacity:0;transform:scale(.95)}to{opacity:1;transform:scale(1)}}
.modal{
  background:rgba(13,17,23,.95);border:1px solid rgba(255,255,255,.12);
  border-radius:16px;padding:24px;width:min(460px,94vw);max-height:90vh;
  overflow-y:auto;display:flex;flex-direction:column;gap:16px;
  box-shadow:0 25px 60px rgba(0,0,0,.7),0 0 60px rgba(88,101,242,.1),inset 0 1px 0 rgba(255,255,255,.08);
  backdrop-filter:blur(20px);-webkit-backdrop-filter:blur(20px);
}
.modal h2{font-size:1.1rem;font-weight:700;color:var(--text)}
.modal p{font-size:.85rem;color:var(--text-muted);line-height:1.5}

/* ── Quality Popup ── */
#qualityModal .modal{max-width:400px}
.quality-opt{
  display:flex;align-items:center;gap:14px;padding:14px 16px;border-radius:12px;
  border:1px solid rgba(255,255,255,.1);cursor:pointer;transition:all .2s;
  background:rgba(255,255,255,.04);
}
.quality-opt:hover{border-color:rgba(255,215,0,.4);background:rgba(255,215,0,.06);transform:translateX(4px)}
.quality-opt:active{transform:scale(.98)}
.quality-icon{font-size:1.6rem;flex-shrink:0}
.quality-info h3{font-size:.9rem;font-weight:700;margin-bottom:2px}
.quality-info p{font-size:.72rem;color:var(--text-muted);margin:0}

/* ── Guide Modal ── */
#guideModal .modal{max-width:680px}
.guide-table{width:100%;border-collapse:collapse;font-size:.75rem}
.guide-table th{background:rgba(88,166,255,.12);color:#7dd3fc;padding:7px 6px;text-align:center;border-bottom:1px solid rgba(255,255,255,.08);font-weight:700}
.guide-table td{padding:6px;text-align:center;border-bottom:1px solid rgba(255,255,255,.05);color:#e6edf3}
.guide-table td:first-child{text-align:left;white-space:nowrap}
.guide-table tr:hover td{background:rgba(255,255,255,.04)}

/* ── Vote Modal ── */
#voteModal .modal{max-width:480px;overflow:hidden}
.vote-header{text-align:center}
.vote-header h2{font-size:1rem}
.vote-timer{font-size:2rem;font-weight:700;color:var(--accent);text-align:center;line-height:1}
.vote-cards{display:flex;gap:10px}
.vote-card{flex:1;background:var(--surface2);border:2px solid var(--border);border-radius:8px;padding:12px 8px;cursor:pointer;text-align:center;transition:all .15s;display:flex;flex-direction:column;gap:5px;align-items:center}
.vote-card:hover{border-color:var(--accent)}
.vote-card.voted{border-color:var(--accent);background:rgba(88,166,255,.1)}
.vote-card.winner{border-color:var(--green);background:rgba(63,185,80,.1)}
.vote-card.loser{opacity:.45}
.vote-card .v-icon{font-size:1.4rem}
.vote-card .v-name{font-size:.78rem;font-weight:700}
.vote-card .v-desc{font-size:.68rem;color:var(--text-muted);line-height:1.3}
.vote-card .v-count{font-size:.85rem;font-weight:700;color:var(--accent)}
.vote-card .v-picks{font-size:.62rem;color:var(--text-muted)}
.vote-card .v-picks.last{color:var(--red)}
.vote-result{background:rgba(63,185,80,.1);border:1px solid var(--green);border-radius:8px;padding:10px;font-size:.83rem;text-align:center;display:none}
.vote-result.active{display:block}

/* ── Game Over Modal ── */
#gameOverModal .modal{text-align:center;align-items:center}
#gameOverModal .go-icon{font-size:3rem}
#gameOverModal .go-title{font-size:1.3rem;font-weight:700;color:var(--yellow)}
#gameOverModal .go-desc{font-size:.85rem;color:var(--text-muted);line-height:1.6}

/* ── Freeze Overlay ── */
#freezeOverlay{position:fixed;inset:0;background:rgba(0,0,0,.8);z-index:9000;display:none;align-items:center;justify-content:center;flex-direction:column;gap:12px}
#freezeOverlay.active{display:flex}
#freezeOverlay p{color:var(--yellow);font-size:1rem;font-weight:700}

/* ── Endless Vote Modal ── */
#endlessVoteModal .modal{max-width:440px;text-align:center}
.endless-header h2{font-size:1.15rem;margin-bottom:4px}
.endless-timer{font-size:2.4rem;font-weight:900;color:#ffd700;line-height:1;margin:6px 0;text-shadow:0 0 20px rgba(255,215,0,.5)}
.endless-wave{font-size:.85rem;color:var(--text-muted)}
.endless-btns{display:flex;gap:10px;margin-top:8px}
.endless-btn{flex:1;border-radius:12px;padding:16px;font-family:inherit;font-size:.95rem;font-weight:700;cursor:pointer;border:2px solid transparent;transition:all .2s}
.endless-btn.yes{background:linear-gradient(135deg,#22c55e,#15803d);color:#000;border-color:#22c55e}
.endless-btn.no {background:rgba(248,81,73,.15);border-color:rgba(248,81,73,.4);color:#f87171}
.endless-btn:hover{transform:translateY(-3px) scale(1.04);filter:brightness(1.1)}
.endless-btn:active{transform:scale(.97)}
.endless-votes{display:flex;gap:8px;font-size:.8rem;color:var(--text-muted);justify-content:center;margin-top:4px}
.endless-votes span{padding:2px 10px;border-radius:99px;background:rgba(255,255,255,.07)}

/* ── Buff Log Button ── */
#buffLogBtn{position:fixed;top:52px;left:10px;background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:6px 10px;font-size:.75rem;font-weight:700;color:var(--text);cursor:pointer;display:none;z-index:400}
#buffLogBtn .badge{background:var(--accent);color:#000;border-radius:99px;padding:1px 6px;margin-left:4px;font-size:.68rem}

/* ── Language Toggle ── */
#btn-lang{
  position:absolute;top:14px;right:14px;
  background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.2);
  color:rgba(255,255,255,.8);border-radius:8px;padding:5px 12px;
  font-size:.72rem;font-weight:700;cursor:pointer;font-family:inherit;
  transition:all .2s;letter-spacing:.5px;z-index:3;
}
#btn-lang:hover{background:rgba(255,215,0,.18);border-color:rgba(255,215,0,.5);color:#ffd700}

/* ── Toast ── */
.toast{position:fixed;top:60px;left:50%;transform:translateX(-50%);background:var(--green);color:#000;padding:8px 20px;border-radius:20px;font-size:.85rem;font-weight:700;z-index:9999;pointer-events:none;animation:toastIn .25s ease}
@keyframes toastIn{from{opacity:0;transform:translateX(-50%) translateY(-8px)}to{opacity:1;transform:translateX(-50%) translateY(0)}}

/* ── Sandbox Controls ── */
#sandbox-bar{position:fixed;top:52px;left:50%;transform:translateX(-50%);background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:6px 12px;display:none;gap:8px;align-items:center;z-index:400}
#sandboxBar .side-badge{font-size:.8rem;font-weight:700;padding:4px 10px;border-radius:6px;cursor:pointer;transition:all .15s}
.side-left{background:rgba(59,130,246,.2);border:1px solid rgba(59,130,246,.5);color:#60a5fa}
.side-right{background:rgba(248,81,73,.2);border:1px solid rgba(248,81,73,.5);color:#f87171}
#sandboxToggleBtn{font-size:.75rem;font-weight:700;padding:5px 12px;border-radius:6px;border:1px solid var(--border);background:var(--surface2);color:var(--text);cursor:pointer;font-family:inherit;transition:all .15s}
#sandboxToggleBtn:hover{border-color:var(--accent);color:var(--accent)}

/* ── Speed Vote Panel ── */
#speedPanel{position:fixed;top:50%;right:10px;transform:translateY(-50%);background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:6px 10px;display:none;flex-direction:column;gap:5px;align-items:center;z-index:400;min-width:90px}
#speedPanel .spd-label{font-size:.6rem;color:var(--text-muted);letter-spacing:.5px;font-weight:700;text-transform:uppercase}
.spd-btn{font-size:.72rem;font-weight:700;padding:4px 10px;border-radius:6px;border:1px solid var(--border);background:var(--surface2);color:var(--text);cursor:pointer;font-family:inherit;transition:all .15s;width:100%}
.spd-btn:hover{border-color:var(--accent);color:var(--accent)}
.spd-btn.active{background:rgba(255,215,0,.15);border-color:#ffd700;color:#ffd700}
.spd-vote-info{font-size:.58rem;color:var(--text-muted);text-align:center}

/* ── [NEW] Speed Vote Popup — ชี้ที่ปุ่มเร่งความเร็ว พร้อมสถานะจำนวนคนกด ── */
#speedVotePopup{position:fixed;top:50%;right:112px;transform:translateY(-50%) translateX(8px);background:var(--surface);border:1px solid #ffd700;border-radius:10px;padding:8px 12px;z-index:401;display:none;align-items:center;gap:8px;box-shadow:0 4px 16px rgba(0,0,0,.35);opacity:0;transition:opacity .18s,transform .18s;pointer-events:none;white-space:nowrap}
#speedVotePopup.show{display:flex;opacity:1;transform:translateY(-50%) translateX(0)}
#speedVotePopup .svp-icon{font-size:1.1rem;animation:svpPulse 1s ease-in-out infinite}
#speedVotePopup .svp-text{font-size:.72rem;color:var(--text);font-weight:600}
#speedVotePopup .svp-count{font-size:.72rem;color:#ffd700;font-weight:800}
#speedVotePopup::after{content:'';position:absolute;top:50%;right:-7px;transform:translateY(-50%);border-width:7px 0 7px 7px;border-style:solid;border-color:transparent transparent transparent #ffd700}
@keyframes svpPulse{0%,100%{transform:scale(1)}50%{transform:scale(1.25)}}

/* ── Chat ── */
#chat-box{position:fixed;bottom:80px;left:10px;width:220px;z-index:400;display:flex;flex-direction:column;gap:4px}
#chat-msgs{display:flex;flex-direction:column;gap:3px;max-height:100px;overflow:hidden}
.chat-msg{font-size:.72rem;background:rgba(13,17,23,.8);border-radius:4px;padding:3px 7px;animation:fadeMsg 6s forwards}
@keyframes fadeMsg{0%,80%{opacity:1}100%{opacity:0}}
#chat-input-row{display:flex;gap:4px}
#chat-inp{flex:1;background:rgba(22,27,34,.9);border:1px solid var(--border);border-radius:6px;color:var(--text);padding:5px 8px;font-size:.75rem;font-family:inherit}
#chat-inp::placeholder{color:var(--text-muted)}
#chat-send{background:var(--accent);border:none;border-radius:6px;color:#000;padding:5px 8px;font-size:.75rem;cursor:pointer;font-weight:700}

/* ── Side join buttons ── */
.btn-side-l{background:rgba(59,130,246,.15);border:1px solid rgba(59,130,246,.5);color:#60a5fa}
.btn-side-r{background:rgba(248,81,73,.15);border:1px solid rgba(248,81,73,.5);color:#f87171}
.btn-side-l:hover{background:rgba(59,130,246,.3)}
.btn-side-r:hover{background:rgba(248,81,73,.3)}

/* ── Survival HUD ── */
#survHud{position:fixed;top:52px;right:10px;background:var(--surface);border:1px solid rgba(63,185,80,.5);border-radius:var(--radius);padding:8px 12px;z-index:400;min-width:100px;display:none;text-align:right}
#survHud .wave-no{font-size:1.1rem;font-weight:700;color:var(--green)}
#survHud .zombie-ct{font-size:.75rem;color:var(--text-muted)}

/* ── Responsive — Mobile ── */
@media(max-width:600px){
  /* Menu compact */
  .menu-card{width:96vw;padding:16px 14px;gap:12px}
  .menu-title{font-size:1.3rem}
  .mode-grid{grid-template-columns:1fr 1fr;gap:6px}
  .mode-btn{padding:10px 6px}
  .mode-btn .m-icon{font-size:1.2rem}
  .mode-btn .m-label{font-size:.72rem}
  .mode-btn .m-sub{display:none}

  /* Lobby */
  .lobby-card{width:96vw;padding:14px 12px}
  .teams-row{flex-direction:column;gap:8px}
  .team-col{min-height:auto}

  /* Dock — larger touch targets */
  #hud-bot{padding:4px 6px}
  .card{min-width:52px;max-width:58px;padding:4px 3px 3px}
  .card .c-icon{width:32px;height:32px}
  .card .c-name{font-size:.48rem}
  .card .c-cost{font-size:.62rem}
  .card .c-limit{font-size:.56rem}
  .energy-row{margin-bottom:4px}
  .energy-text{font-size:.68rem}
  .unit-count-text{font-size:.68rem;padding:2px 6px}
  .energy-upg-btn{font-size:.85rem;padding:7px 18px}
  .c-upg-btn{min-width:56px;height:26px;font-size:.7rem;top:-24px}

  /* Vote */
  .vote-cards{flex-direction:column}
  .vote-card{flex-direction:row;gap:10px;text-align:left;padding:10px}
  .vote-card .v-icon{font-size:1.2rem}

  /* HUD top compact */
  #hud-top{padding:5px 8px}
  .base-name{font-size:.68rem;max-width:65px}
  .btn-exit-hud{padding:4px 8px;font-size:.68rem}

  /* Survival */
  #survHud{top:46px;right:6px;padding:6px 10px}

  /* Chat — hide on mobile unless active */
  #chat-box{display:none}
}

@media(max-width:380px){
  .card{min-width:44px;max-width:50px}
  .card .c-icon{width:26px;height:26px}
  .card .c-name{font-size:.44rem}
}
`;

// ─── State ────────────────────────────────────────────────────────────────────
let _cdIntervals = {};  // type → setInterval id
let _voteInterval = null;
let _timerInterval = null;
let _autoRafId     = null;

// ─── Boot ─────────────────────────────────────────────────────────────────────
export function initUI() {
    // Inject CSS
    const style = document.createElement('style');
    style.textContent = CSS;
    document.head.appendChild(style);

    // Build HTML skeleton
    document.body.innerHTML = _buildHTML();

    // Cache DOM
    _cacheDOM();

    // Bind events
    _bindMenuEvents();
    _bindNetworkEvents();
    _bindGameEvents();

    // Show loading screen
    toScreen('loadScreen');
}

// ─── Screen Router ────────────────────────────────────────────────────────────
export function toScreen(id) {
    document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
    const el = document.getElementById(id);
    if (el) el.classList.add('active');
    // Clean up in-game overlays when leaving game
    if (id !== 'gameScreen') {
        const tp = document.getElementById('teamPanel');
        if (tp) tp.remove();
        const wb = document.getElementById('waveBanner');
        if (wb) wb.remove();
    }
}

// ─── DOM Cache ────────────────────────────────────────────────────────────────
let D = {};
function _cacheDOM() {
 const ids = [
 'loadScreen','loadBar','loadPct','loadAsset',
 'pName','rCode',
 'lobbyRoomCode','lobbyTeamL','lobbyTeamR','lobbyColors','lobbyLoadout','readyBtn',
 'hpFillL','hpFillR','nameL','nameR',
 'energyFill','energyText','unitCountText','energyUpgBtn',
 'dock',
 'survHud','waveNo','zombieCt','waveTimerWrap','waveTimerFill','waveTimerLabel','nextWaveWrap','nextWaveSec','waveProgFill','waveMax',
 'buffLogBtn','buffLogCount',
 'voteCards','voteTimer','voteResult',
 'goIcon','goTitle','goDesc',
 'freezeOverlay',
 'sandboxBar','sandboxSideBadge',
 'speedVotePopup','svpText','svpCount',
 'chatMsgs','chatInp',
 'qualityModal','guideModal',
 ];
    ids.forEach(id => { D[id] = document.getElementById(id); });
}

// ─── Pre-game Loading Screen (shown before entering game) ────────────────────
export async function showGameLoading(onDone) {
    const overlay = D.loadScreen;
    const bar     = D.loadBar;
    const asset   = D.loadAsset;
    const title   = D.loadScreen.querySelector('.load-title');
    const sub     = D.loadScreen.querySelector('.load-sub');

    if (!overlay) { onDone && onDone(); return; }

    if (title) title.innerHTML = '⚔️ ' + (_lang === 'th' ? 'เข้าสู่สนามรบ' : 'ENTERING BATTLE');
    if (sub) sub.style.display = 'none';

    overlay.classList.add('active');

    // Simulate progress steps: warm up renderer assets already cached
    const steps = [
        [10,  _lang === 'th' ? 'โหลด textures...' : 'Loading textures...'],
        [30,  _lang === 'th' ? 'เตรียม sprite sheets...' : 'Preparing sprite sheets...'],
        [55,  _lang === 'th' ? 'เตรียม GPU...' : 'Preparing GPU...'],
        [80,  _lang === 'th' ? 'สร้าง renderer...' : 'Building renderer...'],
        [95,  _lang === 'th' ? 'เข้าสู่สนามรบ...' : 'Entering battlefield...'],
        [100, '✅ ' + (_lang === 'th' ? 'พร้อม!' : 'Ready!')],
    ];

    for (const [pct, label] of steps) {
        if (bar)   bar.style.width   = pct + '%';
        if (asset) asset.textContent = label;
        await new Promise(r => setTimeout(r, pct === 100 ? 120 : 80));
    }

    await new Promise(r => setTimeout(r, 150));
    overlay.classList.remove('active');
    
    // Reset for potential reuse
    if (title) title.innerHTML = '⚔️ BATTLE WAR';
    if (sub) sub.style.display = 'block';
    
    onDone && onDone();
}

// ─── Loading Screen ───────────────────────────────────────────────────────────
export function updateLoadProgress(pct, assetName) {
    if (D.loadBar)    D.loadBar.style.width   = pct + '%';
    if (D.loadPct)    D.loadPct.textContent   = pct + '%';
    if (D.loadAsset)  D.loadAsset.textContent = assetName || '';
}

export function onAssetsReady() {
    if (D.loadAsset) D.loadAsset.textContent = '✅ ' + (_lang === 'th' ? 'พร้อม!' : 'Ready!');
    setTimeout(() => toScreen('menuScreen'), 300);
}

// ─── Menu Screen ──────────────────────────────────────────────────────────────
// ── Graphic quality state ─────────────────────────────────────────────────────
let _graphicQuality = 'high';
let _pendingAction  = null;

function _askQuality(action) {
    _pendingAction = action;
    if (D.qualityModal) D.qualityModal.classList.add('active');
}
function _confirmQuality(q) {
    _graphicQuality = q;
    if (D.qualityModal) D.qualityModal.classList.remove('active');
    if (_pendingAction) { _pendingAction(); _pendingAction = null; }
}
// Export so network.js / renderer can read quality setting
export function getGraphicQuality() { return _graphicQuality; }

function _bindMenuEvents() {
    // Language toggle
    _on('btn-lang', _toggleLang);

    // Difficulty selector
    document.querySelectorAll('.diff-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.diff-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
        });
    });

    // Mode buttons — all ask quality first
    _on('btn-1v1',      () => _askQuality(() => _startCreate('1v1')));
    _on('btn-2v2',      () => _askQuality(() => _startCreate('2v2')));
    _on('btn-bot',      () => {
        const diff = document.querySelector('.diff-btn.active')?.dataset.diff || 'normal';
        _askQuality(() => _startCreate('bot', diff));
    });
    _on('btn-survival', () => _askQuality(() => _startCreate('survival')));
    _on('btn-sandbox',  () => _askQuality(() => _startCreate('sandbox')));
    _on('btn-join',     () => {
        const name = D.pName?.value.trim() || 'Player';
        const code = D.rCode?.value.trim().toUpperCase();
        if (!code) { _toast('Enter a room code first', 'error'); return; }
        _askQuality(() => joinRoom(code, name));
    });
    _on('btn-match1v1', () => _askQuality(() => { findMatch(D.pName?.value.trim() || 'Player'); toScreen('matchScreen'); }));
    _on('btn-match2v2', () => _askQuality(() => { findMatch2v2(D.pName?.value.trim() || 'Player'); toScreen('matchScreen'); }));
    _on('btn-cancel-match', () => { cancelMatch(); toScreen('menuScreen'); });

    // เข้าร่วมระหว่างเล่น — open new mid-join modal
    _on('btn-midjoin', () => _openMidJoinModal());

    // Mid-join modal controls
    _on('midJoinClose', () => _closeMidJoinModal());
    _on('midJoinSearch', () => _midJoinSearch());
    _on('midJoinBack',   () => _midJoinShowStep(1));
    _on('midJoinConfirm',() => _midJoinConfirm());

    // Quality modal choices
    _on('q-high',  () => _confirmQuality('high'));
    _on('q-low',   () => _confirmQuality('low'));
    _on('q-ultra', () => _confirmQuality('ultra'));
    _on('q-close', () => { if (D.qualityModal) D.qualityModal.classList.remove('active'); });

    // Guide modal — only wired from in-game HUD
    _on('guide-close', () => { if (D.guideModal) D.guideModal.classList.remove('active'); });
}

function _getDiff() {
    return document.querySelector('.diff-btn.active')?.dataset.diff || 'normal';
}

function _startCreate(mode, diff) {
    const name = D.pName?.value.trim() || 'Player';
    createRoom(name, mode, diff || _getDiff());
}

// ─── Lobby Screen ─────────────────────────────────────────────────────────────
function _bindNetworkEvents() {
    on(Events.ROOM_CREATED,  _onRoomCreated);
    on(Events.JOIN_SUCCESS,  _onJoinSuccess);
    on(Events.LOBBY_UPDATE,  _onLobbyUpdate);
    on(Events.AUTO_TIMER,    _onAutoTimer);
    on(Events.ERROR,         d => _toast(d.msg, 'error'));
    on(Events.ROOM_CODE_CHANGE, d => {
        // [FIX] Update session.rid so spawn/upgrade requests go to the new room ID
        if (d && d.roomId) {
            session.rid = d.roomId;
            if (D.lobbyRoomCode) D.lobbyRoomCode.querySelector('span').textContent = d.roomId;
            _toast(`🔑 Room code changed to ${d.roomId}`, 'info');
        }
    });
    on(Events.GAME_START,    _onGameStart);
    on(Events.WORLD_UPDATE,  _onWorldUpdate);
    on(Events.GAME_OVER,     _onGameOver);
    on(Events.GAME_OVER_SURVIVAL, _onGameOverSurvival);
    on(Events.REJOIN_SUCCESS, _onRejoinSuccess);
    on(Events.SURVIVAL_WAVE,  _onSurvivalWave);
    on(Events.VOTE_START,     _onVoteStart);
    on('wave_clear_bonus', d => {
        if (d && d.amount) _toast(`✅ Wave ${d.wave} Clear! +${d.amount} ⚡`, 'success');
    });
    on(Events.ENDLESS_VOTE_START,  _onEndlessVoteStart);
    on(Events.ENDLESS_VOTE_UPDATE, _onEndlessVoteUpdate);
    on(Events.ENDLESS_VOTE_END,    _onEndlessVoteEnd);
    on(Events.ENDLESS_START,       _onEndlessStart);
    on(Events.VOTE_UPDATE,    _onVoteUpdate);
    on(Events.VOTE_END,       _onVoteEnd);
    on(Events.JESTER_BUFF,    _onJesterBuff);
    on(Events.FREEZE,         d => {
        if (D.freezeOverlay) D.freezeOverlay.classList.toggle('active', d.frozen);
    });
    on(Events.CHAT_MSG,       _onChatMsg);
    on(Events.AUTO_SPAWN_STATUS, d => _updateAutoBtn(d.isAuto));
    // [NEW] Auto-bot spawn float: แสดง floating emoji เมื่อ auto-bot สปอนยูนิต
    on('auto_spawn_float', d => {
        if (!d || !d.type) return;
        const card = document.getElementById(`card-${d.type}`);
        if (card) _spawnFloatEmoji(d.type, card);
    });
    // [NEW] Card upgrade confirmed by server — sync cardLevels/energy และรีเฟรชการ์ด
    on('card_upgraded', d => {
        if (!d || !d.type) return;
        economy.cardLevels[d.type] = d.level;
        if (typeof d.energy === 'number') economy.energy = d.energy;
        _updateCardLevelBadge(d.type, d.level);
        _refreshCardTooltip(d.type); // อัปเดต tooltip ทันทีถ้ากำลังเปิดค้างอยู่
        if (D.energyText) D.energyText.textContent = `${Math.floor(economy.energy)}/${economy.maxEnergy}`;
        _toast(`⬆️ ${UNIT_NAMES[d.type] || d.type} upgraded to Lv.${d.level}!`, 'success');
    });
    on(Events.PLAYERS_UPDATE, d => {
        // Only rebuild team panel if currently in game — not on menu/lobby
        if (d && d.players && session.isPlaying) {
            _buildTeamPanel({ players: d.players, mode: d.mode || session.mode });
        }
    });

    on(Events.ROOM_PLAYERS, _onRoomPlayers);
    on(Events.ACTIVE_ROOMS, _onActiveRoomsForMidJoin);
    // Refresh active rooms every 6s when mid-join modal is open
    setInterval(() => {
        if (document.getElementById('midJoinModal')?.classList.contains('active')) getActiveRooms();
    }, 6000);
    on(Events.CONNECTED, () => setTimeout(getActiveRooms, 600));
}

// ─── Mid-Join Modal ────────────────────────────────────────────────────────────
let _midJoinTarget = null; // { rid, mode, selectedSlotIdx, selectedColor }
const _ALL_COLORS = ['#ff4757','#2ed573','#1e90ff','#ffa502','#3742fa','#2f3542','#8e44ad','#e84393','#00d2d3','#fff200'];

function _openMidJoinModal() {
    const modal = document.getElementById('midJoinModal');
    if (!modal) return;
    _midJoinShowStep(1);
    modal.classList.add('active');
    getActiveRooms();
    // Pre-fill code if one is typed in main join input
    const code = document.getElementById('rCode')?.value.trim().toUpperCase();
    if (code) { const inp = document.getElementById('midJoinCode'); if (inp) inp.value = code; }
}

function _closeMidJoinModal() {
    const m = document.getElementById('midJoinModal');
    if (m) m.classList.remove('active');
    _midJoinTarget = null;
}

function _midJoinShowStep(n) {
    const s1 = document.getElementById('midJoinStep1');
    const s2 = document.getElementById('midJoinStep2');
    if (s1) s1.style.display = n === 1 ? '' : 'none';
    if (s2) s2.style.display = n === 2 ? '' : 'none';
    const err = document.getElementById('midJoinError');
    if (err) { err.style.display = 'none'; err.textContent = ''; }
}

function _midJoinSearch() {
    const code = (document.getElementById('midJoinCode')?.value || '').trim().toUpperCase();
    if (!code) { _midJoinSetError('Enter a room code first'); return; }
    getRoomPlayers(code);
}

function _midJoinSetError(msg) {
    const err = document.getElementById('midJoinError');
    if (err) { err.textContent = msg; err.style.display = 'block'; }
}

function _onRoomPlayers(d) {
    if (d.error) { _midJoinSetError(d.error); return; }
    _midJoinTarget = { rid: d.rid, mode: d.mode, selectedSlotIdx: null, selectedColor: null };

    // Fill room info
    const infoEl = document.getElementById('midJoinRoomInfo');
    const modeLabel = {survival:'🧟 Survival','1v1':'⚔️ 1v1','2v2':'🛡️ 2v2',bot:'🤖 vs Bot',sandbox:'🏖️ Sandbox'}[d.mode]||d.mode;
    if (infoEl) infoEl.textContent = `${modeLabel} — Room ${d.rid}${d.mode==='survival'?' (Wave '+d.wave+')':''}`;

    // Build slot grid
    const slotsEl = document.getElementById('midJoinSlots');
    if (slotsEl) {
        slotsEl.innerHTML = '';
        d.players.forEach((p, idx) => {
            const slot = document.createElement('div');
            const isBotSlot = p.isBot || !p.connected;
            slot.style.cssText =
                `width:80px;min-height:70px;border-radius:8px;padding:6px 4px;text-align:center;` +
                `border:2px solid ${isBotSlot ? 'rgba(255,255,255,.2)' : p.color+'88'};` +
                `background:${isBotSlot ? 'rgba(255,255,255,.05)' : p.color+'22'};` +
                `cursor:${isBotSlot ? 'pointer' : 'default'};` +
                `box-shadow:${isBotSlot ? 'none' : '0 0 8px '+p.color+'44'};` +
                `transition:border .15s,background .15s;` +
                `display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;`;

            const sideLabel = p.side ? `<div style="font-size:.55rem;color:${p.side==='left'?'#7dd3fc':'#fca5a5'}">${p.side==='left'?'🔵 Left':'🔴 Right'}</div>` : '';
            slot.innerHTML =
                `<div style="font-size:1.1rem">${isBotSlot ? '🤖' : '👤'}</div>` +
                `<div style="width:10px;height:10px;border-radius:50%;background:${p.color};margin:0 auto"></div>` +
                `<div style="font-size:.58rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:72px;color:${isBotSlot?'rgba(255,255,255,.4)':'#fff'}">${p.name}</div>` +
                sideLabel +
                (isBotSlot ? `<div style="font-size:.55rem;color:#6ee7b7;margin-top:1px">Tap to take over</div>` : `<div style="font-size:.55rem;color:#6ee7b7;margin-top:1px">Playing</div>`);

            if (isBotSlot) {
                slot.onclick = () => {
                    // Deselect all
                    slotsEl.querySelectorAll('div[data-slot]').forEach(s => {
                        s.style.border = `2px solid rgba(255,255,255,.2)`;
                        s.style.background = 'rgba(255,255,255,.05)';
                    });
                    // Select this
                    slot.style.border = '2px solid #6ee7b7';
                    slot.style.background = 'rgba(16,185,129,.15)';
                    _midJoinTarget.selectedSlotIdx = idx;
                    _midJoinTarget.selectedSide = p.side;
                    _midJoinTarget.slotOriginalName = p.name; // keep for fallback
                    // Pre-fill name with player's own menu name (not slot's old name)
                    const nameInp = document.getElementById('midJoinName');
                    if (nameInp && !nameInp.value.trim()) {
                        nameInp.value = document.getElementById('pName')?.value || p.name;
                    }
                    // [FIX] Lock color to slot's original color — can't change it
                    _refreshColorPicker(p.color);
                };
                slot.setAttribute('data-slot', idx);
            }
            slotsEl.appendChild(slot);
        });
        // Add "new player" slot for survival
        if (d.mode === 'survival') {
            const newSlot = document.createElement('div');
            newSlot.setAttribute('data-slot', 'new');
            newSlot.style.cssText =
                `width:80px;min-height:70px;border-radius:8px;padding:6px 4px;text-align:center;` +
                `border:2px dashed rgba(255,255,255,.2);background:rgba(255,255,255,.03);` +
                `cursor:pointer;transition:border .15s,background .15s;` +
                `display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;`;
            newSlot.innerHTML = `<div style="font-size:1.2rem">➕</div><div style="font-size:.6rem;color:rgba(255,255,255,.5)">New Player</div>`;
            newSlot.onclick = () => {
                slotsEl.querySelectorAll('div[data-slot]').forEach(s => {
                    s.style.border = `2px dashed rgba(255,255,255,.2)`;
                    s.style.background = 'rgba(255,255,255,.03)';
                });
                newSlot.style.border = '2px solid #6ee7b7';
                newSlot.style.background = 'rgba(16,185,129,.15)';
                _midJoinTarget.selectedSlotIdx = 'new';
                _midJoinTarget.selectedSide = 'left';
                // Free color picker for new player
                _refreshColorPicker(null);
            };
            slotsEl.appendChild(newSlot);
        }
    }

    // Color picker — exclude colors used by ALL players (including bots/disconnected) to prevent duplicates
    const usedColors = d.players.map(p => p.color);
    const colorWrap = document.getElementById('midJoinColorPick');
    // Default color = first unused (for new slot in survival)
    let selColor = _ALL_COLORS.find(c => !usedColors.includes(c)) || _ALL_COLORS[0];
    _midJoinTarget.selectedColor = selColor;
    _midJoinTarget._slotColors = d.players.map(p => p.color); // store per-slot colors

    // Color picker only shown when no slot is selected yet (survival new-player slot)
    // When a bot slot is selected, color is fixed to that slot's original color
    const _refreshColorPicker = (fixedColor) => {
        if (!colorWrap) return;
        if (fixedColor) {
            // Show fixed color badge — no picker
            colorWrap.innerHTML =
                `<div style="display:flex;align-items:center;gap:5px;font-size:.65rem;color:rgba(255,255,255,.6)">` +
                `<div style="width:16px;height:16px;border-radius:50%;background:${fixedColor};border:2px solid #fff;flex-shrink:0"></div>` +
                `This slot's color</div>`;
            _midJoinTarget.selectedColor = fixedColor;
        } else {
            colorWrap.innerHTML = '';
            _ALL_COLORS.forEach(c => {
                const taken = usedColors.includes(c);
                const dot = document.createElement('div');
                dot.style.cssText =
                    `width:18px;height:18px;border-radius:50%;background:${c};cursor:${taken?'not-allowed':'pointer'};` +
                    `opacity:${taken?'.2':'1'};border:2px solid ${c===selColor?'#fff':'transparent'};` +
                    `flex-shrink:0;transition:border .1s;`;
                if (!taken) dot.onclick = () => {
                    selColor = c; _midJoinTarget.selectedColor = c;
                    colorWrap.querySelectorAll('div').forEach(d2 => d2.style.border='2px solid transparent');
                    dot.style.border = '2px solid #fff';
                };
                colorWrap.appendChild(dot);
            });
        }
    };
    _refreshColorPicker(null); // start with free picker (for survival new slot)

    // Pre-fill name
    const nameEl = document.getElementById('midJoinName');
    if (nameEl) nameEl.value = document.getElementById('pName')?.value || '';

    _midJoinShowStep(2);
}

function _midJoinConfirm() {
    if (!_midJoinTarget) return;
    const nameInput = document.getElementById('midJoinName')?.value.trim();
    // If name field is empty, use the slot's original name (keep existing identity)
    const name  = nameInput || _midJoinTarget.slotOriginalName || 'Player';
    const color = _midJoinTarget.selectedColor;
    const side  = _midJoinTarget.selectedSide || 'left';
    const slotIdx = _midJoinTarget.selectedSlotIdx; // exact slot index to takeover

    if (slotIdx === null && _midJoinTarget.mode !== 'survival') {
        _midJoinSetError('Please select a slot first'); return;
    }
    joinGame(_midJoinTarget.rid, name, side, color, slotIdx);
    _closeMidJoinModal();
}

function _onActiveRoomsForMidJoin(rooms) {
    const wrap  = document.getElementById('midJoinActiveList');
    const inner = document.getElementById('midJoinActiveInner');
    if (!wrap || !inner) return;

    const playable = (rooms || []).filter(r => {
        const open = r.mode === 'survival' ? r.survOpen : (r.leftOpen + r.rightOpen);
        return open > 0;
    });

    if (playable.length === 0) { wrap.style.display = 'none'; return; }
    wrap.style.display = 'block';
    inner.innerHTML = '';

    playable.forEach(r => {
        const modeLabel = {survival:'🧟 Survival','1v1':'⚔️ 1v1','2v2':'🛡️ 2v2',bot:'🤖 Bot',sandbox:'🏖️ Sand'}[r.mode]||r.mode;
        const open = r.mode === 'survival' ? r.survOpen : (r.leftOpen + r.rightOpen);
        const dots = (r.players||[]).map(p =>
            `<span style="width:7px;height:7px;border-radius:50%;background:${p.color};opacity:${p.isBot?'.3':'1'};display:inline-block"></span>`
        ).join('');

        const row = document.createElement('div');
        row.style.cssText =
            'display:flex;align-items:center;gap:6px;background:rgba(255,255,255,.06);' +
            'border:1px solid rgba(255,255,255,.12);border-radius:6px;padding:5px 8px;cursor:pointer;';
        row.onmouseenter = () => row.style.background = 'rgba(255,255,255,.10)';
        row.onmouseleave = () => row.style.background = 'rgba(255,255,255,.06)';
        row.innerHTML =
            `<span style="font-size:.7rem;font-weight:700;color:rgba(255,255,255,.8);white-space:nowrap">${modeLabel}</span>` +
            `<span style="font-size:.6rem;color:rgba(255,255,255,.35)">#${r.rid}</span>` +
            `<span style="display:flex;gap:2px;flex:1;flex-wrap:wrap">${dots}</span>` +
            `<span style="font-size:.62rem;color:#6ee7b7;white-space:nowrap">${open} ว่าง</span>`;
        row.onclick = () => {
            const inp = document.getElementById('midJoinCode');
            if (inp) inp.value = r.rid;
            getRoomPlayers(r.rid);
        };
        inner.appendChild(row);
    });
}

function _onRoomCreated(d) {
    toScreen('lobbyScreen');
    if (D.lobbyRoomCode) D.lobbyRoomCode.querySelector('span').textContent = d.roomId;
    if (D.autoTimerRow) D.autoTimerRow.style.display = 'none';
    // Host can change room code
    const btn = document.getElementById('changeCodeBtn');
    if (btn) btn.style.display = 'inline';
}

function _copyRoomCode() {
    const code = D.lobbyRoomCode?.querySelector('span')?.textContent;
    if (code && code !== '-----') {
        navigator.clipboard?.writeText(code).catch(()=>{});
        _toast('Room code copied!', 'info');
    }
}
window._copyRoomCode = _copyRoomCode;

function _changeRoomCode() {
    const newCode = prompt('Enter new room code (5 chars A-Z 0-9):');
    if (!newCode) return;
    const clean = newCode.toUpperCase().replace(/[^A-Z0-9]/g,'').slice(0,5);
    if (clean.length !== 5) { _toast('Code must be 5 characters', 'error'); return; }
    changeRoomCode(clean);
}
window._changeRoomCode = _changeRoomCode;

function _onJoinSuccess(d) {
    toScreen('lobbyScreen');
    if (D.lobbyRoomCode) D.lobbyRoomCode.querySelector('span').textContent = d.roomId;
    if (D.autoTimerRow) D.autoTimerRow.style.display = d.isAuto ? 'block' : 'none';
}

function _onAutoTimer(d) {
    let sec = d.seconds;
    const _tickEl = D.autoTimerSec;
    const _animTick = (el) => {
        if (!el) return;
        el.classList.remove('timer-tick');
        void el.offsetWidth;
        el.classList.add('timer-tick');
        setTimeout(() => el.classList.remove('timer-tick'), 200);
        el.classList.toggle('timer-urgent', sec <= 5);
    };
    if (_tickEl) { _tickEl.textContent = sec; _animTick(_tickEl); }
    if (_timerInterval) clearInterval(_timerInterval);
    _timerInterval = setInterval(() => {
        sec--;
        if (_tickEl) { _tickEl.textContent = Math.max(0, sec); _animTick(_tickEl); }
        if (sec <= 0) clearInterval(_timerInterval);
    }, 1000);
}

const COLORS = ['#ff4757','#2ed573','#1e90ff','#ffa502','#3742fa','#2f3542','#8e44ad','#e84393','#00d2d3','#fff200'];

function _onLobbyUpdate(d) {
    const isSurv = session.mode === 'survival';
    if (D.lobbyTeamR) D.lobbyTeamR.style.display = isSurv ? 'none' : '';

    // Teams
    const me = d.players.find(p => p.id === getSocketId());
    _renderTeam(D.lobbyTeamL, d.players.filter(p => p.side === 'left'),  me);
    _renderTeam(D.lobbyTeamR, d.players.filter(p => p.side === 'right'), me);

    // Colors
    if (D.lobbyColors) {
        D.lobbyColors.innerHTML = '';
        COLORS.forEach(c => {
            const dot = document.createElement('div');
            dot.className = 'color-dot';
            dot.style.background = c;
            if (me && me.color === c) dot.classList.add('selected');
            if (d.players.some(p => p.color === c && p.id !== getSocketId())) dot.classList.add('disabled');
            dot.onclick = () => selectColor(c);
            D.lobbyColors.appendChild(dot);
        });
    }

    // ── [NEW] Loadout / Deck Building Section ───────────────────────────────
    // Hide in Sandbox mode (units can be spawned freely in-game)
    if (session.mode !== 'sandbox' && D.lobbyLoadout) {
        _renderLoadout(D.lobbyLoadout, me);
    }

    // Sync auto spawn status from lobby
    // Ready button
    if (D.readyBtn && me) {
        if (isSurv) {
            const isHost = d.players[0].id === getSocketId();
            const allReady = d.players.length > 0 && d.players.every(p => p.ready);
            if (isHost) {
                if (!me.ready) {
                    D.readyBtn.textContent = _t('lobby.readyBtn');
                    D.readyBtn.className   = 'btn btn-full btn-primary';
                    D.readyBtn.onclick     = () => _trySetReady(me);
                } else if (allReady) {
                    D.readyBtn.textContent = _t('lobby.startBtn');
                    D.readyBtn.className   = 'btn btn-full btn-green';
                    D.readyBtn.onclick     = startSurvival;
                } else {
                    D.readyBtn.textContent = _t('lobby.waitOthers');
                    D.readyBtn.className   = 'btn btn-full btn-secondary';
                    D.readyBtn.onclick     = () => _trySetReady(me);
                }
            } else {
                D.readyBtn.textContent = me.ready ? _t('lobby.cancelReady') : _t('lobby.readyBtn');
            }
        } else if (session.mode === 'sandbox') {
            // Sandbox: 1 คนเริ่มได้เลย — กดพร้อมแล้วแสดงปุ่มเริ่มเกม
            if (!me.ready) {
                D.readyBtn.textContent = _t('lobby.readyBtn');
                D.readyBtn.className   = 'btn btn-full btn-primary';
                D.readyBtn.onclick     = setReady;
            } else {
                D.readyBtn.textContent = _t('lobby.startSandbox');
                D.readyBtn.className   = 'btn btn-full btn-green';
                D.readyBtn.onclick     = startGame;
            }
        } else {
            D.readyBtn.textContent = me.ready ? _t('lobby.cancelReady') : _t('lobby.readyBtn');
        }
    }
}

// ── [NEW] Validate loadout ก่อนกด "พร้อม" (เฉพาะโหมดที่ไม่ใช่ Sandbox) ──────────
function _trySetReady(me) {
    // Sandbox ไม่ต้องมี loadout เพราะสปอนได้อิสระอยู่แล้ว
    if (session.mode !== 'sandbox' && !me?.ready && (!session.loadout || session.loadout.length === 0)) {
        _toast('⚠️ Please select at least 1 character before ready', 'error');
        return;
    }
    setReady();
}

function _renderTeam(container, players, me) {
    if (!container) return;
    const side = container.id === 'lobbyTeamL' ? 'left' : 'right';
    const isSurv = session.mode === 'survival';
    const isOnThisSide = me && me.side === side;

    container.innerHTML = '';

    // Header
    const hdr = document.createElement('h4');
    hdr.textContent = side === 'left' ? _t('lobby.teaml') : _t('lobby.teamr');
    container.appendChild(hdr);

    // Join button (non-survival, non-auto-match)
    if (!isSurv) {
        if (!isOnThisSide) {
            const joinBtn = document.createElement('button');
            joinBtn.className = `btn btn-full ${side === 'left' ? 'btn-side-l' : 'btn-side-r'}`;
            joinBtn.textContent = side === 'left' ? _t('lobby.joinLeft') : _t('lobby.joinRight');
            joinBtn.style.cssText = 'font-size:.75rem;padding:6px;margin-bottom:6px';
            joinBtn.onclick = () => selectSide(side);
            container.appendChild(joinBtn);
        }
    }

    // Player chips
    players.forEach(p => {
        const chip = document.createElement('div');
        chip.className = 'player-chip';
        chip.innerHTML = `<div class="p-dot" style="background:${p.color}"></div>
                          <span class="p-name">${p.name}${p.isAuto?'🤖':''}</span>
                          <span class="p-status">${p.ready?'✅':'...'}</span>`;
        container.appendChild(chip);
    });
}

// ── [NEW] Render Loadout Selector in Lobby ──────────────────────────────────
function _renderLoadout(container, me) {
    if (!container) return;
    container.innerHTML = '';

    const hdr = document.createElement('h4');
    hdr.textContent = _t('lobby.armyTitle');
    hdr.style.cssText = 'font-size:.78rem;color:var(--text-muted);margin-bottom:8px;';
    container.appendChild(hdr);

    const grid = document.createElement('div');
    grid.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;justify-content:center;';
    
    const myLoadout = me?.loadout || [];

    SPAWNABLE_TYPES.forEach(type => {
        const btn = document.createElement('button');
        const isSelected = myLoadout.includes(type);
        btn.className = `loadout-btn ${isSelected ? 'selected' : ''}`;
        btn.style.cssText = `
            width:44px;height:44px;border-radius:8px;border:1px solid var(--border);
            background:${isSelected ? 'rgba(63,185,80,.2)' : 'rgba(255,255,255,.05)'};
            color:${isSelected ? '#fff' : 'var(--text-muted)'};
            font-size:1.2rem;cursor:pointer;display:flex;align-items:center;justify-content:center;
            transition:all .2s;
        `;
        btn.textContent = UNIT_ICONS[type] || '?';
        btn.title = UNIT_NAMES[type];
        btn.onclick = () => {
            const newLoadout = isSelected 
                ? myLoadout.filter(t => t !== type)
                : [...myLoadout, type].slice(0, 10); // Max 10
            setLoadout(newLoadout);
        };
        grid.appendChild(btn);
    });
    container.appendChild(grid);

    const info = document.createElement('div');
    info.style.cssText = 'font-size:.7rem;color:var(--text-muted);text-align:center;margin-top:6px;';
    info.textContent = `Selected ${myLoadout.length}/10 units`;
    container.appendChild(info);
}

// ─── Game Start ───────────────────────────────────────────────────────────────

// ─── Game Start ───────────────────────────────────────────────────────────────
function _onGameStart(d) {
    // Show pre-game loading overlay, then switch to game
    showGameLoading(() => {
        toScreen('gameScreen');
        _setupGameHUD(d);
        _buildDock();
    });
}

function _onRejoinSuccess(d) {
    if (d.status !== 'playing') return;
    showGameLoading(() => {
        toScreen('gameScreen');
        _setupGameHUD(d);
        _buildDock();

        // ── Restore survival state ────────────────────────────────────────────
        if (d.mode === 'survival') {
            // Populate survival state so _updateWaveTimer() works on next tick
            survival.wave            = d.wave || 0;
            survival.waveDeadlineSec = d.waveDeadlineSec || 0;
            survival.waveDeadlineMax = d.waveDeadlineMax || 60;
            survival.nextWaveSec     = d.nextWaveSec     || 0;
            survival.zombiesLeft     = 0; // will be updated on first world_update

            // Restore wave number display
            if (D.waveNo) D.waveNo.textContent = d.wave || 0;
            if (D.survHud) D.survHud.style.display = 'block';

            // Restore wave deadline timer (within-wave countdown)
            if (d.waveDeadlineSec > 0) {
                if (D.waveTimerWrap) D.waveTimerWrap.style.display = 'block';
                if (D.waveTimerLabel) D.waveTimerLabel.textContent = `⏱️ ${d.waveDeadlineSec}s`;
                if (D.waveTimerFill) {
                    const pct = Math.min(100, (d.waveDeadlineSec / (d.waveDeadlineMax || 60)) * 100);
                    D.waveTimerFill.style.width = pct + '%';
                    D.waveTimerFill.style.background = d.waveDeadlineSec <= 5 ? '#f85149' : d.waveDeadlineSec <= 15 ? '#d29922' : '#3fb950';
                }
            } else if (d.nextWaveSec > 0) {
                // Between waves — show countdown to next wave
                if (D.waveTimerWrap) D.waveTimerWrap.style.display = 'block';
                if (D.waveTimerLabel) D.waveTimerLabel.textContent = `⏳ เวฟใหม่ใน ${d.nextWaveSec}s`;
                if (D.waveTimerFill) {
                    D.waveTimerFill.style.width = '100%';
                    D.waveTimerFill.style.background = '#667eea';
                }
            }

            // Restore buff history
            if (d.buffHistory && d.buffHistory.length > 0) {
                buffState.history = d.buffHistory;
                if (D.buffLogBtn) { D.buffLogBtn.style.display = 'block'; }
                if (D.buffLogCount) D.buffLogCount.textContent = d.buffHistory.length;
            }

            // Restore active vote popup
            if (d.voting && d.voteOptions) {
                setTimeout(() => {
                    _onVoteStart({
                        options:    d.voteOptions,
                        wave:       d.wave,
                        secsLeft:   d.voteSecsLeft || 10,
                        counts:     d.voteCounts   || {},
                        picksLeft:  d.buffPickCounts || {},
                        maxPicks:   d.maxPicks       || {},
                    });
                }, 600);
            }
        }

        _toast('✅ Rejoined game!');
    });
}

function _setupGameHUD(d) {
    // Player names
    const leftNames  = d.players.filter(p=>p.side==='left' ).map(p=>p.name).join(', ');
    const rightNames = d.players.filter(p=>p.side==='right').map(p=>p.name).join(', ');
    if (D.nameL) D.nameL.textContent = leftNames;
    if (D.nameR) D.nameR.textContent = rightNames;

    // Room code display near exit button
    const rcEl = document.getElementById('ingameRoomCode');
    if (rcEl && session.rid) {
        rcEl.textContent = `🔑 ${session.rid}`;
        rcEl.style.display = 'inline';
        rcEl.onclick = () => {
            navigator.clipboard?.writeText(session.rid).catch(()=>{});
            _toast('Room code copied!', 'info');
        };
    }

    // Team panel (PvP modes only)
    _buildTeamPanel(d);

    // Survival HUD
    if (D.survHud) D.survHud.style.display = d.mode === 'survival' ? 'block' : 'none';

    // Speed panel — show for survival & bot, hide otherwise
    const speedPanel = document.getElementById('speedPanel');
    if (speedPanel) {
        const showSpeed = (d.mode === 'survival' || d.mode === 'bot');
        speedPanel.style.display = showSpeed ? 'flex' : 'none';
        if (showSpeed) _updateSpeedBtns(1); // reset to x1 on game start
    }

    // Sandbox bar — show and set initial side
    if (D.sandboxBar) {
        const isSandbox = d.mode === 'sandbox';
        D.sandboxBar.style.display = isSandbox ? 'flex' : 'none';
        if (isSandbox) {
            const badge = document.getElementById('sandboxSideBadge');
            const side  = session.sandboxSide || session.mySide || 'left';
            if (badge) { badge.textContent = `⚔️ ${side.toUpperCase()}`; badge.className = `side-badge side-${side}`; }
        }
    }
}

function _buildTeamPanel(d) {
    const existing = document.getElementById('teamPanel');
    if (existing) existing.remove();

    const isSurv = d.mode === 'survival';
    // [FIX] Exclude sandbox — side panel blocks the side-switch button in sandbox
    const isPvP  = ['1v1','2v2','bot'].includes(d.mode);
    if (!isPvP && !isSurv) return;

    const panel = document.createElement('div');
    panel.id = 'teamPanel';

    if (isSurv) {
        // Survival: 2 rows × 4 cols, positioned BELOW wave counter to avoid overlap
        panel.style.cssText =
            'position:fixed;top:96px;left:10px;' +
            'display:grid;grid-template-columns:repeat(4,32px);grid-template-rows:repeat(2,32px);gap:3px;' +
            'z-index:350;pointer-events:none;';
        for (let i = 0; i < 8; i++) {
            const p = d.players[i];
            const slot = document.createElement('div');
            slot.style.cssText =
                `width:32px;height:32px;border-radius:5px;border:2px solid ${p ? (p.color||'#667eea') : 'rgba(255,255,255,.15)'};` +
                `background:${p ? (p.color+'22') : 'rgba(0,0,0,.3)'};` +
                `display:flex;flex-direction:column;align-items:center;justify-content:center;gap:0;` +
                `box-shadow:${p ? ('0 0 5px '+(p.color||'#667eea')+'55') : 'none'};` +
                `font-size:.5rem;color:#fff;text-align:center;overflow:hidden;padding:1px;`;
            slot.innerHTML = p
                ? `<div style="font-size:.75rem">${p.isBot?'🤖':'👤'}</div><div style="font-size:.42rem;opacity:.85;max-width:28px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${p.name}</div>`
                : `<div style="opacity:.25;font-size:.65rem">+</div>`;
            panel.appendChild(slot);
        }
    } else {
        // PvP: left box + right box — centered top
        panel.style.cssText =
            'position:fixed;top:48px;left:50%;transform:translateX(-50%);' +
            'display:flex;gap:6px;z-index:350;pointer-events:none;' +
            'max-width:calc(100vw - 160px);';
        ['left','right'].forEach(side => {
            const sPlayers = d.players.filter(p => p.side === side);
            const col      = side === 'left' ? '#3b82f6' : '#ef4444';
            const box = document.createElement('div');
            box.style.cssText =
                `min-width:90px;max-width:130px;border-radius:8px;border:2px solid ${col};` +
                `background:${col}18;padding:4px 6px;` +
                `box-shadow:0 0 12px ${col}44;` +
                `font-size:.6rem;color:#fff;text-align:center;`;
            const label = document.createElement('div');
            label.style.cssText = `font-size:.55rem;font-weight:700;color:${col};letter-spacing:1px;margin-bottom:2px;`;
            label.textContent = side === 'left' ? '◀ ซ้าย' : 'ขวา ▶';
            box.appendChild(label);
            sPlayers.forEach(p => {
                const row = document.createElement('div');
                row.style.cssText =
                    `display:flex;align-items:center;gap:3px;margin:1px 0;` +
                    `background:rgba(0,0,0,.25);border-radius:4px;padding:1px 4px;`;
                row.innerHTML =
                    `<div style="width:8px;height:8px;border-radius:50%;background:${p.color||col};flex-shrink:0"></div>` +
                    `<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:80px">${p.name}${p.isBot?'🤖':''}</span>`;
                box.appendChild(row);
            });
            panel.appendChild(box);
        });
    }

    document.body.appendChild(panel);
}


// ─── Game HUD Updates ─────────────────────────────────────────────────────────
function _updateEnergyUpgradeBtn() {
 const btn = D.energyUpgBtn;
 if (!btn) return;
 const lvl = economy.level || 0;
 if (lvl >= 5) {
 btn.textContent = '⬆️ MAX';
 btn.disabled = true;
 btn.classList.remove('affordable');
 btn.style.cursor = 'not-allowed';
 btn.title = 'Energy already at max level';
 return;
 }
 const cost = UPGRADE_COSTS[lvl] ?? 0;
 const can = economy.energy >= cost;
 btn.textContent = `⬆️ Lv.${lvl}→${lvl + 1} (${cost})`;
 btn.disabled = !can;
 btn.classList.toggle('affordable', can);
 btn.style.cursor = can ? 'pointer' : 'not-allowed';
 btn.title = `Upgrade capacity + energy regen speed (need ${cost} ⚡)`;
}

function _onWorldUpdate(d) {
    // Base HP bars
    if (D.hpFillL) D.hpFillL.style.width = Math.max(0, Math.min(100, (d.b.left  / 1000) * 100)) + '%';
    if (D.hpFillR) D.hpFillR.style.width = Math.max(0, Math.min(100, (d.b.right / 1000) * 100)) + '%';

    // Unit count bar (แทนหลอดพลังงานสีฟ้า)
    const unitPct = Math.min(100, (economy.sideUnitCount / economy.maxSideUnits) * 100);
    const atCapacity = economy.sideUnitCount >= economy.maxSideUnits;
    if (D.energyFill) {
        D.energyFill.style.width = unitPct + '%';
        D.energyFill.classList.toggle('at-max', atCapacity);
    }
 if (D.energyText) D.energyText.innerHTML =
 `⚡ <strong style="display:inline-block;min-width:2.4em;text-align:right">${Math.floor(economy.energy)}</strong><span style="opacity:.6">/${economy.maxEnergy}</span>`;
 if (D.unitCountText) {
 D.unitCountText.textContent = `🪖 ${economy.sideUnitCount}/${economy.maxSideUnits}`;
 D.unitCountText.style.color = atCapacity ? 'var(--red)' : '';
 D.unitCountText.style.borderColor = atCapacity ? 'rgba(248,81,73,.5)' : '';
 D.unitCountText.style.background = atCapacity ? 'rgba(248,81,73,.12)' : '';
 }
 // Energy upgrade button (capacity + regen speed share the same level)
 _updateEnergyUpgradeBtn();

    // Cooldowns from server
    _updateCooldowns(d.myCds);

    // Card limits + energy dim
    SPAWNABLE_TYPES.forEach(t => {
        const lim    = economy.unitLimits[t] ?? UNIT_DEFAULT_LIMITS[t] ?? 3;
        const cnt    = economy.unitCounts[t] || 0;
        const cost   = economy.unitCosts[t] ?? UNIT_BASE_COSTS[t] ?? 999;
        const limEl  = document.getElementById(`lim-${t}`);
        if (limEl) limEl.textContent = `${cnt}/${lim}`;
        const costEl = document.getElementById(`cost-${t}`);
        if (costEl) costEl.textContent = cost;
        // [NEW] อัปเดตปุ่มอัปเกรดบนหัวการ์ดทุก tick เพื่อ enable/disable ตามพลังงานปัจจุบันแบบเรียลไทม์
        _updateCardUpgBtn(t);
        const card = document.getElementById(`card-${t}`);
        if (card) {
            const atMax      = cnt >= lim;
            const cantAfford = !session.isSandbox && economy.energy < cost;
            // ทหาร 150 ตัวเต็ม → ทุกการ์ดเฟดดำ กดไม่ได้
            card.classList.toggle('at-capacity', atCapacity && !atMax);
            // ครบ limit ของตัวนั้น → กรอบ + พื้นหลังแดงอ่อน
            card.classList.toggle('unit-maxed',  atMax);
            card.classList.toggle('no-energy',   !atMax && !atCapacity && cantAfford);
        }
    });

    // [FIX] ถ้า tooltip เปิดค้างอยู่ ให้คำนวณปุ่มอัปเกรดใหม่ทุกครั้งที่พลังงานเปลี่ยน
    // เพื่อให้กดอัปเกรดได้ทันทีเมื่อมีพลังงานถึงค่าอัปเกรด โดยไม่ต้องรอถึงราคาสำหรับเสกยูนิต
    if (_openCardTooltip) {
        const openCardId = _openCardTooltip.parentElement?.id || '';
        const openType = openCardId.startsWith('card-') ? openCardId.slice(5) : '';
        if (openType && SPAWNABLE_TYPES.includes(openType)) _refreshCardTooltip(openType);
    }

    // Survival HUD
    if (session.mode === 'survival') {
        const _maxWave = session.endless ? '∞' : '30';
        if (D.waveNo) D.waveNo.innerHTML = `${survival.wave}<span id="waveMax" style="font-size:.85rem;opacity:.55;font-weight:600">/${_maxWave}</span>`;
        if (D.zombieCt) D.zombieCt.textContent = `🧟 ${survival.zombiesLeft}`;
        // Wave progress bar (0→30, or 0→wave for endless)
        if (D.waveProgFill) {
            const pct = session.endless ? Math.min(100, ((survival.wave % 10) / 10) * 100) : Math.min(100, (survival.wave / 30) * 100);
            D.waveProgFill.style.width = pct + '%';
            D.waveProgFill.style.background = survival.wave >= 30 ? 'linear-gradient(90deg,#a855f7,#e879f9)' : 'linear-gradient(90deg,#3fb950,#56d364)';
        }
        _updateWaveTimer();
        _updateNextWaveCountdown();
    }
}

let _nextWaveLocalSec = 0;
let _nextWaveRafId    = null;

function _updateNextWaveCountdown() {
    // Show countdown only when: no zombies alive, not voting, not in wave deadline timer
    const show = survival.zombiesLeft === 0
              && survival.nextWaveSec > 0
              && !survival.isBossWave
              && survival.waveDeadlineSec === 0;

    if (!D.nextWaveWrap) return;
    D.nextWaveWrap.style.display = show ? 'block' : 'none';

    if (show && survival.nextWaveSec !== _nextWaveLocalSec) {
        _nextWaveLocalSec = survival.nextWaveSec;
        if (D.nextWaveSec) {
            D.nextWaveSec.textContent = _nextWaveLocalSec;
            D.nextWaveSec.classList.toggle('timer-urgent', _nextWaveLocalSec <= 3);
        }
        // local tick for smooth display between server packets
        if (_nextWaveRafId) cancelAnimationFrame(_nextWaveRafId);
        const startTime  = performance.now();
        const startSec   = _nextWaveLocalSec;
        const tickFn = (now) => {
            const elapsed = (now - startTime) / 1000;
            const rem = Math.max(0, Math.ceil(startSec - elapsed));
            if (D.nextWaveSec) {
                D.nextWaveSec.textContent = rem;
                D.nextWaveSec.classList.toggle('timer-urgent', rem <= 3);
            }
            if (rem > 0) _nextWaveRafId = requestAnimationFrame(tickFn);
        };
        _nextWaveRafId = requestAnimationFrame(tickFn);
    } else if (!show) {
        _nextWaveLocalSec = 0;
        if (_nextWaveRafId) { cancelAnimationFrame(_nextWaveRafId); _nextWaveRafId = null; }
    }
}

function _updateCooldowns(cds) {
    if (!cds) return;
    SPAWNABLE_TYPES.forEach(t => {
        const rem = cds[t] || 0;
        const cdEl = document.getElementById(`cd-${t}`);
        if (!cdEl) return;
        if (rem > 0) {
            cdEl.classList.add('active');
            cdEl.textContent = Math.ceil(rem / 1000) + 's';
        } else {
            cdEl.classList.remove('active');
            cdEl.textContent = '';
        }
    });
}

let _lastDl = -1;
function _updateWaveTimer() {
    if (!D.waveTimerWrap) return;
    const dl   = survival.waveDeadlineSec;
    const show = dl > 0 && survival.zombiesLeft > 0 && !survival.isBossWave;
    D.waveTimerWrap.style.display = show ? 'block' : 'none';
    if (show) {
        const pct = Math.min(100, (dl / survival.waveDeadlineMax) * 100);
        if (D.waveTimerFill) {
            D.waveTimerFill.style.width = pct + '%';
            D.waveTimerFill.style.background = dl <= 5 ? '#f85149' : dl <= 15 ? '#d29922' : '#3fb950';
        }
        if (D.waveTimerLabel) {
            // Tick animation when second changes
            if (dl !== _lastDl) {
                _lastDl = dl;
                D.waveTimerLabel.classList.remove('timer-tick');
                void D.waveTimerLabel.offsetWidth; // reflow
                D.waveTimerLabel.classList.add('timer-tick');
                setTimeout(() => D.waveTimerLabel.classList.remove('timer-tick'), 200);
            }
            D.waveTimerLabel.textContent = `⏱️ ${dl}s`;
            D.waveTimerLabel.classList.toggle('timer-urgent', dl <= 5);
        }
    } else { _lastDl = -1; }
}

// ─── Dock (Unit Cards) ────────────────────────────────────────────────────────
function _buildDock() {
    if (!D.dock) return;
    D.dock.innerHTML = '';

    // Auto button
    const autoCard = _makeCard('auto', '🤖', '', 'AUTO', 'auto-card');
    autoCard.onclick = toggleAutoSpawn;
    D.dock.appendChild(autoCard);

    // [FIX] เอาไอคอนอัปเกรดพลังงาน (🔋) ออกจากแถบล่างตามคำขอ ไม่ต้องมีปุ่มลัดนี้แสดงตลอดเวลาแล้ว

    // Unit cards — เฉพาะการ์ดที่อยู่ใน loadout ที่เลือกไว้ (สูงสุด 10 ตัว)
    // Fallback เป็นทุกตัวถ้ายังไม่มี loadout ถูกตั้งไว้ (เช่น sandbox mode)
    const dockTypes = (session.loadout && session.loadout.length > 0)
        ? SPAWNABLE_TYPES.filter(t => session.loadout.includes(t))
        : SPAWNABLE_TYPES;
    dockTypes.forEach(t => {
        const cost = economy.unitCosts[t] ?? UNIT_BASE_COSTS[t] ?? '?';
        const lim  = UNIT_DEFAULT_LIMITS[t] ?? 3;
        const card = _makeCard(t, UNIT_ICONS[t] || '?', cost, `0/${lim}`);
        
        // [NEW] ปุ่มอัปเกรดบนหัวการ์ด (เหมือนปุ่ม energyUpgBtn) ─ กดอัปเกรดได้ทันที ไม่ต้องเปิด tooltip ก่อน
        const upgBtn = card.querySelector('.c-upg-btn');
        if (upgBtn) {
            upgBtn.onclick = (e) => {
                e.preventDefault();
                e.stopPropagation(); // กันไม่ให้ card.onclick (spawn) ทำงาน
                if (upgBtn.disabled) return;
                const lv = economy.cardLevels[t] || 0;
                if (lv >= 5) return;
                upgradeUnitCard(t);
                upgBtn.disabled = true; // กันกดซ้ำระหว่างรอ server ตอบกลับ
                _toast('⏳ Upgrading card...', 'info');
            };
        }

        // [NEW] Tooltip ─ เปิด/ปิดด้วยการคลิกปุ่ม info เล็กๆ บนการ์ด (ไม่ใช้ hover/long-press อีกต่อไป)
        _attachCardTooltip(card, t);

        card.onclick = () => _onSpawn(t);
        D.dock.appendChild(card);
    });
}

function _makeCard(id, icon, cost, limit, extraClass = '') {
    const card = document.createElement('div');
    card.id        = `card-${id}`;
    card.className = `card ${extraClass}`;
    const imgUrl   = UNIT_ICON_URLS[id] || '';
    const name     = UNIT_NAMES[id]     || '';
    const color    = UNIT_COLORS[id]    || null;

    const iconHtml = imgUrl
        ? `<img class="c-icon" src="${imgUrl}" alt="${name}" loading="lazy">`
        : `<span class="c-icon" style="font-size:1.1rem;line-height:30px">${icon}</span>`;
    const cardLv = economy.cardLevels[id] || 0;
    const isUpgradable = !extraClass; // การ์ด auto/ระบบอื่นไม่มีปุ่มอัปเกรด
    // [UPDATE] ปุ่มโชว์แค่ไอคอนลูกศร ราคา/Lv ไปอยู่ใน title tooltip + ป้ายราคาตัวเลขซ้อนด้านบนสุด (เอาสีเหลืองออกแล้ว กันเบียดกับปุ่ม info)
    const upgBtnHtml = isUpgradable
        ? `<button id="upg-${id}" type="button" class="c-upg-btn">อัปเกรด</button><span id="upg-alert-${id}" class="c-upg-alert"></span>`
        : '';
    card.innerHTML = `
        ${iconHtml}
        ${upgBtnHtml}
        <span class="c-name" style="${color ? `color:${color};` : ''}">${name}</span>
        <span id="cost-${id}" class="c-cost">${cost}</span>
        <span id="lim-${id}"  class="c-limit">${limit}</span>
        <span id="cardlv-${id}" class="c-cardlv${cardLv > 0 ? ' show' : ''}">Lv.${cardLv}</span>
        <div  id="cd-${id}"   class="card-cd"></div>
        <div  id="tt-${id}"   class="card-tooltip"></div>`;
    // [NEW] กรอบการ์ดเปลี่ยนสีตามระดับการ์ด (เฉพาะการ์ดหน่วย ไม่ใช่ auto/เดิม upgrade card)
    if (isUpgradable) {
        _applyCardLevelBorder(card, cardLv);
        _updateCardUpgBtn(id);
    }
    return card;
}

// [NEW] ตั้งสีกรอบการ์ดตามระดับ (Lv.0=เทา, Lv.1=เขียว, Lv.2=น้ำเงิน, Lv.3=ม่วง, Lv.4=ส้ม, Lv.5=ทอง)
function _applyCardLevelBorder(card, level) {
    const color = CARD_LEVEL_COLORS[level] ?? CARD_LEVEL_COLORS[0];
    card.style.borderColor = color;
}

function _spawnFloatEmoji(type, cardEl) {
    if (!cardEl) return;
    const imgUrl = UNIT_ICON_URLS[type];
    const rect   = cardEl.getBoundingClientRect();
    const el     = document.createElement('div');
    el.className = 'spawn-float';
    if (imgUrl) {
        const img = document.createElement('img');
        img.src = imgUrl;
        img.style.cssText = 'width:34px;height:34px;object-fit:contain;display:block;filter:drop-shadow(0 2px 8px rgba(0,0,0,.9))';
        el.appendChild(img);
        el.style.left = (rect.left + rect.width / 2 - 17) + 'px';
    } else {
        el.textContent  = UNIT_ICONS[type] || '⚔️';
        el.style.fontSize = '1.6rem';
        el.style.filter   = 'drop-shadow(0 2px 6px rgba(0,0,0,.8))';
        el.style.left = (rect.left + rect.width / 2 - 14) + 'px';
    }
    el.style.top = (rect.top - 8) + 'px';
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 900);
}

function _onSpawn(type) {
    const result = spawnUnit(type);
    if (result === 'ok') {
        // Floating emoji effect
        const card = document.getElementById(`card-${type}`);
        _spawnFloatEmoji(type, card);

        const cdMs = UNIT_SPAWN_CDS[type] || 2000;
        const cdEl = document.getElementById(`cd-${type}`);
        if (cdEl) {
            cdEl.classList.add('active');
            const start = Date.now();
            const tick = () => {
                const rem = Math.ceil((start + cdMs - Date.now()) / 1000);
                if (rem > 0) { cdEl.textContent = rem + 's'; requestAnimationFrame(tick); }
                else { cdEl.classList.remove('active'); cdEl.textContent = ''; }
            };
            requestAnimationFrame(tick);
        }
    } else {
        // Shake card on any failure (energy, limit, cooldown)
        const card = document.getElementById(`card-${type}`);
        if (card) {
            card.classList.remove('spawn-fail');
            void card.offsetWidth; // force reflow to re-trigger animation
            card.classList.add('spawn-fail');
            setTimeout(() => card.classList.remove('spawn-fail'), 380);
        }
        if (result === 'energy' && D.energyText) {
            D.energyText.style.color = 'var(--red)';
            setTimeout(() => { if (D.energyText) D.energyText.style.color = ''; }, 500);
        }
    }
}

function _updateAutoBtn(isAuto) {
    const card = document.getElementById('card-auto');
    if (!card) return;
    card.classList.toggle('on', isAuto);
    const lbl = card.querySelector('.c-limit');
    if (lbl) lbl.textContent = isAuto ? '🟢 ON' : 'AUTO';
}

// [NEW] รีเฟรช badge ระดับการ์ด + กรอบสีหลังอัปเกรดสำเร็จ (จาก server ส่ง card_upgraded)
function _updateCardLevelBadge(type, level) {
    const lvEl = document.getElementById(`cardlv-${type}`);
    if (lvEl) {
        lvEl.textContent = `Lv.${level}`;
        lvEl.classList.toggle('show', level > 0);
    }
    // [NEW] อัปเดตกรอบสีการ์ดตามระดับใหม่ทันทีที่อัปเกรดสำเร็จ
    const cardEl = document.getElementById(`card-${type}`);
    if (cardEl) _applyCardLevelBorder(cardEl, level);
    // [NEW] อัปเดตปุ่มอัปเกรดบนหัวการ์ดให้เห็น Lv ถัดไปล่าสุด
    _updateCardUpgBtn(type);
}

// [NEW] อัปเดตปุ่มอัปเกรดบนหัวการ์ด ─ ปุ่มโชว์แค่ไอคอนลูกศร ราคาโชว์เป็นป้ายตัวเลขด้านบน สีเขียวเมื่อพลังงานพอ
function _updateCardUpgBtn(type) {
    const btn = document.getElementById(`upg-${type}`);
    const alertEl = document.getElementById(`upg-alert-${type}`);
    if (!btn) return;
    const lv = economy.cardLevels[type] || 0;
    if (lv >= 5) {
        btn.textContent = '✔';
        btn.title = `${UNIT_NAMES[type] || type}: Already at max level (Max Lv.5)`;
        btn.classList.add('show', 'maxed');
        btn.disabled = true;
        if (alertEl) alertEl.classList.remove('show');
        return;
    }
    const nextLv = lv + 1;
    const cost = UNIT_UPGRADE_COSTS[lv] ?? 0;
    const canAfford = economy.energy >= cost;
    btn.textContent = 'Upgrade';
    btn.title = canAfford
        ? `Upgrade ${UNIT_NAMES[type] || type} → Lv.${nextLv} (uses ${cost} ⚡)`
        : `Need ${cost} ⚡ to upgrade to Lv.${nextLv} (not enough energy)`;
    btn.classList.remove('maxed');
    btn.classList.add('show');
    btn.classList.toggle('affordable', canAfford); // [NEW] เขียวเมื่อเงินพอกดอัปเกรดได้
    btn.disabled = !canAfford;
    // [UPDATE] ป้ายราคาด้านบนโชว์ตลอดเวลา (ไม่ใช่แค่ตอนพลังงานพอ) เขียวเมื่อกดได้
    if (alertEl) {
        alertEl.textContent = `${cost}`;
        alertEl.classList.add('show');
        alertEl.classList.toggle('affordable', canAfford);
    }
}

let _openCardTooltip = null; // element ของ tooltip ที่เปิดค้างอยู่ (มีได้แค่อันเดียว เปิดใหม่ต้องปิดอันเก่าก่อน)

// [NEW] ผูกปุ่ม info เล็กๆ (.card-info-btn) เพื่อเปิด/ปิด tooltip สถานะของการ์ดด้วยการคลิก
// (เปลี่ยนจากเดิมที่ใช้ hover/long-press เพราะ tooltip ค้างเปิดเมื่อ mouseleave ไม่ถูกยิง)
function _attachCardTooltip(card, type) {
    const tt = card.querySelector('.card-tooltip');
    if (!tt) return;

    const infoBtn = document.createElement('div');
    infoBtn.className = 'card-info-btn';
    infoBtn.textContent = 'i';
    infoBtn.title = 'View card status';
    card.appendChild(infoBtn);

    const hide = () => { tt.classList.remove('show'); infoBtn.classList.remove('active'); if (_openCardTooltip === tt) _openCardTooltip = null; };
    const show = () => {
        if (_openCardTooltip && _openCardTooltip !== tt) {
            _openCardTooltip.classList.remove('show');
            const prevBtn = _openCardTooltip.parentElement?.querySelector('.card-info-btn');
            if (prevBtn) prevBtn.classList.remove('active');
        }
        _refreshCardTooltip(type);
        tt.classList.add('show');
        infoBtn.classList.add('active');
        _openCardTooltip = tt;
    };

    infoBtn.onclick = (e) => {
        e.stopPropagation(); // กันไม่ให้ card.onclick (spawn) ทำงาน
        if (tt.classList.contains('show')) hide(); else show();
    };
}

// [NEW] ปิด tooltip ที่เปิดค้างเมื่อคลิกที่อื่นใดๆ นอกการ์ด/ปุ่ม info/ปุ่มอัปเกรดใน tooltip
document.addEventListener('click', (e) => {
 if (!_openCardTooltip) return;
 if (e.target.closest('.card-info-btn')) return; // ปุ่ม info จัดการเอง
 if (e.target.closest('.card-tooltip')) return; // คลิกใน tooltip (รวมปุ่มอัปเกรด) ไม่ปิด
 _openCardTooltip.classList.remove('show');
 const btn = _openCardTooltip.parentElement?.querySelector('.card-info-btn');
 if (btn) btn.classList.remove('active');
 _openCardTooltip = null;
});

// [NEW] อัปเดตเนื้อหา tooltip ของการ์ดตาม type จากสถานะปัจจุบันใน economy
function _refreshCardTooltip(type) {
    const tt = document.getElementById(`tt-${type}`);
    if (!tt) return;
    const name = UNIT_NAMES[type] || type;
    const buyCost = economy.unitCosts[type] ?? UNIT_BASE_COSTS[type] ?? '?';
    const lim  = economy.unitLimits[type] ?? UNIT_DEFAULT_LIMITS[type] ?? 3;
    const cnt  = economy.unitCounts[type] || 0;
    const cd   = economy.cooldowns[type] || 0;
    const lv   = economy.cardLevels[type] || 0;
    const nextLv   = lv < 5 ? lv + 1 : null;
    const upgCost  = nextLv !== null ? (UNIT_UPGRADE_COSTS[lv] ?? 0) : null;
    const canAfford = upgCost !== null && economy.energy >= upgCost;
    // [FIX] tooltip โชว์เฉพาะ state ของการอัปเกรด ไม่มีปุ่มกดใน tooltip อีกต่อไป (กดผ่านปุ่มบนหัวการ์ดแทน)
    const upgHtml = nextLv !== null
        ? `<div class="tt-upgrade-hint${canAfford ? ' ready' : ''}">⬆️ Upgrade to Lv.${nextLv} uses ${upgCost} ⚡${canAfford ? '' : ' (not enough energy)'}</div>`
        : `<div class="tt-row"><span>Status</span><span style="color:var(--yellow)">Max level</span></div>`;
    tt.innerHTML =
        `<div class="tt-title">${name}</div>` +
        `<div class="tt-row"><span>Buy cost</span><span>${buyCost} ⚡</span></div>` +
        `<div class="tt-row"><span>Card count</span><span>${cnt}/${lim}</span></div>` +
        (cd > 0 ? `<div class="tt-row"><span>Cooldown</span><span>${Math.ceil(cd/1000)}s</span></div>` : '') +
        `<div class="tt-row tt-lv"><span>Card level</span><span>Lv.${lv}/5${nextLv !== null ? ` → ${nextLv}` : ''}</span></div>` +
        (lv > 0 ? `<div class="tt-row"><span>DMG/Speed bonus</span><span>+${lv*10}%</span></div>` : '') +
        upgHtml;
}

// ─── Survival Events ──────────────────────────────────────────────────────────
function _onSurvivalWave(d) {
    if (D.waveNo)   D.waveNo.textContent   = d.wave;
    if (D.zombieCt) D.zombieCt.textContent = `🧟 ${d.count}`;
    if (D.waveTimerWrap) D.waveTimerWrap.style.display = 'none';

    // ── Wave announcement banner ──────────────────────────────────────────────
    const isBoss   = d.isBoss || d.isJester;
    const bannerColor = d.isJester ? '#8b5cf6' : isBoss ? '#ef4444' : '#3fb950';
    const bannerText  = d.isJester ? `🎭 JESTER BOSS!` : isBoss ? `💀 BOSS WAVE ${d.wave}!` : `🌊 WAVE ${d.wave}`;

    // Remove existing
    const old = document.getElementById('waveBanner');
    if (old) old.remove();

    const banner = document.createElement('div');
    banner.id = 'waveBanner';
    banner.style.cssText =
        `position:fixed;top:50%;left:50%;transform:translate(-50%,-50%) scale(1.4);` +
        `background:rgba(13,17,23,.92);border:2px solid ${bannerColor};border-radius:12px;` +
        `padding:12px 32px;font-size:1.6rem;font-weight:900;color:${bannerColor};` +
        `letter-spacing:3px;text-align:center;z-index:9999;pointer-events:none;` +
        `box-shadow:0 0 40px ${bannerColor}66;` +
        `transition:transform .3s cubic-bezier(.34,1.56,.64,1), opacity .3s ease;opacity:0;`;
    banner.textContent = bannerText;
    document.body.appendChild(banner);

    // Animate in
    requestAnimationFrame(() => {
        requestAnimationFrame(() => {
            banner.style.transform = 'translate(-50%,-50%) scale(1)';
            banner.style.opacity   = '1';
        });
    });
    // Animate out
    setTimeout(() => {
        banner.style.transform = 'translate(-50%,-50%) scale(.85)';
        banner.style.opacity   = '0';
        setTimeout(() => banner.remove(), 350);
    }, 1800);

    if (d.isJester) {
        _toast('🎭 JESTER BOSS! Take it down first!', 'purple');
    } else if (d.isBoss) {
        _toast('💀 BOSS WAVE!', 'error');
    }
}

function _onJesterBuff(d) {
    const labels = { armor:'🛡️ Zombie Armor+50%', damage:'⚔️ Zombie Damage+50%', speed:'💨 Zombie Speed+50%' };
    _toast(`🎭 Jester: ${labels[d.buffType] || d.buffType}`, 'purple');
}

// ─── Vote System ──────────────────────────────────────────────────────────────
// ─── Endless Vote ─────────────────────────────────────────────────────────────
let _endlessVoteInterval = null;

function _onEndlessVoteStart(d) {
    const modal = document.getElementById('endlessVoteModal');
    if (!modal) return;
    // Reset
    const yesBtn = document.getElementById('endlessYesBtn');
    const noBtn  = document.getElementById('endlessNoBtn');
    const waveEl = document.getElementById('endlessWaveLabel');
    const votesEl= document.getElementById('endlessVotesEl');
    if (waveEl) waveEl.textContent = `🌊 Wave ${d.wave} cleared!`;
    if (votesEl) votesEl.innerHTML = '<span>✅ 0</span><span>❌ 0</span>';
    if (yesBtn) yesBtn.onclick = () => { castEndlessVote(session.rid, 'yes'); yesBtn.style.outline='3px solid #fff'; noBtn.style.outline=''; };
    if (noBtn)  noBtn.onclick  = () => { castEndlessVote(session.rid, 'no');  noBtn.style.outline ='3px solid #fff'; yesBtn.style.outline=''; };
    modal.classList.add('active');
    if (D.nextWaveWrap) D.nextWaveWrap.style.display = 'none';
    let secs = Math.max(1, Math.round((d.endTime - Date.now()) / 1000));
    const timerEl = document.getElementById('endlessTimerEl');
    const _tick = () => {
        if (timerEl) { timerEl.textContent = secs; timerEl.classList.toggle('timer-urgent', secs <= 5); }
    };
    _tick();
    if (_endlessVoteInterval) clearInterval(_endlessVoteInterval);
    _endlessVoteInterval = setInterval(() => { secs--; _tick(); if (secs <= 0) clearInterval(_endlessVoteInterval); }, 1000);
}

function _onEndlessVoteUpdate(d) {
    const el = document.getElementById('endlessVotesEl');
    if (el) el.innerHTML = `<span>✅ ${d.yes}</span><span>❌ ${d.no}</span><span style="opacity:.5">/${d.total}</span>`;
}

function _onEndlessVoteEnd(d) {
    if (_endlessVoteInterval) { clearInterval(_endlessVoteInterval); _endlessVoteInterval = null; }
    if (_nextWaveRafId) { cancelAnimationFrame(_nextWaveRafId); _nextWaveRafId = null; }
    session.endless = false;
    const modal = document.getElementById('endlessVoteModal');
    if (modal) modal.classList.remove('active');
    if (d.continueEndless) {
        _toast('🔥 Entering Endless Mode!', 'purple');
    } else {
        _toast('🏁 Game over — well played!', 'success');
    }
}

function _onEndlessStart(d) {
    // Mark session as endless so HUD shows ∞
    session.endless = true;
    if (D.waveMax) D.waveMax.textContent = '/∞';
    // Show endless banner
    const old = document.getElementById('waveBanner'); if (old) old.remove();
    const banner = document.createElement('div');
    banner.id = 'waveBanner';
    banner.style.cssText = `position:fixed;top:50%;left:50%;transform:translate(-50%,-50%) scale(1.4);` +
        `background:rgba(13,17,23,.92);border:2px solid #a855f7;border-radius:12px;` +
        `padding:14px 36px;font-size:1.8rem;font-weight:900;color:#e879f9;` +
        `letter-spacing:3px;text-align:center;z-index:9999;pointer-events:none;` +
        `box-shadow:0 0 50px #a855f766;transition:transform .3s cubic-bezier(.34,1.56,.64,1),opacity .3s ease;opacity:0;`;
    banner.textContent = '♾️ ENDLESS MODE!';
    document.body.appendChild(banner);
    requestAnimationFrame(() => requestAnimationFrame(() => { banner.style.transform='translate(-50%,-50%) scale(1)'; banner.style.opacity='1'; }));
    setTimeout(() => { banner.style.opacity='0'; setTimeout(() => banner.remove(), 350); }, 2500);
}

function _onVoteStart(d) {
    const modal = document.getElementById('voteModal');
    if (!modal) return;

    // Timer with tick animation — use secsLeft from rejoin if provided
    let secs = d.secsLeft ?? 20;
    const _setVoteSecs = (s) => {
        if (D.voteTimer) {
            D.voteTimer.textContent = Math.max(0, s);
            D.voteTimer.classList.toggle('timer-urgent', s <= 5);
            D.voteTimer.classList.remove('timer-tick');
            void D.voteTimer.offsetWidth;
            D.voteTimer.classList.add('timer-tick');
            setTimeout(() => D.voteTimer?.classList.remove('timer-tick'), 200);
        }
    };
    _setVoteSecs(secs);
    if (_voteInterval) clearInterval(_voteInterval);
    _voteInterval = setInterval(() => {
        secs--;
        _setVoteSecs(secs);
        if (secs <= 0) clearInterval(_voteInterval);
    }, 1000);

    // Cards
    if (D.voteCards) {
        D.voteCards.innerHTML = '';
        d.options.forEach(opt => {
            // picksLeft can be: already-computed remaining (from normal vote_start)
            // OR we need to compute from maxPicks - used (from rejoin)
            let left;
            if (d.picksLeft && opt.id in d.picksLeft) {
                left = d.picksLeft[opt.id]; // normal path: server already computed remaining
            } else {
                const maxP = d.maxPicks?.[opt.id] ?? 3;
                const used = d.buffPickCounts?.[opt.id] ?? 0;
                left = Math.max(1, maxP - used);
            }
            const card = document.createElement('div');
            card.className = 'vote-card';
            card.id = `vc-${opt.id}`;
            card.innerHTML = `
                <div class="v-picks ${left <= 1 ? 'last' : ''}">${left <= 1 ? '🔴 Last time' : `${left} left`}</div>
                <div class="v-icon">${opt.icon}</div>
                <div class="v-name">${opt.name}</div>
                <div class="v-desc">${opt.desc}</div>
                <div class="v-count" id="vc-cnt-${opt.id}">0</div>`;
            card.onclick = () => {
                document.querySelectorAll('.vote-card').forEach(c => c.classList.remove('voted'));
                card.classList.add('voted');
                castVote(opt.id);
            };
            D.voteCards.appendChild(card);
        });
    }

    if (D.voteResult) D.voteResult.classList.remove('active');
    if (D.nextWaveWrap) D.nextWaveWrap.style.display = 'none'; // hide countdown during vote
    modal.classList.add('active');

    // Pre-fill existing vote counts (for rejoin while vote is active)
    if (d.counts) {
        for (const [id, cnt] of Object.entries(d.counts)) {
            const el = document.getElementById(`vc-cnt-${id}`);
            if (el) el.textContent = cnt;
        }
    }
}

function _onVoteUpdate(d) {
    if (!d.counts) return;
    for (const [id, cnt] of Object.entries(d.counts)) {
        const el = document.getElementById(`vc-cnt-${id}`);
        if (el) el.textContent = cnt;
    }
}

function _onVoteEnd(d) {
    if (_voteInterval) { clearInterval(_voteInterval); _voteInterval = null; }
    document.querySelectorAll('.vote-card').forEach(c => {
        c.classList.remove('voted');
        if (c.id === `vc-${d.winnerId}`) c.classList.add('winner');
        else c.classList.add('loser');
    });
    if (D.voteResult) {
        D.voteResult.classList.add('active');
        D.voteResult.textContent = `✅ ${d.buffIcon} ${d.buffName} — ${d.buffDesc}`;
    }

    // Update buff log button
    if (D.buffLogBtn) { D.buffLogBtn.style.display = 'block'; }
    if (D.buffLogCount) { D.buffLogCount.textContent = buffState.history.length; }

    setTimeout(() => {
        const modal = document.getElementById('voteModal');
        if (modal) modal.classList.remove('active');
        votePopupClosed();
    }, 5000);
}

// ─── Game Over ────────────────────────────────────────────────────────────────
function _onGameOver(d) {
    _showGameOver(
        d.won ? '🏆' : '💀',
        d.won ? 'Victory!' : 'Defeat!',
        d.won ? 'Well played! You destroyed the enemy castle' : 'Your castle was destroyed. Try again'
    );
}

function _onGameOverSurvival(d) {
    const mins = Math.floor(d.seconds / 60);
    const secs = d.seconds % 60;
    _showGameOver('🧟', 'Survival Over!',
        `🌊 Reached Wave: <strong>${d.wave}</strong><br>⏱️ Survived: <strong>${mins}:${String(secs).padStart(2,'0')}</strong>`
    );
}

function _showGameOver(icon, title, desc) {
    if (D.goIcon)  D.goIcon.textContent  = icon;
    if (D.goTitle) D.goTitle.textContent = title;
    if (D.goDesc)  D.goDesc.innerHTML    = desc;
    const modal = document.getElementById('gameOverModal');
    if (modal) modal.classList.add('active');
}

export function returnToMenu() {
    exitGame();
    // Close modals
    document.querySelectorAll('.modal-overlay').forEach(m => m.classList.remove('active'));
    if (_endlessVoteInterval) { clearInterval(_endlessVoteInterval); _endlessVoteInterval = null; }
    // Hide game HUDs
    if (D.survHud)      D.survHud.style.display      = 'none';
    if (D.waveTimerWrap) D.waveTimerWrap.style.display = 'none';
    if (D.sandboxBar)   D.sandboxBar.style.display    = 'none';
    if (D.buffLogBtn)   D.buffLogBtn.style.display    = 'none';
    if (D.freezeOverlay) D.freezeOverlay.classList.remove('active');
    // Clean up team panel + ingame room code
    const tp = document.getElementById('teamPanel'); if (tp) tp.remove();
    const rc = document.getElementById('ingameRoomCode'); if (rc) rc.style.display = 'none';
    // Clear CDs
    SPAWNABLE_TYPES.forEach(t => {
        const cdEl = document.getElementById(`cd-${t}`);
        if (cdEl) { cdEl.classList.remove('active'); cdEl.textContent = ''; }
    });
    toScreen('menuScreen');
}

// ─── Game Screen Event Bindings ───────────────────────────────────────────────
function _bindGameEvents() {
 // Exit button
 _on('exitBtn', () => { if (confirm('Exit game?')) returnToMenu(); });

 // Guide button (in bottom dock)
 _on('btn-guide', () => { if (D.guideModal) D.guideModal.classList.add('active'); });

 // Energy upgrade (capacity + regen)
 _on('energyUpgBtn', () => {
 const ok = upgradeEnergy();
 if (ok) {
 _updateEnergyUpgradeBtn();
 if (D.energyText) D.energyText.innerHTML =
 `⚡ <strong style="display:inline-block;min-width:2.4em;text-align:right">${Math.floor(economy.energy)}</strong><span style="opacity:.6">/${economy.maxEnergy}</span>`;
 _toast(`⬆️ Energy upgraded → Lv.${economy.level} (capacity+regen)`, 'success');
 } else if (economy.level >= 5) {
 _toast('Energy fully upgraded', 'info');
 } else {
 const cost = UPGRADE_COSTS[economy.level] ?? 0;
 _toast(`Not enough energy (need ${cost} ⚡)`, 'error');
 }
 });

 // In-game quality/settings button
 _on('btn-quality-ingame', () => { if (D.qualityModal) D.qualityModal.classList.add('active'); });

    // Sandbox side toggle (both badge click and button click)
    const _doSandboxToggle = () => {
        const side = toggleSandboxSide();
        const badge = document.getElementById('sandboxSideBadge');
        const btn   = document.getElementById('sandboxToggleBtn');
        if (badge) { badge.textContent = `⚔️ ${side.toUpperCase()}`; badge.className = `side-badge side-${side}`; }
        if (btn)   { btn.style.borderColor = side==='left' ? 'rgba(59,130,246,.5)' : 'rgba(248,81,73,.5)'; }
    };
    _on('sandboxSideBadge',  _doSandboxToggle);
    _on('sandboxToggleBtn',  _doSandboxToggle);

    // Chat
    _on('chatSend', () => {
        const msg = D.chatInp?.value.trim();
        if (msg) { sendChat(msg); if (D.chatInp) D.chatInp.value = ''; }
    });
    if (D.chatInp) {
        D.chatInp.addEventListener('keydown', e => {
            if (e.key === 'Enter') {
                const msg = D.chatInp.value.trim();
                if (msg) { sendChat(msg); D.chatInp.value = ''; }
            }
        });
    }

    // Return to menu from game over
    _on('goReturnBtn', returnToMenu);

    // Buff log
    _on('buffLogBtn', _openBuffLog);
    _on('buffLogClose', () => { const m = document.getElementById('buffLogModal'); if(m) m.classList.remove('active'); });

    // Speed vote events (survival + bot)
    on('surv_speed_vote_update', (d) => {
        const info = document.getElementById('spdVoteInfo');
        if (info) {
            if (d.total <= 1) {
                info.textContent = '';
            } else {
                const needed = d.needed;
                const counts = d.counts || {};
                info.textContent = `x2: ${counts[2]||0}/${needed}  x3: ${counts[3]||0}/${needed}`;
            }
        }
        _updateSpeedBtns(d.current || 1);
        _updateSpeedVotePopup(d);
    });
    on('surv_speed_applied', (d) => {
        _updateSpeedBtns(d.speed || 1);
        const labels = { 1: _t('t.speedNormal'), 2: _t('t.speedFast'), 3: _t('t.speedFaster') };
        _toast(`${_t('t.speedLabel')}: ${labels[d.speed] || d.speed}`, 'info');
        _hideSpeedVotePopup();
    });
}

// [NEW] แสดง popup ชี้ที่ปุ่มเร่งความเร็ว พร้อมสถานะจำนวนคนกด
// d: { counts:{2,3}, total, needed, current }
let _svpHideTimer = null;
function _updateSpeedVotePopup(d) {
    if (!D.speedVotePopup) return;
    const counts = d.counts || {};
    const votedCount = (counts[2]||0) + (counts[3]||0);
    // ไม่มีใครกดเร่ง/มีคนเดียวในห้อง → ซ่อน popup
    if (votedCount <= 0 || d.total <= 1) { _hideSpeedVotePopup(); return; }
    const needed = d.needed || 1;
    if (D.svpText) D.svpText.textContent = 'Someone voted to speed up!';
    if (D.svpCount) D.svpCount.textContent = `${votedCount}/${needed}`;
    D.speedVotePopup.classList.add('show');
    if (_svpHideTimer) { clearTimeout(_svpHideTimer); _svpHideTimer = null; }
}
function _hideSpeedVotePopup() {
    if (!D.speedVotePopup) return;
    if (_svpHideTimer) clearTimeout(_svpHideTimer);
    // หน่วงเวลาเล็กน้อยก่อนซ่อน เพื่อให้ทันเห็นข้อความสุดท้ายก่อน apply
    _svpHideTimer = setTimeout(() => {
        D.speedVotePopup.classList.remove('show');
    }, 400);
}

function _updateSpeedBtns(current) {
    [1,2,3].forEach(s => {
        const btn = document.getElementById('spd'+s);
        if (btn) btn.classList.toggle('active', s === current);
    });
}

window._onSpeedVote = function(speed) {
    castSurvSpeedVote(speed);
};

// ─── Chat ─────────────────────────────────────────────────────────────────────
function _onChatMsg(d) {
    if (!D.chatMsgs) return;
    const el = document.createElement('div');
    el.className = 'chat-msg';
    el.innerHTML = `<span style="color:${d.color||'#aaa'}">${d.name}:</span> ${d.msg}`;
    D.chatMsgs.appendChild(el);
    // Keep only last 5
    while (D.chatMsgs.children.length > 5) D.chatMsgs.removeChild(D.chatMsgs.firstChild);
    // Auto remove after 6s
    setTimeout(() => { if (el.parentNode) el.parentNode.removeChild(el); }, 6500);
}

// ─── Buff Log ─────────────────────────────────────────────────────────────────
function _openBuffLog() {
    const modal = document.getElementById('buffLogModal');
    const list  = document.getElementById('buffLogList');
    if (!modal || !list) return;
    if (buffState.history.length === 0) {
        list.innerHTML = `<p style="color:var(--text-muted);text-align:center;padding:12px">${_t('bl.empty')}</p>`;
    } else {
        list.innerHTML = [...buffState.history].reverse().map(b =>
            `<div style="display:flex;gap:10px;padding:8px;border-bottom:1px solid var(--border)">
               <span style="font-size:1.2rem">${b.icon}</span>
               <div>
                 <div style="font-size:.85rem;font-weight:700">${b.name}</div>
                 <div style="font-size:.75rem;color:var(--text-muted)">${b.desc}</div>
                 <div style="font-size:.68rem;color:var(--accent)">🌊 Wave ${b.wave}</div>
               </div>
             </div>`
        ).join('');
    }
    modal.classList.add('active');
}

// ─── Toast ────────────────────────────────────────────────────────────────────
export function _toast(msg, type = 'success') {
    const colors = { success:'var(--green)', error:'var(--red)', purple:'#bc8cff', info:'var(--accent)' };
    const t = document.createElement('div');
    t.className = 'toast';
    t.style.background = colors[type] || colors.success;
    t.style.color      = (type === 'error' || type === 'success') ? '#000' : '#000';
    t.textContent      = msg;
    document.body.appendChild(t);
    setTimeout(() => { t.style.transition = 'opacity .3s'; t.style.opacity = '0'; setTimeout(() => t.remove(), 350); }, 2200);
}

// ─── Helper ───────────────────────────────────────────────────────────────────
function _on(id, fn) {
    const el = document.getElementById(id);
    if (el) el.addEventListener('click', fn);
}

// ─── HTML Template ────────────────────────────────────────────────────────────
function _buildHTML() {
    return `
<!-- Loading -->
<div id="loadScreen" class="screen active">
  <div class="load-title">⚔️ BATTLE WAR</div>
  <div class="load-sub">REMASTER</div>
  <div class="load-bar-wrap"><div id="loadBar" class="load-bar"></div></div>
  <div id="loadPct" style="font-size:.75rem;color:rgba(255,255,255,.4)">0%</div>
  <div id="loadAsset" style="font-size:.7rem;color:rgba(255,255,255,.3);min-height:1em"></div>
</div>

<!-- Menu -->
<div id="menuScreen" class="screen">
  <!-- Animated glow orbs -->
  <div class="menu-glow-orb" style="width:500px;height:500px;background:radial-gradient(circle,#667eea,transparent);top:-120px;left:-120px;animation-delay:0s"></div>
  <div class="menu-glow-orb" style="width:400px;height:400px;background:radial-gradient(circle,#eb459e,transparent);bottom:-80px;right:-80px;animation-delay:-7s"></div>
  <div class="menu-glow-orb" style="width:350px;height:350px;background:radial-gradient(circle,#4facfe,transparent);top:40%;left:60%;animation-delay:-14s"></div>

  <!-- Floating particles -->
  <div class="menu-particle" style="top:18%;left:12%;animation-delay:0s;animation-duration:11s"></div>
  <div class="menu-particle" style="top:55%;left:8%;animation-delay:-2s;animation-duration:14s"></div>
  <div class="menu-particle" style="top:25%;left:88%;animation-delay:-4s;animation-duration:9s"></div>
  <div class="menu-particle" style="top:72%;left:80%;animation-delay:-6s;animation-duration:12s"></div>
  <div class="menu-particle" style="top:40%;left:5%;animation-delay:-1s;animation-duration:16s"></div>
  <div class="menu-particle" style="top:85%;left:45%;animation-delay:-8s;animation-duration:13s"></div>
  <div class="menu-particle" style="top:10%;left:60%;animation-delay:-3s;animation-duration:10s"></div>
  <div class="menu-particle" style="top:65%;left:25%;animation-delay:-5s;animation-duration:15s"></div>
  <!-- Star particles -->
  <div class="menu-particle" style="top:30%;left:35%;width:2px;height:2px;background:rgba(255,230,100,.7);box-shadow:0 0 6px rgba(255,230,100,.5);animation-delay:-9s;animation-duration:4s"></div>
  <div class="menu-particle" style="top:70%;left:65%;width:2px;height:2px;background:rgba(255,230,100,.7);box-shadow:0 0 6px rgba(255,230,100,.5);animation-delay:-1.5s;animation-duration:3s"></div>
  <div class="menu-particle" style="top:15%;left:75%;width:2px;height:2px;background:rgba(255,230,100,.7);box-shadow:0 0 6px rgba(255,230,100,.5);animation-delay:-7s;animation-duration:5s"></div>

  <div class="menu-card">
    <!-- Language toggle -->
    <button id="btn-lang" title="Switch language">🌐 EN</button>

    <div style="text-align:center">
      <div class="menu-title">⚔️ BATTLE WAR</div>
      <div class="menu-badge">REMASTER v3.0</div>
    </div>

    <!-- Player name -->
    <input id="pName" class="inp" data-i18n-ph="menu.pname.ph" placeholder="ชื่อผู้เล่น..." maxlength="16" style="text-align:center;font-size:1rem">

    <div class="divider"></div>

    <!-- Main modes -->
    <div class="mode-grid">
      <div class="mode-btn m-1v1" id="btn-1v1"><div class="m-icon">⚔️</div><div class="m-label">1 vs 1</div><div class="m-sub" data-i18n="menu.sub.1v1">สร้างห้อง</div></div>
      <div class="mode-btn m-2v2" id="btn-2v2"><div class="m-icon">👥</div><div class="m-label">2 vs 2</div><div class="m-sub" data-i18n="menu.sub.2v2">ทีม 2 คน</div></div>
      <div class="mode-btn m-survival" id="btn-survival"><div class="m-icon">🧟</div><div class="m-label">Survival</div><div class="m-sub" data-i18n="menu.sub.surv">สู้ซอมบี้</div></div>
      <div class="mode-btn m-sandbox" id="btn-sandbox"><div class="m-icon">🏖️</div><div class="m-label">Sandbox</div><div class="m-sub" data-i18n="menu.sub.sbox">ทดสอบ</div></div>
    </div>

    <!-- Bot + difficulty -->
    <div style="display:flex;gap:6px;align-items:center">
      <button class="btn btn-secondary" id="btn-bot" style="flex:1;white-space:nowrap">🤖 vs Bot</button>
      <div class="diff-row" style="flex:2">
        <button class="diff-btn" data-diff="easy" data-i18n="menu.diff.easy">ง่าย</button>
        <button class="diff-btn active" data-diff="normal" data-i18n="menu.diff.normal">ปกติ</button>
        <button class="diff-btn" data-diff="hard" data-i18n="menu.diff.hard">ยาก</button>
      </div>
    </div>

    <div class="divider"></div>

    <!-- Join room -->
    <div style="display:flex;gap:6px">
      <input id="rCode" class="inp" data-i18n-ph="menu.rcode.ph" placeholder="รหัสห้อง..." maxlength="10" style="text-transform:uppercase;flex:1">
      <button class="btn btn-primary" id="btn-join" data-i18n="menu.btn.join" style="white-space:nowrap">🚪 เข้า</button>
    </div>

    <!-- Auto match -->
    <div class="row">
      <button class="btn btn-secondary" id="btn-match1v1" style="background:linear-gradient(135deg,rgba(245,158,11,.25),rgba(217,119,6,.25));border-color:rgba(245,158,11,.4)">⚡ Auto 1v1</button>
      <button class="btn btn-secondary" id="btn-match2v2" style="background:linear-gradient(135deg,rgba(239,68,68,.25),rgba(185,28,28,.25));border-color:rgba(239,68,68,.4)">🎲 Auto 2v2</button>
    </div>


    <!-- เข้าร่วมระหว่างเล่น -->
    <button class="btn btn-secondary btn-full" id="btn-midjoin" data-i18n="menu.btn.midjoin" style="background:linear-gradient(135deg,rgba(16,185,129,.18),rgba(5,150,105,.12));border-color:rgba(16,185,129,.4);color:#6ee7b7;margin-top:4px">🎮 เข้าร่วมระหว่างเล่น</button>
  </div>
</div>

<!-- Mid-Join Modal: เลือกห้อง + เลือก slot -->
<div id="midJoinModal" class="modal-overlay">
  <div class="modal" style="max-width:420px">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
      <h2 data-i18n="mj.title">🎮 เข้าร่วมระหว่างเล่น</h2>
      <button id="midJoinClose" class="btn btn-secondary" style="padding:4px 10px;font-size:.8rem">✕</button>
    </div>

    <!-- Step 1: ค้นหาห้อง -->
    <div id="midJoinStep1">
      <!-- เกมที่กำลังเล่นอยู่ (auto list) -->
      <div id="midJoinActiveList" style="display:none;margin-bottom:10px">
        <div data-i18n="mj.active" style="font-size:.65rem;color:rgba(255,255,255,.4);margin-bottom:5px;letter-spacing:1px">เกมที่กำลังเล่นอยู่</div>
        <div id="midJoinActiveInner" style="display:flex;flex-direction:column;gap:4px;max-height:130px;overflow-y:auto"></div>
        <div data-i18n="mj.or" style="text-align:center;margin:8px 0;font-size:.65rem;color:rgba(255,255,255,.3)">— หรือใส่รหัสห้อง —</div>
      </div>
      <div style="display:flex;gap:6px">
        <input id="midJoinCode" class="inp" data-i18n-ph="mj.code.ph" placeholder="รหัสห้อง..." maxlength="10" style="text-transform:uppercase;flex:1">
        <button id="midJoinSearch" class="btn btn-primary" data-i18n="mj.search" style="white-space:nowrap">ค้นหา →</button>
      </div>
      <div id="midJoinError" style="font-size:.75rem;color:var(--red);margin-top:6px;display:none"></div>
    </div>

    <!-- Step 2: เลือก slot + ชื่อ -->
    <div id="midJoinStep2" style="display:none">
      <div id="midJoinRoomInfo" style="font-size:.78rem;color:var(--text-muted);margin-bottom:8px"></div>

      <!-- Player slots grid -->
      <div id="midJoinSlots" style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px"></div>

      <!-- Name + color -->
      <div style="display:flex;gap:6px;margin-bottom:8px">
        <input id="midJoinName" class="inp" data-i18n-ph="mj.name.ph" placeholder="ชื่อผู้เล่น..." maxlength="16" style="flex:1">
        <div id="midJoinColorPick" style="display:flex;gap:4px;align-items:center;flex-wrap:wrap;max-width:130px"></div>
      </div>

      <div style="display:flex;gap:6px">
        <button id="midJoinBack" class="btn btn-secondary" data-i18n="mj.back" style="white-space:nowrap">← กลับ</button>
        <button id="midJoinConfirm" class="btn btn-primary btn-full" data-i18n="mj.confirm" style="white-space:nowrap">เข้าร่วม ✓</button>
      </div>
    </div>
  </div>
</div>

<!-- Old join-game modal (kept for backwards compat, hidden) -->
<div id="joinGameModal" style="display:none"></div>

<!-- Quality Popup -->
<div id="qualityModal" class="modal-overlay">
  <div class="modal" style="max-width:400px">
    <div style="display:flex;justify-content:space-between;align-items:center">
      <h2 data-i18n="qual.title">🖥️ เลือกกราฟิก</h2>
      <button id="q-close" class="btn btn-secondary" style="padding:4px 10px;font-size:.8rem">✕</button>
    </div>
    <p data-i18n="qual.hint" style="margin-top:-8px">มือถือแนะนำ Low — PC แนะนำ High</p>
    <div id="q-high" class="quality-opt">
      <div class="quality-icon">✨</div>
      <div class="quality-info"><h3>High Quality</h3><p data-i18n="qual.high.desc">เอฟเฟกต์ครบ — PC / มือถือแรง</p></div>
    </div>
    <div id="q-low" class="quality-opt" style="border-color:rgba(245,158,11,.3)">
      <div class="quality-icon">⚡</div>
      <div class="quality-info"><h3>Low Quality</h3><p data-i18n="qual.low.desc">ลด Effect ทั้งหมด — ลดแล็คมือถือ</p></div>
    </div>
    <div id="q-ultra" class="quality-opt" style="border-color:rgba(239,68,68,.3)">
      <div class="quality-icon">🔋</div>
      <div class="quality-info"><h3 data-i18n="qual.ultra.title">Ultra Save (ประหยัดสูงสุด)</h3><p data-i18n="qual.ultra.desc">ตัดทุก Effect — render ทุก 2 frame</p></div>
    </div>
  </div>
</div>

<!-- Guide Modal -->
<div id="guideModal" class="modal-overlay">
  <div class="modal" style="max-width:700px">
    <div style="display:flex;justify-content:space-between;align-items:center">
      <h2 data-i18n="guide.title">📖 คู่มือ — สถิติยูนิต</h2>
      <button id="guide-close" class="btn btn-secondary" data-i18n="guide.close" style="padding:4px 10px;font-size:.8rem">✕ ปิด</button>
    </div>
    <div style="overflow-x:auto">
    <table class="guide-table">
      <thead><tr><th data-i18n="guide.th.unit">ยูนิต</th><th>HP</th><th>DMG</th><th data-i18n="guide.th.range">พิสัย</th><th>SPD</th><th data-i18n="guide.th.price">ราคา</th><th>CD</th><th data-i18n="guide.th.note">หมายเหตุ</th></tr></thead>
      <tbody>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Sword.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Swordsman</td><td>45</td><td>7</td><td>50</td><td>2.5</td><td>50</td><td>1.5s</td><td>Melee ×2 limit 8</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Archer.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Archer</td><td>22</td><td>6</td><td>300</td><td>2.2</td><td>80</td><td>2s</td><td>Ranged ×2 limit 6</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Tank.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Tank</td><td>350</td><td>9</td><td>55</td><td>1.7</td><td>195</td><td>3.5s</td><td>Charge AoE Stun ×2 limit 4</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Mage.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Mage</td><td>30</td><td>16</td><td>220</td><td>1.8</td><td>215</td><td>3s</td><td>AoE r=45, 1 Shield charge ×2 limit 5</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Assasin.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Assassin</td><td>55</td><td>12</td><td>65/500</td><td>6.2</td><td>155</td><td>2.5s</td><td>Jump CD 8s ×2 limit 4</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Cannon.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Cannon</td><td>65</td><td>22</td><td>340</td><td>1.0</td><td>375</td><td>3.5s</td><td>AoE r=75 ×1 limit 3</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Heal.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Healer</td><td>35</td><td>—</td><td>160</td><td>2.2</td><td>115</td><td>2.5s</td><td>Heal +5HP ×2 limit 3</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Sniper.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Sniper</td><td>30</td><td>75</td><td>500</td><td>1.6</td><td>270</td><td>4.5s</td><td>2.2s aim time ×2 limit 3</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Pyromancer.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Pyromancer</td><td>45</td><td>6</td><td>160</td><td>1.8</td><td>215</td><td>3s</td><td>Fire AoE DoT ×2 limit 4</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Freezer.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Freezer</td><td>28</td><td>3</td><td>250</td><td>2.0</td><td>200</td><td>2.5s</td><td>Stun stacks x3 ×2 limit 4</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Exclusioner.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Exclusioner</td><td>70</td><td>18</td><td>250</td><td>2.1</td><td>340</td><td>3.5s</td><td>Bouncing shot x7 ×1 limit 3</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Necromanser.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Necromancer</td><td>40</td><td>—</td><td>—</td><td>1.5</td><td>390</td><td>4s</td><td>Summons skeleton ×1 limit 2</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Warlock.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Warlock</td><td>55</td><td>12</td><td>300</td><td>2.0</td><td>295</td><td>3s</td><td>Stuns enemy ×2 limit 4</td></tr>
        <tr><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Mortar.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Mortar</td><td>55</td><td>18</td><td>340</td><td>1.0</td><td>420</td><td>3.5s</td><td>AoE r=55 + crusher ×1 limit 3</td></tr>
        <tr style="background:rgba(99,255,170,.04)"><td><img src="https://huggingface.co/buckets/PopUp1254/Asset/resolve/TowerAttack/Icon/Hacker.png?download=true" style="width:20px;height:20px;object-fit:contain;vertical-align:middle;margin-right:4px">Hacker</td><td>35</td><td>8</td><td>380</td><td>1.8</td><td>600</td><td>5s</td><td>Links up to 3 enemies at once — when a linked unit dies it switches sides as an ally (60% HP) for 30s · ×2 limit 2</td></tr>
      </tbody>
    </table>
    </div>
  </div>
</div>

<!-- Matching -->
<div id="matchScreen" class="screen">
  <div class="match-spinner"></div>
  <div class="match-text" data-i18n="match.searching">กำลังหาคู่...</div>
  <button class="btn btn-secondary" id="btn-cancel-match" data-i18n="match.cancel">ยกเลิก</button>
</div>

<!-- Lobby -->
<div id="lobbyScreen" class="screen">
  <div class="lobby-card">
    <div class="lobby-header">
      <div class="lobby-title" data-i18n="lobby.title">🏰 ห้องรอ</div>
      <div id="lobbyRoomCode" class="room-code-box" style="cursor:pointer" title="คลิกเพื่อคัดลอก" onclick="_copyRoomCode()"><span data-i18n="lobby.code">รหัส:</span> <span>-----</span></div>
      <button id="changeCodeBtn" style="display:none;font-size:.65rem;padding:3px 7px;background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.2);color:#aaa;border-radius:5px;cursor:pointer;font-family:inherit" onclick="_changeRoomCode()">✏️ เปลี่ยน</button>
    </div>
    <div class="teams-row">
      <div id="lobbyTeamL" class="team-col"><h4 data-i18n="lobby.teaml">ทีมซ้าย 🔵</h4></div>
      <div id="lobbyTeamR" class="team-col"><h4 data-i18n="lobby.teamr">ทีมขวา 🔴</h4></div>
    </div>
    <div id="lobbyColors" class="color-row"></div>
    <div id="lobbyLoadout" style="margin-top:12px;background:rgba(255,255,255,.03);border-radius:12px;padding:12px;"></div>
    <button id="readyBtn" class="btn btn-primary btn-full" data-i18n="lobby.ready">✔ พร้อม</button>
    <div id="autoTimerRow" class="auto-timer" style="display:none">
      <span data-i18n="lobby.autostart">เกมจะเริ่มใน</span> <strong id="autoTimerSec">30</strong>s
    </div>
    <button class="btn btn-secondary btn-full" data-i18n="lobby.back" onclick="returnToMenu()">← กลับ</button>
  </div>
</div>

<!-- Game -->
<div id="gameScreen" class="screen">
  <div id="pixi-wrap"></div>

  <!-- HUD Top -->
  <div id="hud-top">
    <div class="hud-base">
      <span id="nameL" class="base-name">LEFT</span>
      <div class="base-hp-wrap"><div id="hpFillL" class="base-hp-fill" style="width:100%;background:#3b82f6"></div></div>
    </div>
    <div id="hud-center">
      <div style="display:flex;gap:6px;align-items:center">
        <button id="exitBtn" class="btn-exit-hud" data-i18n="hud.exit">🚪 ออก</button>
        <span id="ingameRoomCode" style="font-size:.65rem;color:rgba(255,255,255,.4);background:rgba(0,0,0,.3);padding:2px 6px;border-radius:4px;letter-spacing:1px;cursor:pointer;display:none" title="คลิกเพื่อคัดลอก"></span>
        <button id="btn-quality-ingame" class="btn-exit-hud" style="background:rgba(168,85,247,.12);border-color:rgba(168,85,247,.35);color:#c084fc" title="ตั้งค่ากราฟิก">⚙️</button>
      </div>
    </div>
    <div class="hud-base right">
      <div class="base-hp-wrap"><div id="hpFillR" class="base-hp-fill" style="width:100%;background:#ef4444"></div></div>
      <span id="nameR" class="base-name" style="text-align:right">RIGHT</span>
    </div>
  </div>

  <!-- Survival HUD -->
  <div id="survHud" style="display:none">
    <div class="wave-label">🌊 WAVE</div>
    <div id="waveNo" class="wave-no">0<span id="waveMax" style="font-size:.85rem;opacity:.55;font-weight:600">/30</span></div>
    <div id="waveProg" style="width:100%;height:4px;background:rgba(255,255,255,.1);border-radius:99px;overflow:hidden;margin:3px 0">
      <div id="waveProgFill" style="height:100%;width:0%;background:linear-gradient(90deg,#3fb950,#56d364);border-radius:99px;transition:width .4s ease"></div>
    </div>
    <div id="zombieCt" class="zombie-ct">🧟 0</div>
  </div>
  <div id="waveTimerWrap" style="display:none">
    <div id="waveTimerLabel">⏱️ 60s</div>
    <div id="waveTimerBar"><div id="waveTimerFill"></div></div>
  </div>
  <!-- Between-wave countdown (shown when no zombies + not voting) -->
  <div id="nextWaveWrap" style="display:none;position:fixed;top:56px;left:50%;transform:translateX(-50%);z-index:400;text-align:center;background:rgba(13,17,23,.9);border:1px solid rgba(63,185,80,.4);border-radius:10px;padding:6px 18px;backdrop-filter:blur(6px)">
    <div style="font-size:.65rem;color:rgba(63,185,80,.7);font-weight:700;letter-spacing:1px">⏳ เวฟใหม่ใน</div>
    <div id="nextWaveSec" style="font-size:1.6rem;font-weight:900;color:#3fb950;line-height:1.1">8</div>
  </div>

  <!-- Sandbox bar -->
  <div id="sandboxBar" style="display:none;position:fixed;top:52px;left:50%;transform:translateX(-50%);background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:5px 10px;z-index:400;gap:8px;align-items:center">
    <span style="font-size:.72rem;color:var(--text-muted)" data-i18n="hud.sandbox.ctrl">ฝั่งที่ควบคุม:</span>
    <span id="sandboxSideBadge" class="side-badge side-left">⚔️ LEFT</span>
    <button id="sandboxToggleBtn" data-i18n="hud.sandbox.swap">⇄ สลับ</button>
  </div>

  <!-- Speed Panel (Bot & Survival) -->
  <div id="speedPanel">
    <div class="spd-label" data-i18n="t.speedLabel">⏱️ ความเร็ว</div>
    <button class="spd-btn" id="spd1" onclick="_onSpeedVote(1)">x1 <span data-i18n="t.speedNormal">ปกติ</span></button>
    <button class="spd-btn" id="spd2" onclick="_onSpeedVote(2)"><span data-i18n="t.speedFast">เร็ว x2</span></button>
    <button class="spd-btn" id="spd3" onclick="_onSpeedVote(3)"><span data-i18n="t.speedFaster">เร็วมาก x3</span></button>
    <div class="spd-vote-info" id="spdVoteInfo"></div>
  </div>

  <!-- [NEW] Speed Vote Popup — ชี้ที่ speedPanel พร้อมสถานะจำนวนคนกด -->
  <div id="speedVotePopup">
    <span class="svp-icon">⏱️</span>
    <span class="svp-text" id="svpText"></span>
    <span class="svp-count" id="svpCount"></span>
  </div>

  <!-- Buff Log -->
  <button id="buffLogBtn">⚡ <span data-i18n="hud.buff">บัพ</span> <span id="buffLogCount" class="badge">0</span></button>

  <!-- Freeze Overlay -->
  <div id="freezeOverlay">
    <div style="font-size:2rem">⏳</div>
    <p data-i18n="hud.freeze.msg">การเชื่อมต่อขาดหาย...</p>
    <button class="btn btn-secondary" data-i18n="hud.freeze.reload" onclick="location.reload()">🔄 รีโหลด</button>
  </div>

 <!-- HUD Bottom -->
 <div id="hud-bot">
 <div class="energy-upg-row">
 <button id="energyUpgBtn" type="button" class="energy-upg-btn" title="อัปเกรดความจุ + ความเร็วพลังงาน">⬆️ Lv.0</button>
 <span id="unitCountText" class="unit-count-text">🪩 0/65</span>
 </div>
 <div class="energy-row">
 <div class="energy-bar-wrap"><div id="energyFill" class="energy-bar-fill" style="width:0%"></div><span id="energyText" class="energy-text">⚡ <strong>0</strong>/300</span></div>
 <!-- Guide + Quality shortcut buttons at the right of energy bar -->
 <button id="btn-guide" style="background:rgba(79,172,254,.15);border:1px solid rgba(79,172,254,.3);color:#7dd3fc;border-radius:6px;padding:2px 8px;font-size:.7rem;cursor:pointer;font-family:inherit;white-space:nowrap;flex-shrink:0" data-i18n="hud.guide">📖 คู่มือ</button>
 </div>
 <div id="dock" class="dock"></div>
 </div>

  <!-- Chat -->
  <div id="chat-box">
    <div id="chatMsgs" class="chat-msgs"></div>
    <div class="chat-input-row" style="display:flex;gap:4px">
      <input id="chatInp" class="inp" data-i18n-ph="hud.chat.ph" placeholder="พิมพ์..." style="font-size:.75rem;padding:5px 8px">
      <button id="chatSend" class="btn btn-primary" style="padding:5px 10px;font-size:.75rem" data-i18n="hud.chat.send">ส่ง</button>
    </div>
  </div>
</div>

<!-- Endless Vote Modal -->
<div id="endlessVoteModal" class="modal-overlay">
  <div class="modal" style="max-width:440px;text-align:center;gap:12px">
    <div class="endless-header">
      <div style="font-size:2rem">🏆</div>
      <h2 data-i18n="ev.title">ผ่าน 30 เวฟแล้ว! เล่นต่อ?</h2>
      <div id="endlessWaveLabel" class="endless-wave">🌊 Wave 30 ผ่านแล้ว!</div>
    </div>
    <div id="endlessTimerEl" class="endless-timer">25</div>
    <p style="font-size:.8rem;color:var(--text-muted)"><span data-i18n="ev.desc">หากเล่นต่อเข้าสู่</span> <strong style="color:#e879f9">♾️ Endless Mode</strong><span data-i18n="ev.desc2">— ยากขึ้นไม่มีที่สิ้นสุด</span><br><span data-i18n="ev.desc3">หากไม่เล่นต่อ เกมจะจบทันที</span></p>
    <div class="endless-btns">
      <button id="endlessYesBtn" class="endless-btn yes" data-i18n="ev.yes">✅ เล่นต่อ (Endless)</button>
      <button id="endlessNoBtn"  class="endless-btn no" data-i18n="ev.no">❌ จบเกม</button>
    </div>
    <div id="endlessVotesEl" class="endless-votes">
      <span>✅ 0</span><span>❌ 0</span>
    </div>
  </div>
</div>

<!-- Vote Modal -->
<div id="voteModal" class="modal-overlay">
  <div class="modal">
    <div class="vote-header">
      <h2 data-i18n="vote.title">⚔️ เลือกบัพ!</h2>
      <div id="voteTimer" class="vote-timer">20</div>
    </div>
    <div id="voteCards" class="vote-cards"></div>
    <div id="voteResult" class="vote-result"></div>
  </div>
</div>

<!-- Game Over Modal -->
<div id="gameOverModal" class="modal-overlay">
  <div class="modal" style="text-align:center;align-items:center">
    <div id="goIcon" class="go-icon">🏁</div>
    <div id="goTitle" class="go-title">เกมจบ</div>
    <div id="goDesc"  class="go-desc"></div>
    <button id="goReturnBtn" class="btn btn-primary btn-full" data-i18n="go.return" style="margin-top:8px">🏠 กลับหน้าหลัก</button>
  </div>
</div>

<!-- Buff Log Modal -->
<div id="buffLogModal" class="modal-overlay">
  <div class="modal">
    <div style="display:flex;justify-content:space-between;align-items:center">
      <h2 data-i18n="bl.title">⚡ บัพที่ได้รับ</h2>
      <button id="buffLogClose" class="btn btn-secondary" data-i18n="bl.close" style="padding:4px 10px;font-size:.8rem">✖ ปิด</button>
    </div>
    <div id="buffLogList"></div>
  </div>
</div>`;
}
