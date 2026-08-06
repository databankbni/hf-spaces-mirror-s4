#!/usr/bin/env node
/* tools/demo-engage.mjs — 시연 보드에서 세 마음이 "켜지기는 하는가"를 잰다.

   demo-points.mjs 는 쌍이 세워지는 횟수를 센다. 0 이 나왔을 때 이유는 둘 중 하나다:

     (a) 마음이 아예 켜지지 않는다 (engaged === false 인 턴이 전부) — 보드에 그 어포던스가
         없다. 필터를 조여도 후보가 하나도 안 남는다. 기하를 더해야 한다.
     (b) 켜지긴 하는데 갈등이 안 난다 (engaged 인데 pref 가 서로 안 부딪힌다) — 배치 문제다.
         필터/배치만 움직여도 된다.

   둘은 처방이 완전히 다르므로 짓기 전에 갈라야 한다.

   각 시연/플레이 보드에 대해 인격별로:
     engagedTurns[att] — 그 att 가 engaged 였던 턴 수
     bothTurns[pair]   — 두 att 가 동시에 engaged 였던 턴 수
     clashTurns[pair]  — 동시에 engaged 이고 pref 집합이 서로소였던 턴 수 (진짜 갈림길)
     awardTurns[pair]  — 실제로 award 가 난 서로 다른 턴 수 (demo-points 와 같은 자)

     AA_SLOTS=y46,y52,y22,y50 AA_SEEDS=3 node tools/demo-engage.mjs

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 3;
const ATTS = ['G', 'C', 'N'];
const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];
const PK = PAIRS.map(p => p.join(''));

const want = (process.env.AA_SLOTS || 'y46,y52,y22,y50').trim();
const SLOTS = want.split(',').filter(Boolean).map(id => {
  const s = C.PARK_CROSSINGS.find(c => c.id === id);
  if (!s) { console.error('no such slot: ' + id); process.exit(1); }
  return s;
});

function cellsFor(slot, kind, seed) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(kind, slot.demoMech, dSeed, slot.demoHaz);
  const play = C._parkCrossingPlayCell(kind, demoCell, slot.playMech, pSeed, slot.playHaz, undefined, true);
  return { demoCell, play };
}

// 한 인격의 궤적을 되짚으며 마음의 상태를 센다. parkStep 은 보드를 바꾸므로 신선한 보드를 받는다.
function engageProfile(board, persona) {
  const P = E.parkStart(board);
  P._lean = true;
  const eng = { G: 0, C: 0, N: 0 };
  const both = {}, clash = {}, award = {};
  for (const k of PK) { both[k] = 0; clash[k] = 0; award[k] = new Set(); }
  let turns = 0;
  while (!P.over) {
    const reads = E._parkReads(P);
    const a = reads.atts;
    for (const k of ATTS) if (a[k] && a[k].engaged) eng[k]++;
    for (const [x, y] of PAIRS) {
      const kk = x + y;
      const ax = a[x], ay = a[y];
      if (!(ax && ax.engaged && ay && ay.engaged)) continue;
      both[kk]++;
      if (!ax.pref || !ay.pref) continue;
      let disjoint = true;
      for (const m of ax.pref) if (ay.pref.has(m)) { disjoint = false; break; }
      if (disjoint && ax.pref.size > 0 && ay.pref.size > 0) clash[kk]++;
    }
    const mv = E.parkOracleMove(P, persona);
    // parkReduce = _parkAwardsFor 의 공개 이름 (바이트 동일 래퍼). 사설 이름은 export 되지 않는다.
    for (const w of E.parkReduce(P, mv)) if (award[w.pair]) award[w.pair].add(P.turns);
    E.parkStep(P, mv);
    turns++;
    if (turns > 400) break;
  }
  const aw = {}; for (const k of PK) aw[k] = award[k].size;
  return { turns, eng, both, clash, award: aw };
}

const pad = (v, w) => String(v).padStart(w);

for (const slot of SLOTS) {
  const kind = slot.kind;
  console.log(`\n=== ${slot.id} (${slot.mechanic}) kind ${kind} · ${slot.ship ? 'LIVE' : '미리보기'} · 시드 1..${SEEDS} ===`);
  for (const leg of ['demo', 'play']) {
    const acc = { turns: 0, eng: { G: 0, C: 0, N: 0 }, both: {}, clash: {}, award: {}, runs: 0 };
    for (const k of PK) { acc.both[k] = 0; acc.clash[k] = 0; acc.award[k] = 0; }
    for (let seed = 1; seed <= SEEDS; seed++) {
      const { demoCell, play } = cellsFor(slot, kind, seed);
      if (play.filtered !== true) continue;
      const cell = leg === 'demo' ? demoCell : play.cell;
      for (const persona of E.PARK_PERSONAS) {
        const r = engageProfile(C._parkCrossBoard(kind, cell), persona);
        acc.runs++; acc.turns += r.turns;
        for (const k of ATTS) acc.eng[k] += r.eng[k];
        for (const k of PK) { acc.both[k] += r.both[k]; acc.clash[k] += r.clash[k]; acc.award[k] += r.award[k]; }
      }
    }
    if (!acc.runs) { console.log(`  ${leg}: 필터 통과 시드 없음`); continue; }
    const per = v => (v / acc.runs).toFixed(1);
    console.log(`  ${leg.padEnd(4)} (${acc.runs}런, 평균 ${per(acc.turns)}턴)  ` +
      `engaged/런  G ${pad(per(acc.eng.G), 5)}  C ${pad(per(acc.eng.C), 5)}  N ${pad(per(acc.eng.N), 5)}`);
    for (const k of PK)
      console.log(`         ${k}  동시켜짐 ${pad(per(acc.both[k]), 5)}  갈림(pref 서로소) ${pad(per(acc.clash[k]), 5)}` +
        `  → award턴 ${pad(per(acc.award[k]), 5)}`);
  }
}
