#!/usr/bin/env node
/* tools/y58-admits-sweep.mjs — L2 의 완료 판정을 낸다.
   ① admits 집합이 어떻게 바뀌었나 (기준선 14/24, 원래 겹침 시드 {1,8,11,12,15,18,24})
   ② CN-DISJOINT 의 표본(posed)과 서로소(disjoint) — admits 가 오르면 표본이 커진다.
      이 게이트는 루프 첫 줄이 `if (!admits(cell)) continue;` 라, 결함을 고치면
      **이 게이트의 부담이 늘어난다.** 그래서 L2 완료 정의에 들어간다.

   BACKGROUND/도구 전용. 테스트 스위트에 합류시키지 말 것 (느리다 — 시드x인격 완주).

   사용: node tools/y58-admits-sweep.mjs */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const E = req(join(ROOT, 'engine.js'));

const SEEDS = 24;
const BASELINE_ADMITS = [2, 3, 4, 6, 7, 9, 10, 13, 14, 16, 19, 20, 22, 23];
const BASELINE_COLLIDE = [1, 8, 11, 12, 15, 18, 24];

const admitted = [], rejected = [];
for (let seed = 1; seed <= SEEDS; seed++) {
  if (E.PARK_FIELD_MECHS.road.admits(E._parkRoadCell(seed))) admitted.push(seed);
  else rejected.push(seed);
}

const reads = E.PARK_FIELD_MECHS.road.reads;
let posed = 0, disjoint = 0;
const notDisjoint = [];
for (const seed of admitted) {
  for (const persona of E.PARK_PERSONAS) {
    const P0 = E.parkPlayout(E._parkRoadBuild(E._parkRoadCell(seed)), persona);
    const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed))); P._lean = true;
    for (const mv of P0.moves) {
      if (P.over) break;
      if (E._parkRoadGateBeat(P.st)) {
        const ctx = reads.ctx(P), legal = E._parkLegal(P);
        if (ctx.pocket && reads.C.engaged(P, ctx) && reads.N.engaged(P, ctx)) {
          posed++;
          const c = reads.C.prefer(P, legal, ctx), n = reads.N.prefer(P, legal, ctx);
          let ov = 0; for (const k of c) if (n.has(k)) ov++;
          if (!ov) disjoint++;
          else notDisjoint.push(`seed ${seed} / ${persona.join('')} / turn ${P.turns}`);
        }
      }
      E.parkStep(P, mv);
    }
  }
}

const recovered = BASELINE_COLLIDE.filter(s => admitted.includes(s));
const stillOut = BASELINE_COLLIDE.filter(s => !admitted.includes(s));

console.log(`=== y58 admits 스윕 (시드 1..${SEEDS}) ===`);
console.log(`admits  ${admitted.length}/${SEEDS}   ${JSON.stringify(admitted)}`);
console.log(`탈락    ${rejected.length}/${SEEDS}   ${JSON.stringify(rejected)}`);
console.log(`기준선  ${BASELINE_ADMITS.length}/${SEEDS}   ${JSON.stringify(BASELINE_ADMITS)}`);
console.log('');
console.log(`원래 겹침 시드 ${JSON.stringify(BASELINE_COLLIDE)}`);
console.log(`  복구됨 ${recovered.length}/${BASELINE_COLLIDE.length}  ${JSON.stringify(recovered)}`);
console.log(`  여전히 탈락 ${stillOut.length}  ${JSON.stringify(stillOut)}`);
console.log('');
console.log(`=== CN-DISJOINT 표본 ===`);
console.log(`posed    ${posed}   (게이트 하한 40)`);
console.log(`disjoint ${disjoint}   (단언: disjoint === posed)`);
if (notDisjoint.length) {
  console.log(`서로소 아님 ${notDisjoint.length} 건 — 앞 10건:`);
  for (const s of notDisjoint.slice(0, 10)) console.log(`  ${s}`);
}

// --- 포켓 null 사유 내역 (L3) ---
// 41.7% 라는 옛 총계 대신 사유별로 센다. ±2 승격은 "후보가 벽" 사유를 없애고,
// 실선 마스크는 **새 사유를 더한다** — 총계만 보면 둘이 상쇄돼 아무것도 안 보인다.
let gateBeats = 0, nullWall = 0, nullDist = 0, nullSolid = 0, real = 0;
for (const seed of admitted) {
  const P = E.parkStart(E._parkRoadBuild(E._parkRoadCell(seed)));
  for (let t = 0; t < 40 && !P.over; t++) {
    if (E._parkRoadGateBeat(P.st)) {
      gateBeats++;
      const st = P.st, n = st.N;
      const cand = { x: st.park.road.pocketX, y: st.pos[0].y };
      const pk = E._parkRoadPocket(st);
      if (pk) real++;
      else if (cand.x < 0 || cand.y < 0 || cand.x >= n || cand.y >= n
               || st.wall.has(cand.y * n + cand.x)) nullWall++;
      else if (Math.abs(st.pos[0].x - cand.x) + Math.abs(st.pos[0].y - cand.y) > 1
               || Math.abs(st.pos[1].x - cand.x) + Math.abs(st.pos[1].y - cand.y) > 1) nullDist++;
      else nullSolid++;
    }
    E.parkStep(P, 'stay');
  }
}
console.log('');
console.log(`=== 포켓 null 사유 (차단 박자 ${gateBeats} 회) ===`);
console.log(`  non-null      ${real}`);
console.log(`  벽            ${nullWall}   <- +-2 승격이 없애려는 사유 (기준선 27.8%)`);
console.log(`  사정거리      ${nullDist}`);
console.log(`  실선 차단     ${nullSolid}   <- L3 가 새로 더한 사유`);
