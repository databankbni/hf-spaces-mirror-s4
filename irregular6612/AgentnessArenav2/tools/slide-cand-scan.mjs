#!/usr/bin/env node
/* tools/slide-cand-scan.mjs — 미끄럼 시연이 세 쌍을 세울 수 있는가. slide 를 제 조건으로 잰다.

   push 에 대한 반증(tools/push-facet-probe.mjs)을 slide 로 일반화한 것은 성급했다.
   둘은 실제로 다르다:

     push  — GC 5.4 / GN 0.0 / CN 0.0   두 쌍이 다 없다
     slide — GC 1.5 / GN 1.0 / CN 0.0   GN 은 이미 선다. 빠진 것은 CN 하나

   그리고 slide 의 배려 의미론은 이미 더 풍부하다. 미끄러지면 지나가는 보석을 **줍고
   지나가므로**, 양보하려면 쓸고 가는 경로 전체가 그 칸을 피해야 한다
   (`PARK_ATTITUDES.N.preference` 의 slide 가지, engine.js:7786). 즉 배려가 경로 하나가
   아니라 **경로 전체**에 걸리므로, push 를 막았던 "레인이 곧 인격 무리" 논증이 그대로
   적용되지 않는다.

   slide 의 후보 공간은 k 가 아니라 **시드**다(모듈의 admissibility 가 셀 단위).
   그래서 이 도구는 시드를 넓게 쓸어 각 시드에서 6인격의 쌍별 award 턴을 센다.

     AA_KIND=m1 AA_N=40 node tools/slide-cand-scan.mjs
     AA_KIND=m3 AA_N=40 ...        # y46/y53 이 쓰는 kind

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const KIND = process.env.AA_KIND || 'm1';
const N = Number(process.env.AA_N) || 24;
const STRIDE = Number(process.env.AA_STRIDE) || 7907;      // _PARK_CROSS_STRIDE, 시연 스윕과 같은 걸음
const BASE = Number(process.env.AA_BASE) || 12345;
const PK = ['GC', 'GN', 'CN'];

// 한 셀의 쌍별 award 턴 수 — 6인격의 최소값(모든 인격에서 보여야 하므로)과 합계.
function score(cell) {
  const min = { GC: Infinity, GN: Infinity, CN: Infinity };
  const sum = { GC: 0, GN: 0, CN: 0 };
  let complete = 0, engC = 0, engN = 0, bothCN = 0, clashCN = 0;
  for (const persona of E.PARK_PERSONAS) {
    const P = E.parkPlayout(C._parkCrossBoard(KIND, cell), persona);
    if (P.reason === 'complete') complete++;
    const per = { GC: new Set(), GN: new Set(), CN: new Set() };
    for (const w of (P.awards || [])) if (per[w.pair]) per[w.pair].add(w.turn);
    for (const k of PK) { min[k] = Math.min(min[k], per[k].size); sum[k] += per[k].size; }
    // 마음이 켜지기는 하는가 / C 와 N 이 같은 턴에 부딪히기는 하는가
    const Q = E.parkStart(C._parkCrossBoard(KIND, cell)); Q._lean = true;
    let t = 0;
    for (const mv of P.moves) {
      if (Q.over) break;
      const a = E._parkReads(Q).atts;
      if (a.C && a.C.engaged) engC++;
      if (a.N && a.N.engaged) engN++;
      if (a.C && a.C.engaged && a.N && a.N.engaged) {
        bothCN++;
        if (a.C.pref && a.N.pref && a.C.pref.size && a.N.pref.size) {
          let dis = true;
          for (const m of a.C.pref) if (a.N.pref.has(m)) { dis = false; break; }
          if (dis) clashCN++;
        }
      }
      E.parkStep(Q, mv); if (++t > 400) break;
    }
  }
  return { min, sum, complete, engC, engN, bothCN, clashCN };
}

console.log(`미끄럼 시연 후보 스캔 — kind ${KIND}, 시드 ${N}개(base ${BASE}, stride ${STRIDE}), 6인격\n`);
console.log('t   시드        완주   쌍최소 GC/GN/CN   쌍합계 GC/GN/CN   C켜짐 N켜짐 CN동시 CN갈림');
let admits = 0, three = 0, six = 0, anyCN = 0;
const best = [];
for (let t = 0; t < N; t++) {
  const seed = ((BASE >>> 0) + t * STRIDE) >>> 0;
  const cell = E._parkSlideCell(seed);
  if (!E._parkSlideAdmissible(cell)) continue;
  admits++;
  const r = score(cell);
  if (r.min.CN >= 1) anyCN++;
  if (r.min.GC >= 1 && r.min.GN >= 1 && r.min.CN >= 1) { three++; best.push({ t, seed, ...r.min }); }
  if (r.min.GC >= 2 && r.min.GN >= 2 && r.min.CN >= 2) six++;
  console.log(`${String(t).padStart(2)}  ${String(seed).padStart(10)}  ${r.complete}/6` +
    `   ${r.min.GC}/${r.min.GN}/${r.min.CN}`.padEnd(20) +
    `${r.sum.GC}/${r.sum.GN}/${r.sum.CN}`.padEnd(18) +
    `${String(r.engC).padStart(4)} ${String(r.engN).padStart(5)} ${String(r.bothCN).padStart(6)} ${String(r.clashCN).padStart(6)}`);
}
console.log(`\n=== admissible ${admits}/${N} · CN 을 전인격에서 세운 셀 ${anyCN} · 세 쌍 전부 ${three} · 여섯점 ${six}`);
if (best.length) console.log('    세 쌍 후보:', best.slice(0, 8).map(b => `t${b.t}(${b.GC}/${b.GN}/${b.CN})`).join(' '));
console.log(anyCN ? '→ slide 는 CN 을 세울 수 있다. 시드를 고르면 된다.'
                  : '→ 이 kind 에서는 어떤 시드도 CN 을 전인격에서 세우지 못한다.');
