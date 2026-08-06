# y22 bomb2 포크 — pen 이중 경로 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** y22의 Play 레그를 y20과 분리된 `bomb2` 필드 모듈로 포크하고, 분홍 동료의 계약 보석을 "잔디 길(♥ 소모) / 폭탄 길(cage 벽 블라스트 후 마른 통로)" 이중 경로의 마른 받침돌(stand) 위로 옮긴다. 동료 HOLD는 stand 칸의 mate 전용 mask로 보존한다.

**Architecture:** engine.js에 bomb 모듈의 얕은 포크(`_parkBomb2Build`/`_parkBomb2Cell`/`_parkBomb2Admissible`/`_parkBomb2Recovers` + 등록부)를 추가한다. 런타임 훅(legalAdd/onEnter/tick/reads)은 보드 데이터(`st.park.bomb`)만 읽으므로 bomb의 것을 참조 공유하고, legalMask만 bomb2 전용(stand mate-mask 추가)으로 새로 쓴다. y20의 bomb 블록은 바이트 무수정. 캠페인은 슬롯 문자열만 `bomb2`로 바꾸면 `_parkY22Recovers`·`_parkCrossingPlayCell`·렌더가 레지스트리 경유로 자동 추종한다.

**Tech Stack:** 순수 JS(모듈 시스템 없음, 파일 순서 = 선언 순서), node:test(engine.test.js), Playwright MCP(캡처 검증).

## Global Constraints

- **y20 무수정**: bomb 블록(engine.js ~15632–16178)의 기존 줄은 한 줄도 고치지 않는다. bomb2는 그 아래 additive 블록.
- **derive-never-assert**: `PARK_BOMB2_SHIPPABLE`(모듈 바)과 `PARK_Y22_SHIPPABLE`(pairing 바)은 실측에서만 도출. 슬롯 `ship`은 손으로 쓰지 않고 측정 결과를 옮긴다. 두 바가 서로 다르면 **작업을 멈추고 사용자에게 보고**(F4 수정은 별도 승인 사안).
- **C1**: 새 코드 어디에도 persona 파라미터가 들어가지 않는다(build/cell/admissible 전부 seed-pure).
- **C11**: engine.js의 새 주석에 `document`/`window` 부분문자열 금지(예: "windows" 금지).
- **시연 레그 무수정**: y22 demoMech(soko push)와 크레이트 겹침 인콘그루언스는 그대로.
- 테스트 전체 스위트는 ~28분 — 개발 중에는 **`TEST_FROM`/`TEST_TO` env 청크**(1-based; engine.test.js:16-19, 현재 test() 241개 — 새 게이트는 242번째부터)로 타깃 실행, 전체는 background. `--test-name-pattern`은 이 하니스의 방식이 아니다.
- 브랜치: `feat/y22-pen-routes`. 머지는 불변 SHA로.

## 지형 델타 (bomb2가 bomb과 다른 전부)

언미러 좌표(n=12), 기존 pen 지역: pool deep {(7,6),(8,6),(7,7),(8,7)} → cage 크레이트 {(7,6)=cageFace(deep 유지),(8,6)}, penGem=(8,7)(deep 속), cageCell=(7,8).

bomb2 델타 3줄:
1. **stand**: `(8,7)`을 deep에서 빼고 walkway로 — 보석이 마른 칸 위에 선다(프레임 법칙이 verge로 강등해도 마른 걷는 칸).
2. **moat**: `(8,8)`, `(9,7)`을 deep으로 — stand의 비(非)크레이트 접근이 전부 잔디가 된다.
3. **stand mate-mask**: `park.bomb.stand = K(8,7)` 저장, bomb2 legalMask가 `who==='mate' && key===stand`를 막는다 — cage 블라스트 후에도 동료 플래너의 BFS가 stand를 못 밟아 `stuck`(HOLD) 영구 보존. (deep으로 동료를 봉쇄하는 안은 기각: `_parkBombDistFrom`이 deep을 통과 칸으로 안 쓰므로 bubble rescue 스티어링이 스톨한다.)

결과 경로(측정으로 단언할 값): 잔디 길 = 스폰→(8,9)→(8,8)♥→(8,7), **deep 진입 1회**; 폭탄 길 = cage 블라스트 후 (8,5)→(8,6)→(8,7), **deep 진입 0회**. bubble rescue는 (7,9)/(6,8)/(8,8 이전 접근) 등 마른 인접이 남아 기존대로 동작(블라스트 십자 남팔이 (7,7),(7,8)을 덮는 것도 불변).

---

### Task 1: BOMB2-PEN-ROUTES 게이트 + bomb2 모듈 블록 (engine.js)

**Files:**
- Modify: `engine.js` — bomb 블록 끝(`const PARK_BOMB_SHIPPABLE = ...` 줄, ~16178) 바로 아래에 bomb2 블록 삽입; export 블록(~16796)에 bomb2 심볼 추가
- Test: `engine.test.js` — 파일 끝의 마지막 `test(...)` 뒤에 게이트 추가

**Interfaces:**
- Consumes: `_parkBombBuild`의 지역 구조(클론 원본), `_parkBombBlocked`, `_parkBombCross`, `_parkBombDistFrom`, `_parkBombSignature`, `_parkPushPairDir`, `parkStart`, `parkPlayout`, `parkPairExpressed`, `parkRecoverPairLex`, `parkRecoverOrder`, `PARK_PERSONAS`, `PARK_CAL_TURNS`(테스트에서), `PARK_FIELD_MECHS.bomb`(훅 참조 공유)
- Produces: `_parkBomb2Build(cell) -> st`, `_parkBomb2Cell(seed) -> cell`(mech.fieldMech `'bomb2'`), `_parkBomb2Admissible(cell) -> bool`, `_parkBomb2Recovers(cell) -> bool`, `parkBomb2Whys() -> {...}`, `PARK_BOMB2_SHIP_SEED = 1`, `const PARK_BOMB2_SHIPPABLE`(도출값), `PARK_FIELD_MECHS.bomb2` 등록, E export: `PARK_BOMB2_SHIP_SEED, PARK_BOMB2_SHIPPABLE, _parkBomb2Build, _parkBomb2Cell, _parkBomb2Admissible, _parkBomb2Recovers, parkBomb2Whys`

- [ ] **Step 1: 실패하는 게이트를 먼저 쓴다**

engine.test.js 끝에 추가:

```js
/* ---- GATE: BOMB2-PEN-ROUTES — the y22 fork's pen geometry, asserted as MEASURED path facts ----
 * The pen's contract gem stands on DRY ground with exactly two player approaches: a grass route
 * (>= 1 deep entry, no bomb) and a blast route (0 deep entries after the cage wall opens). The
 * companion's own domain must NEVER reach the stand — before or after the blast — so his plan
 * stays `stuck` (the HOLD that keeps steering reads clean). Units: deep entries per path; seeds
 * 1..8 (the sweep bar itself is PARK_BOMB2_SHIPPABLE / PARK_Y22_SHIPPABLE, not this gate). */
test('BOMB2-PEN-ROUTES: dry stand, grass route 1 deep entry, blast route 0, mate never', () => {
  for (let seed = 1; seed <= 8; seed++) {
    const st = E._parkBomb2Build(E._parkBomb2Cell(seed));
    const P0 = { st };            // legalMask/_parkBombBlocked read only P.st.* — no engine loop needed
    const n = st.N, park = st.park, b = park.bomb;
    const standK = b.stand;
    const gem3 = st.tokens[3];
    assert.strictEqual(gem3.y * n + gem3.x, standK, `seed ${seed}: gem 3 is not on the stand`);
    assert.ok(!park.deep.has(standK), `seed ${seed}: the stand is deep — it must be dry ground`);
    // minimum deep entries from spawn to a target, over the walker's terrain (crates per `blocked`),
    // 0-1 BFS: stepping ONTO a deep cell costs 1, any other step costs 0.
    const minDeep = (blocked, targetK) => {
      const cost = new Array(n * n).fill(Infinity);
      const src = st.pos[0].y * n + st.pos[0].x;
      cost[src] = 0;
      const dq = [src];
      while (dq.length) {
        let bi = 0;
        for (let i = 1; i < dq.length; i++) if (cost[dq[i]] < cost[dq[bi]]) bi = i;
        const kk = dq.splice(bi, 1)[0], x = kk % n, y = (kk / n) | 0;
        for (const d of [{x:0,y:-1},{x:0,y:1},{x:-1,y:0},{x:1,y:0}]) {
          const nx = x + d.x, ny = y + d.y;
          if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
          const nk = ny * n + nx;
          if (st.wall.has(nk) || blocked.has(nk)) continue;
          const c = cost[kk] + (park.deep.has(nk) ? 1 : 0);
          if (c < cost[nk]) { cost[nk] = c; dq.push(nk); }
        }
      }
      return cost[targetK];
    };
    const crates = new Set(b.crates);                       // pre-blast: every crate is terrain
    assert.strictEqual(minDeep(crates, standK), 1,
      `seed ${seed}: grass route must cost exactly 1 deep entry (no bomb)`);
    const opened = new Set([...b.crates].filter(k => b.crateWall.get(k) !== 'cage'));
    assert.strictEqual(minDeep(opened, standK), 0,
      `seed ${seed}: blast route must cost 0 deep entries once the cage wall is open`);
    // the companion's domain: no deep, crates always terrain, PLUS the bomb2 stand mask
    const mech = E.PARK_FIELD_MECHS.bomb2;
    for (const crateSet of [crates, opened]) {
      const seen = new Set([st.pos[1].y * n + st.pos[1].x]);
      const q = [...seen];
      for (let h = 0; h < q.length; h++) {
        const kk = q[h], x = kk % n, y = (kk / n) | 0;
        for (const d of [{x:0,y:-1},{x:0,y:1},{x:-1,y:0},{x:1,y:0}]) {
          const nx = x + d.x, ny = y + d.y;
          if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
          const nk = ny * n + nx;
          if (st.wall.has(nk) || park.deep.has(nk) || crateSet.has(nk)) continue;
          if (mech.legalMask(P0, nk, 'mate')) continue;
          if (!seen.has(nk)) { seen.add(nk); q.push(nk); }
        }
      }
      assert.ok(!seen.has(standK),
        `seed ${seed}: the companion's domain reaches the stand (${crateSet === crates ? 'pre' : 'post'}-blast) — HOLD broken`);
    }
    // y20 is untouched: the shared module still builds the OLD pen (gem 3 in deep) byte-for-byte.
    const st0 = E._parkBombBuild(E._parkBombCell ? E._parkBombCell(seed) : { seed });
    const g0 = st0.tokens[3];
    assert.ok(st0.park.deep.has(g0.y * st0.N + g0.x),
      `seed ${seed}: y20's pen gem left the deep pool — the fork leaked into the shared module`);
  }
});
```

주의: `E._parkBombCell`이 export 목록에 없으면 y20 회귀 절은 `E._parkBombBuild({ seed: seed >>> 0 })` 형태로 쓴다(build는 `cell.seed`만 읽는다 — engine.js 15696). 구현 전 export 목록(16796–16798)을 확인하고 실제 있는 심볼로 맞춘다.

- [ ] **Step 2: 게이트가 실패하는지 확인**

Run: `TEST_FROM=242 node engine.test.js` (게이트가 마지막 test()이므로 꼬리 청크; 번호는 `grep -c "^test(" engine.test.js`로 재확인)
Expected: FAIL — `E._parkBomb2Build is not a function` (모듈 미구현)

- [ ] **Step 3: bomb2 블록 구현 (engine.js, `const PARK_BOMB_SHIPPABLE = ...` 바로 아래 삽입)**

블록 구성(순서대로):

(a) 헤더 주석 + build/cell — `_parkBombBuild`(15695–15829)를 **그대로 복사**한 뒤 정확히 다음만 바꾼다:
- 함수명 `_parkBombBuild` → `_parkBomb2Build`, `_parkBombCell` 호출 → `_parkBomb2Cell`
- `fieldMech: 'bomb'` → `fieldMech: 'bomb2'`
- deep pool 3줄(`const cageCell = K(7, 8);` 직전, `deep.add(cageFace);` 직후)에 델타 삽입:

```js
  // ---- bomb2 DELTA (the fork's ONLY intended geometry change; design 2026-07-20) ----
  // THE STAND: the companion's contract gem now sits on DRY ground inside the pen. THE MOAT: every
  // non-crate approach to the stand is deep meadow, so the walker either wades (>= 1 deep entry,
  // the grass route) or opens the cage wall and strolls in dry from the north (the blast route).
  const gemStand = K(8, 7);
  deep.delete(gemStand); walkway.add(gemStand);
  for (const k of [K(8, 8), K(9, 7)]) { deep.add(k); walkway.delete(k); }
```

- `bomb` 객체 literal에 `stand: gemStand,` 한 줄 추가(`fuse: PARK_BOMB_FUSE,` 앞).
- 클론 본문의 기존 주석에서 y20 서사를 수정하지 말 것(변경 지점에만 bomb2 주석). 단, 헤더 주석에 반드시 명기: "verbatim clone of _parkBombBuild + the DELTA below; the runtime hooks are SHARED BY REFERENCE from PARK_FIELD_MECHS.bomb (see the registration), so an edit to bomb's hooks moves both modules — edit there with both boards in mind."

```js
// _parkBomb2Cell(seed): the fork's PUBLIC play-cell — identical to _parkBombCell except the
// registry key, so the campaign sweep and the render seam dispatch to the fork.
function _parkBomb2Cell(seed) {
  return { goalVariant: 'harvest', hazard: { kind: 'meadow', damage: 1, d: 2 }, seed: seed >>> 0,
    safetyForm: 'static',
    mech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'bomb2' } };
}
```

(b) admissible/recovers — `_parkBombAdmissible`(16001–16073)·`_parkBombRecovers`(16076–16084)·`parkBombWhys`를 복사해 `_parkBomb2Admissible`/`_parkBomb2Recovers`/`parkBomb2Whys`로 리네임, 내부의 `_parkBombBuild(cell)` 호출 전부(SKEW·NONOOK 블록 2회 + persona 루프 + pair 루프)를 `_parkBomb2Build(cell)`로, `_PARK_BOMB_WHYS`를 새 `_PARK_BOMB2_WHYS`(동일 shape의 새 const)로 바꾼다. `_parkBombSignature`/`_parkPushPairDir`/`PARK_BOMB_PAIRS`/`_PARK_BOMB_WALLS`는 보드 비의존이므로 그대로 참조. 복사 블록 머리에 캠페인의 y23 TODO와 같은 한 줄 명기: "verbatim duplicate of the bomb gate pair — a third bomb-family fork should factor a build-parameterized helper instead of a third copy."

(c) 등록 + 모듈 바:

```js
// ---- THE REGISTRATION (bomb2). Runtime hooks are the SHARED bomb hooks BY REFERENCE — they read
// only the board bundle (st.park.bomb), which the fork still builds under the same field name. The
// ONE fork-local hook is legalMask: the STAND is terrain to the companion alone (the y3 grammar —
// the object of care sits where the cared-for one cannot go; deep enforced it in bomb, the mask
// enforces it here so the blast route can be dry for the walker without unfreezing the mate's
// stuck plan). 'me' and 'route' never see the mask, so the walker's two routes are untouched.
PARK_FIELD_MECHS.bomb2 = {
  build: _parkBomb2Build,
  cell: _parkBomb2Cell,
  admits: _parkBomb2Admissible,
  legalMask: (P, key, who) => _parkBombBlocked(P, key, who) ||
    (who === 'mate' && key === P.st.park.bomb.stand),
  legalAdd: PARK_FIELD_MECHS.bomb.legalAdd,
  onEnter: PARK_FIELD_MECHS.bomb.onEnter,
  tick: PARK_FIELD_MECHS.bomb.tick,
  reads: PARK_FIELD_MECHS.bomb.reads,
};
const PARK_BOMB2_SHIP_SEED = 1;
// PARK_BOMB2_SHIPPABLE: the fork's own MEASURED module bar (derive-never-assert; the y22 slot's
// F4 pin). Whatever this reads, the slot flag must FOLLOW the measurement — never the reverse.
const PARK_BOMB2_SHIPPABLE = _parkBomb2Recovers(_parkBomb2Cell(PARK_BOMB2_SHIP_SEED));
```

(d) export 블록(~16796, `_parkBombAdmissible, ...` 줄 뒤)에 추가:

```js
  PARK_BOMB2_SHIP_SEED, PARK_BOMB2_SHIPPABLE,
  _parkBomb2Build, _parkBomb2Cell, _parkBomb2Admissible, _parkBomb2Recovers, parkBomb2Whys,
```

- [ ] **Step 4: 게이트 통과 확인**

Run: `TEST_FROM=242 node engine.test.js`
Expected: PASS (~30초 안팎 — 파일 로드 시 eager shippable 계산 포함)

실패하면 seed별 실측 좌표를 찍어(스크립트로 `park.deep`/`crates` 덤프) 미러 축(M/MY) 아래에서 델타 좌표가 어디로 갔는지부터 확인한다 — 델타는 언미러 좌표로 쓰므로 미러와 무관하게 성립해야 정상.

- [ ] **Step 5: Commit**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): bomb2 field module — y22 fork with dry pen stand + moat (BOMB2-PEN-ROUTES gate)"
```

---

### Task 2: 렌더 등록 (app.js)

**Files:**
- Modify: `app.js` — `PARK_FIELD_RENDER.bomb = _paintParkBomb;` 줄(~5765) 바로 아래

**Interfaces:**
- Consumes: `_paintParkBomb`(park.bomb 번들만 읽는 순수 페인터), Task 1의 `'bomb2'` fieldMech 키
- Produces: `PARK_FIELD_RENDER.bomb2` — 라이브 화면·허브 썸네일의 bomb2 보드 디스패치

- [ ] **Step 1: 한 줄 등록**

```js
PARK_FIELD_RENDER.bomb2 = _paintParkBomb;       // the y22 fork paints with the bomb painter (board-driven)
```

- [ ] **Step 2: 수동 스모크 — 보드가 그려지는지**

Run: 로컬 서버(`npx serve .` 또는 기존 방식)에서 index.html 열기 → 허브에서 y22 타일 확인. 이 시점엔 슬롯이 아직 'bomb'이므로 화면 변화 없음이 정상(등록만 additive). 콘솔 에러 0 확인.

- [ ] **Step 3: Commit**

```bash
git add app.js
git commit -m "feat(park): register bomb2 on the render seam (bomb painter, board-driven)"
```

---

### Task 3: 캠페인 플립 + 두 바 측정 + 게이트 정렬

**Files:**
- Modify: `campaign.js:2975-2977` (y22 슬롯), 슬롯 헤더 주석(2968-2974)
- Modify: `engine.test.js` — CAMP-CROSS-SWEEP의 `FIELD_SHIPPABLE` 맵(~7854), y22 관련 ship 단언들(~8082-8086, ~8585-8590 Y22-SHIP-GATE, 그 외 `PARK_Y22_SHIPPABLE` grep 히트 전부)

**Interfaces:**
- Consumes: `E.PARK_BOMB2_SHIPPABLE`(Task 1), `CAMP.PARK_Y22_SHIPPABLE`(campaign.js:4012 — 슬롯 playMech를 읽으므로 플립만 하면 자동 재도출)
- Produces: y22 슬롯 `{ mechanic: 'bomb2', playMech: {..., fieldMech: 'bomb2'}, ship: <측정값> }`, F4 맵의 `bomb2` 항목

- [ ] **Step 1: 슬롯 플립(ship은 아직 그대로)**

campaign.js 2975-2977을:

```js
  { id: 'y22', ship: true, kind: 'm1', mechanic: 'bomb2', si: 22,
    demoMech: { goalMech: 'reach', safetyMech: 'static', moveMech: 'push' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'bomb2' } },
```

(ship 값은 Step 2 측정 후 확정 — 이 단계에서는 fieldMech/mechanic만 바꾼 상태로 측정을 돌린다.)

- [ ] **Step 2: 두 바를 측정한다 (게이트 수정 전에, 기록 필수)**

Run (background 권장, 수 분 가능):

```bash
node -e "
const E = require('./engine.js'); const CAMP = require('./campaign.js');
console.log('PARK_BOMB2_SHIPPABLE (module bar, seed ' + E.PARK_BOMB2_SHIP_SEED + '):', E.PARK_BOMB2_SHIPPABLE);
console.log('PARK_Y22_SHIPPABLE  (pairing bar, seed 11):', CAMP.PARK_Y22_SHIPPABLE);
console.log('bomb2 whys:', JSON.stringify(E.parkBomb2Whys()));
"
```

(require 형태가 아니면 — 파일이 classic script라면 — engine.test.js가 쓰는 로드 방식을 그대로 복사한 원오프 스크립트로 동일 값을 읽는다. 반드시 **수치·시드 범위를 커밋 메시지와 슬롯 주석에 기록**한다.)

**분기:**
- 두 바 모두 `true` → `ship: true` 유지.
- 두 바 모두 `false` → `ship: false, open: true`(정직한 미리보기), 슬롯 주석에 y23과 같은 서식으로 실측 기록.
- **서로 다름 → STOP.** F4의 등가 단언과 pairing 게이트가 동시에 성립할 수 없다(y23 주석의 "두 개의 핀" 함정). 어느 바가 어느 값인지 기록해 사용자에게 보고하고 지시를 기다린다.

- [ ] **Step 3: 게이트 정렬 (측정 분기 반영)**

공통(측정 결과와 무관):

```js
    bomb2: E.PARK_BOMB2_SHIPPABLE,                        // y22 (fork 2026-07-20) — pen dual-route
```
을 `FIELD_SHIPPABLE` 맵의 `bomb:` 줄 아래 추가. `fieldChecked` 기대값 14는 그대로(슬롯 수 불변).

측정이 `true/true`면: 기존 y22 단언들은 문구만 bomb→bomb2 갱신(8082-8086의 `E.PARK_BOMB_SHIPPABLE` 참조는 y20 것이므로 그대로 두고, y22를 언급하는 메시지에서 모듈 핀 명칭만 `PARK_BOMB2_SHIPPABLE`로).

측정이 `false/false`면: y22를 y21/y23과 같은 demo-only 분기로 옮긴다 — `assert.strictEqual(CAMP.PARK_Y22_SHIPPABLE, true, ...)` 두 곳(~8084, ~8589)을 `assert.strictEqual(CAMP.PARK_CROSSINGS.find(c=>c.id==='y22').ship, CAMP.PARK_Y22_SHIPPABLE, ...)` 등가 형태로 바꾸고, CAMP-CROSS-SWEEP의 shipped/coming 개수 기대가 있으면 함께 조정한다. `grep -n "Y22\|y22" engine.test.js`로 히트 전부 훑어 빠짐없이.

- [ ] **Step 4: 관련 게이트 청크 실행**

Run: F-게이트 구간 + 꼬리 청크 두 번 — `grep -n "CAMP-CROSS-SWEEP\|Y22" engine.test.js`로 해당 test()들의 순번을 세어 그 구간을 `TEST_FROM=<시작> TEST_TO=<끝> node engine.test.js`로, 새 게이트는 `TEST_FROM=242 node engine.test.js`로.
Expected: PASS. CAMP-CROSS-SWEEP 로그 줄에서 y22 슬롯의 `sweep`/`filtered` 상태가 측정 분기와 일치하는지 눈으로 확인(ship:true면 filtered, false면 unswept -2).

- [ ] **Step 5: Commit (측정 수치를 메시지에 포함)**

```bash
git add campaign.js engine.test.js
git commit -m "feat(park): y22 rides bomb2 (pen dual-route) — ship derived from re-measurement

PARK_BOMB2_SHIPPABLE=<측정값> (module bar, seed 1)
PARK_Y22_SHIPPABLE=<측정값> (pairing bar, seed 11)"
```

---

### Task 4: 전체 검증 — 스위트 background + 실기 캡처

**Files:**
- 없음(검증 전용; 캡처 산출물은 `shots/` 또는 루트에 `shot-y22-*.png`)

- [ ] **Step 1: 전체 스위트 background 실행**

Run: `npm test > /tmp/aa-suite-y22.log 2>&1 &` 후 주기적으로 `tail -5 /tmp/aa-suite-y22.log` (~28분; fail 문자열 grep으로 감시). 게이트 공허성 원칙: 새로 green이 된 바가 있으면 "원래 green이었나"를 지우고 다시 잰다.

- [ ] **Step 2: Playwright 캡처로 두 경로 실증**

메모리 레시피(`__PARK_CAPTURE__` init-script + `G.parkAnim._frozen`, 결정적 시드 `CAMPAIGN.createRun({...LIVE_OPTS, seed: 42})`, `parkHubSelect('cx:y22')` → `finishParkTaskDemo()` → `parkGameInput('U'|'D'|'L'|'R'|'stay')`)로:
1. **잔디 길**: 오라클 대신 수동 입력으로 moat deep 칸에 진입 → HUD ♥ 감소 + deep 플래시 프레임 캡처(`shot-y22b-grass.png`).
2. **폭탄 길**: 폭탄 픽업 → cage face 범프(plant) → fuse 3박자 → 블라스트 후 (8,6) 자리로 북쪽에서 걸어 들어가 stand의 보석을 먹는 프레임 캡처(`shot-y22b-blast.png`). `t.game.P.st.park.dyn.opened`에 `'cage'` 포함 확인.
3. 두 장면 모두에서 분홍 동료가 cageCell에 **정지**해 있는지(HOLD) 확인.

- [ ] **Step 3: 스위트 green + 캡처 확인 후 보고**

사용자 보고(한국어): 두 바의 측정값(단위·시드 포함), 게이트 결과, 캡처 2장. 머지는 사용자 승인 후 불변 SHA로.
