#!/usr/bin/env node
/* tools/five-cell-sweep-worker.mjs — 셀 하나(메커닉 × 시드)의 ⑤ 판정 + admits.
   stdout 은 JSON 한 줄 전용(풀의 프로토콜). */
import { serveWorker } from './lib/pool.mjs';
import { E, PAIR_KEYS, avoidable } from './lib/forced-read.mjs';

serveWorker((job) => {
  const m = E.PARK_FIELD_MECHS[job.mech];
  if (!m || !m.cell || !m.build) throw new Error(`mech ${job.mech} has no cell/build`);
  const cell = m.cell(job.seed);
  // admits 는 판정 전에 본다 — 못 노는 판이면 ⑤ 가 서도 앉힐 수 없다. 그래서 **탐색을 아예
  // 안 돌린다**: 전 가족 스윕에서 이 한 줄이 일의 대부분을 지운다(못 노는 셀이 다수다).
  // 'unadmitted' 는 "⑤ 를 못 잰 것"이지 "⑤ 가 미달"이 아니다 — 표에서 따로 센다.
  const admits = m.admits ? !!m.admits(cell) : true;
  if (!admits && !job.proveAll) return { mech: job.mech, seed: job.seed, admits, verdict: 'unadmitted' };
  const boardOf = () => E.parkFieldBuild(cell);
  const per = {}, bad = [], undec = [];
  for (const k of PAIR_KEYS) {
    const r = avoidable(boardOf, k, { cap: job.cap, ms: job.ms });
    per[k] = r;
    if (r.undecided) undec.push(k);
    else if (r.found) bad.push(k);
  }
  return { mech: job.mech, seed: job.seed, admits,
           verdict: bad.length ? 'counterexample' : undec.length ? 'undecided' : 'clean',
           undec, lens: Object.fromEntries(PAIR_KEYS.map(k => [k, per[k].found ? per[k].len : null])) };
});
