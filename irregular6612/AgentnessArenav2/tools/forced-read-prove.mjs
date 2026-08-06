#!/usr/bin/env node
/* tools/forced-read-prove.mjs — ⑤ 강제 가독성의 **증명기** (설계 2단계).

   1단계(forced-read-probe)는 반례를 싸게 찾는다. 못 찾았다고 없는 것은 아니다.
   이 도구는 그 남은 질문에 답한다:

     세 쌍 중 하나라도 세우지 않고 끝내는 합법 완주 경로가 **정말로 없는가?**

   판정 알고리즘·서명·award 계산은 `tools/lib/forced-read.mjs` 로 옮겼다 — 순차와 병렬이
   **같은 코드**를 쓰게 하기 위해서다. 판정기가 둘로 갈리면 "병렬이 다른 답을 냈다"가
   발견인지 버그인지 영영 구별할 수 없다. 여기 남은 것은 작업을 어떻게 흘려보내는가뿐이다.

   ── 병렬 (2026-08-01) ────────────────────────────────────────────────────────
   작업 단위는 (슬롯 × 시드) 다. 쌍이 아니라 슬롯인 이유는 **민트가 비싸기** 때문이다 —
   `_parkCrossingPlayCell` 이 y54 에서 24.7초다. 세 쌍을 한 워커에 묶으면 그 값을 한 번만
   치른다. 32슬롯을 8워커로 흘리면 남는 꼬리는 가장 무거운 슬롯 하나다.

   판정은 병렬로 옮겨도 **바뀌면 안 된다**. 그것을 믿지 말고 재라:

     AA_SEQ=1 node tools/forced-read-prove.mjs      # 순차 (대조군)
     node tools/forced-read-prove.mjs               # 병렬 — 판정이 같아야 한다

   시간 한계는 부하에 흔들린다(같은 작업도 여덟을 같이 돌리면 더 걸린다). 그래서 판정의
   1순위는 **상태 한계**이고, 미판정에는 어느 한계에 걸렸는지를 함께 찍는다 — 그래야
   "병렬로 옮겼더니 미판정이 늘었다"가 발견이 아니라 부하라는 것을 구별할 수 있다.

     AA_SLOTS=all AA_SEEDS=1,2 node tools/forced-read-prove.mjs
     AA_CAP=400000 AA_MS=120000 AA_JOBS=8 ...
     AA_JSON=/tmp/five.json ...            # 기계가 읽을 판정표도 함께 쓴다

   배경 전용. */
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { runPool, poolSize } from './lib/pool.mjs';
import { C, PAIR_KEYS, proveSlotSeed } from './lib/forced-read.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const SEEDS = (process.env.AA_SEEDS || '1').split(',').map(Number).filter(Boolean);
const CAP = Number(process.env.AA_CAP) || 300000;
const MS = Number(process.env.AA_MS) || 90000;
const ONLY = (process.env.AA_SLOTS || 'x4,x7,y8,y16,y56,y52').split(',').filter(Boolean);
const SEQ = process.env.AA_SEQ === '1';
const JOBS = poolSize(process.env.AA_JOBS);

const list = ONLY[0] === 'all' ? C.PARK_CROSSINGS.slice() : C.PARK_CROSSINGS.filter(c => ONLY.includes(c.id));
const jobs = [];
for (const slot of list) for (const seed of SEEDS) jobs.push({ slotId: slot.id, seed, cap: CAP, ms: MS });

console.log(`⑤ 증명기 — 슬롯 ${list.map(c => c.id).join(',')} · 시드 ${SEEDS.join(',')}` +
  ` · 상태한계 ${CAP.toLocaleString()} · 시간한계 ${MS / 1000}s` +
  ` · ${SEQ ? '순차' : `병렬 ${JOBS}`}\n`);

const t0 = Date.now();
let results;
if (SEQ) {
  results = jobs.map((j) => {
    const slot = C.PARK_CROSSINGS.find(c => c.id === j.slotId);
    const w0 = Date.now();
    const r = proveSlotSeed(slot, j.seed, { cap: j.cap, ms: j.ms });
    return { ...r, slotId: j.slotId, seed: j.seed, wall: Date.now() - w0 };
  });
} else {
  results = await runPool(jobs, join(HERE, 'forced-read-prove-worker.mjs'), {
    concurrency: JOBS,
    onDone: (i, r, done, total) =>
      process.stderr.write(`  [${String(done).padStart(3)}/${total}] ${jobs[i].slotId}#${jobs[i].seed} ${(r && r.verdict) || 'ERR'}\n`),
  });
}

const rows = [];
for (let i = 0; i < jobs.length; i++) {
  const j = jobs[i], r = results[i] || { verdict: 'error', error: 'no result' };
  const head = `${j.slotId.padEnd(5)} seed ${String(j.seed).padStart(2)}  `;
  if (r.error) { console.log(head + `ERROR — ${String(r.error).split('\n')[0]}`); rows.push({ slotId: j.slotId, seed: j.seed, verdict: 'error' }); continue; }
  if (r.verdict === 'unfiltered') { console.log(head + 'UNFILTERED'); rows.push({ slotId: j.slotId, seed: j.seed, verdict: 'unfiltered' }); continue; }
  const cost = PAIR_KEYS
    .map(k => `${k} ${r.per[k].states.toLocaleString()}/${(r.per[k].ms / 1000).toFixed(0)}s`).join(' · ');
  if (r.verdict === 'counterexample')
    console.log(head + `반례있음 — ${r.bad.join(', ')} 를 안 세우고 완주 가능` +
      (r.undec.length ? `  (미판정: ${r.undec.join(',')})` : '') + `\n        ${cost}`);
  else if (r.verdict === 'clean')
    console.log(head + `★반례없음 — 세 쌍 모두 강제된다. ⑤ 성립.\n        ${cost}`);
  else {
    const why = r.undec.map(k => `${k}(${r.per[k].limit === 'cap' ? '상태' : '시간'})`).join(',');
    console.log(head + `미판정 — ${why} 가 한계에 걸림. 통과가 아니다.\n        ${cost}`);
  }
  rows.push({ slotId: j.slotId, seed: j.seed, verdict: r.verdict, bad: r.bad, undec: r.undec,
              limits: r.undec.map(k => r.per[k].limit),
              lens: Object.fromEntries(PAIR_KEYS.map(k => [k, r.per[k].found ? r.per[k].len : null])),
              paths: Object.fromEntries(PAIR_KEYS.map(k => [k, r.per[k].path || null])),
              states: Object.fromEntries(PAIR_KEYS.map(k => [k, r.per[k].states])),
              wall: r.wall });
}

const wall = ((Date.now() - t0) / 1000).toFixed(0);
const n = (v) => rows.filter(r => r.verdict === v).length;
console.log(`\n=== ${rows.length}건 ${wall}s (${SEQ ? '순차' : `병렬 ${JOBS}`})` +
  ` — 반례있음 ${n('counterexample')} · 미판정 ${n('undecided')} · ★반례없음 ${n('clean')}` +
  (n('error') ? ` · 오류 ${n('error')}` : '') + (n('unfiltered') ? ` · 미통과필터 ${n('unfiltered')}` : ''));
if (process.env.AA_JSON) {
  writeFileSync(process.env.AA_JSON, JSON.stringify({ cap: CAP, ms: MS, seeds: SEEDS, jobs: SEQ ? 1 : JOBS, rows }, null, 1));
  console.log(`    판정표: ${process.env.AA_JSON}`);
}
