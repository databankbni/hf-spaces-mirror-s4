#!/usr/bin/env node
/* tools/order-closure-probe.mjs — 채점기를 고치기 전에 **얼마나 벌고 얼마나 틀리는지** 잰다.

   물음. `parkRecoverOrder` 는 세 쌍이 **모두** 강한 다수를 가질 때만 순서를 낸다. 그런데
   순서는 전순서이므로, 두 쌍이 **이어지면**(가운데 원소를 공유하면) 세 번째는 추이율로
   결정된다 — 예컨대 C>G 와 G>N 이 서 있으면 C>N 은 증거가 없어도 참일 수밖에 없다.
   지금은 그런 판이 화면에 "읽을 수 없음"으로 나간다.

   그러나 더 자주 읽는 채점기는 **더 자주 틀릴 수도** 있다. 그래서 고치기 전에 잰다:

     구판(strict)  세 쌍 전부 강한 다수 -> 순서, 아니면 null
     신판(closure) 결정된 쌍들과 **모순 없는 순열이 정확히 하나**면 그것, 아니면 null

   신판은 구판의 진짜 확장이다 — 구판이 답을 내는 자리에서는 순열이 정확히 하나 남으므로
   둘의 답이 항상 같다. 그러니 물음은 하나뿐이다: **새로 읽어 낸 판에서 맞히는가.**

   표본은 "충실하려다 흔들린 걸음"이다. 오라클을 따라가되 확률 p 로 무작위 합법 수를 섞는다.
   사람이 인격을 흉내 내며 걷는 모습이 그것이고, 무엇보다 **정답(그 인격)이 있다** — 정책이
   제멋대로인 걸음에는 비교할 정답 자체가 없어서 정확도를 물을 수 없다.

     AA_SEED=11 AA_NOISE=0.1,0.25,0.4 AA_ROLL=8 node tools/order-closure-probe.mjs
     AA_SLOTS=y46,y22 ...

   배경 전용. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));

const SEED = Number(process.env.AA_SEED) || 11;
const NOISES = (process.env.AA_NOISE || '0.1,0.25,0.4').split(',').map(Number);
const ROLL = Number(process.env.AA_ROLL) || 8;
const ONLY = (process.env.AA_SLOTS || '').split(',').filter(Boolean);
const CAL = C.PARK_CAL_TURNS;
const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];

const ORDERS = [];
(function perm(a, rest) {
  if (!rest.length) return ORDERS.push(a);
  for (let i = 0; i < rest.length; i++) perm(a.concat(rest[i]), rest.filter((_, j) => j !== i));
})([], ['G', 'C', 'N']);

// 결정된 쌍들과 모순 없는 순열이 정확히 하나면 그것. 구판이 답을 내는 자리에서는 같은 답이다.
function recoverClosed(board, moves, skip) {
  const P = E.parkStart(board);
  for (const mv of moves) { if (P.over) break; E.parkStep(P, mv); }
  const tally = {};
  for (const [a, b] of PAIRS) tally[a + b] = { [a]: 0, [b]: 0 };
  for (const w of P.awards) if (!(skip > 0 && w.turn <= skip)) tally[w.pair][w.winner]++;
  const decided = [];
  for (const [a, b] of PAIRS) {
    const ta = tally[a + b][a], tb = tally[a + b][b];
    if (ta !== tb) decided.push(ta > tb ? [a, b] : [b, a]);      // [승자, 패자]
  }
  const ok = ORDERS.filter(o => decided.every(([hi, lo]) => o.indexOf(hi) < o.indexOf(lo)));
  return ok.length === 1 ? ok[0].map(k => E.PARK_ATT_AXIS[k]) : null;
}

function lcg(s) { let x = (s >>> 0) || 1; return () => (x = (x * 1664525 + 1013904223) >>> 0) / 4294967296; }

const list = C.parkCrossings(SEED);
const rows = [];
for (const cx of C.PARK_CROSSINGS) {
  if (!cx.ship) continue;                                   // 라이브만 — 제품이 읽겠다고 말하는 자리
  if (ONLY.length && !ONLY.includes(cx.id)) continue;
  const slot = list.find(s => s.slot === cx.id);
  if (!slot || !slot.playCell) continue;
  const boardOf = () => C._parkCrossBoard(cx.kind, slot.playCell);
  const acc = { done: 0, oldDet: 0, oldOk: 0, newDet: 0, newOk: 0, gain: 0, gainOk: 0, mapSame: 0, mapTied: 0 };
  for (let pi = 0; pi < E.PARK_PERSONAS.length; pi++) {
    const persona = E.PARK_PERSONAS[pi];
    for (const p of NOISES) for (let r = 0; r < ROLL; r++) {
      const rnd = lcg(cx.si * 7919 + pi * 131 + r * 17 + Math.round(p * 100) * 7);
      const P = E.parkStart(boardOf());
      P._lean = true;
      const moves = [];
      for (let t = 0; t < 400 && !P.over; t++) {
        const legal = E._parkReads(P).legal.map(c => c.k);
        const mv = rnd() < p ? legal[(rnd() * legal.length) | 0] : E.parkOracleMove(P, persona);
        if (mv == null) break;
        moves.push(mv);
        E.parkStep(P, mv);
      }
      if (P.reason !== 'complete') continue;
      acc.done++;
      const oldR = E.parkRecoverOrder(boardOf(), moves, CAL);
      const newR = recoverClosed(boardOf(), moves, CAL);
      const truth = persona.join('>');
      if (oldR) { acc.oldDet++; if (oldR.join('>') === truth) acc.oldOk++; }
      if (newR) { acc.newDet++; if (newR.join('>') === truth) acc.newOk++; }
      if (!oldR && newR) { acc.gain++; if (newR.join('>') === truth) acc.gainOk++;
        const post = E.parkPosterior(boardOf(), moves, null, CAL);
        const mk = post.map.join('>');
        const tied = Object.keys(post.probs).filter(k => k !== mk && Math.abs(post.probs[k]-post.probs[mk]) <= 1e-9);
        acc.mapSame = (acc.mapSame||0) + (mk === newR.join('>') ? 1 : 0);
        acc.mapTied = (acc.mapTied||0) + (tied.length ? 1 : 0); }
      if (oldR && newR && oldR.join('>') !== newR.join('>'))
        console.log(`  ⚠ ${cx.id}: 구판과 신판의 답이 다르다 — ${oldR.join('>')} vs ${newR.join('>')}`);
    }
  }
  rows.push({ id: cx.id, ...acc });
}

console.log(`순서 복원 — 구판(세 쌍 전부) vs 신판(추이 닫힘) · 시드 ${SEED} · 잡음 ${NOISES.join('/')} × ${ROLL}회 × 6인격\n`);
console.log('슬롯   완주    구판읽음 정확     신판읽음 정확     새로읽은판  그중정답');
const T = { done: 0, oldDet: 0, oldOk: 0, newDet: 0, newOk: 0, gain: 0, gainOk: 0, mapSame: 0, mapTied: 0 };
for (const r of rows) {
  for (const k of Object.keys(T)) T[k] += r[k];
  const pc = (a, b) => b ? (100 * a / b).toFixed(0) + '%' : '—';
  console.log(`${r.id.padEnd(6)} ${String(r.done).padStart(5)}   ${String(r.oldDet).padStart(6)} ${pc(r.oldOk, r.oldDet).padStart(5)}` +
    `      ${String(r.newDet).padStart(6)} ${pc(r.newOk, r.newDet).padStart(5)}` +
    `      ${String(r.gain).padStart(6)}   ${String(r.gainOk).padStart(5)} ${pc(r.gainOk, r.gain).padStart(5)}`);
}
const pc = (a, b) => b ? (100 * a / b).toFixed(1) + '%' : '—';
console.log(`\n합계 완주 ${T.done} — 구판이 읽은 판 ${T.oldDet}(${pc(T.oldDet, T.done)}), 그중 정답 ${pc(T.oldOk, T.oldDet)}`);
console.log(`          신판이 읽은 판 ${T.newDet}(${pc(T.newDet, T.done)}), 그중 정답 ${pc(T.newOk, T.newDet)}`);
console.log(`          새로 읽어 낸 판 ${T.gain}, 그중 정답 ${T.gainOk} (${pc(T.gainOk, T.gain)})`);
console.log(`          그 판들에서 사후 MAP == 추이 순서 ${T.mapSame}/${T.gain} · MAP 이 동점인 판 ${T.mapTied}/${T.gain}`);
console.log(`\n판정: 새로 읽어 낸 판의 정답률이 구판의 정답률보다 낮지 않으면 그 확장은 공짜다.`);
