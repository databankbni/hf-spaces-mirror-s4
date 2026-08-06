#!/usr/bin/env node
/* tools/five-cell-sweep.mjs — ⑤ 를 **설계하지 말고 찾아보자**.

   여덟 번의 보드 수정이 전부 실패했다(플레이 가능성이나 시그니처를 먹었다). 그런데 이
   저장소의 기본 관용구는 설계가 아니라 **생성-후-필터**다: 후보를 많이 만들고, 조건을
   통과하는 것만 앉힌다. ⑤ 에 그 관용구를 아직 한 번도 안 써 봤다.

   그래서 묻는다 — **모듈의 셀 시드를 넓게 쓸면, 이미 ⑤ 가 서는 판이 하나라도 있는가?**
   있으면 처방은 "그 시드를 앉혀라"이고, 그것은 가능한 가장 작은 맵 수정이다. 없으면 그
   모듈의 기하 가족 전체가 ⑤ 를 못 만든다는 뜻이고, 그것도 답이다(32슬롯 전수 대신 가족
   단위로 배제된다).

   판정은 모듈 보드에 직접 한다(`parkFieldBuild(mech.cell(seed))`) — 크로싱 층의 인콘그루언스
   필터를 통과하는지는 그 다음 물음이고, ⑤ 가 서지도 않는 판을 필터에 넣어 볼 이유가 없다.
   `admits` 도 함께 찍는다: ⑤ 가 서도 아무도 못 노는 판이면 소용없기 때문이다.

     node tools/five-cell-sweep.mjs ledge yield
     AA_FROM=1 AA_TO=48 AA_CAP=80000 AA_JOBS=8 node tools/five-cell-sweep.mjs bomb2

   배경 전용. */
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { writeFileSync } from 'node:fs';
import { runPool, poolSize } from './lib/pool.mjs';
import { E, PAIR_KEYS } from './lib/forced-read.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const FROM = Number(process.env.AA_FROM) || 1;
const TO = Number(process.env.AA_TO) || 48;
const CAP = Number(process.env.AA_CAP) || 80000;
const MS = Number(process.env.AA_MS) || 300000;
const JOBS = poolSize(process.env.AA_JOBS);
const MECHS = process.argv.slice(2).length ? process.argv.slice(2)
  : Object.keys(E.PARK_FIELD_MECHS).sort();

const jobs = [];
// AA_SEEDS 로 시드를 직접 줄 수 있다 — admits 를 통과하는 시드만 겨냥할 때 쓴다(⑤ 가 서도
// 못 노는 판은 앉힐 수 없으므로, 넓게 쓸기 전에 앉힐 수 있는 것부터 확정하는 편이 싸다).
const PICK = (process.env.AA_SEEDS || '').split(',').map(Number).filter(Boolean);
const SEEDS = PICK.length ? PICK : Array.from({ length: TO - FROM + 1 }, (_, i) => FROM + i);
for (const m of MECHS) for (const seed of SEEDS) jobs.push({ mech: m, seed, cap: CAP, ms: MS });

console.log(`⑤ 셀 스윕 — 메커닉 ${MECHS.join(',')} · 시드 ${FROM}..${TO} · 상태한계 ${CAP.toLocaleString()} · 병렬 ${JOBS}`);
console.log(`총 ${jobs.length}판. 찾는 것: **세 쌍 모두 강제되고 admits 도 통과하는 셀**\n`);

const t0 = Date.now();
const results = await runPool(jobs, join(HERE, 'five-cell-sweep-worker.mjs'), {
  concurrency: JOBS,
  onDone: (i, r, done, total) => {
    if (r && r.verdict === 'clean')
      process.stderr.write(`  ★ ${jobs[i].mech}#${jobs[i].seed} 반례없음 (admits ${r.admits})\n`);
    else if (done % 20 === 0) process.stderr.write(`  [${done}/${total}]\n`);
  },
});

const rows = [];
for (let i = 0; i < jobs.length; i++) {
  const j = jobs[i], r = results[i] || { verdict: 'error' };
  rows.push({ mech: j.mech, seed: j.seed, verdict: r.verdict, admits: r.admits,
              lens: r.lens, undec: r.undec });
}
const byMech = {};
for (const r of rows) {
  const b = byMech[r.mech] || (byMech[r.mech] = { clean: [], cleanAdmit: [], undec: 0, ce: 0, err: 0, unadm: 0, minLen: Infinity });
  if (r.verdict === 'unadmitted') { b.unadm++; continue; }
  if (r.verdict === 'clean') { b.clean.push(r.seed); if (r.admits) b.cleanAdmit.push(r.seed); }
  else if (r.verdict === 'undecided') b.undec++;
  else if (r.verdict === 'counterexample') { b.ce++; const ls = Object.values(r.lens || {}).filter(x => x != null); if (ls.length) b.minLen = Math.min(b.minLen, ...ls); }
  else b.err++;
}
console.log('\n메커닉      못놈  반례  미판정  ★강제  그중 admits 통과   최단 반례');
for (const [m, b] of Object.entries(byMech))
  console.log(`${m.padEnd(11)} ${String(b.unadm).padStart(4)} ${String(b.ce).padStart(5)} ${String(b.undec).padStart(6)} ${String(b.clean.length).padStart(6)}` +
    `  ${(b.cleanAdmit.length ? b.cleanAdmit.join(',') : '(없음)').padEnd(20)} ${isFinite(b.minLen) ? b.minLen + '수' : '—'}`);
const win = Object.entries(byMech).filter(([, b]) => b.cleanAdmit.length);
console.log(win.length
  ? `\n★ 앉힐 수 있는 ⑤ 판이 있다: ${win.map(([m, b]) => `${m}#${b.cleanAdmit[0]}`).join(' · ')}`
  : '\n이 범위에는 ⑤ 가 서면서 플레이도 되는 셀이 없다 — 가족 단위 배제.');
if (process.env.AA_JSON) writeFileSync(process.env.AA_JSON, JSON.stringify({ from: FROM, to: TO, cap: CAP, rows }, null, 1));
