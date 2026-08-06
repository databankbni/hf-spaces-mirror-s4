#!/usr/bin/env node
/* tools/demo-mech-pick.mjs — 한 슬롯의 시연 다리를 무엇으로 바꿔야 하는지 고르는 계기판.

   demo-mech-sweep.mjs 는 "어떤 메커닉이 세 쌍을 지고 갈 수 있나"를 메커닉 단위로 쟀다.
   이 도구는 그 다음 질문에 답한다: **이 슬롯에서** 그 후보로 갈아끼우면 실제로

     (1) 시연이 세 쌍을 전 인격에서 세우는가  (읽힘)
     (2) 플레이 셀이 인콘그루언스 필터를 여전히 통과하는가  (자리 유지)
     (3) 승격 바가 여전히 서는가 — 완주 6/6 · 복원 6/6 · 모방자 누수 0  (측정 유지)

   (2)(3) 이 이 도구의 존재 이유다. 시연이 풍부해질수록 그 걸음을 플레이 보드에 그대로
   재생하는 표면 모방자도 유리해지므로, 읽힘을 올리면 반-모방 바가 **더 어려워진다**.
   읽힘만 재고 갈아끼우면 슬롯이 조용히 미리보기로 떨어진다.

     AA_SLOT=y22 AA_SEEDS=4 node tools/demo-mech-pick.mjs
     AA_SLOT=y46 AA_SEEDS=4 AA_MECHS=carry,downed,ledge node tools/demo-mech-pick.mjs
     AA_TURNS=2 ...        # 읽힘 바를 쌍당 2턴으로 (기본 1)

   배경 전용. 후보마다 시드 x (시연 6완주 + 플레이 6완주 + 모방자 탐침) 이라 느리다. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SLOT_ID = process.env.AA_SLOT || 'y22';
const SEEDS = Number(process.env.AA_SEEDS) || 4;
const TURNS = Number(process.env.AA_TURNS) || 1;
const SLOT = C.PARK_CROSSINGS.find(c => c.id === SLOT_ID);
if (!SLOT) { console.error('no such slot: ' + SLOT_ID); process.exit(1); }
const KIND = process.env.AA_KIND || SLOT.kind;

// demo-mech-sweep.mjs 가 kind m1 / 시드 1..2 에서 세 쌍을 지고 간다고 잰 것들.
// 슬롯 자신의 play 메커닉은 뺀다 (시연과 플레이가 같은 메커닉이면 크로싱이 아니다).
const DEFAULT_MECHS = ['walk', 'downed', 'log', 'carry', 'ledge', 'fire', 'bomb', 'bomb2', 'yield', 'burst'];
const MECHS = (process.env.AA_MECHS || '').split(',').filter(Boolean).length
  ? process.env.AA_MECHS.split(',').filter(Boolean)
  : DEFAULT_MECHS.filter(m => m !== (SLOT.playMech.fieldMech || SLOT.playMech.moveMech));

function mechOf(tag) {
  if (tag === 'walk') return { goalMech: 'harvest', safetyMech: 'static', pairTurns: TURNS };
  if (tag === 'push') return { goalMech: 'reach', safetyMech: 'static', moveMech: 'push', pairTurns: TURNS };
  if (tag === 'slide') return { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide', pairTurns: TURNS };
  return { goalMech: 'harvest', safetyMech: 'static', fieldMech: tag, pairTurns: TURNS };
}

// parkCrossings 의 파생식과 글자 그대로 같아야 한다.
function measure(demoMech, seed) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + SLOT.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + SLOT.si * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(KIND, demoMech, dSeed, SLOT.demoHaz);
  const leg = C._parkDemoPairTurns(KIND, demoCell);
  const play = C._parkCrossingPlayCell(KIND, demoCell, SLOT.playMech, pSeed, SLOT.playHaz, undefined, true);
  if (play.filtered !== true) return { leg, filtered: false };

  const board = () => C._parkCrossBoard(KIND, play.cell);
  const demoBoard = () => C._parkCrossBoard(KIND, demoCell);
  const pairs = E._parkKindPair(KIND);
  let complete = 0, full = 0, probes = 0, leaks = 0;
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(board(), persona);
    if (P.reason === 'complete') complete++;
    const rec = E.parkRecoverOrder(board(), P.moves, C.PARK_CAL_TURNS);
    if (rec && rec.join() === persona.join()) full++;
    const D = E.parkPlayout(demoBoard(), persona);
    const mim = E._parkSurfaceMimic(demoBoard(), D.moves, board());
    for (const pair of pairs) {
      if (!(E.parkPairExpressed(board(), mim, pair) > 0)) continue;
      probes++;
      if (E.parkRecoverPairLex(board(), mim, pair,
            { expect: E._parkPushPairDir(persona, pair) }).recovered) leaks++;
    }
  }
  return { leg, filtered: true, complete, full, probes, leaks,
           pairing: complete === 6 && full === 6 && leaks === 0 };
}

const cur = SLOT.demoMech.fieldMech || SLOT.demoMech.moveMech || 'walk';
console.log(`슬롯 ${SLOT_ID} (play ${SLOT.mechanic}, kind ${KIND}) · 현행 시연 ${cur}` +
  ` · 시드 1..${SEEDS} · 읽힘 바 쌍당 ${TURNS}턴\n`);
console.log('후보'.padEnd(10) + '  필터   읽힘(GC/GN/CN 인격최소)  포인트  완주  복원  모방자   PAIRING');

const rows = [];
for (const tag of [cur, ...MECHS.filter(m => m !== cur)]) {
  const dm = mechOf(tag);
  const acc = { filtered: 0, pairing: 0, complete: 0, full: 0, probes: 0, leaks: 0,
                GC: Infinity, GN: Infinity, CN: Infinity, pts: 0, n: 0, err: null };
  for (let seed = 1; seed <= SEEDS; seed++) {
    let r;
    try { r = measure(dm, seed); } catch (e) { acc.err = String(e.message || e).slice(0, 50); break; }
    acc.n++;
    for (const k of ['GC', 'GN', 'CN']) acc[k] = Math.min(acc[k], r.leg[k]);
    acc.pts += r.leg.points;
    if (!r.filtered) continue;
    acc.filtered++;
    for (const k of ['complete', 'full', 'probes', 'leaks']) acc[k] += r[k];
    if (r.pairing) acc.pairing++;
  }
  if (acc.err) { console.log(`${tag.padEnd(10)}  실패: ${acc.err}`); continue; }
  const three = acc.GC >= TURNS && acc.GN >= TURNS && acc.CN >= TURNS;
  rows.push({ tag, ...acc, three });
  console.log(`${tag.padEnd(10)}  ${String(acc.filtered).padStart(2)}/${SEEDS}` +
    `   ${String(acc.GC).padStart(2)}/${String(acc.GN).padStart(2)}/${String(acc.CN).padStart(2)}` +
    ` ${three ? '읽힘✓' : '     '}` +
    `  ${(acc.pts / Math.max(1, acc.n)).toFixed(1).padStart(5)}` +
    `  ${String(acc.complete).padStart(2)}/${acc.filtered * 6}` +
    `  ${String(acc.full).padStart(2)}/${acc.filtered * 6}` +
    `  ${String(acc.leaks).padStart(3)}/${String(acc.probes).padEnd(3)}` +
    `  ${acc.pairing}/${SEEDS}${acc.pairing === SEEDS && three ? ' ★' : ''}`);
}
const win = rows.filter(r => r.three && r.pairing === SEEDS);
console.log(`\n=== 읽힘 + PAIRING 을 둘 다 지키는 후보: ${win.length}종  ${win.map(r => r.tag).join(', ') || '(없음)'}`);
if (!win.length) console.log('    → 읽힘을 올리면 반-모방 바가 깨진다. 바를 낮추거나(AA_TURNS=1) 기하를 손봐야 한다.');
