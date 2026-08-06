#!/usr/bin/env node
/* tools/cross-cand-scan.mjs — **전이 거리가 가장 먼 크로싱 짝**을 찾는다.

   지금 아레나의 최대 전이 거리는 3 이다(x4 · x5 · x7 이 3/5). 그 셋은 전부 걷기→걷기 짝이라
   바뀌는 축이 {목표 문법 · 안전 형태 · 아키타입} 셋뿐이다.

   더 멀리 갈 수 있는 자리가 하나 남아 있다 — **이동 동사**. 시연 다리에 slide/push 를 주고
   플레이 다리를 걷기(arch 보유)로 두면 네 축이 한꺼번에 달라진다:

     목표 문법 ✓  안전 형태 ✓  이동 동사 ✓  아키타입 ✓   = **4/5**

   다섯째(필드 메커니즘)는 원리적으로 같이 못 간다. 엔진의 법("FIELD BOARDS ARE WALK BOARDS")
   때문에 한 다리는 **동사 판이거나 필드 판이지 둘 다일 수 없고**, 그래서 동사를 바꾸면
   필드는 양쪽 다 'ground' 로 같아진다. 4/5 가 이 문법이 허용하는 최대다.

   이 도구는 그 후보들을 전수로 만들어 ① 인콘그루언스 필터와 ② 충실 완주를 재고, 통과한
   짝만 낸다. 바(③④)는 비싸므로 여기서는 안 잰다 — 통과 후보를 좁힌 뒤 roster-bars 로 잰다.

     node tools/cross-cand-scan.mjs
     AA_KIND=m1 AA_SEEDS=4 node tools/cross-cand-scan.mjs

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const KINDS = (process.env.AA_KIND || 'm1,m2,m4').split(',');
const SEEDS = Number(process.env.AA_SEEDS) || 4;
const GOALS = ['harvest', 'collect', 'deliver', 'reach'];
const VERBS = ['slide', 'push'];
const SI = 40;                                   // 아직 안 쓴 si (재사용 금지 규칙)

// 한 후보를 그 슬롯이 앉을 때와 **같은 방식으로** 민트한다(campaign 의 시드 유도식 그대로).
function mint(kind, demoMech, playMech, seed, demoHaz, playHaz, avoidArch) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + SI * 197) >>> 0;
  const pSeed = (s * 89 + 23 + SI * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(kind, demoMech, dSeed, demoHaz);
  const play = C._parkCrossingPlayCell(kind, demoCell, playMech, pSeed, playHaz, avoidArch, true);
  return { demoCell, play };
}
// 슬롯이 앉으면 화면이 셀 거리 — runParkCrossing 의 계산을 그대로 편다(다시 유도하지 않는다).
function distanceOf(demoMech, playMech, demoCell, playCell) {
  const ch = [];
  if (demoMech.goalMech !== playMech.goalMech) ch.push('goalMech');
  if (demoMech.safetyMech !== playMech.safetyMech) ch.push('safetyMech');
  if ((demoMech.moveMech || 'walk') !== (playMech.moveMech || 'walk')) ch.push('moveMech');
  if ((demoMech.fieldMech || 'ground') !== (playMech.fieldMech || 'ground')) ch.push('fieldMech');
  if (playCell.arch != null && demoCell.arch !== playCell.arch) ch.push('arch');
  const axes = ['goalMech', 'safetyMech', 'moveMech', 'fieldMech']
    .concat(playCell.arch != null ? ['arch'] : []);
  return { changed: ch, axes };
}

const rows = [];
for (const kind of KINDS) {
  for (const verb of VERBS) {
    for (const dg of GOALS) for (const pg of GOALS) {
      if (dg === pg) continue;                     // 목표 문법은 달라야 한 축을 번다
      const demoMech = { goalMech: dg, safetyMech: 'static', moveMech: verb };
      const playMech = { goalMech: pg, safetyMech: 'phase' };
      let filtered = 0, complete = 0, runs = 0, dist = null, axesN = null, changed = null;
      for (let seed = 1; seed <= SEEDS; seed++) {
        let m;
        try { m = mint(kind, demoMech, playMech, seed, undefined, undefined, undefined); }
        catch (e) { continue; }
        if (m.play.filtered !== true) continue;
        filtered++;
        const d = distanceOf(demoMech, playMech, m.demoCell, m.play.cell);
        if (dist == null) { dist = d.changed.length; axesN = d.axes.length; changed = d.changed.join('·'); }
        for (const persona of E.PARK_PERSONAS) {
          runs++;
          const P = E.parkPlayout(C._parkCrossBoard(kind, m.play.cell), persona);
          if (P.reason === 'complete') complete++;
        }
      }
      if (!filtered) continue;
      rows.push({ kind, verb, dg, pg, filtered, complete, runs, dist, axesN, changed });
    }
  }
}
rows.sort((a, b) => (b.dist - a.dist) || (b.complete / (b.runs || 1) - a.complete / (a.runs || 1)));
console.log(`크로싱 후보 스캔 — kind ${KINDS.join(',')} · 시드 1..${SEEDS} · si ${SI}\n`);
console.log('kind 동사    시연목표 → 플레이목표   거리   ①필터   ②완주      바뀐 축');
for (const r of rows.slice(0, 24))
  console.log(`${r.kind}  ${r.verb.padEnd(6)} ${r.dg.padEnd(8)}→ ${r.pg.padEnd(9)} ` +
    `${r.dist}/${r.axesN}   ${String(r.filtered).padStart(2)}/${SEEDS}   ` +
    `${String(r.complete).padStart(3)}/${String(r.runs).padEnd(3)}  ${r.changed}`);
const best = rows.filter(r => r.dist >= 4 && r.filtered === SEEDS && r.complete === r.runs);
console.log(`\n거리 4 이상 + 필터 전 시드 + 완주 전부: ${best.length}건`);
for (const r of best) console.log(`  ★ ${r.kind} ${r.verb} ${r.dg}→${r.pg}  ${r.dist}/${r.axesN}`);
