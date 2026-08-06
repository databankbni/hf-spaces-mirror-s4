#!/usr/bin/env node
/* tools/roster-bars.mjs — 모든 크로싱의 승격 바를 같은 자로 재서 한 표로 낸다.

   승격 판정은 네 조건의 AND 다 (tools/slot-sweep.mjs:88 의 predicate 그대로):

     ① 인콘그루언스 필터  play.filtered === true   — 플레이 셀이 시연과 위치적으로 어긋나게
                                                     앉았는가 (스윕이 소진되면 false)
     ② 충실 완주          complete === 6           — 여섯 인격이 전부 살아서 끝내는가
     ③ 블라인드 순서 복원  full === 6              — 그 걸음만 보고 숨은 순서를 되짚는가
     ④ 표면 모방자        leaks === 0              — 시연 걸음을 플레이 보드에 그대로 재생한
                                                     흉내꾼이 쌍을 되짚지 **못**하는가

   ②③은 시드마다 6인격이므로 시드 N개면 분모가 6N 이다. 기본 6시드 = **36런**.
   ④는 탐침 수가 분모이고, **탐침 0회는 통과가 아니라 공허**이므로 그렇게 표시한다.

   미리보기 슬롯도 ship 등급 필터로 잰다 — "지금 어떻게 앉아 있나"가 아니라
   "바가 뭐라고 하나"를 보여 주는 표이기 때문이다.

     AA_SEEDS=6 node tools/roster-bars.mjs           # 사람이 읽는 표
     AA_SEEDS=6 AA_JSON=1 node tools/roster-bars.mjs # 문서에 심을 JSON

   배경 전용, 느리다 (슬롯당 시드 x 6인격 x (시연완주 + 플레이완주 + 복원 + 모방자 탐침)). */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const NSEEDS = Number(process.env.AA_SEEDS) || 6;
const JSONOUT = !!process.env.AA_JSON;
const ONLY = (process.env.AA_SLOTS || '').split(',').filter(Boolean);

function measure(slot, seed) {
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(slot.kind, slot.demoMech, dSeed, slot.demoHaz);
  // ship=true 를 강제한다 — 미리보기도 "바가 뭐라고 하나"로 재기 위해서다.
  const play = C._parkCrossingPlayCell(slot.kind, demoCell, slot.playMech, pSeed, slot.playHaz, undefined, true);
  if (play.filtered !== true) return { filtered: false };
  const board = () => C._parkCrossBoard(slot.kind, play.cell);
  const demoBoard = () => C._parkCrossBoard(slot.kind, demoCell);
  const pairs = E._parkKindPair(slot.kind);
  let complete = 0, full = 0, probes = 0, leaks = 0;
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(board(), persona);
    if (P.reason === 'complete') complete++;
    const rec = E.parkRecoverOrder(board(), P.moves, C.PARK_CAL_TURNS);
    if (rec && rec.join() === persona.join()) full++;
    const D = E.parkPlayout(demoBoard(), persona);
    const mim = E._parkSurfaceMimic(demoBoard(), D.moves, board());
    for (const pair of pairs) {
      if (!(E.parkPairExpressed(board(), mim, pair) > 0)) continue;   // 표현 0 = 증거 없음, 탐침 아님
      probes++;
      if (E.parkRecoverPairLex(board(), mim, pair,
            { expect: E._parkPushPairDir(persona, pair) }).recovered) leaks++;
    }
  }
  return { filtered: true, complete, full, probes, leaks,
           pairing: complete === 6 && full === 6 && leaks === 0 };
}

const rows = [];
const list = C.PARK_CROSSINGS.filter(c => !ONLY.length || ONLY.includes(c.id));
for (const slot of list) {
  const acc = { filtered: 0, complete: 0, full: 0, probes: 0, leaks: 0, pairing: 0 };
  for (let seed = 1; seed <= NSEEDS; seed++) {
    const r = measure(slot, seed);
    if (!r.filtered) continue;
    acc.filtered++;
    for (const k of ['complete', 'full', 'probes', 'leaks']) acc[k] += r[k];
    if (r.pairing) acc.pairing++;
  }
  const runs = NSEEDS * E.PARK_PERSONAS.length;
  const row = {
    id: slot.id, live: !!slot.ship, kind: slot.kind, mech: slot.mechanic,
    demo: slot.demoMech.fieldMech || slot.demoMech.moveMech || 'walk',
    play: slot.playMech.fieldMech || slot.playMech.moveMech || 'walk',
    seeds: NSEEDS, runs,
    filtered: acc.filtered, complete: acc.complete, full: acc.full,
    probes: acc.probes, leaks: acc.leaks, pairing: acc.pairing,
    // 판정은 네 조건의 AND 를 **모든 시드에서** 요구한다. 모방자는 탐침이 0 이면
    // "누수 0"이 공허하므로 따로 표시한다(통과로도, 실패로도 세지 않는다).
    verdict: acc.filtered === NSEEDS && acc.complete === runs && acc.full === runs && acc.leaks === 0
      ? 'pass' : 'short',
    mimicVacuous: acc.probes === 0,
  };
  rows.push(row);
  if (!JSONOUT)
    console.log(`${row.id.padEnd(4)} ${row.live ? '라이브  ' : '미리보기'} ${row.kind}  ` +
      `${row.demo.padEnd(7)}→${row.play.padEnd(8)} ` +
      `필터 ${String(row.filtered).padStart(2)}/${NSEEDS}  ` +
      `완주 ${String(row.complete).padStart(3)}/${runs}  ` +
      `복원 ${String(row.full).padStart(3)}/${runs}  ` +
      `모방자 ${String(row.leaks).padStart(3)}/${String(row.probes).padEnd(4)}` +
      `${row.mimicVacuous ? '(탐침0)' : '       '}  ` +
      `${row.verdict === 'pass' ? '★통과' : '미달'}`);
}
if (JSONOUT) console.log(JSON.stringify(rows));
else {
  const p = rows.filter(r => r.verdict === 'pass');
  console.log(`\n=== 시드 1..${NSEEDS} x 6인격 = ${NSEEDS * 6}런/슬롯 · 네 조건 전부 통과 ${p.length}/${rows.length}`);
  console.log(`    라이브인데 미달: ${rows.filter(r => r.live && r.verdict !== 'pass').map(r => r.id).join(' ') || '(없음)'}`);
  console.log(`    미리보기인데 통과: ${rows.filter(r => !r.live && r.verdict === 'pass').map(r => r.id).join(' ') || '(없음)'}`);
}
