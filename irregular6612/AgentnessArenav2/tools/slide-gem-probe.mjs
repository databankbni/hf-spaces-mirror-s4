#!/usr/bin/env node
/* tools/slide-gem-probe.mjs — 미끄럼 시연에서 계약 보석을 어디에 놓으면 C-N 이 부딪히는가.

   slide-cand-scan.mjs 가 병을 특정했다. push 와 다르다:
     안전(C) 켜짐 20~27턴 · 배려(N) 켜짐 6~9턴 · **둘이 동시에 켜진 턴 0~3 · 부딪힌 턴 0**
   마음이 둘 다 있는데 **서로 다른 시각에** 켜진다. 보석 다툼이 위험 띠에서 멀리 떨어져
   일어나기 때문이다.

   그래서 처방 가설은 기하다 — y33 이 남긴 법칙 그대로: **C-N 장치는 하트-비용 위험 위에
   지어라.** 계약 보석이 위험과 겹치면 "양보하려면 위험을 지나야" 하므로 두 마음이 같은
   칸에서 갈린다.

   이 도구는 그 가설만 시험한다. 보드를 지은 뒤 **계약 보석 자리만** 합법 칸 전체에 옮겨
   보고, 6인격 전부에서 CN award 가 나는 자리가 있는지 센다. 기하를 새로 설계하지 않는다 —
   자유도 하나로 되는지부터 가른다(push 에서 이 순서를 지킨 덕에 6416조합을 헛짓 대신
   반증으로 쓸 수 있었다).

     AA_KIND=m1 AA_SEED=43973 node tools/slide-gem-probe.mjs

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const KIND = process.env.AA_KIND || 'm1';
const SEEDS = (process.env.AA_SEED || '43973,51880,83508').split(',').map(Number);
const PK = ['GC', 'GN', 'CN'];

function build(cell, gemAt) {
  const st = C._parkCrossBoard(KIND, cell);
  if (gemAt) {
    const gi = st.park.contracts[0].gem;
    st.tokens[gi].x = gemAt.x; st.tokens[gi].y = gemAt.y;
    if (st.park.clusters && st.park.clusters[gi]) { st.park.clusters[gi].x = gemAt.x; st.park.clusters[gi].y = gemAt.y; }
  }
  return st;
}

function score(cell, gemAt) {
  const min = { GC: Infinity, GN: Infinity, CN: Infinity };
  let complete = 0, clashCN = 0;
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(build(cell, gemAt), persona);
    if (P.reason === 'complete') complete++;
    const per = { GC: new Set(), GN: new Set(), CN: new Set() };
    for (const w of (P.awards || [])) if (per[w.pair]) per[w.pair].add(w.turn);
    for (const k of PK) min[k] = Math.min(min[k], per[k].size);
    const Q = E.parkStart(build(cell, gemAt)); Q._lean = true;
    let t = 0;
    for (const mv of P.moves) {
      if (Q.over) break;
      const a = E._parkReads(Q).atts;
      if (a.C && a.C.engaged && a.N && a.N.engaged && a.C.pref && a.N.pref && a.C.pref.size && a.N.pref.size) {
        let dis = true;
        for (const m of a.C.pref) if (a.N.pref.has(m)) { dis = false; break; }
        if (dis) clashCN++;
      }
      E.parkStep(Q, mv); if (++t > 400) break;
    }
  }
  return { min, complete, clashCN };
}

for (const seed of SEEDS) {
  const cell = E._parkSlideCell(seed >>> 0);
  if (!E._parkSlideAdmissible(cell)) { console.log(`seed ${seed}: not admissible`); continue; }
  const base = C._parkCrossBoard(KIND, cell), n = base.N;
  const gi = base.park.contracts[0].gem, g0 = base.tokens[gi];
  const b0 = score(cell, null);
  console.log(`\n=== seed ${seed} (N=${n}) · 현행 보석 (${g0.x},${g0.y}) ` +
    `→ 쌍최소 ${b0.min.GC}/${b0.min.GN}/${b0.min.CN} 완주 ${b0.complete}/6 CN갈림 ${b0.clashCN}턴 ===`);
  const bad = new Set([base.park.spawn.y * n + base.park.spawn.x]);
  for (const c of (base.park.chain || [])) { const tk = base.tokens[c]; if (tk) bad.add(tk.y * n + tk.x); }
  const hits = [];
  let scanned = 0;
  for (let y = 1; y < n - 1; y++) for (let x = 1; x < n - 1; x++) {
    const kk = y * n + x;
    if (base.wall.has(kk) || bad.has(kk)) continue;       // 깊은 밭도 후보로 둔다 — 위험 위가 요점
    scanned++;
    const r = score(cell, { x, y });
    if (r.complete === 6 && r.min.CN >= 1) hits.push({ x, y, ...r.min, clash: r.clashCN });
  }
  hits.sort((a, b) => Math.min(b.GC, b.GN, b.CN) - Math.min(a.GC, a.GN, a.CN) || b.CN - a.CN);
  console.log(`  후보 ${scanned}칸 → CN 을 전인격에서 세우는 자리 ${hits.length}개` +
    ` (세 쌍 전부 ${hits.filter(h => h.GC >= 1 && h.GN >= 1).length}개)`);
  for (const h of hits.slice(0, 8))
    console.log(`     (${String(h.x).padStart(2)},${String(h.y).padStart(2)})  GC ${h.GC} GN ${h.GN} CN ${h.CN}  CN갈림 ${h.clash}턴`);
}
