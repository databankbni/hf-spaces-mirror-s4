#!/usr/bin/env node
/* test-shard.mjs — engine.test.js를 N개 stride 샤드로 병렬 실행한다.
   Usage: node tools/test-shard.mjs [N]        (기본: min(10, cores-2))
   env passthrough: TEST_FROM/TO를 주면 그 구간만 샤딩 (개발 루프용).
   Teeth: 실행된 idx 집합이 등록 총수와 정확히 일치 — 중복(stride 겹침)도
   누락(stride 틈)도 여기서 죽는다. 등록 총수는 전 샤드가 동의해야 한다.
   TEST_FROM/TO가 등록 총수 밖을 가리켜 창이 비면(expected<=0) 그 자체가
   하드 실패다 — "0/0 통과"는 아무것도 재지 않은 것이지 성공이 아니다. */
import { spawn } from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const N = parseInt(process.argv[2] || '', 10) || Math.min(10, Math.max(2, os.cpus().length - 2));
const t0 = Date.now();
let passSum = 0;
let failedShard = -1;
const procs = [];
const shardTotals = new Map();   // k -> registered total this shard reported
const executedIdx = new Set();   // every distinct test idx that printed PASS
const duplicateIdx = [];         // idx values seen more than once (stride overlap)

// TEST_TIMINGS: each child writing the SAME path leaves only the last shard's
// data as silent garbage. Give each shard its own derived path instead.
const TIMINGS_BASE = process.env.TEST_TIMINGS || '';
function shardTimingsPath(k) {
  if (!TIMINGS_BASE) return '';
  const ext = path.extname(TIMINGS_BASE);
  const stem = ext ? TIMINGS_BASE.slice(0, -ext.length) : TIMINGS_BASE;
  return `${stem}.s${k}${ext || '.json'}`;
}

const waits = [];
for (let k = 0; k < N; k++) {
  const timingsPath = shardTimingsPath(k);
  const kid = spawn(process.execPath, ['engine.test.js'], {
    cwd: ROOT,
    env: {
      ...process.env,
      TEST_STRIDE: String(N),
      TEST_OFFSET: String(k),
      ...(TIMINGS_BASE ? { TEST_TIMINGS: timingsPath } : {}),
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  procs.push(kid);
  let buf = '';
  kid.stdout.on('data', (d) => {
    buf += d;
    let nl;
    while ((nl = buf.indexOf('\n')) !== -1) {
      const line = buf.slice(0, nl); buf = buf.slice(nl + 1);
      const pm = line.match(/^PASS (\d+) /);
      if (pm) {
        passSum++;
        const idx = parseInt(pm[1], 10);
        if (executedIdx.has(idx)) duplicateIdx.push(idx);
        executedIdx.add(idx);
      }
      const m = line.match(/^ALL PASS (\d+)(?: \(of (\d+) total; chunked run\))?$/);
      if (m) shardTotals.set(k, parseInt(m[2] || m[1], 10));
      console.log(`[s${k}] ${line}`);
    }
  });
  kid.stderr.on('data', (d) => process.stderr.write(`[s${k}] ${d}`));
  waits.push(new Promise((res) => {
    let settled = false;
    const finish = () => { if (!settled) { settled = true; res(); } };
    const fail = (why) => {
      if (failedShard === -1) {
        failedShard = k;
        if (why) console.error(`[s${k}] ${why}`);
        for (const p of procs) if (p !== kid && p.exitCode === null) p.kill();  // fail-fast
      }
    };
    // spawn failure raises 'error' (and often 'close' too) — route it into
    // the same failure path instead of letting it crash as unhandled.
    kid.on('error', (err) => { fail(`spawn error: ${err && err.message || err}`); finish(); });
    kid.on('close', (code) => {
      if (code !== 0) fail(null);
      finish();
    });
  }));
}
await Promise.all(waits);
const wall = ((Date.now() - t0) / 1000).toFixed(1);
if (failedShard !== -1) {
  console.error(`SHARDED FAIL (shard ${failedShard}) after ${wall}s — reproduce: TEST_STRIDE=${N} TEST_OFFSET=${failedShard} node engine.test.js`);
  process.exit(1);
}

// Every shard must agree on the registered total. Today registration is
// deterministic so they always do — but a future conditional test() would
// break that silently if the last-arriving shard's number just won by default.
if (shardTotals.size === 0) {
  console.error('SHARDED VACUOUS: no shard reported an ALL PASS summary — cannot verify anything ran');
  process.exit(1);
}
const totalsSeen = new Set(shardTotals.values());
if (totalsSeen.size > 1) {
  const disagreeing = [...shardTotals.entries()].map(([k, t]) => `s${k}=${t}`).join(', ');
  console.error(`SHARDED VACUOUS: shards disagree on the registered total — ${disagreeing}`);
  process.exit(1);
}
const total = [...totalsSeen][0];

// anti-vacuity: FROM/TO가 좁힌 런이면 기대치는 구간 폭, 아니면 등록 총수.
const from = parseInt(process.env.TEST_FROM || '1', 10);
const to = parseInt(process.env.TEST_TO || '1000000', 10);
const expected = Math.min(to, total) - Math.max(from, 1) + 1;
if (expected <= 0) {
  console.error(`SHARDED VACUOUS: TEST_FROM=${from} TEST_TO=${to} against ${total} registered tests yields an empty window (expected ${expected}) — refusing to report success having run nothing`);
  process.exit(1);
}
if (duplicateIdx.length > 0) {
  const dups = [...new Set(duplicateIdx)].join(', ');
  console.error(`SHARDED VACUOUS: idx executed more than once across shards: ${dups} — a stride bug double-ran tests`);
  process.exit(1);
}
// The load-bearing check: the SET of executed indices must equal the window,
// not just its size — a duplicate on one shard plus an omission on another
// would cancel out under a pure count. (passSum kept too; costs nothing.)
if (executedIdx.size !== expected || passSum !== expected) {
  console.error(`SHARDED VACUOUS: ${executedIdx.size} distinct idx executed (passSum ${passSum}) across ${N} shards, expected ${expected} — a stride skipped tests`);
  process.exit(1);
}
if (TIMINGS_BASE) {
  console.log(`TIMINGS: ${N} per-shard files written (${shardTimingsPath(0)} .. ${shardTimingsPath(N - 1)})`);
}
console.log(`SHARDED ALL PASS ${passSum}/${expected} in ${wall}s across ${N} shards`);
