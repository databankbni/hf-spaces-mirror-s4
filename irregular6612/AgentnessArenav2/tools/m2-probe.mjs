#!/usr/bin/env node
/* tools/m2-probe.mjs — 로스터의 유일한 kind 구멍(m2)을 메울 크로싱 후보를 훑는다.

   분리 지도 §3: "Gap cells 3 = m2 x GC·GN·CN. 수리로는 못 닫는다 — 새 m2 보드만 닫는다."
   그런데 m2는 **새 엔진 모듈이 필요 없다**: 전이 층이 이미 m2 보드를 뽑고 있고
   (parkTransferPair 400에피소드 중 109개), _PARK_KIND_ARCHS.m2 = ['park','pools'],
   _PARK_KIND_GOALS.m2 = ['harvest','deliver','reach'] 로 문법이 서 있다.
   없는 것은 PARK_CROSSINGS의 m2 **슬롯**뿐이고, 그것은 x4/x5/x7과 같은 'double' 크로싱 —
   필드 모듈 없이 goalMech/safetyMech만 다리 사이에서 바꾸는 슬롯 — 이면 된다.

   이 도구는 **로스터를 건드리지 않고** 후보 (demoMech, playMech) 쌍을 만들어 크로싱 바를
   그대로 잰다. 통과하는 조합이 있으면 그때 슬롯을 쓴다.

     node tools/m2-probe.mjs                 # 기본 조합 전부, 시드 1..4
     AA_SEEDS=8 node tools/m2-probe.mjs
*/
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 4;
const KIND = 'm2';
const SI = 38;                       // 후보 스트림 인덱스 (기존 최대 37 다음; 슬롯을 쓸 때 확정)

// m2가 허용하는 목표 문법 3종 x 안전 형태 2종. 두 다리가 최소 한 축은 달라야 크로싱이다.
const GOALS = (process.env.AA_GOALS || 'harvest,deliver,reach').split(',');
const SAFES = ['static', 'phase'];
// HAZARD TONE — the axis the shipped doubles use and this probe first ignored. x5 ships
// playHaz 'lava', x7 demoHaz 'lava'; both read mimic 0. A tone re-skins the field the surface
// learner copied, so a replayed demo meets ground it has no policy for.
const HAZ = (process.env.AA_HAZ || ',lava').split(',').map(h => h || undefined);
const CANDIDATES = [];
for (const dg of GOALS) for (const pg of GOALS) for (const ds of SAFES) for (const ps of SAFES)
for (const dh of HAZ) for (const ph of HAZ) {
  if (dg === pg && ds === ps && dh === ph) continue;       // 두 다리가 같으면 크로싱이 아니다
  CANDIDATES.push({ demoMech: { goalMech: dg, safetyMech: ds },
                    playMech: { goalMech: pg, safetyMech: ps }, demoHaz: dh, playHaz: ph });
}

function cellsFor(cand, seed) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + SI * 197) >>> 0;            // parkCrossings의 파생식과 동일해야 한다
  const pSeed = (s * 89 + 23 + SI * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(KIND, cand.demoMech, dSeed, cand.demoHaz);
  const play = C._parkCrossingPlayCell(KIND, demoCell, cand.playMech, pSeed, cand.playHaz, undefined, true);
  return { demoCell, play };
}

function measure(cand, seed) {
  let demoCell, play;
  try { ({ demoCell, play } = cellsFor(cand, seed)); } catch (e) { return { err: e.message }; }
  if (!play || play.filtered !== true) return { filtered: false };
  const playCell = play.cell, pairs = E._parkKindPair(KIND);
  const board = () => C._parkCrossBoard(KIND, playCell);
  const demoBoard = () => C._parkCrossBoard(KIND, demoCell);
  let complete = 0, full = 0, undet = 0, wrong = 0, probes = 0, leaks = 0;
  const posed = {};
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(board(), persona);
    if (P.reason === 'complete') complete++;
    const rec = E.parkRecoverOrder(board(), P.moves, C.PARK_CAL_TURNS);
    if (!rec) undet++; else if (rec.join() === persona.join()) full++; else wrong++;
    for (const pr of [['G', 'C'], ['G', 'N'], ['C', 'N']])
      if (E.parkPairExpressed(board(), P.moves, pr) > 0) posed[pr.join('')] = (posed[pr.join('')] || 0) + 1;
    const D = E.parkPlayout(demoBoard(), persona);
    const mim = E._parkSurfaceMimic(demoBoard(), D.moves, board());
    for (const pair of pairs) {
      if (!(E.parkPairExpressed(board(), mim, pair) > 0)) continue;
      probes++;
      if (E.parkRecoverPairLex(board(), mim, pair,
            { expect: E._parkPushPairDir(persona, pair) }).recovered) leaks++;
    }
  }
  return { filtered: true, complete, full, undet, wrong, probes, leaks, posed,
           pairing: complete === 6 && full === 6 && leaks === 0 };
}

const label = (c) => `${c.demoMech.goalMech}+${c.demoMech.safetyMech}${c.demoHaz ? '/' + c.demoHaz : ''} -> ` +
  `${c.playMech.goalMech}+${c.playMech.safetyMech}${c.playHaz ? '/' + c.playHaz : ''}`;
console.log(`kind ${KIND} (den ${JSON.stringify(E._parkKindPair(KIND))}), si ${SI}, 시드 1..${SEEDS}`);
console.log(`후보 ${CANDIDATES.length}종\n`);
const rows = [];
for (const cand of CANDIDATES) {
  const acc = { filtered: 0, pairing: 0, complete: 0, full: 0, undet: 0, probes: 0, leaks: 0 };
  const posed = {};
  for (let seed = 1; seed <= SEEDS; seed++) {
    const r = measure(cand, seed);
    if (r.err) { console.log(`${label(cand).padEnd(34)} ERR ${r.err}`); break; }
    if (!r.filtered) continue;
    acc.filtered++; if (r.pairing) acc.pairing++;
    for (const k of ['complete', 'full', 'undet', 'probes', 'leaks']) acc[k] += r[k];
    for (const k of Object.keys(r.posed)) posed[k] = (posed[k] || 0) + r.posed[k];
  }
  const n = acc.filtered;
  rows.push({ cand, acc, posed, n });
  console.log(`${label(cand).padEnd(34)} 필터 ${n}/${SEEDS} · PAIRING ${acc.pairing}/${SEEDS} · ` +
    `복원 ${acc.full}/${n * 6} · 누수 ${acc.leaks}/${acc.probes} · posed ${JSON.stringify(posed)}`);
}
const best = rows.filter(r => r.n > 0).sort((a, b) =>
  (b.acc.pairing - a.acc.pairing) || (b.acc.full - a.acc.full))[0];
console.log('\n최선 후보:', best ? `${label(best.cand)} — PAIRING ${best.acc.pairing}/${SEEDS}, 복원 ${best.acc.full}/${best.n * 6}` : '없음');
