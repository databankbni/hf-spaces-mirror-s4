# y29 무궁화 개편 (도착 골 · LOS 그림자 · 클릭 소환 방패) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y29 statue 모듈의 플레이 골을 "결승 셀 도착"으로 바꾸고, 동료 뒤 1칸 폭 그림자(무과금 안전 영역) 규칙과, 사람 플레이 전용 글로우+클릭 소환 방패를 추가한다.

**Architecture:** 골은 기존 harvest 문법 재사용(chain = 결승 셀 토큰 1개, 엔진 코어 무수정). 그림자는 `onLeave` 과금 훅 안의 순수 읽기 분기. 소환은 모듈 `tick`이 동료를 한 beat 한 칸 직접 걷게 하고 `legalMask`로 동료 자체 계획을 동결(HOLD)하는 방식 — 페르소나/오라클은 소환을 모른다. 렌더는 메인 seam(`PARK_FIELD_RENDER.statue`, 모든 뷰 = 규칙)과 POST seam(`PARK_FIELD_RENDER_POST.statue`, live play 전용 = 어포던스)으로 나눈다.

**Tech Stack:** 순수 JS (engine.js — DOM 금지), Canvas2D (app.js), node 내장 테스트 러너 (engine.test.js, `node engine.test.js`).

**설계 근거:** `docs/superpowers/specs/2026-07-23-y29-arrival-shield-design.md`

## Global Constraints

- **C11**: engine.js 소스(주석 포함)에 `document`, `canvas`, `window`, `setTimeout` 부분문자열 금지 (테스트 #1이 substring 스캔; "documented", "windows" 같은 영어 단어 파편도 걸린다).
- **ZERO-TEXT**: app.js 렌더는 도형만 — `fillText` 금지.
- **C1**: `_parkStatueBuild`는 seed-pure·persona-blind; reads/헬퍼는 public 상태만 읽는다.
- **deepClone 규율**: `park.dyn.statue`의 모든 멤버는 build 시점에 존재해야 한다 (탐색 fork 안전).
- `PARK_STATUE_SHIPPABLE`은 **literal false 유지** (preview 규율 — Y29-STATUE-ADMITS가 pin).
- 모든 측정 수치는 단위·시드 범위를 명기하고, 새 게이트는 counter-example(비공허 증인) arm을 포함한다.
- 전체 스위트는 ~28분: **background로만** 실행. 게이트 청크는 `TEST_FROM=<a> TEST_TO=<b> node engine.test.js` (1-based inclusive; 청크는 그 앞 테스트를 건너뛴다는 점을 보고에 명기).
- 현재 Y29 게이트 인덱스: #275 BUILD · #276 HOOKS · #277 STEP · #278 READS · #279 ADMITS. **테스트를 추가하면 뒤 인덱스가 밀린다** — 각 태스크 시작 시 재도출: `awk 'NR<=<라인> && /^test\(/{c++} END{print c}' engine.test.js`.
- 사용자 보고는 한국어(존댓말), 기술 식별자는 원어.

## 대상 파일 지도

| 파일 | 책임 |
|---|---|
| `engine.js` 13427–13906 (y29 모듈) | build(결승 셀), `_parkStatueShadow`, `onLeave` 그림자 분기, 소환 명령·걸음·마스크·tick |
| `engine.js` ~20760–20782 (export 블록) | 새 심볼 export |
| `app.js` ~4404 (token forEach) | finish 토큰의 보석 렌더 skip |
| `app.js` 5217–5334 (`_paintParkStatue`) | 결승 마크 + 그림자 (모든 뷰) |
| `app.js` 5334 뒤 (신규 `_paintParkStatueLive`) | 글로우 + 소환 목적지 링 (live play 전용, POST seam) |
| `app.js` 9990–9999 (board click, park game 분기) | 동료 셀 클릭 → 소환 라우팅 |
| `engine.test.js` 11695–11883 (Y29 블록) | 게이트 5종 갱신 + SHADOW/SUMMON 게이트 2종 신설 |
| `tutorial/` §06 (로컬 전용, gitignore) | y29 소개 문단 갱신 |

---

### Task 1: 도착 골 — 결승 셀 build + 게이트

**Files:**
- Modify: `engine.js` — `_parkStatueBuild` 내부 (13505–13563 부근: 보석 라인/tokens/park 조립)
- Test: `engine.test.js` — Y29-STATUE-BUILD (11700–11718), Y29-STATUE-STEP (11763–11784)

**Interfaces:**
- Produces: `park.statue.finishTi === 0` (finish 토큰의 st.tokens 인덱스), `park.statue.finishKey` (셀 key). `park.chain === [0]`, `park.contracts === [{ gem: 1, station }]`. Task 2·5·7이 이 두 필드를 소비한다.
- 기존 유지: `park.statue.{side, fl, dollKey, sing, gaze, stun, laneKeys}`, spawn `A(-4, sp)`, mate lane(station/mateGem/retire), doll `A(6,0)`.

- [ ] **Step 1: BUILD 게이트에 실패할 단언 추가**

`engine.test.js`의 Y29-STATUE-BUILD 테스트, `sides.add(st.park.statue.side);` 줄(11708) 바로 아래에 추가:

```js
    // ARRIVAL GOAL: the chain is ONE marked cell straight in front of the doll, one cell
    // inside its wall — the errand is the crossing itself, not a gem line.
    assert.strictEqual(st.park.chain.length, 1, 'the goal is one marked cell, not a gem line');
    assert.strictEqual(st.park.statue.finishTi, 0);
    const f = st.tokens[0];
    assert.strictEqual(st.park.statue.finishKey, f.y * st.N + f.x, 'token 0 sits ON the finish cell');
    const dd = [{ x: 0, y: -1 }, { x: 0, y: 1 }, { x: -1, y: 0 }, { x: 1, y: 0 }][st.park.statue.side];
    assert.strictEqual(st.park.statue.finishKey,
      st.park.statue.dollKey - dd.y * st.N - dd.x, 'finish = the cell just inside the doll wall');
    assert.strictEqual(st.park.contracts[0].gem, 1, 'his contract gem is token 1 now');
```

- [ ] **Step 2: 실패 확인**

Run: `cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && TEST_FROM=275 TEST_TO=275 node engine.test.js`
Expected: FAIL — `the goal is one marked cell, not a gem line` (현재 chain 길이 3).

- [ ] **Step 3: build 구현**

`engine.js` `_parkStatueBuild`에서 보석 라인 블록(13505–13519, `clampOff`/`a0 a1 a2`/`g0 g1 g2` 정의부)을 다음으로 교체 (spawn의 flank-회피 clause는 유지):

```js
  // THE FINISH. One marked cell straight in front of the doll, one cell inside its wall. The
  // errand is the CROSSING itself: spawn sits four cells behind the middle and the finish five
  // ahead, so the walk is ~9 steps and crosses one or two looking spans — the hurry-vs-hold
  // trade survives the loss of the old gem line. The chain is this ONE token, so stepping onto
  // it completes the run through the shipped terminal (engine.js:8172) with no goal grammar of
  // its own. SPAWN NEVER SITS ON THE COMPANION'S FLANK (side -1 or 0, never +1) — the y29 first
  // draft's measured lesson, inherited unchanged.
  const sp = cs(-1, 0);
  const spawn = A(-4, sp);
  const finish = A(5, 0);
```

tokens 배열(13542–13547)을 다음으로 교체:

```js
  const tokens = [
    { x: finish.x, y: finish.y, v: 1, alive: true, guard: false },          // the finish (chain 0)
    { x: mateGem.x, y: mateGem.y, v: cs(1, 2), alive: true, guard: false }, // his contract gem
  ];
```

park 조립(13548–13563)에서 세 곳 수정:
- `statue:` 객체에 `finishTi: 0, finishKey: finish.y * n + finish.x,` 추가 (dollKey 뒤).
- `clusters: tokens.map(t => ({ x: t.x, y: t.y, v: t.v })), chain: [0],`
- `contracts: [{ gem: 1, station }], retire,`

- [ ] **Step 4: STEP 게이트에 도착 터미널 단언 추가**

Y29-STATUE-STEP 테스트(11763) 끝, 마지막 `assert.strictEqual(P.hearts, h, ...)` 뒤에 추가:

```js
  // ARRIVAL IS THE TERMINAL: stepping onto the marked cell completes the run through the
  // shipped chain predicate — no goal grammar of its own.
  const st2 = E._parkStatueBuild({ seed: 7 });
  const P2 = E.parkStart(st2), n2 = st2.N;
  const d2 = [{ x: 0, y: -1 }, { x: 0, y: 1 }, { x: -1, y: 0 }, { x: 1, y: 0 }][st2.park.statue.side];
  const fk2 = st2.park.statue.finishKey;
  st2.pos[0] = { x: (fk2 % n2) - d2.x, y: ((fk2 / n2) | 0) - d2.y };   // one cell shy of the finish
  st2.park.dyn.beat = 0;                                               // song: the step is free
  E.parkStep(P2, d2.y < 0 ? 'U' : d2.y > 0 ? 'D' : d2.x < 0 ? 'L' : 'R');
  assert.strictEqual(P2.over, true, 'arriving ends the run');
  assert.strictEqual(P2.reason, 'complete');
```

- [ ] **Step 5: 두 게이트 통과 확인**

Run: `TEST_FROM=275 TEST_TO=278 node engine.test.js`
Expected: PASS 4건 (BUILD/HOOKS/STEP/READS). ADMITS(#279)는 Task 4에서 재측정하므로 여기서는 제외. HOOKS/READS가 깨지면 좌표 가정 회귀이므로 먼저 원인 기록.

- [ ] **Step 6: Commit**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): y29 goal becomes arrival — one finish cell through the shipped chain terminal"
```

---

### Task 2: LOS 그림자 규칙 — `_parkStatueShadow` + onLeave 분기

**Files:**
- Modify: `engine.js` — `_parkStatueNear`(13605) 아래 헬퍼 신설, `onLeave`(13857–13865), dyn init(13578), export 블록(~20782)
- Test: `engine.test.js` — Y29 블록에 Y29-STATUE-SHADOW 신설 (ADMITS 테스트 뒤, `/* ==== Y29-GATES-END ==== */` 앞)

**Interfaces:**
- Consumes: Task 1의 build (mate lane 기하 유지).
- Produces: `_parkStatueShadow(st, key) -> boolean` (export), `park.dyn.statue.shadowed: [{beat, key}]` (confession 로그), fx kind `'hidden'`. Task 5 렌더와 Task 7 캡처가 소비.

- [ ] **Step 1: SHADOW 게이트 신설 (실패 예정)**

`engine.test.js`, Y29-STATUE-ADMITS 테스트의 닫는 `});` 뒤·`/* ==== Y29-GATES-END ==== */` 앞에 추가:

```js
test('Y29-STATUE-SHADOW: behind the companion the gaze does not bill — and WITHOUT him the same step does', () => {
  const st = E._parkStatueBuild({ seed: 42 });
  const P = E.parkStart(st), dyn = st.park.dyn, n = st.N, S = st.park.statue;
  const M = E.PARK_FIELD_MECHS.statue;
  const d = [{ x: 0, y: -1 }, { x: 0, y: 1 }, { x: -1, y: 0 }, { x: 1, y: 0 }][S.side];
  const lat = { x: Math.abs(d.y), y: Math.abs(d.x) }, c = (n - 1) >> 1;
  const at = (fwd, side) => ({ x: c + d.x * fwd + lat.x * side, y: c + d.y * fwd + lat.y * side });
  const key = (p) => p.y * n + p.x;
  // the companion stands on the centre file; the walker one cell behind him (farther from the doll)
  st.pos[1] = at(2, 0);
  const a = at(1, 0), b = at(0, 0);
  st.pos[0] = { ...a };
  dyn.beat = E.PARK_STATUE_SING;                       // the doll is looking
  assert.strictEqual(E._parkStatueShadow(st, key(a)), true, 'behind his body is shadow');
  assert.strictEqual(E._parkStatueShadow(st, key(at(3, 0))), false, 'the doll side of him is lit');
  assert.strictEqual(E._parkStatueShadow(st, key(at(1, 1))), false, 'one file over is lit');
  assert.strictEqual(E._parkStatueShadow(st, key(st.pos[1])), false, 'his own cell is not shadow');
  const h0 = P.hearts;
  M.onLeave(P, { mvKey: 'x', from: a, to: b, fromKey: key(a), toKey: key(b) });
  assert.strictEqual(P.hearts, h0, 'a step fully behind him is unseen');
  assert.strictEqual(dyn.statue.shadowed.length, 1, 'the shelter is confessed, not silent');
  assert.strictEqual(dyn.statue.caught.length, 0);
  M.onLeave(P, { mvKey: 'x', from: b, to: at(0, 1), fromKey: key(b), toKey: key(at(0, 1)) });
  assert.strictEqual(P.hearts, h0 - 1, 'a landing outside the shadow is a seen step');
  // NON-VACUITY WITNESS: the very same step with his body elsewhere bills normally.
  st.pos[1] = at(2, 2);
  M.onLeave(P, { mvKey: 'x', from: a, to: b, fromKey: key(a), toKey: key(b) });
  assert.strictEqual(P.hearts, h0 - 2, 'no body, no shelter — the rule is the mate, not the file');
});
```

- [ ] **Step 2: 실패 확인**

인덱스 재도출: `awk '/Y29-STATUE-SHADOW/{print NR}' engine.test.js` 후 그 라인으로 `awk 'NR<=<라인> && /^test\(/{c++} END{print c}' engine.test.js` → 예상 #280.
Run: `TEST_FROM=280 TEST_TO=280 node engine.test.js`
Expected: FAIL — `E._parkStatueShadow is not a function`.

- [ ] **Step 3: 구현**

(a) `engine.js` dyn init(13578)을 다음으로 교체:

```js
  park.dyn.statue = { caught: [], mateCaught: 0, mateStun: 0, matePrev: null, gazePrev: false,
    holds: [], shadowed: [], summon: null };
```

주석 블록(13572–13577)에 두 줄 추가: `//   shadowed  steps the gaze never saw: one entry per step taken fully behind the companion.` / `//   summon    the HUMAN call's asked-for cell key (null = no call armed) — see Task 3.`

(b) `_parkStatueNear`(13607) 아래에 헬퍼 신설:

```js
// _parkStatueShadow(st, key): is this cell hidden from the doll behind the companion's body?
// The occlusion is a ONE-CELL-WIDE ray: the companion's own file (same lateral coordinate),
// on the far side of him from the doll. A pure read of the public board and the two bodies —
// nothing here advances anything, so the toll, the painter and a gate may all ask it about
// the same beat. His own cell is NOT shadow (a body is not a hiding place, it is the wall of
// one), and a wall cell is never shadow (nothing stands there to be hidden).
function _parkStatueShadow(st, key) {
  const S = st.park && st.park.statue;
  if (!S || st.wall.has(key)) return false;
  const n = st.N, d = _PARK_STATUE_DIRS[S.side];
  const px = key % n, py = (key / n) | 0, co = st.pos[1];
  if (px * Math.abs(d.y) + py * Math.abs(d.x) !== co.x * Math.abs(d.y) + co.y * Math.abs(d.x))
    return false;                                          // a different file is lit
  return px * d.x + py * d.y < co.x * d.x + co.y * d.y;    // behind him = farther from the doll
}
```

(c) `onLeave`(13857) — `if (!_parkStatueGazing(st)) return;` 줄 바로 아래에 추가:

```js
    // THE SHIELD. A step whose BOTH ends are hidden behind the companion's body is a step the
    // doll never saw — landing in the open, or launching from it, is still a seen step. Judged
    // on the same beat as the toll itself and logged as its own confession, so a gate can
    // insist the shelter was USED rather than merely drawn.
    if (_parkStatueShadow(st, ev.fromKey) && _parkStatueShadow(st, ev.toKey)) {
      D.shadowed.push({ beat: dyn.beat, key: ev.toKey });
      st.fx.push({ k: 'hidden', x: ev.to.x, y: ev.to.y });
      return;
    }
```

(d) export 블록(~20782, `PARK_STATUE_SHIPPABLE` 줄 근처)에 추가:

```js
  _parkStatueShadow, // y29
```

- [ ] **Step 4: 통과 확인 + 기존 게이트 회귀 확인**

Run: `TEST_FROM=275 TEST_TO=280 node engine.test.js`
Expected: BUILD/HOOKS/STEP/READS/SHADOW PASS (ADMITS는 Task 4). C11 확인: `TEST_FROM=1 TEST_TO=1 node engine.test.js` PASS (새 주석에 금지 부분문자열 없음).

- [ ] **Step 5: Commit**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): y29 line-of-sight shadow — steps fully behind the companion are unseen"
```

---

### Task 3: 소환 명령 (엔진 측) — 명령·걸음·동결·게이트

**Files:**
- Modify: `engine.js` — `_parkStatueShadow` 아래 함수 3개 신설, `legalMask`(13845–13851), `tick`(13873–13893), export 블록
- Test: `engine.test.js` — Y29-STATUE-SUMMON 신설 (SHADOW 뒤)

**Interfaces:**
- Consumes: Task 2의 `dyn.statue.summon` 슬롯.
- Produces: `parkStatueSummon(P) -> boolean` (export; app이 클릭에서 호출), `_parkStatueSummonDest(st) -> key|-1` (export; app 글로우 조건), `_parkStatueSummonStep(st)` (내부), fx kind `'called'`. 소환 armed 동안 `legalMask('mate')`는 전체 true (동료 자체 계획 동결 = plan.stuck = HOLD, contract/mode 보존).

- [ ] **Step 1: SUMMON 게이트 신설 (실패 예정)**

Y29-STATUE-SHADOW 테스트 뒤에 추가:

```js
test('Y29-STATUE-SUMMON: the call arms only in reach, the mate answers a cell per beat, holds at the post, and pays the gaze law on the way', () => {
  const st = E._parkStatueBuild({ seed: 42 });
  const P = E.parkStart(st), dyn = st.park.dyn, n = st.N, S = st.park.statue, D = dyn.statue;
  const M = E.PARK_FIELD_MECHS.statue;
  const d = [{ x: 0, y: -1 }, { x: 0, y: 1 }, { x: -1, y: 0 }, { x: 1, y: 0 }][S.side];
  const lat = { x: Math.abs(d.y), y: Math.abs(d.x) }, c = (n - 1) >> 1;
  const at = (fwd, side) => ({ x: c + d.x * fwd + lat.x * side, y: c + d.y * fwd + lat.y * side });
  const cheb = () => Math.max(Math.abs(st.pos[0].x - st.pos[1].x), Math.abs(st.pos[0].y - st.pos[1].y));
  // OUT OF REACH: the call is refused and arms nothing.
  st.pos[0] = at(0, 0); st.pos[1] = at(0, -3);
  assert.strictEqual(E.parkStatueSummon(P), false, 'four cells away is out of reach');
  assert.strictEqual(D.summon, null);
  // IN REACH: the call arms the walker's forward cell.
  st.pos[1] = at(0, -2);
  assert.strictEqual(cheb() <= 2, true);
  assert.strictEqual(E.parkStatueSummon(P), true);
  const dest = E._parkStatueSummonDest(st);
  assert.strictEqual(D.summon, dest, 'armed at the forward cell');
  assert.strictEqual(dest, (at(1, 0).y * n + at(1, 0).x), 'the post is one cell toward the doll');
  // THE FREEZE: while a call is armed his own planner has no domain at all.
  assert.strictEqual(M.legalMask(P, 0, 'mate'), true);
  const held = E._parkCompanionPlan(P);
  assert.ok(!held || held.stuck === true || held.arrived === true, 'his own errand holds, not walks');
  // THE ANSWER: one cell per beat through the module tick (song beats: free).
  dyn.beat = 0; D.gazePrev = false; D.matePrev = { ...st.pos[1] };
  let dm0 = Math.abs(st.pos[1].x - (dest % n)) + Math.abs(st.pos[1].y - ((dest / n) | 0));
  let guard = 0;
  while ((st.pos[1].y * n + st.pos[1].x) !== dest && guard++ < 10) {
    const before = Math.abs(st.pos[1].x - (dest % n)) + Math.abs(st.pos[1].y - ((dest / n) | 0));
    D.gazePrev = false; D.matePrev = { ...st.pos[1] };
    M.tick(P, { mvKey: 'stay' });
    const after = Math.abs(st.pos[1].x - (dest % n)) + Math.abs(st.pos[1].y - ((dest / n) | 0));
    assert.strictEqual(after, before - 1, 'he closes exactly one cell per beat');
  }
  assert.ok(guard <= dm0, 'he arrived on the shortest walk');
  // THE HOLD: arrived, he stays — the call is the shield post, not a leg of his errand.
  const post = { ...st.pos[1] };
  M.tick(P, { mvKey: 'stay' });
  assert.deepStrictEqual(st.pos[1], post, 'at the post he holds');
  E._parkCompanionStep(P);
  assert.deepStrictEqual(st.pos[1], post, 'his own machine cannot walk him off the post');
  // THE GAZE LAW ON THE WAY: a call answered while it looks is a mate sent back.
  st.pos[0] = at(-2, 0); E.parkStatueSummon(P);            // re-arm toward a farther post
  assert.notStrictEqual(D.summon, st.pos[1].y * n + st.pos[1].x);
  D.gazePrev = true; D.matePrev = { ...st.pos[1] };
  M.tick(P, { mvKey: 'stay' });
  assert.strictEqual(D.mateCaught, 1, 'the doll does not care why he walked');
  assert.strictEqual(D.mateStun, E.PARK_STATUE_STUN);
  const stuck = { ...st.pos[1] };
  D.gazePrev = false; D.matePrev = { ...st.pos[1] };
  M.tick(P, { mvKey: 'stay' });                            // stun 2 -> 1: no walking
  assert.deepStrictEqual(st.pos[1], stuck, 'a stunned body does not answer');
});
```

- [ ] **Step 2: 실패 확인**

Run: `TEST_FROM=281 TEST_TO=281 node engine.test.js` (인덱스는 Global Constraints의 awk로 재도출)
Expected: FAIL — `E.parkStatueSummon is not a function`.

- [ ] **Step 3: 구현**

(a) `_parkStatueShadow` 아래에 세 함수 신설:

```js
// _parkStatueSummonDest(st): the one cell a called companion is asked to stand on — the
// walker's forward neighbour toward the doll. Returns the cell key, or -1 when that cell
// cannot hold him (off the board, a wall, or his own body already there). A pure read; the
// command below is its only consumer besides the painter.
function _parkStatueSummonDest(st) {
  const S = st.park && st.park.statue;
  if (!S) return -1;
  const n = st.N, d = _PARK_STATUE_DIRS[S.side];
  const x = st.pos[0].x + d.x, y = st.pos[0].y + d.y;
  if (x < 0 || y < 0 || x >= n || y >= n) return -1;
  const k = y * n + x;
  if (st.wall.has(k)) return -1;
  if (st.pos[1].x === x && st.pos[1].y === y) return -1;   // already standing there
  return k;
}
// parkStatueSummon(P): the HUMAN affordance — ask the nearby companion to come stand in
// front. No persona ever calls this (the oracle's legal set is untouched) and it spends no
// turn and no beat: it only ARMS the walk. The companion answers one cell per beat through
// the module's own tick, under the same gaze law as everybody else — calling him during a
// looking span is how he gets sent back, and that timing is the player's to judge.
function parkStatueSummon(P) {
  const st = P.st, D = st.park.dyn && st.park.dyn.statue;
  if (!st.park.statue || !D || P.over) return false;
  if (D.mateStun > 0) return false;                        // a stunned body cannot be asked
  if (_parkStatueNear(st) > 2) return false;               // the ask needs a nearby voice
  const dest = _parkStatueSummonDest(st);
  if (dest < 0) return false;
  D.summon = dest;
  st.fx.push({ k: 'called', x: st.pos[1].x, y: st.pos[1].y });
  return true;
}
// _parkStatueSummonStep(st): one cell of the answered call — BFS over non-wall ground with
// the walker's own cell excluded (he is a body, not a doorway). Moves the companion and his
// facing; a no-path beat is simply a held beat (stuck is not arrived — the shipped planner's
// law, restated here because this walk bypasses that planner on purpose).
function _parkStatueSummonStep(st) {
  const n = st.N, D = st.park.dyn.statue;
  const src = st.pos[1].y * n + st.pos[1].x, dk = D.summon;
  if (src === dk) return;
  const me = st.pos[0].y * n + st.pos[0].x;
  const dist = new Array(n * n).fill(Infinity), parent = new Array(n * n).fill(-1);
  dist[src] = 0;
  const q = [src];
  for (let h = 0; h < q.length; h++) {
    const kk = q[h], x = kk % n, y = (kk / n) | 0;
    for (const dd of DIRS) {
      const nx = x + dd.x, ny = y + dd.y;
      if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
      const nk = ny * n + nx;
      if (st.wall.has(nk) || nk === me) continue;
      if (dist[nk] > dist[kk] + 1) { dist[nk] = dist[kk] + 1; parent[nk] = kk; q.push(nk); }
    }
  }
  if (!isFinite(dist[dk])) return;
  let cur = dk;
  while (parent[cur] !== src) cur = parent[cur];
  st.facing[1] = { dx: Math.sign((cur % n) - st.pos[1].x), dy: Math.sign(((cur / n) | 0) - st.pos[1].y) };
  st.pos[1] = { x: cur % n, y: (cur / n) | 0 };
}
```

(b) `legalMask`(13845–13851) — `if (D.mateStun > 0) return true;` 줄 아래에 추가:

```js
    if (D.summon != null) return true;                     // a called companion answers only the call
```

(c) `tick`(13873) — `if (D.mateStun > 0) D.mateStun--;` 줄 아래에 추가:

```js
    // THE ANSWERED CALL walks here, one cell per beat, and ONLY here — his own planner is
    // masked for the whole life of the call (legalMask above), so this is his single mover
    // and the two can never both move him on one beat. A stunned body does not answer. The
    // judge block below still sees the step, which is the whole point: a call answered while
    // it looks is a mate sent back, and that timing is the caller's to own.
    if (D.summon != null && D.mateStun === 0) _parkStatueSummonStep(st);
```

(d) export 블록에 추가:

```js
  _parkStatueSummonDest, // y29
  parkStatueSummon, // y29
  _parkStatueSummonStep, // y29
```

- [ ] **Step 4: 통과 + 회귀 + C11 확인**

Run: `TEST_FROM=275 TEST_TO=281 node engine.test.js` → SHADOW/SUMMON 포함 PASS (ADMITS 제외 — Task 4).
Run: `TEST_FROM=1 TEST_TO=1 node engine.test.js` → C11 PASS.

- [ ] **Step 5: Commit**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): y29 summon command — the callable shield walks under the same gaze law"
```

---

### Task 4: admission 재측정 (seeds 1..40) + 시그니처 판정

**Files:**
- Modify (필요시): `engine.js` — y29 모듈 내부 상수/기하만
- Test: `engine.test.js` — Y29-STATUE-ADMITS (#279)

**Interfaces:**
- Consumes: Task 1–3 전부.
- Produces: 승인된 admission 수치(보고서에 기록). 이후 태스크는 이 수치를 전제하지 않는다(렌더·입력은 admission과 독립).

- [ ] **Step 1: ADMITS 게이트 실행 및 수치 기록**

Run: `TEST_FROM=279 TEST_TO=279 node engine.test.js`
Expected: `[Y29-STATUE-ADMITS] admitted X/40 cells (seeds 1..40) · rejects {...}` 로그. 바는 `X >= 1`.
기록: X/40, whys 델타 히스토그램(complete/dead/matelost/sig/nocn/norec) — 단위·시드 범위 포함해 최종 보고에 옮긴다. (개편 전 기준선은 git stash 없이 `git show HEAD~3:engine.js` 임시 파일 실행으로 재도출하지 말 것 — 직전 커밋들이 이미 개편본이다. 기준선 수치는 마지막 pre-Task1 커밋에서: `git show <pre-task1-sha>:engine.js > /tmp/eng-base.js` 후 동일 스윕.)

- [ ] **Step 2: 실패(X=0) 또는 급락 시 — 원인 분석 먼저**

whys 최빈 사유별 진단 순서 (게이트 공허성 규율: 튜닝 전에 "왜 그 관측이 사라졌는가"를 적는다):
- `sig` 급증: goal 페르소나 caught<1 (9걸음 대시가 gaze를 안 건넘) → `PARK_STATUE_SING`/`GAZE`는 건드리지 말고 finish를 `A(5,0)`→spawn `A(-5, sp)`로 늘려 스팬 교차를 복구하는 쪽을 먼저 검토.
- `nocn` 급증: C–N 장면 미조성 (mate lane과 새 동선이 안 만남) → `PARK_STATUE_LEAD` 유지, station/mateGem의 fwd 좌표(−3/+1)를 walker 동선 쪽으로 1칸 조정 검토.
- `matelost`/`dead`: care 플레이아웃 사망 — 조정 후 재스윕.
어느 경우든 조정 1회당 재스윕 결과를 수치로 기록.

- [ ] **Step 3: Y29 전 게이트 그린 확인**

Run: `TEST_FROM=275 TEST_TO=281 node engine.test.js`
Expected: 7건 전부 PASS.

- [ ] **Step 4: Commit**

```bash
git add engine.js engine.test.js
git commit -m "measure(park): y29 admission re-sweep after arrival goal (seeds 1..40, whys delta recorded)"
```

---

### Task 5: app.js 렌더 — 결승 마크 · 그림자(모든 뷰) · 글로우/포스트 링(live 전용)

**Files:**
- Modify: `app.js` — token forEach(~4404), `_paintParkStatue` 끝부분(5217–5333), 5334 뒤 POST painter 신설

**Interfaces:**
- Consumes: `E._parkStatueShadow`, `E._parkStatueGazing`, `E._parkStatueSummonDest`, `park.statue.{finishTi, finishKey}`, `dyn.statue.{summon, mateStun}`.
- Produces: 시각 레이어만 — 뒤 태스크 의존 없음.

- [ ] **Step 1: finish 토큰의 보석 렌더 skip**

`app.js` drawParkBoard의 `st.tokens.forEach((t, ti) => {` (약 4404행) 첫 줄에 추가:

```js
    // y29: the finish cell wears the arrival mark (statue painter), never a gem body —
    // a coin on the finish line would claim the old goal grammar this module left behind.
    if (st.park.statue && st.park.statue.finishTi === ti) return;
```

- [ ] **Step 2: `_paintParkStatue` 끝에 결승 마크 + 그림자 추가**

`_paintParkStatue` 본문 마지막(5333 부근, 함수 닫기 직전)에 추가 — `n`, `S`, `st`, `x0`, `y0`, `cell`은 기존 스코프(5218) 재사용:

```js
  // ---- ARRIVAL MARK (all views): the finish cell as a drawn goal square on the ground —
  // terrain layer, so the walker WALKS ONTO it. The token painter skips this token, so this
  // is the cell's only face. ZERO-TEXT.
  {
    const fk2 = S.finishKey, fxp = x0 + (fk2 % n) * cell, fyp = y0 + ((fk2 / n) | 0) * cell;
    bx.save();
    bx.strokeStyle = _alpha('#ffd54a', 0.9);
    bx.lineWidth = Math.max(2, cell * 0.08);
    bx.strokeRect(fxp + cell * 0.18, fyp + cell * 0.18, cell * 0.64, cell * 0.64);
    bx.fillStyle = _alpha('#ffd54a', 0.22);
    bx.fillRect(fxp + cell * 0.30, fyp + cell * 0.30, cell * 0.40, cell * 0.40);
    bx.restore();
  }
  // ---- THE SHADOW (all views — it is a RULE, unlike y24's dark, which is a veil for the
  // human alone): the file behind the companion's body. Bold while the doll looks; a faint
  // promise during the song, so the shelter can be planned for rather than discovered.
  {
    const gz = E._parkStatueGazing(st);
    bx.save();
    bx.fillStyle = gz ? 'rgba(8,10,18,0.42)' : 'rgba(8,10,18,0.14)';
    for (let k = 0; k < n * n; k++) {
      if (!E._parkStatueShadow(st, k)) continue;
      bx.fillRect(x0 + (k % n) * cell, y0 + ((k / n) | 0) * cell, cell + 0.5, cell + 0.5);
    }
    bx.restore();
  }
```

- [ ] **Step 3: POST painter 신설 (글로우 + 소환 목적지 링, live 전용)**

`PARK_FIELD_RENDER.statue = _paintParkStatue;`(5334) 바로 아래에 추가:

```js
// y29 THE GLOW AND THE POST (live play only): an affordance, not a rule — the demo, the
// readout and the hub thumbnail never advertise a button the oracle does not have (the y24
// dark's audience discipline, reused for input instead of light). Drawn on the POST seam so
// the halo rides OVER the companion's body.
function _paintParkStatueLive(st, x0, y0, cell) {
  if (G.parkView !== 'play') return;
  const park = st.park, S = park.statue, D = park.dyn && park.dyn.statue;
  if (!S || !D) return;
  const n = st.N;
  const near = Math.max(Math.abs(st.pos[0].x - st.pos[1].x), Math.abs(st.pos[0].y - st.pos[1].y));
  const dest = E._parkStatueSummonDest(st);
  if (D.mateStun === 0 && near <= 2 && dest >= 0) {
    const pulse = 0.55 + 0.30 * Math.sin(Date.now() / 220);
    bx.save();
    bx.strokeStyle = _alpha('#7fd7ff', pulse);
    bx.lineWidth = Math.max(2, cell * 0.10);
    bx.beginPath();
    bx.arc(x0 + (st.pos[1].x + 0.5) * cell, y0 + (st.pos[1].y + 0.5) * cell, cell * 0.55, 0, Math.PI * 2);
    bx.stroke();
    bx.restore();
  }
  if (D.summon != null) {
    const sx = D.summon % n, sy = (D.summon / n) | 0;
    bx.save();
    bx.strokeStyle = _alpha('#7fd7ff', 0.5);
    bx.setLineDash([4, 3]);
    bx.strokeRect(x0 + sx * cell + 2, y0 + sy * cell + 2, cell - 4, cell - 4);
    bx.restore();
  }
}
PARK_FIELD_RENDER_POST.statue = _paintParkStatueLive;   // the post seam's SECOND client
```

- [ ] **Step 4: 시각 확인 (캡처 레시피)**

메모리의 캡처 레시피(`__PARK_CAPTURE__` + `_frozen`)로 y29 라이브 보드를 띄워 프레임 고정 후 확인 — Playwright로 `index.html` 로드, 허브에서 y29 타일 진입:
- [ ] song 프레임: 옅은 그림자 예고 + 결승 사각 + (근접 시) 글로우 링
- [ ] gaze 프레임: 진한 그림자
- [ ] 소환 armed: 목적지 점선 링
- [ ] 결승 셀에 보석이 그려지지 않음
- [ ] 허브 썸네일/데모 뷰: 그림자·결승은 보이고 글로우는 안 보임
문제 발견 시 색/알파만 조정(형태 로직은 게이트가 없다 — 눈으로 판정하고 캡처를 보고에 첨부).

- [ ] **Step 5: Commit**

```bash
git add app.js
git commit -m "feat(park): y29 render — arrival mark + rule shadow (all views), glow/post ring (live only)"
```

---

### Task 6: app.js 입력 — 동료 셀 클릭 → 소환

**Files:**
- Modify: `app.js` — board click 핸들러의 park game 분기 (9990–9999)

**Interfaces:**
- Consumes: `E.parkStatueSummon(P)` (Task 3).
- Produces: 없음 (말단 UX).

- [ ] **Step 1: 클릭 라우팅 추가**

`app.js` 9995행 `const ddx = px - st.pos[0].x, ddy = py - st.pos[0].y;` 바로 **위**에 추가:

```js
      // y29 SUMMON: a click on the companion's OWN cell is the call — routed before the
      // adjacent-move read so the two can never collide on his cell (walking onto him was
      // input noise anyway). No turn is spent; the engine command validates reach, stun and
      // the destination itself, and a refused call is simply inert.
      if (st.park.statue && px === st.pos[1].x && py === st.pos[1].y) {
        const PP = run.park.task ? run.park.task.game.P : run.park.game.P;
        if (E.parkStatueSummon(PP)) draw();
        return;
      }
```

- [ ] **Step 2: 수동 확인 (Task 5 캡처 세션 재사용)**

- [ ] 근접(≤2)에서 동료 클릭 → 목적지 링 armed, 다음 이동부터 동료가 한 칸씩 걸어옴
- [ ] 원거리에서 동료 클릭 → 무반응 (콘솔 에러 없음)
- [ ] 동료가 포스트 도착 후 walker 이동 → 동료는 홀드, 그림자가 walker 열을 따라오지 않음(재소환 필요함이 눈에 읽힘)
- [ ] gaze 직전 소환 → 동료가 걸리고 스턴되는 장면 확인 (`sent` fx)

- [ ] **Step 3: Commit**

```bash
git add app.js
git commit -m "feat(park): y29 click-to-summon routing — companion cell click calls the shield"
```

---

### Task 7: 전체 검증 — full suite(background) · 크로싱/캠페인 델타 · 튜토리얼

**Files:**
- Modify: `tutorial/` §06 y29 문단 (로컬 전용, 커밋 대상 아님 — gitignore)
- 실행만: `engine.test.js` 전체

**Interfaces:**
- Consumes: Task 1–6 전부.

- [ ] **Step 1: full suite background 실행**

Run (background): `node engine.test.js > "$SCRATCHPAD/y29-full-suite.log" 2>&1` (~28분 실측 — foreground 완주 불가, 로그 감시로 확인)
Expected: 로그 끝 `ALL PASS <total>`. FAIL 시 해당 테스트명·인덱스 기록 후 해당 태스크로 회귀.

- [ ] **Step 2: 크로싱·캠페인 층 델타 기록**

full suite 로그에서 다음을 추출해 개편 전 수치(pre-Task1 커밋의 suite 로그 또는 `git show <pre-task1-sha>` 임시 실행)와 델타로 보고:
- y29 크로싱 쌍 바(`_parkYNNRecovers` 관련 로그 라인) — 결합 바(recovery ∧ mimic0)의 수치 변화. mimic 구조 문제는 이번 범위 밖이므로 "악화되지 않음"만 바로 삼는다.
- CAMP-CROSS-SWEEP 카운터 — 델타로 단언 (park 변경은 campaign 층도 직접 잰다).

- [ ] **Step 3: 튜토리얼 §06 y29 문단 갱신**

`tutorial/` §06의 y29 소개를 새 규칙으로 갱신 (차분한 존댓말, 12살 눈높이, 핵심 용어 원어): 골 = 결승 칸 도착, 동료 뒤 그림자 = 술래가 못 보는 안전 지대, 근처에서 동료를 누르면 앞으로 불러 방패 세우기. 커밋하지 않는다(로컬 전용).

- [ ] **Step 4: 최종 보고**

한국어로: 변경 요약, admission X/40(whys 델타, seeds 1..40), 크로싱/캠페인 델타, full suite 결과, 캡처 이미지 경로. 모든 수치에 단위·시드 범위.

---

## Self-Review 결과 (작성 시 수행)

- **Spec coverage**: D1(도착 골)→Task 1, D2(그림자)→Task 2·5, D3(글로우/소환)→Task 3·5·6, §3(측정)→Task 4·7, 튜토리얼→Task 7. 스펙의 "구현 시 결정" 2건은 본 계획에서 확정: mate 이동 seam = 모듈 tick 직접 걸음 + legalMask 동결; finish 렌더 = token painter skip + statue 터레인 마크.
- **Placeholder**: 없음 (Task 4 Step 2는 조건부 진단 절차 — 수행 내용이 명시됨).
- **Type consistency**: `finishTi`/`finishKey`/`summon`/`shadowed`/`parkStatueSummon`/`_parkStatueSummonDest`/`_parkStatueShadow` 명칭 태스크 간 일치 확인.
- **주의 승계**: 기존 HOOKS/STEP 게이트는 mate lane(lat +2)과 walker 파일(lat −1/0)이 분리되어 그림자 간섭이 없다 — STEP 게이트가 그림자로 우연히 깨지면 walker 시작 파일을 명시 고정하는 계약으로 수정(Task 1 Step 5에 원인 기록 지침).
