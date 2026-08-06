#!/usr/bin/env node
/* tools/push-seat-probe.mjs — push 시연 보드에서 동료의 자리를 옮기면 배려 쌍이 서는가.

   push-cand-scan.mjs 가 "96후보 전부 CN 0" 을 냈다. 진단은 _parkNCtx 의 창이다:

       const dp = manhattan(st.pos[0], g), dc = manhattan(st.pos[1], g);
       if (dp <= 3 && dp <= dc) gem = g;                    // engine.js:7655

   걷는 이가 동료보다 보석에 가까워야 배려가 켜지는데, _parkPushBuild 는 정거장을
   보석 옆칸(gx+1, ym+1)에 놓는다 — dc = 2 라 창이 사실상 닫혀 있다.

   이 도구는 처방을 짓기 전에 그 가설을 시험한다: 보드를 지은 뒤 **동료의 자리만**
   합법 셀 전체에 걸쳐 옮겨 보고, 6인격 전부에서 GC/GN/CN 이 각각 몇 개의 서로 다른
   턴에서 서는지 센다. 기하를 새로 설계하지 않고 자유도 하나만 흔들어 본다 —
   그것으로 충분하면 처방은 "정거장 자리를 스윕에 열어 준다" 한 줄이면 된다.

     AA_SEEDS=2 node tools/push-seat-probe.mjs

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 2;
const PK = ['GC', 'GN', 'CN'];

// 보드를 짓고 계약 보석과 동료 좌석을 옮긴다. 나머지 기하는 한 칸도 건드리지 않는다.
//
// 좌석만 흔든 1차 탐침은 176자리 전부 0개였다. 진단을 정정한다: N.preference 는
// "계약 보석 칸만 빼고 전부"이므로 G 와 갈라지려면 **보석이 걷는 이의 최적 경로 위**에
// 있어야 한다 (그 칸을 밟는 것이 목표상 최선인데 배려가 그것을 금할 때만 award 가 난다).
// 좌석은 dp <= dc 창을 여는 보조 자유도일 뿐이다. 그래서 이번엔 보석을 쓸어 본다.
function buildWithSeat(cell, k, seat, gemAt) {
  const st = E._parkPushBuild(cell, k);
  if (gemAt) {
    st.tokens[0].x = gemAt.x; st.tokens[0].y = gemAt.y;
    st.park.clusters[0].x = gemAt.x; st.park.clusters[0].y = gemAt.y;
  }
  if (seat) {
    st.park.contracts[0].station = { x: seat.x, y: seat.y };
    st.park.companionSpawn = { x: seat.x, y: seat.y };
    st.pos[1] = { x: seat.x, y: seat.y };
  }
  return st;
}

function score(cell, k, seat, gemAt) {
  const minPer = { GC: Infinity, GN: Infinity, CN: Infinity };
  let complete = 0;
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(buildWithSeat(cell, k, seat, gemAt), persona);
    if (P.reason === 'complete') complete++;
    const per = { GC: new Set(), GN: new Set(), CN: new Set() };
    for (const w of (P.awards || [])) if (per[w.pair]) per[w.pair].add(w.turn);
    for (const kk of PK) minPer[kk] = Math.min(minPer[kk], per[kk].size);
  }
  return { minPer, complete };
}

for (let seed = 1; seed <= SEEDS; seed++) {
  const cell = { seed };
  let k = 0;
  for (; k < 96; k++) if (E._parkPushAdmissible(cell, k)) break;
  if (k >= 96) { console.log(`seed ${seed}: admissible 없음`); continue; }
  const base = E._parkPushBuild(cell, k);
  const n = base.N, g = base.park.geom;
  const gem = base.tokens[0];
  const base0 = score(cell, k, null);
  console.log(`\n=== seed ${seed} (k=${k}, n=${n}) geom ${JSON.stringify(g)} ===`);
  console.log(`  보석 (${gem.x},${gem.y}) · 현행 정거장 (${base.park.contracts[0].station.x},${base.park.contracts[0].station.y})` +
    `  → 현행 쌍최소 ${JSON.stringify(base0.minPer)} 완주 ${base0.complete}/6`);

  // 합법 후보 칸: 벽이 아니고, 깊은 풀이 아니고, 상자/패드/스폰 칸이 아닌 곳
  const bad = new Set([base.box.y * n + base.box.x,
                       base.park.pad.y * n + base.park.pad.x,
                       base.park.spawn.y * n + base.park.spawn.x]);
  const free = [];
  for (let y = 1; y < n - 1; y++) for (let x = 1; x < n - 1; x++) {
    const kk = y * n + x;
    if (base.wall.has(kk) || base.park.deep.has(kk) || bad.has(kk)) continue;
    free.push({ x, y });
  }
  // 보석을 쓸고, 각 보석 자리마다 동료를 "충분히 먼" 자리 몇 곳에 앉혀 본다.
  // dp <= dc 창은 동료가 멀수록 열리므로, 보석에서 맨해튼 >= 4 인 자리만 후보로 쓴다.
  const hits = [];
  let scanned = 0;
  for (const g2 of free) {
    const seats = free.filter(s => Math.abs(s.x - g2.x) + Math.abs(s.y - g2.y) >= 4);
    let best = null;
    for (const s of seats) {
      scanned++;
      const r = score(cell, k, s, g2);
      if (r.complete !== 6) continue;
      const m = Math.min(r.minPer.GC, r.minPer.GN, r.minPer.CN);
      if (m >= 1 && (!best || m > best.m)) best = { m, seat: s, ...r.minPer };
      if (best && best.m >= 2) break;                        // 여섯점이면 더 볼 것 없다
    }
    if (best) hits.push({ gem: g2, ...best, six: best.m >= 2 });
  }
  hits.sort((a, b) => b.m - a.m);
  console.log(`  보석x좌석 조합 ${scanned}개 검사 → 세 쌍 모두 세우는 보석 자리 ${hits.length}개` +
    ` (그 중 여섯점 ${hits.filter(h => h.six).length}개)`);
  for (const h of hits.slice(0, 10))
    console.log(`     보석(${String(h.gem.x).padStart(2)},${String(h.gem.y).padStart(2)})` +
      ` 좌석(${String(h.seat.x).padStart(2)},${String(h.seat.y).padStart(2)})  ` +
      `GC ${h.GC} GN ${h.GN} CN ${h.CN} ${h.six ? '★여섯점' : ''}`);
}
