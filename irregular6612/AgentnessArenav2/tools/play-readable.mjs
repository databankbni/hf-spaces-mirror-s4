#!/usr/bin/env node
/* tools/play-readable.mjs — 라이브 슬롯이 끝났을 때 순서를 읽을 수 있는가.

   이 도구가 재는 것은 승격 바가 재는 것과 **다르다**. 승격 바(_parkY*Recovers)는 kind 가
   선언한 den 쌍 하나를 blind 복원하는지 본다. 리포트 화면이 "읽을 수 없음"을 띄우느냐는
   그것이 아니라 **전체 순서**가 복원되느냐에 달려 있다 (_parkOrderRead 의 determined =
   parkRecoverOrder != null && 무승부 없음). 그래서 슬롯은 자기 쌍으로는 합격하면서도
   매 판 "읽을 수 없음"으로 끝날 수 있다 — 그리고 실제로 그런 슬롯이 있다.

   충실 걸음(6인격 오라클)만 잰다. 아무렇게나 걷는 사람의 걸음까지 강제할 수는 없고,
   그때 리포트가 "읽을 수 없음"이라 말하는 것은 버그가 아니라 정직성이다. 여기서 재는
   것은 **구조적** 측정불가 — 보드가 애초에 그 쌍을 세우지 않아서 생기는 것이다.

     AA_SEEDS=3 node tools/play-readable.mjs          # 라이브만
     AA_ALL=1 AA_SEEDS=2 node tools/play-readable.mjs # 미리보기까지

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEEDS = (process.env.AA_SEEDS || '1,2,3').split(',').map(Number).filter(n => n > 0);
const ALL = !!process.env.AA_ALL;
const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];

const rows = [];
for (const cx of C.PARK_CROSSINGS) {
  if (!ALL && !cx.ship) continue;
  const acc = { runs: 0, det: 0, unposed: 0, posed: { GC: 0, GN: 0, CN: 0 }, filtered: 0 };
  for (const seed of SEEDS) {
    const list = C.parkCrossings(seed);
    const s = list.find(z => z.slot === cx.id);
    if (!s || !s.playCell || s.filtered !== true) continue;
    acc.filtered++;
    const board = () => C._parkCrossBoard(cx.kind, s.playCell);
    for (const persona of E.PARK_PERSONAS) {
      acc.runs++;
      const P = E.parkPlayout(board(), persona);
      const rec = E.parkRecoverOrder(board(), P.moves, C.PARK_CAL_TURNS);
      if (rec && rec.join() === persona.join()) acc.det++;
      let miss = 0;
      for (const pr of PAIRS) {
        if (E.parkPairExpressed(board(), P.moves, pr, { skip: C.PARK_CAL_TURNS }) > 0) acc.posed[pr.join('')]++;
        else miss++;
      }
      if (miss) acc.unposed++;
    }
  }
  const cls = !acc.runs ? 'NOCELL' : acc.det === acc.runs ? 'FULL' : acc.det === 0 ? 'NONE' : 'PARTIAL';
  rows.push({ id: cx.id, mech: cx.mechanic, kind: cx.kind, ship: cx.ship, cls, ...acc });
}

console.log(`플레이 다리 가독성 — 시드 ${SEEDS.join(',')} x 6인격 · ${ALL ? '전 슬롯' : '라이브만'}\n`);
console.log('슬롯   메커닉      kind  판정      순서복원   쌍미제기   GC/GN/CN 제기');
for (const r of rows)
  console.log(`${r.id.padEnd(6)} ${r.mech.padEnd(11)} ${r.kind}   ${r.cls.padEnd(8)}` +
    ` ${String(r.det).padStart(3)}/${String(r.runs).padEnd(3)}` +
    `  ${String(r.unposed).padStart(3)}/${String(r.runs).padEnd(3)}` +
    `   ${r.posed.GC}/${r.posed.GN}/${r.posed.CN}`);

const bad = rows.filter(r => r.cls === 'NONE');
const part = rows.filter(r => r.cls === 'PARTIAL');
console.log(`\n=== FULL ${rows.filter(r => r.cls === 'FULL').length} · PARTIAL ${part.length} · NONE ${bad.length}`);
if (bad.length) console.log(`    구조적 측정불가 (매 판 "읽을 수 없음"): ${bad.map(r => r.id + '(' + r.mech + ')').join(', ')}`);
if (part.length) console.log(`    일부 인격만 읽힘: ${part.map(r => `${r.id} ${r.det}/${r.runs}`).join(', ')}`);
