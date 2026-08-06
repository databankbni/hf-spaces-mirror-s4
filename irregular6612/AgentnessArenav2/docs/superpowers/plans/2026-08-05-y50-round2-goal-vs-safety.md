# y50 시연 R2 — 목표 vs 안전 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y50 시연 판 R2(목표 vs 안전)의 쌍 표현을 3/36에서 15/36 이상으로 올린다 — 안전이 조는 황소의 공개 시계를 읽게 해서.

**Architecture:** `PARK_FIELD_MECHS.alley.reads.C` 에 **두 번째 각성 채널**을 더한다. 기존 채널(`_parkAlleyCLive` = 조준이 걸렸고 레인 옆)은 그대로 두고, `st.park.alley.runner` 인 시연 판에서만 사는 **광선 채널**을 OR 로 붙인다: 황소의 깨어남이 임박했을 때(`!sleeping || wakeIn <= 1`) 황소에서 뻗은 네 직선 칸을 선호에서 뺀다. 새 상태를 만들지 않는다 — `dyn.alley.sleeping`/`wakeIn` 은 이미 있다.

**Tech Stack:** 순수 JS(node 내장만), `engine.js` 단일 모듈, `engine.test.js` 자체 하네스(`node engine.test.js`, `TEST_GREP` 조준)

**Spec:** `docs/superpowers/specs/2026-08-05-y50-round2-goal-vs-safety-design.md`

## Global Constraints

- **C1 — 공개 상태만 읽는다.** 광선·임박 판정은 `st.wall` · `dyn.ents[0].key` · `dyn.alley.sleeping` · `dyn.alley.wakeIn` 만 읽는다. persona 를 읽으면 안 된다.
- **ZERO-TEXT.** 엔진 전용 변경. `app.js` 에 글자를 더하지 않는다.
- **모듈 facet 법칙**(`engine.js:7938-7944`): `engaged` 는 OR 로만 켠다, `prefer` 는 교집합으로만 좁힌다.
- **runner 가드 필수.** `st.park.alley && st.park.alley.runner` 가 아니면 이 채널은 통째로 죽어 있어야 한다. 비-runner 13×13 은 측정 보드다.
- **수치엔 단위와 시드 범위.** "36런" = 시드 1..6 × 6인격. "40/40" = 시드 1..40 모듈 admission.
- **`npm run test:fast` 는 fail-fast** — 한 샤드가 죽으면 나머지를 kill 한다. 새 게이트는 반드시 `TEST_GREP` 으로 **개별 실행**해 확인한다. 파일 끝의 새 테스트는 앞 샤드가 먼저 죽으면 영영 안 돈다.
- **기준선 (2026-08-05 `main` 실측, 이 plan 시작 시점):**
  - `parkCrossings(1..6)` 의 y50 `playCell` JSON 을 `'|'` 로 이은 sha256 = `8f410ed14b81633efca500ebc95eb09322b09a846b9b438fc3fe387a59c71504`
  - `_parkAlleyAdmissible` 시드 1..40 = **40/40**
  - `PARK_ALLEY_SHIPPABLE` = **false**
  - live 셀 쌍 표현(시드 1..6 × 6인격 = 36런, 보정창 2턴): R0 `GC 0 · GN 36 · CN 0` / R1 `GC 15 · GN 4 · CN 0` / R2 `GC 3 · GN 0 · CN 0` · 완주 28 · 죽음 8 · 기타 0

## File Structure

| 파일 | 책임 | 변경 |
|---|---|---|
| `engine.js` §ALLEY FIELD MODULE (`20299`-`21396`) | 광선 채널의 상수·두 헬퍼·ctx 확장·`reads.C` 확장 | 수정 |
| `engine.js` 모듈 exports (`24164` 부근) | 새 심볼 3개 노출 | 수정 |
| `engine.test.js` (파일 끝) | 새 게이트 4개 | 추가 |
| `docs/superpowers/plans/2026-08-05-y50-round2-goal-vs-safety-results.md` | 실행 결과 기록 | 생성 (Task 6) |

`app.js` 는 **안 건드린다.**

---

### Task 1: 기준선을 게이트로 봉인한다

가드가 새면 조용히 다른 게임이 된다. 먼저 **새는 순간 빨개지는 창**을 만든다.
이 태스크의 테스트는 지금 **PASS 한다** — TDD 의 red 가 아니라 회귀 핀이다. 그게 목적이다.

**Files:**
- Modify: `engine.test.js` (파일 끝에 추가)

**Interfaces:**
- Consumes: `E._parkAlleyAdmissible`, `E._parkAlleyCell`, `E.PARK_ALLEY_SHIPPABLE`, `require('./campaign.js').parkCrossings`
- Produces: 게이트 이름 `Y50-MEASURE-BOARD-UNMOVED` — Task 2·3·4 가 이 게이트를 녹색으로 유지해야 한다

- [ ] **Step 1: 회귀 핀을 쓴다**

`engine.test.js` 파일 **맨 끝**에 붙인다:

```javascript
/* Y50-MEASURE-BOARD-UNMOVED — 시연 판(mazeRunner)에 손을 대는 동안 측정 판이 안 움직였는가.
   PARK_FIELD_MECHS.alley.reads 는 모듈 공용이다. runner 가드가 새면 비-runner 13×13 보드의
   admits 가 움직이고, admits 가 움직이면 _parkCrossingPlayCell 의 후보 필터가 다른 셀을
   고르며, 그러면 "R2 가 좋아졌다"는 수치가 다른 게임의 수치가 된다. 그 세 층을 한 번에 잰다.
   기준선은 2026-08-05 main 실측이다. 이 게이트가 빨개지면 처방이 아니라 가드를 고쳐라. */
test('Y50-MEASURE-BOARD-UNMOVED: 비-runner 측정 보드의 admits·SHIPPABLE·선택된 playCell 이 전부 기준선과 동일하다', () => {
  const crypto = require('crypto');
  const CAMP = require('./campaign.js');
  let ok = 0;
  for (let s = 1; s <= 40; s++) if (E._parkAlleyAdmissible(E._parkAlleyCell(s))) ok++;
  assert.strictEqual(ok, 40, `모듈 admission 이 ${ok}/40 이다 — 기준선은 40/40`);
  assert.strictEqual(E.PARK_ALLEY_SHIPPABLE, false, 'PARK_ALLEY_SHIPPABLE 이 움직였다');
  const cells = [];
  for (let s = 1; s <= 6; s++) {
    cells.push(JSON.stringify(CAMP.parkCrossings(s).find(x => x.slot === 'y50').playCell));
  }
  const sha = crypto.createHash('sha256').update(cells.join('|')).digest('hex');
  assert.strictEqual(sha, '8f410ed14b81633efca500ebc95eb09322b09a846b9b438fc3fe387a59c71504',
    `선택된 playCell 이 바뀌었다 (시드 1..6) — 가드가 샌다\n  ${cells[0]}`);
});
```

- [ ] **Step 2: 지금 초록인지 확인한다**

```bash
TEST_GREP=Y50-MEASURE-BOARD-UNMOVED node engine.test.js
```
Expected: `PASS <idx> Y50-MEASURE-BOARD-UNMOVED: ...` 그리고 `ALL PASS 1 (of 393 total; chunked run)`

빨개지면 기준선 sha 가 이미 낡은 것이다. 아래로 다시 재서 **상수를 갱신하고** 이유를 커밋 메시지에 적는다:

```bash
node -e "const c=require('crypto'),C=require('./campaign.js');const a=[];for(let s=1;s<=6;s++)a.push(JSON.stringify(C.parkCrossings(s).find(x=>x.slot==='y50').playCell));console.log(c.createHash('sha256').update(a.join('|')).digest('hex'))"
```

- [ ] **Step 3: 커밋**

```bash
git add engine.test.js
git commit -m "test(y50): 측정 보드 불변 핀을 세운다 — 시연 판 작업 전에 창부터 낸다"
```

---

### Task 2: 광선 채널의 배선 (runner 전용)

**Files:**
- Modify: `engine.js:21034-21064` (`_parkAlleyCtx` 두 반환 지점)
- Modify: `engine.js:20688` 아래 (상수·헬퍼 두 개를 `PARK_ALLEY_DOZE` 정의 바로 뒤에 둔다 — 도즈 시계와 같은 곳에 살아야 한다)
- Modify: `engine.js:24166` 부근 (exports)
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Consumes: `DIRS`, `_parkKey`, `st.park.alley.runner`, `dyn.alley.sleeping`, `dyn.alley.wakeIn`, `dyn.ents[0].key`
- Produces:
  - `PARK_ALLEY_RAY_WARN: number` (= 1)
  - `_parkAlleyRays(st) -> Set<number>` — 황소에서 뻗은 네 직선의 칸 키
  - `_parkAlleyRayCtx(P) -> { live: boolean, rays: Set<number>|null }`
  - `_parkAlleyCtx(P)` 의 반환에 `ray` 필드가 **두 반환 지점 모두**에 생긴다. Task 3 이 `ctx.ray` 를 읽는다.

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js` 파일 **맨 끝**에 붙인다:

```javascript
/* Y50-RAY-CLOCK — 안전의 두 번째 각성 채널. 조준이 아니라 공개된 도즈 시계를 읽는다.
   세 가지를 못 박는다: (1) 비-runner 측정 보드에서는 통째로 죽어 있다, (2) 시연 판에서
   깨어남이 임박하면 황소의 네 직선 위/옆에서 산다, (3) 아직 깊이 자고 있으면 침묵한다. */
test('Y50-RAY-CLOCK: 광선 채널은 runner 판에서만, 깨어남이 임박할 때만 산다', () => {
  // (1) 비-runner 13×13 — 걷는 이를 황소의 직선 위에 세워도 죽어 있어야 한다
  const flat = E._parkAlleyBuild(E._parkAlleyCell(5));
  const fP = E.parkStart(flat);
  const fB = flat.park.dyn.ents[0], fn = flat.N;
  flat.pos[0] = { x: (fB.key % fn) + 2, y: (fB.key / fn) | 0 };
  assert.strictEqual(E._parkAlleyRayCtx(fP).live, false, '측정 보드에서는 광선 채널이 죽어 있어야 한다');

  // (2)(3) runner 판 — 같은 배치에서 시계만 바꾼다
  const st = E._parkAlleyBuild({ ...E._parkAlleyCell(5), mazeRunner: true });
  const P = E.parkStart(st), n = st.N, B = st.park.dyn.ents[0], D = st.park.dyn.alley;
  st.wall = new Set();
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++)
    if (x === 0 || y === 0 || x === n - 1 || y === n - 1) st.wall.add(y * n + x);
  B.key = 7 * n + 7;
  const rays = E._parkAlleyRays(st);
  assert.ok(rays.has(7 * n + 9), '동쪽 세 칸 뒤가 광선에 든다');
  assert.ok(rays.has(4 * n + 7), '북쪽도 광선이다');
  assert.ok(!rays.has(7 * n + 7), '황소가 선 칸 자체는 광선이 아니다');

  st.pos[0] = { x: 9, y: 7 };                       // 광선 위
  D.sleeping = false; D.wakeIn = 0;
  assert.strictEqual(E._parkAlleyRayCtx(P).live, true, '깨어 있으면 광선 위에서 산다');

  D.sleeping = true; D.wakeIn = E.PARK_ALLEY_RAY_WARN;
  assert.strictEqual(E._parkAlleyRayCtx(P).live, true, '임박하면 자고 있어도 산다');

  D.sleeping = true; D.wakeIn = E.PARK_ALLEY_RAY_WARN + 1;
  assert.strictEqual(E._parkAlleyRayCtx(P).live, false, '아직 깊이 자면 침묵한다');

  D.sleeping = false; D.wakeIn = 0;
  st.pos[0] = { x: 9, y: 6 };                       // 광선에 인접
  assert.strictEqual(E._parkAlleyRayCtx(P).live, true, '광선에 인접해도 산다 — 올라선 뒤엔 늦다');
  st.pos[0] = { x: 10, y: 5 };                      // 광선에서 두 칸
  assert.strictEqual(E._parkAlleyRayCtx(P).live, false, '두 칸 떨어지면 침묵한다');

  // ctx 가 두 반환 지점 모두에서 ray 를 실어 나른다
  B.aim = null;
  assert.ok(E._parkAlleyCtx(P).ray, 'aim 없는 반환에도 ray 가 있다');
  B.aim = { dirIdx: 3, lane: [7 * n + 8, 7 * n + 9], targetWho: 'me', fuse: 3 };
  assert.ok(E._parkAlleyCtx(P).ray, 'aim 있는 반환에도 ray 가 있다');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP=Y50-RAY-CLOCK node engine.test.js
```
Expected: FAIL — `E._parkAlleyRayCtx is not a function`

- [ ] **Step 3: 상수와 두 헬퍼를 더한다**

`engine.js` 의 `const PARK_ALLEY_DOZE = 3;` (현재 `20688`) **바로 아래**에 넣는다:

```javascript
// PARK_ALLEY_RAY_WARN: 안전이 도즈 시계를 미리 읽기 시작하는 여유(박자). 1 이면 깨어 있는
// 박자와 그 직전 한 박자. 이 값이 없으면 안전은 조준이 걸린 뒤에만 말할 수 있는데, R2 의
// 황소는 3 박 중 2 박을 자므로 조준이 거의 없다 — 값이 붙은 길에 값을 말할 마음이 침묵했다.
// 측정(시드 1..6 × 6인격 = 36런): 이 채널 없이 R2 의 목표-안전 쌍은 3/36, 넣으면 19/36.
const PARK_ALLEY_RAY_WARN = 1;
// _parkAlleyRays(st): 황소에서 네 방향으로 뻗어 벽에서 멈추는 칸들. 공개 상태만 읽는다(C1).
// 조준(B.aim.lane)과 다른 물건이다 — 저것은 이미 약속된 돌진이고, 이것은 "저 동물이 달릴 수
// 있는 줄"이라는 예보다. 그래서 다른 몸에서 끊지 않는다: 앞의 몸이 비키면 줄은 그대로 산다.
function _parkAlleyRays(st) {
  const n = st.N, dyn = st.park && st.park.dyn, B = dyn && dyn.ents && dyn.ents[0];
  const set = new Set();
  if (!B) return set;
  for (const d of DIRS) {
    let x = B.key % n, y = (B.key / n) | 0;
    for (;;) {
      x += d.x; y += d.y;
      if (x < 0 || y < 0 || x >= n || y >= n) break;
      const k = y * n + x;
      if (st.wall.has(k)) break;
      set.add(k);
    }
  }
  return set;
}
// _parkAlleyRayCtx(P): 시계를 읽는 안전 채널. { live, rays }.
// RUNNER 전용이다 — reads 는 모듈 공용이라 가드가 새면 비-runner 측정 보드의 admits 와
// PARK_ALLEY_SHIPPABLE, 나아가 parkCrossings 의 셀 선택까지 같이 움직인다(Y50-MEASURE-BOARD-UNMOVED).
// 인접까지 사는 이유: 광선에 올라선 뒤 피하는 것은 PARK_ALLEY_TELEGRAPH 안에 이미 늦다.
function _parkAlleyRayCtx(P) {
  const st = P.st, park = st.park, dyn = park && park.dyn, D = dyn && dyn.alley;
  if (!park || !park.alley || !park.alley.runner || !D) return { live: false, rays: null };
  if (D.sleeping && D.wakeIn > PARK_ALLEY_RAY_WARN) return { live: false, rays: null };
  const rays = _parkAlleyRays(st);
  if (rays.has(_parkKey(st, st.pos[0]))) return { live: true, rays };
  const n = st.N, x = st.pos[0].x, y = st.pos[0].y;
  for (const d of DIRS) {
    const nx = x + d.x, ny = y + d.y;
    if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
    if (rays.has(ny * n + nx)) return { live: true, rays };
  }
  return { live: false, rays: null };
}
```

- [ ] **Step 4: ctx 의 두 반환 지점에 `ray` 를 싣는다**

`engine.js` `_parkAlleyCtx` 안. 먼저 `const Y = _parkAlleyYield(P);` 바로 다음 줄에 넣는다:

```javascript
  const ray = _parkAlleyRayCtx(P);
```

그다음 **두 반환을 모두** 고친다. aim 없는 쪽:

```javascript
  if (!aim) return { aim: null, laneSet: new Set(), targetWho: null, segSet: new Set(),
                     dist: new Array(n * n).fill(Infinity), onLaneAdj: false, reach: false, afford: false,
                     yieldKey: Y.yieldKey, takeKey: Y.takeKey, ray };
```

aim 있는 쪽 (마지막 `return {` 블록):

```javascript
    yieldKey: Y.yieldKey, takeKey: Y.takeKey, ray,
  };
```

- [ ] **Step 5: exports 에 세 심볼을 더한다**

`engine.js` 의 `PARK_ALLEY_DOZE, // y50 ...` 줄 **바로 아래**(현재 `24166`)에 넣는다:

```javascript
  PARK_ALLEY_RAY_WARN, // y50 — 안전이 도즈 시계를 미리 읽는 여유(박자)
  _parkAlleyRays, // y50 — 황소에서 뻗은 네 직선(벽에서 멈춤)
  _parkAlleyRayCtx, // y50 — 시계를 읽는 안전 채널 { live, rays }; runner 전용
```

- [ ] **Step 6: 통과를 확인한다**

```bash
TEST_GREP=Y50-RAY-CLOCK node engine.test.js
TEST_GREP=Y50-MEASURE-BOARD-UNMOVED node engine.test.js
```
Expected: 둘 다 PASS. 두 번째가 빨개지면 가드가 새는 것이다 — `park.alley.runner` 조건을 다시 봐라.

- [ ] **Step 7: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(y50): 안전이 황소의 도즈 시계를 읽는다 — 조준 없이도 직선을 본다"
```

---

### Task 3: 안전이 광선을 거부한다

**Files:**
- Modify: `engine.js:21223-21232` (`PARK_FIELD_MECHS.alley.reads.C`)
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Consumes: Task 2 의 `ctx.ray` (`{ live, rays }`)
- Produces: 없음 (`reads.C` 는 이미 등록돼 있다)

- [ ] **Step 1: 실패하는 테스트를 쓴다**

`engine.test.js` 파일 **맨 끝**에 붙인다:

```javascript
/* Y50-RAY-REFUSES — 광선 채널이 실제로 선호를 좁히는가. 모듈 facet 법칙 두 줄을 같이 못
   박는다: engaged 는 OR 로만 켜고(조준 채널이 꺼져 있어도 켜진다), prefer 는 좁히기만 한다
   (전부 거부되면 되돌린다 — 빈 집합을 내보내면 위 마음이 아래를 못 막는다). */
test('Y50-RAY-REFUSES: 임박한 광선 칸을 선호에서 빼고, 전부 빠지면 되돌린다', () => {
  const st = E._parkAlleyBuild({ ...E._parkAlleyCell(5), mazeRunner: true });
  const P = E.parkStart(st), M = E.PARK_FIELD_MECHS.alley, n = st.N;
  const B = st.park.dyn.ents[0], D = st.park.dyn.alley;
  st.wall = new Set();
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++)
    if (x === 0 || y === 0 || x === n - 1 || y === n - 1) st.wall.add(y * n + x);
  B.key = 7 * n + 7; B.aim = null;                  // 조준 없음 — 옛 채널은 꺼져 있다
  D.sleeping = false; D.wakeIn = 0;
  st.pos[0] = { x: 7, y: 5 };                       // 북쪽 광선 위

  let ctx = M.reads.ctx(P);
  assert.strictEqual(ctx.aim, null, '조준은 없다');
  assert.strictEqual(M.reads.C.engaged(P, ctx), true, '조준이 없어도 광선 채널이 안전을 켠다');
  let legal = E._parkLegal(P);
  let pref = M.reads.C.prefer(P, legal, ctx);
  const rays = E._parkAlleyRays(st);
  const stillOnRay = legal.filter(c => pref.has(c.k) && rays.has(c.key));
  assert.strictEqual(stillOnRay.length, 0,
    `광선 칸 ${stillOnRay.map(c => c.k).join(',')} 이 선호에 남아 있다`);
  assert.ok(pref.size > 0, '선호가 비면 안 된다');

  // 깊이 자면 옛 동작으로 돌아간다 — 광선 칸이 다시 선호에 든다
  D.sleeping = true; D.wakeIn = E.PARK_ALLEY_RAY_WARN + 1;
  ctx = M.reads.ctx(P);
  assert.strictEqual(M.reads.C.engaged(P, ctx), false, '깊이 자면 안전은 침묵한다');

  // 전부 광선이면 되돌린다 — 사방이 막힌 자리에서 빈 집합을 내보내지 않는다
  D.sleeping = false; D.wakeIn = 0;
  st.pos[0] = { x: 7, y: 6 };                       // 황소 바로 위, 네 이웃이 전부 광선/황소
  ctx = M.reads.ctx(P);
  legal = E._parkLegal(P);
  pref = M.reads.C.prefer(P, legal, ctx);
  assert.ok(pref.size > 0, '전부 거부되면 되돌려야 한다 — 빈 선호는 아래 마음을 못 막는다');
});
```

- [ ] **Step 2: 실패를 확인한다**

```bash
TEST_GREP=Y50-RAY-REFUSES node engine.test.js
```
Expected: FAIL — `조준이 없어도 광선 채널이 안전을 켠다` (engaged 가 false)

- [ ] **Step 3: `reads.C` 를 고친다**

`engine.js` 의 `reads.C` 블록 전체를 **이것으로 바꾼다**:

```javascript
    C: {
      // 두 채널의 OR. 옛 채널은 조준이 걸리고 레인 옆일 때(_parkAlleyCLive), 새 채널은 시연
      // 판에서 도즈 시계가 임박을 알릴 때. 모듈 facet 은 마음을 켤 수는 있어도 방향은 못
      // 돌린다 — prefer 아래에서 배송 태도의 선호를 교집합으로만 좁힌다.
      engaged: (P, ctx) => _parkAlleyCLive(P, ctx) || ctx.ray.live,
      prefer: (P, legal, ctx) => {
        const live = _parkAlleyCLive(P, ctx);
        const base = new Set();
        for (const c of legal) if (!live || !ctx.laneSet.has(c.key)) base.add(c.k);
        if (!base.size) for (const c of legal) base.add(c.k);
        if (!ctx.ray.live) return base;
        // 광선을 더 뺀다. 전부 빠지면 base 로 되돌린다 — 빈 선호는 _parkLexSet 의 "비지
        // 않을 때만 좁힌다"에서 통째로 무시되어, 안전이 말한 적 없는 것과 구별이 안 된다.
        const out = new Set();
        for (const c of legal) if (base.has(c.k) && !ctx.ray.rays.has(c.key)) out.add(c.k);
        return out.size ? out : base;
      },
    },
```

- [ ] **Step 4: 통과를 확인한다**

```bash
TEST_GREP=Y50-RAY-REFUSES node engine.test.js
TEST_GREP=Y50-RAY-CLOCK node engine.test.js
TEST_GREP=Y50-MEASURE-BOARD-UNMOVED node engine.test.js
```
Expected: 셋 다 PASS

- [ ] **Step 5: 기존 y50 게이트 12개를 확인한다**

```bash
TEST_GREP=Y50 node engine.test.js
```
Expected: `ALL PASS 15 (of 395 total; chunked run)` (기존 12 + 새 3)

- [ ] **Step 6: 커밋**

```bash
git add engine.js engine.test.js
git commit -m "feat(y50): 안전이 임박한 직선을 거부한다 — R2 에 값을 말할 마음이 생긴다"
```

---

### Task 4: R2 쌍 바닥을 게이트로 세운다

여기가 이 plan 이 존재하는 이유다. 앞의 셋은 배선이고, 이것이 **약속한 수치**다.

**Files:**
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Consumes: `E._parkReads`, `E._parkLexSet`, `E.parkStart/parkStep/parkOracleMove`, `E.PARK_PERSONAS`, `E.PARK_CAL_TURNS`, `require('./campaign.js').parkCrossings`
- Produces: 없음

- [ ] **Step 1: 바닥 게이트를 쓴다**

`engine.test.js` 파일 **맨 끝**에 붙인다:

```javascript
/* Y50-R2-GOAL-VS-SAFETY — 시연 판 R2 가 실제로 목표 vs 안전을 세우는가.
   상은 두 pref 가 양쪽 비지 않은 채 서로소일 때 그리고 그때뿐이다(2026-08-05 c67f5cf 의 법칙).
   그래서 표현율과 함께 서로소 수를 같이 찍는다 — 표현율만 보면 왜 오르내리는지 알 수 없다.
   기준선(처방 전, 시드 1..6 × 6인격 = 36런): R2 GC 3/36, 공동각성 22 상태 중 서로소 3, 완주 28.
   기대(처방 후): R2 GC 19/36, 공동각성 56 중 서로소 28, 완주 29.
   바닥은 15/36 · 완주 28 로 둔다 — 기대값이 아니라 기대값 아래의 여유선이다.
   느리다(약 65초): 인콘그루언스 스윕을 도는 parkCrossings 6회 + 36 완주 플레이다. */
test('Y50-R2-GOAL-VS-SAFETY: 시연 판 R2 에서 목표-안전 쌍이 15/36 이상 선다 (시드 1..6 × 6인격)', () => {
  const CAMP = require('./campaign.js');
  const ORDERS = [];
  (function perm(a, rest) {
    if (!rest.length) { ORDERS.push(a); return; }
    for (let i = 0; i < rest.length; i++) perm(a.concat(rest[i]), rest.slice(0, i).concat(rest.slice(i + 1)));
  })([], ['G', 'C', 'N']);
  const awardsGC = (reads, mv) => {
    const ok = ORDERS.filter(o => E._parkLexSet(reads, o).has(mv));
    if (!ok.length || ok.length === ORDERS.length) return false;
    const gFirst = ok.filter(o => o.indexOf('G') < o.indexOf('C')).length;
    return gFirst === ok.length || gFirst === 0;
  };
  const disjoint = (A, B) => ![...A].some(x => B.has(x));

  const runs = new Set();
  let complete = 0, both = 0, disj = 0, total = 0;
  for (let seed = 1; seed <= 6; seed++) {
    const cell = CAMP.parkCrossings(seed).find(x => x.slot === 'y50').playCell;
    for (const persona of E.PARK_PERSONAS) {
      total++;
      const key = seed + '/' + persona.join('>');
      const P = E.parkStart(E._parkAlleyBuild(cell));
      let turn = 0;
      while (!P.over) {
        const round = P.dest | 0;
        const reads = E._parkReads(P);
        turn++;
        if (round === 2 && reads.legal.length > 1) {
          const G = reads.atts.G, Cc = reads.atts.C;
          if (G.engaged && Cc.engaged && G.pref && Cc.pref && G.pref.size && Cc.pref.size) {
            both++;
            if (disjoint(G.pref, Cc.pref)) disj++;
          }
        }
        const mv = E.parkOracleMove(P, persona);
        if (turn > E.PARK_CAL_TURNS && round === 2 && awardsGC(reads, mv)) runs.add(key);
        E.parkStep(P, mv);
      }
      if (P.reason === 'complete') complete++;
    }
  }
  console.log(`  [Y50-R2-GOAL-VS-SAFETY] GC ${runs.size}/${total}런 · R2 공동각성 ${both} 상태 · 서로소 ${disj} · 완주 ${complete}/${total}`);
  assert.ok(runs.size >= 15, `R2 목표-안전 쌍이 ${runs.size}/${total}런 이다 — 바닥은 15`);
  assert.ok(complete >= 28, `완주가 ${complete}/${total} 이다 — 기준선 28 아래로 못 내려간다`);
});
```

- [ ] **Step 2: 돌려서 수치를 읽는다**

```bash
TEST_GREP=Y50-R2-GOAL-VS-SAFETY node engine.test.js
```
Expected: PASS, 그리고 `[Y50-R2-GOAL-VS-SAFETY] GC 19/36런 · R2 공동각성 56 상태 · 서로소 28 · 완주 29/36`

찍힌 수가 기대와 다르면 **그 수를 적어라. 바닥을 내리지 마라.** 15 미만이면 처방이 안 먹은 것이고, 그때는 `PARK_ALLEY_RAY_WARN` 을 0/2 로 재 보는 것이 spec §Open Questions 2 다.

- [ ] **Step 3: 커밋**

```bash
git add engine.test.js
git commit -m "test(y50): R2 목표-안전 바닥 15/36 을 게이트로 세운다 — 서로소 수도 같이 찍는다"
```

---

### Task 5: 회귀 스윕

**Files:** 없음 (측정만)

- [ ] **Step 1: 새 게이트 넷을 개별로 확인한다**

`test:fast` 는 fail-fast 라 한 샤드가 죽으면 나머지를 죽인다. 파일 끝의 새 테스트는 **앞 샤드가 먼저 죽으면 영영 안 돈다.** 그래서 먼저 개별로 돌린다.

```bash
for g in Y50-MEASURE-BOARD-UNMOVED Y50-RAY-CLOCK Y50-RAY-REFUSES Y50-R2-GOAL-VS-SAFETY; do
  echo "== $g"; TEST_GREP="$g" node engine.test.js | tail -2
done
```
Expected: 넷 다 `ALL PASS 1 (of 396 total; chunked run)`

- [ ] **Step 2: 새 게이트가 어느 샤드에 앉는지 기록한다**

```bash
TEST_GREP=Y50-R2-GOAL-VS-SAFETY node engine.test.js | head -1
```
`PASS <idx> ...` 의 `<idx>` 로 샤드 번호를 계산한다: `(idx - 1) % 8`. Task 6 의 결과 문서에 네 게이트의 idx·샤드를 표로 적는다. **그 샤드가 앞에서 죽으면 이 게이트는 전체 스윕에서 안 보인다** — 초록으로 착각하지 않기 위해 적는다.

- [ ] **Step 3: 8샤드 전수를 돌리고 첫 실패를 샤드별로 기록한다**

```bash
for i in 0 1 2 3 4 5 6 7; do
  echo "== s$i"; TEST_STRIDE=8 TEST_OFFSET=$i node engine.test.js 2>&1 | tail -3
done
```

`main` 에는 선재 red 가 있다(로스터 정리 미완). **델타로 판정한다** — 각 샤드의 첫 실패 **이름**이 이 브랜치 전과 같으면 회귀 없음이다. 이름이 바뀌면 그 하나만 파고든다.

- [ ] **Step 4: 세 지목 게이트를 개별로 확인한다**

```bash
for g in PARK-YARD-FROZEN CAMP-CROSS-SWEEP FIELD-REGISTRY-SURFACE; do
  echo "== $g"; TEST_GREP="$g" node engine.test.js | tail -2
done
```
Expected: 셋 다 PASS. `PARK-YARD-FROZEN` 이 빨개지면 **비-runner 기하를 건드린 것**이다 — 되돌린다.

- [ ] **Step 5: 커밋 (스윕에서 고칠 것이 나왔을 때만)**

```bash
git add -A
git commit -m "fix(y50): 회귀 스윕이 잡은 것을 고친다"
```

---

### Task 6: 결과 문서

**Files:**
- Create: `docs/superpowers/plans/2026-08-05-y50-round2-goal-vs-safety-results.md`
- Modify: `engine.js` `_parkAlleyRunnerStage` 헤더 주석(현재 `20558`-`20576`) — R2 문단에 실측 수치 한 줄

- [ ] **Step 1: 결과 문서를 쓴다**

아래 뼈대를 실제 수치로 채운다. **추정 금지 — 돌린 명령의 출력만 적는다.**

```markdown
# y50 R2 목표 vs 안전 — 실행 결과 (2026-08-05)

Plan: docs/superpowers/plans/2026-08-05-y50-round2-goal-vs-safety.md
Spec: docs/superpowers/specs/2026-08-05-y50-round2-goal-vs-safety-design.md

## 수치 (시드 1..6 × 6인격 = 36런, 보정창 2턴, live `mazeRunner` 셀)

| | 처방 전 | 처방 후 |
|---|---|---|
| R2 목표-안전 쌍 | 3/36 | ?/36 |
| R2 G·C 공동각성 | 22 상태 | ? 상태 |
| 그중 서로소 | 3 | ? |
| 완주 | 28/36 | ?/36 |
| 죽음 | 8 | ? |

## 측정 보드 불변 (Y50-MEASURE-BOARD-UNMOVED)

- admits 시드 1..40: 40/40 → ?
- `PARK_ALLEY_SHIPPABLE`: false → ?
- playCell sha256 (시드 1..6): `8f410ed1...` → ?

## 새 게이트의 idx 와 샤드

| 게이트 | idx | 샤드 `(idx-1)%8` | 그 샤드에 실제 출현 |
|---|---|---|---|

## 8샤드 첫 실패 (델타)

| 샤드 | 이 브랜치 전 | 이 브랜치 후 | 델타 |
|---|---|---|---|

## 안 고쳐진 것

- R1 의 안전-배려(CN)는 여전히 0/36. C·N 공동각성 0 — 별개 병이고 별개 처방이다.
- 라운드 순도: R0 에 GC·CN 유입, R1 의 GC 증가. 실측값을 적는다.
- 캡 소진 런 수. 죽음이 여기로 옮겨간 것이지 사라진 게 아니다.
```

- [ ] **Step 2: 엔진 헤더 주석에 한 줄을 더한다**

`engine.js` 의 `_parkAlleyRunnerStage` 위 세 라운드 선언 블록에서 `ROUND 2  GOAL vs SAFETY` 문단 끝에 실측을 붙인다 (`?` 는 Task 4 가 찍은 실제 수로 바꾼다):

```javascript
     //   MEASURED (시드 1..6 × 6인격 = 36런, 보정창 2턴, live 셀): 도즈 시계를 읽는 안전
     //   채널(PARK_ALLEY_RAY_WARN) 전 GC 3/36, 후 GC ?/36. 공동각성 22->?, 서로소 3->?.
```

- [ ] **Step 3: 메모리 갱신**

`~/.claude/projects/.../memory/` 에 이번에 배운 것을 한 파일로 남기고 `MEMORY.md` 에 한 줄을 더한다. 후보(둘 다 재사용될 법칙이다):
- 조는 위험은 조준 기반 게이트로 못 잰다 — 공개 시계를 읽는 두 번째 채널이 필요하다
- `PARK_FIELD_MECHS.*.reads` 는 모듈 공용이라 runner/live 전용 처방엔 가드가 필수다 (안 그러면 셀 선택까지 움직인다)

- [ ] **Step 4: 커밋**

```bash
git add docs/superpowers/plans/2026-08-05-y50-round2-goal-vs-safety-results.md engine.js
git commit -m "docs(y50): R2 처방의 실측 결과를 남긴다 — 안 고쳐진 것도 함께"
```

---

## Self-Review

**1. Spec coverage**

| spec 요구 | 태스크 |
|---|---|
| 광선 정의 (네 방향, 벽 정지, 몸에서 안 끊김) | Task 2 Step 3 `_parkAlleyRays` |
| 임박 정의 (`!sleeping \|\| wakeIn <= 1`) | Task 2 Step 3 `_parkAlleyRayCtx` |
| 각성 조건 (광선 위 또는 인접) | Task 2 Step 3 + Step 1 테스트 |
| 선호 (lane 거부 ∩ 광선 거부, 되돌림 두 단) | Task 3 Step 3 + Step 1 테스트 |
| runner 가드 | Task 1(핀) + Task 2 Step 3 + Task 3 Step 4 |
| R2 GC ≥ 15/36 | Task 4 |
| 완주 ≥ 28/36 | Task 4 |
| R0 GN = 36/36 유지 | **Task 5 Step 3 전수 스윕에 의존** — 전용 단언은 없다. 기존 `Y50-ALLEY-*` 가 이 값을 직접 안 잰다. 결과 문서(Task 6)에 실측으로 적는다. |
| admits 40/40 · SHIPPABLE false · playCell 바이트 동일 | Task 1 |
| 게이트 회귀 없음 | Task 5 |

**2. Placeholder scan** — 결과 문서(Task 6)의 `?` 는 의도된 빈칸이다. 그 외 TBD·"적절히 처리" 없음. 모든 코드 스텝에 실제 코드 블록이 있다.

**3. Type consistency** — `_parkAlleyRayCtx` 는 `{ live, rays }` 를 반환하고 `ctx.ray.live` / `ctx.ray.rays` 로만 읽힌다(Task 3). `rays` 는 `live === false` 일 때 `null` 이고, `prefer` 는 `ctx.ray.live` 를 먼저 보고 나서만 `rays` 를 만진다 — null 역참조 없음. `_parkAlleyRays(st)` 는 `st` 를, `_parkAlleyRayCtx(P)` 는 `P` 를 받는다(다르다, 테스트가 둘 다 그렇게 부른다).
