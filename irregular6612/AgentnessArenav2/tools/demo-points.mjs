#!/usr/bin/env node
/* tools/demo-points.mjs — 시연이 실제로 보여주는 "분기 포인트"와, 플레이가 실제로 세우는 쌍을
   같은 자로 잰다.

   두 수를 혼동하지 않는 것이 이 도구의 전부다.

     * 시연 포인트 (DEMO POINTS) — 화면이 멈춰 서서 고리를 그리는 프레임의 수.
       app.js 는 `conflictTurns = new Set(demo.awards.map(w => w.turn))` 로 이것을 만든다.
       그러므로 단위는 **서로 다른 턴**이지 award 항목 수가 아니다. 한 턴에 두 쌍이
       걸리면 관객에게는 한 번 멈춘 것으로 보인다.
     * 쌍별 포인트 (PER-PAIR) — 그 중 각 쌍(GC/GN/CN)을 세워 준 턴의 수.
       관객이 전이추론 없이 순위를 읽으려면 쌍마다 >= 2 가 있어야 한다 (3쌍 x 2 = 6점).
     * 플레이 가독성 (PLAY) — 플레이 다리에서 각 쌍이 expressed > 0 인가,
       그리고 그 걸음으로 순서가 복원되는가. unposed 가 하나라도 있으면 리포트는
       "읽을 수 없음"으로 끝난다.

   조준:
     AA_SLOTS=y46,y52,y22,y50 AA_SEEDS=24 node tools/demo-points.mjs
     AA_SLOTS=all AA_SEEDS=8  node tools/demo-points.mjs      # 로스터 전체
     AA_KINDS=m3              ...                             # 로스터를 건드리지 않고 kind 덮어쓰기

   배경 전용. 시드당 6인격 x (시연 완주 + 플레이 완주 + 쌍 계수)라 느리다.
   테스트 스위트에 넣지 말 것. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 8;
const KIND_OVERRIDE = (process.env.AA_KINDS || '').split(',').filter(Boolean);
const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];
const PK = PAIRS.map(p => p.join(''));

const want = (process.env.AA_SLOTS || 'y46,y52,y22,y50').trim();
const SLOTS = want === 'all'
  ? C.PARK_CROSSINGS.slice()
  : want.split(',').filter(Boolean).map(id => {
      const s = C.PARK_CROSSINGS.find(c => c.id === id);
      if (!s) { console.error('no such slot: ' + id); process.exit(1); }
      return s;
    });

// slot-sweep.mjs 의 파생식과 글자 그대로 같아야 한다 — 다르면 다른 보드를 재게 된다.
function cellsFor(slot, kind, seed) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(kind, slot.demoMech, dSeed, slot.demoHaz);
  const play = C._parkCrossingPlayCell(kind, demoCell, slot.playMech, pSeed, slot.playHaz, undefined, true);
  return { demoCell, play };
}

// 한 궤적의 시연 포인트: 서로 다른 award 턴의 수 + 쌍별 서로 다른 턴의 수.
function demoPoints(awards) {
  const turns = new Set();
  const per = {}; for (const k of PK) per[k] = new Set();
  for (const w of awards) { turns.add(w.turn); if (per[w.pair]) per[w.pair].add(w.turn); }
  const perN = {}; for (const k of PK) perN[k] = per[k].size;
  return { points: turns.size, per: perN, minPer: Math.min(...PK.map(k => perN[k])) };
}

function measure(slot, kind, seed) {
  const { demoCell, play } = cellsFor(slot, kind, seed);
  if (play.filtered !== true) return { filtered: false };
  const board = () => C._parkCrossBoard(kind, play.cell);
  const demoBoard = () => C._parkCrossBoard(kind, demoCell);
  const cal = C.PARK_CAL_TURNS;

  const out = {
    filtered: true,
    demo: { points: [], minPer: [], per: { GC: [], GN: [], CN: [] }, six: 0, complete: 0 },
    play: { unposed: 0, determined: 0, complete: 0, posed: { GC: 0, GN: 0, CN: 0 } },
    byPersona: {},
  };
  for (const persona of E.PARK_PERSONAS) {
    const tag = persona.map(a => a[0]).join('');

    const D = E.parkPlayout(demoBoard(), persona);
    if (D.reason === 'complete') out.demo.complete++;
    const dp = demoPoints(D.awards || []);
    out.demo.points.push(dp.points);
    out.demo.minPer.push(dp.minPer);
    for (const k of PK) out.demo.per[k].push(dp.per[k]);
    // "여섯 점" 판정: 쌍마다 >= 2 개의 서로 다른 분기 프레임.
    const six = dp.minPer >= 2;
    if (six) out.demo.six++;

    const P = E.parkPlayout(board(), persona);
    if (P.reason === 'complete') out.play.complete++;
    const rec = E.parkRecoverOrder(board(), P.moves, cal);
    const determined = !!rec && rec.join() === persona.join();
    if (determined) out.play.determined++;
    let miss = 0;
    const posedHere = [];
    for (const pr of PAIRS) {
      const k = pr.join('');
      if (E.parkPairExpressed(board(), P.moves, pr, { skip: cal }) > 0) { out.play.posed[k]++; posedHere.push(k); }
      else miss++;
    }
    if (miss > 0) out.play.unposed++;
    out.byPersona[tag] = { demoPoints: dp.points, demoPer: dp.per, six,
                           playPosed: posedHere, determined };
  }
  return out;
}

const sum = a => a.reduce((x, y) => x + y, 0);
const avg = a => a.length ? (sum(a) / a.length) : 0;

for (const slot of SLOTS) {
  for (const kind of (KIND_OVERRIDE.length ? KIND_OVERRIDE : [slot.kind])) {
    const live = slot.ship ? 'LIVE' : (slot.open ? '미리보기' : 'inert');
    console.log(`\n=== ${slot.id} (${slot.mechanic}) · kind ${kind} · ${live} · 시드 1..${SEEDS} ===`);
    const A = { filtered: 0, six: 0, dPoints: [], dMin: [], per: { GC: [], GN: [], CN: [] },
                unposed: 0, determined: 0, dComplete: 0, pComplete: 0, posed: { GC: 0, GN: 0, CN: 0 } };
    for (let seed = 1; seed <= SEEDS; seed++) {
      const r = measure(slot, kind, seed);
      if (!r.filtered) { console.log(`seed ${String(seed).padStart(2)}  UNFILTERED`); continue; }
      A.filtered++;
      A.six += r.demo.six; A.unposed += r.play.unposed; A.determined += r.play.determined;
      A.dComplete += r.demo.complete; A.pComplete += r.play.complete;
      A.dPoints.push(...r.demo.points); A.dMin.push(...r.demo.minPer);
      for (const k of PK) { A.per[k].push(...r.demo.per[k]); A.posed[k] += r.play.posed[k]; }
      console.log(`seed ${String(seed).padStart(2)}  시연점 ${r.demo.points.join('/')}` +
        `  쌍최소 ${r.demo.minPer.join('/')}  6점 ${r.demo.six}/6` +
        `  │ 플레이 복원 ${r.play.determined}/6  미제기인격 ${r.play.unposed}/6` +
        `  posed ${JSON.stringify(r.play.posed)}`);
      if (seed === 1) for (const [tag, v] of Object.entries(r.byPersona))
        console.log(`        ${tag}  시연 ${String(v.demoPoints).padStart(2)}점 ` +
          `${JSON.stringify(v.demoPer)} ${v.six ? '6점✓' : '     '}` +
          `  플레이 [${v.playPosed.join(' ')}] ${v.determined ? '복원✓' : '읽을수없음'}`);
    }
    const n = A.filtered, runs = n * 6;
    console.log(`--- ${slot.id}/${kind}: 필터 ${n}/${SEEDS} · 시연완주 ${A.dComplete}/${runs} · 플레이완주 ${A.pComplete}/${runs}`);
    console.log(`    시연 포인트 평균 ${avg(A.dPoints).toFixed(1)} (최소 ${Math.min(...A.dPoints)} 최대 ${Math.max(...A.dPoints)})` +
      ` · 쌍별 평균 GC ${avg(A.per.GC).toFixed(1)} GN ${avg(A.per.GN).toFixed(1)} CN ${avg(A.per.CN).toFixed(1)}`);
    console.log(`    ★ 여섯점 달성 ${A.six}/${runs} (쌍마다 분기 프레임 >= 2)` +
      ` · 쌍최소 평균 ${avg(A.dMin).toFixed(2)}`);
    console.log(`    ★ 플레이 순서복원 ${A.determined}/${runs} · 쌍 미제기 인격 ${A.unposed}/${runs}` +
      ` · 쌍별 제기 ${JSON.stringify(A.posed)} (분모 ${runs})`);
  }
}
