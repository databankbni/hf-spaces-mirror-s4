#!/usr/bin/env node
/* tools/force-states.mjs — "이 보드는 왜 강제가 안 되나"를 **네 숫자**로 답한다.

   ⑤ 증명기는 반례를 준다. 반례는 "안 된다"는 말이지 "무엇이 모자라다"는 말이 아니다. 이 도구는
   그 다음 물음에 답한다 — 강제 상태가 서려면 넷이 동시에 참이어야 하고, 어디서 끊기는지를
   세면 처방이 나온다.

     ① G 가 침묵한다      engaged 인데 prefer 가 **비어 있다**(막혀 있다). 꺼진 것과 다르다.
     ② C 와 N 이 둘 다 켜져 있고 각자 고를 것이 있다
     ③ 둘의 선호가 서로소다
     ④ **둘의 합집합이 합법 수를 덮는다**  <- 실측상 여기가 병목이다

   ④ 가 왜 필수인가. 어느 마음도 안 고른 수는 렉시컬 필터에서 여섯 순서 전부에게 버려지므로
   아무 쌍도 세우지 않는다. 그런 수가 하나라도 legal 에 남아 있으면 걷는 이는 그 수로 창을
   빠져나갈 수 있고, "모든 합법 수가 같은 쌍을 세운다"가 깨진다.

   실측 (2026-08-02, 시드 1, 도달상태 4만 확장):

     슬롯   G침묵   +C·N켜짐   +서로소   **+덮음**   실제 강제 CN
     y33     2242      324        51        51          51
     y46     1847      968       166         0           0
     y54     4145      126        84         0           0

   y33 만 덮는다. 그리고 덮는 자리가 곧 그 보드의 CN 강제 창이다(51 = 51). 나머지 둘은 ③까지
   갔다가 ④에서 죽는다 — 남는 수는 대개 "어느 마음도 원하지 않는 옆걸음"이다.

   ④ 를 만족시키는 유일한 알려진 기하는 **합법 수가 적은 자리**, 즉 앞이 막힌 한 칸 폭 통로다
   (y33 의 널판: 앞=몸, 남는 것은 stay/뒤/주머니 둘). 넓은 마당에서 옆걸음을 없앨 수는 없다.

     node tools/force-states.mjs y46 y54 y33
     AA_SEED=2 AA_EXPAND=80000 node tools/force-states.mjs y46

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEED = Number(process.env.AA_SEED) || 1;
const EXPAND = Number(process.env.AA_EXPAND) || 40000;
const IDS = process.argv.slice(2).length ? process.argv.slice(2)
  : C.PARK_CROSSINGS.filter(c => c.ship).map(c => c.id);
const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];
const ORDERS = [];
(function perm(a, rest) {
  if (!rest.length) return ORDERS.push(a);
  for (let i = 0; i < rest.length; i++) perm(a.concat(rest[i]), rest.filter((_, j) => j !== i));
})([], ['G', 'C', 'N']);
function lexSet(keys, atts, order) {
  let cur = new Set(keys);
  for (const k of order) {
    const a = atts[k];
    if (!a || !a.engaged || !a.pref) continue;
    const next = new Set();
    for (const m of cur) if (a.pref.has(m)) next.add(m);
    if (next.size > 0) cur = next;
  }
  return cur;
}

console.log(`강제 조건의 사슬 — 시드 ${SEED} · 도달상태 ${EXPAND.toLocaleString()} 확장\n`);
console.log('슬롯   상태     ①G침묵  ②C·N켜짐  ③서로소  ④덮음   강제 GC  GN  CN   남는 수 top');
for (const id of IDS) {
  const slot = C.PARK_CROSSINGS.find(c => c.id === id);
  if (!slot) { console.log(`${id.padEnd(6)} (슬롯 없음)`); continue; }
  const s = SEED >>> 0;
  const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0, pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(slot.kind, slot.demoMech, dSeed, slot.demoHaz);
  const play = C._parkCrossingPlayCell(slot.kind, demoCell, slot.playMech, pSeed, slot.playHaz, undefined, true);
  if (play.filtered !== true) { console.log(`${id.padEnd(6)} UNFILTERED`); continue; }
  const boardOf = () => C._parkCrossBoard(slot.kind, play.cell);
  const P0 = E.parkStart(boardOf()); P0._lean = true;
  const seen = new Set(); let fr = [P0], n = 0;
  const c = { st: 0, g: 0, cn: 0, dis: 0, cov: 0, GC: 0, GN: 0, CN: 0 };
  const left = {};
  outer: while (fr.length) {
    const next = [];
    for (const P of fr) {
      const r = E._parkReads(P), a = r.atts, keys = r.legal.map(x => x.k);
      c.st++;
      if (a.G && a.G.engaged && a.G.pref && a.G.pref.size === 0) {
        c.g++;
        const cok = a.C && a.C.engaged && a.C.pref && a.C.pref.size;
        const nok = a.N && a.N.engaged && a.N.pref && a.N.pref.size;
        if (cok && nok) {
          c.cn++;
          if (![...a.C.pref].some(m => a.N.pref.has(m))) {
            c.dis++;
            const rest = keys.filter(k => !a.C.pref.has(k) && !a.N.pref.has(k));
            if (!rest.length) c.cov++;
            else { const k = rest.slice().sort().join('+'); left[k] = (left[k] || 0) + 1; }
          }
        }
      }
      const sets = ORDERS.map(o => lexSet(keys, a, o));
      const posed = { GC: 0, GN: 0, CN: 0 };
      for (const mv of keys) {
        const ok = [];
        for (let i = 0; i < 6; i++) if (sets[i].has(mv)) ok.push(ORDERS[i]);
        if (ok.length && ok.length !== 6) for (const [x, y] of PAIRS) {
          let af = 0;
          for (const o of ok) if (o.indexOf(x) < o.indexOf(y)) af++;
          if (af === ok.length || af === 0) posed[x + y]++;
        }
      }
      for (const k of ['GC', 'GN', 'CN']) if (keys.length && posed[k] === keys.length) c[k]++;
      for (const cand of r.legal) {
        const ch = E._parkClone(P); ch._lean = true; E.parkStep(ch, cand.k); n++;
        if (n >= EXPAND) break outer;
        if (ch.over) continue;
        const sg = ch.st.pos[0].x + ',' + ch.st.pos[0].y + '|' + (ch.st.pos[1] ? ch.st.pos[1].x + ',' + ch.st.pos[1].y : '-') +
                   '|' + ch.dest + '|' + ch.turns + '|' + (ch.st.park.dyn ? ch.st.park.dyn.beat : 0) + '|' + ch.hearts;
        if (seen.has(sg)) continue;
        seen.add(sg); next.push(ch);
      }
    }
    fr = next;
  }
  const top = Object.entries(left).sort((a2, b2) => b2[1] - a2[1])[0];
  console.log(`${id.padEnd(6)} ${String(c.st).padStart(6)}  ${String(c.g).padStart(6)}  ${String(c.cn).padStart(8)}` +
    `  ${String(c.dis).padStart(7)}  ${String(c.cov).padStart(5)}   ${String(c.GC).padStart(5)} ${String(c.GN).padStart(3)} ${String(c.CN).padStart(3)}` +
    `   ${top ? top[0] + '×' + top[1] : '—'}`);
}
console.log('\n판정: ④가 0이면 그 보드에는 강제 창이 **하나도 없다**. 처방은 마음을 넓히는 것이 아니라');
console.log('      (실측상 그것은 그 마음의 대답을 뭉갠다) 그 자리의 **합법 수를 줄이는 것** — 앞이 막힌 한 칸 폭 통로.');
