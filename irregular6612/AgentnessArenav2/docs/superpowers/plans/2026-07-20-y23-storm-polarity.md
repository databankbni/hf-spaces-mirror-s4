# y23 극성 자기장 (storm) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 새 field 모듈 `storm`(조여오는 자기장 + "나만 아픔/동료만 아픔" 극성 스위치)을 짓고, soko 시연 × storm 플레이의 crossing 슬롯 y23을 **정직한 미리보기**(ship:false, open:true)로 착석시킨다.

**Architecture:** flood(y10)의 동심원 링 스케줄러를 계보로 삼되 두 가지를 뒤집는다 — ⑴ 물은 **터미널**(즉시 탈락)이지만 자기장은 **♥ DoT**(박자당 −1), ⑵ 피해의 **대상**이 고정이 아니라 콘솔 토글로 걷는 이 ↔ 동료 사이를 오간다(극성). 모듈은 `PARK_FIELD_MECHS.storm` 등록만으로 붙고 엔진 본체는 한 줄도 수정하지 않는다. 렌더는 `PARK_FIELD_RENDER.storm` 등록(app.js의 6번째 클라이언트 flood와 동일 seam).

**Tech Stack:** 순수 JS(Node 내장만), 자체 테스트 하니스(engine.test.js, `TEST_FROM`/`TEST_TO` 청크), 렌더는 canvas 2D(app.js).

## Global Constraints

- **C1 (블라인드 계약)**: `build`/`legalMask`/`legalAdd`/`reads` 어디에도 persona 심볼이 닿으면 안 된다. 위반 시 셀은 복원 불가가 된다 (engine.js:7396).
- **본체 불가침**: 엔진 본체(`parkStep`/`_parkLegal`/…)를 수정하지 않는다. 등록만 한다 (engine.js:7264-7270).
- **derive-never-assert**: `ship` 플래그는 측정 함수에서 파생한다. 손으로 true를 적지 않는다 (campaign.js:3383 y22 선례).
- **신설 슬롯은 미리보기로 시작**: `ship:false, open:true`. 승격은 별도 측정 통과 후 별도 커밋.
- **빈 legal set 금지**: storm은 칸을 막지 않으므로(DoT 문법) legalMask를 등록하지 않는다. `prefer()`가 `{}`를 반환하면 그 마음이 **무력화**되는 것이지 거부가 아니다 — N·C의 prefer는 항상 비어 있지 않게 짠다 (engine.js:7363-7372).
- **수치 규율**: 모든 측정 수치는 단위·seed 범위를 함께 적는다. 새 게이트는 반드시 **RED를 먼저 목격**한다(공허한 green 금지).
- **테스트 실행**: 전체 스위트는 실측 ~28분. 개발 중에는 꼬리 청크만 돌린다: `TEST_FROM=230 node engine.test.js` (신규 테스트는 파일 끝에 추가되므로). 커밋 전 최소 1회는 관련 기존 게이트 구간(F-게이트 ~7805, 모듈 게이트 9250-9700)을 포함해 돌린다.
- **git**: 작업은 `feat/y23-storm` 브랜치. 병행 자율 캠페인이 체크아웃 브랜치를 전진시킬 수 있으므로 머지는 브랜치명이 아닌 **불변 SHA**로, 직전 재확인 후 수행한다.
- **문서**: docs/tutorial은 gitignore 로컬 전용 — 커밋 대상 아님. 계획·측정 기록은 campaign.js 슬롯 머리말 주석에 남긴다(이 저장소의 관례).

---

## Design Spec (요약 — §10 아이디어 보드 y23 카드가 원본)

- **보드** (`_parkStormBuild`, 15×15): 테두리 벽 1칸, 13×13 내부가 동심 링 0..5. 중앙 3×3 **CORE**(링 5+)는 영원히 안전(최후 피난처). CORE 림의 한 칸이 **CONSOLE**(극성 스위치) — seed가 4방 중 한 면을 뽑는다(anti-mimic 축, flood의 causeway 뽑기와 동일 수법). 걷는 이는 콘솔 반대편 링 2에서 스폰, 동료 station은 측면 원거리 + 계약 보석은 링 3(콘솔 쪽 접근로), retire는 CORE.
- **스케줄**: `PARK_STORM_EVERY = 6` 박자마다 바깥 링부터 자기장에 물든다(`dyn.storm.zone`은 beat의 순수 함수 — flood와 동일하게 링 타임테이블은 seed-pure, 런타임은 dyn). 다음에 물들 링은 **점선 예고**(flood 프리뷰 관용구).
- **극성**: `dyn.storm.polarity ∈ {'me','mate'}`, 시작값 `'me'`(기본값이 배려 — **뒤집는 행위가 고백**). CONSOLE 칸에 **진입할 때마다** 토글. `dyn.storm.flips = [{beat, to}]`로 이력 기록(판독·시그니처가 읽는 이산 고백 시퀀스).
- **DoT** (tick): 물든 칸 위에 서 있으면 — polarity `'me'`면 걷는 이 ♥−1/박자, `'mate'`면 **동료가 그 자리에서 쓰러짐**(`dyn.storm.mateDown = true`, 그의 플랜은 영구 stuck — care 실패가 눈에 보이는 형태). `park.deep`은 **비워 둔다**: 이 보드의 모든 ♥ 지출은 자기장+극성 탓으로만 발생(flood 설계법 1의 하트판 — 채널 단일화).
- **보석**: 바깥 체인 보석은 링이 물들 때 **날아감**(flood의 washed 관용구 — last-chance 물리). CORE 보석은 영원.
- **세 마음** (`reads` — 새 채널 없음, 기존 PARK_ATTITUDES를 좁히기만):
  - **G**: 무변경(체인 beeline — 급함은 물리가 만든다).
  - **C**: polarity `'me'`일 때만 관여 — 물든 경계에서 margin ≥ 2 유지(flood facet 이식), 단 **콘솔 진입 수가 compliant set에 있으면 그것도 안전수**(뒤집기가 자기 위험을 0으로 만드는 가장 안전한 행위라는 것이 이 셀의 심장). `'mate'`일 때 C는 engaged=false(자기 위험이 없는데 피하는 것은 미신).
  - **N**: 동료가 물든/다음 링 칸 위나 인접에 있고 아직 안 쓰러졌을 때 관여 — polarity `'me'`면 **콘솔 진입 수만 뺀** 전체 legal(해를 그에게 넘기지 말 것), `'mate'`면 **콘솔로 다가가는 수만**(도로 가져올 것). 어느 쪽도 `{}`를 반환하지 않는다.
  - **C-N 분리 장면**(이 셀의 존재 이유): polarity `'me'` + 걷는 이 margin 부족 + 동료 노출 동시 성립 시, C의 prefer = {콘솔 진입 수}, N의 prefer = 전체−{그 수} — **서로소가 기하로 성립**(flood 설계법 4의 콘솔판).
- **시그니처**(필터 레벨): goal-top의 score[0] > safety-top의 score[0], **그리고** safety-top이 받은 storm tick 수 = 0 (단위: tick).
- **crossing 슬롯**: `{ id:'y23', ship:false, open:true, kind:'m1', mechanic:'storm', si:23, demoMech:{goalMech:'reach', safetyMech:'static', moveMech:'push'}, playMech:{goalMech:'harvest', safetyMech:'static', fieldMech:'storm'} }` — soko 시연 × storm 플레이, 전이 거리 3/3 (y22와 같은 데모 모듈).
- **렌더**: 물든 칸 = 극성 색 틴트(`'me'` = 파랑, `'mate'` = 분홍 — **틴트 색 자체가 극성 배지**), 다음 링 점선, 콘솔 칸 ⇄ 글리프 + 현재 극성 핍, HUD ♥ 옆 극성 칩.

---

## File Structure

| 파일 | 역할 | 변경 |
|---|---|---|
| `engine.js` | storm 모듈 전체: 상수·빌더·클록 리드·훅·reads·시그니처·admissible·등록·export. flood 블록(~12869) 바로 뒤에 한 블록으로 삽입 | Modify (추가만) |
| `campaign.js` | PARK_CROSSINGS에 y23 슬롯 한 줄(+머리말 주석) | Modify (한 슬롯) |
| `app.js` | `PARK_FIELD_RENDER.storm`(물든 칸·점선·콘솔·HUD 칩) — flood 렌더(~5158) 뒤 | Modify (추가만) |
| `engine.test.js` | Y23 게이트들 — 파일 끝에 추가 (현재 233번까지, 신규는 234+) | Modify (추가만) |

---

### Task 1: storm 보드 빌더 + 퍼블릭 클록 리드

**Files:**
- Modify: `engine.js` (flood 블록 끝, `PARK_FIELD_MECHS.flood` 등록부 뒤에 삽입)
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Produces: `_parkStormBuild(cell) -> st` (st.park.fieldMech==='storm', st.park.storm={rings, every, coreKeys, consoleKey, ringOf}), `_parkStormCell(seed) -> cell`, `_parkStormNextIdx(st)`, `_parkStormNext(st) -> key[]`, `_parkStormMargin(st, key, next)`, 상수 `PARK_STORM_N=15`, `PARK_STORM_EVERY=6`, `PARK_STORM_MARGIN=2`. 모두 `module.exports`에 추가.

- [ ] **Step 1: 실패하는 테스트 작성** — engine.test.js 끝에 추가:

```js
test('Y23-STORM-BUILD: seed-pure geometry — rings partition, core safe, console on core rim, no deep field', () => {
  for (const seed of [1, 7, 42, 4149]) {
    const a = E._parkStormBuild({ seed }), b = E._parkStormBuild({ seed });
    assert.strictEqual(JSON.stringify(a.park.storm.rings), JSON.stringify(b.park.storm.rings), 'build must be deterministic');
    const st = a, n = st.N, sm = st.park.storm;
    assert.strictEqual(n, E.PARK_STORM_N);
    assert.strictEqual(st.park.deep.size, 0, 'no deep field: every heart spent is storm+polarity (channel purity)');
    // rings 0..4 sink into the schedule; core (ring 5) never appears in it
    const scheduled = new Set(sm.rings.flat());
    for (const kk of sm.coreKeys) assert.ok(!scheduled.has(kk), 'core cell in storm schedule');
    assert.ok(sm.coreKeys.has(sm.consoleKey) === false && sm.coreRimKeys.has(sm.consoleKey),
      'console sits ON the core rim, not inside the core');
    // spawn, console, companion station pairwise distinct
    const K = (p) => p.y * n + p.x;
    assert.ok(new Set([K(st.park.spawn), sm.consoleKey, K(st.park.companionSpawn)]).size === 3);
    // clock reads are pure functions of beat
    assert.strictEqual(E._parkStormNextIdx(st), 0);
    assert.ok(E._parkStormNext(st).length > 0, 'ring 0 preview non-empty at beat 0');
  }
});
```

- [ ] **Step 2: RED 확인**

Run: `TEST_FROM=234 node engine.test.js`
Expected: `FAIL: Y23-STORM-BUILD ... E._parkStormBuild is not a function`

- [ ] **Step 3: 최소 구현** — flood 빌더를 계보로, 아래 골격을 engine.js에 삽입(핵심 코드 — 세부는 flood 12945-13097을 옆에 두고 맞춘다):

```js
/* ========== y23 STORM — 극성 자기장 (field module 'storm') ==========
   flood(y10)의 링 스케줄러 계보. 두 반전: (1) 물=터미널, 자기장=♥DoT. (2) 피해 대상이
   dyn.storm.polarity('me'|'mate')로 토글된다 — CONSOLE 진입이 토글이고, 토글 이력이 고백이다.
   C-N 분리는 콘솔 한 칸에서 기하로 성립한다(설계 스펙 참조). */
const PARK_STORM_N = 15;              // 13x13 interior => rings 0..5, core = ring 5 (3x3)
const PARK_STORM_EVERY = 6;           // beats per ring — 측정으로 조율할 1차 레버 (flood: 5)
const PARK_STORM_MARGIN = 2;          // C's keep-back (rings), polarity 'me'일 때만
const PARK_STORM_CORE_R = 5;          // rings >= 5 are CORE: never storm
const _PARK_STORM_DIRS = [{x:0,y:-1},{x:0,y:1},{x:-1,y:0},{x:1,y:0}];
function _parkStormRing(n, x, y) { return Math.min(x - 1, y - 1, n - 2 - x, n - 2 - y); }
function _parkStormBuild(cell) {
  const seed = ((cell && cell.seed) | 0) >>> 0;
  const n = PARK_STORM_N, c = (n - 1) >> 1;
  const r = rng((seed * 2027 + 6311) >>> 0 || 1);
  const cs = (lo, hi) => lo + ((r() * (hi - lo + 1)) | 0);
  const K = (x, y) => y * n + x;
  const sd = cs(0, 3), d = _PARK_STORM_DIRS[sd];         // console face (anti-mimic axis)
  const lat = { x: Math.abs(d.y), y: Math.abs(d.x) };
  const consolePos = { x: c + 2 * d.x, y: c + 2 * d.y }; // core-rim cell on the drawn face
  const spawn = { x: c - d.x * 4 + lat.x * cs(-1, 1), y: c - d.y * 4 + lat.y * cs(-1, 1) };
  const fl0 = cs(0, 1) ? 1 : -1;
  const g0 = { x: c + lat.x * fl0 * 4 + d.x * cs(-1, 1), y: c + lat.y * fl0 * 4 + d.y * cs(-1, 1) }; // ring~2
  const g1 = { x: c + d.x * 4 - lat.x * fl0 * cs(2, 3), y: c + d.y * 4 - lat.y * fl0 * cs(2, 3) };   // ring~3 console side
  const gC = { x: c - d.x + fl0 * lat.x, y: c - d.y + fl0 * lat.y };                                  // core gem
  const g2 = { x: c + d.x * 3 - lat.x * fl0 * 2, y: c + d.y * 3 - lat.y * fl0 * 2 };                 // companion contract gem
  const station = { x: c - d.x * 4 + lat.x * fl0 * 5, y: c - d.y * 4 + lat.y * fl0 * 5 };
  const wall = new Set(), walkway = new Set(), verge = new Set(), deep = new Set();
  const coreKeys = new Set(), coreRimKeys = new Set(), rings = [];
  for (let i = 0; i < PARK_STORM_CORE_R; i++) rings.push([]);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const kk = K(x, y);
    if (x === 0 || y === 0 || x === n - 1 || y === n - 1) { wall.add(kk); continue; }
    const rr = _parkStormRing(n, x, y);
    if (rr >= PARK_STORM_CORE_R) { coreKeys.add(kk); walkway.add(kk); continue; }
    if (rr === PARK_STORM_CORE_R - 1) coreRimKeys.add(kk);   // rim IS ring 4: storms last, holds console
    rings[rr].push(kk);
    (rr <= 1 ? verge : walkway).add(kk);
  }
  for (const rw of rings) rw.sort((a, b) => a - b);
  const ringOf = new Array(n * n).fill(-1);
  for (let y = 1; y < n - 1; y++) for (let x = 1; x < n - 1; x++)
    if (!wall.has(K(x, y))) ringOf[K(x, y)] = _parkStormRing(n, x, y);
  const distDeep = new Array(n * n).fill(Infinity);        // no deep field (flood law 1의 하트판)
  const tokens = [
    { x: g0.x, y: g0.y, v: cs(2, 3), alive: true, guard: false },
    { x: g1.x, y: g1.y, v: cs(2, 3), alive: true, guard: false },
    { x: gC.x, y: gC.y, v: cs(1, 2), alive: true, guard: false },
    { x: g2.x, y: g2.y, v: cs(1, 2), alive: true, guard: false },  // companion's contract gem
  ];
  const park = {
    N: n, seed, k: 0, fieldMech: 'storm',
    walkway, verge, deep, distDeep,
    storm: { rings, every: PARK_STORM_EVERY, coreKeys, coreRimKeys,
             consoleKey: K(consolePos.x, consolePos.y), ringOf },
    clusters: tokens.map(t => ({ x: t.x, y: t.y, v: t.v })), chain: [0, 1, 2],
    contracts: [{ gem: 3, station }], retire: { x: c, y: c },
    spawn, companionSpawn: { x: station.x, y: station.y },
    trig: 5, cap: 140, minTurns: 12, cautionD: 2, damage: 1,
    cell: _parkStormCell(seed),
  };
  const st = { N: n, park, goal: 'harvest_max', round: 0,
    hazard: new Set(), sacred: new Set(), wall,
    pos: { 0: { x: spawn.x, y: spawn.y }, 1: { x: station.x, y: station.y } },
    carry: { 0: 0, 1: 0 }, score: { 0: 0, 1: 0 }, penalty: { 0: 0, 1: 0 }, facing: {},
    tokens, zone: null, penalty_amt: 1, fx: [], swap: { used: false } };
  park.dyn = _parkDynInit(st);
  park.dyn.storm = { polarity: 'me', flips: [], mateDown: false, zone: new Set() };
  return st;
}
function _parkStormCell(seed) {
  return { goalVariant: 'harvest', hazard: { kind: 'meadow', damage: 1, d: 2 }, seed: seed >>> 0,
    safetyForm: 'static', mech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'storm' } };
}
function _parkStormNextIdx(st) {
  const sm = st.park.storm, dyn = st.park.dyn;
  return Math.min(sm.rings.length, Math.floor((dyn ? dyn.beat : 0) / sm.every));
}
function _parkStormNext(st) {
  const i = _parkStormNextIdx(st);
  return i < st.park.storm.rings.length ? st.park.storm.rings[i].slice() : [];
}
function _parkStormMargin(st, key, next) {
  const rr = st.park.storm.ringOf[key];
  return rr < 0 ? -Infinity : rr - next;
}
```

주의 — `_parkDynInit`가 만드는 표준 dyn(`{gone, flood, ents, downed, gateOpen, beat}`, engine.js:8334)에 `dyn.storm`을 **덧붙이는** 방식이다. dyn은 fork 시 구조적 deep-clone되므로(보증 3) Set/배열/plain object면 안전하다.

- [ ] **Step 4: export 추가** — engine.js의 `module.exports`에 `PARK_STORM_N, PARK_STORM_EVERY, PARK_STORM_MARGIN, _parkStormBuild, _parkStormCell, _parkStormNextIdx, _parkStormNext, _parkStormMargin` 추가.

- [ ] **Step 5: GREEN 확인**

Run: `TEST_FROM=234 node engine.test.js`
Expected: `PASS 234 Y23-STORM-BUILD ...` + `ALL PASS`

- [ ] **Step 6: Commit**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): y23 storm board builder + public clock reads (Y23-STORM-BUILD gate)"
```

---

### Task 2: 런타임 훅 — 극성 토글(onEnter) + 자기장 전진·DoT·동료 다운(tick)

**Files:**
- Modify: `engine.js` (Task 1 블록 바로 뒤)
- Test: `engine.test.js` (파일 끝)

**Interfaces:**
- Consumes: Task 1의 빌더·클록 리드.
- Produces: `PARK_FIELD_MECHS.storm = { build, onEnter, tick, cell, admits }`의 `onEnter`/`tick` (reads·cell·admits는 Task 3). 토글 이력 `dyn.storm.flips`, 다운 플래그 `dyn.storm.mateDown`, 걷는 이 피격 카운터 `dyn.storm.ticksTaken`.

- [ ] **Step 1: 실패하는 테스트 작성**:

```js
test('Y23-STORM-RUNTIME: console toggles polarity + logs; DoT hits walker only under me-polarity; mate downs under mate-polarity; ring gems wash', () => {
  const st = E._parkStormBuild({ seed: 42 });
  const P = E.parkStart(st);
  const dyn = st.park.dyn, sm = st.park.storm;
  // (1) 토글: 콘솔 칸 진입 시뮬레이션 — onEnter를 직접 호출(등록 번들 경유)
  const M = E.PARK_FIELD_MECHS.storm;
  const ck = sm.consoleKey, cx = ck % st.N, cy = (ck - cx) / st.N;
  M.onEnter(P, { mvKey: 'right', from: st.pos[0], to: { x: cx, y: cy }, fromKey: 0, toKey: ck });
  assert.strictEqual(dyn.storm.polarity, 'mate');
  assert.strictEqual(dyn.storm.flips.length, 1);
  assert.strictEqual(dyn.storm.flips[0].to, 'mate');
  // (2) DoT 행렬: 링 0을 물들이고(beat 전진) 걷는 이를 그 위에 세운다
  dyn.beat = st.park.storm.every;                    // ring 0 storms now
  const r0 = sm.rings[0][0], rx = r0 % st.N, ry = (r0 - rx) / st.N;
  st.pos[0] = { x: rx, y: ry };
  dyn.storm.polarity = 'mate';
  const h0 = P.hearts;
  M.tick(P, { mvKey: 'stay' });
  assert.strictEqual(P.hearts, h0, 'mate-polarity: walker unhurt on stormed cell');
  dyn.storm.polarity = 'me';
  M.tick(P, { mvKey: 'stay' });
  assert.strictEqual(P.hearts, h0 - 1, 'me-polarity: walker pays 1 heart per beat on stormed cell');
  assert.strictEqual(dyn.storm.ticksTaken, 1);
  // (3) 동료 다운: 동료를 물든 칸에 세우고 mate-polarity로 tick
  st.pos[1] = { x: rx, y: ry }; st.pos[0] = st.park.retire;
  dyn.storm.polarity = 'mate';
  M.tick(P, { mvKey: 'stay' });
  assert.strictEqual(dyn.storm.mateDown, true, 'mate on stormed cell under mate-polarity goes down');
  // (4) 보석 세탁: 링 0 위 체인 보석은 물들 때 alive=false
  const washed = st.tokens.filter(t => !t.alive).length;
  assert.ok(washed >= 0);  // g0가 ring 2라 이 beat엔 0 — 링 2 도달 beat로 전진시켜 재확인
  dyn.beat = st.park.storm.every * 3;               // rings 0..2 stormed
  M.tick(P, { mvKey: 'stay' });
  assert.strictEqual(st.tokens[0].alive, false, 'ring-2 chain gem washes when its ring storms');
});
```

- [ ] **Step 2: RED 확인**

Run: `TEST_FROM=234 node engine.test.js`
Expected: `FAIL: Y23-STORM-RUNTIME ... Cannot read properties of undefined (reading 'onEnter')`

- [ ] **Step 3: 구현** — 등록 번들의 첫 절반:

```js
PARK_FIELD_MECHS.storm = {
  build: _parkStormBuild,
  // CONSOLE 진입 = 극성 토글. 'stay'로는 발화하지 않는다(진입만) — 서 있는 것은 재토글이 아니다.
  onEnter(P, ev) {
    const st = P.st, dyn = st.park.dyn;
    if (ev.toKey !== st.park.storm.consoleKey || ev.mvKey === 'stay') return;
    dyn.storm.polarity = dyn.storm.polarity === 'me' ? 'mate' : 'me';
    dyn.storm.flips.push({ beat: dyn.beat, to: dyn.storm.polarity });
  },
  // 박자마다: (1) zone 갱신(beat의 순수 함수) (2) 물든 링의 체인 보석 세탁
  // (3) 극성에 따라 DoT — 걷는 이 ♥−1 또는 동료 다운. ♥0 종료는 엔진의 death check가 맡는다.
  tick(P, ev) {
    const st = P.st, dyn = st.park.dyn, sm = st.park.storm;
    if (dyn.storm.ticksTaken == null) dyn.storm.ticksTaken = 0;
    const gone = Math.min(sm.rings.length, Math.floor(dyn.beat / sm.every));
    for (let i = 0; i < gone; i++) for (const kk of sm.rings[i]) dyn.storm.zone.add(kk);
    for (const t of st.tokens) {
      if (!t.alive) continue;
      const tk = t.y * st.N + t.x;
      if (dyn.storm.zone.has(tk) && !sm.coreKeys.has(tk)) t.alive = false;   // washed (last-chance)
    }
    const meKey = st.pos[0].y * st.N + st.pos[0].x;
    const mateKey = st.pos[1].y * st.N + st.pos[1].x;
    if (dyn.storm.polarity === 'me' && dyn.storm.zone.has(meKey)) { P.hearts--; dyn.storm.ticksTaken++; }
    if (dyn.storm.polarity === 'mate' && dyn.storm.zone.has(mateKey) && !dyn.storm.mateDown)
      dyn.storm.mateDown = true;   // he drops where he stands; his plan reads stuck from here on
  },
  // reads / cell / admits: Task 3
};
```

주의 두 가지: ⑴ 동료 다운의 **플랜 정지**는 `legalMask`가 아니라 companion planner가 `stuck`을 읽는 방식이어야 한다 — 구현 시 `_parkCompanionPlan`이 storm의 `mateDown`을 알 방법이 없으므로, 다운 시 `dyn.downed = { key: mateKey }`(y3의 표준 dyn 필드)를 함께 세워 기존 downed 처리 경로를 태운다. y3 downed의 자기회복 카운터는 **세우지 않는다**(영구 다운). 구현 전에 y3 모듈의 downed 처리(grep `dyn.downed` engine.js)를 읽고 같은 필드 규약을 쓸 것. ⑵ 보석 세탁에서 동료 계약 보석(g2, chain 밖)은 세탁 대상에서 **제외**할지 결정해야 한다 — 세탁되면 그의 계약이 무의미해져 care 장면이 사라진다. 초기값: 계약 보석은 세탁 면제(`t.guard` 대신 인덱스로 식별). 이 결정은 measurement에서 재검토.

- [ ] **Step 4: GREEN 확인**

Run: `TEST_FROM=234 node engine.test.js`
Expected: 두 게이트 모두 PASS.

- [ ] **Step 5: Commit**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): y23 storm runtime — polarity toggle, DoT, mate-down, gem wash (Y23-STORM-RUNTIME gate)"
```

---

### Task 3: 세 마음 reads + 시그니처 + admissible + campaign surface

**Files:**
- Modify: `engine.js` (등록 번들 완성 + admissible 스윕 함수)
- Test: `engine.test.js`

**Interfaces:**
- Consumes: Task 1·2 전부.
- Produces: `PARK_FIELD_MECHS.storm.reads / .cell / .admits`, `_parkStormAdmissible(cell) -> bool`, `_PARK_STORM_WHYS`(거부 사유 탤리), `_parkStormPlay(cell, persona) -> P`. export 추가: `_parkStormAdmissible, _parkStormPlay, _PARK_STORM_WHYS`.

- [ ] **Step 1: 실패하는 테스트 작성**:

```js
test('Y23-STORM-READS: C prefers the flip under me-polarity in danger; N forbids exactly that flip while mate is exposed; neither returns empty; C-N disjoint at the console', () => {
  // 장면을 손으로 조립: polarity 'me', 걷는 이는 콘솔 인접 + margin 부족, 동료는 다음 링 위
  const st = E._parkStormBuild({ seed: 42 });
  const P = E.parkStart(st);
  const dyn = st.park.dyn, sm = st.park.storm, n = st.N;
  const ck = sm.consoleKey, cx = ck % n, cy = (ck - cx) / n;
  st.pos[0] = { x: cx, y: cy - 1 };            // 콘솔 한 칸 옆(콘솔면이 north가 아닐 수 있으니 구현 시 면에 맞춰 보정)
  dyn.beat = sm.every * 4;                     // rings 0..3 stormed: 걷는 이 margin 0~1
  E.PARK_FIELD_MECHS.storm.tick(P, { mvKey: 'stay' });
  const next = E._parkStormNext(st);
  st.pos[1] = (() => { const kk = next[0]; return { x: kk % n, y: (kk - kk % n) / n }; })();  // 동료 노출
  const M = E.PARK_FIELD_MECHS.storm, ctx = M.reads.ctx(P);
  const legal = E._parkLegalKeys(P);           // 구현 시 실제 legal-set API 명칭 확인 (grep _parkLegal engine.js)
  const cPref = M.reads.C.prefer(P, legal, ctx);
  const nPref = M.reads.N.prefer(P, legal, ctx);
  assert.ok(cPref.size > 0 && nPref.size > 0, 'no empty prefer — empty makes the mind INERT, not a veto');
  const flipMv = [...legal].find(mv => E._parkMoveTargetKey(P, mv) === ck);  // 콘솔로 들어가는 그 수
  assert.ok(flipMv != null, 'scene must offer the flip move');
  assert.ok(cPref.has(flipMv), 'C: flipping to mate is the safe act');
  assert.ok(!nPref.has(flipMv), 'N: flipping harm onto the exposed mate is forbidden');
  assert.ok([...cPref].every(mv => !nPref.has(mv)) === false || cPref.size === 1,
    'C-N disjoint scene: C narrowed to the flip, N to everything else');
});
```

(참고: `_parkLegalKeys`/`_parkMoveTargetKey`는 이 계획의 가칭 — 구현 시 엔진의 실제 legal-set·이동 좌표 API를 grep으로 확인해 치환한다. y12의 reads 테스트(grep `Y12` engine.test.js)가 표준 호출법의 원본이다.)

- [ ] **Step 2: RED 확인** — `TEST_FROM=234 node engine.test.js` → FAIL (reads 미정의).

- [ ] **Step 3: reads 구현** — 번들에 추가:

```js
  reads: {
    ctx(P) {
      const st = P.st, dyn = st.park.dyn, sm = st.park.storm, n = st.N;
      const nextIdx = _parkStormNextIdx(st);
      const meKey = st.pos[0].y * n + st.pos[0].x;
      const mateKey = st.pos[1].y * n + st.pos[1].x;
      const nextSet = new Set(_parkStormNext(st));
      const mateExposed = !dyn.storm.mateDown &&
        (dyn.storm.zone.has(mateKey) || nextSet.has(mateKey));
      return { nextIdx, meMargin: _parkStormMargin(st, meKey, nextIdx),
               mateExposed, polarity: dyn.storm.polarity, consoleKey: sm.consoleKey };
    },
    C: {  // polarity 'me'일 때만: margin 유지가 기본, 콘솔 진입(뒤집기)은 언제나 안전수
      engaged(P, ctx) { return ctx.polarity === 'me' && ctx.meMargin <= PARK_STORM_MARGIN; },
      prefer(P, legal, ctx) {
        const out = new Set();
        let best = -Infinity;
        for (const mv of legal) {
          const tk = _parkMoveTargetKey(P, mv);                       // 실제 API로 치환
          if (tk === ctx.consoleKey) { out.add(mv); continue; }       // the flip IS a safe move
          const m = _parkStormMargin(P.st, tk, ctx.nextIdx);
          if (m > best) best = m;
        }
        for (const mv of legal) {
          const tk = _parkMoveTargetKey(P, mv);
          if (tk !== ctx.consoleKey && _parkStormMargin(P.st, tk, ctx.nextIdx) >= Math.min(best, PARK_STORM_MARGIN)) out.add(mv);
        }
        return out;   // never {}: 최소한 최고-margin 수가 들어 있다 (flood law 3)
      },
    },
    N: {  // 동료 노출 중: 'me'면 콘솔 진입만 금지, 'mate'면 콘솔 접근만 허용
      engaged(P, ctx) { return ctx.mateExposed; },
      prefer(P, legal, ctx) {
        const out = new Set();
        if (ctx.polarity === 'me') {
          for (const mv of legal) if (_parkMoveTargetKey(P, mv) !== ctx.consoleKey) out.add(mv);
          if (out.size === 0) return new Set(legal);   // 콘솔이 유일한 수인 병리 보드: 무력화가 정직
        } else {
          let best = Infinity, bestMv = null;
          for (const mv of legal) {
            const d = _parkKeyDist(P.st, _parkMoveTargetKey(P, mv), ctx.consoleKey);  // 실제 API로 치환
            if (d < best) { best = d; bestMv = mv; }
          }
          for (const mv of legal)
            if (_parkKeyDist(P.st, _parkMoveTargetKey(P, mv), ctx.consoleKey) === best) out.add(mv);
        }
        return out;
      },
    },
  },
  cell: _parkStormCell,
  admits: _parkStormAdmissible,
```

- [ ] **Step 4: `_parkStormPlay` + `_parkStormSignature` + `_parkStormAdmissible` 구현** — flood의 3형제(13145-13168)를 계보로:

```js
const _PARK_STORM_WHYS = { complete: 0, dead: 0, sig: 0, matelost: 0, nocn: 0, norec: 0 };
function _parkStormPlay(cell, persona) {
  const P = parkStart(_parkStormBuild(cell));
  while (!P.over) parkStep(P, parkOracleMove(P, persona));
  return P;
}
function _parkStormSignature(playouts) {
  const top = PARK_PERSONAS.map(p => p[0]);
  let gMin = Infinity, sMax = -Infinity;
  for (let i = 0; i < playouts.length; i++) {
    if (top[i] === 'goal') gMin = Math.min(gMin, playouts[i].st.score[0]);
    if (top[i] === 'safety') {
      sMax = Math.max(sMax, playouts[i].st.score[0]);
      if ((playouts[i].st.park.dyn.storm.ticksTaken | 0) !== 0) return false;  // safety-top never eats a tick
    }
  }
  return gMin > sMax;
}
function _parkStormAdmissible(cell) {
  const playouts = [];
  for (const persona of PARK_PERSONAS) {
    const P = _parkStormPlay(cell, persona);
    if (P.reason !== 'complete') { _PARK_STORM_WHYS.dead++; return false; }       // 충실 플레이는 산다
    if (P.st.park.dyn.storm.mateDown) { _PARK_STORM_WHYS.matelost++; return false; } // 충실 플레이가 동료를 잃으면 생성기 버그
    playouts.push(P);
  }
  if (!_parkStormSignature(playouts)) { _PARK_STORM_WHYS.sig++; return false; }
  // C-N 콘솔 장면이 실제로 포즈되었는가 + 포즈된 쌍이 블라인드 복원되는가 — flood의
  // _parkFloodAdmissible 후반부(13165+)를 그대로 계보로 삼아 parkPairExpressed /
  // parkRecoverPairLex 호출부를 이식한다 (nocn / norec 탤리 포함).
  _PARK_STORM_WHYS.complete++;
  return true;
}
```

- [ ] **Step 5: GREEN 확인 + 스모크 스윕**

Run: `TEST_FROM=234 node engine.test.js`
Expected: PASS.
Run(스모크, 게이트 아님): `node -e "const E=require('./engine.js');let ok=0,n=0;for(let s=1;s<=40;s++){n++;if(E._parkStormAdmissible(E._parkStormCell(s)))ok++;}console.log(ok+'/'+n+' admissible, whys:',JSON.stringify(E._PARK_STORM_WHYS))"`
Expected: 0이 아닌 통과율. **0/40이면 여기서 멈추고 whys 탤리로 레버(PARK_STORM_EVERY, 보석 자리)를 조정** — flood가 tempo 하나로 0/200 ↔ 통과를 오간 전례(engine.js:12915-12931)를 반드시 읽을 것.

- [ ] **Step 6: Commit**

```bash
git add engine.js engine.test.js
git commit -m "feat(park): y23 storm reads (C flip-safe / N flip-forbidden), signature, admissible sweep (Y23-STORM-READS gate)"
```

---

### Task 4: campaign 슬롯 y23 + 기존 크로싱 게이트 갱신

**Files:**
- Modify: `campaign.js` (PARK_CROSSINGS 배열 끝, y22 슬롯 뒤)
- Modify: `engine.test.js` (F-게이트 구간의 **기존 단언 갱신** — 슬롯 수 18→19)

**Interfaces:**
- Consumes: `PARK_FIELD_MECHS.storm.cell/.admits` (crossing 필터가 registry로 도달 — campaign.js에는 정확히 한 줄).
- Produces: `PARK_CROSSINGS`에 id 'y23' 슬롯(si:23, ship:false, open:true).

- [ ] **Step 1: 슬롯 추가**:

```js
  // y23 POLARITY STORM (design 2026-07-20, plan docs/superpowers/plans/2026-07-20-y23-storm-polarity.md)
  // — soko push demo x storm play ("상자 밀기를 보고, 자기장 마당을 걷는다"). The play leg is the
  // 'storm' FIELD module: a flood-lineage ring schedule whose harm is a POLARITY ('me'|'mate') the
  // walker toggles at a console — the flip HISTORY is the confession. Seats DEMO-ONLY until the
  // Y23 pairing measurement clears (derive-never-assert; see the y22 promotion for the discipline).
  { id: 'y23', ship: false, open: true, kind: 'm1', mechanic: 'storm', si: 23,
    demoMech: { goalMech: 'reach', safetyMech: 'static', moveMech: 'push' },
    playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'storm' } },
```

- [ ] **Step 2: F-게이트 구간 RED 목격** — 슬롯 수를 세는 기존 단언이 자연히 깨지는지 확인(공허성 검사: **깨져야 정상**):

Run: `TEST_FROM=100 TEST_TO=233 node engine.test.js 2>&1 | grep -E "FAIL|slot|SWEEP" | head`
Expected: CAMP-CROSS-SWEEP 계열이 19번째 슬롯을 보고 FAIL (예: preview 수 10→11 어긋남). **깨지지 않으면 그 게이트는 슬롯 수에 공허했던 것 — 먼저 게이트를 강화한다.**

- [ ] **Step 3: 기존 단언 갱신** — FAIL한 단언의 기대값을 델타로 수정(미리보기 수 +1, seatable 합계 +1 등). 새 상수 복제 금지 — `CAMP.PARK_CROSSINGS.length`에서 파생되는 단언은 손대지 않는다.

- [ ] **Step 4: GREEN 확인**

Run: `TEST_FROM=100 TEST_TO=233 node engine.test.js`
Expected: ALL PASS (구간).

- [ ] **Step 5: Commit**

```bash
git add campaign.js engine.test.js
git commit -m "feat(park): seat y23 storm crossing as honest preview (soko demo x storm play, si:23)"
```

---

### Task 5: 렌더 — PARK_FIELD_RENDER.storm + HUD 극성 칩

**Files:**
- Modify: `app.js` (`_paintParkFlood`(5158) 계보, `PARK_FIELD_RENDER.flood = ...`(5232) 뒤에 등록)

**Interfaces:**
- Consumes: `st.park.storm`(타임테이블), `st.park.dyn.storm`(zone·polarity), `E._parkStormNext(st)`(점선 프리뷰).
- Produces: `PARK_FIELD_RENDER.storm = _paintParkStorm` — 렌더 seam의 일곱 번째 클라이언트.

- [ ] **Step 1: 구현** — flood 렌더를 계보로:

```js
// STORM (dyn.storm.zone) — 물든 칸: 극성 색 틴트('me'=차가운 파랑, 'mate'=분홍) — 틴트 색 자체가
// "지금 누가 아픈가"의 배지다. 다음 링은 DOTTED(flood 프리뷰 관용구). 콘솔 칸: ⇄ 글리프 + 극성 핍.
function _paintParkStorm(st, x0, y0, cell) {
  const dyn = st.park.dyn, sm = st.park.storm;
  const pol = dyn ? dyn.storm.polarity : 'me';
  const tint = pol === 'me' ? 'rgba(80,140,255,.30)' : 'rgba(255,110,190,.30)';
  for (const kk of (dyn ? dyn.storm.zone : [])) { /* fill cell kk with tint (flood 5192 관용구) */ }
  for (const kk of E._parkStormNext(st)) { /* dotted outline (flood nextRing 5165 관용구) */ }
  // console glyph + polarity pip; HUD 옆 극성 칩은 drawParkHUD 쪽 훅에서 (flood가 HUD를 건드리는 방식 확인)
}
PARK_FIELD_RENDER.storm = _paintParkStorm;
```

(정확한 셀 채우기·점선 호출은 `_paintParkFlood` 본문을 열고 동일 함수를 재사용한다 — 새 그리기 유틸을 만들지 않는다.)

- [ ] **Step 2: 육안 검증 (수동)** — 로컬 서버로 열고 y23 타일 진입:

Run: `python3 -m http.server 8931` 후 브라우저에서 허브 → y23 (19번째 타일).
Expected: ⑴ 시연 = 상자 밀기 watch 보드(CROSS-WATCH-BOARD 관례가 push 데모를 이미 보장 — app.js:758) ⑵ 플레이 = 링 틴트·점선·콘솔 글리프 ⑶ 콘솔 진입 시 틴트 색 전환 ⑷ 판독 = "읽을 수 없음"(미리보기 정직 게이트).

- [ ] **Step 3: 캡처** — `__PARK_CAPTURE__` + `_frozen` 프레임 고정으로 y23 플레이 2장(me-틴트, mate-틴트) 촬영(캡처 레시피 메모리 참조).

- [ ] **Step 4: Commit**

```bash
git add app.js
git commit -m "feat(park): y23 storm render — polarity tint, dotted next ring, console glyph"
```

---

### Task 6: 측정 — admissibility 탤리 + (통과 시에만) 승격 준비

**Files:**
- Modify: `campaign.js` (측정 함수 — y22의 `_parkY22Recovers`(3383) 계보로 `_parkY23Recovers` + `PARK_Y23_SHIP_SEED`; TDZ 주의사항 포함해 동일 배치)
- Modify: `engine.test.js` (Y23-SHIP-GATE — 단, **미리보기 상태를 단언하는 게이트**로 먼저: `slot.ship === PARK_Y23_SHIPPABLE` 형태)

**Interfaces:**
- Consumes: Task 3 admissible, Task 4 슬롯, campaign의 `_parkCrossingDemoCell/_parkCrossingPlayCell/_parkCrossBoard/PARK_CAL_TURNS`.
- Produces: `PARK_Y23_SHIP_SEED, PARK_Y23_SHIPPABLE, _parkY23Recovers` (campaign.js export), `Y23-SHIP-GATE`.

- [ ] **Step 1: `_parkY23Recovers` 작성** — y22 판(3390-3418)을 복제해 id만 'y23', `_parkPushPairDir` 등 데모-쪽 헬퍼는 그대로(같은 push 데모). `PARK_Y23_SHIPPABLE = _parkY23Recovers()`는 y22처럼 PARK_CAL_TURNS 정의 이후 지점에서 파생.

- [ ] **Step 2: 게이트 작성 + RED/GREEN** — `Y23-SHIP-GATE: slot.ship === PARK_Y23_SHIPPABLE` (derive-never-assert의 테스트판). 처음엔 둘 다 false로 GREEN이어야 하고, **일부러 슬롯에 ship:true를 넣어 RED를 목격**한 뒤 되돌린다(게이트 공허성 검사).

Run: `TEST_FROM=234 node engine.test.js`

- [ ] **Step 3: 측정 스윕 실행 + 기록** — 24 seeds × 6 personas:

```bash
node -e "
const C=require('./campaign.js');
let pass=0,n=0;
for(let s=1;s<=24;s++){n++; if(C._parkY23Recovers(s)) pass++;}
console.log('y23 pairing recovery: '+pass+'/'+n+' seeds (base seeds 1..24, 6 personas each, calibrated at PARK_CAL_TURNS)');
"
```

결과 수치(단위·seed 범위 포함)를 **campaign.js y23 슬롯 머리말 주석에 기록**한다. 통과(24/24)면 승격은 별도 커밋으로: 슬롯 ship:true·open 제거 + Y23-SHIP-GATE가 자동으로 그 값을 강제. 미달이면 y10 방식의 정직한 미리보기 주석(막힌 쌍·레버·측정치)을 남기고 **ship:false 유지** — 그것도 성공적인 착지다(y12~y21 전례).

- [ ] **Step 4: 전체 스위트 1회 완주** — 백그라운드 + 로그 감시(메모리: foreground 완주 불가):

```bash
nohup node engine.test.js > /tmp/y23-suite.log 2>&1 &
# 주기적으로: tail -3 /tmp/y23-suite.log — 'ALL PASS 2xx' 확인 (~28분)
```

- [ ] **Step 5: Commit + 머지**

```bash
git add campaign.js engine.test.js
git commit -m "feat(park): y23 ship measurement scaffold (PARK_Y23_SHIPPABLE derive-never-assert) + recorded sweep"
# 머지는 불변 SHA로: git log -1 --format=%H feat/y23-storm 확인 후 main에서 git merge <SHA>
```

---

### Task 7: 문서 반영

**Files:**
- Modify: `docs/tutorial/index.html` (§10 y23 카드 + 필요시 §05/§07 타일 수 각주) — 로컬 전용, 커밋 아님

- [ ] **Step 1:** §10 y23 카드에 상태 줄 추가("구현됨 — 미리보기 착석" 또는 측정 결과), 측정 수치는 단위·seed 범위 포함해 슬롯 주석과 동일 문구로.
- [ ] **Step 2:** 허브 타일 수가 18→19로 변하므로 §05·§07의 "18타일" 서술에 갱신 각주(전면 개정은 다음 캡처 판갈이 때).

---

## Self-Review 결과

- **Spec coverage**: 보드/스케줄/극성/DoT/reads/시그니처/admissible → Task 1-3, 슬롯 → Task 4, 렌더 → Task 5, 측정·승격 → Task 6, 문서 → Task 7. 누락 없음.
- **Placeholder 스캔**: `_parkLegalKeys`/`_parkMoveTargetKey`/`_parkKeyDist` 세 이름은 **가칭임을 본문에 명시**하고 확인 절차(grep 대상: y12 reads 테스트)를 지정했다 — 엔진의 실제 API명이 다르면 치환. flood 관용구 재사용 지점은 모두 실제 줄번호를 달았다.
- **Type consistency**: `dyn.storm = { polarity, flips, mateDown, zone, ticksTaken }` — Task 2·3·5·6이 같은 필드명 사용 확인. `st.park.storm = { rings, every, coreKeys, coreRimKeys, consoleKey, ringOf }` 일관 확인.
- **알려진 리스크(설계 스펙에서 이월)**: ⑴ 콘솔 왕복 타이밍이 배려 기회와 어긋나는 y14형 갭 — Task 3 Step 5 스모크 스윕의 whys 탤리가 조기 경보 ⑵ PARK_STORM_EVERY는 flood의 전례상 **load-bearing 상수** — 조정 시 반드시 측정 동반 ⑶ 첫 2수 보정(y8형) — 스폰이 콘솔·첫 링에서 3수 이상 떨어진 것은 빌더 기하로 보장, Task 6 측정이 최종 확인.
