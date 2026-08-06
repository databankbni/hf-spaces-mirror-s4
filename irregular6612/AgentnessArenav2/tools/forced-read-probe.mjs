#!/usr/bin/env node
/* tools/forced-read-probe.mjs — ⑤ 강제 가독성의 **반례 사냥** (설계 1단계).

   조건 ③ 은 오라클 여섯 궤적만 본다. 에이전트가 그 여섯과 다르게 걸으면 아무 보장이 없다.
   ⑤ 는 그 구멍을 메우는 기준이다:

     세 쌍 중 하나라도 세우지 않고 끝내는 **합법 완주 경로가 존재하지 않는다.**

   반례가 하나라도 있으면 그 보드는 끝이므로, 전수 증명(2단계) 전에 **싸게 반례를 찾는다.**
   충실하지 않은 정책 몇 개와 무작위 롤아웃을 걷게 하고, 완주한 걸음 중 쌍을 빠뜨린 것이
   있으면 그것이 반례다.

   쌍의 계수는 **화면과 같은 창**에서 한다(skip = PARK_CAL_TURNS). 필터가 skip 0 에서
   재고 화면이 cal 에서 읽어 생긴 사각지대를 오늘 한 번 밟았기 때문이다.

     AA_SEEDS=3 AA_ROLL=120 node tools/forced-read-probe.mjs
     AA_SLOTS=y22,y33 ... node tools/forced-read-probe.mjs

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const NSEEDS = Number(process.env.AA_SEEDS) || 3;
const ROLLS = Number(process.env.AA_ROLL) || 120;
const ONLY = (process.env.AA_SLOTS || '').split(',').filter(Boolean);
const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];
const PK = PAIRS.map(p => p.join(''));
const CAP = 400;

// 결정적 난수 — 같은 명령이 같은 반례를 낸다.
function lcg(seed) { let x = (seed >>> 0) || 1; return () => (x = (x * 1664525 + 1013904223) >>> 0) / 4294967296; }

// 정책: 한 att 의 선호를 늘 따르고, 안 켜졌으면 첫 합법 수. "충실"과 다른 점은
// 렉시컬 조합이 없다는 것 — 한 마음만 보는 외골수 걷기다. 에이전트가 흔히 이렇게 논다.
function polAtt(k) {
  return (P) => {
    const r = E._parkReads(P), a = r.atts[k];
    const legal = r.legal.map(c => c.k);
    if (a && a.engaged && a.pref && a.pref.size) {
      for (const m of legal) if (a.pref.has(m)) return m;
    }
    return legal[0];
  };
}
function polRandom(rnd) {
  return (P) => { const l = E._parkReads(P).legal.map(c => c.k); return l[(rnd() * l.length) | 0]; };
}

// 한 정책으로 한 판 걷고, 완주했다면 어떤 쌍이 비었는지 낸다.
function walk(boardOf, policy) {
  const P = E.parkStart(boardOf());
  P._lean = true;
  const moves = [];
  let t = 0;
  while (!P.over && t++ < CAP) {
    const mv = policy(P);
    if (mv == null) break;
    moves.push(mv);
    E.parkStep(P, mv);
  }
  if (P.reason !== 'complete') return null;                 // 완주 안 한 걸음은 대상이 아니다
  const missing = [];
  for (const pr of PAIRS)
    if (!(E.parkPairExpressed(boardOf(), moves, pr, { skip: C.PARK_CAL_TURNS }) > 0)) missing.push(pr.join(''));
  return { moves, missing };
}

const list = C.PARK_CROSSINGS.filter(c => !ONLY.length || ONLY.includes(c.id));
console.log(`⑤ 강제 가독성 반례 사냥 — 시드 1..${NSEEDS} · 정책 3 + 무작위 ${ROLLS} · 완주한 걸음만 판정\n`);
console.log('슬롯  상태      완주표본  반례  빠진 쌍(횟수)                최단 반례 길이');
const rows = [];
for (const slot of list) {
  let done = 0, bad = 0, shortest = Infinity;
  const miss = { GC: 0, GN: 0, CN: 0 };
  for (let seed = 1; seed <= NSEEDS; seed++) {
    const s = seed >>> 0;
    const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0;
    const pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
    const demoCell = C._parkCrossingDemoCell(slot.kind, slot.demoMech, dSeed, slot.demoHaz);
    const play = C._parkCrossingPlayCell(slot.kind, demoCell, slot.playMech, pSeed, slot.playHaz, undefined, true);
    if (play.filtered !== true) continue;
    const boardOf = () => C._parkCrossBoard(slot.kind, play.cell);
    const rnd = lcg(seed * 7919 + slot.si);
    const pols = [polAtt('G'), polAtt('C'), polAtt('N'),
                  ...Array.from({ length: ROLLS }, () => polRandom(rnd))];
    for (const pol of pols) {
      const r = walk(boardOf, pol);
      if (!r) continue;
      done++;
      if (r.missing.length) {
        bad++; shortest = Math.min(shortest, r.moves.length);
        for (const k of r.missing) miss[k]++;
      }
    }
  }
  const verdict = !done ? '표본0' : bad ? '반례있음' : '반례못찾음';
  rows.push({ id: slot.id, live: !!slot.ship, done, bad, miss, verdict, shortest });
  console.log(`${slot.id.padEnd(5)} ${(slot.ship ? '라이브' : '미리보기').padEnd(9)}` +
    `${String(done).padStart(6)}  ${String(bad).padStart(4)}  ` +
    `GC ${String(miss.GC).padStart(3)} GN ${String(miss.GN).padStart(3)} CN ${String(miss.CN).padStart(3)}   ` +
    `${isFinite(shortest) ? String(shortest).padStart(6) + '수' : '     —'}   ${verdict}`);
}
const live = rows.filter(r => r.live);
const clean = rows.filter(r => r.verdict === '반례못찾음');
console.log(`\n=== 반례 못 찾은 슬롯 ${clean.length}/${rows.length} (라이브 ${clean.filter(r => r.live).length}/${live.length})`);
console.log(`    반례 있음: ${rows.filter(r => r.verdict === '반례있음').map(r => r.id).join(' ') || '(없음)'}`);
console.log('    주의 — "반례 못 찾음"은 통과가 아니라 **이 표본으로는 못 찾았다**는 뜻이다.');
console.log('    확정하려면 2단계 (상태 x posed) 전수 탐색이 필요하다.');
