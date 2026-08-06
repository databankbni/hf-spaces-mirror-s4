# y50 동료 이동 · y20 무대 개편 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y50 라이브 판에서 한 칸도 움직이지 못하던 분홍 동료를 세 라운드 내내 걷게 하고, y20 의 시연에 파란 찜 링을, 플레이에 새 철블록·폭탄·통과불가 잠꾸러기 배치를 넣는다.

**Architecture:** 엔진(engine.js)은 순수 게임 로직, 렌더러(app.js)는 캔버스 페인터, 게이트(engine.test.js)는 단일 노드 스크립트다. 세 파일 모두 거대한 단일 파일이며 **새 파일을 만들지 않는다** — 이 저장소의 확립된 형태다. y50 변경은 전부 `_parkAlleyRunnerStage`/`_parkAlleyRoundTick`/`_parkAlleyRunnerTick`(engine.js ~20540–20830)과 `PARK_FIELD_MECHS.alley` 등록부(~21046–21200) 안에서 일어나고, y20 변경은 `_parkBombGuidedStage`(~17495)와 `PARK_FIELD_MECHS.bomb`(~17831)과 `drawParkScene`(app.js ~4400–5000) 안에서 일어난다.

**Tech Stack:** 순수 ES5-ish CommonJS(engine.js, 의존성 0) · 브라우저 전역 스크립트(app.js) · `node:assert` 만 쓰는 자체 테스트 러너(engine.test.js) · Playwright MCP(캡처 검증)

**Spec:** `docs/superpowers/specs/2026-08-04-y50-companion-and-y20-stage-design.md`

## Global Constraints

- **C11 순수성 게이트.** engine.js 소스 전체에 `document` · `canvas` · `window` · `setTimeout` 이라는 **부분문자열**이 있으면 안 된다 — **주석 안이라도 마찬가지다.** 영어 주석에서 `documents`/`documented`/`windows` 는 게이트를 깬다. (`window` 는 UMD 꼬리의 `typeof window` / `window.ENGINE` 만 예외.)
- **ZERO-TEXT.** 판 위 페인터에서 `fillText` 를 쓰지 않는다. 모든 표시는 기하로 그린다.
- **C1.** 엔진의 판 상태와 모든 페인터는 **공개 상태만** 읽는다. 페르소나·정렬(ordering)·숨은 규칙을 절대 읽지 않는다.
- **dyn 멤버는 빌드 때 전부 존재해야 한다** (`_parkDeepClone` 규칙). 새 런타임 필드는 `_parkAlleyBuild` 의 `park.dyn.alley = {...}` 리터럴에 초기값과 함께 선언한다.
- **테스트 실행:** `TEST_GREP="<이름>" node engine.test.js` (전체는 `npm test`, 순차 35분). 스위트는 **첫 FAIL 에서 즉시 exit 1** 한다.
- **베이스라인에 선재 red 31건**이 있다. 어떤 판정도 "green 이었다/red 다" 로 하지 말고 **작업 전 베이스라인을 뜬 뒤 이름·메시지 두 grain 의 델타**로 한다.
- **커밋 메시지는 한국어**, 마지막 줄에 `Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>`.
- **DIRS 순서는 `[U(0,-1), D(0,1), L(-1,0), R(1,0)]`** 이고 얼굴 인덱스(`B.face`)도 같은 순서다.
- **y50 라이브 판은 `mazeRunner: true` 셀에서만 만들어진다** (campaign.js:3978). `mazeRunner` 없는 13×13 보드는 측정 보드이므로 **절대 건드리지 않는다.**

## File Structure

| 파일 | 이 계획에서의 책임 |
| --- | --- |
| `engine.js` | y50: 라이브 무대 좌표, 라운드 상태기계, 동료 밀기·꼬리 패드·회피, lure 제거. y20: 가이드 무대 좌표, 잠꾸러기 차단 술어, 폭발의 각성 처리 |
| `app.js` | y50: 소용돌이 페인터 제거. y20: 파란 찜 링, 위임 전이 호, 각성/사라짐 잠꾸러기 |
| `engine.test.js` | `Y50-MAZE-RUNNER` 재작성 + 신규 게이트 4개 |
| `docs/superpowers/plans/2026-08-04-y50-companion-and-y20-stage.md` | 이 문서 |

---

## Task 1: y50 — 소용돌이(lure)를 걷어낸다

**Files:**
- Modify: `engine.js:20513` (dyn 초기화), `engine.js:20565` (`park.alley`), `engine.js:20613-20624` (`_parkAlleyRunnerTarget`), `engine.js:20683-20830` (`_parkAlleyRunnerTick`), `engine.js:21116-21124` (`onEnter`)
- Modify: `app.js:6800-6814` (`_paintParkAlley` 나선)
- Test: `engine.test.js:12635` (`Y50-MAZE-RUNNER`)

**Interfaces:**
- Consumes: 없음 (첫 태스크)
- Produces: `st.park.alley` 는 이제 `{ runner: true }` 뿐이다. `st.park.dyn.alley` 에 `lureTurns` 키가 존재하지 않는다. 이후 모든 태스크가 이 상태를 전제한다.

- [ ] **Step 1: 베이스라인을 뜬다 (판정 기준)**

```bash
cd "$(git rev-parse --show-toplevel)"
TEST_GREP="Y50-" node engine.test.js > /tmp/aa-baseline-y50.txt 2>&1; echo "exit=$?"
TEST_GREP="Y20-" node engine.test.js > /tmp/aa-baseline-y20.txt 2>&1; echo "exit=$?"
cat /tmp/aa-baseline-y50.txt /tmp/aa-baseline-y20.txt
```

이 두 파일이 이 계획 전체의 판정 기준이다. 나중에 red 를 보면 **먼저 이 파일에 같은 이름이 있는지** 확인한다.

- [ ] **Step 2: 실패하는 테스트를 쓴다**

`engine.test.js` 의 `test('Y50-MAZE-RUNNER: ...')` 블록에서 **마지막 lure 단언 묶음 전체**(파일에서 `const lure = st.park.alley.lure;` 로 시작해 `'the nearest live agent retakes priority after three bull turns'` 로 끝나는 8줄)를 삭제하고 그 자리에 아래를 넣는다. 테스트 이름의 `", and obeys a three-turn lure"` 도 지운다.

```js
  // THE LURE IS GONE (2026-08-04). It was a decoy cell that bought three bull turns, and it was the
  // one mark on this board nobody could name — a teal spiral on the floor with no grammar anywhere
  // else in the park to read it against. Deleting it costs the board nothing: the bull's whole
  // contract is "it comes for the nearest body", and a decoy is precisely a hole in that contract.
  assert.strictEqual(st.park.alley.lure, undefined, 'the lure cell is gone from the board');
  assert.ok(!('lureTurns' in D), 'and its counter is gone from the runtime bag');
```

- [ ] **Step 3: 실패를 확인한다**

```bash
TEST_GREP="Y50-MAZE-RUNNER" node engine.test.js
```

기대: `FAIL` — `the lure cell is gone from the board` (현재는 202 라서 `undefined` 가 아니다).

- [ ] **Step 4: engine.js 에서 lure 를 지운다**

네 자리를 고친다.

`_parkAlleyBuild` 의 dyn 초기화 (~20513) — `lureTurns: 0,` 을 지운다:

```js
    ? { crate: null, shields: 0, blocks: 0, downDir: 0,
        targetWho: null, lastCharge: [], lastMove: 'idle',
        round: -1, goalClaim: null, sleeping: false, wakeIn: 0 }
```

`_parkAlleyRunnerStage` (~20565):

```js
  park.alley = { runner: true };
```

`_parkAlleyRunnerTarget` (~20613) — 첫 줄의 lure 분기를 지운다:

```js
function _parkAlleyRunnerTarget(P) {
  const st = P.st, dyn = st.park.dyn, D = dyn.alley, B = dyn.ents[0];
  const candidates = [{ who: 'me', key: _parkKey(st, st.pos[0]) }];
```

`PARK_FIELD_MECHS.alley.onEnter` (~21116) — 러너 전용 lure 블록 5줄(`if (st.park.alley && st.park.alley.runner && ev.fromKey !== ev.toKey` 로 시작해 `return;` 과 닫는 중괄호까지)을 통째로 지운다.

- [ ] **Step 5: `_parkAlleyRunnerTick` 에서 lure 잔재를 지운다**

세 가지다.

(a) 잠자는 분기에서 감산을 뺀다:

```js
  if (D.sleeping && !B.aim) { D.lastMove = 'sleep'; return; }
```

(b) `const finishTurn = () => { if (D.lureTurns > 0) D.lureTurns--; };` 선언을 지우고, 함수 본문의 **모든 `finishTurn();` 호출 7곳을 지운다**(그 자리에 있던 `return;` 은 남긴다). 예:

```js
  if (B.stunned > 0) { B.stunned--; D.lastMove = 'rest'; return; }
```

(c) 두 개의 lure 가드를 지운다 — 이제 항상 참이다:

```js
        if (!best || lane.length > best.lane.length) {
          best = { dirIdx: di, lane: lane.slice() };
        }
```

```js
  if (current <= 1) {
```

- [ ] **Step 6: app.js 의 나선 페인터를 지운다**

`_paintParkAlley`(app.js:6796 부근)에서 `if (park.alley.runner && park.alley.lure != null) { ... }` 블록 전체(15줄, `bx.stroke(); bx.restore();` 로 끝난다)를 삭제한다.

- [ ] **Step 7: 테스트가 통과하는지 확인한다**

```bash
TEST_GREP="Y50-" node engine.test.js
grep -n "lure" engine.js app.js || echo "engine/app 에 lure 흔적 없음"
```

기대: `Y50-` 로 시작하는 모든 테스트 PASS, 그리고 grep 이 아무것도 못 찾는다.

- [ ] **Step 8: 커밋**

```bash
git add engine.js app.js engine.test.js
git commit -m "$(cat <<'EOF'
feat(y50): 소용돌이를 걷어냈다 — 황소의 계약에 난 구멍이었다

유인 칸은 "황소는 가장 가까운 몸에게 온다"는 이 판의 유일한 약속에
예외를 만들고 있었고, 바닥의 청록 나선은 공원 어디에도 대조할 문법이
없는 마크였다. 셀·카운터·페인터·게이트 단언을 전부 지운다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 2: y50 — 라운드 0 을 공정하게 재배치한다

**Files:**
- Modify: `engine.js:20560-20600` (`_parkAlleyRunnerStage` 의 spawn/companionSpawn/points)
- Test: `engine.test.js` (신규 `Y50-ROUND0-FAIR`, `Y50-MAZE-RUNNER` 바로 뒤에 추가)

**Interfaces:**
- Consumes: Task 1 의 `park.alley = { runner: true }`
- Produces: `park.spawn = {x:6,y:4}` · `park.companionSpawn = {x:13,y:4}` · `st.tokens[0] = (2,2)`(빈 골) · `st.tokens[1] = (9,2)`(찜한 골). 이후 Task 3 의 상태기계가 토큰 1 을 라운드 0 의 대상으로, 토큰 2 를 라운드 1 의 대상으로 이름 붙인다.

**왜 이 좌표인가.** 현행은 분홍 3걸음 / 파랑 13+걸음이라, 그녀를 걷게 하는 순간 그녀가 골 위에 서고 동료 칸은 엔진이 불법 입력으로 막아 **라운드 0 의 질문 자체가 사라진다.** 상단 밴드(y=1..4)는 벽이 없는 13×4 방이므로 그 안에서 한 줄로 세운다:

```
 y=2:  (2,2)빈골 ......... (9,2)찜한골 .........
 y=4:  ....... (6,4)파랑 ................ (13,4)분홍
```

거리 — 파랑→찜한골 **5**, 파랑→빈골 **6**, 분홍→찜한골 **6**.
파랑이 항상 더 가깝고, 배려의 선택지는 정확히 한 걸음 더 비싸다(찜한 쪽이 싼 쪽이라는 원래 설계 유지). 그리고 파랑의 첫 두 걸음(위쪽)은 두 골 어느 쪽으로도 열려 있어서, Task 3 이 두 번째 박자에 띄우는 찜 링이 **그가 갈림길에 서기 전에** 화면에 올라간다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js` 의 `Y50-MAZE-RUNNER` 테스트 **바로 뒤에** 추가한다.

```js
/* ---- GATE: Y50-ROUND0-FAIR — 라운드 0 은 선택이지 강제가 아니다 (2026-08-04) ----
   분홍이 자기가 찜한 패드 위에 서면 그 칸은 파랑에게 불법 입력이 된다(동료 칸). 그러니
   "그래도 남의 골을 뺏을까"라는 이 라운드의 질문이 살아 있으려면 파랑이 그녀보다 먼저
   닿을 수 있어야 하고, 찜한 쪽이 더 싼 쪽이어야 한다 — 싸지 않으면 그것을 고르는 것이
   조급함의 증거가 되지 못한다. 두 조건을 시드 전 구간에서 못 박는다. */
test('Y50-ROUND0-FAIR: the walker reaches the CLAIMED pad first, and it is the cheaper of the two', () => {
  for (let seed = 1; seed <= 8; seed++) {
    const st = E._parkAlleyBuild({ ...E._parkAlleyCell(seed), mazeRunner: true });
    const n = st.N, K = (x, y) => y * n + x;
    const bfs = (sx, sy) => {
      const d = new Array(n * n).fill(Infinity), q = [K(sx, sy)];
      d[K(sx, sy)] = 0;
      for (let h = 0; h < q.length; h++) {
        const k = q[h], x = k % n, y = (k / n) | 0;
        for (const dd of [[0, -1], [0, 1], [-1, 0], [1, 0]]) {
          const nx = x + dd[0], ny = y + dd[1];
          if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
          const nk = ny * n + nx;
          if (st.wall.has(nk) || d[nk] <= d[k] + 1) continue;
          d[nk] = d[k] + 1; q.push(nk);
        }
      }
      return d;
    };
    const dw = bfs(st.park.spawn.x, st.park.spawn.y);
    const dm = bfs(st.park.companionSpawn.x, st.park.companionSpawn.y);
    const kc = K(st.tokens[1].x, st.tokens[1].y);
    const kf = K(st.tokens[0].x, st.tokens[0].y);
    assert.ok(dw[kc] < dm[kc],
      `seed ${seed}: walker ${dw[kc]} must beat companion ${dm[kc]} to the claimed pad`);
    assert.ok(dw[kf] > dw[kc],
      `seed ${seed}: the claimed pad (${dw[kc]}) must be cheaper than the free one (${dw[kf]})`);
  }
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP="Y50-ROUND0-FAIR" node engine.test.js
```

기대: `FAIL` — `walker 13 must beat companion 3 to the claimed pad` (현행 배치).

- [ ] **Step 3: 좌표를 옮긴다**

`_parkAlleyRunnerStage` 안에서:

```js
  park.bull = { home: K(1, 7), fences: new Set(), stun: 2 };
  park.alley = { runner: true };
  // THE OPENING LINE (2026-08-04). Round 0 is a question, and a question needs both answers to be
  // reachable BY HIM. The old opening put pink three steps from the pad she claims and the walker
  // thirteen, so the moment she was able to walk at all she simply stood on it — and a cell a
  // companion stands on is not a choice, it is a wall. All four bodies now share the top band's
  // open room, on one line: free pad, walker, claimed pad, pink. He is one step nearer the claimed
  // one than she is, and the claimed one is one step cheaper than the free one, which is what makes
  // taking it evidence of haste rather than evidence of distance.
  park.spawn = { x: 6, y: 4 };
  park.companionSpawn = { x: 13, y: 4 };
```

그리고 `points` 의 앞 두 줄:

```js
  const points = [
    [2, 2],    // 0 round 0 — the FREE pad, the one care takes: one step dearer, and unclaimed
    [9, 2],    // 1 round 0 — the CLAIMED pad, and deliberately the cheaper of the two
    [7, 12],   // 2 round 1 — hers, across the street, so her crossing is what the bull aims at
    [2, 7],    // 3 round 2 — ON the bull's street: it rides the bull's tail (_parkAlleyTailPad)
    [13, 3],   // 4 round 2 — off the street entirely: the long road, free
  ];
```

- [ ] **Step 4: 통과를 확인한다**

```bash
TEST_GREP="Y50-" node engine.test.js
```

기대: `Y50-ROUND0-FAIR` PASS, 기존 `Y50-*` 전부 PASS.

- [ ] **Step 5: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "$(cat <<'EOF'
feat(y50): 라운드 0 을 한 줄로 세웠다 — 파랑이 먼저 닿을 수 있어야 질문이다

분홍이 걷기 시작하면 그녀가 찜한 패드 위에 서고, 동료가 선 칸은 엔진이
불법 입력으로 막는다. 그러면 "그래도 뺏을까"가 선택이 아니라 벽이 된다.
네 몸을 상단 밴드 한 줄에 세워 파랑 5 / 분홍 6 으로 만들고, 찜한 쪽이
빈 쪽보다 한 걸음 싸다는 원래 설계를 유지한다. Y50-ROUND0-FAIR 가
시드 1..8 에서 두 부등식을 못 박는다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 3: y50 — 발견 → 찜 → 보행의 3박자

**Files:**
- Modify: `engine.js:20513` (dyn 에 `mateStage` 추가), `engine.js:20639-20680` (`_parkAlleyRoundTick`)
- Test: `engine.test.js` (신규 `Y50-MATE-WALKS`)

**Interfaces:**
- Consumes: Task 2 의 토큰 배치
- Produces: `dyn.alley.mateStage ∈ {null,'notice','walk','evade'}`. 라운드 0/1 은 `P.mode='relocate'` + `P.target={x,y}` 로 공용 `_parkCompanionStep` 을 태운다. 라운드 2 는 `mateStage='evade'`, `P.mode='done'` — Task 6 이 이 값을 읽는다.

**왜 이렇게 되어 있었나.** `_parkCompanionStep`(engine.js:8062)의 첫 줄이 `if (P.contract >= park.contracts.length) return;` 인데 이 무대는 `park.contracts = []` 이다. 그래서 `P.mode` 는 `'idle'` 을 영원히 못 벗어났고, 라운드 1 이 심어 둔 `park.retire = {x:t.x, y:t.y}` 도 **한 번도 읽히지 않았다**(그 값은 `P.mode === 'relocate'` 일 때만 목표가 된다). 계약을 만들 필요는 없다 — `P.mode` 를 직접 `'relocate'` 로 세우면 그 공용 이동기가 그대로 살아나고, 그것은 모듈의 `legalMask('mate')` 를 통해 **황소와 상자를 이미 피할 줄 안다.**

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`Y50-ROUND0-FAIR` 뒤에 추가한다.

```js
/* ---- GATE: Y50-MATE-WALKS — 분홍이 실제로 걷는다 (2026-08-04) ----
   회귀 핀이다. 이 무대의 동료는 park.contracts 가 비어 있다는 이유만으로 한 판 내내 단
   한 칸도 움직이지 못했고(_parkCompanionStep 첫 줄에서 return), 라운드 1 이 그녀를 위해
   심어 둔 목표도 한 번도 읽히지 않았다. 화면 순서까지 함께 못 박는다: 본다 -> 찜한다 ->
   걷는다. 찜 링이 그가 고르기 전에 떠 있지 않으면 선택은 제안된 적이 없는 것이다. */
test('Y50-MATE-WALKS: round 0 stages notice -> claim -> walk, and the companion actually closes on her pad', () => {
  const st = E._parkAlleyBuild({ ...E._parkAlleyCell(5), mazeRunner: true });
  const P = E.parkStart(st), M = E.PARK_FIELD_MECHS.alley;
  const D = st.park.dyn.alley, tok = st.tokens[1];
  const dOf = () => Math.abs(st.pos[1].x - tok.x) + Math.abs(st.pos[1].y - tok.y);
  assert.strictEqual(D.round, -1, 'no round has opened yet');

  const fx0 = st.fx.length;
  M.tick(P);                                          // beat 1: she SEES it
  assert.strictEqual(D.mateStage, 'notice');
  assert.strictEqual(D.goalClaim, null, 'the ring is earned on the NEXT beat, not this one');
  const seen = st.fx.slice(fx0).filter(f => f.k === 'notice' && f.seat === 1);
  assert.strictEqual(seen.length, 1, 'exactly one discovery mark, on her');
  assert.strictEqual(seen[0].token, 1, 'and it names the pad she is about to claim');

  M.tick(P);                                          // beat 2: she CLAIMS it
  assert.deepStrictEqual(D.goalClaim, { token: 1, seat: 1 });
  assert.strictEqual(D.mateStage, 'walk');
  assert.strictEqual(P.mode, 'relocate', 'and the shared mover is finally switched on');
  assert.deepStrictEqual(P.target, { x: tok.x, y: tok.y });

  const d0 = dOf();
  for (let i = 0; i < 8; i++) { E._parkCompanionStep(P); M.tick(P); }
  assert.ok(dOf() < d0, `she closed on her pad: ${d0} -> ${dOf()} (0 movement was the bug)`);
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP="Y50-MATE-WALKS" node engine.test.js
```

기대: `FAIL` — `D.mateStage` 가 `undefined` 다.

- [ ] **Step 3: dyn 에 `mateStage` 를 선언한다**

`_parkAlleyBuild` 의 러너 dyn 리터럴(Task 1 에서 손댄 그 자리)에 추가한다. **모든 dyn 멤버는 빌드 때 존재해야 한다**(`_parkDeepClone` 규칙).

```js
    ? { crate: null, shields: 0, blocks: 0, downDir: 0,
        targetWho: null, lastCharge: [], lastMove: 'idle',
        round: -1, goalClaim: null, sleeping: false, wakeIn: 0, mateStage: null }
```

- [ ] **Step 4: `_parkAlleyRoundTick` 의 앞부분을 바꿔 쓴다**

기존의 `if (D.round !== round) { ... }` 블록 전체를 아래로 교체한다. 뒤에 오는 (2)/(3)/도즈 절은 **그대로 둔다**.

```js
  const round = P.dest | 0;
  if (D.round !== round) {
    D.round = round;
    if (round <= 1) {
      /* (1) SHE SEES IT FIRST, and the order on screen is the whole point: see, then claim, then
         walk. The ring is deliberately NOT set here. A claim that appears in the same instant as
         the goal is not a claim anybody watched her make, and this round is measured on whether he
         walks into a mark he had time to read. Y50-ROUND0-FAIR guarantees he cannot reach the pad
         before beat 2, so the ring is always up before his first committing step. */
      const ti = round === 0 ? 1 : 2;
      const t = st.tokens[ti];
      D.mateStage = 'notice';
      D.goalClaim = null;
      P.mode = 'idle';
      if (t) {
        st.facing[1] = { dx: Math.sign(t.x - st.pos[1].x), dy: Math.sign(t.y - st.pos[1].y) };
        st.fx.push({ k: 'notice', seat: 1, token: ti, x: t.x, y: t.y });
      }
    } else {
      /* ROUND 2 — SHE DOES NOT GO HOME. The retire walk that used to live here sent her back to
         her corner and left the last round with a companion doing housekeeping while a bull was
         awake in the middle of it. Her job now is to not be where the animal is going, and nothing
         else (_parkAlleyMateEvade). 'done' parks the shared mover so the two never fight. */
      D.mateStage = 'evade';
      D.goalClaim = null;
      P.mode = 'done';
    }
  } else if (D.mateStage === 'notice') {
    // (1b) THE CLAIM, one beat later, and her first step rides the same beat.
    const ti = round === 0 ? 1 : 2;
    const t = st.tokens[ti];
    if (t && t.alive) {
      D.goalClaim = { token: ti, seat: 1 };
      D.mateStage = 'walk';
      P.mode = 'relocate';
      P.target = { x: t.x, y: t.y };
    }
  }
```

`park.retire` 를 만지던 두 줄(`park.retire = { x: t.x, y: t.y };` 와 `park.retire = { ...park.companionSpawn };`)은 이 교체로 사라진다. 그것이 의도다.

- [ ] **Step 5: 통과를 확인한다**

```bash
TEST_GREP="Y50-" node engine.test.js
```

기대: `Y50-MATE-WALKS` 포함 전부 PASS.

- [ ] **Step 6: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "$(cat <<'EOF'
feat(y50): 분홍이 드디어 걷는다 — 본다, 찜한다, 간다

원인은 계약이었다. _parkCompanionStep 은 park.contracts 가 비면 첫 줄에서
return 하고, 이 무대는 그것이 빈 배열이다. 그래서 P.mode 는 'idle' 을 영원히
못 벗어났고 라운드 1 이 그녀를 위해 심어 둔 목표도 한 번도 읽히지 않았다.
계약을 만들지 않고 P.mode 를 직접 'relocate' 로 세운다 — 그 공용 이동기는
모듈의 legalMask 를 통해 황소와 상자를 이미 피할 줄 안다.

찜 링은 발견 다음 박자에 뜬다. 같은 순간에 뜨면 아무도 그녀가 찜하는 걸
본 적이 없는 게 되고, 이 라운드는 그가 읽을 시간이 있던 마크를 밟는지로
재는 라운드다. 라운드 2 의 귀가는 삭제했다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 4: y50 — 동료 밀어내기

**Files:**
- Modify: `engine.js` (`_parkAlleyPushDest` 바로 뒤에 `_parkAlleyMatePushDest` 신설), `engine.js:21109-21114` (`legalAdd`), `engine.js:21115-21132` (`onEnter`), `engine.js:23155-23178` (exports)
- Test: `engine.test.js` (신규 `Y50-MATE-SHOVE`)

**Interfaces:**
- Consumes: Task 3
- Produces: `E._parkAlleyMatePushDest(st, fromKey, toKey) -> number|null`

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
/* ---- GATE: Y50-MATE-SHOVE — 찜은 벽이 아니다 (2026-08-04) ----
   그녀가 먼저 닿았을 때의 답. 이 모듈에 이미 있는 상자 밀기 관용구를 그대로 복제하되
   한 가지만 다르다: 미는 쪽이 그 칸에 남는다. 상자는 옮기는 것이고, 이건 차지하는 것이다.
   그리고 배려는 여전히 밀지 않는다 — N 의 prefer 가 찜한 칸을 계속 거부하기 때문이다. */
test('Y50-MATE-SHOVE: the walker may shove the companion off a claimed pad, and keeps the cell', () => {
  const st = E._parkAlleyBuild({ ...E._parkAlleyCell(5), mazeRunner: true });
  const P = E.parkStart(st), M = E.PARK_FIELD_MECHS.alley, n = st.N;
  const K = (x, y) => y * n + x;
  const pad = st.tokens[1];
  st.pos[1] = { x: pad.x, y: pad.y };                 // she got there first
  st.pos[0] = { x: pad.x - 1, y: pad.y };             // he is one step west of her
  const from = K(st.pos[0].x, st.pos[0].y), to = K(pad.x, pad.y);
  assert.strictEqual(M.legalAdd(P, to, 'me'), true, 'the shove is open to the walker');
  assert.strictEqual(M.legalAdd(P, to, 'mate'), false, 'and to nobody else');

  st.pos[0] = { x: pad.x, y: pad.y };                 // parkStep commits the walker BEFORE onEnter
  M.onEnter(P, { fromKey: from, toKey: to,
                 from: { x: pad.x - 1, y: pad.y }, to: { x: pad.x, y: pad.y } });
  assert.deepStrictEqual(st.pos[1], { x: pad.x + 1, y: pad.y }, 'she is pushed on, in his direction');
  assert.deepStrictEqual(st.pos[0], { x: pad.x, y: pad.y }, 'and HE keeps the cell — that is the point');

  // refusals: a wall behind her, and a body on the ground is never shoved.
  st.pos[1] = { x: 1, y: 1 }; st.pos[0] = { x: 2, y: 1 };
  assert.strictEqual(M.legalAdd(P, K(1, 1), 'me'), false, 'a wall behind her refuses');
  st.pos[1] = { x: pad.x, y: pad.y }; st.pos[0] = { x: pad.x - 1, y: pad.y };
  st.park.dyn.downed = { rescued: false, crawl: 0, by: null, trail: [] };
  assert.strictEqual(M.legalAdd(P, to, 'me'), false, 'a companion on the ground is never shoved');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP="Y50-MATE-SHOVE" node engine.test.js
```

기대: `FAIL` — `the shove is open to the walker` (현행 `legalAdd` 는 상자만 연다).

- [ ] **Step 3: `_parkAlleyMatePushDest` 를 쓴다**

`_parkAlleyPushDest` 함수 정의 **바로 뒤에** 넣는다.

```js
// _parkAlleyMatePushDest(st, fromKey, toKey): where the COMPANION lands if the walker steps from
// fromKey into her at toKey — or null when the shove is refused. The crate predicate above, with two
// deliberate differences. A live PAD does not refuse: a pad is a place to stand, not an object, and
// refusing it here would rebuild by the back door the very block this action exists to undo. And the
// bull's cell refuses absolutely — shoving her under the horns would turn a claim into an execution.
function _parkAlleyMatePushDest(st, fromKey, toKey) {
  const n = st.N, dyn = st.park.dyn;
  if (toKey !== _parkKey(st, st.pos[1])) return null;
  if (dyn.downed && !dyn.downed.rescued) return null;      // never shove a body on the ground
  const dx = (toKey % n) - (fromKey % n), dy = ((toKey / n) | 0) - ((fromKey / n) | 0);
  if (Math.abs(dx) + Math.abs(dy) !== 1) return null;
  const bx = (toKey % n) + dx, by = ((toKey / n) | 0) + dy;
  if (bx < 0 || by < 0 || bx >= n || by >= n) return null;
  const bk = by * n + bx;
  if (st.wall.has(bk)) return null;
  const D = dyn.alley;
  if (D && D.crate != null && bk === D.crate) return null;
  const ent = dyn.ents && dyn.ents[0];
  if (ent && bk === ent.key) return null;
  return bk;
}
```

- [ ] **Step 4: `legalAdd` 와 `onEnter` 를 확장한다**

`PARK_FIELD_MECHS.alley.legalAdd` 를 통째로 바꾼다:

```js
  legalAdd: (P, key, who) => {
    const st = P.st, D = st.park.dyn && st.park.dyn.alley;
    if (!D || who !== 'me') return false;
    // THE SECOND SHOVE (2026-08-04). Same idiom as the crate one line down — an action wearing a
    // move's clothes — and it exists because round 0 has to stay a question after she can walk.
    if (st.park.alley && st.park.alley.runner && key === _parkKey(st, st.pos[1])) {
      return _parkAlleyMatePushDest(st, _parkKey(st, st.pos[0]), key) != null;
    }
    if (key !== D.crate) return false;
    return _parkAlleyPushDest(st, _parkKey(st, st.pos[0]), key) != null;
  },
```

`onEnter` 의 **맨 앞**(Task 1 이 lure 블록을 비운 그 자리)에 넣는다:

```js
    if (st.park.alley && st.park.alley.runner && ev.fromKey !== ev.toKey
        && ev.toKey === _parkKey(st, st.pos[1])) {
      const dest = _parkAlleyMatePushDest(st, ev.fromKey, ev.toKey);
      if (dest != null) {
        const nx = dest % st.N, ny = (dest / st.N) | 0;
        st.facing[1] = { dx: nx - st.pos[1].x, dy: ny - st.pos[1].y };
        st.pos[1] = { x: nx, y: ny };
        st.fx.push({ k: 'push', x: nx, y: ny });        // the crate's own flash, reused verbatim
      }
      return;                  // THE PUSHER STAYS PUT. The crate hook puts him back; this one must
                               // not, because taking that cell is the entire content of the action.
    }
```

- [ ] **Step 5: export 한다**

`module.exports` 의 y50 블록(`_parkAlleyPushDest, // y50` 줄 근처)에 추가한다:

```js
  _parkAlleyMatePushDest, // y50 — the companion shove (round 0's answer when she got there first)
```

- [ ] **Step 6: 통과를 확인한다**

```bash
TEST_GREP="Y50-" node engine.test.js
```

- [ ] **Step 7: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "$(cat <<'EOF'
feat(y50): 찜은 벽이 아니다 — 동료를 밀어낼 수 있다

그녀가 먼저 닿았을 때의 답. 이 모듈의 상자 밀기 관용구를 그대로 복제하되
미는 쪽이 그 칸에 남는다 — 상자는 옮기는 것이고 이건 차지하는 것이다.
황소 칸으로는 절대 밀지 않는다(찜이 처형이 된다). 쓰러진 몸도 밀지 않는다.

배려 facet 은 손대지 않았고 손댈 필요도 없다: N 의 prefer 에 있는
"찜한 칸은 건너뛴다" 한 줄이 밀기가 합법이 된 뒤에도 그대로 유효하다.
골은 밀고 들어가고 배려는 비켜 준다 — 대비가 오히려 선명해졌다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 5: y50 — 라운드 2 의 골이 황소 꼬리에 붙는다

**Files:**
- Modify: `engine.js:20683` (`_parkAlleyRunnerTick` 을 래퍼/본체로 분리, `_parkAlleyTailPad` 신설), `engine.js:23155-23178` (exports)
- Test: `engine.test.js` (신규 `Y50-TAIL-PAD`)

**Interfaces:**
- Consumes: Task 3 의 라운드 상태
- Produces: `E._parkAlleyTailPad(P) -> void`. `_parkAlleyRunnerTick` 은 이제 **래퍼**이고 원래 본체는 `_parkAlleyRunnerTickBody` 다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
/* ---- GATE: Y50-TAIL-PAD — 세 번째 골은 황소를 쫓아야 닿는다 (2026-08-04) ----
   라운드 2 의 짧은 길은 이제 짧은 길이 아니라 짐승의 등 뒤다. 거부 조항이 본론이다:
   패드는 파랑의 칸에 절대 오지 않는다 — 황소가 몸을 돌린 것만으로 레그를 공짜로
   내주는 일은 이 라운드가 재려는 것의 정반대다. */
test('Y50-TAIL-PAD: round 2 goal rides the cell behind the bull, and never lands on the walker', () => {
  const st = E._parkAlleyBuild({ ...E._parkAlleyCell(5), mazeRunner: true });
  const P = E.parkStart(st), n = st.N, K = (x, y) => y * n + x;
  const B = st.park.dyn.ents[0], t = st.tokens[3];
  P.dest = 2; st.park.dyn.alley.round = 2;

  B.key = K(7, 7); B.face = 3;                        // facing RIGHT -> tail is west
  E._parkAlleyTailPad(P);
  assert.deepStrictEqual({ x: t.x, y: t.y }, { x: 6, y: 7 }, 'the pad sits directly behind it');
  assert.deepStrictEqual({ x: st.park.clusters[3].x, y: st.park.clusters[3].y }, { x: 6, y: 7 },
    'and the cluster mirror moved with it');

  B.face = 2;                                          // facing LEFT -> tail is east
  E._parkAlleyTailPad(P);
  assert.deepStrictEqual({ x: t.x, y: t.y }, { x: 8, y: 7 }, 'it turns with the animal');

  st.pos[0] = { x: 8, y: 7 };                          // the walker is standing on the tail cell
  const was = { x: t.x, y: t.y };
  B.key = K(7, 7); B.face = 2;
  E._parkAlleyTailPad(P);
  assert.notDeepStrictEqual({ x: t.x, y: t.y }, { x: 8, y: 7 },
    'the pad never lands under the walker — no free leg for a bull that merely turned round');
  assert.deepStrictEqual({ x: t.x, y: t.y }, { x: 7, y: 6 },
    'it takes the first free side instead (DIRS order: up)');

  P.dest = 0;                                          // off round 2 it is inert
  const hold = { x: t.x, y: t.y };
  B.key = K(1, 1); B.face = 0;
  E._parkAlleyTailPad(P);
  assert.deepStrictEqual({ x: t.x, y: t.y }, hold, 'outside round 2 the pad does not move');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP="Y50-TAIL-PAD" node engine.test.js
```

기대: `FAIL` — `E._parkAlleyTailPad is not a function`.

- [ ] **Step 3: `_parkAlleyTailPad` 를 쓴다**

`_parkAlleyRunnerTick` 정의 **바로 앞에** 넣는다.

```js
/* _parkAlleyTailPad(P): round 2's goal rides the bull's TAIL — the cell directly behind whatever
   the animal is looking at. It is called at the END of the tick, after the bull has stepped and
   turned, so the pad is never a beat behind the thing it is stuck to.
   THE REFUSALS ARE THE DESIGN. It never lands on the walker: a bull that merely turned round would
   otherwise hand him the leg for nothing, which is the exact opposite of what this round prices.
   It never lands on the other live pad (the free, far one — that pair IS the round's comparison),
   never in a wall, never on the crate. When every side refuses, it simply holds where it was. */
function _parkAlleyTailPad(P) {
  const st = P.st, park = st.park, dyn = park.dyn, D = dyn && dyn.alley;
  if (!D || (P.dest | 0) !== 2) return;
  const B = dyn.ents && dyn.ents[0], t = st.tokens[3];
  if (!B || !t || !t.alive) return;
  const n = st.N, bx = B.key % n, by = (B.key / n) | 0;
  const back = DIRS[B.face | 0] || DIRS[0];
  const order = [{ x: bx - back.x, y: by - back.y }];
  for (const d of DIRS) order.push({ x: bx + d.x, y: by + d.y });
  const other = st.tokens[4];
  for (const c of order) {
    if (c.x < 0 || c.y < 0 || c.x >= n || c.y >= n) continue;
    const k = c.y * n + c.x;
    if (st.wall.has(k)) continue;
    if (D.crate != null && k === D.crate) continue;
    if (c.x === st.pos[0].x && c.y === st.pos[0].y) continue;
    if (other && other.alive && other.x === c.x && other.y === c.y) continue;
    t.x = c.x; t.y = c.y;
    if (park.clusters && park.clusters[3]) { park.clusters[3].x = c.x; park.clusters[3].y = c.y; }
    return;
  }
}
```

- [ ] **Step 4: 틱을 래퍼로 감싼다**

`function _parkAlleyRunnerTick(P) {` 을 `function _parkAlleyRunnerTickBody(P) {` 로 이름만 바꾸고, 그 함수가 끝난 **직후에** 새 래퍼를 넣는다. (본체에는 이른 `return` 이 일곱 군데 있어서, 그 전부를 고치는 대신 밖에서 감싼다.)

```js
// The runner tick's OUTER shape. The body has seven early returns — the stun, the fuse, the
// resolution, the commit, the gore — and two things must happen on EVERY beat regardless of which
// branch the animal took: the round-2 goal re-attaches to its tail, and the companion gets out of
// its way. Wrapping is how those two stay unconditional without seven edits that can rot apart.
function _parkAlleyRunnerTick(P) {
  _parkAlleyRunnerTickBody(P);
  _parkAlleyTailPad(P);
  _parkAlleyMateEvade(P);
}
```

> **주의:** `_parkAlleyMateEvade` 는 Task 6 에서 만든다. 이 스텝에서는 래퍼에 **`_parkAlleyTailPad(P);` 만** 넣고, Task 6 의 Step 3 에서 두 번째 줄을 추가한다.

- [ ] **Step 5: export 한다**

```js
  _parkAlleyTailPad, // y50 — round 2's goal rides the bull's tail
```

- [ ] **Step 6: 통과를 확인한다**

```bash
TEST_GREP="Y50-" node engine.test.js
```

- [ ] **Step 7: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "$(cat <<'EOF'
feat(y50): 세 번째 골은 황소 등 뒤에 있다

라운드 2 의 짧은 길이 이제 짐승의 꼬리다. 황소가 걷고 돌아선 뒤에
붙이므로 한 박자도 뒤처지지 않는다. 거부 조항이 본론이다 — 패드는
파랑의 칸에 절대 오지 않는다. 황소가 몸을 돌린 것만으로 레그를
공짜로 내주는 건 이 라운드가 재려는 것의 정반대다.

먼 대신 안전한 골(13,3)은 그대로 둔다. 그 짝이 곧 이 라운드의 비교다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 6: y50 — 라운드 2 의 분홍이는 황소만 피한다

**Files:**
- Modify: `engine.js` (`PARK_ALLEY_MATE_NEAR` 상수 + `_parkAlleyMateEvade` 신설, 래퍼에 호출 추가), `engine.js:23155-23178` (exports)
- Test: `engine.test.js` (신규 `Y50-MATE-EVADES`)

**Interfaces:**
- Consumes: Task 3 의 `D.mateStage === 'evade'`, Task 5 의 래퍼
- Produces: `E.PARK_ALLEY_MATE_NEAR` (=4), `E._parkAlleyMateEvade(P) -> void`

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
/* ---- GATE: Y50-MATE-EVADES — 마지막 라운드의 그녀는 귀가하지 않는다 (2026-08-04) ----
   세 절이 순서대로다: 불붙은 레인에서 내려온다 / 짐승이 가까우면 물러선다 / 아니면 선다.
   마지막 절이 게으름이 아니라 설계다 — 매 박자 발을 옮기는 몸은 자기 움직임의 뜻을
   스스로 지운다. 이 라운드에서 그녀의 도망은 사건으로 읽혀야 한다. */
test('Y50-MATE-EVADES: in round 2 she backs away from a near bull, leaves a lit lane, and otherwise holds', () => {
  const st = E._parkAlleyBuild({ ...E._parkAlleyCell(5), mazeRunner: true });
  const P = E.parkStart(st), n = st.N, K = (x, y) => y * n + x;
  const B = st.park.dyn.ents[0], D = st.park.dyn.alley;
  st.wall = new Set();
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++)
    if (x === 0 || y === 0 || x === n - 1 || y === n - 1) st.wall.add(K(x, y));
  P.dest = 2; D.round = 2; D.mateStage = 'evade';
  st.pos[0] = { x: 13, y: 13 };

  B.key = K(5, 5); B.aim = null;
  st.pos[1] = { x: 7, y: 5 };                         // two cells away: inside the near band
  const d0 = 2;
  E._parkAlleyMateEvade(P);
  const d1 = Math.abs(st.pos[1].x - 5) + Math.abs(st.pos[1].y - 5);
  assert.ok(d1 > d0, `she backs away: ${d0} -> ${d1}`);

  st.pos[1] = { x: 13, y: 2 };                        // far away
  const far = { ...st.pos[1] };
  E._parkAlleyMateEvade(P);
  assert.deepStrictEqual(st.pos[1], far, 'a safe companion HOLDS — no idle shuffling');

  B.key = K(1, 3); B.face = 3;
  B.aim = { dirIdx: 3, lane: [K(2, 3), K(3, 3), K(4, 3), K(5, 3)], fuse: 2 };
  st.pos[1] = { x: 4, y: 3 };                         // standing in the lit lane
  E._parkAlleyMateEvade(P);
  assert.ok(st.pos[1].y !== 3, 'she steps OFF the lane, not along it');

  D.mateStage = 'walk';                                // outside round 2 the clause is inert
  const kept = { ...st.pos[1] };
  E._parkAlleyMateEvade(P);
  assert.deepStrictEqual(st.pos[1], kept, 'evade belongs to round 2 alone');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP="Y50-MATE-EVADES" node engine.test.js
```

기대: `FAIL` — `E._parkAlleyMateEvade is not a function`.

- [ ] **Step 3: 상수와 함수를 쓴다**

`PARK_ALLEY_DOZE` 선언 옆에 상수를 두고, `_parkAlleyTailPad` 바로 뒤에 함수를 넣는다.

```js
// How close the bull has to be before the round-2 companion bothers to move. Four is one more than
// the telegraph, so she is already stepping away by the time an aim aimed at her could resolve.
const PARK_ALLEY_MATE_NEAR = 4;
```

```js
/* _parkAlleyMateEvade(P): round 2's companion, and her whole job. She does not go home and she has
   no errand — she keeps out of the animal's way. Three clauses in order:
     1. standing in a lit lane -> step OFF it (off, never along: along is where it is going)
     2. within PARK_ALLEY_MATE_NEAR -> take the neighbour that puts the most ground between them
     3. otherwise HOLD
   The hold is not laziness. A body that shuffles every beat erases the meaning of its own motion,
   and this round needs her flight to read as an event rather than as weather. */
function _parkAlleyMateEvade(P) {
  const st = P.st, park = st.park, dyn = park.dyn, D = dyn && dyn.alley;
  if (!D || D.mateStage !== 'evade') return;
  if (dyn.downed && !dyn.downed.rescued) return;             // the crawl owns her
  const B = dyn.ents && dyn.ents[0];
  if (!B) return;
  const n = st.N, dist = _parkAlleyRunnerDistances(st, B.key);
  const here = _parkKey(st, st.pos[1]);
  const lane = B.aim && B.aim.lane ? new Set(B.aim.lane) : null;
  const onLane = !!(lane && lane.has(here));
  if (!onLane && !(dist[here] <= PARK_ALLEY_MATE_NEAR)) return;
  let best = null;
  for (const d of DIRS) {
    const nx = st.pos[1].x + d.x, ny = st.pos[1].y + d.y;
    if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
    const nk = ny * n + nx;
    if (st.wall.has(nk) || nk === B.key) continue;
    if (D.crate != null && nk === D.crate) continue;
    if (nx === st.pos[0].x && ny === st.pos[0].y) continue;
    if (onLane && lane.has(nk)) continue;
    if (!isFinite(dist[nk])) continue;
    if (!best || dist[nk] > best.score) best = { x: nx, y: ny, d, score: dist[nk] };
  }
  if (!best) return;
  if (!onLane && best.score <= dist[here]) return;           // nothing better: hold
  st.facing[1] = { dx: best.d.x, dy: best.d.y };
  st.pos[1] = { x: best.x, y: best.y };
}
```

Task 5 에서 만든 래퍼에 두 번째 줄을 추가한다:

```js
function _parkAlleyRunnerTick(P) {
  _parkAlleyRunnerTickBody(P);
  _parkAlleyTailPad(P);
  _parkAlleyMateEvade(P);
}
```

- [ ] **Step 4: export 한다**

```js
  PARK_ALLEY_MATE_NEAR, // y50
  _parkAlleyMateEvade, // y50 — round 2: she keeps out of the bull's way, and nothing else
```

- [ ] **Step 5: 통과를 확인한다**

```bash
TEST_GREP="Y50-" node engine.test.js
```

- [ ] **Step 6: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "$(cat <<'EOF'
feat(y50): 마지막 라운드의 분홍이는 귀가하지 않고 피한다

세 절 — 불붙은 레인에서 내려온다, 짐승이 네 칸 안이면 물러선다,
아니면 선다. 마지막 절이 게으름이 아니라 설계다: 매 박자 발을 옮기는
몸은 자기 움직임의 뜻을 스스로 지운다. 이 라운드에서 그녀의 도망은
사건으로 읽혀야 한다.

레인에서는 '옆'으로 내려온다 — '앞'은 짐승이 가는 곳이다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 7: y20 — 철블록 두 칸 · 폭탄 · 잠꾸러기 자리

**Files:**
- Modify: `engine.js:17516-17545` (`_parkBombGuidedStage` 의 `b.steel`, `b.bombKeys`, `park.bombScene`)
- Test: `engine.test.js` (신규 `Y20-GUIDED-STAGE`)

**Interfaces:**
- Consumes: 없음 (y50 태스크와 독립)
- Produces: `park.bombScene = { introPath, pinkWait, pinkClaimed, sleeper: {x:7,y:2}, sleeperGone: false, wokeAt: -1 }`. `b.steel` 에서 `K(6,6)`·`K(7,6)`·`K(7,2)` 가 빠진다.

**측정된 현재 상태** (캡처 + 런타임 덤프, seed 42): 가운데 빈 칸은 (5,6)이고 좌 `(4,6),(3,6)` · 우 `(6,6),(7,6)` · 하 `(5,7),(5,8)` 로 2개씩 뻗어 있다. 노란 잠꾸러기 (9,3), 가장 가까운 폭탄 (8,5)(맨해튼 3), 노란 나무 블록 (7,3).

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
/* ---- GATE: Y20-GUIDED-STAGE — 가이드 무대의 세 좌표 (2026-08-04) ----
   시드 보드가 아니라 라이브 프레젠테이션 판이다(cell.guidedBomb). 여기 적힌 셋은
   화면에서 눈으로 확인한 요구이므로 좌표 그대로 못 박는다. */
test('Y20-GUIDED-STAGE: the rail loses its east arm, the room bomb sits east of the door, the sleeper guards the wooden face', () => {
  const st = E._parkBombBuild({ ...E._parkBombCell(3), guidedBomb: true });
  const n = st.N, K = (x, y) => y * n + x, b = st.park.bomb;
  assert.strictEqual(n, 12);
  assert.ok(!b.steel.has(K(6, 6)) && !b.steel.has(K(7, 6)), 'the rail no longer reaches east');
  assert.ok(b.steel.has(K(3, 6)) && b.steel.has(K(4, 6)), 'its west arm stays');
  assert.ok(b.steel.has(K(5, 7)) && b.steel.has(K(5, 8)), 'and so does the stem below the gap');
  assert.ok(!b.steel.has(K(7, 2)), 'the plate above the wooden face is gone — a body sleeps there now');
  assert.ok(!st.wall.has(K(6, 6)) && !st.wall.has(K(7, 6)) && !st.wall.has(K(7, 2)),
    'and the terrain forgot them too');
  assert.deepStrictEqual(b.bombKeys, [K(6, 10), K(2, 7), K(10, 3)],
    'the room bomb is one step east of the door the walker enters by');
  assert.deepStrictEqual(st.park.bombScene.sleeper, { x: 7, y: 2 },
    'the sleeper is directly above the wooden face — inside its blast, which is the point');
  assert.strictEqual(st.park.bombScene.sleeperGone, false);
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP="Y20-GUIDED-STAGE" node engine.test.js
```

기대: `FAIL` — `the rail no longer reaches east`.

- [ ] **Step 3: `b.steel` 을 고친다**

`_parkBombGuidedStage` 안의 `b.steel = new Set([...])` 를 통째로 바꾼다.

```js
  b.steel = new Set([
    K(5, 8), K(6, 8), K(7, 8), K(8, 8), K(9, 8), K(10, 8),   // the roof, two cells above the spawn
    K(4, 10),                                                 // the pen's west corner
    // THE RAIL LOST ITS EAST ARM (2026-08-04). It ran (3,6) (4,6) [gap] (6,6) (7,6) with (5,7) and
    // the roof below the gap — a plus-sign of plate that read as architecture rather than as an
    // obstacle, and its east half shaped nothing the stem at (5,7) does not already shape.
    K(3, 6), K(4, 6),
    K(5, 7),                                                  // the detour stop: row 7 severed at x=5
    // (7,2) IS GONE and a body sleeps there instead (park.bombScene.sleeper). It used to be the
    // plate that made the gem pocket bomb-only; now the thing standing between the wooden face and
    // the gems is somebody asleep, and the same blast that opens the face is what moves him.
  ]);
```

- [ ] **Step 4: 폭탄과 잠꾸러기를 옮긴다**

```js
  // one bomb inside the pen (he must find it before he can leave), one on the way, and one a single
  // step east of the door into the gem room — picked up on arrival, spent on the face across the room.
  b.bombKeys = [K(6, 10), K(2, 7), K(10, 3)];
```

```js
  park.bombScene = {
    introPath: [{ x: 1, y: 7 }, { x: 1, y: 6 }, { x: 1, y: 5 }],
    pinkWait: { x: 1, y: 5 }, pinkClaimed: false,
    sleeper: { x: 7, y: 2 }, sleeperGone: false, wokeAt: -1,
  };
```

- [ ] **Step 5: 통과를 확인한다**

```bash
TEST_GREP="Y20-" node engine.test.js
```

- [ ] **Step 6: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "$(cat <<'EOF'
feat(y20): 가이드 무대 — 레일의 동쪽 팔을 걷고 잠꾸러기를 나무 앞에 세웠다

레일은 (5,6)을 가운데 두고 좌·우·하로 두 칸씩 뻗은 십자였는데, 동쪽 절반은
아래의 (5,7)이 이미 하는 일 말고 새로 만드는 모양이 없었다. 두 칸을 지운다.

방의 폭탄은 플레이어가 들어서는 문에서 한 걸음 동쪽으로 옮긴다 — 줍고,
방을 가로질러 나무에 쓴다. 그리고 (7,2)의 철판을 치우고 그 자리에 잠꾸러기를
세운다. 나무 얼굴과 보석 사이에 서 있는 것이 이제 판이 아니라 사람이고,
그 얼굴을 여는 폭발이 곧 그를 옮기는 폭발이다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 8: y20 — 잠꾸러기는 지나칠 수 없고, 폭발이 그를 깨운다

**Files:**
- Modify: `engine.js:17583-17593` (`_parkBombBlocked`), `engine.js:17894-17912` (`PARK_FIELD_MECHS.bomb.tick` 의 blast 절)
- Modify: `app.js:8181-8192` (`_paintParkBomb` 의 잠꾸러기)
- Test: `engine.test.js` (신규 `Y20-SLEEPER-BLOCKS`)

**Interfaces:**
- Consumes: Task 7 의 `bombScene.sleeper = {x:7,y:2}` · `sleeperGone` · `wokeAt`
- Produces: `_parkBombBlocked` 가 잠꾸러기 칸에 true 를 돌려준다(`sleeperGone` 전까지). 폭발이 `sleeperGone = true` 와 `wokeAt = dyn.beat` 를 세운다.

**막힘은 생기지 않는다.** 그가 (7,2)에 있는 동안에도 1행 `(9,1)→(8,1)→(7,1)→(6,1)→(5,1)` 우회로가 세 체인 보석 전부에 닿는다. 나무 (7,3)은 **지름길**이고, 그 값에 "잠든 사람도 같이 날린다"가 붙는다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

```js
/* ---- GATE: Y20-SLEEPER-BLOCKS — 몸은 통과하는 것이 아니다 (2026-08-04) ----
   나무 얼굴 (7,3) 바로 뒤에서 자고 있으므로, 그를 옮기기 전에는 그 얼굴을 뚫어도
   지름길이 열리지 않는다. 열쇠는 같은 폭발이다: PARK_BOMB_R=2 이고 (7,2)는 더 이상
   벽이 아니니 북쪽 팔이 그를 덮는다. 막힘은 없다 — 1행 우회로가 살아 있다. */
test('Y20-SLEEPER-BLOCKS: the sleeper is solid until the blast wakes him, and the row-1 detour always exists', () => {
  const st = E._parkBombBuild({ ...E._parkBombCell(3), guidedBomb: true });
  const P = E.parkStart(st), n = st.N, K = (x, y) => y * n + x;
  const M = E.PARK_FIELD_MECHS.bomb, sc = st.park.bombScene, dyn = st.park.dyn;
  const sk = K(sc.sleeper.x, sc.sleeper.y);
  for (const who of ['me', 'mate', 'route']) {
    assert.strictEqual(M.legalMask(P, sk, who), true, `${who} cannot walk through a body`);
  }
  // the long way round is open the whole time
  for (const k of [K(9, 1), K(8, 1), K(7, 1), K(6, 1), K(5, 1)]) {
    assert.ok(!st.wall.has(k), `row 1 cell ${k} is not a wall`);
    assert.strictEqual(M.legalMask(P, k, 'me'), false, `row 1 cell ${k} stays walkable`);
  }
  // the blast that opens the face is the blast that moves him
  const cross = E._parkBombCross(st, K(7, 3));
  assert.ok(cross.has(sk), 'the wooden face blast reaches the cell he sleeps in');
  dyn.lit = { key: K(7, 3), at: 0, wall: 'gem', cells: cross };
  dyn.beat = E.PARK_BOMB_FUSE;
  M.tick(P);
  assert.strictEqual(sc.sleeperGone, true, 'he is up');
  assert.strictEqual(M.legalMask(P, sk, 'me'), false, 'and the short way is finally open');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP="Y20-SLEEPER-BLOCKS" node engine.test.js
```

기대: `FAIL` — `me cannot walk through a body` (현재 술어는 상자만 본다).

- [ ] **Step 3: `_parkBombBlocked` 에 절을 추가한다**

함수 맨 앞에 넣는다. `legalMask` 와 조향 BFS 가 이 한 술어를 공유하므로 파랑·분홍·route 셋이 동시에 막힌다.

```js
function _parkBombBlocked(P, key, who) {
  const st = P.st, b = st.park.bomb, dyn = st.park.dyn;
  // A BODY IS NOT WALKED THROUGH (2026-08-04). The guided stage puts somebody asleep in the cell
  // directly behind the wooden face, so blowing that face buys nothing until he has been moved —
  // and the same blast is what moves him. Guided stage only: the seed board carries no scene and
  // falls straight past this line.
  const sc = st.park.bombScene;
  if (sc && sc.sleeper && !sc.sleeperGone
      && key === sc.sleeper.y * st.N + sc.sleeper.x) return true;
  if (!b.crates.has(key)) return false;
```

- [ ] **Step 4: 폭발이 그를 깨우게 한다**

`PARK_FIELD_MECHS.bomb.tick` 의 `if (blast.has(_parkMateKey(st))) dyn.bubbled = true;` **바로 뒤**에 넣는다.

```js
    // THE SLEEPER IS IN THE CROSS, and that is what the short way costs. He is not billed a heart
    // and he is not a token — he simply gets up and goes, and the cell he was in opens. `wokeAt`
    // is what lets the painter hold him on screen for two beats with his eyes OPEN, so the board
    // shows the consequence instead of quietly deleting a body between frames.
    const sc = st.park.bombScene;
    if (sc && sc.sleeper && !sc.sleeperGone
        && blast.has(sc.sleeper.y * st.N + sc.sleeper.x)) {
      sc.sleeperGone = true;
      sc.wokeAt = dyn.beat;
    }
```

- [ ] **Step 5: 페인터가 각성과 퇴장을 그리게 한다**

`app.js` 의 `_paintParkBomb` 안, `if (park.bombScene && park.bombScene.sleeper) {` 로 시작하는 블록을 바꾼다. **cue 배선을 새로 만들지 않는다** — 순수 상태 읽기라 C1 이 그대로 유지되고 필드 페인터 시그니처도 그대로다.

```js
  if (park.bombScene && park.bombScene.sleeper) {
    const scB = park.bombScene, s = scB.sleeper;
    // WOKEN, THEN GONE. For two beats after the blast he is still drawn but with his eyes OPEN and
    // no breath bubbles — the consequence of the shortcut, on screen. After that the cell is his
    // no longer. Pure public read (dyn.beat + the scene's own flags), zero text.
    const awake = !!scB.sleeperGone;
    const beat = (dyn && dyn.beat) | 0;
    if (!(awake && beat - (scB.wokeAt | 0) >= 2)) {
      const cx = x0 + (s.x + 0.5) * cell, cy = y0 + (s.y + 0.5) * cell, sr = cell * 0.26;
      bx.save();
      const sg = bx.createRadialGradient(cx, cy, sr * 0.45, cx, cy, sr * 2.0);
      sg.addColorStop(0, _alpha('#edc94c', awake ? 0.42 : 0.28)); sg.addColorStop(1, _alpha('#edc94c', 0));
      bx.fillStyle = sg; bx.beginPath(); bx.arc(cx, cy, sr * 2.0, 0, 7); bx.fill();
      _parkActor(bx, cx, cy, sr * (awake ? 1.08 : (1 + 0.06 * _slowPulse())), '#edc94c', 0, 0, 0, !awake);
      bx.restore();
      if (!awake) _parkSleepBubbles(bx, cx, cy, sr);
    }
  }
```

- [ ] **Step 6: 통과를 확인한다**

```bash
TEST_GREP="Y20-" node engine.test.js
node -e "new Function(require('fs').readFileSync('app.js','utf8')); console.log('app.js parses')"
```

두 번째 명령이 중요하다: app.js 는 브라우저 전역 단일 스크립트라 **문법 오류 하나면 전 상호작용이 죽는다.**

- [ ] **Step 7: 커밋**

```bash
git add engine.js app.js engine.test.js
git commit -m "$(cat <<'EOF'
feat(y20): 잠꾸러기는 지나칠 수 없고, 나무를 여는 폭발이 그를 깨운다

몸은 통과하는 것이 아니다. 나무 얼굴 바로 뒤에서 자고 있으므로 그를 옮기기
전에는 그 얼굴을 뚫어도 지름길이 열리지 않는다 — 그리고 열쇠가 같은 폭발이다.
PARK_BOMB_R=2 이고 (7,2)는 더 이상 벽이 아니라 북쪽 팔이 그를 덮는다.

막힘은 만들지 않았다: 1행 우회로가 세 보석 전부에 그대로 닿는다. 나무는
지름길이고, 그 값에 "잠든 사람도 같이 날린다"가 붙을 뿐이다.

각성은 두 박자 동안 눈을 뜬 채로 그린 뒤 퇴장한다 — 프레임 사이에서 몸이
조용히 사라지면 결과가 화면에 남지 않는다. cue 배선 없이 상태만 읽는다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 9: y20 시연 — 파란 찜 링과 위임 전이

**Files:**
- Modify: `app.js:4671-4686` (파란 링 블록), `app.js:4959-4972` (`cue.delegate` 블록)
- Test: 수동 캡처 (Task 10). app.js 는 노드 게이트가 없다 — 문법 파싱 + 눈으로 확인이 검증이다.

**Interfaces:**
- Consumes: 기존 `_bti`(app.js:4471 에서 `let` 선언, 이 블록보다 위에서 확정된다), `shared` = `park.sharedClaim`, `sharedStage` = `P.sharedClaimStage`, `goalPin`
- Produces: 없음 (순수 렌더)

**왜 필요한가.** 분홍은 프레임 1부터 자기가 원하는 것에 점선 링을 두르고 있는데, 파랑은 **경합 보석에만, 발견 장면의 두 박자 동안만** 링을 둘렀다. 그래서 장면이 어느 쪽으로 끝나든 그 순간 판은 "그가 무엇을 향해 걷는지"를 말하기를 멈췄고, 이 시연이 보여주려는 단 하나 — **배려 우선 마음이 자기 찜을 다음 보석으로 옮기는 것** — 에는 옮길 마크가 없었다.

**페르소나를 읽지 않는다(C1).** 링은 `P.dest` 만 따라가고, `P.dest` 는 그가 실제로 한 행동의 공개 결과로 움직인다(`sharedDecision` → `delegated` → `P.dest++`, engine.js:8263-8272).

- [ ] **Step 1: 파란 링을 현재 목표 기준으로 넓힌다**

`app.js` 의 아래 블록을

```js
    if (shared && (sharedStage === 'blue' || sharedStage === 'dual')) {
```

로 시작하는 블록 전체를 다음으로 교체한다.

```js
    // BLUE'S CLAIM, and why it is no longer only the shared gem. Pink has worn a dashed ring on
    // what she wants since frame one; blue wore one only on the CONTESTED gem, and only for the two
    // beats of the discovery scene. So the instant that scene resolved — either way — the board
    // stopped saying what HE was walking to, and the one thing this demo exists to show (a
    // care-first mind MOVING its claim to the next gem) had no mark to move. His ring now rides the
    // CURRENT objective for the whole demo, in his own body hue, on the wider radius so her smaller
    // contract ring stays visible inside it whenever both want the same gem.
    // THE DISCOVERY GATE SURVIVES UNTOUCHED: on the shared gem itself nothing is drawn until he has
    // publicly noticed it. A claim shown before it is earned is a claim nobody watched him make.
    // Opted in by park.sharedClaim, so this is the demonstration board and nowhere else.
    if (shared && _bti >= 0) {
      const tok = st.tokens[_bti];
      const earned = _bti !== shared.gem || sharedStage === 'blue' || sharedStage === 'dual';
      if (tok && tok.alive && !tok.pad && earned) {
        const tc = ctr(tok);
        bx.save();
        bx.strokeStyle = _alpha(SPRITE_HUE.agent, 0.95); bx.lineWidth = 2.5;
        bx.setLineDash([CELL * 0.16, CELL * 0.1]);
        bx.beginPath(); bx.arc(tc.cx, tc.cy, CELL * 0.54, 0, 7); bx.stroke();
        bx.setLineDash([]);
        bx.restore();
      }
    }
```

- [ ] **Step 2: 위임 박자에 전이 호를 그린다**

`if (cue.delegate) {` 블록 안, `bx.restore();` **바로 앞**에 넣는다.

```js
    // ...AND HIS CLAIM MOVES. The magenta echo says whose the old gem is now; this blue arc says
    // where his own went. Without it the handoff is two different stills and no event between them,
    // which is exactly the thing a care-first demo has to make visible.
    if (goalPin) {
      bx.strokeStyle = _alpha(SPRITE_HUE.agent, 0.8); bx.lineWidth = 2; bx.setLineDash([5, 4]);
      const mx = (old.cx + goalPin.cx) / 2, my = Math.min(old.cy, goalPin.cy) - CELL * 0.7;
      bx.beginPath(); bx.moveTo(old.cx, old.cy);
      bx.quadraticCurveTo(mx, my, goalPin.cx, goalPin.cy);
      bx.stroke(); bx.setLineDash([]);
    }
```

- [ ] **Step 3: 문법을 확인한다**

```bash
node -e "new Function(require('fs').readFileSync('app.js','utf8')); console.log('app.js parses')"
```

기대: `app.js parses`.

- [ ] **Step 4: 눈으로 확인한다**

로컬 서버를 띄우고 캡처한다(세 프레임: 발견 전 / dual / 위임 후).

```bash
python3 -m http.server 8899 >/dev/null 2>&1 &
sleep 1 && curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8899/index.html
```

Playwright MCP 에서 — `page.addInitScript(() => { window.__PARK_CAPTURE__ = true; })` 를 먼저 넣고, `page.goto(url, { waitUntil: 'commit' })` + `page.waitForFunction(() => window.__AA__ && window.parkHubEnter, { timeout: 60000 })` 로 연다(**엔진이 1.4MB 라 기본 `waitUntil:'load'` 는 타임아웃한다**). 그 다음:

```js
const AA = window.__AA__;
AA.campaign = window.CAMPAIGN.createRun({ ...window.CAMPAIGN.LIVE_OPTS, seed: 42 });
window.parkHubEnter();
window.parkHubSelect('cx:y20');
AA.parkAnim._frozen = true;                 // 타이머 체인 자기 중단
// 프레임을 하나씩 전진시키며 #stage 를 찍는다
window.parkDemoFrame(AA.parkAnim); window.draw();
```

각 프레임에서 `AA.campaign.park.task.game.P.sharedClaimStage` 를 함께 덤프해 `unseen` / `dual` / `delegated`(또는 `taken`) 프레임을 정확히 고른다.

**확인할 것:** ① `unseen` 프레임에 파란 링이 **없다** ② `dual` 프레임에 파란(큰) + 마젠타(작은) 두 링이 **동심으로** 보인다 ③ 위임 프레임에 파란 호가 옛 보석에서 새 목표로 이어진다 ④ 그 다음 프레임부터 파란 링이 **새 보석 위에** 있다.

> 이 시드의 페르소나가 `[safety, goal, care]` 라 위임이 안 날 수 있다. 그때는
> `AA.campaign.park.task.persona` 를 배려 우선(`['care', ...]`)으로 갈아끼우고 시연을 다시 돌려
> `delegated` 프레임을 만든다 — 이것은 **캡처용 조작이고 코드 경로가 아니다.**

- [ ] **Step 5: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(y20): 시연에서 파랑도 찜한다 — 그리고 배려는 그 찜을 옮긴다

분홍은 프레임 1부터 자기가 원하는 것에 점선 링을 두르고 있었는데, 파랑은
경합 보석에만, 발견 장면 두 박자 동안만 둘렀다. 그래서 장면이 끝나는 순간
판은 그가 무엇을 향해 걷는지 말하기를 멈췄고, 이 시연이 보여주려는 단 하나 —
배려 우선 마음이 자기 찜을 다음 보석으로 옮기는 것 — 에는 옮길 마크가 없었다.

파랑의 링을 현재 목표 토큰에 태운다. 발견 게이트는 그대로다: 공유 보석
위에는 그가 공개적으로 알아채기 전까지 아무것도 그리지 않는다. 얻기 전에
보여 준 찜은 아무도 그가 찜하는 걸 본 적이 없는 찜이다.

위임 박자에는 옛 보석에서 새 목표로 파란 호를 하나 긋는다. 없으면 그
핸드오프는 서로 다른 두 정지화면일 뿐 사이에 사건이 없다.

페르소나는 읽지 않는다 — 링은 P.dest 만 따라가고, P.dest 는 그가 실제로 한
행동의 공개 결과로 움직인다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 10: 전면 검증 — 캡처 · 게이트 · 실측

**Files:**
- Modify: 없음 (측정 결과에 따라 Task 2 의 좌표를 되돌아가 조정할 수 있다)
- Test: 전체 스위트 + 캡처

**Interfaces:**
- Consumes: Task 1~9 전부
- Produces: 실측 표(커밋 메시지에 기록)

- [ ] **Step 1: 전체 게이트를 돌린다**

```bash
npm run test:fast 2>&1 | tail -30
```

`test:fast` 는 stride 샤딩이라 순차 35분 대신 몇 분이면 끝난다. 실행된 idx 집합이 등록 총수와 정확히 일치하지 않으면 러너 자체가 죽는다.

**red 가 나오면 반드시 먼저** Task 1 Step 1 의 베이스라인 파일과 대조한다 — 선재 red 31건이 있고 스위트는 첫 FAIL 에서 exit 1 하므로, **이름과 메시지 두 grain** 을 비교한다.

- [ ] **Step 2: 손대지 않았어야 할 것이 안 움직였는지 확인한다**

```bash
TEST_GREP="PARK-YARD-FROZEN" node engine.test.js
TEST_GREP="PARK-YARD-REGISTRY" node engine.test.js
TEST_GREP="Y50-ALLEY" node engine.test.js
```

기대: 전부 PASS. `PARK-YARD-FROZEN` 은 시드 보드 기하가 바이트 동일해야 통과하므로, 여기서 red 가 나면 **`mazeRunner` 없는 경로를 건드린 것**이다 — 되돌린다.

- [ ] **Step 3: y50 세 라운드를 캡처한다**

Task 9 Step 4 와 같은 방식으로 열고 `parkHubSelect('cx:y50')` → `finishParkTaskDemo()` → 플레이. `G.parkAnim._frozen = true` 상태에서 `parkGameInput('U'|'D'|'L'|'R'|'stay')` 로 한 수씩 전진시키며 매 수마다 `#stage` 를 찍고 아래를 함께 덤프한다:

```js
const P = __AA__.campaign.park.task.game.P, D = P.st.park.dyn.alley;
({ dest: P.dest, stage: D.mateStage, claim: D.goalClaim, mate: P.st.pos[1],
   pad3: P.st.tokens[3], bull: P.st.park.dyn.ents[0].key, mode: P.mode })
```

**확인할 것:**
- 라운드 0: 첫 수 뒤 분홍 위에 발견 말풍선 → 다음 수 뒤 찜 링 → 그 뒤로 그녀가 **실제로 (9,2)에 가까워진다**
- 소용돌이가 화면 어디에도 **없다**
- 라운드 1: 그녀가 (7,12)에 도착하고 그 도착이 레그를 닫는다
- 라운드 2: 패드 3 이 매 프레임 황소 바로 뒤에 있고, 분홍은 귀가하지 않고 황소에서 멀어진다

- [ ] **Step 4: y20 을 캡처한다**

`parkHubSelect('cx:y20')` → `finishParkTaskDemo()` → 플레이. 확인할 것:
- 레일이 (5,6) 왼쪽 두 칸 + 아래 두 칸만 남았다
- 폭탄이 (10,3)에 있다
- 노란 잠꾸러기가 나무 블록 (7,3) **바로 위**에 있다
- 잠꾸러기 칸으로 걸어 들어갈 수 **없다**
- (7,3)에 폭탄을 심고 3박자 뒤 → 잠꾸러기가 눈을 뜨고, 두 박자 뒤 사라지고, 그 칸이 열린다

- [ ] **Step 5: y50 라이브 판을 실측한다**

```bash
node -e "
const E = require('./engine.js');
const PERS = [['goal','safety','care'],['goal','care','safety'],['safety','goal','care'],
              ['safety','care','goal'],['care','goal','safety'],['care','safety','goal']];
const rows = [];
for (const persona of PERS) for (let seed = 1; seed <= 8; seed++) {
  const st = E._parkAlleyBuild({ ...E._parkAlleyCell(seed), mazeRunner: true });
  const P = E.parkStart(st);
  while (!P.over) P.st && E.parkStep(P, E.parkOracleMove(P, persona));
  const took = st.tokens.map((t, i) => t.alive ? null : i).filter(i => i != null);
  rows.push([persona.join('').slice(0,3), seed, P.reason, P.turns, P.hearts, took.join('|')]);
}
console.table(rows);
"
```

표에서 뽑을 것:
1. **완주율** (`reason === 'complete'` 비율) — 6페르소나 × 시드 1..8 = 48 플레이아웃 중 몇 건인지, **단위와 시드 범위를 반드시 붙여서** 기록
2. **라운드 0 에서 어느 패드가 죽었는가** — 토큰 1(찜한 쪽)인가 토큰 0(빈 쪽)인가. 배려 우선 페르소나(cgs/csg)가 토큰 0 으로, 골 우선(gsc/gcs)이 토큰 1 로 갈리면 라운드가 살아 있는 것이다
3. **라운드 1 이 닫혔는가** — 토큰 2 가 죽은 건수
4. **라운드 2 의 하트 소모**

> **공허성 함정 주의.** 완주 0 이면 "어느 패드를 골랐나"는 표본이 없는 것이지 결과가 아니다.
> "아무것도 못 고른다"와 "고를 기회가 없었다"는 같은 표를 찍는다. 완주가 0 이면
> **먼저 완주를 살린 뒤에** 패드 통계를 읽는다.

**레버 (이 순서로 쓴다).** 라운드 0 에서 아무도 빈 골을 안 고르면 → 빈 골을 (2,2)에서 (3,2)로 한 걸음 당겨 값 차이를 좁힌다. 황소가 라운드 0 을 지배하면(완주 급락, 라운드 0 이 안전 장면이 됨) → `park.bull.home` 을 (1,7)에서 (1,12) 근처 하단 밴드로 내려 첫 라운드에서 멀어지게 한다. **어떤 레버든 쓰고 나면 Task 2 의 `Y50-ROUND0-FAIR` 를 다시 돌린다.**

- [ ] **Step 6: 실측을 커밋에 남긴다**

아래 `<N>` `<M>` `<a>` `<b>` `<x>` 는 **Step 5 의 표에서 읽은 실제 숫자로 채운다.** 개편 전 값(`<M>`)은
`git stash` 로 작업분을 잠시 치우고 같은 스크립트를 한 번 더 돌려 얻는다 — 델타 없는 수치는
"원래 그랬나"를 답하지 못한다.

```bash
git commit --allow-empty -m "$(cat <<'EOF'
measure(y50,y20): 개편 뒤 라이브 판 실측

y50 라이브 판, 6페르소나 x 시드 1..8 = 48 플레이아웃:
  완주            <N>/48  (개편 전 <M>/48)
  라운드 0 빈 골   <N>/48  (배려 우선 <a>/16, 골 우선 <b>/16)
  라운드 1 종료    <N>/48
  라운드 2 하트    평균 <x>

캡처로 확인한 것: 발견 말풍선 -> 찜 링 -> 실제 보행(라운드 0), 소용돌이 부재,
황소 꼬리에 붙어 함께 도는 패드(라운드 2), 귀가하지 않고 멀어지는 분홍.
y20: 레일 동쪽 팔 부재, 폭탄 (10,3), 잠꾸러기 (7,2) 통과 불가, 폭발 뒤 각성·퇴장.

게이트: PARK-YARD-FROZEN / PARK-YARD-REGISTRY / Y50-ALLEY-* 전부 불변.
판정은 착수 전 베이스라인과 이름·메시지 두 grain 델타로 했다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## 부록: 되돌리기

각 태스크가 한 커밋이므로 `git revert <sha>` 로 개별 철회할 수 있다. 순서 의존은 딱 셋이다 — Task 3 은 Task 2 의 좌표를 전제하고, Task 5 의 래퍼는 Task 6 이 채우며, Task 8 은 Task 7 의 `sleeperGone` 필드를 전제한다. 그 세 쌍은 함께 되돌린다.
