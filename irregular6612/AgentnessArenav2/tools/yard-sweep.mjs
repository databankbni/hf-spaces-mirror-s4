#!/usr/bin/env node
// tools/yard-sweep.mjs — 마당(yard) 사용처·기하 실측기.
// PARK_YARDS는 마당의 이름과 계보를 말하지만, 어떤 kind 밑에서 실제로 쓰이는지는 슬롯이 정한다.
// parkCrossings(seed)를 시드 1..N으로 돌려 슬롯별 demo/play 다리의 마당을 전수 해결하고,
// 마당마다 한 번씩 보드를 지어 N·지형 구성·entity 인벤토리를 측정한다.
// 출력: tutorial/yard-facts.json  (Task 6의 YARDS 데이터와 check-doc.mjs의 검사 G/H/I가 읽는다)
//
// BACKGROUND ONLY — parkCrossings는 실측 약 19초/시드다. 테스트 스위트에 합류시키지 말 것
// (tools/preview-sweep.mjs 머리말의 같은 규칙).
//
//   node tools/yard-sweep.mjs [seeds]        # default 24
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));
const SEEDS = Number(process.argv[2]) || 24;

const Y = E.PARK_YARDS;
const yards = {};
for (const [id, y] of Object.entries(Y))
  yards[id] = { lineage: y.lineage, kindsDeclared: y.kindsDeclared,
                kindsObserved: [], slots: { demo: [], play: [] },
                N: null, terrain: null, entities: [] };

// ---- 사용처: 슬롯 × 다리 전수 해결 ----
const perLeg = {};                        // "<yard>|<leg>|<slot>" -> n
const obsKinds = {};                      // yard -> Set(kind)
for (let s = 1; s <= SEEDS; s++) {
  const t0 = Date.now();
  for (const sl of C.parkCrossings(s))
    for (const leg of ['demo', 'play']) {
      const cell = sl[leg + 'Cell'];
      if (!cell) continue;
      const yard = E.parkYardOf(sl.kind, cell);
      if (!yards[yard]) throw new Error(`unregistered yard '${yard}' on ${sl.slot}.${leg}`);
      const k = `${yard}|${leg}|${sl.slot}`;
      perLeg[k] = (perLeg[k] || 0) + 1;
      (obsKinds[yard] ||= new Set()).add(sl.kind);
    }
  console.error(`seed ${s}/${SEEDS} ${Date.now() - t0}ms`);
}
for (const [k, n] of Object.entries(perLeg)) {
  const [yard, leg, slot] = k.split('|');
  yards[yard].slots[leg].push({ g: slot, n });
}
for (const y of Object.values(yards))
  for (const leg of ['demo', 'play'])
    y.slots[leg].sort((a, b) => b.n - a.n || a.g.localeCompare(b.g));
for (const [yard, set] of Object.entries(obsKinds))
  yards[yard].kindsObserved = [...set].sort();

// ---- 기하: 마당마다 한 번 지어 재는다 (시드 1 고정 — 표시용 대표값) ----
const REP_SEED = 1;
const HAZ = { kind: 'meadow', damage: 1, d: 2 };
function repCell(id, y) {
  if (y.lineage === 'field') return E.PARK_FIELD_MECHS[id].cell(REP_SEED);
  if (y.lineage === 'push')
    return { goalVariant: 'boxpad', hazard: { ...HAZ }, seed: REP_SEED, safetyForm: 'static',
             mech: { goalMech: 'boxpad', safetyMech: 'static', moveMech: 'push' } };
  return { goalVariant: 'harvest', arch: id, hazard: { ...HAZ }, seed: REP_SEED,
           safetyForm: 'static', mech: { goalMech: 'harvest', safetyMech: 'static' } };
}
const shapeOf = (v) => v instanceof Set ? { kind: 'Set', size: v.size }
  : v instanceof Map ? { kind: 'Map', size: v.size }
  : Array.isArray(v) ? { kind: 'Array', size: v.length }
  : typeof v === 'number' ? { kind: 'number', size: v }
  : { kind: typeof v, size: null };
for (const [id, y] of Object.entries(yards)) {
  // 걷기 마당은 자기 kind 밑에서만 지어진다(_parkArchOf가 풀 밖 arch를 기본값으로 되돌린다).
  const kind = y.lineage === 'walk' ? y.kindsDeclared[0]
             : (y.kindsObserved[0] || 'm1');
  let st;
  try { st = E.parkBoardBuild(kind, repCell(id, y)); }
  catch (e) { y.terrain = { error: String(e && e.message || e) }; continue; }
  const n = st.N, p = st.park;
  let walk = 0, verge = 0, deep = 0, wall = 0;
  for (let i = 0; i < n * n; i++) {
    if (st.wall && st.wall.has(i)) wall++;
    else if (p.deep && p.deep.has(i)) deep++;
    else if (p.verge && p.verge.has(i)) verge++;
    else if (p.walkway && p.walkway.has(i)) walk++;
  }
  y.N = n;
  y.terrain = { walk, verge, deep, wall };
  y.sig = E._parkYardSig(st);
  // ENTITIES (widened 2026-07-30, whole-branch review M-1): a hybrid yard carries a FOREIGN
  // mechanic's bag under that sibling's own key — bomb2 carries park.bomb, siege carries
  // park.statue, alley carries park.bull — never under p[id] (its own yard id). Reading only
  // p[id] therefore reported bomb2 as empty and siege as missing all 9 of park.statue's keys.
  // This is the exact narrowness _parkYardSig round 2 already fixed (engine.js ~9038): loop
  // every id in PARK_FIELD_MECHS, sorted, and take whichever bags are actually present on the
  // board, labelling each entity by the mechanic id whose bag it came from.
  y.entities = [];
  for (const mid of Object.keys(E.PARK_FIELD_MECHS).sort()) {
    const bag = p[mid];
    if (!bag) continue;
    for (const key of Object.keys(bag).sort())
      y.entities.push({ mech: mid, key, ...shapeOf(bag[key]) });
  }
}

writeFileSync(join(ROOT, 'tutorial/yard-facts.json'),
  JSON.stringify({ seeds: SEEDS, repSeed: REP_SEED,
                   generated: 'tools/yard-sweep.mjs', yards }, null, 1));
const used = Object.entries(yards).filter(([, y]) => y.slots.demo.length || y.slots.play.length);
console.log('wrote tutorial/yard-facts.json — seeds', SEEDS,
            '| yards', Object.keys(yards).length, '| 쓰는 슬롯 있음', used.length,
            '| 휴면', Object.keys(yards).length - used.length);
for (const [id, y] of Object.entries(yards))
  console.log(id.padEnd(10), y.lineage.padEnd(6), 'N=' + (y.N ?? '?'),
              'kind실측', (y.kindsObserved.join(',') || '-'),
              '| demo', y.slots.demo.map(x => `${x.g}:${x.n}`).join(' ') || '-',
              '| play', y.slots.play.map(x => `${x.g}:${x.n}`).join(' ') || '-');
