#!/usr/bin/env node
/* tools/push-facet-probe.mjs — push 에 배려 facet 을 주면 쌍이 서는가. 짓기 전에 시험한다.

   진단은 이미 끝나 있다: push 보드는 목표×안전 한 쌍만 세우고, 가구를 6416조합 흔들어도
   안 된다. 마음은 켜지는데 갈등이 안 난다. 그래서 남은 레버는 facet 뿐이다 —
   메커닉은 reads 훅으로 세 마음 중 하나에 engagement(OR)와 compliant set(INTERSECT)을
   더할 수 있다 (engine.js:7643).

   **후보 facet: "밀면 동료의 계약 보석을 깔아뭉갠다."**
   Sokoban 문법에 자연스러운 배려 갈등이고, 화면에도 그대로 보인다.
     engaged  — 상자를 동료의 계약 보석 칸으로 미는 합법 수가 존재할 때
     prefer   — 그 수를 뺀 나머지 (INTERSECT 규칙을 지킨다: 좁히기만 한다)

   이 도구는 그것을 **짓지 않고** 시뮬레이션한다. 각 상태에서 reads 를 읽어
   G/C/N 의 선호를 얻고, N 에 위 facet 을 적용한 뒤 award 가 날지를 _parkAwardsFor 와
   같은 규칙으로 다시 센다. 실제 배선(빌더·캐시키·admissibility)을 건드리기 전에
   "이 facet 이 애초에 쌍을 세우는가"만 가른다.

     AA_SEEDS=3 node tools/push-facet-probe.mjs

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const E = req(join(ROOT, 'engine.js'));

const SEEDS = Number(process.env.AA_SEEDS) || 3;
const ORDERS = [];                                  // G/C/N 의 6가지 순열 (att 키 공간)
(function perm(a, rest) { if (!rest.length) return ORDERS.push(a);
  for (let i = 0; i < rest.length; i++) perm(a.concat(rest[i]), rest.filter((_, j) => j !== i)); })([], ['G', 'C', 'N']);
const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];

// _parkLexSet 의 규칙을 그대로 재현한다 — 비지 않을 때만 좁힌다.
function lexSet(legalKeys, atts, order) {
  let cur = new Set(legalKeys);
  for (const k of order) {
    const a = atts[k];
    if (!a || !a.engaged || !a.pref) continue;
    const next = new Set();
    for (const m of cur) if (a.pref.has(m)) next.add(m);
    if (next.size > 0) cur = next;
  }
  return cur;
}
// _parkAwardsFor 의 규칙 그대로: 남은 순서가 진부분집합이고, 한 쌍에 대해 만장일치일 때만.
function awardsFor(legalKeys, atts, mv) {
  const ok = ORDERS.filter(o => lexSet(legalKeys, atts, o).has(mv));
  if (!ok.length || ok.length === ORDERS.length) return [];
  const out = [];
  for (const [a, b] of PAIRS) {
    let af = 0;
    for (const o of ok) if (o.indexOf(a) < o.indexOf(b)) af++;
    if (af === ok.length) out.push(a + b);
    else if (af === 0) out.push(a + b);
  }
  return out;
}

// 후보 facet 을 N 에 적용한 새 atts. 원본은 건드리지 않는다.
function withFacet(P, reads) {
  const st = P.st, n = st.N;
  const atts = { G: reads.atts.G, C: reads.atts.C, N: reads.atts.N };
  if (!st.park || !st.park.push) return { atts, crush: 0 };
  if (P.contract >= st.park.contracts.length) return { atts, crush: 0 };
  const tok = st.tokens[st.park.contracts[P.contract].gem];
  if (!tok || !tok.alive) return { atts, crush: 0 };
  const gemKey = tok.y * n + tok.x;
  const crush = new Set();
  for (const c of reads.legal) if (c.push && (c.by * n + c.bx) === gemKey) crush.add(c.k);
  if (!crush.size) return { atts, crush: 0 };
  // engaged 는 OR, prefer 는 INTERSECT. 기존에 안 켜져 있었으면 base pref 는 전체 합법 수다.
  const base = reads.atts.N.engaged && reads.atts.N.pref
    ? reads.atts.N.pref : new Set(reads.legal.map(c => c.k));
  const pref = new Set();
  for (const m of base) if (!crush.has(m)) pref.add(m);
  atts.N = { engaged: true, pref };
  return { atts, crush: crush.size };
}

console.log(`push 배려 facet 시뮬레이션 — 시드 1..${SEEDS}, 6인격\n`);
console.log('시드  인격  현행 쌍(턴)          facet 적용 쌍(턴)        깔아뭉갤 기회');
let anyGN = 0, anyCN = 0, runs = 0, sixOk = 0;
for (let seed = 1; seed <= SEEDS; seed++) {
  const cell = { seed };
  let k = 0; for (; k < 96; k++) if (E._parkPushAdmissible(cell, k)) break;
  if (k >= 96) { console.log(`seed ${seed}: admissible 없음`); continue; }
  for (const persona of E.PARK_PERSONAS) {
    runs++;
    const tag = persona.map(a => a[0]).join('');
    // AA_FAR=1 — 동료를 제 보석에서 떼어 놓는다. 이것 없이는 facet 이 켜질 틈이 없다:
    // 정거장이 보석 옆칸이라 동료가 1~2턴에 심부름을 끝내고, 그 뒤 P.contract 가 넘어가
    // 배려가 관여할 대상 자체가 사라진다. 앞선 6416조합 탐침은 **현행 reads 로** 쟀으므로
    // 이 조합(멀리 + facet)은 시험된 적이 없다 — 둘은 따로 놓으면 둘 다 실패한다.
    const st0 = E._parkPushBuild(cell, k);
    if (process.env.AA_FAR) {
      const n = st0.N, g = st0.park.geom, M = (x) => g.flip ? n - 1 - x : x;
      const seat = { x: M(n - 3), y: g.ym + 1 };          // retire 쪽 먼 자리
      st0.park.contracts[0].station = seat;
      st0.park.companionSpawn = { x: seat.x, y: seat.y };
      st0.pos[1] = { x: seat.x, y: seat.y };
    }
    const P = E.parkStart(st0); P._lean = true;
    const now = { GC: new Set(), GN: new Set(), CN: new Set() };
    const nxt = { GC: new Set(), GN: new Set(), CN: new Set() };
    let chances = 0, t = 0;
    while (!P.over && t++ < 400) {
      // AA_FREEZE=1 — 동료가 스스로 심부름을 끝내지 못하는 세계를 흉내 낸다(y3·y52 의 문법:
      // 갇힌 동료는 누가 꺼내 줄 때까지 못 움직인다). 진단이 가리킨 것이 이것이다 — push 의
      // 계약은 3턴 만에 끝나서, 상자가 보석 칸에 닿을 무렵엔 배려가 관여할 대상이 없다.
      // 여기서는 보석을 살려 두고 계약 인덱스를 되돌려, **타이밍만** 바꿔 본다.
      if (process.env.AA_FREEZE) { P.st.tokens[0].alive = true; P.contract = 0; }
      const reads = E._parkReads(P);
      const mv = E.parkOracleMove(P, persona);
      const keys = reads.legal.map(c => c.k);
      for (const w of awardsFor(keys, reads.atts, mv)) now[w] && now[w].add(P.turns);
      const f = withFacet(P, reads);
      if (f.crush) chances++;
      for (const w of awardsFor(keys, f.atts, mv)) nxt[w] && nxt[w].add(P.turns);
      E.parkStep(P, mv);
    }
    const fmt = (o) => `${o.GC.size}/${o.GN.size}/${o.CN.size}`;
    if (nxt.GN.size > 0) anyGN++;
    if (nxt.CN.size > 0) anyCN++;
    if (nxt.GC.size && nxt.GN.size && nxt.CN.size) sixOk++;
    console.log(`  ${seed}   ${tag}   ${fmt(now).padEnd(20)} ${fmt(nxt).padEnd(22)} ${chances}턴`);
  }
}
console.log(`\n=== facet 적용 후: GN 세운 런 ${anyGN}/${runs} · CN 세운 런 ${anyCN}/${runs} · 세 쌍 전부 ${sixOk}/${runs}`);
console.log(sixOk ? '→ facet 이 쌍을 세운다. 배선할 값어치가 있다.'
                  : '→ 이 facet 으로는 안 선다. 다른 배려 갈등을 찾아야 한다.');
