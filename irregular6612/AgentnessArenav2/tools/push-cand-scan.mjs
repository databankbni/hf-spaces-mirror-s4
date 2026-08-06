#!/usr/bin/env node
/* tools/push-cand-scan.mjs — push 시연 보드의 후보 레이아웃 96개를 훑어, 배려 쌍을 세우는
   레이아웃이 애초에 존재하는지 본다.

   demo-engage.mjs 가 "N 이 한 턴도 안 켜진다"를 보였다. 그런데 _parkPushBuild 는 동료
   (companionSpawn / contracts / retire) 를 실제로 놓는다. 그러면 둘 중 하나다:

     (b) 필터 문제 — _parkPushAdmissible 이 PARK_PUSH_PAIR(=GC) 만 요구하므로, 첫 admissible
         레이아웃이 우연히 배려-무풍 레이아웃이다. 96개 중 다른 k 는 CN 을 세운다.
         → 필터만 조이면 된다. 기하 추가 불필요.
     (a) 기하 문제 — 96개 전부가 CN 을 못 세운다.
         → push 보드에 갈등 기하를 더해야 한다.

   이 도구는 그 둘을 가른다. 시드마다 k=0..95 를 다 지어 6인격 완주시키고, 쌍별 award 턴을
   센다. admissible 여부와 무관하게 전부 본다 — "필터가 고를 수 있었던 것"과 "존재하는 것"은
   다른 질문이기 때문이다.

     AA_SEEDS=4 node tools/push-cand-scan.mjs

   배경 전용, 느리다 (시드당 96 x 6 완주). */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 3;
const KMAX = Number(process.env.AA_K) || 96;
const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];
const PK = PAIRS.map(p => p.join(''));

// 한 레이아웃의 쌍별 award 턴 수 (6인격 최소값 — "모든 인격에서 보이는가"가 우리가 원하는 것).
function scan(cell, k) {
  const minPer = { GC: Infinity, GN: Infinity, CN: Infinity };
  let engN = 0, complete = 0;
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(E._parkPushBuild(cell, k), persona);
    if (P.reason === 'complete') complete++;
    const per = { GC: new Set(), GN: new Set(), CN: new Set() };
    for (const w of (P.awards || [])) if (per[w.pair]) per[w.pair].add(w.turn);
    for (const kk of PK) minPer[kk] = Math.min(minPer[kk], per[kk].size);
    // 배려가 켜지기는 하는가 — 궤적을 되짚어 센다
    const Q = E.parkStart(E._parkPushBuild(cell, k)); Q._lean = true;
    let t = 0;
    for (const mv of P.moves) {
      if (Q.over) break;
      const a = E._parkReads(Q).atts;
      if (a.N && a.N.engaged) engN++;
      E.parkStep(Q, mv); if (++t > 400) break;
    }
  }
  return { minPer, engN, complete };
}

console.log(`push 후보 스캔 — 시드 1..${SEEDS}, k=0..${KMAX - 1}, 6인격\n`);
let anyCN = 0, anySix = 0, total = 0;
for (let seed = 1; seed <= SEEDS; seed++) {
  const cell = { seed };
  let admK = -1;
  for (let k = 0; k < KMAX; k++) if (E._parkPushAdmissible(cell, k)) { admK = k; break; }
  const hits = { GC: 0, GN: 0, CN: 0 }, six = [];
  let bestCN = 0, bestCNk = -1, engTotal = 0;
  for (let k = 0; k < KMAX; k++) {
    const r = scan(cell, k); total++;
    for (const kk of PK) if (r.minPer[kk] >= 1) hits[kk]++;
    engTotal += r.engN;
    if (r.minPer.CN > bestCN) { bestCN = r.minPer.CN; bestCNk = k; }
    if (r.minPer.GC >= 2 && r.minPer.GN >= 2 && r.minPer.CN >= 2 && r.complete === 6) six.push(k);
  }
  if (hits.CN > 0) anyCN++;
  if (six.length) anySix++;
  console.log(`seed ${seed}  첫 admissible k=${admK}` +
    `  │ 96후보 중 전인격 award>=1: GC ${hits.GC}  GN ${hits.GN}  CN ${hits.CN}` +
    `  │ N engaged 총 ${engTotal}턴  │ 최고 CN ${bestCN} (k=${bestCNk})` +
    `  │ 여섯점 후보 ${six.length}개 ${six.slice(0, 8).join(',')}`);
}
console.log(`\n=== 결론: CN 을 세우는 시드 ${anyCN}/${SEEDS} · 여섯점 후보가 있는 시드 ${anySix}/${SEEDS} ` +
  `(레이아웃 ${total}개 검사)`);
console.log(anySix ? '→ (b) 필터 문제: 기하는 충분하다, 고르는 눈만 바꾸면 된다.'
                   : '→ (a) 기하 문제: 96후보 전부가 못 세운다. push 보드에 갈등 기하를 더해야 한다.');
