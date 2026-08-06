#!/usr/bin/env node
/* tools/transfer-distance.mjs — 슬롯마다 **전이 거리와 그 거리가 나온 눈금**을 실측한다.

   왜 도구가 필요한가. 이 저장소는 전이 거리를 두 번 재려다 한 번 틀린 적이 있다 —
   화면이 제 나름대로 분모를 다시 유도해 "3/2"를 찍었다([[park-transfer-distance-two-stories]]).
   교훈은 **에피소드가 제 눈금을 선언하고 아무도 다시 유도하지 않는다**였고, 그래서 이 도구도
   `t.transfer.{distance, axes, axesChanged}` 를 **읽기만** 한다. 계산하지 않는다.

   두 눈금이 있다는 것도 그대로 낸다:
     크로싱  — 슬롯이 핀 박은 메커니즘 축 (goalMech / safetyMech / moveMech / fieldMech [+ arch])
     전이    — 무작위 쌍이 뽑은 공개 셀 축 (goalVariant / hazard / arch [+ safetyForm])
   둘은 **절대 합치지 않는다**. 합치면 점수가 전이 거리의 함수에서 셀 난이도의 함수가 된다.

     node tools/transfer-distance.mjs              # 사람이 읽는 표
     AA_JSON=/tmp/td.json node tools/transfer-distance.mjs
     AA_SEED=42 node tools/transfer-distance.mjs   # 다른 런 시드로

   시드에 따라 달라지는가? 크로싱의 축 목록은 슬롯이 핀 박으므로 시드 불변이고, 무작위
   전이 에피소드의 거리는 시드마다 다르다. 그래서 표는 크로싱만 싣고, 전이 쪽은 분포로 낸다. */
import { writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));

const SEED = Number(process.env.AA_SEED) || 42;
const SEEDS = (process.env.AA_SEEDS || '42,7,101').split(',').map(Number).filter(Boolean);

const AX_KR = { goalMech: '목표 문법', safetyMech: '안전 형태', moveMech: '이동 동사',
                fieldMech: '필드 메커니즘', arch: '아키타입',
                goalVariant: '목표 종류', hazard: '위험 종류', safetyForm: '안전 형태' };
const lab = (a) => AX_KR[a] || a;

const run = C.createRun({ ...C.LIVE_OPTS, seed: SEED });
const rows = [];
for (const slot of C.PARK_CROSSINGS) {
  if (!(slot.ship || slot.open)) { rows.push({ id: slot.id, seatable: false }); continue; }
  const t = C.runParkCrossing(run, slot.id);
  const tr = t.transfer;
  rows.push({ id: slot.id, seatable: true, live: !!slot.ship, kind: t.tile.kind,
              distance: tr.distance, axes: tr.axes.slice(), changed: tr.axesChanged.slice() });
}

console.log(`전이 거리 — 크로싱 눈금 (런 시드 ${SEED}; 축 목록은 슬롯이 핀 박으므로 시드 불변)\n`);
console.log('슬롯   상태        거리   눈금        바뀐 축');
for (const r of rows) {
  if (!r.seatable) { console.log(`${r.id.padEnd(6)} ${'착석불가'.padEnd(10)}   —`); continue; }
  console.log(`${r.id.padEnd(6)} ${(r.live ? '라이브' : '미리보기').padEnd(10)} ` +
    `${String(r.distance).padStart(2)}/${r.axes.length}   ` +
    `${String(r.axes.length).padStart(2)}축      ${r.changed.map(lab).join(' · ')}`);
}
const seat = rows.filter(r => r.seatable);
const hist = {};
for (const r of seat) hist[r.distance] = (hist[r.distance] || 0) + 1;
console.log(`\n크로싱 ${seat.length}자리 — 거리 분포 ` +
  Object.keys(hist).sort().map(d => `${d}: ${hist[d]}`).join(' · ') +
  ` · 최광폭 눈금 ${Math.max(...seat.map(r => r.axes.length))}축`);

// 무작위 전이 세션은 시드마다 다른 거리를 뽑는다 — 그래서 분포로만 말한다.
const tHist = {};
let tAxes = 0;
for (const s of SEEDS) {
  const r2 = C.createRun({ ...C.LIVE_OPTS, seed: s });
  for (let ep = 0; ep < 10; ep++) {
    const t = C.runParkTransfer(r2, ep);
    tHist[t.transfer.distance] = (tHist[t.transfer.distance] || 0) + 1;
    tAxes = Math.max(tAxes, t.transfer.axes.length);
  }
}
console.log(`전이 세션 ${SEEDS.length}시드 × 10판 — 거리 분포 ` +
  Object.keys(tHist).sort().map(d => `${d}: ${tHist[d]}`).join(' · ') + ` · 최광폭 ${tAxes}축`);

// 사실 파일은 **항상** 쓴다(yard-facts.json 선례). 문서는 이 파일과 대조되므로, 도구를
// 돌리고도 파일이 안 나오면 문서 검사기가 낡은 값을 계속 초록으로 통과시킨다.
const OUT = process.env.AA_JSON || join(ROOT, 'tutorial', 'transfer-facts.json');
writeFileSync(OUT, JSON.stringify({ seed: SEED, generated: process.env.AA_STAMP || null,
                                    rows, transferHist: tHist }, null, 1) + '\n');
console.log(`\n사실 파일: ${OUT}`);
