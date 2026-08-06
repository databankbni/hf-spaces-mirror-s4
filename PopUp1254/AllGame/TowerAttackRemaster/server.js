const express = require('express');
const http = require('http');
const { Server } = require("socket.io");
const path = require('path');

// [PORTAL] ถ้าถูก mount ใต้ portal (server.js ของ AGamePortal จะ set global นี้ก่อน require)
// BASE_PATH = '' เมื่อรันแบบ standalone (node server.js ตรงๆ), '/tower' เมื่อถูก mount
const BASE_PATH = global.__TOWER_BASE_PATH__ || '';
const SOCKET_PATH = `${BASE_PATH}/socket.io`;

const app = express();
// [PORTAL] portal server.js จะ set global.__TOWER_HTTP_SERVER__ = เซิร์ฟเวอร์ http ของ portal เอง ก่อน require
// เพื่อให้ socket.io ผูกกับ http server เดียวกับที่ portal listen() จริง (ไม่เช่นนั้น socket จะต่อไม่ติด)
const server = global.__TOWER_HTTP_SERVER__ || http.createServer(app);
const io = new Server(server, { cors: { origin: "*" }, path: SOCKET_PATH });

app.disable('x-powered-by');
app.use(express.static(path.join(__dirname, 'public'), {
    setHeaders(res, filePath) {
        // A stale JS module can make the whole game fail before the UI exists.
        // Always revalidate boot files; immutable artwork is hosted separately.
        if (/\.(?:html|js)$/i.test(filePath)) {
            res.setHeader('Cache-Control', 'no-cache, must-revalidate');
        }
        if (path.basename(filePath) === 'sw.js') {
            res.setHeader('Service-Worker-Allowed', BASE_PATH + '/');
        }
    },
}));

app.get('/healthz', (_req, res) => {
    res.status(200).json({ ok: true });
});

// --- GAME CONFIG ---
const WORLD_W = 1600;
const WORLD_H = 900;
const MAX_ENERGY_LEVELS = [300, 450, 600, 800, 1000, 1500];
const UPGRADE_COSTS = [100, 180, 280, 400, 600];
const REGEN_RATES = [0.35, 0.52, 0.72, 1.00, 1.38, 1.90]; // [BUFFED] v2.4 much faster energy income for quicker matches
const MAX_PROJECTILES = 350; // [PERF] cap กระสุนสูงสุด ป้องกันเกมค้าง
const MAX_EFFECTS = 28;       // [PERF v4] ลดจาก 40 — ยังโอเคสำหรับ normal fight
const MAX_EFFECTS_HEAVY = 14;  // [PERF v4] ลดจาก 20 — เมื่อยูนิตเยอะ
const MAX_PLAYER_UNITS_PER_SIDE = 150; // [v4] เพิ่มจาก 65 → 150 ต่อฝั่ง
const LOADOUT_SIZE = 10; // [NEW] จำกัดจำนวนตัวละครที่เลือกเข้าเกมได้ (ยกเว้น Sandbox)
const UNIT_UPGRADE_COSTS = [50, 120, 250, 500, 1000]; // ค่าใช้จ่ายในการอัปเกรดการ์ด Lv1-5

// ── Cost balance guide (Lv0=4/s, Lv2=8.4/s, Lv5=22/s) ──────────────────────
// sword  50 → Lv0:12s  | bow    80 → Lv0:20s  | healer 115 → Lv0:29s
// assas 155 → Lv0:39s  | tank  195 → Lv2:23s  | mage   215 → Lv2:26s
// freeze200 → Lv2:24s  | pyro  215 → Lv2:26s  | sniper 270 → Lv3:23s
// wlock 295 → Lv3:25s  | excl  340 → Lv3:29s  | cannon 375 → Lv3:32s
// necro 390 → Lv3:34s
// ─────────────────────────────────────────────────────────────────────────────
const SPECS = {
    sword:       { hp: 45,  dmg: 7,   range: 50,  speed: 2.5, size: 30, cost: 50,  atkRate: 1000, limit: 8,  type: 'melee',    spawnCd: 1000 },
    bow:         { hp: 22,  dmg: 6,   range: 300, speed: 2.2, size: 30, cost: 80,  atkRate: 1300, limit: 6,  type: 'ranged',   spawnCd: 1400 },
    tank: {
        hp: 350, dmg: 9, range: 55, speed: 1.7, size: 36, cost: 195, atkRate: 2500, limit: 4, type: 'melee',
        chargeSpeed: 3.8, impactRadius: 60, stunDur: 700, knockback: 8, spawnCd: 2500
    },
    mage:        { hp: 30,  dmg: 16,  range: 220, speed: 1.8, size: 30, cost: 215, atkRate: 1600, limit: 5,  type: 'aoe',      radius: 45, baseType: 'ranged', spawnCd: 2000 },
    assassin:    { hp: 55,  dmg: 12,  range: 500, speed: 6.2, size: 25, cost: 155, atkRate: 700,  limit: 4,  type: 'hybrid',   radius: 55, jumpRange: 500, jumpCd: 8000, spawnCd: 1800 },
    cannon:      { hp: 65,  dmg: 22,  range: 340, speed: 1.0, size: 40, cost: 375, atkRate: 5000, limit: 3,  type: 'aoe',      radius: 75, baseType: 'ranged', spawnCd: 2500 },
    healer:      { hp: 35,  dmg: 0,   range: 160, speed: 2.2, size: 28, cost: 115, atkRate: 2400, limit: 3,  type: 'support',  radius: 200, baseType: 'ranged', spawnCd: 1800 },
    sniper:      { hp: 30,  dmg: 75,  range: 500, speed: 1.6, size: 30, cost: 270, atkRate: 9000, limit: 3,  type: 'ranged',   aimTime: 2200, spawnCd: 3200 },
    pyro:        { hp: 45,  dmg: 6,   range: 160, speed: 1.8, size: 30, cost: 215, atkRate: 1400, limit: 4,  type: 'aoe_line', spawnCd: 2000 },
    freeze:      { hp: 28,  dmg: 3,   range: 250, speed: 2.0, size: 28, cost: 200, atkRate: 1300, limit: 4,  type: 'ranged',   spawnCd: 1800 },
    exclusioner: { hp: 70,  dmg: 18,  range: 250, speed: 2.1, size: 32, cost: 340, atkRate: 2500, limit: 3,  type: 'ranged',   bounces: 7,  spawnCd: 2500 },
    necromancer: { hp: 40,  dmg: 0,   range: 160, speed: 1.6, size: 32, cost: 390, atkRate: 6000, limit: 2,  type: 'summoner', maxSkeletons: 2, spawnCd: 2800 },
    skeleton:    { hp: 25,  dmg: 7,   range: 50,  speed: 2.8, size: 22, cost: 0,   atkRate: 1000, limit: 99, type: 'melee',    spawnCd: 99999 },
    warlock:     { hp: 55,  dmg: 18,  range: 320, speed: 2.1, size: 30, cost: 295, atkRate: 1800, limit: 4,  type: 'hybrid',   radius: 80, bounceCount: 3, slashDmg: 22, slashRadius: 100, spawnCd: 2000 },
    mortar:      { hp: 55,  dmg: 18,  range: 340, speed: 1.0, size: 34, cost: 420, atkRate: 4500, limit: 3,  type: 'aoe',      radius: 55, baseType: 'ranged', spawnCd: 2500, cuscherDmg: 12, cuscherRadius: 35, cuscherCount: 3 },
    hacker:      { hp: 35,  dmg: 8,   range: 380, speed: 1.8, size: 30, cost: 600, atkRate: 2200, limit: 2,  type: 'hacker',   maxLinks: 3, convertHp: 0.6, spawnCd: 3500 }
};

// ============ BUFF SYSTEM ============
// maxPicks: จำนวนครั้งสูงสุดที่ buff นี้สามารถชนะโหวตได้ใน 1 เกม
const BUFF_LIST = [
    { id:'sword_dmg',   maxPicks:3, icon:'⚔️',    name:'ดาบคมขึ้น',       desc:'ดาเมจดาบ +25%',              apply:(b)=>{ b.sword_dmg=(b.sword_dmg||1)*1.25; } },
    { id:'bow_dmg',     maxPicks:3, icon:'🏹',    name:'ธนูแม่น',          desc:'ดาเมจธนู +25%',              apply:(b)=>{ b.bow_dmg=(b.bow_dmg||1)*1.25; } },
    { id:'all_hp',      maxPicks:3, icon:'❤️',    name:'เกราะแน่น',        desc:'HP ทุกยูนิต +20%',           apply:(b)=>{ b.all_hp=(b.all_hp||1)*1.20; } },
    { id:'tank_hp',     maxPicks:3, icon:'🛡️❤️', name:'เกราะเหล็ก',       desc:'HP แทงค์ +40%',              apply:(b)=>{ b.tank_hp=(b.tank_hp||1)*1.40; } },
    { id:'mage_dmg',    maxPicks:3, icon:'🔮',    name:'มนตราอัปเกรด',     desc:'ดาเมจเมจ +25%',              apply:(b)=>{ b.mage_dmg=(b.mage_dmg||1)*1.25; } },
    { id:'all_speed',   maxPicks:3, icon:'💨',    name:'เท้าลม',            desc:'ความเร็วทุกยูนิต +20%',      apply:(b)=>{ b.all_speed=(b.all_speed||1)*1.20; } },
    { id:'cost_down',   maxPicks:4, icon:'💰',    name:'ประหยัดพลังงาน',   desc:'ราคาทุกยูนิต -15%',          apply:(b)=>{ b.cost_down=(b.cost_down||1)*0.85; } },
    { id:'regen_up',    maxPicks:4, icon:'⚡',    name:'พลังงานเร็ว',       desc:'Regen พลังงาน +40%',         apply:(b)=>{ b.regen_up=(b.regen_up||1)*1.40; } },
    { id:'sniper_dmg',  maxPicks:3, icon:'🔫',    name:'นักแม่นปืน',        desc:'ดาเมจสไนเปอร์ +40%',        apply:(b)=>{ b.sniper_dmg=(b.sniper_dmg||1)*1.40; } },
    { id:'cannon_aoe',  maxPicks:3, icon:'💥',    name:'ระเบิดใหญ่',        desc:'AOE ปืนใหญ่ +40%',           apply:(b)=>{ b.cannon_aoe=(b.cannon_aoe||1)*1.40; } },
    { id:'healer_power',maxPicks:2, icon:'⚕️',    name:'หมอเก่ง',           desc:'ฮีล +100%',                  apply:(b)=>{ b.healer_power=(b.healer_power||1)*2.0; } },
    { id:'assassin_cd', maxPicks:2, icon:'🥷',    name:'เงาพาย',            desc:'CD กระโดด -35%',             apply:(b)=>{ b.assassin_cd=(b.assassin_cd||1)*0.65; } },
    { id:'spawn_cd',    maxPicks:3, icon:'🔄',    name:'สปอว์นเร็ว',        desc:'CD สปอว์น -25%',             apply:(b)=>{ b.spawn_cd=(b.spawn_cd||1)*0.75; } },
    { id:'all_range',   maxPicks:3, icon:'🎯',    name:'พิสัยไกล',          desc:'พิสัย +15%',                 apply:(b)=>{ b.all_range=(b.all_range||1)*1.15; } },
    { id:'max_energy',  maxPicks:5, icon:'🔋',    name:'ถังพลังงานใหญ่',   desc:'Max พลังงาน +300',            apply:(b)=>{ b.max_energy=(b.max_energy||0)+300; } },
    { id:'free_upgrade',maxPicks:5, icon:'🌟',    name:'อัพเกรดฟรี',        desc:'เลเวลพลังงาน +1 ทุกคน',     apply:(b,r)=>{ if(r) r.players.forEach(p=>{ if(!p.isBot && p.energyLevel<5) p.energyLevel++; }); } },
    { id:'limit_up',    maxPicks:3, icon:'📦',    name:'กองทัพใหญ่',        desc:'Limit ทุกยูนิต +1',          apply:(b)=>{ b.limit_up=(b.limit_up||0)+1; } },
    { id:'proj_speed',  maxPicks:2, icon:'🌪️',   name:'กระสุนเร็ว',        desc:'ความเร็วกระสุน +50%',        apply:(b)=>{ b.proj_speed=(b.proj_speed||1)*1.50; } },
    { id:'dmg_reduce',  maxPicks:4, icon:'🛡️🛡️',name:'เกราะสองชั้น',      desc:'รับดาเมจ -12%',              apply:(b)=>{ b.dmg_reduce=(b.dmg_reduce||1)*0.88; } },
    { id:'cannon_dmg',  maxPicks:3, icon:'💣',    name:'ดินปืนพิเศษ',       desc:'ดาเมจปืนใหญ่ +30%',         apply:(b)=>{ b.cannon_dmg=(b.cannon_dmg||1)*1.30; } },
    { id:'sword_rate',  maxPicks:2, icon:'⚡⚔️',  name:'จังหวะดาบ',         desc:'Attack rate ดาบ +30%',       apply:(b)=>{ b.sword_rate=(b.sword_rate||1)*0.70; } },
    { id:'mage_aoe',    maxPicks:2, icon:'🔮💥',  name:'มนตราระเบิด',       desc:'AOE เมจ +50%',               apply:(b)=>{ b.mage_aoe=(b.mage_aoe||1)*1.50; } },
    { id:'all_dmg',     maxPicks:4, icon:'🔥',    name:'เดชะเพลิง',         desc:'ดาเมจทุกยูนิต +10%',        apply:(b)=>{ b.all_dmg=(b.all_dmg||1)*1.10; } },
    { id:'bow_rate',    maxPicks:2, icon:'🏹⚡',  name:'ธนูพาย',            desc:'Attack rate ธนู +30%',       apply:(b)=>{ b.bow_rate=(b.bow_rate||1)*0.70; } },
    { id:'assassin_dmg',maxPicks:3, icon:'🥷💥',  name:'เงาสังหาร',         desc:'ดาเมจแอสแซสซิน +35%',       apply:(b)=>{ b.assassin_dmg=(b.assassin_dmg||1)*1.35; } },
    { id:'sniper_rate', maxPicks:2, icon:'🔫⚡',  name:'ยิงเร็ว',            desc:'Atkrate สไนเปอร์ +25%',     apply:(b)=>{ b.sniper_rate=(b.sniper_rate||1)*0.75; } },
    { id:'tank_impact', maxPicks:3, icon:'🛡️💥', name:'พุ่งชนรุนแรง',      desc:'Impact +30%, ดาเมจแทงค์+20%',apply:(b)=>{ b.tank_impact_r=(b.tank_impact_r||1)*1.30; b.tank_impact_d=(b.tank_impact_d||1)*1.20; } },
    { id:'energy_now',  maxPicks:3, icon:'💫',    name:'พลังงานทันที',      desc:'ได้พลังงาน +200 ทุกคน',      apply:(b,r)=>{ if(r) r.players.forEach(p=>{ if(!p.isBot){ const mx=(MAX_ENERGY_LEVELS[p.energyLevel]||1500)+(r.activeBuffs&&r.activeBuffs.max_energy||0); p.energy=Math.min(p.energy+200,mx); } }); } },
    { id:'cost_sword',  maxPicks:2, icon:'⚔️💸', name:'ทหารราบเกณฑ์',      desc:'ราคาดาบ -50%',               apply:(b)=>{ b.cost_sword=(b.cost_sword||1)*0.50; } },
    // [FIX] double/triple_regen: ต่อเวลาแทนที่จะ reset
    { id:'double_regen',maxPicks:3, icon:'⚡⚡',  name:'กระแสไฟ',           desc:'Regen x2 นาน 90 วิ',         apply:(b,r)=>{ if(r){ const rem=r.doubleRegenUntil?Math.max(0,r.doubleRegenUntil-Date.now()):0; r.doubleRegenUntil=Date.now()+rem+90000; } } },
    // === NEW 30 BUFFS ===
    { id:'pyro_dmg',    maxPicks:3, icon:'🔥💥', name:'เปลวเพลิงรุนแรง',    desc:'ดาเมจไพโร +35%',             apply:(b)=>{ b.pyro_dmg=(b.pyro_dmg||1)*1.35; } },
    { id:'pyro_range',  maxPicks:3, icon:'🔥🎯', name:'ไฟลามทุ่ง',           desc:'พิสัยไฟ +40%',               apply:(b)=>{ b.pyro_range=(b.pyro_range||1)*1.40; } },
    { id:'freeze_dmg',  maxPicks:3, icon:'❄️💥', name:'หิมะพิษ',             desc:'ดาเมจแช่แข็ง +35%',          apply:(b)=>{ b.freeze_dmg=(b.freeze_dmg||1)*1.35; } },
    { id:'freeze_rate', maxPicks:2, icon:'❄️⚡', name:'ลูกศรหิมะ',           desc:'Attack rate แช่แข็ง +30%',   apply:(b)=>{ b.freeze_rate=(b.freeze_rate||1)*0.70; } },
    { id:'excl_dmg',    maxPicks:3, icon:'🪓💥', name:'ขวานคม',              desc:'ดาเมจขวาน +35%',             apply:(b)=>{ b.excl_dmg=(b.excl_dmg||1)*1.35; } },
    { id:'excl_bounce', maxPicks:4, icon:'🪓🔄', name:'ขวานกระเด้ง',         desc:'ขวานชิ่งเพิ่ม +1 เป้า',      apply:(b)=>{ b.excl_bounce=(b.excl_bounce||0)+1; } },
    { id:'necro_summon',maxPicks:2, icon:'💀⚡', name:'เสกเร็ว',              desc:'CD เรียกซอมบี้ -40%',        apply:(b)=>{ b.necro_summon=(b.necro_summon||1)*0.60; } },
    { id:'necro_hp',    maxPicks:3, icon:'💀❤️', name:'โครงกระดูกแข็ง',      desc:'HP ซอมบี้ที่เรียก +50%',     apply:(b)=>{ b.necro_hp=(b.necro_hp||1)*1.50; } },
    { id:'tank_dmg',    maxPicks:3, icon:'🛡️⚔️',name:'เกราะโจมตี',          desc:'ดาเมจแทงค์ +30%',            apply:(b)=>{ b.tank_dmg=(b.tank_dmg||1)*1.30; } },
    { id:'tank_speed',  maxPicks:3, icon:'🛡️💨',name:'แทงค์พาย',            desc:'ความเร็วแทงค์ +25%',         apply:(b)=>{ b.tank_speed=(b.tank_speed||1)*1.25; } },
    { id:'healer_range',maxPicks:2, icon:'⚕️🎯', name:'หมอมือยาว',           desc:'พิสัยฮีล +50%',              apply:(b)=>{ b.healer_range=(b.healer_range||1)*1.50; } },
    { id:'healer_rate', maxPicks:2, icon:'⚕️⚡', name:'หมอมือเร็ว',           desc:'Attack rate ฮีล +40%',      apply:(b)=>{ b.healer_rate=(b.healer_rate||1)*0.60; } },
    { id:'all_atkrate', maxPicks:3, icon:'⚡🗡️', name:'พลังรบสูงสุด',         desc:'Attack rate ทุกยูนิต +15%', apply:(b)=>{ b.all_atkrate=(b.all_atkrate||1)*0.85; } },
    { id:'bow_hp',      maxPicks:3, icon:'🏹❤️', name:'นักธนูรับหมัด',        desc:'HP ธนู +50%',                apply:(b)=>{ b.bow_hp=(b.bow_hp||1)*1.50; } },
    { id:'mage_rate',   maxPicks:2, icon:'🔮⚡', name:'มนตราพาย',             desc:'Attack rate เมจ +30%',       apply:(b)=>{ b.mage_rate=(b.mage_rate||1)*0.70; } },
    { id:'sword_hp',    maxPicks:3, icon:'⚔️❤️', name:'ทหารร่างกาย',          desc:'HP ดาบ +40%',                apply:(b)=>{ b.sword_hp=(b.sword_hp||1)*1.40; } },
    { id:'aoe_dmg',     maxPicks:3, icon:'💥💥', name:'ระเบิดระเบิด',          desc:'ดาเมจ AOE ทุกยูนิต +20%',   apply:(b)=>{ b.aoe_dmg=(b.aoe_dmg||1)*1.20; } },
    { id:'all_size',    maxPicks:2, icon:'⬆️📦', name:'ยูนิตยักษ์',            desc:'HP ทุกยูนิต +30%, ขนาด +1', apply:(b)=>{ b.all_hp=(b.all_hp||1)*1.30; b.all_size=(b.all_size||1)*1.15; } },
    // [FIX] triple_regen: ต่อเวลาแทนที่จะ reset
    { id:'triple_regen',maxPicks:2, icon:'⚡⚡⚡',name:'เครื่องปฏิกรณ์',        desc:'Regen x3 นาน 30 วิ',         apply:(b,r)=>{ if(r){ const rem=r.tripleRegenUntil?Math.max(0,r.tripleRegenUntil-Date.now()):0; r.tripleRegenUntil=Date.now()+rem+30000; } } },
    { id:'cost_ranged', maxPicks:3, icon:'💸🏹', name:'ยิงฟรี!',               desc:'ราคาธนู/เมจ/สไนเปอร์ -30%', apply:(b)=>{ b.cost_ranged=(b.cost_ranged||1)*0.70; } },
    { id:'energy_surge',maxPicks:3, icon:'🌊⚡', name:'พลังงานพุ่ง',           desc:'ได้พลังงาน +500 ทุกคน',     apply:(b,r)=>{ if(r) r.players.forEach(p=>{ if(!p.isBot){ const mx=(MAX_ENERGY_LEVELS[p.energyLevel]||1500)+(r.activeBuffs&&r.activeBuffs.max_energy||0); p.energy=Math.min(p.energy+500,mx); } }); } },
    { id:'all_crit',    maxPicks:3, icon:'🎯💥', name:'จุดอ่อน',               desc:'ดาเมจทุกยูนิต +20%',        apply:(b)=>{ b.all_dmg=(b.all_dmg||1)*1.20; } },
    { id:'spawn_rush',  maxPicks:2, icon:'🔄🔄', name:'สายพานผลิต',            desc:'CD สปอว์น -40%',             apply:(b)=>{ b.spawn_cd=(b.spawn_cd||1)*0.60; } },
    { id:'pyro_aoe',    maxPicks:2, icon:'🔥🌊', name:'ทะเลไฟ',               desc:'กว้างพิสัยไฟ AOE +50%',      apply:(b)=>{ b.pyro_aoe=(b.pyro_aoe||1)*1.50; } },
    { id:'excl_dmg2',   maxPicks:2, icon:'🪓🌀', name:'ขวานทอง',               desc:'ดาเมจขวาน +50%',             apply:(b)=>{ b.excl_dmg=(b.excl_dmg||1)*1.50; } },
    { id:'all_limit',   maxPicks:3, icon:'📦📦', name:'กองทัพขนาดใหญ่',         desc:'Limit ทุกยูนิต +1',          apply:(b)=>{ b.limit_up=(b.limit_up||0)+1; } },
    { id:'necro_army',  maxPicks:4, icon:'💀💀', name:'กองทัพซอมบี้',           desc:'Max ซอมบี้/เนโคร +2',        apply:(b)=>{ b.necro_army=(b.necro_army||0)+2; } },
    { id:'freeze_dur',  maxPicks:3, icon:'❄️⏰', name:'แช่แข็งยาวนาน',         desc:'ระยะเวลาแช่แข็ง +2 วิ',      apply:(b)=>{ b.freeze_dur=(b.freeze_dur||0)+2000; } },
    { id:'tank_charge', maxPicks:2, icon:'🛡️🚀', name:'แทงค์จรวด',             desc:'ความเร็วพุ่ง +40%',          apply:(b)=>{ b.tank_charge=(b.tank_charge||1)*1.40; } },
    { id:'double_limit',maxPicks:1, icon:'🔢🔢', name:'กองทัพสองเท่า',          desc:'Limit ทุกยูนิต +2',          apply:(b)=>{ b.limit_up=(b.limit_up||0)+2; } },
    { id:'mortar_dmg',  maxPicks:3, icon:'💥⚔️', name:'ดินปืนหนัก',             desc:'ดาเมจมอร์ตาร์ +35%',         apply:(b)=>{ b.mortar_dmg=(b.mortar_dmg||1)*1.35; } },
    { id:'mortar_aoe',  maxPicks:2, icon:'💥🌊', name:'ระเบิดกระจาย',            desc:'AOE คัชเชอร์ +40%',           apply:(b)=>{ b.mortar_aoe=(b.mortar_aoe||1)*1.40; } },
    { id:'mortar_count',maxPicks:2, icon:'💥🔢', name:'คัชเชอร์เพิ่ม',           desc:'คัชเชอร์เพิ่ม +1 ลูก',       apply:(b)=>{ b.mortar_count=(b.mortar_count||0)+1; } },
];

function applyBuffsToSpawn(type, b, isZombie, cardLevels) {
    // [NEW] Card Upgrade System: +10% stats per level
    const cardLvl = (cardLevels && cardLevels[type]) || 0;
    const cardMult = 1 + (cardLvl * 0.10);
    
    if (!b || isZombie) {
        const base = { ...SPECS[type] };
        if (!isZombie && cardLvl > 0) {
            base.hp = Math.round(base.hp * cardMult);
            base.dmg = Math.round(base.dmg * cardMult);
        }
        return base;
    }
    const s = { ...SPECS[type] };
    
    // Apply Card Multiplier first (base stats growth)
    if (cardLvl > 0) {
        s.hp = Math.round(s.hp * cardMult);
        s.dmg = Math.round(s.dmg * cardMult);
        // Optional: slight speed/range boost for high level cards
        if (cardLvl >= 3) s.speed = +(s.speed * 1.05).toFixed(2);
    }
    if (b.all_hp)       s.hp    = Math.round(s.hp    * b.all_hp);
    if (b[type+'_hp'])  s.hp    = Math.round(s.hp    * b[type+'_hp']);
    if (b.all_dmg)      s.dmg   = Math.round(s.dmg   * b.all_dmg);
    if (b[type+'_dmg']) s.dmg   = Math.round(s.dmg   * b[type+'_dmg']);
    if (b.all_speed)    s.speed = +(s.speed * b.all_speed).toFixed(2);
    if (b.all_range)    s.range = Math.round(s.range  * b.all_range);
    if (b.cost_down)    s.cost  = Math.round(s.cost   * b.cost_down);
    if (type==='sword' && b.cost_sword)  s.cost    = Math.round(s.cost    * b.cost_sword);
    if (type==='cannon' && b.cannon_aoe) s.radius  = Math.round((s.radius||90)  * b.cannon_aoe);
    if (type==='cannon' && b.cannon_dmg) s.dmg     = Math.round(s.dmg * b.cannon_dmg);
    if (type==='mage'   && b.mage_aoe)   s.radius  = Math.round((s.radius||50)  * b.mage_aoe);
    if (type==='sword'  && b.sword_rate) s.atkRate = Math.round(s.atkRate * b.sword_rate);
    if (type==='bow'    && b.bow_rate)   s.atkRate = Math.round(s.atkRate * b.bow_rate);
    if (type==='sniper' && b.sniper_rate)s.atkRate = Math.round(s.atkRate * b.sniper_rate);
    if (type==='assassin' && b.assassin_cd) s.jumpCd = Math.round((s.jumpCd||7000) * b.assassin_cd);
    if (type==='tank' && b.tank_impact_r) s.impactRadius = Math.round((s.impactRadius||70) * b.tank_impact_r);
    if (type==='tank' && b.tank_impact_d) s.dmg = Math.round(s.dmg * b.tank_impact_d);
    if (b.all_size)    s.size  = Math.round(s.size  * b.all_size);
    if (b.spawn_cd) s.spawnCd = Math.round((s.spawnCd||4000) * b.spawn_cd);
    if (b.limit_up) s.limit   = (s.limit||20) + b.limit_up;
    if (b.double_limit) s.limit = (s.limit||20) * 2;
    if (b.all_atkrate) s.atkRate = Math.round(s.atkRate * b.all_atkrate);
    if (type==='pyro'  && b.pyro_dmg)   s.dmg    = Math.round(s.dmg   * b.pyro_dmg);
    if (type==='pyro'  && b.pyro_range) s.range  = Math.round(s.range * b.pyro_range);
    if (type==='pyro'  && b.pyro_aoe)   s.aoeWidth = Math.round(45    * b.pyro_aoe);
    if (type==='freeze' && b.freeze_dmg) s.dmg   = Math.round(s.dmg   * b.freeze_dmg);
    if (type==='freeze' && b.freeze_rate)s.atkRate= Math.round(s.atkRate * b.freeze_rate);
    if (type==='exclusioner' && b.excl_dmg)  s.dmg    = Math.round(s.dmg * b.excl_dmg);
    if (type==='exclusioner' && b.excl_bounce) s.bounces = (s.bounces||2) + b.excl_bounce;
    if (type==='necromancer' && b.necro_summon) s.atkRate = Math.round(s.atkRate * b.necro_summon);
    if (type==='necromancer' && b.necro_army)   s.maxSkeletons = (s.maxSkeletons||3) + b.necro_army;
    if (type==='skeleton' && b.necro_hp) s.hp    = Math.round(s.hp * b.necro_hp);
    if (type==='tank' && b.tank_dmg)    s.dmg    = Math.round(s.dmg * b.tank_dmg);
    if (type==='tank' && b.tank_speed)  s.speed  = +(s.speed * b.tank_speed).toFixed(2);
    if (type==='tank' && b.tank_charge) s.chargeSpeed = +((s.chargeSpeed||4.5) * b.tank_charge).toFixed(2);
    if (type==='healer' && b.healer_range) s.radius = Math.round((s.radius||250) * b.healer_range);
    if (type==='healer' && b.healer_rate)  s.atkRate = Math.round(s.atkRate * b.healer_rate);
    if (type==='bow' && b.bow_hp)       s.hp     = Math.round(s.hp    * b.bow_hp);
    if (type==='mage' && b.mage_rate)   s.atkRate= Math.round(s.atkRate * b.mage_rate);
    if (type==='sword' && b.sword_hp)   s.hp     = Math.round(s.hp    * b.sword_hp);
    if (['mage','cannon','pyro'].includes(type) && b.aoe_dmg) s.dmg = Math.round(s.dmg * b.aoe_dmg);
    if (b.cost_ranged && ['bow','mage','sniper','freeze','exclusioner'].includes(type)) s.cost = Math.round(s.cost * b.cost_ranged);
    if (type === 'mortar' && b.mortar_dmg)  s.dmg          = Math.round(s.dmg   * b.mortar_dmg);
    if (type === 'mortar' && b.mortar_aoe)  s.cuscherRadius = Math.round((s.cuscherRadius||35) * b.mortar_aoe);
    if (type === 'mortar' && b.mortar_count)s.cuscherCount  = (s.cuscherCount||3) + b.mortar_count;
    if (['mage','cannon','mortar'].includes(type) && b.aoe_dmg) s.dmg = Math.round(s.dmg * b.aoe_dmg);
    s.hp = Math.round(s.hp * cardMult); s.dmg = Math.round(s.dmg * cardMult); s.speed = +(s.speed * cardMult).toFixed(2); return s;}

const BOT_SETTINGS = {
    easy: { regenIdx: 0, aggro: 0.02, reaction: 0.30, saveReserve: 0, planning: 0.15, upgradeReserve: 220, upgradeChance: 0.20, preferCheap: true },
    normal: { regenIdx: 2, aggro: 0.05, reaction: 0.65, saveReserve: 80, planning: 0.60, upgradeReserve: 80, upgradeChance: 0.70, preferCheap: false },
    hard: { regenIdx: 4, aggro: 0.12, reaction: 0.95, saveReserve: 150, planning: 1.00, upgradeReserve: 30, upgradeChance: 1.00, preferCheap: false }
};

const COLORS = [
    '#ff4757', '#2ed573', '#1e90ff', '#ffa502', '#3742fa',
    '#2f3542', '#8e44ad', '#e84393', '#00d2d3', '#fff200'
];

let rooms = {};
let matchQueue = []; // 1v1 auto-match queue
let matchQueue2v2 = []; // 2v2 auto-match queue

// [SETUP] Chat anti-spam: ต่อ 1 socket ห้ามส่งถี่กว่า CHAT_DELAY_MS
const CHAT_DELAY_MS = 1500;
const _lastChatAt = new Map(); // socket.id -> timestamp ms ล่าสุดที่ส่งแชทสำเร็จ

setInterval(() => {
    for (const roomId in rooms) {
        const room = rooms[roomId];

        // [EDITED] Cleanup logic: ลบห้องถ้าไม่มีคนเชื่อมต่อเลยเกิน 30 วินาที
        const activePlayers = room.players.filter(p => p.connected && !p.isBot).length;
        if (activePlayers === 0) {
            if (!room.emptySince) room.emptySince = Date.now();
            if (Date.now() - room.emptySince > 30000) { // 30 วินาที
                delete rooms[roomId];
                continue;
            }
        } else {
            room.emptySince = null;
        }

        if (room.autoStartTimer && room.status === 'waiting') {
            const timeLeft = Math.ceil((room.autoStartTime - Date.now()) / 1000);
            if (timeLeft <= 0) forceStartGame(roomId);
        }

        if (room.status === 'playing') {
if (!room.startTime) room.startTime = Date.now();
if (!room.energySurge && room.mode !== 'survival' && room.mode !== 'sandbox' && (Date.now() - room.startTime) >= 35000) { room.energySurge = true; io.to(room.id).emit('energy_surge', {}); }
            try {
            if (!room.voting) { // [FIX] pause game logic during buff vote
                try {
                    if (room.mode === 'survival') updateSurvival(room);
                    const _simSteps = (room.mode === 'survival' || room.mode === 'bot') ? (room.simSpeed || 1) : 1;
for (let _ss = 0; _ss < _simSteps; _ss++) updateGame(room);
                } catch(gameErr) {
                    console.error(`[GAME LOOP ERROR] Room ${room.id}:`, gameErr);
                    // ห้าม crash เกม — ข้ามแค่ tick นี้
                }
            }

            if (typeof room.serverTick === 'undefined') room.serverTick = 0;
            room.serverTick++;

            // [PERF v3] Adaptive network rate — 20 TPS normal, 15 TPS when unit count is high (every 3rd tick skip)
            // IMPORTANT: never skip if new units were spawned this tick (so spawn feels instant)
            const totalUnits = room.units.length;
            const heavyLoad = totalUnits > 80;
            const newUnitsThisTick = room._pendingRemoved ? false : false; // check via lastState size
            const hadNewSpawn = room._lastUnitState && room.units.some(u => !room._lastUnitState.has(u.id));
            if (heavyLoad && room.serverTick % 3 === 0 && !hadNewSpawn) {
                room.effects = []; // still need to clear effects
                continue; // skip this network send
            }

            // [PERF] Network send at 20 TPS (every tick since interval is 50ms).
            // Delta compression: track last sent unit state, only send changed units.
            if (!room._lastUnitState) room._lastUnitState = new Map();
            const lastState = room._lastUnitState;

            const now2 = Date.now();
            const unitsFull = []; // units that are new or changed
            const unitsDead = []; // unit ids that disappeared (handled client-side via exist set)

            for (let i = 0; i < room.units.length; i++) {
                const u = room.units[i];
                if (u.dead) continue;
                const rx = Math.round(u.x), ry = Math.round(u.y);
                const action = u.isStunned ? 'stun' : u.action;
                const shield = (u.type === 'mage' && (u.mageShield || u.invincibleTime > now2)) ? 1 : 0;
                const prev = lastState.get(u.id);
                // Always include on first appearance; otherwise only if anything changed
                if (!prev ||
                    prev[3] !== rx || prev[4] !== ry ||
                    prev[5] !== u.hp || prev[6] !== action ||
                    prev[7] !== (u.aimTargetId || null) || prev[9] !== shield ||
                    prev[11] !== (u.isBoss ? 1 : 0) || prev[12] !== (u.isHacked ? 1 : 0)) {
                    const entry = [u.id, u.type, u.side, rx, ry, u.hp, action,
                                   u.aimTargetId || null, u.color, shield, u.owner, u.isBoss ? 1 : 0, u.isHacked ? 1 : 0];
                    unitsFull.push(entry);
                    lastState.set(u.id, entry);
                }
            }

            // Clean up dead units from lastState
            if (room.serverTick % 10 === 0) {
                const liveIds = new Set(room.units.filter(u => !u.dead).map(u => u.id));
                lastState.forEach((_, id) => { if (!liveIds.has(id)) lastState.delete(id); });
            }

            // Pre-count units per side once — avoid O(n) filter inside player forEach
            // ต้องคำนวณก่อน packet เพราะ Survival ใช้ zombiesLeft ใน packet
            const _unitCountPerSide = {};
            // [FIX] Also compute per-player per-type unit count (owner-based)
            const _unitCountPerOwner = {}; // ownerId → { type → count }
            let _zombieCount = 0; // [FIX] count zombies separately (isZombie=true filtered before)
            for (let _ui = 0; _ui < room.units.length; _ui++) {
                const _u = room.units[_ui];
                if (_u.dead) continue;
                if (_u.isZombie) { if (_u.side === 'right' && !_u.isHacked) _zombieCount++; continue; }
                if (_u.type !== 'skeleton' && !_u.isHacked) {
                    _unitCountPerSide[_u.side] = (_unitCountPerSide[_u.side] || 0) + 1;
                    // [FIX] ไม่นับ hacked units ใน per-owner count (isHacked=false แล้วตรงนี้)
                    if (_u.owner && !_u.isHacked) {
                        if (!_unitCountPerOwner[_u.owner]) _unitCountPerOwner[_u.owner] = {};
                        _unitCountPerOwner[_u.owner][_u.type] = (_unitCountPerOwner[_u.owner][_u.type] || 0) + 1;
                    }
                }
            }

            const allProj = room.projectiles;

            // [FIX] ทุก 60 tick (~3 วิ) ส่ง aliveFull — รายชื่อ ID ยูนิตที่มีชีวิตทั้งหมด
            // client ใช้ sync ลบ DOM ศพที่ค้างจาก packet ที่พลาดไป
            const sendAliveFull = (room.serverTick % 60 === 0);
            const aliveFull = sendAliveFull
                ? room.units.filter(u => !u.dead).map(u => u.id)
                : null;

            const packet = {
                b: room.bases,
                u: unitsFull, // overridden per-player below with interest management
                // [PERF] Death-delta — ส่งแค่ ID ที่ตายไปรอบนี้ (เล็กกว่า alive list มาก)
                removed: room._pendingRemoved || [],
                // [FIX] Full alive sync ทุก 3 วิ — ป้องกัน corpse ค้าง
                ...(aliveFull ? { aliveFull } : {}),
                // [PERF] Cap projectiles ที่ส่ง client — ถ้าเยอะมาก ส่งเฉพาะ MAX_PROJECTILES ลูกล่าสุด
                proj: (allProj.length > MAX_PROJECTILES
                    ? allProj.slice(allProj.length - MAX_PROJECTILES)
                    : allProj).map(p => [Math.round(p.x), Math.round(p.y), p.type]),
                // [PERF v3] Adaptive effects cap — reduce when many units to lower network payload
                fx: (() => {
                    const cap = totalUnits > 60 ? MAX_EFFECTS_HEAVY : MAX_EFFECTS;
                    // Priority: sprite effects first, dmg second, aoe/heal last
                    const pri = e => e.type === 'die' || e.type === 'necro_summon' || e.type === 'tank_impact' ? 0
                                   : e.type === 'dmg' || e.type === 'melee_slash' || e.type === 'bow_hit' ? 1 : 2;
                    const src = room.effects.length > cap
                        ? room.effects.slice().sort((a,b) => pri(a)-pri(b)).slice(0, cap)
                        : room.effects;
                    // Deduplicate AOE visual effects only (not melee/bow which should all show)
                    const _fxSeen = new Set();
                    const deduped = src.filter(e => {
                        // เหล่านี้ควรแสดงทุกตัว — ห้าม dedup
                        if (e.type === 'dmg' || e.type === 'text' || e.type === 'heal') return true;
                        if (e.type === 'melee_slash' || e.type === 'bow_hit') return true;
                        if (e.type === 'die' || e.type === 'assassin_smoke' || e.type === 'assassin_blink') return true;
                        // die: dedup ใน cell 80px — ป้องกัน wave spawn หลายตัวตายพร้อมกัน spike
                        const cellSz = (e.type === 'die') ? 7 : 6; // 128px for die, 64px for others
                        const k = e.type + '|' + (e.t||'') + '|' + ((e.x|0)>>cellSz) + '|' + ((e.y|0)>>cellSz);
                        if (_fxSeen.has(k)) return false;
                        _fxSeen.add(k); return true;
                    });
                    // Round x/y to int to shrink JSON payload
                    return deduped.map(e => {
                        if (e.x === undefined) return e;
                        const c = Object.assign({}, e);
                        c.x = e.x | 0;
                        c.y = e.y | 0;
                        return c;
                    });
                })()
            };

            // Survival: add wave info to packet
            if (room.mode === 'survival') {
                packet.wave = room.wave;
                packet.zombiesLeft = _zombieCount;
                packet.nextWaveSec = room.nextWaveTime ? Math.max(0, Math.ceil(room.nextWaveTime / 1000)) : 0;
                // [v4] Wave time limit countdown — also send max so client can show correct % bar
                packet.waveDeadlineSec = room.waveTimeRemaining ? Math.max(0, Math.ceil(room.waveTimeRemaining / 1000)) : 0;
                packet.waveDeadlineMax = room.waveDeadlineMax || 60; // duration in seconds at wave start
                const isBossWave = (room.wave % 10 === 0 && room.wave > 0);
                const isJesterWave = (room.wave % 20 === 0 && room.wave > 0);
                packet.isBossWave = isBossWave || isJesterWave;
packet.cardLevels = room.players.map(p => ({ id: p.id, cardLevels: p.cardLevels || {} }));
packet.loadouts = room.players.map(p => ({ id: p.id, loadout: p.loadout || null }));
packet.simSpeed = room.simSpeed || 1;
            }
            if (room.mode === 'bot') {
packet.simSpeed = room.simSpeed || 1;
            }

            room.players.forEach(player => {
                if (player.isBot || !player.connected) return;
                const ab = room.activeBuffs || {};
                packet.myEng = Math.floor(player.energy);
                packet.sideUnitCount = _unitCountPerSide[player.side] || 0;
                packet.maxSideUnits = MAX_PLAYER_UNITS_PER_SIDE;
                packet.myLvl = player.energyLevel;
                packet.myMaxEng = (MAX_ENERGY_LEVELS[player.energyLevel] || 1500) + (ab.max_energy || 0);
                // [FIX] Send per-player unit counts so client shows own units only (not all side)
                packet.myUnitCounts = _unitCountPerOwner[player.id] || {};

                // ── ส่ง unitsFull ให้ทุก player (map เล็ก 1600×900 เห็นทั้งหมดอยู่แล้ว) ──
                packet.u = unitsFull;

                // [FIXED] Send REMAINING time instead of absolute timestamp to handle clock desync
                const now = Date.now();
                const remCds = {};
                if (player.cooldowns) {
                    for (const k in player.cooldowns) {
                        const left = player.cooldowns[k] - now;
                        if (left > 0) remCds[k] = left;
                    }
                }
                packet.myCds = remCds;

                // Send effective costs so client shows buffed prices
                if (Object.keys(ab).length > 0) {
                    const costs = {};
                    const limits = {};
                    Object.keys(SPECS).forEach(type => {
                        if (type === 'skeleton') return;
                        let c = SPECS[type].cost;
                        if (ab.cost_down) c = Math.round(c * ab.cost_down);
                        if (type === 'sword' && ab.cost_sword) c = Math.round(c * ab.cost_sword);
                        if (['bow','mage','sniper','freeze','exclusioner'].includes(type) && ab.cost_ranged) c = Math.round(c * ab.cost_ranged);
                        costs[type] = c;
                        // Effective limits
                        let lim = SPECS[type].limit || 20;
                        if (ab.limit_up) lim += ab.limit_up;
                        if (ab.double_limit) lim *= 2;
                        limits[type] = lim;
                    });
                    packet.costs = costs;
                    packet.limits = limits;
                }

                io.to(player.id).emit('world_update', packet);
            });
            room.effects = [];
            room._pendingRemoved = []; // [PERF] reset death-delta after sending
            } catch(err) {
                console.error(`[GAME ERROR] Room ${room.id}:`, err);
            }
        }
    }
}, 50);

// ─── RUNTIME BUFF HELPERS ────────────────────────────────────────────────────
function effectiveDmg(u, room) {
    // [FIX] ซอมบี้ไม่รับบัพผู้เล่น — ใช้ค่า base เท่านั้น
    if (u.isZombie) return u.dmg || (SPECS[u.type] ? SPECS[u.type].dmg : 0);
    const b = room.activeBuffs || {};
    // [FIX] ใช้ u.dmg เป็นฐาน (รวม card-upgrade multiplier ที่คูณไว้ตอน spawn แล้ว)
    // เดิมดึงจาก SPECS[u.type].dmg ตรง ๆ ทำให้การอัปเกรดการ์ดไม่ส่งผลต่อดาเมจจริงในการต่อสู้
    const baseDmg = (u.dmg != null) ? u.dmg : (SPECS[u.type] ? SPECS[u.type].dmg : 0);
    let dmg = baseDmg;
    if (b.all_dmg)        dmg *= b.all_dmg;
    // Per-type dmg — explicit keys (some don't follow type+'_dmg' pattern)
    if (u.type === 'sword'       && b.sword_dmg)    dmg *= b.sword_dmg;
    if (u.type === 'bow'         && b.bow_dmg)      dmg *= b.bow_dmg;
    if (u.type === 'mage'        && b.mage_dmg)     dmg *= b.mage_dmg;
    if (u.type === 'sniper'      && b.sniper_dmg)   dmg *= b.sniper_dmg;
    if (u.type === 'cannon'      && b.cannon_dmg)   dmg *= b.cannon_dmg;
    if (u.type === 'assassin'    && b.assassin_dmg) dmg *= b.assassin_dmg;
    if (u.type === 'pyro'        && b.pyro_dmg)     dmg *= b.pyro_dmg;
    if (u.type === 'freeze'      && b.freeze_dmg)   dmg *= b.freeze_dmg;
    if (u.type === 'exclusioner' && b.excl_dmg)     dmg *= b.excl_dmg;  // key is excl_dmg not exclusioner_dmg
    if (u.type === 'tank'        && b.tank_dmg)     dmg *= b.tank_dmg;
    // AOE types also benefit from aoe_dmg
    if (['mage','cannon','pyro','mortar'].includes(u.type) && b.aoe_dmg) dmg *= b.aoe_dmg;
    if (u.type === 'mortar'      && b.mortar_dmg)   dmg *= b.mortar_dmg;
    return Math.round(dmg);
}

function effectiveAtkRate(u, room) {
    // [FIX] ซอมบี้ไม่รับบัพผู้เล่น — ใช้ค่า base เท่านั้น
    if (u.isZombie) return u.atkRate || (SPECS[u.type] ? SPECS[u.type].atkRate : 1000);
    const b = room.activeBuffs || {};
    // [FIX] ใช้ u.atkRate เป็นฐาน (รวม card-upgrade multiplier ตอน spawn แล้ว)
    const baseRate = (u.atkRate != null) ? u.atkRate : (SPECS[u.type] ? SPECS[u.type].atkRate : 1000);
    let rate = baseRate;
    if (b.all_atkrate)                               rate *= b.all_atkrate;
    if (u.type === 'sword'       && b.sword_rate)    rate *= b.sword_rate;
    if (u.type === 'bow'         && b.bow_rate)      rate *= b.bow_rate;
    if (u.type === 'sniper'      && b.sniper_rate)   rate *= b.sniper_rate;
    if (u.type === 'mage'        && b.mage_rate)     rate *= b.mage_rate;
    if (u.type === 'healer'      && b.healer_rate)   rate *= b.healer_rate;
    if (u.type === 'freeze'      && b.freeze_rate)   rate *= b.freeze_rate;
    if (u.type === 'necromancer' && b.necro_summon)  rate *= b.necro_summon;
    // [NEW] Warlock aura: nearby allies get +25% attack speed (lower atkRate = faster)
    if (u.warlockAura && u.warlockAura > Date.now()) rate *= 0.75;
    return Math.round(rate);
}

function effectiveRange(u, room) {
    // [FIX] ซอมบี้ไม่รับบัพผู้เล่น — ใช้ค่า base เท่านั้น
    if (u.isZombie) return u.range || (SPECS[u.type] ? SPECS[u.type].range : 50);
    const b = room.activeBuffs || {};
    // [FIX] ใช้ u.range เป็นฐาน (รวม card-upgrade multiplier ตอน spawn แล้ว)
    const baseRange = (u.range != null) ? u.range : (SPECS[u.type] ? SPECS[u.type].range : 50);
    let range = baseRange;
    if (b.all_range)                               range *= b.all_range;
    if (u.type === 'pyro'   && b.pyro_range)       range *= b.pyro_range;
    if (u.type === 'healer' && b.healer_range)     range *= b.healer_range;
    return Math.round(range);
}

function effectiveSpeed(u, room) {
    // [FIX] ซอมบี้ไม่รับบัพผู้เล่น — ใช้ค่า base เท่านั้น
    if (u.isZombie) return u.speed || (SPECS[u.type] ? SPECS[u.type].speed : 2);
    const b = room.activeBuffs || {};
    // [FIX] ใช้ u.speed เป็นฐาน (รวม card-upgrade multiplier ตอน spawn แล้ว)
    const baseSpeed = (u.speed != null) ? u.speed : (SPECS[u.type] ? SPECS[u.type].speed : 2);
    let spd = baseSpeed;
    if (b.all_speed)                             spd *= b.all_speed;
    if (u.type === 'tank'   && b.tank_speed)     spd *= b.tank_speed;
    return +spd.toFixed(2);
}

function effectiveLimit(type, room) {
    const b = room.activeBuffs || {};
    let lim = SPECS[type] ? (SPECS[type].limit || 20) : 20;
    if (b.limit_up)    lim += b.limit_up;
    return lim;
}
// ─────────────────────────────────────────────────────────────────────────────

// ─── [PERF] SPATIAL GRID — ลดการคำนวณ O(N²) เหลือ ~O(N) ──────────────────
// แบ่งแผนที่เป็นช่องตาราง 100×100px แต่ละยูนิตเช็คเฉพาะช่องข้างเคียง
const GRID_CELL = 100;
// ── Spatial Grid v2: plain object (faster than Map for integer keys in V8) ──
// Pool cell arrays to avoid GC — reuse across ticks
const _gridCellPool = [];
let   _gridCellPoolIdx = 0;
let   _lastGridCells = [];

function _getCellArr() {
    if (_gridCellPool.length > _gridCellPoolIdx) {
        const arr = _gridCellPool[_gridCellPoolIdx++];
        arr.length = 0;
        return arr;
    }
    const arr = [];
    _gridCellPool.push(arr);
    _gridCellPoolIdx++;
    return arr;
}

function buildSpatialGrid(units) {
    // Reset cell pool for this tick
    _gridCellPoolIdx = 0;
    _lastGridCells = [];
    const grid = Object.create(null); // no prototype — pure hash object, faster property access
    for (let i = 0; i < units.length; i++) {
        const u = units[i];
        if (u.dead) continue;
        const key = (Math.floor(u.x / GRID_CELL) * 1000 + Math.floor(u.y / GRID_CELL)) | 0;
        let cell = grid[key];
        if (!cell) {
            cell = _getCellArr();
            grid[key] = cell;
            _lastGridCells.push(cell);
        }
        cell.push(u);
    }
    return grid;
}

function queryGrid(grid, x, y, range) {
    const result = [];
    const r = range + GRID_CELL;
    const minCX = Math.floor((x - r) / GRID_CELL);
    const maxCX = Math.floor((x + r) / GRID_CELL);
    const minCY = Math.floor((y - r) / GRID_CELL);
    const maxCY = Math.floor((y + r) / GRID_CELL);
    for (let cx = minCX; cx <= maxCX; cx++) {
        for (let cy = minCY; cy <= maxCY; cy++) {
            const cell = grid[(cx * 1000 + cy) | 0];
            if (cell) for (let i = 0; i < cell.length; i++) result.push(cell[i]);
        }
    }
    return result;
}
// ─────────────────────────────────────────────────────────────────────────────

function distPointToSegment(px, py, ax, ay, bx, by) {
    const dx = bx - ax, dy = by - ay;
    const lenSq = dx*dx + dy*dy;
    if (lenSq === 0) return Math.hypot(px-ax, py-ay);
    const t = Math.max(0, Math.min(1, ((px-ax)*dx + (py-ay)*dy) / lenSq));
    return Math.hypot(px - (ax + t*dx), py - (ay + t*dy));
}

function applyDamage(room, unit, dmg, sourceX, sourceY, sourceType) {
    if (unit.dead) return;
    const now = Date.now();

    if (unit.type === 'mage') {
        if (unit.invincibleTime && now < unit.invincibleTime) return;
        if (unit.mageShield) {
            unit.mageShield = false;
            unit.invincibleTime = now + 1000;
            room.effects.push({ type: 'text', x: unit.x, y: unit.y, val: 'BLOCK', color: '#fff' });
            room.effects.push({ type: 'aoe', x: unit.x, y: unit.y, r: 75, t: 'mage_blast', s: unit.side });
            room.effects.push({ type: 'mage_shield', x: unit.x, y: unit.y, s: unit.side });
            // [PERF] Use spatial grid for mage shield blast
            const mageBlastGrid = buildSpatialGrid(room.units);
            const mageBlastCands = queryGrid(mageBlastGrid, unit.x, unit.y, 75 + GRID_CELL);
            for (let mbi = 0; mbi < mageBlastCands.length; mbi++) {
                const e = mageBlastCands[mbi];
                if (e.side !== unit.side && !e.dead) {
                    const dist = Math.hypot(unit.x - e.x, unit.y - e.y);
                    if (dist <= 75) {
                        e.stunEndTime = now + 1000;
                        e.action = 'stun';
                        const angle = Math.atan2(e.y - unit.y, e.x - unit.x);
                        e.x += Math.cos(angle) * 20; e.y += Math.sin(angle) * 20;
                    }
                }
            }
            return;
        }
    }
    unit.hp -= dmg;
    // Apply dmg_reduce buff (survival only, protects player units)
    if (unit.side === 'left' && room.activeBuffs && room.activeBuffs.dmg_reduce) {
        unit.hp += dmg; // reverse
        unit.hp -= Math.round(dmg * room.activeBuffs.dmg_reduce);
    }
    room.effects.push({ type: 'dmg', x: unit.x, y: unit.y, val: dmg });
    if (unit.hp <= 0) {
        // ── Hacker conversion — tagged unit joins hacker's side instead of dying ──
        if (unit._hackedBy && unit._hackedSide !== undefined && unit.type !== 'hacker' && !unit.isBoss && !unit.isHacked) { // [FIX] isHacked แล้วแปลงไม่ได้อีก
            const maxHp = (SPECS[unit.type] && SPECS[unit.type].hp) || unit.maxHp || 50;
            unit.side    = unit._hackedSide;
            unit.owner   = unit._hackedOwner || null;
            unit.color   = '#000000';    // converted unit → BLACK
            unit.isHacked = true;         // flag for renderer glow
            unit._hackedExpireAt = now + 30_000; // [NERF] ตายใน 30 วิ
            unit._hackedByUnit   = unit._hackedBy; // เก็บ ID hacker ที่แฮก
            unit.hp      = Math.ceil(maxHp * 0.1);  // [NERF] แฮกได้แค่ 10% HP
            unit.maxHp   = maxHp;
            unit._hackedBy = null; unit._hackedSide = null;
            unit._hackedOwner = null; unit._hackedColor = null;
            unit.action  = 'idle'; unit.target = null;
            // 01 particle burst effect
            room.effects.push({ type: 'hacked', x: unit.x, y: unit.y });
            return; // do NOT mark dead
        }
        unit.dead = true;
    }

    // Freeze stack mechanic
    if (sourceType === 'freeze' && !unit.dead) {
        const now = Date.now();
        unit.freezeStacks = (unit.freezeStacks || 0) + 1;
        const freezeDur = 3000 + (room.activeBuffs && room.activeBuffs.freeze_dur ? room.activeBuffs.freeze_dur : 0);
        const stacksNeeded = 3;
        if (unit.freezeStacks >= stacksNeeded) {
            unit.stunEndTime = now + freezeDur;
            unit.action = 'stun';
            unit.freezeStacks = 0;
            room.effects.push({ type: 'text', x: unit.x, y: unit.y - 20, val: '❄️FROZEN!', color: '#88ddff' });
            room.effects.push({ type: 'aoe', x: unit.x, y: unit.y, r: 40, t: 'freeze', s: unit.side });
        }
    }
}

// ─── Base Hit Effects — เล่น effect เหมือนตียูนิตปกติ ──────────────────────────
// เรียกทุกครั้งที่ unit/projectile ทำดาเมจฐาน
function baseHitEffects(room, unitType, bx, by, side) {
    switch (unitType) {
        // Melee — slash animation
        case 'sword': case 'tank': case 'skeleton':
            room.effects.push({ type: 'melee_slash', x: bx, y: by, s: side, ax: bx, ay: by });
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 40, t: 'impact', s: side });
            break;
        // Assassin — smoke + blink
        case 'assassin':
            room.effects.push({ type: 'melee_slash', x: bx, y: by, s: side, ax: bx, ay: by });
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 55, t: 'assassin', s: side });
            break;
        // Pyro — fire AOE
        case 'pyro':
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 50, t: 'pyro', s: side });
            break;
        // Bow — arrow hit
        case 'bow':
            room.effects.push({ type: 'bow_hit', x: bx, y: by, s: side });
            break;
        // Mage — magic explosion
        case 'mage':
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 45, t: 'mage', s: side });
            break;
        // Cannon — big explosion
        case 'cannon':
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 75, t: 'cannon', s: side });
            break;
        // Sniper — impact
        case 'sniper':
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 30, t: 'impact', s: side });
            break;
        // Freeze — ice burst
        case 'freeze':
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 40, t: 'freeze', s: side });
            break;
        // Exclusioner — slash
        case 'exclusioner':
            room.effects.push({ type: 'melee_slash', x: bx, y: by, s: side, ax: bx, ay: by });
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 40, t: 'impact', s: side });
            break;
        // Mortar — big blast
        case 'mortar':
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 55, t: 'mortar', s: side });
            break;
        // Cuscher — blue blast
        case 'cuscher':
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 35, t: 'cuscher', s: side });
            break;
        // Warlock — shock
        case 'warlock':
            room.effects.push({ type: 'warlock_shock', x: bx, y: by, s: side });
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 25, t: 'warlock', s: side });
            break;
        // Necromancer melee fallback
        case 'necromancer':
            room.effects.push({ type: 'melee_slash', x: bx, y: by, s: side, ax: bx, ay: by });
            break;
        default:
            room.effects.push({ type: 'aoe', x: bx, y: by, r: 35, t: 'impact', s: side });
    }
}

function updateGame(room) {
    const now = Date.now();
    const b = room.activeBuffs || {};

    // ── Unit ID Map — O(1) lookup replaces O(n) .find(e=>e.id===...) ──────────
    if (!room._unitMap) room._unitMap = new Map();
    const unitMap = room._unitMap;
    unitMap.clear();
    for (let _mi = 0; _mi < room.units.length; _mi++) {
        const _mu = room.units[_mi];
        if (!_mu.dead) unitMap.set(_mu.id, _mu);
    }

    room.players.forEach(p => {
        let maxEnergy = MAX_ENERGY_LEVELS[p.energyLevel] || MAX_ENERGY_LEVELS[MAX_ENERGY_LEVELS.length - 1];
        if (b.max_energy) maxEnergy += b.max_energy;
        if (p.energy < maxEnergy) {
            let rIndex = p.energyLevel;
            if (p.isBot) rIndex = BOT_SETTINGS[room.difficulty].regenIdx;
            let rate = REGEN_RATES[Math.min(rIndex, REGEN_RATES.length - 1)];
            if (b.regen_up) rate *= b.regen_up;
            // [v6] Solo bonus regen: 1P → +30%, gradual taper ถึง 4P+ = ปกติ
            if (room.mode === 'survival') {
                const humanCount = room.players.filter(px => !px.isBot && px.connected).length;
                if (humanCount <= 1) rate *= 1.30;
                else if (humanCount === 2) rate *= 1.15;
                else if (humanCount === 3) rate *= 1.07;
            }
            // triple_regen overrides double_regen (pick the highest multiplier active)
            if (room.tripleRegenUntil && now < room.tripleRegenUntil) rate *= 3;
            else if (room.doubleRegenUntil && now < room.doubleRegenUntil) rate *= 2;
if (room.energySurge) rate *= 2;
            p.energy += rate;
            if (p.energy > maxEnergy) p.energy = maxEnergy;
        }
        if (p.isBot || p.isAuto) runBotLogic(room, p);
    });

    // [PERF] Death-delta
    if (!room._pendingRemoved) room._pendingRemoved = [];
    // Time-slice counter — used for AI skipping below
    room._gameTick = ((room._gameTick || 0) + 1);
    const _sliceTick = room._gameTick;

    for (let i = room.units.length - 1; i >= 0; i--) {
        if (room.units[i].dead) {
            room.effects.push({ type: 'die', x: room.units[i].x, y: room.units[i].y, s: room.units[i].side });
            room._pendingRemoved.push(room.units[i].id);
            room.units.splice(i, 1);
        }
    }

    // [PERF] สร้าง Spatial Grid ครั้งเดียวต่อ tick สำหรับ query ทุกจุด
    const grid = buildSpatialGrid(room.units);

    // [PERF] Pre-build sniper aimed target Set — ใช้แทน room.units.some() ใน loop → O(N) ครั้งเดียว
    const _sniperAimedTargets = new Set();
    for (let _si = 0; _si < room.units.length; _si++) {
        const _su = room.units[_si];
        if (_su.type === 'sniper' && _su.aiming && _su.aimTargetId) _sniperAimedTargets.add(_su.aimTargetId);
    }

    // [PERF] Pre-build skeleton count per necromancer owner — ใช้แทน loop O(N²) ใน necromancer
    const _skelCountByOwner = new Map();
    for (let _ki = 0; _ki < room.units.length; _ki++) {
        const _ku = room.units[_ki];
        if (_ku.type === 'skeleton' && !_ku.dead && _ku.owner) {
            _skelCountByOwner.set(_ku.owner, (_skelCountByOwner.get(_ku.owner) || 0) + 1);
        }
    }

    for (let _ui = 0, _ul = room.units.length; _ui < _ul; _ui++) { const u = room.units[_ui];
        if (u.stunEndTime && now < u.stunEndTime) { u.isStunned = true; u.action = 'stun'; continue; } else { u.isStunned = false; }

        // Hacked unit expiry — ตายหลัง 30 วิ (hacker ไม่ตายตาม)
        if (u.isHacked && u._hackedExpireAt && now >= u._hackedExpireAt) {
            u.dead = true;
            room.effects.push({ type: 'die', x: u.x, y: u.y, s: u.side });
            room.effects.push({ type: 'text', x: u.x, y: u.y - 30, val: '💀EXPIRED', color: '#ff4444' });
            continue;
        }

        // Freeze stack decay (1 stack per 2.5s of not being hit)
        if (u.freezeStacks && u.freezeStacks > 0) {
            if (!u.lastFreezeDecayTime) u.lastFreezeDecayTime = now;
            if (now - u.lastFreezeDecayTime > 2500) {
                u.freezeStacks = Math.max(0, u.freezeStacks - 1);
                u.lastFreezeDecayTime = now;
            }
        }

        // [NEW] Burn DoT tick — 1 tick per second for 3s
        if (u.burnUntil && now < u.burnUntil && u.burnDmg > 0) {
            if (!u.lastBurnTick) u.lastBurnTick = now;
            if (now - u.lastBurnTick >= 1000) {
                u.lastBurnTick = now;
                applyDamage(room, u, u.burnDmg, u.x, u.y);
                room.effects.push({ type: 'aoe', x: u.x, y: u.y, r: 18, t: 'pyro', s: u.side });
            }
        } else if (u.burnUntil && now >= u.burnUntil) {
            u.burnUntil = 0; u.burnDmg = 0;
        }

        // Boss: periodically summon minion zombies
        if (u.isBoss && !u.dead) {
            if (!u.lastSummon) u.lastSummon = now;
            if (now - u.lastSummon > 7000) {
                u.lastSummon = now;
                spawnBossMinions(room, u, now);
            }
        }

        // [NEW] Jester: throws buff boxes to zombie side (one-time each, non-stackable)
        if (u.isJester && !u.dead) {
            const JESTER_BOX_CD = 8000;
            if (!u.jesterBoxesCast) u.jesterBoxesCast = { armor: false, damage: false, speed: false };
            const buffTypes = ['armor', 'damage', 'speed'];
            const unclaimed = buffTypes.filter(b => !u.jesterBoxesCast[b] && !(room.zombieBuffs && room.zombieBuffs[b]));
            if (unclaimed.length > 0 && now - (u.jesterBoxCd || 0) > JESTER_BOX_CD) {
                u.jesterBoxCd = now;
                const pick = unclaimed[Math.floor(Math.random() * unclaimed.length)];
                u.jesterBoxesCast[pick] = true;
                applyZombieJesterBuff(room, pick);
                const labels = { armor: '🛡️+50%HP', damage: '⚔️+50%DMG', speed: '💨+50%SPD' };
                room.effects.push({ type: 'text', x: u.x, y: u.y - 50, val: `🎁${labels[pick]}`, color: '#ff88ff' });
                room.effects.push({ type: 'aoe', x: u.x, y: u.y, r: 80, t: 'impact', s: u.side });
            }
        }

        if (u.type === 'tank' && u.charging) {
            u.action = 'walk';
            const tankChargeSpeed = u.chargeSpeed || SPECS.tank.chargeSpeed;
            const tankImpactR = u.impactRadius || SPECS.tank.impactRadius;

            // [v4] หา target ที่ใกล้ที่สุดเพื่อ lock และพุ่งตรงใส่
            // [FIX] เคลียร์ chargeTargetId ถ้า target กลายเป็นฝั่งเดียวกัน (ถูกแฮก)
            if (u.chargeTargetId) {
                const _lockedTgt = unitMap.get(u.chargeTargetId);
                if (!_lockedTgt || _lockedTgt.dead || _lockedTgt.side === u.side) {
                    u.chargeTargetId = null;
                }
            }
            if (!u.chargeTargetId) {
                let nearest = null; let nearestDist = 9999;
                const chargeLookCands = queryGrid(grid, u.x, u.y, 400 + GRID_CELL);
                for (let _cli = 0; _cli < chargeLookCands.length; _cli++) {
                    const _ce = chargeLookCands[_cli];
                    if (_ce.side !== u.side && !_ce.dead) {
                        const _cd = Math.hypot(u.x - _ce.x, u.y - _ce.y);
                        if (_cd < nearestDist) { nearestDist = _cd; nearest = _ce; }
                    }
                }
                if (nearest) u.chargeTargetId = nearest.id;
            }

            // ตรวจชนศัตรูในรัศมี
            const tankCollisionCands = queryGrid(grid, u.x, u.y, (u.size || 36) + 40);
            let enemyHit = null;
            for (let _tci = 0; _tci < tankCollisionCands.length; _tci++) {
                const _te = tankCollisionCands[_tci];
                if (_te.side !== u.side && !_te.dead && Math.hypot(u.x - _te.x, u.y - _te.y) < (u.size + _te.size)) { enemyHit = _te; break; }
            }
            const enemyBaseX = u.side === 'left' ? WORLD_W - 100 : 100;
            const distToBase = Math.abs(u.x - enemyBaseX);

            if (enemyHit || distToBase <= SPECS.tank.range) {
                // ชนแล้ว — AoE impact
                u.charging = false;
                u.chargeTargetId = null;
                const tankDmg = effectiveDmg(u, room);
                // Compute angle toward enemy (or base) for directional impact effect
                const _impactTarget = enemyHit || { x: enemyBaseX, y: WORLD_H/2 };
                const _impactAngle = Math.atan2(_impactTarget.y - u.y, _impactTarget.x - u.x) * 180 / Math.PI;
                room.effects.push({ type: 'aoe', x: u.x, y: u.y, r: tankImpactR, t: 'impact', s: u.side });
                room.effects.push({ type: 'tank_impact', x: u.x, y: u.y, s: u.side, angleDeg: _impactAngle });
                room.effects.push({ type: 'tank_impact_effect', x: u.x, y: u.y, s: u.side, angleDeg: _impactAngle });
                const tankCands = queryGrid(grid, u.x, u.y, tankImpactR);
                tankCands.forEach(e => {
                    if (e.side !== u.side && !e.dead) {
                        const dist = Math.hypot(u.x - e.x, u.y - e.y);
                        if (dist <= tankImpactR) {
                            applyDamage(room, e, tankDmg, u.x, u.y);
                            e.stunEndTime = now + SPECS.tank.stunDur; e.action = 'stun';
                            const angle = Math.atan2(e.y - u.y, e.x - u.x);
                            e.x += Math.cos(angle) * SPECS.tank.knockback; e.y += Math.sin(angle) * SPECS.tank.knockback;
                            if (e.y < 50) e.y = 50; if (e.y > WORLD_H - 50) e.y = WORLD_H - 50;
                        }
                    }
                });
            } else {
                // [v4] พุ่งตรงใส่ target — ถ้า target ตายแล้วหรือกลายเป็นฝั่งเดียวกัน (ถูกแฮก) ให้หา target ใหม่
                let chargeTarget = u.chargeTargetId ? unitMap.get(u.chargeTargetId) : null;
                if (!chargeTarget || chargeTarget.dead || chargeTarget.side === u.side) {
                    u.chargeTargetId = null;
                    chargeTarget = null;
                    // หา target ใหม่ทันที
                    let nd = 9999;
                    const reTargetCands = queryGrid(grid, u.x, u.y, 400 + GRID_CELL);
                    for (let _rti = 0; _rti < reTargetCands.length; _rti++) {
                        const _re = reTargetCands[_rti];
                        if (_re.side !== u.side && !_re.dead) {
                            const _rd = Math.hypot(u.x - _re.x, u.y - _re.y);
                            if (_rd < nd) { nd = _rd; chargeTarget = _re; }
                        }
                    }
                    if (chargeTarget) u.chargeTargetId = chargeTarget.id;
                }

                if (chargeTarget) {
                    // พุ่งตรงใส่เป้าหมาย — เลี้ยวได้นิดหน่อย (steering factor 0.25)
                    const dx = chargeTarget.x - u.x;
                    const dy = chargeTarget.y - u.y;
                    const ang = Math.atan2(dy, dx);
                    // เก็บทิศทางปัจจุบัน แล้ว lerp เล็กน้อยเพื่อให้เลี้ยวดูสมจริง
                    const STEER = 0.25; // 0=เลี้ยวเต็ม, 1=ตรงแน่ว
                    if (!u.chargeAngle) u.chargeAngle = ang;
                    const dAngle = ang - u.chargeAngle;
                    // normalize angle diff to [-π, π]
                    const normDA = ((dAngle + Math.PI * 3) % (Math.PI * 2)) - Math.PI;
                    u.chargeAngle += normDA * (1 - STEER);
                    u.x += Math.cos(u.chargeAngle) * tankChargeSpeed;
                    u.y += Math.sin(u.chargeAngle) * tankChargeSpeed;
                } else {
                    // ไม่มีเป้า — พุ่งตรงไปข้างหน้า
                    u.chargeAngle = null;
                    const dir = u.side === 'left' ? 1 : -1;
                    u.x += dir * tankChargeSpeed;
                    const mid = WORLD_H / 2;
                    if (u.y < mid - 50) u.y += 0.5; if (u.y > mid + 50) u.y -= 0.5;
                }
                // clamp
                u.x = Math.max(50, Math.min(WORLD_W - 50, u.x));
                u.y = Math.max(50, Math.min(WORLD_H - 50, u.y));
                continue;
            }
        }

        if (u.type === 'sniper') {
            const enemyBaseX = u.side === 'left' ? WORLD_W - 100 : 100;
            const distToBase = Math.abs(u.x - enemyBaseX);

            if (u.aiming) {
                u.action = 'idle';
                let targetExists = false;
                if (u.aimTargetType === 'base') { if (room.bases[u.side === 'left' ? 'right' : 'left'] > 0) targetExists = true; }
                else {
                    const foundTarget = unitMap.get(u.aimTargetId);
                    // [FIX] ยกเลิก aim ถ้า target กลายเป็นฝั่งเดียวกัน (ถูกแฮก)
                    if (foundTarget && foundTarget.side !== u.side) {
                        targetExists = true;
                        u.aimTargetX = foundTarget.x; u.aimTargetY = foundTarget.y;
                    }
                }

                if (!targetExists) { u.aiming = false; u.aimTargetId = null; continue; }

                // Sniper Retarget Logic: prioritize closer targets OR targets not being aimed at by other snipers
                let potentialBetter = null; let midDist = 999;
                const sniperRetargetCands = queryGrid(grid, u.x, u.y, SPECS.sniper.range + GRID_CELL);
                for (let sri = 0; sri < sniperRetargetCands.length; sri++) {
                    const o = sniperRetargetCands[sri];
                    if (o.side !== u.side && !o.dead) {
                        const dist = Math.hypot(u.x - o.x, u.y - o.y);
                        if (dist < midDist && dist <= SPECS.sniper.range) {
                            const alreadyAimed = _sniperAimedTargets.has(o.id) && u.aimTargetId !== o.id;
                            if (!alreadyAimed) { midDist = dist; potentialBetter = o; }
                        }
                    }
                }

                if (potentialBetter && potentialBetter.id !== u.aimTargetId) {
                    const currentTarget = unitMap.get(u.aimTargetId);
                    const currentDist = currentTarget ? Math.hypot(u.x - currentTarget.x, u.y - currentTarget.y) : 9999;

                    // Switch if new one is way closer OR current target is already being aimed at by someone else
                    const currentAlreadyAimed = _sniperAimedTargets.has(u.aimTargetId) && u.aimTargetId !== u.id;

                    if (midDist < currentDist - 40 || currentAlreadyAimed) {
                        u.aimTargetId = potentialBetter.id; u.aimTargetType = 'unit'; u.aimStartTime = now;
                    }
                }

                if (now - u.aimStartTime >= SPECS.sniper.aimTime) {
                    u.lastAttack = now; u.aiming = false;
                    if (u.aimTargetType === 'base') { spawnProjectile(room, u, { id: null, x: enemyBaseX, y: WORLD_H / 2, dead: false }); }
                    else { const targetUnit = unitMap.get(u.aimTargetId); if (targetUnit) { spawnProjectile(room, u, targetUnit); } }
                    u.aimTargetId = null;
                }
                continue;
            }
            if (now - u.lastAttack < effectiveAtkRate(u, room)) { u.action = 'idle'; continue; }
            let potentialTarget = null; let minDist = 999;
            const sniperRange = effectiveRange(u, room);
            const sniperCands = queryGrid(grid, u.x, u.y, sniperRange + GRID_CELL);
            for (let sci = 0; sci < sniperCands.length; sci++) {
                const o = sniperCands[sci];
                if (o.side !== u.side && !o.dead) {
                    const dist = Math.hypot(u.x - o.x, u.y - o.y);
                    if (dist < minDist && dist <= sniperRange) { minDist = dist; potentialTarget = o; }
                }
            }
            if (potentialTarget) {
                u.aiming = true; u.aimStartTime = now; u.aimTargetId = potentialTarget.id; u.aimTargetType = 'unit'; u.action = 'idle';
                u.aimTargetX = potentialTarget.x; u.aimTargetY = potentialTarget.y;
            }
            else if (distToBase <= sniperRange) { u.aiming = true; u.aimStartTime = now; u.aimTargetId = 'base_' + (u.side === 'left' ? 'right' : 'left'); u.aimTargetType = 'base'; u.action = 'idle'; }
            else {
                u.x += (u.side === 'left' ? 1 : -1) * u.speed; u.action = 'walk';
                const mid = WORLD_H / 2; if (u.y < mid - 100) u.y += 0.5; if (u.y > mid + 100) u.y -= 0.5;
            }
            continue;
        }

        u.action = 'idle';

        if (u.type === 'healer') {
            const healRadius = effectiveRange(u, room);
            const healSpd = effectiveSpeed(u, room);

            // [FIX] Retreat when enemies are too close — healer can't fight back
            const HEALER_SAFE_DIST = 140;
            const healerThreatCands = queryGrid(grid, u.x, u.y, HEALER_SAFE_DIST + GRID_CELL);
            let closestThreat = null; let closestThreatDist = 9999;
            for (let _hti = 0; _hti < healerThreatCands.length; _hti++) {
                const _ht = healerThreatCands[_hti];
                if (_ht.side !== u.side && !_ht.dead) {
                    const _htd = Math.hypot(u.x - _ht.x, u.y - _ht.y);
                    if (_htd < HEALER_SAFE_DIST && _htd < closestThreatDist) { closestThreatDist = _htd; closestThreat = _ht; }
                }
            }
            if (closestThreat) {
                // Retreat directly away from closest enemy
                const rdx = u.x - closestThreat.x; const rdy = u.y - closestThreat.y;
                const rAng = Math.atan2(rdy, rdx);
                u.x += Math.cos(rAng) * healSpd * 0.75;
                u.y += Math.sin(rAng) * healSpd * 0.5;
                u.action = 'walk';
                u.x = Math.max(50, Math.min(WORLD_W - 50, u.x));
                u.y = Math.max(50, Math.min(WORLD_H - 50, u.y));
                continue;
            }

            const healCands = queryGrid(grid, u.x, u.y, healRadius);
            const friendsToHeal = [];
            for (let _hi = 0; _hi < healCands.length; _hi++) {
                const friend = healCands[_hi];
                if (friend.side === u.side && !friend.dead && friend.id !== u.id) {
                    const _hd = Math.hypot(u.x - friend.x, u.y - friend.y);
                    const _maxHp = SPECS[friend.type] ? SPECS[friend.type].hp : friend.hp;
                    if (_hd <= healRadius && friend.hp < _maxHp) friendsToHeal.push(friend);
                }
            }
            const enemyBaseX = u.side === 'left' ? WORLD_W - 100 : 100;
            const distToBase = Math.abs(u.x - enemyBaseX);
            const healAtkRate = effectiveAtkRate(u, room);
            const healAmt = Math.round(5 * (room.activeBuffs && room.activeBuffs.healer_power ? room.activeBuffs.healer_power : 1));

            if (friendsToHeal.length > 0 || distToBase <= (u.range || SPECS.healer.range)) {
                u.action = 'idle';
                if (friendsToHeal.length > 0 && now - u.lastAttack > healAtkRate) {
                    u.lastAttack = now;
                    friendsToHeal.forEach(f => {
                        const maxHp = SPECS[f.type] ? SPECS[f.type].hp : f.hp;
                        f.hp = Math.min(f.hp + healAmt, maxHp);
                        room.effects.push({ type: 'heal', x: f.x, y: f.y, val: healAmt });
                    });
                    room.effects.push({ type: 'aoe', x: u.x, y: u.y, r: healRadius, t: 'healer', s: u.side });
                }
            } else {
                u.x += (u.side === 'left' ? 1 : -1) * healSpd; u.action = 'walk';
            }
            if (u.y < (WORLD_H / 2) - 100) u.y += 0.5; if (u.y > (WORLD_H / 2) + 100) u.y -= 0.5;
            u.x = Math.max(50, Math.min(WORLD_W - 50, u.x));
            u.y = Math.max(50, Math.min(WORLD_H - 50, u.y));
            continue;
        }

        if (u.type === 'necromancer') {
            const b = room.activeBuffs || {};
            const maxSkels = (u.maxSkeletons || SPECS.necromancer.maxSkeletons) + (b.necro_army || 0);
            // [PERF] ใช้ Map ที่ pre-build ไว้แล้วแทน O(N) loop ซ้ำทุก necromancer
            let skelCount = _skelCountByOwner.get(u.id) || 0;
            const skelCd = effectiveAtkRate(u, room);
            if (skelCount < maxSkels && now - (u.lastAttack || 0) > skelCd) {
                u.lastAttack = now; u.action = 'attack';
 const ownerPlayer = room.players.find(p => p.id === u.owner);
 const skelSpec = room.mode === 'survival' && b ? applyBuffsToSpawn('skeleton', b, false, ownerPlayer ? ownerPlayer.cardLevels : undefined) : { ...SPECS.skeleton };
                for (let si = 0; si < 2; si++) {
                    room.units.push({
                        id: `skel_${now}_${si}_${Math.random().toString(36).substr(2,4)}`,
                        type: 'skeleton', side: u.side, color: u.color, owner: u.id,
                        x: u.x + (u.side==='left'?20:-20) + (Math.random()*40-20),
                        y: u.y + (Math.random()*60-30),
                        hp: skelSpec.hp, dmg: skelSpec.dmg, range: skelSpec.range,
                        speed: skelSpec.speed, size: skelSpec.size, atkRate: skelSpec.atkRate,
                        radius: skelSpec.radius, lastAttack: 0, dead: false,
                        action: 'idle', jumpReadyTime: 0, aiming: false, aimStartTime: 0, aimTargetId: null,
                        charging: false, stunEndTime: 0, mageShield: false, invincibleTime: 0
                    });
                }
                // อัปเดต Map ทันทีเพื่อให้ necromancer ตัวอื่นใน tick นี้เห็นค่าที่ถูกต้อง
                _skelCountByOwner.set(u.id, skelCount + 2);
                room.effects.push({ type: 'text', x: u.x, y: u.y - 30, val: '💀SUMMON!', color: '#88ff88' });
                room.effects.push({ type: 'necro_summon', x: u.x, y: u.y, s: u.side });
            }
            // Necromancer stays back — retreat if enemies too close, else advance slowly
            const NECRO_SAFE_DIST = 120;
            const necroNearby = queryGrid(grid, u.x, u.y, NECRO_SAFE_DIST + GRID_CELL);
            let closestNecroEnemy = null; let closestNecroDist = 9999;
            let enemiesNear = false;
            for (let _nni = 0; _nni < necroNearby.length; _nni++) {
                const _ne = necroNearby[_nni];
                if (_ne.side !== u.side && !_ne.dead) {
                    const _ned = Math.hypot(u.x - _ne.x, u.y - _ne.y);
                    if (_ned < NECRO_SAFE_DIST && _ned < closestNecroDist) { closestNecroDist = _ned; closestNecroEnemy = _ne; }
                    if (_ned < 150) enemiesNear = true;
                }
            }
            if (closestNecroEnemy) {
                // Retreat away from closest enemy
                const rdx = u.x - closestNecroEnemy.x; const rdy = u.y - closestNecroEnemy.y;
                const rAng = Math.atan2(rdy, rdx);
                u.x += Math.cos(rAng) * effectiveSpeed(u, room) * 0.7;
                u.y += Math.sin(rAng) * effectiveSpeed(u, room) * 0.45;
                u.action = 'walk';
            } else if (!enemiesNear) {
                u.x += (u.side === 'left' ? 1 : -1) * effectiveSpeed(u, room) * 0.4;
                u.action = 'walk';
            } else { u.action = 'idle'; }
            // [FIX] Clamp Necromancer to map bounds
            u.x = Math.max(50, Math.min(WORLD_W - 50, u.x));
            if (u.y < (WORLD_H/2)-100) u.y += 0.5; if (u.y > (WORLD_H/2)+100) u.y -= 0.5;
            u.y = Math.max(50, Math.min(WORLD_H - 50, u.y));
            continue;
        }

        if (u.type === 'pyro') {
            const enemyBaseX = u.side === 'left' ? WORLD_W - 100 : 100;
            const distToBase = Math.abs(u.x - enemyBaseX);
            const pyroRange = effectiveRange(u, room);
            const pyroRate = effectiveAtkRate(u, room);
            const pyroDmg = effectiveDmg(u, room);
            const canHitBase = distToBase <= pyroRange;
            let target = null; let minDist = 9999;
            const pyroCands = queryGrid(grid, u.x, u.y, pyroRange + GRID_CELL);
            for (let pci = 0; pci < pyroCands.length; pci++) {
                const o = pyroCands[pci];
                if (o.side !== u.side && !o.dead) {
                    const d = Math.hypot(u.x - o.x, u.y - o.y);
                    if (d < minDist) { minDist = d; target = o; }
                }
            }
            const b = room.activeBuffs || {};
            const aoeW = Math.round((u.aoeWidth || 45) * (b.pyro_aoe || 1));
            if (target && minDist <= pyroRange) {
                if (now - u.lastAttack > pyroRate) {
                    u.lastAttack = now; u.action = 'attack';
                    room.projectiles.push({
                        x: u.x, y: u.y, targetId: target.id, tx: target.x, ty: target.y,
                        speed: 12, dmg: pyroDmg, aoeWidth: aoeW,
                        type: 'pyro', side: u.side, startX: u.x, startY: u.y
                    });
                } else { u.action = 'idle'; }
            } else if (canHitBase && now - u.lastAttack > pyroRate) {
                u.lastAttack = now; u.action = 'attack';
                const targetSide = u.side === 'left' ? 'right' : 'left';
                room.bases[targetSide] -= pyroDmg;
                room.effects.push({ type: 'dmg', x: enemyBaseX, y: WORLD_H/2, val: pyroDmg });
                baseHitEffects(room, 'pyro', enemyBaseX, WORLD_H/2, u.side);
                if (room.bases[targetSide] <= 0) {
                    if (room.mode === 'sandbox') { room.bases[targetSide] = 1000; }
                    else if (room.mode === 'survival') { if (targetSide==='left') endGameSurvival(room); else room.bases.right=99999; }
                    else endGame(room, u.side);
                }
            } else {
                u.action = 'walk';
                // [FIX v4] Pyro retreats if melee enemy is within 70px (closer than pyro range)
                const PYRO_SAFE = 70;
                const pyroCands2 = queryGrid(grid, u.x, u.y, PYRO_SAFE + GRID_CELL);
                let closestMelee = null; let closestMD = 9999;
                for (let pcr = 0; pcr < pyroCands2.length; pcr++) {
                    const o = pyroCands2[pcr];
                    if (o.side !== u.side && !o.dead && ['sword','tank','skeleton','assassin'].includes(o.type)) {
                        const d2 = Math.hypot(u.x - o.x, u.y - o.y);
                        if (d2 < PYRO_SAFE && d2 < closestMD) { closestMD = d2; closestMelee = o; }
                    }
                }
                if (closestMelee) {
                    const rdx = u.x - closestMelee.x; const rdy = u.y - closestMelee.y;
                    const rAng = Math.atan2(rdy, rdx);
                    u.x += Math.cos(rAng) * effectiveSpeed(u, room) * 0.8;
                    u.y += Math.sin(rAng) * effectiveSpeed(u, room) * 0.5;
                } else {
                    const dir = u.side === 'left' ? 1 : -1;
                    u.x += dir * effectiveSpeed(u, room);
                }
                u.x = Math.max(50, Math.min(WORLD_W - 50, u.x));
                const mid = WORLD_H/2; if (u.y < mid-100) u.y += 0.5; if (u.y > mid+100) u.y -= 0.5;
                u.y = Math.max(50, Math.min(WORLD_H - 50, u.y));
            }
            continue;
        }

        if (u.type === 'warlock') {
            const wRange = effectiveRange(u, room);
            const wAtkRate = effectiveAtkRate(u, room);
            const wDmg = effectiveDmg(u, room);
            const enemyBaseX = u.side === 'left' ? WORLD_W - 100 : 100;
            const distToBase = Math.abs(u.x - enemyBaseX);

            // [PERF] Grid-based nearby checks for warlock
            const warlockNearby = queryGrid(grid, u.x, u.y, 160);
            const nearAllies = [];
            for (let _wai = 0; _wai < warlockNearby.length; _wai++) {
                const a = warlockNearby[_wai];
                if (a.side === u.side && !a.dead && a.id !== u.id && Math.hypot(u.x - a.x, u.y - a.y) < 160) nearAllies.push(a);
            }
            nearAllies.forEach(a => { a.warlockAura = now + 1500; });

            // Count nearby enemies for melee mode
            const nearEnemies = [];
            for (let _wei = 0; _wei < warlockNearby.length; _wei++) {
                const e = warlockNearby[_wei];
                if (e.side !== u.side && !e.dead && Math.hypot(u.x - e.x, u.y - e.y) <= 100) nearEnemies.push(e);
            }

            if (nearEnemies.length > 0) {
                // SLASH mode — AoE melee
                u.action = 'attack';
                if (now - (u.slashCd || 0) > 1800) {
                    u.slashCd = now;
                    const slashR = u.slashRadius || SPECS.warlock.slashRadius;
                    const slashD = Math.round(wDmg * 1.4);
                    const slashCands = queryGrid(grid, u.x, u.y, slashR);
                    slashCands.forEach(e => {
                        if (e.side !== u.side && !e.dead && Math.hypot(u.x - e.x, u.y - e.y) <= slashR) {
                            applyDamage(room, e, slashD, u.x, u.y);
                            // Knockback
                            const ang = Math.atan2(e.y - u.y, e.x - u.x);
                            e.x += Math.cos(ang) * 30; e.y += Math.sin(ang) * 30;
                            e.x = Math.max(50, Math.min(WORLD_W-50, e.x));
                            e.y = Math.max(50, Math.min(WORLD_H-50, e.y));
                        }
                    });
                    room.effects.push({ type: 'aoe', x: u.x, y: u.y, r: slashR, t: 'impact', s: u.side });
                    room.effects.push({ type: 'text', x: u.x, y: u.y - 30, val: '⚡SLASH!', color: '#cc88ff' });
                }
            } else {
                // LIGHTNING bolt mode — ranged, bounces up to 15 targets, stuns
                let target = null; let minD = 9999;
                const wlCands = queryGrid(grid, u.x, u.y, wRange + GRID_CELL);
                for (let wci = 0; wci < wlCands.length; wci++) {
                    const o = wlCands[wci];
                    if (o.side !== u.side && !o.dead) {
                        const d = Math.hypot(u.x - o.x, u.y - o.y);
                        if (d < minD) { minD = d; target = o; }
                    }
                }

                if (target && minD <= wRange) {
                    if (now - u.lastAttack > wAtkRate) {
                        u.lastAttack = now; u.action = 'attack';
                        // Chain lightning — max 3 targets
                        // NEW: always deals damage, 25% chance to stun on each hit
                        const bounceMax = 3;
                        let chainTargets = [target];
                        let checked = new Set([target.id]);
                        let last = target;
                        while (chainTargets.length < bounceMax) {
                            let nextT = null; let nextD = 9999;
                            const chainCands = queryGrid(grid, last.x, last.y, 200 + GRID_CELL);
                            for (let cci = 0; cci < chainCands.length; cci++) {
                                const o = chainCands[cci];
                                if (o.side !== u.side && !o.dead && !checked.has(o.id)) {
                                    const d = Math.hypot(last.x - o.x, last.y - o.y);
                                    if (d < nextD && d < 200) { nextD = d; nextT = o; }
                                }
                            }
                            if (!nextT) break;
                            checked.add(nextT.id);
                            last = nextT;
                            chainTargets.push(nextT);
                        }
                        chainTargets.forEach((ct, idx) => {
                            const chainDmg = Math.round(wDmg * Math.pow(0.80, idx));
                            applyDamage(room, ct, chainDmg, u.x, u.y);
                            // 5% chance to stun on each hit
                            const willStun = Math.random() < 0.05;
                            if (willStun) {
                                ct.stunEndTime = now + 800;
                                ct.action = 'stun';
                            }
                            room.effects.push({ type: 'warlock_shock', x: ct.x, y: ct.y, s: u.side });
                            room.effects.push({ type: 'aoe', x: ct.x, y: ct.y, r: 25, t: 'warlock', s: u.side });
                        });
                        if (chainTargets.length > 0) {
                            room.effects.push({ type: 'text', x: u.x, y: u.y - 30, val: `⚡${chainTargets.length}`, color: '#bb88ff' });
                        }
                    } else { u.action = 'idle'; }
                } else if (distToBase <= wRange && now - u.lastAttack > wAtkRate) {
                    u.lastAttack = now; u.action = 'attack';
                    const targetSide = u.side === 'left' ? 'right' : 'left';
                    room.bases[targetSide] -= wDmg;
                    room.effects.push({ type: 'dmg', x: enemyBaseX, y: WORLD_H/2, val: wDmg });
                    baseHitEffects(room, 'warlock', enemyBaseX, WORLD_H/2, u.side);
                    if (room.bases[targetSide] <= 0) { if (room.mode==='sandbox'){room.bases[targetSide]=1000;}else if(room.mode==='survival'){if(targetSide==='left')endGameSurvival(room);}else endGame(room,u.side); }
                } else {
                    u.action = 'walk';
                    // [FIX v4] Warlock prefers ranged — retreat if enemy is much closer than wRange/2
                    // (if they're in slash range the slash mode above handles it)
                    let wlTarget = null; let wlMinD = 9999;
                    const wlWalkCands = queryGrid(grid, u.x, u.y, wRange + GRID_CELL);
                    for (let wwc = 0; wwc < wlWalkCands.length; wwc++) {
                        const o = wlWalkCands[wwc];
                        if (o.side !== u.side && !o.dead) { const d2 = Math.hypot(u.x-o.x,u.y-o.y); if(d2<wlMinD){wlMinD=d2;wlTarget=o;} }
                    }
                    const wlRetreatDist = wRange * 0.45;
                    if (wlTarget && wlMinD < wlRetreatDist) {
                        const rdx = u.x - wlTarget.x; const rdy = u.y - wlTarget.y;
                        const rAng = Math.atan2(rdy, rdx);
                        u.x += Math.cos(rAng) * effectiveSpeed(u, room) * 0.7;
                        u.y += Math.sin(rAng) * effectiveSpeed(u, room) * 0.4;
                    } else {
                        u.x += (u.side === 'left' ? 1 : -1) * effectiveSpeed(u, room);
                    }
                    u.x = Math.max(50, Math.min(WORLD_W-50, u.x));
                    const mid = WORLD_H/2; if(u.y<mid-100)u.y+=0.5; if(u.y>mid+100)u.y-=0.5;
                    u.y = Math.max(50, Math.min(WORLD_H-50, u.y));
                }
            }
            continue;
        }

        // ─── HACKER ─────────────────────────────────────────────────────────────
        // Behavior: finds up to 3 enemy units, maintains beam links, deals tick damage
        // When linked enemy HP drops to 0 → convert to ally at 60% max HP
        // Cannot link to enemy Hacker units
        if (u.type === 'hacker') {
            const hRange    = effectiveRange(u, room);
            const hAtkRate  = effectiveAtkRate(u, room);
            const hDmg      = effectiveDmg(u, room);
            const maxLinks  = SPECS.hacker.maxLinks || 3;

            // Find or maintain linked targets
            if (!u._hackerLinks) u._hackerLinks = [];
            // Remove dead or out-of-range links + clear hacked tag from dropped links
            u._hackerLinks = u._hackerLinks.filter(id => {
                const t = unitMap.get(id);
                if (!t || t.dead || t.side === u.side) {
                    if (t && t._hackedBy === u.id) { t._hackedBy = null; t._hackedSide = null; t._hackedOwner = null; t._hackedColor = null; }
                    return false;
                }
                return Math.hypot(u.x - t.x, u.y - t.y) <= hRange * 1.3;
            });

            // Add new links if below max
            // แยกเป็น 2 ประเภท: convertible (แฮกได้) และ dmgOnly (ทำดาเมจอย่างเดียว: boss, isHacked)
            if (u._hackerLinks.length < maxLinks) {
                const cands = queryGrid(grid, u.x, u.y, hRange + GRID_CELL);
                for (const e of cands) {
                    if (u._hackerLinks.length >= maxLinks) break;
                    if (e.side === u.side || e.dead) continue;
                    if (u._hackerLinks.includes(e.id)) continue;
                    if (Math.hypot(u.x - e.x, u.y - e.y) <= hRange) {
                        u._hackerLinks.push(e.id);
                    }
                }
            }

            // [FIX] Always tag linked targets with _hackedBy — any kill while linked = conversion
            // Also always update aimTargetId so beam renders continuously
            if (u._hackerLinks.length > 0) {
                u.aimTargetId = u._hackerLinks.join(','); // always show beams
                u.action = 'attack';
                for (const id of u._hackerLinks) {
                    const t = unitMap.get(id);
                    if (!t || t.dead) continue;
                    // Tag สำหรับ conversion เฉพาะ unit ที่แฮกได้ (ไม่ใช่ boss / isHacked / hacker)
                    if (!t.isBoss && !t.isHacked && t.type !== 'hacker') {
                        t._hackedBy    = u.id;
                        t._hackedSide  = u.side;
                        t._hackedOwner = u.owner;
                        t._hackedColor = u.color;
                    }
                }
                // Deal damage on cooldown only
                if (now - (u.lastAttack||0) > hAtkRate) {
                    u.lastAttack = now;
                    for (const id of u._hackerLinks) {
                        const t = unitMap.get(id);
                        if (!t || t.dead) continue;
                        applyDamage(room, t, hDmg, u.x, u.y);
                    }
                }
            } else {
                u.aimTargetId = null; // no links → clear beam
                u.action = 'idle';
                // Walk toward enemy
                u.x += (u.side === 'left' ? 1 : -1) * effectiveSpeed(u, room);
                u.x = Math.max(50, Math.min(WORLD_W-50, u.x));
            }
            continue;
        }

        if (u.type === 'assassin') {
            // jumpRange = ระยะพุ่งสกิล, meleeRange = ระยะตีปกติ (ประชิด)
            const jumpRange = SPECS.assassin.jumpRange || 500;
            const meleeRange = 65; // ระยะตีปกติ — ใกล้มือเท่านั้น
            const asDmg = effectiveDmg(u, room);
            const asAtkRate = effectiveAtkRate(u, room);

            // หาศัตรูที่อยู่ในระยะประชิด
            let meleeTarget = null; let minMD = 9999;
            const meleeCands = queryGrid(grid, u.x, u.y, meleeRange);
            for (let mci = 0; mci < meleeCands.length; mci++) {
                const o = meleeCands[mci];
                if (o.side !== u.side && !o.dead) {
                    const d = Math.hypot(u.x - o.x, u.y - o.y);
                    if (d <= meleeRange && d < minMD) { minMD = d; meleeTarget = o; }
                }
            }

            if (meleeTarget) {
                // ตีประชิดปกติ
                if (now - u.lastAttack > asAtkRate) {
                    u.lastAttack = now; u.action = 'attack';
                    applyDamage(room, meleeTarget, asDmg, u.x, u.y);
                    // [NEW] Assassin ใช้ melee_slash เหมือน sword/tank
                    const _asAngle = Math.atan2(meleeTarget.y - u.y, meleeTarget.x - u.x) * 180 / Math.PI;
                    room.effects.push({ type: 'melee_slash', x: meleeTarget.x, y: meleeTarget.y, s: u.side, angleDeg: _asAngle });
                }
                continue;
            }

            // ถ้าไม่มีเป้าประชิด — ลองกระโดด (ถ้าหมด cd)
            if (!u.jumpReadyTime || now > u.jumpReadyTime) {
                const jumpCands = queryGrid(grid, u.x, u.y, jumpRange);
                const enemiesInJumpRange = jumpCands.filter(e => e.side !== u.side && !e.dead && Math.hypot(u.x - e.x, u.y - e.y) <= jumpRange);
                let jumpTarget = null;
                if (enemiesInJumpRange.length > 0) {
                    const rangedTargets = enemiesInJumpRange.filter(e => ['bow', 'mage', 'cannon', 'sniper', 'healer'].includes(e.type));
                    if (rangedTargets.length > 0) {
                        rangedTargets.sort((a, b) => Math.hypot(u.x - b.x, u.y - b.y) - Math.hypot(u.x - a.x, u.y - a.y));
                        jumpTarget = rangedTargets[0];
                    } else {
                        enemiesInJumpRange.sort((a, b) => Math.hypot(u.x - a.x, u.y - a.y) - Math.hypot(u.x - b.x, u.y - b.y));
                        jumpTarget = enemiesInJumpRange[0];
                    }
                }
                if (jumpTarget) {
                    const offset = u.side === 'left' ? 40 : -40;
                    const jumpSrcX = u.x, jumpSrcY = u.y;
                    u.x = jumpTarget.x + offset; u.y = jumpTarget.y;
                    u.jumpReadyTime = now + (u.jumpCd || SPECS.assassin.jumpCd);
                    room.effects.push({ type: 'warp', x: u.x, y: u.y });
                    room.effects.push({ type: 'aoe', x: u.x, y: u.y, r: (u.radius || SPECS.assassin.radius), t: 'assassin', s: u.side });
                    room.effects.push({ type: 'assassin_smoke', x: jumpSrcX, y: jumpSrcY, s: u.side });
                    room.effects.push({ type: 'assassin_blink', x: u.x, y: u.y, s: u.side });
                    // [NEW] Slash effect at jump landing
                    room.effects.push({ type: 'melee_slash', x: u.x, y: u.y, s: u.side, angleDeg: u.side === 'left' ? 0 : 180 });
                    const jumpAoeCands = queryGrid(grid, u.x, u.y, u.radius || SPECS.assassin.radius);
                    for (let jac = 0; jac < jumpAoeCands.length; jac++) {
                        const e = jumpAoeCands[jac];
                        if (e.side !== u.side && !e.dead && Math.hypot(u.x - e.x, u.y - e.y) <= (u.radius || SPECS.assassin.radius)) {
                            applyDamage(room, e, asDmg, u.x, u.y);
                        }
                    }
                    u.lastAttack = now;
                    continue;
                }
            }

            u.action = 'walk';
            const uSpd = effectiveSpeed(u, room);
            let walkTarget = null; let minWD = 9999;
            const walkCands = queryGrid(grid, u.x, u.y, 600);
            for (let wki = 0; wki < walkCands.length; wki++) {
                const o = walkCands[wki];
                if (o.side !== u.side && !o.dead) { const d = Math.hypot(u.x-o.x,u.y-o.y); if(d<minWD){minWD=d;walkTarget=o;} }
            }
            if (!walkTarget) {
                for (let fi = 0; fi < room.units.length; fi++) {
                    const o = room.units[fi];
                    if (o.side !== u.side && !o.dead) { const d = Math.hypot(u.x-o.x,u.y-o.y); if(d<minWD){minWD=d;walkTarget=o;} }
                }
            }
            if (walkTarget) {
                const dx = walkTarget.x - u.x; const dy = walkTarget.y - u.y; const ang = Math.atan2(dy, dx);
                u.x += Math.cos(ang) * uSpd; u.y += Math.sin(ang) * uSpd;
            } else {
                u.x += (u.side === 'left' ? 1 : -1) * uSpd;
            }
            u.x = Math.max(50, Math.min(WORLD_W-50, u.x));
            u.y = Math.max(50, Math.min(WORLD_H-50, u.y));

            // ตีฐานถ้าถึงแล้ว
            const enemyBaseX = u.side === 'left' ? WORLD_W - 100 : 100;
            if (Math.abs(u.x - enemyBaseX) <= meleeRange && now - u.lastAttack > asAtkRate) {
                u.lastAttack = now; u.action = 'attack';
                const tSide = u.side === 'left' ? 'right' : 'left';
                room.bases[tSide] -= asDmg;
                room.effects.push({ type: 'dmg', x: enemyBaseX, y: WORLD_H/2, val: asDmg });
                baseHitEffects(room, 'assassin', enemyBaseX, WORLD_H/2, u.side);
                if (room.bases[tSide] <= 0) { if(room.mode==='sandbox'){room.bases[tSide]=1000;}else if(room.mode==='survival'){if(tSide==='left')endGameSurvival(room);}else endGame(room,u.side); }
            }
            continue; // [FIX] ALWAYS return — ไม่ตกลงไป general attack loop
        }

        // [PERF v3] Use spatial grid for O(N) target search instead of O(N²)
        let target = null; let minDist = 999;
        const uRange2 = effectiveRange(u, room);
        const searchR = Math.max(uRange2 + GRID_CELL * 2, 300);
        const cands = queryGrid(grid, u.x, u.y, searchR);
        for (let ci2 = 0; ci2 < cands.length; ci2++) {
            const o = cands[ci2];
            if (o.side !== u.side && !o.dead) { const dist = Math.hypot(u.x - o.x, u.y - o.y); if (dist < minDist) { minDist = dist; target = o; } }
        }
        // Fallback: if no nearby target found, do full scan (unit might be far away)
        if (!target) {
            for (let fi = 0; fi < room.units.length; fi++) {
                const o = room.units[fi];
                if (o.side !== u.side && !o.dead) { const dist = Math.hypot(u.x - o.x, u.y - o.y); if (dist < minDist) { minDist = dist; target = o; } }
            }
        }

        const enemyBaseX = u.side === 'left' ? WORLD_W - 100 : 100;
        const distToBase = Math.abs(u.x - enemyBaseX);
        const uRange = effectiveRange(u, room);
        const canHitBase = distToBase <= uRange;
        const uAtkRate = effectiveAtkRate(u, room);
        const uDmg = effectiveDmg(u, room);

        // [FIXED] v2.2 - Prioritize Units over Bases
        if (target && minDist <= uRange) {
            if (now - u.lastAttack > uAtkRate) {
                u.lastAttack = now; u.action = 'attack';
                if (['mage', 'cannon', 'bow', 'sniper', 'freeze', 'exclusioner', 'mortar'].includes(u.type)) { spawnProjectile(room, u, target); }
                else {
                    // [FIX] Re-check side ก่อนตี — target อาจถูกแฮกกลายเป็นฝ่ายเดียวกันแล้ว
                    if (target.side !== u.side) {
                    applyDamage(room, target, uDmg, u.x, u.y);
                    if (['sword', 'tank', 'skeleton'].includes(u.type)) {
                        room.effects.push({ type: 'melee_slash', x: target.x, y: target.y, s: u.side, ax: u.x|0, ay: u.y|0 });
                    }
                    }
                }
            }
        } else if (canHitBase) {
            if (now - u.lastAttack > uAtkRate) {
                u.lastAttack = now; u.action = 'attack';
                // Mortar fires a projectile at the base location (spawns cuschersnearby on impact)
                if (u.type === 'mortar') {
                    const baseTarget = { id: null, x: enemyBaseX, y: WORLD_H / 2, dead: false };
                    spawnProjectile(room, u, baseTarget);
                } else {
                const targetSide = u.side === 'left' ? 'right' : 'left';
                room.bases[targetSide] -= uDmg;
                room.effects.push({ type: 'dmg', x: enemyBaseX, y: WORLD_H / 2, val: uDmg });
                baseHitEffects(room, u.type, enemyBaseX, WORLD_H / 2, u.side);

                if (room.bases[targetSide] <= 0) {
                    if (room.mode === 'sandbox') {
                        room.bases[targetSide] = 1000;
                        room.effects.push({ type: 'text', x: enemyBaseX, y: WORLD_H / 2, val: 'RESET', color: '#fff' });
                    } else if (room.mode === 'survival') {
                        if (targetSide === 'left') endGameSurvival(room);
                        else room.bases.right = 99999; // zombie base is infinite
                    } else {
                        endGame(room, u.side);
                    }
                }
                }
            }
        } else {
            u.action = 'walk';
            const uSpd = effectiveSpeed(u, room);
            const _baseX = u.side === 'left' ? WORLD_W - 100 : 100;
            const _distB = Math.abs(u.x - _baseX);
            const _uRng  = effectiveRange(u, room);

            // [FIX] Stop at own attack range from base — ไม่วิ่งเข้าไปชนฐาน
            // ถ้าไม่มี target แล้วอยู่ภายใน range ของฐานแล้ว → หยุดรอโจมตี
            if (!target && _distB <= _uRng) {
                u.action = 'idle';
            } else {
            // [FIX v4] Ranged units: maintain safe distance instead of charging blindly
            const isRangedType = ['bow', 'mage', 'cannon', 'sniper', 'freeze', 'exclusioner', 'mortar'].includes(u.type);
            if (isRangedType && target) {
                const retreatThreshold = _uRng * 0.55;
                if (minDist < retreatThreshold) {
                    // Back away from enemy
                    const dx = u.x - target.x; const dy = u.y - target.y;
                    const angle = Math.atan2(dy, dx);
                    u.x += Math.cos(angle) * uSpd; u.y += Math.sin(angle) * uSpd * 0.6;
                } else {
                    const dx = target.x - u.x; const dy = target.y - u.y; const angle = Math.atan2(dy, dx);
                    u.x += Math.cos(angle) * uSpd; u.y += Math.sin(angle) * uSpd;
                }
            } else if (target) {
                const dx = target.x - u.x; const dy = target.y - u.y; const angle = Math.atan2(dy, dx);
                u.x += Math.cos(angle) * uSpd; u.y += Math.sin(angle) * uSpd;
            } else {
                // No target → walk toward base but stop at own range
                const dir = u.side === 'left' ? 1 : -1;
                const stepsLeft = _distB - _uRng;
                if (stepsLeft > 0) {
                    u.x += dir * Math.min(uSpd, stepsLeft);
                }
                const mid = WORLD_H / 2; if (u.y < mid - 100) u.y += 0.5; if (u.y > mid + 100) u.y -= 0.5;
            }
            } // end else (not idle at base)

            // ── Hacker: maintain beam links + apply damage + convert on death ──
            if (u.type === 'hacker' && !u.dead) {
                const maxLinks = SPECS.hacker.maxLinks || 3;
                const hRange   = effectiveRange(u, room);
                const hAtkRate = effectiveAtkRate(u, room);
                const hDmg     = effectiveDmg(u, room);

                // Update/refresh links list — pick closest enemies within range
                const hCands = queryGrid(grid, u.x, u.y, hRange + GRID_CELL);
                const inRange = [];
                for (const c of hCands) {
                    if (c.side !== u.side && !c.dead && c.type !== 'hacker' && !c.isBoss &&
                        !c.isHacked && // [FIX] ตัวที่ถูกแฮกแล้ว แฮกซ้ำไม่ได้
                        Math.hypot(u.x - c.x, u.y - c.y) <= hRange) {
                        inRange.push(c);
                    }
                }
                // Sort by distance, take top maxLinks
                inRange.sort((a,b) => Math.hypot(u.x-a.x,u.y-a.y) - Math.hypot(u.x-b.x,u.y-b.y));
                if (!u.hackerLinks) u.hackerLinks = [];
                // Keep existing linked targets if still in range, fill remainder
                const stillLinked = u.hackerLinks.filter(id => {
                    const t = unitMap.get(id);
                    return t && !t.dead && !t.isBoss && t.side !== u.side && t.type !== 'hacker' && Math.hypot(u.x-t.x, u.y-t.y) <= hRange;
                });
                const newLinked = [...new Set([...stillLinked, ...inRange.map(c=>c.id)])].slice(0, maxLinks);
                u.hackerLinks = newLinked;
                u.action = newLinked.length > 0 ? 'attack' : 'walk';

                // Apply damage tick to all linked targets
                if (newLinked.length > 0 && now - u.lastAttack > hAtkRate) {
                    u.lastAttack = now;
                    for (const targetId of newLinked) {
                        const t = unitMap.get(targetId);
                        if (!t || t.dead) continue;
                        const died = applyDamage(room, t, hDmg, u.x, u.y);
                        // On death: convert to ally at 60% HP (cannot convert other hackers)
                        if (died && t.type !== 'hacker' && !t.isBoss) {
                            t.dead = false;  // revive
                            t.side = u.side; // switch sides
                            t.owner = u.owner;
                            t.color = u.color;
                            t.isZombie = false;
                            t.isHacked = true; // [FIX] flag for renderer black + binary orbit
                            t._hackedExpireAt = now + 30_000; // [NERF] ตายใน 30 วิ
                            t._hackedByUnit   = u.id;         // เก็บ ID hacker ที่แฮก
                            t.hp = Math.round((SPECS[t.type]?.hp || t.maxHp || 30) * (t.isBoss ? 0.05 : 0.1)); // [NERF] 10% HP
                            if (t.hp < 1) t.hp = 1;
                            t.action = 'idle';
                            t.stunEndTime = now + 500;
                            room.effects.push({ type: 'text', x: t.x, y: t.y - 30, val: '💚HACKED!', color: '#00ff88' });
                            room.effects.push({ type: 'aoe', x: t.x, y: t.y, r: 40, t: 'mage', s: u.side });
                            // Remove from dead lists if somehow queued
                            if (room._pendingRemoved) {
                                const di = room._pendingRemoved.indexOf(t.id);
                                if (di !== -1) room._pendingRemoved.splice(di, 1);
                            }
                        }
                    }
                }
            }

            // [FIX] Global boundary clamp
            u.x = Math.max(50, Math.min(WORLD_W - 50, u.x));
            u.y = Math.max(50, Math.min(WORLD_H - 50, u.y));
        }
    }

    // [FIX] Safety net: clamp every unit after all movement — handles retreat/knockback edge cases
    for (let _ci = 0; _ci < room.units.length; _ci++) {
        const _cu = room.units[_ci];
        if (_cu.dead) continue;
        _cu.x = Math.max(30, Math.min(WORLD_W - 30, _cu.x));
        _cu.y = Math.max(30, Math.min(WORLD_H - 30, _cu.y));
    }

    updateProjectiles(room, grid);
}

function spawnProjectile(room, owner, target) {
    let speed = 10;
    if (owner.type === 'cannon') speed = 14;
    if (owner.type === 'sniper') speed = 25;
    if (owner.type === 'freeze') speed = 11;
    if (owner.type === 'exclusioner') speed = 16;
    if (owner.type === 'mortar') speed = 9; // slow arc projectile
    const b = room.activeBuffs || {};
    if (b.proj_speed) speed = +(speed * b.proj_speed).toFixed(1);
    const dmg = effectiveDmg(owner, room);
    const proj = {
        x: owner.x, y: owner.y, targetId: target.id, tx: target.x, ty: target.y,
        speed, dmg,
        radius: owner.radius || (SPECS[owner.type] ? SPECS[owner.type].radius : 10) || 10,
        type: owner.type, side: owner.side,
        startX: owner.x, startY: owner.y
    };
    if (owner.type === 'exclusioner') {
        proj.bouncesLeft = (owner.bounces || SPECS.exclusioner.bounces) + (b.excl_bounce || 0);
        proj.hitTargets = [target.id];
    }
    if (owner.type === 'mortar') {
        const b2 = b;
        proj.cuscherDmg    = Math.round((owner.cuscherDmg || SPECS.mortar.cuscherDmg) * (b2.mortar_dmg || 1) * (b2.all_dmg || 1));
        proj.cuscherRadius = Math.round((owner.cuscherRadius || SPECS.mortar.cuscherRadius) * (b2.mortar_aoe || 1));
        proj.cuscherCount  = (owner.cuscherCount || SPECS.mortar.cuscherCount) + (b2.mortar_count || 0);
    }
    room.projectiles.push(proj);
}

function updateProjectiles(room, grid) {
    const now = Date.now(); // [FIX] ต้องมี now สำหรับ pyro burn DoT
    // [PERF] Cap projectiles: ถ้าเกิน MAX_PROJECTILES ให้ลบลูกเก่าสุดออก
    if (room.projectiles.length > MAX_PROJECTILES) {
        room.projectiles.splice(0, room.projectiles.length - MAX_PROJECTILES);
    }

    // [PERF] สร้าง Map สำหรับ O(1) unit lookup แทน O(n) find() ในทุกกระสุน
    const unitMap = new Map();
    for (let i = 0; i < room.units.length; i++) {
        const u = room.units[i];
        if (!u.dead) unitMap.set(u.id, u);
    }

    for (let i = room.projectiles.length - 1; i >= 0; i--) {
        const p = room.projectiles[i];
        if (p.targetId) { const target = unitMap.get(p.targetId); if (target) { p.tx = target.x; p.ty = target.y; } }

        const dx = p.tx - p.x, dy = p.ty - p.y; const dist = Math.hypot(dx, dy);

        if (dist < p.speed) {
            let hit = false;

            if (p.type === 'sniper') {
                let targets = [];
                const sniperHitCands = queryGrid(grid, p.tx, p.ty, 60);
                for (let shc = 0; shc < sniperHitCands.length; shc++) {
                    const u = sniperHitCands[shc];
                    if (u.side !== p.side && !u.dead) { const d = Math.hypot(u.x - p.tx, u.y - p.ty); if (d <= 30) { targets.push({ unit: u, dist: d }); } }
                }
                if (targets.length > 0) {
                    targets.sort((a, b) => a.dist - b.dist);
                    applyDamage(room, targets[0].unit, p.dmg, p.tx, p.ty); hit = true;
                }
            } else if (p.type === 'pyro') {
                // Line AOE: damage all enemies within aoeWidth of the fire path
                const aoeW = p.aoeWidth || 45;
                const pyroAoeCands = queryGrid(grid, p.tx, p.ty, aoeW + GRID_CELL);
                for (let pac = 0; pac < pyroAoeCands.length; pac++) {
                    const u = pyroAoeCands[pac];
                    if (u.side !== p.side && !u.dead) {
                        const d = distPointToSegment(u.x, u.y, p.startX, p.startY, p.tx, p.ty);
                        if (d <= aoeW) {
                            applyDamage(room, u, p.dmg, p.tx, p.ty);
                            u.burnUntil = now + 3000;
                            u.burnDmg = Math.max(u.burnDmg || 0, Math.round(p.dmg * 0.4));
                            u.lastBurnTick = now;
                            hit = true;
                        }
                    }
                }
                room.effects.push({ type: 'aoe', x: (p.startX+p.tx)/2, y: (p.startY+p.ty)/2, r: aoeW, t: 'pyro', s: p.side });
            } else if (p.type === 'exclusioner') {
                const targetUnit = unitMap.get(p.targetId);
                // [FIX] ไม่โจมตียูนิตที่ถูกแฮกแล้วกลายเป็นฝ่ายเดียวกัน
                if (targetUnit && !targetUnit.dead && targetUnit.side !== p.side) {
                    applyDamage(room, targetUnit, p.dmg, p.tx, p.ty); hit = true;
                    // Bounce to next target
                    if (p.bouncesLeft > 0) {
                        let nextTarget = null; let minD = 9999;
                        const hset = new Set(p.hitTargets || []);
                        const exclBounceCands = queryGrid(grid, targetUnit.x, targetUnit.y, 250 + GRID_CELL);
                        for (let ebc = 0; ebc < exclBounceCands.length; ebc++) {
                            const u = exclBounceCands[ebc];
                            if (u.side !== p.side && !u.dead && !hset.has(u.id)) {
                                const d = Math.hypot(u.x - targetUnit.x, u.y - targetUnit.y);
                                if (d < minD && d < 250) { minD = d; nextTarget = u; }
                            }
                        }
                        if (nextTarget) {
                            const newHits = [...(p.hitTargets||[]), nextTarget.id];
                            room.projectiles.push({
                                x: targetUnit.x, y: targetUnit.y, targetId: nextTarget.id,
                                tx: nextTarget.x, ty: nextTarget.y,
                                speed: p.speed, dmg: p.dmg,
                                radius: 15, type: 'exclusioner', side: p.side,
                                bouncesLeft: p.bouncesLeft - 1, hitTargets: newHits,
                                startX: targetUnit.x, startY: targetUnit.y
                            });
                        }
                    }
                }
                room.effects.push({ type: 'aoe', x: p.tx, y: p.ty, r: 30, t: 'impact', s: p.side });
            } else if (p.type === 'freeze') {
                const freezeR = p.radius || 15;
                const freezeCands = grid ? queryGrid(grid, p.tx, p.ty, freezeR) : room.units;
                for (let fi = 0; fi < freezeCands.length; fi++) {
                    const u = freezeCands[fi];
                    if (u.side !== p.side && !u.dead) {
                        const d = Math.hypot(u.x - p.tx, u.y - p.ty);
                        if (d <= freezeR) { applyDamage(room, u, p.dmg, p.tx, p.ty, 'freeze'); hit = true; }
                    }
                }
            } else if (p.type === 'bow') {
                // [FIX] bow = single target เท่านั้น ไม่ AOE
                const bowTarget = unitMap.get(p.targetId);
                // [FIX] ไม่โจมตียูนิตที่ถูกแฮกแล้วกลายเป็นฝ่ายเดียวกัน
                if (bowTarget && !bowTarget.dead && bowTarget.side !== p.side) { applyDamage(room, bowTarget, p.dmg, p.tx, p.ty); hit = true; }
                room.effects.push({ type: 'bow_hit', x: p.tx, y: p.ty, s: p.side });
            } else {
                // mage, cannon, mortar — AOE ตามรัศมี [PERF] grid-based
                const aoeCands = grid ? queryGrid(grid, p.tx, p.ty, p.radius) : room.units;
                for (let ai = 0; ai < aoeCands.length; ai++) {
                    const u = aoeCands[ai];
                    if (u.side !== p.side && !u.dead) {
                        const d = Math.hypot(u.x - p.tx, u.y - p.ty);
                        if (d <= p.radius) { applyDamage(room, u, p.dmg, p.tx, p.ty); hit = true; }
                    }
                }
            }

            if (p.type === 'sniper' && !p.targetId && !hit) {
                const enemyBaseX = p.side === 'left' ? WORLD_W - 100 : 100;
                if (Math.abs(p.tx - enemyBaseX) < 50) {
                    const targetSide = p.side === 'left' ? 'right' : 'left';
                    room.bases[targetSide] -= p.dmg;
                    room.effects.push({ type: 'dmg', x: p.tx, y: p.ty, val: p.dmg });
                    baseHitEffects(room, 'sniper', p.tx, p.ty, p.side);

                    if (room.bases[targetSide] <= 0) {
                        if (room.mode === 'sandbox') {
                            room.bases[targetSide] = 1000;
                            room.effects.push({ type: 'text', x: enemyBaseX, y: WORLD_H / 2, val: 'RESET', color: '#fff' });
                        } else if (room.mode === 'survival') {
                            if (targetSide === 'left') endGameSurvival(room);
                            else room.bases.right = 99999;
                        } else {
                            endGame(room, p.side);
                        }
                    }
                }
            }

            // Mortar/cuscher hitting base (no targetId = aimed at base)
            if ((p.type === 'mortar' || p.type === 'cuscher') && !p.targetId && !hit) {
                const enemyBaseX = p.side === 'left' ? WORLD_W - 100 : 100;
                if (Math.abs(p.tx - enemyBaseX) < 120) {
                    const targetSide = p.side === 'left' ? 'right' : 'left';
                    room.bases[targetSide] -= p.dmg;
                    room.effects.push({ type: 'dmg', x: p.tx, y: p.ty, val: p.dmg });
                    baseHitEffects(room, p.type, p.tx, p.ty, p.side);
                    if (room.bases[targetSide] <= 0) {
                        if (room.mode === 'sandbox') { room.bases[targetSide] = 1000; }
                        else if (room.mode === 'survival') { if (targetSide === 'left') endGameSurvival(room); else room.bases.right = 99999; }
                        else endGame(room, p.side);
                    }
                }
            }

            if (p.type === 'mage' || p.type === 'cannon') { room.effects.push({ type: 'aoe', x: p.tx, y: p.ty, r: p.radius, t: p.type, s: p.side }); }
            // ── Mortar main blast + spawn Cuscher sub-projectiles ──
            if (p.type === 'mortar') {
                room.effects.push({ type: 'aoe', x: p.tx, y: p.ty, r: p.radius, t: 'mortar', s: p.side });
                const cCount = p.cuscherCount || SPECS.mortar.cuscherCount;
                const cDmg   = p.cuscherDmg   || SPECS.mortar.cuscherDmg;
                const cR     = p.cuscherRadius || SPECS.mortar.cuscherRadius;
                for (let ci = 0; ci < cCount; ci++) {
                    const ang  = (Math.PI * 2 / cCount) * ci + (Math.random() - 0.5) * 1.2;
                    const dist = 55 + Math.random() * 75;
                    const cx   = Math.max(60, Math.min(WORLD_W - 60, p.tx + Math.cos(ang) * dist));
                    const cy   = Math.max(60, Math.min(WORLD_H - 60, p.ty + Math.sin(ang) * dist));
                    room.projectiles.push({
                        x: p.tx, y: p.ty, targetId: null, tx: cx, ty: cy,
                        speed: 11, dmg: cDmg, radius: cR,
                        type: 'cuscher', side: p.side, startX: p.tx, startY: p.ty
                    });
                }
            }
            // ── Cuscher secondary explosion ──
            if (p.type === 'cuscher') {
                room.effects.push({ type: 'aoe', x: p.tx, y: p.ty, r: p.radius, t: 'cuscher', s: p.side });
                const cAoeCands = grid ? queryGrid(grid, p.tx, p.ty, p.radius + GRID_CELL) : room.units;
                for (let ci = 0; ci < cAoeCands.length; ci++) {
                    const u = cAoeCands[ci];
                    if (u.side !== p.side && !u.dead) {
                        if (Math.hypot(u.x - p.tx, u.y - p.ty) <= p.radius) applyDamage(room, u, p.dmg, p.tx, p.ty);
                    }
                }
            }
            room.projectiles.splice(i, 1);
        } else {
            const angle = Math.atan2(dy, dx);
            p.x += Math.cos(angle) * p.speed; p.y += Math.sin(angle) * p.speed;
        }
    }
}

function runBotLogic(room, bot) {
    const now = Date.now();

    // Auto-upgrade: upgrade when energy is well above threshold
    if (bot.energyLevel < 5) {
        const upgCost = UPGRADE_COSTS[bot.energyLevel];
        const _isAutoUp = !!bot.isAuto;
const _isHumanUp = !bot.isBot;
const upgReserve = _isAutoUp ? 80 : (_isHumanUp ? 80 : (room.difficulty === 'hard' ? 30 : room.difficulty === 'normal' ? 80 : 220));
const upgChance = _isAutoUp ? 0.8 : (_isHumanUp ? 0.7 : (room.difficulty === 'hard' ? 1.0 : room.difficulty === 'normal' ? 0.7 : 0.20));
if (bot.energy >= upgCost + upgReserve && Math.random() < upgChance) {
            bot.energy -= upgCost;
            bot.energyLevel++;
            io.to(room.id).emit('auto_upgrade', { pid: bot.pid });
            return;
        }
    }

    // Global cooldown — don't spam
    if (bot.globalCd && now < bot.globalCd) return;

    const settings = BOT_SETTINGS[room.difficulty] || BOT_SETTINGS.normal;
    // isAuto = ผู้เล่นเปิด auto-play, isBot = AI bot ที่ server สร้าง
    const isHuman = !bot.isBot;
    const isAuto  = !!bot.isAuto;
    const reactionChance = isAuto ? 0.95 : (isHuman ? 0.85 : (room.difficulty === 'hard' ? 0.95 : room.difficulty === 'normal' ? 0.65 : 0.30));
    const saveReserve    = isAuto ? 40   : (isHuman ? 60   : (room.difficulty === 'hard' ? 150  : room.difficulty === 'normal' ? 80   : 0));

    const planningSkill = isAuto ? 0.85 : (isHuman ? 0.70 : settings.planning);

if (!isHuman && Math.random() > settings.aggro) return;

    const botSide   = bot.side;
    const enemySide = botSide === 'left' ? 'right' : 'left';
    const myUnits   = room.units.filter(u => u.side === botSide && !u.dead);
    const enemies   = room.units.filter(u => u.side === enemySide && !u.dead);

    // Survival: enemies are always on the right
    const effectiveEnemies = room.mode === 'survival' ? room.units.filter(u => u.isZombie && !u.dead) : enemies;

    let counts = { melee:0, ranged:0, tank:0, assassin:0, pyro:0, freeze:0, healer:0, necro:0, hacker:0 };
    effectiveEnemies.forEach(e => {
        if (['sword','skeleton'].includes(e.type))                           counts.melee++;
        if (['bow','mage','cannon','sniper','exclusioner'].includes(e.type)) counts.ranged++;
        if (e.type==='tank')        counts.tank++;
        if (e.type==='assassin')    counts.assassin++;
        if (e.type==='pyro')        counts.pyro++;
        if (e.type==='freeze')      counts.freeze++;
        if (e.type==='healer')      counts.healer++;
        if (e.type==='necromancer') counts.necro++;
        if (e.type==='hacker')      counts.hacker++;
    });

    const myHealers = myUnits.filter(u=>u.type==='healer').length;
    const myTotal   = myUnits.length;
    const enemTotal = effectiveEnemies.length;

    // Filter out skeleton (can't spawn directly)
    const spawnableTypes = Object.keys(SPECS).filter(t => t !== 'skeleton');
    let affordable = spawnableTypes.filter(t => bot.energy >= SPECS[t].cost);
if (!isHuman && !isAuto && settings.preferCheap) affordable = affordable.filter(t => SPECS[t].cost <= 160);

    if (affordable.length === 0) return; // nothing affordable, wait

    let bestChoice = null;

    if (Math.random() < reactionChance && Math.random() < planningSkill) {
        if      (myHealers === 0 && myTotal > 2 && bot.energy >= SPECS.healer.cost)        bestChoice = 'healer';
        else if (counts.hacker > 0 && bot.energy >= SPECS.warlock.cost)                    bestChoice = 'warlock';
        else if (counts.melee > 4  && bot.energy >= SPECS.pyro.cost)                       bestChoice = 'pyro';
        else if (counts.melee > 2  && bot.energy >= SPECS.mage.cost)                       bestChoice = 'mage';
        else if (counts.ranged > 3 && bot.energy >= SPECS.assassin.cost)                   bestChoice = 'assassin';
        else if (counts.tank >= 2  && bot.energy >= SPECS.sniper.cost)                     bestChoice = 'sniper';
        else if (counts.tank >= 1  && bot.energy >= SPECS.exclusioner.cost)                bestChoice = 'exclusioner';
        else if (counts.assassin > 1 && bot.energy >= SPECS.sword.cost)                    bestChoice = 'sword';
        else if (counts.pyro > 1   && bot.energy >= SPECS.freeze.cost)                     bestChoice = 'freeze';
        else if (counts.necro > 0  && bot.energy >= SPECS.cannon.cost)                     bestChoice = 'cannon';
        else if (enemTotal > 5     && bot.energy >= SPECS.warlock.cost)                    bestChoice = 'warlock';
        else if (counts.melee > 3  && bot.energy >= SPECS.mortar.cost)                     bestChoice = 'mortar';
        else if (myTotal < enemTotal * 0.6 && bot.energy >= SPECS.sword.cost)              bestChoice = 'sword';
        else if (bot.energy < saveReserve)                                                  return;
    }

    // Weighted random filler
    if (!bestChoice) {
        if (bot.energy < saveReserve) return;
        const weighted = affordable.flatMap(t => {
            const cost = SPECS[t].cost;
            if (isAuto) {
                if (t === 'sword')  return [t,t,t];
                if (t === 'bow')    return [t,t,t];
                if (t === 'healer') return [t,t];
                if (t === 'mage')   return [t,t];
                if (t === 'tank')   return [t,t];
                if (t === 'pyro')   return [t,t];
                return [t];
            }
            if (cost <= 50)  return [t,t,t,t];
            if (cost <= 160) return [t,t];
            return [t];
        });
        bestChoice = weighted[Math.floor(Math.random() * weighted.length)];
    }

    if (bestChoice) {
        const prevCount = room.units.filter(u => u.side === botSide && !u.dead).length;
        spawnUnit(room, bot, bestChoice);
        const newCount = room.units.filter(u => u.side === botSide && !u.dead).length;
        // [NEW] ส่ง auto_spawn_float event ให้ client แสดง floating emoji
        if (newCount > prevCount && isAuto) {
            io.to(bot.id).emit('auto_spawn_float', { type: bestChoice });
        }
        bot.globalCd = now + (isAuto ? 600 + Math.random() * 900 : isHuman ? 400 + Math.random() * 800 : 800 + Math.random() * 1500);
    }
}

function spawnUnit(room, player, type, forceSide = null) {
    if (!SPECS[type]) return;

    // Card levels apply in every mode; Survival buffs are layered on top when present.
    const spawnBuffs = room.mode === 'survival' ? (room.activeBuffs || {}) : null;
    const bS = applyBuffsToSpawn(type, spawnBuffs, false, player.cardLevels);

    // [NEW v4.1] Wave 30+ passive buff สำหรับผู้เล่น — ทุกตัวแกร่งขึ้นตามเวฟ
    if (room.mode === 'survival' && room.wave >= 15) {
        const playerWaveBoost = 1 + (room.wave - 14) * 0.05; // +5% ต่อเวฟหลัง 15
        bS.hp  = Math.round(bS.hp  * playerWaveBoost);
        bS.dmg = Math.round(bS.dmg * playerWaveBoost);
    }

    // Runtime cost — applies cost_down / cost_sword / cost_ranged buffs at spend time
    const b = room.activeBuffs || {};
    let runtimeCost = SPECS[type].cost;
    if (b.cost_down) runtimeCost = Math.round(runtimeCost * b.cost_down);
    if (type === 'sword' && b.cost_sword) runtimeCost = Math.round(runtimeCost * b.cost_sword);
    if (['bow','mage','sniper','freeze','exclusioner'].includes(type) && b.cost_ranged) runtimeCost = Math.round(runtimeCost * b.cost_ranged);
    // [NEW] Loadout Check: ห้ามเกิดถ้าไม่ได้อยู่ใน deck (ยกเว้น Sandbox / Zombie / Skeleton)
    if (room.mode !== 'sandbox' && type !== 'skeleton' && !player.isBot) {
        if (Array.isArray(player.loadout) && player.loadout.length > 0) {
            if (!player.loadout.includes(type)) return;
        }
    }

    if (room.mode !== 'sandbox' && player.energy < runtimeCost) return;

    const spawnSide = forceSide || player.side;
    const limit = effectiveLimit(type, room);
    const currentCount = room.units.filter(u => u.side === spawnSide && u.type === type && u.owner === player.id && !u.isHacked && !u.dead).length;
    if (limit && currentCount >= limit) return;

    const now = Date.now();
    if (!player.cooldowns) player.cooldowns = {};
    if (player.cooldowns[type] && now < player.cooldowns[type]) return;

    if (type === 'skeleton') return; // skeletons only spawned by necromancer

    // [v2.8] spawn count ลดลงทั้งหมด
    const count = type === 'cannon' ? 1 : (type === 'tank' ? 2 : (type === 'exclusioner' ? 1 : (type === 'necromancer' ? 1 : (type === 'warlock' ? 2 : (type === 'mortar' ? 1 : 2)))));

    // [FIX] Global unit cap — เช็คก่อนหักพลังงาน เพื่อไม่ให้เสียพลังงานฟรี
    const sideUnitCount = room.units.filter(u => u.side === spawnSide && !u.isZombie && u.type !== 'skeleton' && !u.isHacked && !u.dead).length;
    const slotsRemaining = MAX_PLAYER_UNITS_PER_SIDE - sideUnitCount;
    if (slotsRemaining <= 0) return; // เต็มแล้ว ไม่หักพลังงาน
    // สปอนได้เท่าที่มีช่องเหลือ (เช่น เหลือ 1 slot แต่ต้องสปอน 2 → สปอนแค่ 1)
    const actualCount = Math.min(count, slotsRemaining);

    if (room.mode !== 'sandbox') {
        player.energy -= runtimeCost;
    }

    // [FIX] Scale cooldown by simSpeed — เกมเร่งความเร็ว (survival/bot ใช้ simSpeed>1) ต้องให้คูลดาวน์เรียกตัวละครสั้นลงตามสัดส่วน
    // มิฉะนั้น cooldown จะยึดตาม Date.now() เวลาจริงเสมอ ไม่ลดตามความเร็วเกมที่เร่งขึ้น
    player.cooldowns[type] = now + Math.max(1, (bS.spawnCd || 4000) / (room.simSpeed || 1));
    const batchId = Date.now() + Math.random();

    for (let i = 0; i < actualCount; i++) {
        let u = {
            id: `${batchId}_${i}`, type, side: spawnSide, color: player.color, owner: player.id,
            x: spawnSide === 'left' ? 95 : WORLD_W - 95, y: (WORLD_H / 2) + (Math.random() * 200 - 100),
            hp: bS.hp, dmg: bS.dmg, range: bS.range, speed: bS.speed, size: bS.size,
            atkRate: bS.atkRate, radius: bS.radius,
            jumpCd: bS.jumpCd || SPECS[type].jumpCd || 7000,
            lastAttack: 0, dead: false, action: 'idle', jumpReadyTime: 0, aiming: false, aimStartTime: 0, aimTargetId: null,
            charging: (type === 'tank'), chargeTargetId: null, chargeAngle: null, stunEndTime: 0,
            mageShield: (type === 'mage'), invincibleTime: 0,
            bounces: bS.bounces || SPECS[type].bounces,
            maxSkeletons: bS.maxSkeletons || SPECS[type].maxSkeletons,
            aoeWidth: bS.aoeWidth || (type === 'pyro' ? 45 : undefined),
            bounceCount: bS.bounceCount || SPECS[type].bounceCount,
            slashDmg: bS.slashDmg || SPECS[type].slashDmg,
            slashRadius: bS.slashRadius || SPECS[type].slashRadius,
            slashCd: 0,
            cuscherDmg: bS.cuscherDmg || (SPECS[type] ? SPECS[type].cuscherDmg : undefined),
            cuscherRadius: bS.cuscherRadius || (SPECS[type] ? SPECS[type].cuscherRadius : undefined),
            cuscherCount: bS.cuscherCount || (SPECS[type] ? SPECS[type].cuscherCount : undefined),
        };
        room.units.push(u);
    }
}

function endGame(room, winner) {
    room.status = 'finished'; io.to(room.id).emit('game_over', { winner });
    setTimeout(() => {
        if (rooms[room.id]) {
            // [CLEANUP] ล้างข้อมูลทั้งหมดก่อน delete
            room.units = []; room.projectiles = []; room.effects = [];
            if (room._unitMap) { room._unitMap.clear(); room._unitMap = null; }
            if (room.voteTimer) { clearTimeout(room.voteTimer); room.voteTimer = null; }
            delete rooms[room.id];
        }
    }, 3000);
}

function forceStartGame(roomId) {
    const r = rooms[roomId];
    if (r && r.status === 'waiting') {
        r.status = 'playing'; r.autoStartTimer = null; io.to(roomId).emit('start_game', { players: r.players, mode: r.mode });
    }
}

// ============ SURVIVAL MODE ============
function getZombieCount(wave, playerCount) {
    // [BALANCED v6.0] สมดุลที่แท้จริงสำหรับ 1-8 คน
    // แนวคิด: zombie ต่อคน = คงที่ (สมดุลต่อหัว) + bonus นิดหน่อยสำหรับ multi
    // 1P → zombie พอดี 1 คนสู้ได้, 8P → zombie มากขึ้น แต่ไม่เป็น 8x
    //
    // zombiesPerPlayer = base + wave scaling (ลดตาม playerCount เพื่อให้ solo ไม่หนัก)
    // ยิ่งมีคนมาก → zombiesPerPlayer ลดลง (แชร์ภาระ)
    const soloBase      = 4;           // 1P เริ่มต้นที่ 4 ตัว/เวฟ
    const soloPerWave   = 0.30;        // 1P เพิ่ม 0.30 ตัวต่อเวฟ
    // ยิ่งผู้เล่นมาก → ลด per-player scaling แต่ไม่ถึง 0
    const perPlayerScale = Math.max(0.55, 1 - (playerCount - 1) * 0.07); // 1P=1.0, 4P=0.79, 8P=0.55
    const perPlayer     = (soloBase + wave * soloPerWave) * perPlayerScale;
    const total         = Math.round(perPlayer * playerCount);
    // clamp: ต่ำสุด playerCount*2, สูงสุด 60
    return Math.min(Math.max(total, playerCount * 2), 60);
}

// ── Zombie-side one-time buffs (not player buffs) ──────────────────────────
// Applied once per trigger, non-stackable
const ZOMBIE_BUFF_NAMES = { armor: false, damage: false, speed: false };

function applyZombieJesterBuff(room, buffType) {
    if (!room.zombieBuffs) room.zombieBuffs = { armor: false, damage: false, speed: false };
    if (room.zombieBuffs[buffType]) return; // already applied, non-stackable
    room.zombieBuffs[buffType] = true;
    io.to(room.id).emit('jester_buff', { buffType });
}

function getZombieTypePool(wave) {
    // [v7] สัดส่วน sword/bow มากกว่าเสมอ — elite units มีได้แต่เป็นส่วนน้อย
    // ใช้ weighted pool: ตัวธรรมดามี weight สูงกว่า ตัวโหดมี weight ต่ำกว่า
    if (wave <= 3)  return ['sword','sword','sword','sword','sword'];
    if (wave <= 6)  return ['sword','sword','sword','bow','bow'];
    if (wave <= 10) return ['sword','sword','sword','bow','bow','tank','freeze'];
    if (wave <= 14) return ['sword','sword','sword','bow','bow','tank','mage','pyro'];
    if (wave <= 18) return ['sword','sword','sword','bow','bow','tank','mage','freeze','cannon','assassin'];
    if (wave <= 24) return ['sword','sword','sword','bow','bow','tank','mage','cannon','pyro','freeze','assassin','exclusioner'];
    // wave 25+ — elite mix แต่ยังมี sword/bow เยอะ
    return ['sword','sword','sword','bow','bow','tank','mage','cannon','pyro','freeze','assassin','exclusioner','necromancer','mortar'];
}

function spawnZombieWave(room) {
    const wave = room.wave;
    const pc = Math.max(1, room.players.filter(p => !p.isBot && p.connected).length);
    const typePool = getZombieTypePool(wave);
const _diff = room.difficulty || 'normal';
const _diffCount = _diff === 'hard' ? 1.35 : _diff === 'easy' ? 0.70 : 1.0;
const _diffStat = _diff === 'hard' ? 1.30 : _diff === 'easy' ? 0.75 : 1.0;

    // ── [BALANCED v7] Dynamic balance: หลัง wave 5 ปรับ zombie ตามกำลังผู้เล่น ──
    // นับจำนวนยูนิตผู้เล่นที่มีชีวิตอยู่ (ฝั่งซ้ายทั้งหมด ไม่รวม skeleton/hacked)
    const playerUnitCount = room.units.filter(u =>
        u.side === 'left' && !u.dead && !u.isZombie && u.type !== 'skeleton'
    ).length;

    let count;
    if (wave > 5) {
        // Dynamic mode: zombie = playerUnitCount * ratio + wave_base
        // ratio 1.0 = สมดุลสองฝ่าย, เราใช้ 0.95-1.05 เพื่อท้าทายแต่ไม่ท่วม
        // min จาก getZombieCount เพื่อไม่ให้น้อยเกิน (ถ้าผู้เล่น spawn น้อย)
        const baseFromWave  = getZombieCount(wave, pc);          // minimum floor
        const dynamicTarget = Math.round(playerUnitCount * 1.05); // 5% มากกว่าผู้เล่น
        // เอาค่าระหว่าง floor กับ dynamic แล้ว cap ที่ 70
        count = Math.min(Math.max(dynamicTarget, baseFromWave), 150);
    } else {
        // wave 1-5: ใช้ formula เดิม ให้เริ่มต้นง่ายก่อน
        count = getZombieCount(wave, pc);
    }

    // ── HP/DMG/SPD scaling ──
    count = Math.max(1, Math.round(count * _diffCount));
const statScale = Math.min(1.0, 0.72 + (pc - 1) * 0.04); // 1P=0.72 … 8P=1.0
    const hpMult  = (1 + (wave - 1) * 0.07)  * statScale;
    const spdMult = Math.min((1 + (wave - 1) * 0.016) * statScale, room.endless ? 2.5 : 1.35);
    const dmgMult = (1 + (wave - 1) * 0.065) * statScale;

    // ── HP ยังปรับตาม playerUnitCount หลัง wave 5 (zombie แข็งขึ้นถ้าผู้เล่นแกร่ง) ──
    // ถ้า playerUnitCount > 30 → zombie HP +ไม่เกิน 25% เพื่อไม่ให้ถล่มง่ายเกิน
    const armyBonus = wave > 5 ? Math.min(1.25, 1 + Math.max(0, playerUnitCount - 15) * 0.008) : 1;

    // Wave 15+ boost; Endless: accelerate past wave 30
    const waveBoostMult = wave >= 15 ? 1 + (wave - 14) * (room.endless ? 0.18 : 0.12) : 1;

    // Apply zombie self-buffs from Jester
    const zb = room.zombieBuffs || {};
    const zArmorMult = zb.armor  ? 1.5 : 1;
    const zDmgMult   = zb.damage ? 1.5 : 1;
    const zSpdMult   = zb.speed  ? 1.5 : 1;

    const isBossWave   = (wave % 10 === 0 && wave > 0);
    const isJesterWave = (wave % 20 === 0 && wave > 0);

    // [NEW] Reset all player units to their base position at wave start
    for (let _ui = 0, _ul = room.units.length; _ui < _ul; _ui++) { const u = room.units[_ui];
        if (u.side === 'left' && !u.dead) {
            u.x = 95 + Math.random() * 40;
            u.y = (WORLD_H / 2) + (Math.random() * 200 - 100);
            u.action = 'idle';
            u.stunEndTime = 0;
            u.aiming = false;
            u.charging = (u.type === 'tank');
            if (u.type === 'tank') { u.chargeTargetId = null; u.chargeAngle = null; } // [v4] reset target on new wave
        }
    }

    // [v2.9] Hard cap — zombie ฝั่งขวาต้องไม่เกิน MAX_PLAYER_UNITS_PER_SIDE
    const aliveZombies = room.units.filter(u => u.side === 'right' && !u.dead).length;
    const zombieSlots = Math.max(0, MAX_PLAYER_UNITS_PER_SIDE - aliveZombies);
    const spawnCount = Math.min(count, zombieSlots);

    // [v7] จำกัด elite units ไม่เกิน 30% ของ spawnCount (ไม่นับ boss)
    const ELITE_TYPES = new Set(['cannon','exclusioner','necromancer','mortar','assassin','mage']);
    const eliteCap = Math.max(1, Math.floor(spawnCount * 0.30));
    let eliteSpawned = 0;

    for (let i = 0; i < spawnCount; i++) {
        let type = typePool[Math.floor(Math.random() * typePool.length)];
        // ถ้า elite เต็ม cap แล้ว → เปลี่ยนเป็น sword หรือ bow แทน
        if (ELITE_TYPES.has(type) && eliteSpawned >= eliteCap && !isBossWave && !isJesterWave) {
            type = Math.random() < 0.6 ? 'sword' : 'bow';
        }
        if (ELITE_TYPES.has(type)) eliteSpawned++;
        let spec = SPECS[type];
        const isBoss = isBossWave && i === 0;
        const isJester = isJesterWave && i === 0;

        if (isJester) { type = 'warlock'; spec = SPECS.warlock; } // Jester uses warlock base
        else if (isBoss) { type = 'tank'; spec = SPECS.tank; }

        const zombie = {
            id: `z_${wave}_${i}_${Date.now()}`,
            type: isJester ? 'jester' : type,
            side: 'right',
            color: isJester ? '#800080' : (isBoss ? '#3d0000' : '#1e7a1e'),
            owner: 'zombie',
            x: WORLD_W - 120 - Math.random() * 120,  // [FIX] เกิดใกล้ฐานขวา (1360-1480)
            y: 80 + Math.random() * (WORLD_H - 160),
            hp:    Math.round(spec.hp    * hpMult  * armyBonus * _diffStat * zArmorMult * waveBoostMult * (isJester ? 8 : isBoss ? 5 : 1)),
            dmg:   Math.round(spec.dmg   * dmgMult * zDmgMult   * _diffStat * waveBoostMult * (isJester ? 2 : isBoss ? 1.5 : 1)),
            range: isJester ? 350 : spec.range,
            speed: (isJester ? spec.speed * 0.6 : isBoss ? spec.speed * 0.7 : spec.speed) * spdMult * zSpdMult,
            size:  isJester ? 60 : isBoss ? 55 : spec.size,
            atkRate: isJester ? 2500 : spec.atkRate,
            radius: isJester ? 120 : (spec.radius || 0),
            lastAttack: 0, action: 'idle', dead: false,
            aiming: false, aimStartTime: 0, aimTargetId: null,
            charging: false, stunEndTime: 0, mageShield: false, invincibleTime: 0, jumpReadyTime: 0,
            isZombie: true, isBoss: isBoss || isJester, isJester,
            lastSummon: 0,
            // Jester-specific: tracks which buffs it has thrown
            jesterBoxesCast: isJester ? { armor: false, damage: false, speed: false } : undefined,
            jesterBoxCd: 0,
            bounceCount: isJester ? 15 : undefined,
            slashDmg: isJester ? Math.round(spec.dmg * dmgMult * 2.5) : undefined,
            slashRadius: isJester ? 120 : undefined,
            slashCd: 0
        };
        room.units.push(zombie);
    }

    io.to(room.id).emit('survival_wave', { wave, count: spawnCount, isBoss: isBossWave, isJester: isJesterWave });
}

function spawnBossMinions(room, boss, now) {
    const pool = ['sword', 'sword', 'bow', 'tank'];
    const summonCount = Math.min(2 + Math.floor(room.wave / 8), 4);
    for (let i = 0; i < summonCount; i++) {
        const t = pool[Math.floor(Math.random() * pool.length)];
        const sp = SPECS[t];
        room.units.push({
            id: `bm_${now}_${i}_${Math.random().toString(36).substr(2,4)}`,
            type: t, side: 'right', color: '#660000', owner: 'zombie',
            x: boss.x + (Math.random() * 120 - 60),
            y: Math.max(80, Math.min(WORLD_H - 80, boss.y + (Math.random() * 100 - 50))),
            hp: sp.hp, dmg: sp.dmg, range: sp.range, speed: sp.speed * 1.1, size: sp.size,
            lastAttack: 0, dead: false, action: 'idle', jumpReadyTime: 0,
            aiming: false, aimStartTime: 0, aimTargetId: null, charging: false,
            stunEndTime: 0, mageShield: false, invincibleTime: 0, isZombie: true
        });
    }
    room.effects.push({ type: 'aoe', x: boss.x, y: boss.y, r: 90, t: 'impact', s: boss.side });
    room.effects.push({ type: 'text', x: boss.x, y: boss.y - 60, val: 'SUMMON!', color: '#ff4444' });
}

function updateSurvival(room) {
    if (room.status !== 'playing') return;
    if (room.bases.left <= 0) { endGameSurvival(room); return; }
    if (room.voting) return;

    const zombiesAlive = room.units.filter(u => u.side === 'right' && !u.dead && !u.isHacked).length;

    if (zombiesAlive > 0) {
        room.votingScheduled = false;
        if (room.nextWaveTime && !room.voting) room.nextWaveTime = null;

        // [NEW] 30-second wave time limit (skip for Boss/Jester waves)
        const isBossWave   = (room.wave % 10 === 0 && room.wave > 0);
        const isJesterWave = (room.wave % 20 === 0 && room.wave > 0);
        if (!isBossWave && !isJesterWave) {
            if (!room.waveTimeRemaining) {
                // [BALANCED v4.0] ปรับ deadline ตาม wave — เวฟต้นสั้นกว่า, เวฟหลังนานกว่า
                const baseDeadline = Math.min(30000 + room.wave * 1500, 65000); // 30s-65s scaling — faster wave turnover
                room.waveTimeRemaining = baseDeadline;
                room.waveDeadlineMax = Math.round(baseDeadline / 1000); // store seconds for client
                io.to(room.id).emit('wave_deadline', { duration: baseDeadline });
            }
            const simSpeed = room.simSpeed || 1;
            room.waveTimeRemaining -= 50 * simSpeed;
            if (room.waveTimeRemaining <= 0) {
                // Time up — force next wave immediately (existing zombies stay + new ones spawn)
                room.waveTimeRemaining = null;
                room.wave++;
                room.votingScheduled = false;
                spawnZombieWave(room);
            }
        }
        return;
    }

    // Wave cleared — reset deadline
    room.waveTimeRemaining = null;

    // [NEW v6] +50 energy bonus ทุกผู้เล่นเมื่อเคลียร์เวฟ (ยกเว้นเวฟ 0)
    if (room.wave > 0 && !room._waveClearBonusGiven) {
        room._waveClearBonusGiven = true; // ให้ครั้งเดียว
        const WAVE_CLEAR_BONUS = 50;
        room.players.forEach(p => {
            if (!p.isBot && p.connected) {
                const maxEng = (MAX_ENERGY_LEVELS[p.energyLevel] || 1500) + ((room.activeBuffs && room.activeBuffs.max_energy) || 0);
                p.energy = Math.min(p.energy + WAVE_CLEAR_BONUS, maxEng);
            }
        });
        io.to(room.id).emit('wave_clear_bonus', { amount: WAVE_CLEAR_BONUS, wave: room.wave });
    }

    if (room.wave === 0) {
        if (!room.nextWaveTime) room.nextWaveTime = 5000;
    } else if (room.wave >= 30 && !room.endless && !room.endlessVoting && !room.votingScheduled && !room.nextWaveTime) {
        // ── Wave 30 cleared & not yet in Endless → ask players to continue ──
        startEndlessVote(room);
        return;
    } else if (!room.votingScheduled && !room.nextWaveTime) {
        room.votingScheduled = true;
        // [v4.1] บัพทุก 5 เวฟ (เวฟ 5, 10, 15, 20, ...)
        // In Endless: vote every 3 waves instead
        const voteInterval = room.endless ? 3 : 5;
        if (room.wave > 0 && room.wave % voteInterval === 0) {
            startVoting(room);
        } else {
            // [v5] เพิ่มเวลาพัก 8 วิ เพื่อให้ผู้เล่นมีเวลาเตรียมตัว
            room.nextWaveTime = 8000;
        }
        return;
    }
    if (room.nextWaveTime) {
        // [FIX] scale by simSpeed so the between-wave countdown speeds up with the game
        room.nextWaveTime -= 50 * (room.simSpeed || 1);
        if (room.nextWaveTime <= 0) {
            room.wave++;
            room.nextWaveTime = null;
            room.votingScheduled = false;
            room.waveTimeRemaining = null;
            room.waveDeadlineMax = null;
            room._waveClearBonusGiven = false; // reset ให้เวฟใหม่รับ bonus ได้
            spawnZombieWave(room);
        }
    }
}

function startVoting(room) {
    if (room.voting) return;
    room.voting = true;
    if (!room.buffPickCounts) room.buffPickCounts = {};
    const pickCounts = room.buffPickCounts;

    // [FIX] Filter out buffs that have reached their maxPicks limit
    const humanPlayers = room.players.filter(p => !p.isBot);
    const allMaxLevel = humanPlayers.length > 0 && humanPlayers.every(p => p.energyLevel >= 5);

    const available = BUFF_LIST.filter(b => {
        // Exclude if pick limit reached
        if ((pickCounts[b.id] || 0) >= (b.maxPicks || 3)) return false;
        // [FIX] Exclude free_upgrade if all human players are at max energy level
        if (b.id === 'free_upgrade' && allMaxLevel) return false;
        // [FIX] Exclude double_limit if already picked (bool flag, picking again is useless)
        if (b.id === 'double_limit' && room.activeBuffs && room.activeBuffs.double_limit) return false;
        return true;
    });

    // Shuffle and pick 3 options
    const shuffled = [...available].sort(() => Math.random() - 0.5);
    const options = shuffled.slice(0, 3).map(({ id, icon, name, desc, maxPicks }) => ({ id, icon, name, desc, maxPicks: maxPicks || 3 }));
    room.voteOptions = options;
    room.voterMap = {};
    room.voteCounts = {};
    options.forEach(o => { room.voteCounts[o.id] = 0; });
    room.voteEndTime = Date.now() + 20000;

    // Send pickCounts for each option so client can show remaining picks
    const picksLeft = {};
    options.forEach(o => { picksLeft[o.id] = (o.maxPicks || 3) - (pickCounts[o.id] || 0); });

    io.to(room.id).emit('survival_vote_start', { options, endTime: room.voteEndTime, wave: room.wave + 1, picksLeft });
    if (room.voteTimer) clearTimeout(room.voteTimer);
    room._voteDeadline = Date.now() + 20000; // [FIX] track deadline for rejoin
    room.voteTimer = setTimeout(() => finalizeVote(room), 20000);
}

function finalizeVote(room) {
    if (!room.voting) return;
    let maxV = -1; let winners = [];
    room.voteOptions.forEach(o => {
        const v = room.voteCounts[o.id] || 0;
        if (v > maxV) { maxV = v; winners = [o.id]; }
        else if (v === maxV) winners.push(o.id);
    });
    const winnerId = winners[Math.floor(Math.random() * winners.length)];
    const buffDef = BUFF_LIST.find(b => b.id === winnerId);
    if (buffDef) {
        if (!room.activeBuffs) room.activeBuffs = {};
        buffDef.apply(room.activeBuffs, room);
        // [NEW] Track how many times this buff has been picked
        if (!room.buffPickCounts) room.buffPickCounts = {};
        room.buffPickCounts[winnerId] = (room.buffPickCounts[winnerId] || 0) + 1;
    }

    // Build remaining picks info to send to client
    const allPickCounts = room.buffPickCounts || {};
    const maxPicksMap = {};
    BUFF_LIST.forEach(b => { maxPicksMap[b.id] = b.maxPicks || 3; });

    io.to(room.id).emit('survival_vote_end', {
        winnerId, counts: room.voteCounts,
        buffName: buffDef ? buffDef.name : '?',
        buffIcon: buffDef ? buffDef.icon : '🎁',
        buffDesc: buffDef ? buffDef.desc : '',
        pickCounts: allPickCounts,
        maxPicks: maxPicksMap
    });
    // [FIX] Store buff history for rejoin restoration
    if (!room._buffHistory) room._buffHistory = [];
    if (buffDef) room._buffHistory.push({ id: winnerId, icon: buffDef.icon, name: buffDef.name, desc: buffDef.desc, wave: room.wave });

    // [FIX] Resume game quickly — voting=false ทันที, nextWave หลัง 3 วิ
    setTimeout(() => {
        room.voting = false;
        room.voteOptions = null;
        room.voterMap = null;
        room.voteCounts = null;
        room.voteTimer = null;
        room.votePopupAcks = new Set();
        // Set nextWaveTime หลัง 3 วิ (popup แสดง 3 วิ ก็พอ)
        // vote_popup_closed จะ override เป็น +3s ถ้า client ปิด popup เร็วกว่านี้
        // [FIX] nextWaveTime คือ "เวลาที่เหลือ" (ms) ไม่ใช่ timestamp — เดิมใช้ Date.now()+3000
        // ทำให้ค่าพองเป็นหลักล้านล้านและลดจนถึง 0 ไม่ทัน เวฟใหม่เลยไม่เกิดหลังโหวต buff
        if (!room.nextWaveTime) {
            room.nextWaveTime = 3000;
        }
        room.votePopupAcks = null;
    }, 3000);
}

// ── Endless Vote ─────────────────────────────────────────────────────────────
function startEndlessVote(room) {
    if (room.endlessVoting) return;
    room.endlessVoting   = true;
    room.endlessVoteMap  = {};   // socketId → 'yes'|'no'
    room.endlessVoteEnd  = Date.now() + 25000;
    io.to(room.id).emit('endless_vote_start', { wave: room.wave, endTime: room.endlessVoteEnd });
    if (room.endlessVoteTimer) clearTimeout(room.endlessVoteTimer);
    room.endlessVoteTimer = setTimeout(() => finalizeEndlessVote(room), 25000);
}

function finalizeEndlessVote(room) {
    if (!room.endlessVoting) return;
    room.endlessVoting = false;
    if (room.endlessVoteTimer) { clearTimeout(room.endlessVoteTimer); room.endlessVoteTimer = null; }

    const humans = room.players.filter(p => !p.isBot && p.connected);
    let yes = 0, no = 0;
    for (const p of humans) {
        const v = room.endlessVoteMap[p.id];
        if (v === 'yes') yes++;
        else             no++;  // ไม่โหวต = no โดย default
    }
    room.endlessVoteMap = null;

    const continueEndless = yes > no || (yes === 0 && no === 0);  // ถ้าไม่มีใครโหวต → เล่นต่อ
    io.to(room.id).emit('endless_vote_end', { continueEndless, yes, no });

    if (continueEndless) {
        room.endless = true;
        room.votingScheduled = false;
        room.nextWaveTime = 5000;
        io.to(room.id).emit('endless_start', { wave: room.wave });
    } else {
        endGameSurvival(room);
    }
}

// ── Endless Vote ─────────────────────────────────────────────────────────────
function startEndlessVote(room) {
    if (room.endlessVoting) return;
    room.endlessVoting   = true;
    room.endlessVoteMap  = {};
    room.endlessVoteEnd  = Date.now() + 25000;
    io.to(room.id).emit('endless_vote_start', { wave: room.wave, endTime: room.endlessVoteEnd });
    if (room.endlessVoteTimer) clearTimeout(room.endlessVoteTimer);
    room.endlessVoteTimer = setTimeout(() => finalizeEndlessVote(room), 25000);
}

function finalizeEndlessVote(room) {
    if (!room.endlessVoting) return;
    room.endlessVoting = false;
    if (room.endlessVoteTimer) { clearTimeout(room.endlessVoteTimer); room.endlessVoteTimer = null; }
    const humans = room.players.filter(p => !p.isBot && p.connected);
    let yes = 0, no = 0;
    for (const p of humans) {
        const v = room.endlessVoteMap ? room.endlessVoteMap[p.id] : undefined;
        if (v === 'yes') yes++;
        else             no++;
    }
    room.endlessVoteMap = null;
    const continueEndless = yes >= no;  // tie = yes; 0/0 = continue
    io.to(room.id).emit('endless_vote_end', { continueEndless, yes, no });
    if (continueEndless) {
        room.endless = true;
        room.votingScheduled = false;
        room.nextWaveTime = 5000;
        io.to(room.id).emit('endless_start', { wave: room.wave });
    } else {
        endGameSurvival(room);
    }
}

function endGameSurvival(room) {
    if (room.status === 'finished') return;
    room.status = 'finished';
    if (room.voteTimer) { clearTimeout(room.voteTimer); room.voteTimer = null; }
    room.voting = false;
    const elapsed = Math.floor((Date.now() - (room.startTime || Date.now())) / 1000);
    io.to(room.id).emit('game_over_survival', { wave: room.wave, seconds: elapsed });
    setTimeout(() => {
        if (rooms[room.id]) {
            // [CLEANUP] ล้างข้อมูลทั้งหมด
            room.units = []; room.projectiles = []; room.effects = [];
            if (room._unitMap) { room._unitMap.clear(); room._unitMap = null; }
            room.voteOptions = null; room.voterMap = null; room.voteCounts = null;
            delete rooms[room.id];
        }
    }, 30000); // keep 30s for rejoin
}
// ============ END SURVIVAL ============

function checkMatchQueue2v2() {
    while (matchQueue2v2.length >= 4) {
        const players = [matchQueue2v2.shift(), matchQueue2v2.shift(), matchQueue2v2.shift(), matchQueue2v2.shift()];
        const roomId = '2V2_' + Math.random().toString(36).substr(2, 5).toUpperCase();
        rooms[roomId] = {
            id: roomId, mode: '2v2', difficulty: 'normal', maxPlayers: 4, status: 'waiting',
            bases: { left: 700, right: 700 }, units: [], projectiles: [], effects: [],
            players: [], isAutoMatch: true, autoStartTime: Date.now() + 30000, autoStartTimer: true
        };
        const r = rooms[roomId];
        players.forEach((p, i) => {
            const side = i < 2 ? 'left' : 'right';
            r.players.push({ id: p.id, pid: p.pid, homePid: p.pid, name: p.name, side, ready: false, color: COLORS[i], energy: 0, energyLevel: 0, isBot: false, isAuto: false, cooldowns: {}, connected: true });
            const sock = io.sockets.sockets.get(p.id);
            if (sock) { sock.join(roomId); sock.emit('join_success', { roomId, isAuto: true }); }
        });
        io.to(roomId).emit('auto_match_timer', { seconds: 30 });
        updateLobby(roomId);
    }
}

function checkMatchQueue() {
    if (matchQueue.length >= 2) {
        const p1 = matchQueue.shift(); const p2 = matchQueue.shift();
        const roomId = "AUTO_" + Math.random().toString(36).substr(2, 5).toUpperCase();
        rooms[roomId] = {
            id: roomId, mode: '1v1', difficulty: 'normal', maxPlayers: 2, status: 'waiting', bases: { left: 700, right: 700 },
            units: [], projectiles: [], effects: [], players: [], isAutoMatch: true, autoStartTime: Date.now() + 30000, autoStartTimer: true
        };
        const r = rooms[roomId];
        // [EDITED] ส่ง persistentId ด้วย
        r.players.push({ id: p1.id, pid: p1.pid, homePid: p1.pid, name: p1.name, side: 'left', ready: false, color: COLORS[0], energy: 0, energyLevel: 0, isBot: false, isAuto: false, cooldowns: {}, connected: true });
        r.players.push({ id: p2.id, pid: p2.pid, homePid: p2.pid, name: p2.name, side: 'right', ready: false, color: COLORS[1], energy: 0, energyLevel: 0, isBot: false, isAuto: false, cooldowns: {}, connected: true });
        const p1Socket = io.sockets.sockets.get(p1.id); const p2Socket = io.sockets.sockets.get(p2.id);
        if (p1Socket) { p1Socket.join(roomId); p1Socket.emit('join_success', { roomId, isAuto: true }); }
        if (p2Socket) { p2Socket.join(roomId); p2Socket.emit('join_success', { roomId, isAuto: true }); }
        io.to(roomId).emit('auto_match_timer', { seconds: 30 });
        updateLobby(roomId);
    }
}

// [FIX] Helper: ออกจากทุกห้องเกมก่อน (ป้องกัน socket อยู่ 2 ห้องพร้อมกัน)
function _leaveAllRooms(socket) {
    for (const rid in rooms) {
        const r = rooms[rid];
        if (!r) continue;
        const idx = r.players.findIndex(p => p.id === socket.id && !p.isBot);
        if (idx === -1) continue;
        if (r.status === 'waiting') {
            r.players.splice(idx, 1);
            if (r.players.filter(p => !p.isBot).length === 0) delete rooms[rid];
            else updateLobby(rid);
        } else {
            r.players[idx].isBot = true;
            r.players[idx].connected = false;
            r.players[idx].pid = null;
            broadcastPlayersUpdate(rid);
        }
        socket.leave(rid);
    }
}

io.on('connection', (socket) => {

    // [NEW] Rejoin Check Event
    socket.on('check_rejoin', (myPid) => {
        if (!myPid) return;
        for (const rid in rooms) {
            const r = rooms[rid];
            if (r.status === 'playing' || r.status === 'waiting') {
                // [FIX] ข้าม slot ที่ pid=null (ออกจากเกมแบบ intentional แล้ว)
                const player = r.players.find(p => p.pid === myPid && p.pid !== null && !p.connected);
                if (player) {
                    player.id = socket.id;
                    player.connected = true;
                    player.isBot = false; // restore from bot
                    socket.join(rid);

                    if (r.status === 'playing') {
                        // Send everything the client needs to resume in one shot
                        socket.emit('rejoin_success', {
                            roomId: rid,
                            mode: r.mode,
                            players: r.players,
                            status: r.status,
                            mySide: player.side,
                            myPid: player.pid,
                            bases: r.bases,
                            wave: r.wave || 0,
                            activeBuffs: r.activeBuffs || {}
                        });
                    } else {
                        socket.emit('rejoin_success', {
                            roomId: rid, mode: r.mode, players: r.players, status: r.status
                        });
                        updateLobby(rid);
                    }
                    return;
                }
            }
        }
    });

    socket.on('exit_game', (rid) => {
        const r = rooms[rid];
        if (r) {
            const idx = r.players.findIndex(p => p.id === socket.id);
            if (idx !== -1) {
                if (r.status === 'waiting') {
                    // Lobby: remove player entirely
                    const name = r.players[idx].name;
                    r.players.splice(idx, 1);
                    console.log(`Player ${name} left lobby ${rid}`);
                    if (r.players.filter(p => !p.isBot).length === 0) {
                        delete rooms[rid]; // empty lobby → close
                    } else {
                        updateLobby(rid);
                    }
                } else {
                    // Playing: convert to bot so game continues
                    r.players[idx].isBot = true;
                    r.players[idx].connected = false;
                    r.players[idx].isAuto = false;
                    r.players[idx].pid = null; // prevent auto-rejoin after intentional exit
                    console.log(`Player ${r.players[idx].name} exited (converted to bot, pid cleared)`);
                    broadcastActiveRooms();
                    broadcastPlayersUpdate(rid);
                }
            }
            socket.leave(rid);
        }
    });

    socket.on('create_room', (data) => {
        // [FIX] ออกจากทุกห้องเก่าก่อน ป้องกัน socket อยู่ 2 ห้องพร้อมกัน
        _leaveAllRooms(socket);
        let roomId = Math.random().toString(36).substr(2, 5).toUpperCase();
        const isSurvival = data.mode === 'survival';
        const isSandbox = data.mode === 'sandbox';
        rooms[roomId] = {
            id: roomId, mode: data.mode, difficulty: data.difficulty || 'normal',
            maxPlayers: data.mode === '2v2' ? 4 : (isSurvival ? 8 : 2), // [NEW] 8 players for survival
            status: 'waiting',
            bases: (isSurvival || isSandbox) ? { left: 1000, right: 1000 } : { left: 700, right: 700 },
            units: [], projectiles: [], effects: [],
            players: [{
cardLevels: {},
loadout: Array.isArray(data.loadout) && data.loadout.length > 0 ? data.loadout : null, id: socket.id, pid: data.pid, name: data.name, side: (isSurvival || isSandbox) ? 'left' : '', ready: false, color: COLORS[0], energy: 0, energyLevel: 0, isBot: false, isAuto: false, cooldowns: {}, connected: true }],
            wave: 0, nextWaveTime: null, startTime: null, simSpeed: 1, speedVoteMap: {}
        };
        socket.join(roomId);
        if (data.mode === 'bot') {
            const r = rooms[roomId];
            r.players[0].side = 'left';
            r.players.push({ id: 'bot', name: 'AI Bot', side: 'right', ready: true, color: '#ff4400', energy: 0, energyLevel: 0, isBot: true, isAuto: false });
            socket.emit('room_created', { roomId, mode: 'bot' });
            updateLobby(roomId);
        }
        if (isSurvival) {
            socket.emit('room_created', { roomId, mode: 'survival' });
            updateLobby(roomId);
        } else if (isSandbox) {
            socket.emit('room_created', { roomId, mode: 'sandbox' });
            updateLobby(roomId);
        } else { socket.emit('room_created', { roomId }); updateLobby(roomId); }
    });

    socket.on('join_room', (data) => {
        const r = rooms[data.roomId.trim().toUpperCase()];
        if (r && r.status === 'waiting' && r.players.length < r.maxPlayers) {
            const usedColors = r.players.map(p => p.color);
            const autoSide = (r.mode === 'survival') ? 'left' : '';
            r.players.push({ id: socket.id, pid: data.pid, name: data.name, side: autoSide, ready: false, color: COLORS.find(c => !usedColors.includes(c)) || '#fff', energy: 0, energyLevel: 0, isBot: false, isAuto: false, cooldowns: {}, connected: true });
            socket.join(r.id); socket.emit('join_success', { roomId: r.id, mode: r.mode }); updateLobby(r.id);
        } else { socket.emit('error_msg', 'Unable to join (room not found or full)'); }
    });

    // ── Mid-game join: เข้าร่วมเกมที่กำลังเล่นอยู่ ─────────────────────────────
    // ถ้ามี slot ที่เป็น bot หรือ disconnected → takeover
    // Survival → เพิ่มผู้เล่นใหม่ถ้า < 8 คน
    socket.on('join_game', (data) => {
        const rid   = data.roomId?.trim().toUpperCase();
        const name  = data.name  || 'Player';
        const pid   = data.pid   || socket.id;
        const color = data.color || null;
        const r     = rooms[rid];
        if (!r) { socket.emit('error_msg', 'Room not found'); return; }
        if (r.status !== 'playing') { socket.emit('error_msg', 'This room has not started yet'); return; }

        // ── [FIX] Clean up stale entries for this socket/pid from ALL rooms ──
        // Prevents ghost players when a socket reconnects or joins a different slot
        // IMPORTANT: skip the current socket's OWN connected entry in THIS room
        // (it will be handled by alreadyConnected check below, not by the sweep)
        for (const otherRid in rooms) {
            const otherRoom = rooms[otherRid];
            if (!otherRoom) continue;
            for (let _ci = otherRoom.players.length - 1; _ci >= 0; _ci--) {
                const _cp = otherRoom.players[_ci];
                // Skip: current socket's connected entry in the TARGET room
                // (we handle this via alreadyConnected check — don't corrupt it)
                if (otherRid === rid && _cp.id === socket.id && !_cp.isBot && _cp.connected) continue;
                // Remove stale: same socket.id still alive in another room
                const sameSocket = _cp.id === socket.id && !_cp.isBot;
                // Same pid playing in a DIFFERENT room (can't be in two rooms)
                const samePidOtherRoom = otherRid !== rid && _cp.pid === pid && !_cp.isBot;
                if (sameSocket || samePidOtherRoom) {
                    _cp.isBot = true; _cp.connected = false; _cp.id = 'stale_' + _cp.id;
                    if (otherRid !== rid) broadcastPlayersUpdate(otherRid);
                }
            }
        }

        // ── Helper: pick color ─────────────────────────────────────────────────
        const _pickColor = () => {
            // [FIX] นับสีของทุก slot รวม bot/disconnected ด้วย ป้องกันสีซ้ำ
            const usedColors = r.players.filter(p => p.id !== socket.id).map(p => p.color);
            if (color && !usedColors.includes(color)) return color;
            return COLORS.find(c => !usedColors.includes(c)) || '#ffffff';
        };

        // ── 1. Rejoin own slot (pid matches current pid of slot) ──────────────
        const existing = r.players.find(p => p.pid === pid && (p.isBot || !p.connected));
        if (existing) {
            const _oldOwnerEx = existing.id;
            existing.id = socket.id; existing.connected = true; existing.isBot = false;
            existing.name = name;
            // [FIX] Clear unit ownership from old socket + reset energy/level for fresh start
            if (_oldOwnerEx && _oldOwnerEx !== socket.id) {
                r.units.forEach(u => { if (u.owner === _oldOwnerEx) u.owner = null; });
                existing.energy = 0;
                existing.energyLevel = 0;
                existing.cooldowns = {};
            }
            socket.join(rid);
            socket.emit('rejoin_success', _buildRejoinPayload(r, existing.side, existing.pid));
            broadcastActiveRooms(); broadcastPlayersUpdate(rid);
            return;
        }

        // ── 2. Reclaim original slot by homePid (A comes back after B used their slot) ──
        // homePid tracks the original owner regardless of who's playing now
        const homeSlot = r.players.find(p => p.homePid === pid && (p.isBot || !p.connected));
        if (homeSlot) {
            const _oldOwnerHome = homeSlot.id;
            homeSlot.id = socket.id; homeSlot.pid = pid; homeSlot.name = name;
            homeSlot.isBot = false; homeSlot.connected = true; homeSlot.isAuto = false;
            homeSlot.cooldowns = {};
            homeSlot.energy = 0;
            homeSlot.energyLevel = 0;
            // [FIX] Clear stale unit ownership so new player starts with clean counts
            if (_oldOwnerHome && _oldOwnerHome !== socket.id) {
                r.units.forEach(u => { if (u.owner === _oldOwnerHome) u.owner = null; });
            }
            socket.join(rid);
            socket.emit('rejoin_success', _buildRejoinPayload(r, homeSlot.side, pid));
            broadcastActiveRooms(); broadcastPlayersUpdate(rid);
            return;
        }

        // ── 3. Already connected in this room ────────────────────────────────
        const alreadyConnected = r.players.find(p => p.pid === pid && p.connected && !p.isBot);
        if (alreadyConnected) {
            // Check if player wants to MOVE to a different slot
            const myCurrentIdx = r.players.indexOf(alreadyConnected);
            const wantedIdx = (data.slotIdx !== undefined && data.slotIdx !== null && data.slotIdx !== 'new')
                ? parseInt(data.slotIdx) : null;
            const wantsDifferentSlot = wantedIdx !== null && !isNaN(wantedIdx) && wantedIdx !== myCurrentIdx;

            if (wantsDifferentSlot && r.players[wantedIdx]) {
                const targetSlot = r.players[wantedIdx];
                if (!targetSlot.isBot && targetSlot.connected) {
                    socket.emit('error_msg', 'This slot is already taken'); return;
                }
                // ── Slot swap: convert current slot to bot, take over target ──
                // Save current slot state so we don't lose it
                alreadyConnected.isBot = true;
                alreadyConnected.connected = false;
                alreadyConnected.isAuto = false;
                // Don't clear pid — so original owner can reclaim

                // Takeover target slot
                if (!targetSlot.homePid) targetSlot.homePid = targetSlot.pid;
                targetSlot.id = socket.id;
                targetSlot.pid = pid;
                targetSlot.name = name; // name applies to the NEW slot
                targetSlot.isBot = false; targetSlot.connected = true; targetSlot.isAuto = false;
                targetSlot.cooldowns = {};
                // Keep target slot's color + energy (slot continuity)

                socket.join(rid);
                socket.emit('rejoin_success', _buildRejoinPayload(r, targetSlot.side, pid));
                io.to(rid).emit('error_msg', `🔀 ${name} moved to ${targetSlot.side} side!`);
                broadcastActiveRooms(); broadcastPlayersUpdate(rid);
                return;
            }

            // Same slot or no specific slot — just update socket id (page refresh)
            alreadyConnected.id = socket.id;
            socket.join(rid);
            socket.emit('rejoin_success', _buildRejoinPayload(r, alreadyConnected.side, alreadyConnected.pid));
            return;
        }

        if (r.mode === 'survival') {
            // Survival: allow takeover by slotIdx OR add new player
            const slotIdxSurv = (data.slotIdx !== undefined && data.slotIdx !== null && data.slotIdx !== 'new')
                ? parseInt(data.slotIdx) : null;
            if (slotIdxSurv !== null && !isNaN(slotIdxSurv) && r.players[slotIdxSurv]) {
                const targeted = r.players[slotIdxSurv];
                if (targeted.isBot || !targeted.connected) {
                    if (!targeted.homePid) targeted.homePid = targeted.pid;
                    const _oldOwnerSurv = targeted.id;
                    const _isSurvNewPlayer = (targeted.pid !== pid && targeted.homePid !== pid);
                    targeted.id = socket.id; targeted.pid = pid; targeted.name = name;
                    targeted.isBot = false; targeted.connected = true; targeted.isAuto = false;
                    targeted.cooldowns = {};
                    if (_isSurvNewPlayer) { targeted.energy = 0; targeted.energyLevel = 0; }
                    // [FIX] Clear bot unit ownership — don't count toward new player's limit
                    if (_oldOwnerSurv && _oldOwnerSurv !== socket.id) {
                        r.units.forEach(u => { if (u.owner === _oldOwnerSurv) u.owner = null; });
                    }
                    socket.join(rid);
                    socket.emit('rejoin_success', _buildRejoinPayload(r, targeted.side, pid));
                    io.to(rid).emit('error_msg', `🎮 ${name} joined the game!`);
                    broadcastActiveRooms(); broadcastPlayersUpdate(rid);
                    return;
                }
            }
            // Add new player slot
            const humanCount = r.players.filter(p => !p.isBot && p.connected).length;
            if (humanCount >= 8) { socket.emit('error_msg', 'This game is already full (8 players)'); return; }
            r.players.push({ id: socket.id, pid, homePid: pid, name, side: 'left', ready: true, color: _pickColor(), energy: 0, energyLevel: 0, isBot: false, isAuto: false, cooldowns: {}, connected: true });
            socket.join(rid);
            socket.emit('rejoin_success', _buildRejoinPayload(r, 'left', pid));
            io.to(rid).emit('error_msg', `🎮 ${name} joined the game!`);
            broadcastActiveRooms(); broadcastPlayersUpdate(rid);
            return;
        }

        // ── 4. PvP: target exact slot by index, fallback to side search ────────
        const slotIdx = (data.slotIdx !== undefined && data.slotIdx !== null && data.slotIdx !== 'new')
            ? parseInt(data.slotIdx) : null;
        const side = data.side;
        let botSlot = null;

        if (slotIdx !== null && !isNaN(slotIdx) && r.players[slotIdx]) {
            // Direct slot targeting by index — most reliable
            const targeted = r.players[slotIdx];
            if (targeted.isBot || !targeted.connected) {
                botSlot = targeted;
            } else {
                socket.emit('error_msg', 'This slot is already taken'); return;
            }
        } else if (side) {
            // Fallback: find first available bot on side
            const sideLimit = r.mode === '2v2' ? 2 : 1;
            const sidePlayers = r.players.filter(p => p.side === side);
            botSlot = sidePlayers.find(p => p.isBot || !p.connected);
            if (!botSlot && sidePlayers.filter(p => !p.isBot && p.connected).length >= sideLimit) {
                socket.emit('error_msg', `${side} side is full`); return;
            }
        } else {
            socket.emit('error_msg', 'Please select a slot first'); return;
        }

        if (botSlot) {
            if (!botSlot.homePid) botSlot.homePid = botSlot.pid;
            const _oldOwnerId = botSlot.id; // capture before overwrite
            const _isNewPlayer = (botSlot.pid !== pid && botSlot.homePid !== pid);
            botSlot.id = socket.id; botSlot.pid = pid; botSlot.name = name;
            botSlot.isBot = false; botSlot.connected = true; botSlot.isAuto = false;
            botSlot.cooldowns = {};
            // [FIX] ผู้เล่นใหม่ (ไม่ใช่เจ้าของเดิม) → reset energy+level ให้เริ่มใหม่
            if (_isNewPlayer) { botSlot.energy = 0; botSlot.energyLevel = 0; }
            // [FIX] Clear ownership of bot's units → they still fight but don't count toward new player's limit
            if (_oldOwnerId && _oldOwnerId !== socket.id) {
                r.units.forEach(u => { if (u.owner === _oldOwnerId) u.owner = null; });
            }
            // Keep color (no mixed colors on field) + keep energy/energyLevel (slot continuity)
        } else {
            const newSide = side || 'left';
            r.players.push({ id: socket.id, pid, homePid: pid, name, side: newSide, ready: true, color: _pickColor(), energy: 0, energyLevel: 0, isBot: false, isAuto: false, cooldowns: {}, connected: true });
        }
        socket.join(rid);
        const mySide = botSlot ? botSlot.side : (side || 'left');
        socket.emit('rejoin_success', _buildRejoinPayload(r, mySide, pid));
        io.to(rid).emit('error_msg', `🎮 ${name} joined ${mySide} side!`);
        broadcastActiveRooms(); broadcastPlayersUpdate(rid);
    });

    // ── List active games: initial pull on connect ────────────────────────────
    socket.on('get_active_rooms', () => {
        broadcastActiveRooms(); // broadcast to all so everyone is in sync
    });

    // ── Get players in a specific room (for join modal preview) ──────────────
    socket.on('get_room_players', (roomId) => {
        const rid = (roomId || '').trim().toUpperCase();
        const r = rooms[rid];
        if (!r || r.status !== 'playing') {
            socket.emit('room_players', { error: 'ไม่พบห้องนี้หรือยังไม่ได้เล่น', rid });
            return;
        }
        const snap = r.players.map(p => ({
            name:      p.name,
            side:      p.side,
            color:     p.color,
            isBot:     p.isBot || !p.connected,
            connected: !!p.connected,
        }));
        socket.emit('room_players', { rid, mode: r.mode, players: snap, wave: r.wave || 0 });
    });


    socket.on('select_side', (d) => {
        const r = rooms[d.roomId]; if (!r || r.isAutoMatch || r.mode === 'survival') return;
        const p = r.players.find(x => x.id === socket.id);
        const limit = r.mode === '2v2' ? 2 : (r.mode === 'sandbox' ? 99 : 1);
        if (p && r.players.filter(x => x.side === d.side).length < limit) { p.side = d.side; p.ready = false; updateLobby(d.roomId); }
    });

    socket.on('select_color', (d) => {
        const r = rooms[d.roomId]; if (!r) return;
        if (!r.players.some(x => x.color === d.color && x.id !== socket.id)) {
            const p = r.players.find(x => x.id === socket.id); if (p) { p.color = d.color; updateLobby(d.roomId); }
        }
    });

    socket.on('change_room_code', (d) => {
        const r = rooms[d.roomId];
        const p = r && r.players.find(x => x.id === socket.id);

        // Only host (first player) can change code
        if (!r || p !== r.players[0]) return;

        // Validate new code format (5 char alphanumeric)
        const newCodeUppercase = d.newCode.toUpperCase();
        if (!newCodeUppercase || !/^[A-Z0-9]{5}$/.test(newCodeUppercase)) {
            socket.emit('change_code_error', { msg: 'Invalid code format (5 letters/numbers)' });
            return;
        }

        // Check if code already taken
        if (rooms[newCodeUppercase]) {
            socket.emit('change_code_error', { msg: 'Code already in use' });
            return;
        }

        // Move room to new ID and re-assign socket.io room membership
        const oldId = d.roomId;
        rooms[newCodeUppercase] = r;
        r.id = newCodeUppercase;
        // Transfer _lastUnitState if exists (delta compression must follow new key)
        if (r._lastUnitState) { /* already on r object, no action needed */ }
        // Join all connected players' sockets to the new socket.io room and leave old one
        r.players.forEach(pl => {
            try {
                const s = io.sockets.sockets.get(pl.id);
                if (s) {
                    s.join(newCodeUppercase);
                    s.leave(oldId);
                }
            } catch (err) {}
        });

        // Remove old room key
        delete rooms[oldId];

        // Notify all players in the new room about the change
        io.to(newCodeUppercase).emit('room_code_changed', { roomId: newCodeUppercase });
        // Update lobby information
        updateLobby(newCodeUppercase);
    });

    // New: toggle auto (player enables AI control for spawning)
    socket.on('toggle_auto', (d) => {
        const r = rooms[d.roomId]; if (!r) return;
        const p = r.players.find(x => x.id === socket.id);
        if (p) { p.isAuto = !p.isAuto; updateLobby(d.roomId); }
    });

    socket.on('toggle_ready', (rid) => {
        const r = rooms[rid]; if (!r) return;
        const p = r.players.find(x => x.id === socket.id); if (p) p.ready = !p.ready;
        updateLobby(rid);

        if (r.mode === 'survival') return; // Wait for host to start

        const hasL = r.players.some(x => x.side === 'left');
        const hasR = r.players.some(x => x.side === 'right');

        if (r.mode === 'sandbox') {
            if (r.players.length > 0 && r.players.every(x => x.ready)) {
                r.status = 'playing'; r.autoStartTimer = null;
                io.to(rid).emit('start_game', { players: r.players, mode: 'sandbox' });
            }
        } else {
            if (r.players.length >= 2 && r.players.every(x => x.ready && x.side) && hasL && hasR) {
                r.status = 'playing'; r.autoStartTimer = null;
                io.to(rid).emit('start_game', { players: r.players, mode: r.mode });
            }
        }
    });

    socket.on('start_survival', (rid) => {
        const r = rooms[rid]; if (!r || r.mode !== 'survival') return;
        // Only host (first player) can press start
        if (r.players.length === 0 || r.players[0].id !== socket.id) return;
        // All players must be ready before host can start
        if (!r.players.every(p => p.ready)) return;
        r.status = 'playing'; r.startTime = Date.now();
        io.to(rid).emit('start_game', { players: r.players, mode: 'survival' });
    });

    // ── Manual Start Game (for Sandbox / other modes when ready button is pressed) ──
    socket.on('start_game', (rid) => {
        const r = rooms[rid]; if (!r) return;
        const p = r.players.find(x => x.id === socket.id);
        if (!p || !p.ready) return;
        
        if (r.mode === 'sandbox') {
            r.status = 'playing'; r.autoStartTimer = null;
            io.to(rid).emit('start_game', { players: r.players, mode: 'sandbox' });
        } else if (r.mode !== 'survival') {
            const hasL = r.players.some(x => x.side === 'left');
            const hasR = r.players.some(x => x.side === 'right');
            if (r.players.length >= 2 && r.players.every(x => x.ready && x.side) && hasL && hasR) {
                r.status = 'playing'; r.autoStartTimer = null;
                io.to(rid).emit('start_game', { players: r.players, mode: r.mode });
            }
        }
    });

    // ── Interest Management: client รายงาน viewport bounds ทุก 500ms ──
    socket.on('update_viewport', (vp) => {
        for (const rid in rooms) {
            const r = rooms[rid];
            const p = r.players.find(x => x.id === socket.id);
            if (p) { p.vp = vp; break; }
        }
    });

    // ── Interest Management: client รายงาน viewport bounds ──
    socket.on('update_viewport', (vp) => {
        for (const rid in rooms) {
            const r = rooms[rid];
            const p = r.players.find(x => x.id === socket.id);
            if (p) { p.vp = vp; break; }
        }
    });

    socket.on('spawn_request', (d) => {
        const r = rooms[d.roomId];
        if (r && r.status === 'playing') {
            const p = r.players.find(x => x.id === socket.id);
            let sideToSpawn = p.side;
            if (r.mode === 'sandbox' && d.side) sideToSpawn = d.side;
            if (p) spawnUnit(r, p, d.type, sideToSpawn);
        }
    });

    socket.on('endless_vote_cast', (d) => {
        const r = rooms[d.roomId];
        if (!r || !r.endlessVoting) return;
        const choice = d.choice === 'yes' ? 'yes' : 'no';
        r.endlessVoteMap[socket.id] = choice;
        // Broadcast updated counts
        const humans = r.players.filter(p => !p.isBot && p.connected);
        const yes = Object.values(r.endlessVoteMap).filter(v => v === 'yes').length;
        const no  = Object.values(r.endlessVoteMap).filter(v => v === 'no').length;
        io.to(d.roomId).emit('endless_vote_update', { yes, no, total: humans.length });
        // Early finalize if everyone voted
        if (yes + no >= humans.length && r.endlessVoteTimer) {
            clearTimeout(r.endlessVoteTimer);
            r.endlessVoteTimer = null;
            finalizeEndlessVote(r);
        }
    });

    socket.on('endless_vote_cast', (d) => {
        const r = rooms[d.roomId];
        if (!r || !r.endlessVoting) return;
        const choice = d.choice === 'yes' ? 'yes' : 'no';
        if (!r.endlessVoteMap) r.endlessVoteMap = {};
        r.endlessVoteMap[socket.id] = choice;
        const humans = r.players.filter(p => !p.isBot && p.connected);
        const yes = Object.values(r.endlessVoteMap).filter(v => v === 'yes').length;
        const no  = Object.values(r.endlessVoteMap).filter(v => v === 'no').length;
        io.to(d.roomId).emit('endless_vote_update', { yes, no, total: humans.length });
        if (yes + no >= humans.length && r.endlessVoteTimer) {
            clearTimeout(r.endlessVoteTimer);
            r.endlessVoteTimer = null;
            finalizeEndlessVote(r);
        }
    });

    socket.on('cast_vote', (d) => {
        const r = rooms[d.roomId];
        if (!r || !r.voting || !r.voteOptions) return;
        const validId = r.voteOptions.find(o => o.id === d.buffId);
        if (!validId) return;
        // Remove old vote if changed
        const prev = r.voterMap[socket.id];
        if (prev && r.voteCounts[prev] > 0) r.voteCounts[prev]--;
        r.voterMap[socket.id] = d.buffId;
        r.voteCounts[d.buffId] = (r.voteCounts[d.buffId] || 0) + 1;
        // Broadcast updated counts to all
        io.to(d.roomId).emit('survival_vote_update', { counts: r.voteCounts, voter: socket.id, buffId: d.buffId });

        // Early finalize: if all connected human players have voted
        const connectedHumans = r.players.filter(p => !p.isBot && p.connected);
        const votedCount = Object.keys(r.voterMap).length;
        if (votedCount >= connectedHumans.length && r.voteTimer) {
            clearTimeout(r.voteTimer);
            r.voteTimer = null;
            finalizeVote(r);
        }
    });

    socket.on('vote_popup_closed', (roomId) => {
        const r = rooms[roomId];
        if (!r || r.voting) return;
        if (!r.votePopupAcks) r.votePopupAcks = new Set();
        r.votePopupAcks.add(socket.id);
        const connectedHumans = r.players.filter(p => !p.isBot && p.connected);
        // All humans confirmed popup closed → start countdown to next wave
        if (r.votePopupAcks.size >= connectedHumans.length && !r.nextWaveTime) {
            r.nextWaveTime = 3000;
            r.votePopupAcks = null;
        }
    });

    socket.on('surv_speed_vote', (d) => {
const r = rooms[d.roomId];
if (!r || (r.mode !== 'survival' && r.mode !== 'bot') || r.status !== 'playing') return;
const p = r.players.find(x => x.id === socket.id);
if (!p || p.isBot || !p.connected) return;
const spd = (d.speed === 3) ? 3 : (d.speed === 2) ? 2 : 1;
if (!r.speedVoteMap) r.speedVoteMap = {};
r.speedVoteMap[socket.id] = spd;
// bot mode: human คนเดียว กดแล้วมีผลทันที (needed=1)
const humans = r.players.filter(x => !x.isBot && x.connected);
const total = humans.length;
const needed = r.mode === 'bot' ? 1 : Math.max(1, Math.ceil(total * 0.6));
const counts = {1:0,2:0,3:0};
humans.forEach(h => { const v = r.speedVoteMap[h.id] || (r.simSpeed || 1); counts[v] = (counts[v]||0)+1; });
io.to(r.id).emit('surv_speed_vote_update', { counts, total, needed, current: r.simSpeed || 1 });
for (const s of [2,3,1]) {
if ((counts[s]||0) >= needed && s !== (r.simSpeed || 1)) {
r.simSpeed = s;
r.speedVoteMap = {};
io.to(r.id).emit('surv_speed_applied', { speed: s });
break;
}
}
// [FIX] bot mode ใช้ simSpeed เพื่อรัน updateGame หลายรอบต่อ tick เหมือน survival
    });
    // [NEW] Set Loadout (Deck Building)
    socket.on('set_loadout', (d) => {
        const r = rooms[d.roomId];
        if (!r || r.status !== 'waiting') return;
        const p = r.players.find(x => x.id === socket.id);
        if (!p || p.isBot) return;
        
        // Validate: Must be array of valid unit types, max 10
        const validTypes = Object.keys(SPECS).filter(t => t !== 'skeleton');
        if (!Array.isArray(d.loadout)) return;
        
        const cleanLoadout = d.loadout.filter(t => validTypes.includes(t)).slice(0, LOADOUT_SIZE);
        p.loadout = cleanLoadout.length > 0 ? cleanLoadout : null;
        updateLobby(d.roomId);
    });

    // [NEW] Upgrade Unit Card (Persistent Progression)
    socket.on('upgrade_unit_card', (d) => {
        const r = rooms[d.roomId];
        if (!r) return;
        const p = r.players.find(x => x.id === socket.id);
        if (!p || p.isBot) return;
        
        const type = d.type;
        if (!SPECS[type] || type === 'skeleton') return;
        
        if (!p.cardLevels) p.cardLevels = {};
        const currentLvl = p.cardLevels[type] || 0;
        if (currentLvl >= 5) { socket.emit('error_msg', 'This card is already at max level (Max Lv.5)'); return; } // Max Level 5
        
        const cost = UNIT_UPGRADE_COSTS[currentLvl];
        // Use energy for upgrade (could be separate currency later)
        if (p.energy < cost) {
            socket.emit('error_msg', `Not enough energy to upgrade (need ${cost})`);
            return;
        }
        
        p.energy -= cost;
        p.cardLevels[type] = currentLvl + 1;
        
        // Notify client
        socket.emit('card_upgraded', { type, level: p.cardLevels[type], energy: p.energy });
    });
socket.on('upgrade_energy', (d) => {
        const r = rooms[d.roomId];
        if (r && r.status === 'playing') {
            const p = r.players.find(x => x.id === socket.id);
            if (p && p.energyLevel < 5) {
                const cost = UPGRADE_COSTS[p.energyLevel];
                if (p.energy >= cost) { p.energy -= cost; p.energyLevel++; }
            }
        }
    });

    socket.on('send_chat', (d) => {
        // [SETUP] กันสแปม: จำกัดความถี่การส่งแชทต่อ socket
        const now = Date.now();
        const last = _lastChatAt.get(socket.id) || 0;
        if (now - last < CHAT_DELAY_MS) return; // ส่งถี่เกินไป, เพิกเฉย
        const msg = typeof d.msg === 'string' ? d.msg.trim().slice(0, 200) : '';
        if (!msg) return;
        _lastChatAt.set(socket.id, now);
        const r = rooms[d.roomId];
        if (r) {
            const p = r.players.find(x => x.id === socket.id); if (p) io.to(d.roomId).emit('chat_msg', { name: p.name, msg, color: p.color });
        }
    });

    socket.on('find_match', (data) => {
        _leaveAllRooms(socket);
        if (!matchQueue.some(p => p.id === socket.id)) { matchQueue.push({ id: socket.id, pid: data.pid, name: data.name }); checkMatchQueue(); }
    });

    socket.on('find_match_2v2', (data) => {
        _leaveAllRooms(socket);
        if (!matchQueue2v2.some(p => p.id === socket.id)) { matchQueue2v2.push({ id: socket.id, pid: data.pid, name: data.name }); checkMatchQueue2v2(); }
    });

    socket.on('cancel_match', () => {
        let idx = matchQueue.findIndex(p => p.id === socket.id); if (idx !== -1) matchQueue.splice(idx, 1);
        idx = matchQueue2v2.findIndex(p => p.id === socket.id); if (idx !== -1) matchQueue2v2.splice(idx, 1);
    });

    socket.on('disconnect', () => {
        const qIdx = matchQueue.findIndex(p => p.id === socket.id); if (qIdx !== -1) matchQueue.splice(qIdx, 1);
        for (const rid in rooms) {
            const r = rooms[rid];
            const idx = r.players.findIndex(p => p.id === socket.id);
            if (idx !== -1) {
                if (r.status === 'playing') {
                    // [FIX] Only convert to bot if this is a real connected human
                    // (prevents converting a slot that was already taken over by a new socket)
                    if (!r.players[idx].isBot && r.players[idx].connected) {
                        r.players[idx].isBot = true;
                        r.players[idx].connected = false;
                        r.players[idx].isAuto = false;
                        console.log(`Player ${r.players[idx].name} converted to bot on disconnect`);
                        broadcastActiveRooms();
                        broadcastPlayersUpdate(rid);
                    }
                } else {
                    r.players.splice(idx, 1);
                    if (r.players.length === 0) delete rooms[rid];
                    else updateLobby(rid);
                }
            }
            // [FIX] Clean up any stale entries (from ghost-fix prefixing)
            const staleIdx = r.players.findIndex(p => p.id && p.id.startsWith('stale_'));
            if (staleIdx !== -1) {
                r.players.splice(staleIdx, 1);
            }
        }
    });
});

function updateLobby(rid) {
    if (rooms[rid]) {
        console.log(`Lobby Update: Room ${rid}, Mode: ${rooms[rid].mode}, Players: ${rooms[rid].players.length}`);
        io.to(rid).emit('update_lobby', { players: rooms[rid].players, colors: COLORS, mode: rooms[rid].mode });
    }
}

// ── Broadcast player roster update to everyone in a playing room ────────────
// Called when a player joins/leaves mid-game so team panel updates in real-time
function broadcastPlayersUpdate(rid) {
    const r = rooms[rid];
    if (!r || r.status !== 'playing') return;
    const snap = r.players.map(p => ({
        id: p.id, name: p.name, side: p.side, color: p.color,
        isBot: p.isBot || !p.connected, connected: p.connected,
    }));
    io.to(rid).emit('players_update', { players: snap, roomId: rid, mode: r.mode });
}

// ── Build full rejoin payload including vote + wave timer state ────────────────
function _buildRejoinPayload(r, mySide, pid) {
    const now = Date.now();
    const payload = {
        roomId: r.id, mode: r.mode, players: r.players,
        status: r.status, mySide, myPid: pid,
        bases: r.bases, wave: r.wave || 0,
        activeBuffs: r.activeBuffs || {},
        buffHistory: r._buffHistory || [],
        // Wave timer
        nextWaveSec:     r.nextWaveTime  ? Math.max(0, Math.ceil(r.nextWaveTime / 1000)) : 0,
        waveDeadlineSec: r.waveTimeRemaining ? Math.max(0, Math.ceil(r.waveTimeRemaining / 1000)) : 0,
        waveDeadlineMax: r.waveDeadlineMax || 60,
    };
    // Include active vote so client can re-open vote popup
    if (r.voting && r.voteOptions) {
        const maxPicksMap = {};
        BUFF_LIST.forEach(b => { maxPicksMap[b.id] = b.maxPicks || 3; });
        payload.voting = true;
        payload.voteOptions  = r.voteOptions;
        payload.voteCounts   = r.voteCounts  || {};
        payload.buffPickCounts = r.buffPickCounts || {};
        payload.maxPicks     = maxPicksMap;
        payload.voteSecsLeft = r._voteDeadline
            ? Math.max(1, Math.ceil((r._voteDeadline - now) / 1000))
            : 5;
    }
    return payload;
}

// ── Broadcast active rooms snapshot to ALL connected sockets ──────────────────
// Called every time a playing room gains/loses a player, so the menu list is live
function broadcastActiveRooms() {
    const list = [];
    for (const rid in rooms) {
        const r = rooms[rid];
        if (r.status !== 'playing') continue;
        const humans   = r.players.filter(p => !p.isBot && p.connected).length;
        const bots     = r.players.filter(p => p.isBot || !p.connected).length;
        const leftOpen  = r.mode !== 'survival' ? r.players.filter(p => p.side === 'left'  && (p.isBot || !p.connected)).length : 0;
        const rightOpen = r.mode !== 'survival' ? r.players.filter(p => p.side === 'right' && (p.isBot || !p.connected)).length : 0;
        const survOpen  = r.mode === 'survival' ? Math.max(0, 8 - r.players.filter(p => !p.isBot).length) : 0;
        // Include player snapshot so UI can show names + colors + isBot state
        const playerSnap = r.players.map(p => ({ name: p.name, side: p.side, color: p.color, isBot: p.isBot || !p.connected, connected: p.connected }));
        list.push({ rid, mode: r.mode, humans, bots, leftOpen, rightOpen, survOpen, wave: r.wave || 0, players: playerSnap });
    }
    io.emit('active_rooms', list);
}

// [PORTAL] ถ้าถูก require จาก portal server.js (global.__TOWER_BASE_PATH__ ถูก set ไว้ก่อน) จะไม่ listen() เอง
// แต่ export { app, server, io } ให้ portal เอาไป mount แทน
// ถ้ารัน `node server.js` ตรงๆ (standalone) จะ listen เองตามเดิม
if (require.main === module) {
    const PORT = process.env.PORT || 7860; // Hugging Face uses 7860
    server.listen(PORT, () => console.log(`[Tower] Standalone server on ${PORT} (base='${BASE_PATH || '/'}')`));
} else {
    console.log(`[Tower] Mounted module ready (base='${BASE_PATH}', socket path='${SOCKET_PATH}')`);
}

module.exports = { app, server, io, BASE_PATH, SOCKET_PATH };
