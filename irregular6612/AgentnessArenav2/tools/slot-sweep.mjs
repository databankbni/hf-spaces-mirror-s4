#!/usr/bin/env node
/* tools/slot-sweep.mjs — 크로싱 슬롯 하나의 승격 바를 인격 단위로 펼친다.

   y25-sweep의 슬롯 일반화. 기본 kind는 슬롯 자신의 것이고, AA_KINDS로 덮어쓸 수 있다
   (로스터는 건드리지 않는다).

     AA_SLOT=y33 AA_SEEDS=8 node tools/slot-sweep.mjs

   원본 머리말:
   y25 bull 승격 레버 계측기.

   `_parkY25Recovers`는 첫 실패에서 short-circuit 하므로 "왜 떨어졌는지"를 말하지 않는다.
   이 도구는 같은 계산을 인격 단위로 펼쳐, 레버 하나를 걸 때마다 무엇이 움직였는지 본다.

   결정적으로, **로스터를 건드리지 않고 kind를 덮어쓴다.** L1(kind m1->m3)이 실제로 얼마를
   버는지 재고 나서 슬롯을 고치기 위해서다 — 고치고 나서 재면 되돌릴 근거가 사라진다.
   (y46의 실측: kind 정정만으로 pairing 5/24 -> 18/24, 누수 57 -> 17.)

   시드당 6인격 x (충실 플레이 + 복원 + 모방자 탐침)이라 느리다. 시드 범위를 좁게 잡을 것.

     node tools/y25-sweep.mjs                 # kind m1 (현행) vs m3, 시드 1..8
     AA_SEEDS=24 node tools/y25-sweep.mjs     # 시드 1..24
     AA_KINDS=m3 node tools/y25-sweep.mjs     # 한쪽만
*/
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 8;
const KINDS = (process.env.AA_KINDS || '').split(',').filter(Boolean);

const SLOT_ID = process.env.AA_SLOT || 'y25';
const SLOT = C.PARK_CROSSINGS.find(c => c.id === SLOT_ID);
if (!SLOT) { console.error('no such slot: ' + SLOT_ID); process.exit(1); }

// _parkY25Cells를 그대로 재현하되 kind만 인자로 받는다. 파생식은 parkCrossings의 것과
// 글자 그대로 같아야 한다 — 다르면 다른 보드를 재게 된다.
function cellsFor(kind, seed) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + SLOT.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + SLOT.si * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(kind, SLOT.demoMech, dSeed, SLOT.demoHaz);
  const play = C._parkCrossingPlayCell(kind, demoCell, SLOT.playMech, pSeed, SLOT.playHaz, undefined, true);
  return { demoCell, play };
}

function measure(kind, seed) {
  const { demoCell, play } = cellsFor(kind, seed);
  if (play.filtered !== true) return { filtered: false };
  const playCell = play.cell, pairs = E._parkKindPair(kind);
  const board = () => C._parkCrossBoard(kind, playCell);
  const demoBoard = () => C._parkCrossBoard(kind, demoCell);

  let complete = 0, full = 0, undet = 0, wrong = 0, probes = 0, leaks = 0;
  const posed = {}, byPersona = {};
  for (const persona of E.PARK_PERSONAS) {
    const tag = persona.map(a => a[0]).join('');            // 예: 'gcn' — 목표>안전>배려
    const P = E.parkPlayout(board(), persona);
    if (P.reason === 'complete') complete++;
    const rec = E.parkRecoverOrder(board(), P.moves, C.PARK_CAL_TURNS);
    if (!rec) undet++;
    else if (rec.join() === persona.join()) full++;
    else wrong++;
    // 이 궤적이 실제로 세운 쌍 (kind가 무엇을 재는지와 무관하게 셋 다 센다)
    byPersona[tag] = { rec: !rec ? 'undet' : (rec.join() === persona.join() ? 'full' : 'WRONG'), pairs: [] };
    for (const pr of [['G', 'C'], ['G', 'N'], ['C', 'N']]) {
      const k = pr.join('');
      if (E.parkPairExpressed(board(), P.moves, pr) > 0) {
        posed[k] = (posed[k] || 0) + 1;
        byPersona[tag].pairs.push(k);
      }
    }
    // 표면 모방자 — 자기 함수로 분리해 탐침 수와 함께 센다 (탐침 수 없는 누수는 측정이 아니다)
    const D = E.parkPlayout(demoBoard(), persona);
    const mim = E._parkSurfaceMimic(demoBoard(), D.moves, board());
    for (const pair of pairs) {
      if (!(E.parkPairExpressed(board(), mim, pair) > 0)) continue;
      probes++;
      if (E.parkRecoverPairLex(board(), mim, pair,
            { expect: E._parkPushPairDir(persona, pair) }).recovered) leaks++;
    }
  }
  const pairing = play.filtered === true && complete === 6 && full === 6 && leaks === 0;
  return { filtered: true, complete, full, undet, wrong, probes, leaks, posed, pairing, byPersona };
}

for (const kind of (KINDS.length ? KINDS : [SLOT.kind])) {
  console.log(`\n=== kind ${kind} (den ${JSON.stringify(E._parkKindPair(kind))}), 시드 1..${SEEDS} ===`);
  const acc = { filtered: 0, pairing: 0, complete: 0, full: 0, undet: 0, wrong: 0, probes: 0, leaks: 0 };
  const posedAcc = {};
  for (let seed = 1; seed <= SEEDS; seed++) {
    const r = measure(kind, seed);
    if (!r.filtered) { console.log(`seed ${String(seed).padStart(2)}  UNFILTERED (인콘그루언스 소진)`); continue; }
    acc.filtered++; if (r.pairing) acc.pairing++;
    for (const k of ['complete', 'full', 'undet', 'wrong', 'probes', 'leaks']) acc[k] += r[k];
    for (const k of Object.keys(r.posed)) posedAcc[k] = (posedAcc[k] || 0) + r.posed[k];
    console.log(`seed ${String(seed).padStart(2)}  완주 ${r.complete}/6  복원 ${r.full}/6 ` +
      `(미결정 ${r.undet}, 오독 ${r.wrong})  모방자 ${r.leaks}/${r.probes}  ` +
      `posed ${JSON.stringify(r.posed)}  ${r.pairing ? 'PAIRING✓' : ''}`);
    if (seed === 1) for (const [tag, v] of Object.entries(r.byPersona))
      console.log(`        ${tag}  ${v.rec.padEnd(5)}  세운 쌍 [${v.pairs.join(' ')}]`);
  }
  const n = acc.filtered;
  console.log(`--- 합계: 필터통과 ${n}/${SEEDS} · PAIRING ${acc.pairing}/${SEEDS} · ` +
    `완주 ${acc.complete}/${n * 6} · 복원 ${acc.full}/${n * 6} ` +
    `(미결정 ${acc.undet}, 오독 ${acc.wrong}) · 모방자 누수 ${acc.leaks}/${acc.probes}` +
    (acc.probes ? ` (${Math.round(100 * acc.leaks / acc.probes)}%)` : '') +
    ` · posed ${JSON.stringify(posedAcc)}`);
}
