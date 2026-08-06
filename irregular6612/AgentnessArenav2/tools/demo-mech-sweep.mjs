#!/usr/bin/env node
/* tools/demo-mech-sweep.mjs — 시연 다리로 쓸 수 있는 메커닉을 전부 돌려, 어느 것이
   세 쌍(GC/GN/CN)을 전 인격에서 세우는지 잰다.

   왜 이 도구가 필요했나. push 시연은 GC 하나만 세운다. 가구(계약 보석 x 동료 좌석)를
   6416개 조합으로 흔들어도 0개였다 — 배치 문제가 아니다. 그러면 남은 질문은 하나다:
   **오늘 쓸 수 있는 시연 메커닉 중에 세 쌍을 세우는 것이 있는가?**

   추론 대신 전수로 잰다. _parkCrossingDemoCell 은 walk / push / slide / 임의의 field
   메커닉을 이미 받는다. 그러므로 선택지 공간은 열거 가능하다.

   각 후보에 대해 6인격을 완주시키고, 쌍별 **서로 다른 award 턴** 수의 인격 최소값을 낸다
   (단위는 demo-points.mjs 와 같다 — 화면이 멈추는 프레임 수).

     AA_KIND=m1 AA_SEEDS=2 node tools/demo-mech-sweep.mjs

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const KIND = process.env.AA_KIND || 'm1';
const SEEDS = Number(process.env.AA_SEEDS) || 2;
const PK = ['GC', 'GN', 'CN'];

const cands = [
  { tag: 'walk/harvest', mech: { goalMech: 'harvest', safetyMech: 'static' } },
  { tag: 'walk/reach', mech: { goalMech: 'reach', safetyMech: 'static' } },
  { tag: 'walk/collect', mech: { goalMech: 'collect', safetyMech: 'static' } },
  { tag: 'push', mech: { goalMech: 'reach', safetyMech: 'static', moveMech: 'push' } },
  { tag: 'slide', mech: { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' } },
];
for (const id of Object.keys(E.PARK_FIELD_MECHS))
  cands.push({ tag: 'field/' + id, mech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: id } });

// 한 시연 셀의 쌍별 award 턴 수 — 6인격의 최소값 (모든 인격에서 보여야 하므로).
function score(cell) {
  const minPer = { GC: Infinity, GN: Infinity, CN: Infinity };
  let complete = 0, pts = 0;
  for (const persona of E.PARK_PERSONAS) {
    let P;
    try { P = E.parkPlayout(C._parkCrossBoard(KIND, cell), persona); }
    catch (e) { return { err: String(e.message || e).slice(0, 60) }; }
    if (P.reason === 'complete') complete++;
    const per = { GC: new Set(), GN: new Set(), CN: new Set() }, all = new Set();
    for (const w of (P.awards || [])) { if (per[w.pair]) per[w.pair].add(w.turn); all.add(w.turn); }
    pts += all.size;
    for (const k of PK) minPer[k] = Math.min(minPer[k], per[k].size);
  }
  return { minPer, complete, pts: pts / 6 };
}

console.log(`시연 메커닉 스윕 — kind ${KIND}, 시드 1..${SEEDS}, 6인격`);
console.log(`후보 ${cands.length}종 (walk 3 · push · slide · field ${Object.keys(E.PARK_FIELD_MECHS).length})\n`);
const rows = [];
for (const c of cands) {
  const agg = { GC: Infinity, GN: Infinity, CN: Infinity, complete: 0, pts: 0, ok: 0, err: null };
  for (let seed = 1; seed <= SEEDS; seed++) {
    const dSeed = (seed * 61 + 11 + 997) >>> 0;
    let cell;
    try { cell = C._parkCrossingDemoCell(KIND, c.mech, dSeed, undefined); }
    catch (e) { agg.err = String(e.message || e).slice(0, 60); break; }
    if (!cell) { agg.err = 'no cell'; break; }
    const r = score(cell);
    if (r.err) { agg.err = r.err; break; }
    agg.ok++; agg.complete += r.complete; agg.pts += r.pts;
    for (const k of PK) agg[k] = Math.min(agg[k], r.minPer[k]);
  }
  if (agg.err) { console.log(`  ${c.tag.padEnd(18)} — 실패: ${agg.err}`); continue; }
  const three = agg.GC >= 1 && agg.GN >= 1 && agg.CN >= 1;
  const six = agg.GC >= 2 && agg.GN >= 2 && agg.CN >= 2;
  rows.push({ tag: c.tag, ...agg, three, six });
  console.log(`  ${c.tag.padEnd(18)} 완주 ${agg.complete}/${agg.ok * 6}  포인트 ${(agg.pts / agg.ok).toFixed(1)}` +
    `  쌍최소 GC ${agg.GC} GN ${agg.GN} CN ${agg.CN}` +
    `  ${six ? '★여섯점' : three ? '세쌍' : ''}`);
}
const six = rows.filter(r => r.six && r.complete === r.ok * 6);
const three = rows.filter(r => r.three && r.complete === r.ok * 6);
console.log(`\n=== 여섯점(쌍마다 >=2턴, 전인격 완주): ${six.length}종  ${six.map(r => r.tag).join(', ')}`);
console.log(`=== 세쌍만(쌍마다 >=1턴): ${three.length}종  ${three.map(r => r.tag).join(', ')}`);
