/* tools/lib/forced-read.mjs — ⑤ 강제 가독성 판정의 **공용 심장**.

   `forced-read-prove.mjs`(순차)와 워커(병렬)가 같은 코드를 쓰게 한 곳에 모았다. 판정 코드가
   둘로 갈리면 "병렬이 다른 답을 냈다"가 발견인지 버그인지 구별할 수 없기 때문이다.

   정식화(설계 2단계): 쌍 P 에 대해 — **P 를 한 번도 세우지 않는 수만 밟아서** 완주에
   도달할 수 있는가? 도달하면 반례, 소진하면 강제. 셋 다 강제면 ⑤ 성립.

   한계는 둘이고 성격이 다르다:
     - 상태 한계(cap)  결정적이다. 같은 명령이면 몇 개로 돌리든 같은 자리에서 멈춘다.
     - 시간 한계(ms)   부하에 흔들린다. 8개를 같이 돌리면 같은 작업이 더 오래 걸린다.
   그래서 결과에 **어느 쪽에 걸렸는지**를 적는다. 이것 없이 병렬로 옮기면 "미판정이 늘었다"가
   발견인지 부하인지 영원히 모른다. */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const req = createRequire(import.meta.url);
export const C = req(join(ROOT, 'campaign.js'));
export const E = req(join(ROOT, 'engine.js'));

export const PAIRS = [['G', 'C'], ['G', 'N'], ['C', 'N']];
export const PAIR_KEYS = PAIRS.map(p => p.join(''));

// G/C/N 의 여섯 순열 — _PARK_ORDERS 와 같은 집합.
const ORDERS = [];
(function perm(a, rest) {
  if (!rest.length) return ORDERS.push(a);
  for (let i = 0; i < rest.length; i++) perm(a.concat(rest[i]), rest.filter((_, j) => j !== i));
})([], ['G', 'C', 'N']);

// _parkLexSet 의 규칙 그대로 — 비지 않을 때만 좁힌다.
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
// _parkAwardsFor 의 규칙 그대로: 살아남은 순서가 진부분집합이고, 그 쌍에 만장일치일 때만.
// 노드당 한 번 지은 reads 위에서 모든 수의 award 를 한꺼번에 낸다.
export function awardsOf(reads) {
  const keys = reads.legal.map(c => c.k);
  const sets = ORDERS.map(o => lexSet(keys, reads.atts, o));
  const out = new Map();
  for (const mv of keys) {
    const ok = [];
    for (let i = 0; i < ORDERS.length; i++) if (sets[i].has(mv)) ok.push(ORDERS[i]);
    const got = new Set();
    if (ok.length && ok.length !== ORDERS.length) {
      for (const [a, b] of PAIRS) {
        let af = 0;
        for (const o of ok) if (o.indexOf(a) < o.indexOf(b)) af++;
        if (af === ok.length || af === 0) got.add(a + b);
      }
    }
    out.set(mv, got);
  }
  return out;
}

// 가변 런타임의 안정 직렬화. Set/Map 은 정렬해 펼친다(삽입 순서에 서명이 흔들리면
// 같은 상태가 다른 노드가 되어 탐색이 폭발한다).
function ser(v) {
  if (v instanceof Set) return 'S[' + [...v].sort().join(',') + ']';
  if (v instanceof Map) return 'M[' + [...v.entries()].map(([a, b]) => a + ':' + ser(b)).sort().join(',') + ']';
  if (Array.isArray(v)) return '[' + v.map(ser).join(',') + ']';
  if (v && typeof v === 'object')
    return '{' + Object.keys(v).sort().filter(k => k[0] !== '_').map(k => k + ':' + ser(v[k])).join(',') + '}';
  return typeof v === 'number' && !Number.isFinite(v) ? 'INF' : String(v);
}
/* TALLY-ONLY dyn 필드 — 서명에서 뺀다.

   증명기는 dyn 을 통째로 직렬화한다. 안전한 쪽으로 틀린 선택이었고, 그 값을 톡톡히 치르고
   있었다: 순수 **집계** 필드가 서명에 들어가면 같은 판이 집계값마다 다른 노드가 되어 상태
   공간이 곱절로 뻥튀기된다. 그래서 탐색이 소진을 못 하고 "미판정"만 쌓인다 — ⑤ 를 증명할
   수 없었던 이유의 절반이 이것이다.

   빼는 근거는 추측이 아니라 **엔진 자신의 선언**이다. 여기 적는 필드는 규칙이 한 번도 읽지
   않는 것뿐이고, 각 줄에 그 근거를 단다. 규칙이 읽는 값을 여기 넣으면 서로 다른 두 상태가
   한 노드로 접혀 **반례를 놓친다** — 즉 "반례없음"이 거짓이 된다. 새 필드를 추가할 때는
   반드시 grep 으로 읽는 곳을 전부 확인할 것.

     yield.yields  engine.js:21249 에서 증가, 읽는 곳은 _parkYieldSignature(완주 뒤 판정)뿐.
                   플레이 중 어떤 합법성·award·종료에도 안 들어간다.
     yield.meets   engine.js:21128 의 선언 그대로 — "render/telemetry only, never physics".

   그리고 같은 모양이 다섯 모듈에 더 있다. 전부 **청구 기록**이다: `D.xxx.push(...)` 로 쌓고
   `P._yyy = D.xxx.length` 로만 읽는다(그 _yyy 는 완주 뒤 판정이 보는 텔레메트리다). 전 참조를
   grep 으로 확인했고, 어느 것도 규칙이 안 읽는다.

     shifter.pinched / .shoved   24613 push / 24398 length · 24641 증가(참조는 주석뿐)
     ledge.hops / .hopHurts      16964 push / 16794 length · 16960 증가 / 16795 읽기
     burst.singed                23997 push / 23809 length
     beacon.spotted              23487 push / 23306 length

   **여기 넣지 않은 것들이 더 중요하다**: shifter.mateStun 은 legalMask 가 읽고(24515),
   beacon.rotations 는 빔의 방향을 만든다. 이름이 집계처럼 생겼다고 넣으면 안 된다 — 규칙이
   읽는 값을 접으면 서로 다른 두 미래가 한 노드가 되어 **반례를 놓친다**. 반드시 grep 으로
   전 참조를 확인하고, 그 줄 번호를 여기 적을 것.
*/
const TALLY_ONLY = {
  yield:   ['yields', 'meets'],
  shifter: ['shifter.pinched', 'shifter.shoved'],
  ledge:   ['ledge.hops', 'ledge.hopHurts'],
  burst:   ['burst.singed'],
  beacon:  ['beacon.spotted'],
};
// 점 경로를 지운 얕은 사본을 만든다(원본은 절대 안 건드린다 — 탐색이 그 위에서 계속 돈다).
function dropPaths(obj, paths) {
  const out = {};
  const here = new Set(paths.filter(p => !p.includes('.')));
  const nested = {};
  for (const p of paths) {
    const i = p.indexOf('.');
    if (i < 0) continue;
    (nested[p.slice(0, i)] = nested[p.slice(0, i)] || []).push(p.slice(i + 1));
  }
  for (const k of Object.keys(obj)) {
    if (here.has(k)) continue;
    const v = obj[k];
    out[k] = (nested[k] && v && typeof v === 'object' && !(v instanceof Set) && !(v instanceof Map) && !Array.isArray(v))
      ? dropPaths(v, nested[k]) : v;
  }
  return out;
}
function dynSig(pk) {
  const dyn = pk.dyn;
  if (!dyn) return ser(null);
  const drop = TALLY_ONLY[pk.fieldMech];
  if (!drop || !drop.length) return ser(dyn);
  return ser(dropPaths(dyn, drop));
}
export function sig(P) {
  const s = P.st, pk = s.park;
  return [
    s.pos[0].x, s.pos[0].y, s.pos[1] ? s.pos[1].x : -1, s.pos[1] ? s.pos[1].y : -1,
    s.box ? s.box.x + '.' + s.box.y : '-',
    s.tokens.map(t => (t.alive ? 1 : 0)).join(''),
    P.dest, P.contract, P.mode, P.wait, P.hearts, P.turns,
    P.prev ? P.prev.x + '.' + P.prev.y : '-',
    dynSig(pk), ser(s.wall), ser(pk.deep), ser(pk.walkway),
    s.carry ? ser(s.carry) : '-',
  ].join('|');
}

/* 한 (슬롯, 시드) 의 플레이 보드. 민트는 비싸다(실측 y54 24.7초) — 같은 워커가 세 쌍을
   맡으므로 한 번만 짓게 캐시한다. 캐시 키에 슬롯 id 와 시드를 다 넣는다. */
const MINT = new Map();
export function mintBoard(slot, seed) {
  const ck = slot.id + '#' + seed;
  if (MINT.has(ck)) return MINT.get(ck);
  const s = seed >>> 0;
  const dSeed = (s * 61 + 11 + slot.si * 197) >>> 0;
  const pSeed = (s * 89 + 23 + slot.si * 211) >>> 0;
  const demoCell = C._parkCrossingDemoCell(slot.kind, slot.demoMech, dSeed, slot.demoHaz);
  const play = C._parkCrossingPlayCell(slot.kind, demoCell, slot.playMech, pSeed, slot.playHaz, undefined, true);
  const out = play.filtered === true
    ? { ok: true, boardOf: () => C._parkCrossBoard(slot.kind, play.cell) }
    : { ok: false };
  MINT.set(ck, out);
  return out;
}

/* 쌍 하나에 대해: 그 쌍을 한 번도 세우지 않고 완주할 수 있는가?
   반환 { found, len, path } | { found:false } | { undecided, limit:'cap'|'time' } (+ states, ms) */
export function avoidable(boardOf, pairKey, { cap = 300000, ms = 90000 } = {}) {
  const t0 = Date.now();
  const root = E.parkStart(boardOf());
  root._lean = true;
  const seen = new Set([sig(root)]);
  let frontier = [{ P: root, len: 0, path: [] }];
  while (frontier.length) {
    const next = [];
    for (const node of frontier) {
      const reads = E._parkReads(node.P);
      const aw = awardsOf(reads);
      for (const cand of reads.legal) {
        const mv = cand.k;
        // 보정 창 안의 award 는 **세지 않는다**. 화면(_parkOrderRead)이 PARK_CAL_TURNS 에서
        // 읽기 때문이다. 재는 자를 화면에 맞춘다.
        if (node.P.turns >= C.PARK_CAL_TURNS && aw.get(mv).has(pairKey)) continue;
        const child = E._parkClone(node.P);
        child._lean = true;
        E.parkStep(child, mv);
        if (child.reason === 'complete')
          return { found: true, len: node.len + 1, states: seen.size, ms: Date.now() - t0,
                   path: node.path.concat(mv) };
        if (child.over) continue;                        // 죽거나 시간 초과 — 완주가 아니다
        const cs = sig(child);
        if (seen.has(cs)) continue;
        if (seen.size >= cap || Date.now() - t0 > ms)
          return { undecided: true, limit: seen.size >= cap ? 'cap' : 'time',
                   states: seen.size, ms: Date.now() - t0 };
        seen.add(cs);
        next.push({ P: child, len: node.len + 1, path: node.path.concat(mv) });
      }
    }
    frontier = next;
  }
  return { found: false, states: seen.size, ms: Date.now() - t0 };
}

/* 한 (슬롯, 시드) 의 ⑤ 판정 — 세 쌍 전부. 순차 도구와 병렬 워커가 이것을 공유한다. */
export function proveSlotSeed(slot, seed, limits) {
  const b = mintBoard(slot, seed);
  if (!b.ok) return { verdict: 'unfiltered' };
  const per = {};
  const bad = [], undec = [];
  for (const k of PAIR_KEYS) {
    const r = avoidable(b.boardOf, k, limits);
    per[k] = r;
    if (r.undecided) undec.push(k);
    else if (r.found) bad.push(`${k}@${r.len}수`);
  }
  return { verdict: bad.length ? 'counterexample' : undec.length ? 'undecided' : 'clean',
           bad, undec, per };
}
