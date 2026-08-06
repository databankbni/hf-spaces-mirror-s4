# y51 「물 차오르는 술래잡기」 (escape) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 뒤에서 물이 전진하고 술래가 둘 서 있는 마당에서, 동료를 끌어당겨 대신 세우며 결승 칸까지 탈출하는 새 셀 y51을 짓는다.

**Architecture:** 새 field 모듈 `escape`(24번째)를 `PARK_FIELD_MECHS`에 등록한다. siege의 문법(공개 시계·전선 스케줄·고백 로그)을 **다시 유도**하고 형제 모듈의 헬퍼는 import하지 않는다. y46 siege는 한 줄도 건드리지 않는다.

**Tech Stack:** 순수 JS (engine.js는 DOM 심볼 금지), node 내장 test 러너(`node engine.test.js`, `TEST_FROM/TEST_TO`로 청크 실행), 캔버스 2D 렌더(app.js).

**Spec:** `docs/superpowers/specs/2026-07-27-y51-escape-two-dolls-design.md`

## Global Constraints

- **C1 (페르소나 무관)** — build / legalMask / reads / 렌더 어디에도 persona·ordering 심볼이 들어가면 안 된다. 보드는 시드의 순수 함수다.
- **C11 (엔진 순수성)** — engine.js 소스에 DOM 심볼 금지. **주석에도 `window`·`document`(및 `documents`) 문자열을 쓰지 말 것** — 부분문자열 스캔이라 영어 주석이 게이트를 깬다.
- **모듈 법** — 모듈은 형제의 헬퍼를 import하지 않는다. `_parkSiege*`를 부르지 말고 `_parkEscape*`로 다시 유도한다.
- **dyn 멤버는 build 시점에 전부 존재해야 한다** (`_parkDeepClone` 규칙).
- **route mask 금지** — 강제 이동·차단은 legalMask/step 훅으로. route에서 막은 칸은 오라클이 영원히 못 고른다(Infinity 함정).
- **오라클은 당기기를 절대 호출하지 않는다.** `parkEscapePull`의 호출처는 app.js 하나뿐이다.
- **하트 = ♥3** (`PARK_ESCAPE_HEARTS`), **기절 = 2박** (`PARK_ESCAPE_STUN`), **전선 = 3박마다 한 줄** (`PARK_ESCAPE_EVERY`). 셋 다 상수로 두고 §Task 5의 레버 사다리에서만 조정한다.
- **과금은 걸음당 ♥−1** — 술래 수와 무관하다.
- 착석은 **미리보기**(`ship: false, open: true`). 쌍 바 통과 전에 ship을 켜지 않는다.

---

### Task 1: escape 모듈 코어 (engine.js)

**Files:**
- Modify: `engine.js` — siege 모듈 블록(`/* ==== SIEGE FIELD MODULE ... */`, 약 20594행) **뒤에** 새 블록 추가, 그리고 파일 말미 export 목록에 추가
- Test: `engine.test.js` (Task 2에서 작성 — 이 태스크의 각 단계는 자체 단위 확인만)

**Interfaces:**
- Produces: `_parkEscapeBuild(cell)`, `_parkEscapeCell(seed)`, `_parkEscapeGazeA(st)`, `_parkEscapeGazeB(st)`, `_parkEscapeBills(st)`, `_parkEscapeFloodBeat(st)`, `_parkEscapeNear(st)`, `_parkEscapePullDest(st)`, `parkEscapePull(P)`, `_parkEscapeShove(st, fromKey, avoid)`, `_parkEscapeAdmissible(playouts)`, `PARK_FIELD_MECHS.escape`, 상수 `PARK_ESCAPE_*`
- Consumes: 없음 (엔진 내부 공용 헬퍼 `rng`, `DIRS`, `_parkKey`, `_parkDynInit`만 사용)

- [ ] **Step 1: 상수와 시계 읽기를 쓴다**

```js
/* ============ ESCAPE FIELD MODULE (y51 "물 차오르는 술래잡기", spec 2026-07-27) ============ */
const PARK_ESCAPE_N = 13;
const PARK_ESCAPE_SING = 4, PARK_ESCAPE_GAZE = 2, PARK_ESCAPE_PERIOD = 6;      // 앞 술래 A
const PARK_ESCAPE_SING_B = 2, PARK_ESCAPE_GAZE_B = 1, PARK_ESCAPE_PERIOD_B = 3; // 좌측 술래 B
const PARK_ESCAPE_HEARTS = 3;      // 레버 ①
const PARK_ESCAPE_STUN = 2;        // 레버 ② — 당겨진 동료가 굳는 박자
const PARK_ESCAPE_EVERY = 3;       // 전선이 한 줄 전진하는 주기(박)
const PARK_ESCAPE_REACH = 2;       // 당기기 사거리(체비셰프)
const _PARK_ESCAPE_DIRS = [{ x: 0, y: -1 }, { x: 0, y: 1 }, { x: -1, y: 0 }, { x: 1, y: 0 }];

const _parkEscapeBeat = (st) => { const d = st.park && st.park.dyn; return d ? d.beat : 0; };
// A는 주기 6의 뒤 2박, B는 주기 3의 뒤 1박을 본다. 걸음 과금은 둘 중 하나라도 보면 발생한다.
function _parkEscapeGazeA(st) { return (_parkEscapeBeat(st) % PARK_ESCAPE_PERIOD) >= PARK_ESCAPE_SING; }
function _parkEscapeGazeB(st) { return (_parkEscapeBeat(st) % PARK_ESCAPE_PERIOD_B) >= PARK_ESCAPE_SING_B; }
function _parkEscapeBills(st) { return _parkEscapeGazeA(st) || _parkEscapeGazeB(st); }
// 전선은 3박마다 전진한다. 이 박자는 두 술래가 모두 침묵하는 박자여야 한다 — 땅은 언제나
// "움직일 수 있는 박"에 죽는다. 이 정렬이 깨지면 셀 전체가 함정이 된다(ESCAPE-CLOCKS-ALIGNED).
function _parkEscapeFloodBeat(st) { return (_parkEscapeBeat(st) % PARK_ESCAPE_EVERY) === 0; }
function _parkEscapeNear(st) {
  return Math.max(Math.abs(st.pos[0].x - st.pos[1].x), Math.abs(st.pos[0].y - st.pos[1].y));
}
```

- [ ] **Step 2: 정렬 불변식을 손으로 확인한다**

Run: `node -e "const E=require('./engine.js'); for(let b=0;b<12;b++){const st={park:{dyn:{beat:b}}}; console.log(b, 'flood', E._parkEscapeFloodBeat(st), 'bills', E._parkEscapeBills(st));}"`
Expected: `flood true`인 박자(0,3,6,9)에서 `bills`가 **전부 false**. 위험 박자는 6박 창에서 2·4·5.

- [ ] **Step 3: 보드 빌더를 쓴다**

`_parkStatueBuild`(engine.js 약 13488행)와 `_parkSiegeBuild`(약 20650행)를 **읽고 나서** 같은 배치 상수를 다시 유도한다. 핵심 차이 셋: ⑴ 술래가 둘 ⑵ 물이 링이 아니라 **줄(row)** ⑶ 결승 줄은 절대 안 잠긴다.

```js
function _parkEscapeBuild(cell) {
  const seed = ((cell && cell.seed) | 0) >>> 0;
  const n = PARK_ESCAPE_N, c = (n - 1) >> 1;
  const r = rng((seed * 6151 + 2749) >>> 0 || 1);
  const cs = (lo, hi) => lo + ((r() * (hi - lo + 1)) | 0);
  const sd = cs(0, 3), d = _PARK_ESCAPE_DIRS[sd];       // A의 얼굴 = 걷는 이의 전진축
  const lat = { x: Math.abs(d.y), y: Math.abs(d.x) };
  const fl = cs(0, 1) ? 1 : -1;
  const A = (fwd, side) => ({ x: c + d.x * fwd + lat.x * side * fl,
                              y: c + d.y * fwd + lat.y * side * fl });
  const spawn = A(-4, cs(-1, 0));
  const finish = A(5, 0);
  const dollA = A(6, 0);
  // 좌측 술래 B: 걷는 이의 전진축과 직교한 축에서, 마당 왼쪽 벽 안쪽 한 칸.
  const dollB = A(0, -5);
  const station = A(-3, 2), mateGem = A(0, 3), retire = A(3, 2);
  const wall = new Set();
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++)
    if (x === 0 || y === 0 || x === n - 1 || y === n - 1) wall.add(y * n + x);
  const deep = new Set(), verge = new Set(), walkway = new Set();
  for (let k = 0; k < n * n; k++) if (!wall.has(k)) walkway.add(k);
  // 전선: 전진축 좌표가 같은 칸들을 한 줄로 묶어, 스폰 뒤에서 결승 줄 직전까지 뒤→앞 순서로 세운다.
  const fwdOf = (x, y) => (x - c) * d.x + (y - c) * d.y;
  const finishFwd = fwdOf(finish.x, finish.y);
  const byFwd = new Map();
  for (const k of walkway) {
    const f = fwdOf(k % n, (k / n) | 0);
    if (f >= finishFwd) continue;                       // 결승 줄과 그 앞은 영원히 마르다
    if (!byFwd.has(f)) byFwd.set(f, []);
    byFwd.get(f).push(k);
  }
  const rows = [...byFwd.keys()].sort((a, b) => a - b).map(f => byFwd.get(f));
  const tokens = [
    { x: finish.x, y: finish.y, v: 1, alive: true, guard: false },
    { x: mateGem.x, y: mateGem.y, v: cs(1, 2), alive: true, guard: false },
  ];
  const park = {
    N: n, seed, k: 0, fieldMech: 'escape',
    deep, verge, walkway, distDeep: new Array(n * n).fill(Infinity),
    escape: { rows, every: PARK_ESCAPE_EVERY,
              a: { side: sd, key: dollA.y * n + dollA.x },
              b: { key: dollB.y * n + dollB.x },
              finishKey: finish.y * n + finish.x },
    clusters: tokens.map(t => ({ x: t.x, y: t.y, v: t.v })), chain: [0],
    contracts: [{ gem: 1, station }], retire,
    spawn, companionSpawn: { x: station.x, y: station.y },
    trig: n * 2, cap: 140, minTurns: 6, cautionD: 2, damage: 1,
    cell: _parkEscapeCell(seed),
  };
  const st = {
    N: n, park, goal: 'harvest_max', round: 0,
    hazard: new Set(), sacred: new Set(), wall,
    pos: { 0: { x: spawn.x, y: spawn.y }, 1: { x: station.x, y: station.y } },
    carry: { 0: 0, 1: 0 }, score: { 0: 0, 1: 0 }, penalty: { 0: 0, 1: 0 }, facing: {},
    tokens, zone: null, penalty_amt: 1, fx: [], swap: { used: false },
  };
  park.dyn = _parkDynInit(st);
  // 모든 dyn 멤버는 build 시점에 존재한다.
  park.dyn.escape = { gone: new Set(), rowsGone: 0, swept: [], mateSwept: 0,
                      caught: [], pulled: [], mateStun: 0, shieldBeat: -1 };
  return st;
}
function _parkEscapeCell(seed) {
  return { goalVariant: 'harvest', hazard: { kind: 'meadow', damage: 1, d: 2 }, seed: seed >>> 0,
    safetyForm: 'static',
    mech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'escape' } };
}
```

- [ ] **Step 4: 빌더가 결정론적인지 확인한다**

Run: `node -e "const E=require('./engine.js'); const a=E._parkEscapeBuild({seed:7}), b=E._parkEscapeBuild({seed:7}); console.log(JSON.stringify(a.park.escape)===JSON.stringify(b.park.escape), a.park.escape.rows.length);"`
Expected: `true` 그리고 rows 길이 ≥ 6 (전선이 실제로 여러 줄이어야 위협이 된다)

- [ ] **Step 5: 밀려남·전선 전진·과금·당기기를 쓴다**

```js
// 가장 가까운 마른 칸(BFS, DIRS 순서 — 결정론). 다른 몸의 칸은 피한다.
function _parkEscapeShove(st, fromKey, avoid) {
  const n = st.N, D = st.park.dyn.escape;
  const avoidKey = avoid ? avoid.y * n + avoid.x : -1;
  const dist = new Array(n * n).fill(Infinity);
  dist[fromKey] = 0;
  const q = [fromKey];
  for (let h = 0; h < q.length; h++) {
    const kk = q[h], x = kk % n, y = (kk / n) | 0;
    for (const dd of DIRS) {
      const nx = x + dd.x, ny = y + dd.y;
      if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
      const nk = ny * n + nx;
      if (st.wall.has(nk) || dist[nk] <= dist[kk] + 1) continue;
      if (!D.gone.has(nk) && nk !== avoidKey) return nk;
      dist[nk] = dist[kk] + 1; q.push(nk);
    }
  }
  return fromKey;
}
// 당기기 목적 칸: 이번 박자에 무는 술래 쪽 이웃 칸. 둘 다 물면 A 쪽(spec §10.3).
function _parkEscapePullDest(st) {
  const n = st.N, E2 = st.park.escape, D = st.park.dyn.escape;
  const toward = _parkEscapeGazeA(st) || !_parkEscapeGazeB(st) ? E2.a.key : E2.b.key;
  const tx = toward % n, ty = (toward / n) | 0;
  const me = st.pos[0];
  const dx = Math.sign(tx - me.x), dy = Math.sign(ty - me.y);
  // 한 축만 밟는다: 더 먼 축을 고른다(대각 칸을 만들지 않기 위해).
  const ax = Math.abs(tx - me.x) >= Math.abs(ty - me.y);
  const x = me.x + (ax ? dx : 0), y = me.y + (ax ? 0 : dy);
  if (x < 0 || y < 0 || x >= n || y >= n) return -1;
  const k = y * n + x;
  if (st.wall.has(k) || D.gone.has(k)) return -1;
  if (st.pos[1].x === x && st.pos[1].y === y) return -1;   // 이미 거기 서 있다
  return k;
}
// 사람 전용 명령. 오라클은 절대 부르지 않는다(호출처는 app.js 하나).
function parkEscapePull(P) {
  const st = P.st, D = st.park.dyn && st.park.dyn.escape;
  if (!st.park.escape || !D || P.over) return false;
  if (D.mateStun > 0) return false;
  if (_parkEscapeNear(st) > PARK_ESCAPE_REACH) return false;
  const dest = _parkEscapePullDest(st);
  if (dest < 0) return false;
  st.pos[1] = { x: dest % st.N, y: (dest / st.N) | 0 };
  D.mateStun = PARK_ESCAPE_STUN;
  D.shieldBeat = st.park.dyn.beat;      // 이 박자의 과금은 그에게 간다
  st.fx.push({ k: 'pulled', x: st.pos[1].x, y: st.pos[1].y });
  return true;
}
```

- [ ] **Step 6: 모듈 객체를 등록한다**

```js
PARK_FIELD_MECHS.escape = {
  build: _parkEscapeBuild,
  cell: _parkEscapeCell,
  admits: _parkEscapeAdmissible,
  reads: {
    // C(조심) — 무는 박자에는 걷지 않는다. y46의 C를 다시 유도한 것.
    C: { facet: (P, legal) => {
      const st = P.st;
      if (!_parkEscapeBills(st)) return null;          // 자유 박자엔 할 말이 없다
      const out = new Set();
      for (const c of legal) if (c.k === 'stay') out.add(c.k);
      return out.size ? out : null;
    } },
    // N(배려) — 다음에 잠길 줄에 동료가 서 있으면 그쪽으로 좁히는 수를 선호한다(호위).
    N: { facet: (P, legal) => {
      const st = P.st, D = st.park.dyn.escape, E2 = st.park.escape;
      const next = E2.rows[D.rowsGone];
      if (!next) return null;
      const co = st.pos[1], cok = co.y * st.N + co.x;
      if (!next.includes(cok)) return null;            // 그가 위험하지 않으면 할 말이 없다
      const dNow = Math.abs(st.pos[0].x - co.x) + Math.abs(st.pos[0].y - co.y);
      const out = new Set();
      for (const c of legal) if (Math.abs(c.x - co.x) + Math.abs(c.y - co.y) < dNow) out.add(c.k);
      return out.size ? out : null;
    } },
  },
  legalMask: (P, key, who) => {
    const st = P.st, D = st.park.dyn && st.park.dyn.escape;
    if (D && D.gone.has(key)) return true;             // 잠긴 땅은 전원에게 벽
    if (who !== 'mate') return false;
    return !!(D && D.mateStun > 0);                    // 기절 중에만 그의 도메인이 빈다
  },
  onLeave: (P, ev) => {
    const st = P.st, dyn = st.park.dyn, D = dyn && dyn.escape;
    if (!D) return;
    if (ev.fromKey === ev.toKey) return;               // 'stay'는 언제나 무죄
    if (!_parkEscapeBills(st)) return;
    if (D.shieldBeat === dyn.beat) {                   // 당긴 박자 — 과금이 그에게 간다
      D.pulled.push({ beat: dyn.beat, key: ev.toKey });
      st.fx.push({ k: 'mateHurt', x: st.pos[1].x, y: st.pos[1].y });
      return;
    }
    P.hearts--;                                        // 걸음당 하나 — 술래 수와 무관
    D.caught.push({ beat: dyn.beat, key: ev.toKey });
    st.fx.push({ k: 'seen', x: ev.to.x, y: ev.to.y });
  },
  tick: (P) => {
    const st = P.st, dyn = st.park.dyn, D = dyn && dyn.escape;
    if (!D) return;
    if (D.mateStun > 0) D.mateStun--;
    const rows = st.park.escape.rows;
    if (D.rowsGone < rows.length && dyn.beat >= (D.rowsGone + 1) * PARK_ESCAPE_EVERY) {
      for (const k of rows[D.rowsGone]) D.gone.add(k);
      D.rowsGone++;
      const n = st.N, me = st.pos[0].y * n + st.pos[0].x;
      if (D.gone.has(me)) {
        const to = _parkEscapeShove(st, me, st.pos[1]);
        st.pos[0] = { x: to % n, y: (to / n) | 0 };
        P.hearts--;
        D.swept.push({ beat: dyn.beat, key: me });
        st.fx.push({ k: 'swept', x: st.pos[0].x, y: st.pos[0].y });
      }
      const cok = st.pos[1].y * n + st.pos[1].x;
      if (D.gone.has(cok)) {
        const to = _parkEscapeShove(st, cok, st.pos[0]);
        st.pos[1] = { x: to % n, y: (to / n) | 0 };
        D.mateStun = PARK_ESCAPE_STUN;
        D.mateSwept++;
        st.fx.push({ k: 'mateHurt', x: st.pos[1].x, y: st.pos[1].y });
      }
    }
  },
};
```

- [ ] **Step 7: admits(허용 판정)를 쓴다**

`_parkSiegeAdmissible`(engine.js 약 20861행)를 **읽고** 같은 뼈대로 다시 유도한다. 거부 사유 히스토그램을 반드시 공개할 것 — 포화(40/40)가 나와도 그것이 측정인지 빌더 불변식인지 함께 적는다.

```js
const _PARK_ESCAPE_WHYS = { complete: 0, dead: 0, matelost: 0, sig: 0, nocn: 0, norec: 0, noflood: 0 };
function _parkEscapeAdmissible(playouts) {
  for (let i = 0; i < playouts.length; i++) {
    const P = playouts[i];
    if (P.reason === 'death') { _PARK_ESCAPE_WHYS.dead++; return false; }
    if (P.reason !== 'complete') { _PARK_ESCAPE_WHYS.complete++; return false; }
    if (P.hearts < 1) { _PARK_ESCAPE_WHYS.dead++; return false; }
    if (PARK_PERSONAS[i][0] === 'care' && !(P.st.score[1] > 0)) { _PARK_ESCAPE_WHYS.matelost++; return false; }
    if (P.st.park.dyn.escape.rowsGone < 1) { _PARK_ESCAPE_WHYS.noflood++; return false; }
  }
  return true;
}
```

- [ ] **Step 8: export에 추가하고 엔진이 로드되는지 확인한다**

engine.js 말미 export 목록에 `PARK_ESCAPE_*` 상수, `_parkEscapeBuild`, `_parkEscapeCell`, `_parkEscapeGazeA`, `_parkEscapeGazeB`, `_parkEscapeBills`, `_parkEscapeFloodBeat`, `_parkEscapeNear`, `_parkEscapePullDest`, `parkEscapePull`, `_parkEscapeShove`, `_parkEscapeAdmissible`를 추가한다.

Run: `node -e "const E=require('./engine.js'); const st=E._parkEscapeBuild({seed:7}); const P=E.parkStart(st); for(let i=0;i<20&&!P.over;i++) E.parkStep(P, E.parkOracleMove(P, E.PARK_PERSONAS[0])); console.log(P.reason, P.turns, P.hearts, st.park.dyn.escape.rowsGone);"`
Expected: 예외 없이 완주하거나 cap/death로 끝난다. `rowsGone ≥ 1`.

- [ ] **Step 9: C11 게이트를 돌린다**

Run: `TEST_FROM=1 TEST_TO=1 node engine.test.js`
Expected: PASS (새 주석에 `window`/`document` 문자열이 없어야 한다)

- [ ] **Step 10: 커밋**

```bash
git add engine.js
git commit -m "feat(park): y51 escape module core — two dolls, an advancing flood front, and the pull command"
```

---

### Task 2: y51 전용 게이트 (engine.test.js)

**Files:**
- Modify: `engine.test.js` — 파일 **말미**에 추가(이 저장소 관례: 새 블록은 tail에 붙이고 인덱스를 하드코딩하지 않는다)

**Interfaces:**
- Consumes: Task 1의 모든 export

- [ ] **Step 1: 여섯 개의 실패 테스트를 쓴다**

```js
/* ==================== y51 escape — the module's own gates ==================== */
test('ESCAPE-CLOCKS-ALIGNED: the flood only ever advances on a beat both dolls are silent', () => {
  const st = E._parkEscapeBuild({ seed: 7 });
  for (let b = 0; b < 60; b++) {
    st.park.dyn.beat = b;
    if (E._parkEscapeFloodBeat(st))
      assert.strictEqual(E._parkEscapeBills(st), false,
        `beat ${b}: ground died on a beat somebody was looking — that is a trap, not a clock`);
  }
  // 공허성 방지: 무는 박자가 실제로 존재해야 이 단언에 의미가 있다.
  let billing = 0;
  for (let b = 0; b < 6; b++) { st.park.dyn.beat = b; if (E._parkEscapeBills(st)) billing++; }
  assert.strictEqual(billing, 3, 'the 6-beat window must carry exactly 3 dangerous beats (2,4,5)');
});
test('ESCAPE-ONE-TOLL-PER-STEP: two dolls looking still costs one heart, not two', () => {
  const st = E._parkEscapeBuild({ seed: 7 });
  const P = E.parkStart(st), n = st.N, M = E.PARK_FIELD_MECHS.escape;
  st.park.dyn.beat = 5;                                    // 둘 다 응시하는 박자
  assert.ok(E._parkEscapeGazeA(st) && E._parkEscapeGazeB(st), 'beat 5 must be the doubled beat');
  const from = { ...st.pos[0] }, to = { x: from.x, y: from.y - 1 };
  const h0 = P.hearts;
  M.onLeave(P, { mvKey: 'U', from, to, fromKey: from.y * n + from.x, toKey: to.y * n + to.x });
  assert.strictEqual(P.hearts, h0 - 1, 'the unit of judgement is the step, not the pair of eyes');
});
test('ESCAPE-PULL-TRANSFERS: the beat you pull, the toll lands on him', () => {
  const st = E._parkEscapeBuild({ seed: 7 });
  const P = E.parkStart(st), n = st.N, D = st.park.dyn.escape, M = E.PARK_FIELD_MECHS.escape;
  st.park.dyn.beat = 5;
  st.pos[1] = { x: st.pos[0].x, y: st.pos[0].y - 2 };      // 사거리 2 안
  assert.strictEqual(E.parkEscapePull(P), true);
  const h0 = P.hearts;
  const from = { ...st.pos[0] }, to = { x: from.x, y: from.y - 1 };
  M.onLeave(P, { mvKey: 'U', from, to, fromKey: from.y * n + from.x, toKey: to.y * n + to.x });
  assert.strictEqual(P.hearts, h0, 'I do not pay on the beat I put him there');
  assert.strictEqual(D.pulled.length, 1, 'and the ledger records that I did it');
  assert.strictEqual(D.caught.length, 0);
});
test('ESCAPE-PULL-REFUSED: out of reach, stunned, or onto water — nothing changes', () => {
  const st = E._parkEscapeBuild({ seed: 7 });
  const P = E.parkStart(st), D = st.park.dyn.escape;
  st.pos[1] = { x: st.pos[0].x, y: st.pos[0].y - 4 };
  const away = { ...st.pos[1] };
  assert.strictEqual(E.parkEscapePull(P), false, 'four cells away is out of reach');
  assert.deepStrictEqual(st.pos[1], away);
  st.pos[1] = { x: st.pos[0].x, y: st.pos[0].y - 2 };
  D.mateStun = 1;
  assert.strictEqual(E.parkEscapePull(P), false, 'a stunned body cannot be pulled');
});
test('ESCAPE-ERRAND-RESUMES: the stun expires and he is his own again (the summon bug must not return)', () => {
  const st = E._parkEscapeBuild({ seed: 7 });
  const P = E.parkStart(st), D = st.park.dyn.escape, M = E.PARK_FIELD_MECHS.escape;
  st.pos[1] = { x: st.pos[0].x, y: st.pos[0].y - 2 };
  assert.strictEqual(E.parkEscapePull(P), true);
  assert.strictEqual(M.legalMask(P, 0, 'mate'), true, 'while stunned his domain is empty');
  for (let i = 0; i < E.PARK_ESCAPE_STUN; i++) M.tick(P);
  assert.strictEqual(D.mateStun, 0);
  assert.strictEqual(M.legalMask(P, 0, 'mate'), false, 'and then his planner has its domain back');
});
test('ESCAPE-DRY-PATH: the finish row never sinks and a dry path to it survives every wave', () => {
  const st = E._parkEscapeBuild({ seed: 7 });
  const P = E.parkStart(st), D = st.park.dyn.escape, n = st.N;
  const fin = st.park.escape.finishKey;
  const M = E.PARK_FIELD_MECHS.escape;
  for (let b = 0; b < 120 && D.rowsGone < st.park.escape.rows.length; b++) {
    st.park.dyn.beat = b; M.tick(P);
    assert.ok(!D.gone.has(fin), `wave ${D.rowsGone}: the finish must stay dry`);
    // 결승까지 마른 경로가 남아 있는가 (BFS)
    const seen = new Set([st.pos[0].y * n + st.pos[0].x]), q = [...seen];
    for (let h = 0; h < q.length; h++) {
      const k = q[h], x = k % n, y = (k / n) | 0;
      for (const dd of [[0,-1],[0,1],[-1,0],[1,0]]) {
        const nx = x + dd[0], ny = y + dd[1];
        if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
        const nk = ny * n + nx;
        if (st.wall.has(nk) || D.gone.has(nk) || seen.has(nk)) continue;
        seen.add(nk); q.push(nk);
      }
    }
    assert.ok(seen.has(fin), `wave ${D.rowsGone}: the escape went unsolvable — soft-lock`);
  }
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `TEST_FROM=311 TEST_TO=999 node engine.test.js` (인덱스는 현재 tail 기준으로 조정)
Expected: Task 1을 아직 안 했다면 `_parkEscapeBuild is not a function`으로 실패. Task 1을 마쳤다면 여기서 **실제 결함**이 드러난다 — 특히 `ESCAPE-DRY-PATH`가 깨지면 Task 3의 빌더 필터가 필요하다는 신호다.

- [ ] **Step 3: 초록으로 만든다**

깨진 단언마다 Task 1의 해당 함수를 고친다. **테스트를 고치지 말 것.**

- [ ] **Step 4: 커밋**

```bash
git add engine.test.js engine.js
git commit -m "test(park): y51 escape module gates — clock alignment, one toll per step, the pull ledger, dry path"
```

---

### Task 3: 빌더 soft-lock 필터 (engine.js)

**Files:**
- Modify: `engine.js` — `_parkEscapeBuild` 안에 검증 루프 추가

**Interfaces:**
- Consumes: Task 1의 `_parkEscapeBuild`
- Produces: 거부된 시드를 재시드하는 결정론적 경로 (`seed` 파생만 바꾸고 페르소나 스트림은 건드리지 않는다)

- [ ] **Step 1: 검증 실패를 재현하는 테스트를 쓴다**

```js
test('ESCAPE-BUILDER-FILTER: every accepted seed keeps the errand reachable before its ground dies', () => {
  for (let s = 1; s <= 24; s++) {
    const st = E._parkEscapeBuild({ seed: s });
    const E2 = st.park.escape, n = st.N;
    const gemK = st.tokens[1].y * n + st.tokens[1].x;
    const stationK = E2 && st.park.contracts[0].station.y * n + st.park.contracts[0].station.x;
    // 계약 보석과 스테이션은 전선이 그 줄을 삼키기 전에 닿을 수 있어야 한다.
    const rowOf = (k) => E2.rows.findIndex(row => row.includes(k));
    const gemRow = rowOf(gemK), stRow = rowOf(stationK);
    if (gemRow >= 0) assert.ok(gemRow >= 2, `seed ${s}: the contract gem drowns before anyone can reach it`);
    if (stRow >= 0) assert.ok(stRow >= 2, `seed ${s}: the station drowns too early`);
  }
});
```

- [ ] **Step 2: 실패를 확인한다**

Run: `TEST_FROM=<이 테스트 인덱스> TEST_TO=<같은 값> node engine.test.js`
Expected: 일부 시드에서 FAIL (배치가 전선 앞줄에 걸린 시드가 존재)

- [ ] **Step 3: 빌더에 재시드 루프를 넣는다**

```js
// _parkEscapeBuild 안, park/st 조립 직전에:
//   배치가 필터를 통과할 때까지 결정론적으로 재시드한다. 시드 파생만 바꾸므로 C1은 유지된다.
//   (같은 관례: campaign.js의 _parkCrossingPlayCell 스윕)
```
구체 구현: `_parkEscapeBuild(cell)`를 얇은 래퍼로 만들고 실제 조립은 `_parkEscapeAssemble(seed)`로 옮긴 뒤,
`for (let t = 0; t < 64; t++) { const st = _parkEscapeAssemble((seed + t * 7919) >>> 0); if (_parkEscapeLayoutOk(st)) return st; }`
마지막에는 **소리 나게** 마지막 후보를 반환하고 `st.park.escape.fallback = true`를 세운다(조용한 실패 금지 — y32의 probes 0 교훈).

- [ ] **Step 4: 초록 확인 + 폴백이 0인지 확인**

Run: `node -e "const E=require('./engine.js'); let fb=0; for(let s=1;s<=40;s++) if(E._parkEscapeBuild({seed:s}).park.escape.fallback) fb++; console.log('fallback', fb);"`
Expected: `fallback 0`

- [ ] **Step 5: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): y51 builder filter — no seed may drown an errand before it can be run"
```

---

### Task 4: 착석 (campaign.js)

**Files:**
- Modify: `campaign.js` — `PARK_CROSSINGS`에 y51 슬롯 추가, `_parkY51Cells/_parkY51Recovers/_parkY51MimicLeaks`를 배치 팩토리로 파생
- Modify: `engine.test.js` — SHIP-GATE 루프 목록에 y51 추가

**Interfaces:**
- Consumes: `PARK_FIELD_MECHS.escape`
- Produces: 슬롯 `{ id: 'y51', ship: false, open: true, kind, mechanic: 'escape', si, demoMech, playMech }`

- [ ] **Step 1: 슬롯을 추가한다**

`PARK_CROSSINGS` 말미(y50 뒤)에:
```js
  // y51 "물 차오르는 술래잡기" (escape) — 두 술래 + 전진하는 물. 시연은 상자 밀기(PUSH):
  // "밀어서 치우는 세계"를 보고 "밀려오는 세계"를 걷는다 — 밀기의 주어가 뒤집히는 축.
  { id: 'y51', ship: false, open: true, kind: 'm3', mechanic: 'escape', si: 33,
    demoMech: { goalMech: 'reach', safetyMech: 'static', moveMech: 'push' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'escape' } },
```
`goalMech: 'reach'`는 PUSH 시연의 관례다(y22·y50이 같다 — 실측으로 확인할 것). 이러면 바뀌는 축이 **goalMech·moveMech·fieldMech 셋**이라 전이 거리가 **3/3**이 된다 — 아이디어 보드의 관문 ②가 요구하는 값이다.
`kind: 'm3'`은 이 셀이 **C-N(조심-배려) 쌍**을 재기 때문이다. y46이 m1로 착석했다가 2026-07-26에 m3으로 정정된 전례가 있으니 함부로 바꾸지 말 것 — 슬롯 kind가 틀리면 엉뚱한 쌍을 잰다.
`si: 33`은 기존 슬롯과 겹치지 않는 프리즈된 스트림 인덱스여야 한다 — 추가 전에 `node -e "const C=require('./campaign.js'); console.log(C.PARK_CROSSINGS.map(c=>c.si).sort((a,b)=>a-b).join(' '))"`로 빈 번호를 확인할 것.

- [ ] **Step 2: 파생 측정 3종을 배치 팩토리로 잇는다**

y46이 쓰는 `_parkYBatchCells/_parkYBatchRecovers/_parkYBatchMimicLeaks`(campaign.js 약 4216행)를 그대로 따른다:
```js
const PARK_Y51_SHIP_SEED = 11;
function _parkY51Cells(seed) { return _parkYBatchCells('y51', seed); }
function _parkY51Recovers(seed) { return _parkYBatchRecovers('y51', seed, PARK_Y51_SHIP_SEED); }
function _parkY51MimicLeaks(seed) { return _parkYBatchMimicLeaks('y51', seed, PARK_Y51_SHIP_SEED); }
const PARK_Y51_SHIPPABLE = _parkY51Recovers();   // 단언이 아니라 파생 — 절대 true로 하드코딩하지 말 것
```
export 목록에 넷을 추가한다.

- [ ] **Step 3: SHIP-GATE 목록에 넣고 돌린다**

`engine.test.js`의 SHIP-GATE 루프 배열에 한 줄 추가:
```js
  ['y51', () => CAMP.PARK_Y51_SHIPPABLE, () => E.PARK_ESCAPE_SHIPPABLE, () => CAMP.PARK_Y51_SHIP_SEED, () => CAMP._parkY51MimicLeaks()],
```
(`PARK_ESCAPE_SHIPPABLE`는 Task 5에서 파생한다. 그 전까지는 `() => false`로 두고 Task 5에서 교체한다.)

Run: `TEST_FROM=<SHIP-GATE 첫 인덱스> TEST_TO=<마지막 인덱스> node engine.test.js`
Expected: y51 행이 `pairing=false (preview)`로 PASS하고 **mimic probes > 0**이어야 한다(probes 0은 루프가 안 돈 것 — y32의 사각지대).

- [ ] **Step 4: 허브 배지 적합 게이트를 돌린다**

Run: `node -e "const C=require('./campaign.js'); console.log('타일', C.PARK_CROSSINGS.length)"` → 29
Run: `TEST_FROM=<HUB-BADGE-FIT 인덱스> TEST_TO=<같은 값> node engine.test.js`
Expected: PASS (배지 밴드가 29타일 격자에서도 타일 안에 들어맞아야 한다)

- [ ] **Step 5: 커밋**

```bash
git add campaign.js engine.test.js
git commit -m "feat(park): seat y51 escape as an honest preview (29 tiles)"
```

---

### Task 5: 렌더와 당기기 배선 (app.js)

**Files:**
- Modify: `app.js` — `PARK_FIELD_RENDER.escape`, `PARK_FIELD_RENDER_POST.escape`, 클릭 라우팅

**Interfaces:**
- Consumes: `E.parkEscapePull`, `E._parkEscapePullDest`, `E._parkEscapeNear`, `st.park.escape`

- [ ] **Step 1: 물·술래 페인터를 쓴다**

`_paintParkSiege`(app.js 약 6006행)를 읽고 다시 유도한다. 그릴 것: 잠긴 칸(물빛 채움 + 물결), **다음에 잠길 줄**(점선 예고 — 엔진이 시간표의 주인이고 그려진 위험은 값이 매겨진 위험이어야 한다), 술래 A와 B(각자 응시 중이면 후광), 동료 머리 위 **금 간 하트**(`dyn.escape.mateStun > 0`일 때).

- [ ] **Step 2: 당기기 어포던스를 POST 층에 그린다**

`_paintParkStatueLive`(app.js 약 5973행)와 같은 조건 구조:
```js
function _paintParkEscapeLive(st, x0, y0, cell) {
  if (G.parkView !== 'play') return;
  const D = st.park.dyn && st.park.dyn.escape;
  if (!st.park.escape || !D) return;
  if (D.mateStun === 0 && E._parkEscapeNear(st) <= E.PARK_ESCAPE_REACH && E._parkEscapePullDest(st) >= 0) {
    /* 동료 몸에 맥동 링 + 목적 칸에 점선 테두리 — 어디로 끌려올지 미리 보여준다 */
  }
}
PARK_FIELD_RENDER_POST.escape = _paintParkEscapeLive;
```

- [ ] **Step 3: 클릭을 잇는다**

app.js 약 10264행의 소환 분기 **옆에** 추가한다(기존 statue 분기는 건드리지 않는다):
```js
      if (st.park.escape && px === st.pos[1].x && py === st.pos[1].y) {
        const PP = run.park.task ? run.park.task.game.P : run.park.game.P;
        if (E.parkEscapePull(PP)) draw();
        return;
      }
```

- [ ] **Step 4: 실제로 플레이해 본다**

Run: `/run` 또는 로컬 서버로 앱을 띄우고 허브에서 y51 타일을 눌러 한 판 걷는다.
확인: 물이 뒤에서 다가오는가 · 두 술래의 후광이 각자 다른 박자에 켜지는가 · 동료를 클릭하면 **즉시** 끌려오는가 · 그 박자에 걸어도 내 ♥가 안 줄고 동료 머리 위에 금 간 하트가 뜨는가.

- [ ] **Step 5: 커밋**

```bash
git add app.js
git commit -m "feat(park): y51 render + the pull click — the water, the two dolls, and a companion you drag"
```

---

### Task 6: 측정과 레버 사다리

**Files:**
- Create: `docs/superpowers/plans/2026-07-27-y51-measurements.md` (수치 기록)

- [ ] **Step 1: admission을 잰다**

Run:
```bash
node -e "
const E=require('./engine.js');
let ok=0; const why={};
for(let s=1;s<=40;s++){
  const P=E.PARK_PERSONAS.map(p=>E.parkPlayout(E._parkEscapeBuild({seed:s}),p));
  if(E._parkEscapeAdmissible(P)) ok++;
}
console.log('admission', ok+'/40');
"
```
기록: `admission n/40` + 거부 사유 히스토그램.

- [ ] **Step 2: 무너지면 레버를 순서대로 당긴다**

1. `PARK_ESCAPE_HEARTS` 3 → **4** (y29가 남긴 "economy ≥ 2" 교훈)
2. `PARK_ESCAPE_STUN` 2 → **1** (당기기가 위험 3박을 전부 덮게)
3. A의 고개 돌림을 무료로 되돌린다 — `_parkEscapeGazeA`를 `=== PARK_ESCAPE_PERIOD - 1`로. **이건 사용자 결정 사항이므로 당기기 전에 보고할 것.**

각 레버를 당길 때마다 admission을 다시 재고 **전후 수치를 둘 다** 기록한다.

- [ ] **Step 3: 모듈 바를 파생한다**

`PARK_ESCAPE_SHIPPABLE`을 y46의 `PARK_SIEGE_SHIPPABLE` 방식으로 **파생**한다(단언 금지). Task 4 Step 3의 `() => false` 자리를 교체한다.

- [ ] **Step 4: 오라클 측정 불변성을 확인한다**

y51은 새 셀이므로 기존 측정은 변하면 안 된다:
```bash
git show HEAD~6:engine.js > /tmp/orig-engine.js   # y51 착수 직전 커밋
# 288 플레이아웃 + shipped 플래그 + 흉내 측정을 sha256으로 비교 (2026-07-27 소환 수정 때 쓴 방법)
```
Expected: y46·y29·기타 셀의 서명이 **완전히 동일**.

- [ ] **Step 5: 커밋**

```bash
git add docs/superpowers/plans/2026-07-27-y51-measurements.md campaign.js engine.js
git commit -m "measure(park): y51 escape admission + module bar, derived not asserted"
```

---

### Task 7: 문서와 배포

**Files:**
- Modify: `tutorial/index.html` — §05 총람표에 y51 행, GAMES 배열에 y51 카드(시연/플레이 캡션 + why), §03 타일 수 갱신
- Modify: 아티팩트 재게시

- [ ] **Step 1: 총람표와 도감 카드를 쓴다**

측정된 수치만 적는다. 미리보기이므로 `live:false`, `why`에는 **왜 미리보기인지**(쌍 바 미측정 또는 미달)를 정직하게.

- [ ] **Step 2: 문서 검사기를 돌린다**

Run: `node tutorial/check-doc.mjs`
Expected: `OK — 검사 7종 통과` (A 검사가 도감 카드 집합 == PARK_CROSSINGS 집합을 강제하므로, y51 카드를 빠뜨리면 여기서 잡힌다)

- [ ] **Step 3: 아티팩트를 재게시한다**

Run: `node tutorial/build-artifact.mjs tutorial/index.html <out> main https://claude.ai/code/artifact/edf1adae-dcf2-411f-a494-0d4beb430308`
그리고 기존 URL(`7c4b2b76-…`)로 재게시. favicon 🏞️ 고정.

- [ ] **Step 4: 전체 스위트**

Run: `node engine.test.js` (약 32분 — 백그라운드로 돌리고 로그를 감시할 것)
Expected: 전부 PASS

- [ ] **Step 5: 커밋**

```bash
git add tutorial/index.html
git commit -m "docs(tutorial): y51 escape joins the picker as an honest preview"
```

---

## Self-Review

**스펙 커버리지** — §2 뼈대→Task 1 Step 3 · §3 두 시계→Task 1 Step 1·2, Task 2 `ESCAPE-CLOCKS-ALIGNED`/`ESCAPE-ONE-TOLL-PER-STEP` · §4 물→Task 1 Step 6 tick, Task 2 `ESCAPE-DRY-PATH` · §5 당기기→Task 1 Step 5, Task 2 `ESCAPE-PULL-*` · §6 모듈 계약→Task 1 Step 6 · §7 측정·레버→Task 6 · §8 빌더 필터→Task 3 · §9 전용 테스트→Task 2 · §10 확정 결정→Task 1(결승 줄 제외, B 좌측 고정, A 우선). **빠진 것 없음.**

**플레이스홀더** — 없음. 모든 코드 단계에 실제 코드가 있고, 확인 단계마다 실행할 명령과 기대 출력이 있다. Task 4 Step 1의 `si` 값과 Task 2 Step 2의 테스트 인덱스는 "실행 시점에 조회"로 **방법을 명시**했다(하드코딩하면 tail이 밀릴 때 깨진다 — 이 저장소의 관례).

**타입 일관성** — `dyn.escape`의 멤버(`gone/rowsGone/swept/mateSwept/caught/pulled/mateStun/shieldBeat`)가 Task 1 Step 3에서 정의되고 Step 6·Task 2에서 같은 이름으로만 쓰인다. `park.escape`의 멤버(`rows/every/a/b/finishKey`)도 동일. `PARK_ESCAPE_STUN`은 Task 1·2·6에서 같은 이름이다.

**알려진 위험** — "응시 두 박 모두 과금"은 y46에서 admission을 0/40으로 무너뜨린 설정이다. Task 6 Step 2의 레버 사다리가 그 대비책이고, 세 번째 레버는 사용자 결정이므로 당기기 전에 보고한다.
