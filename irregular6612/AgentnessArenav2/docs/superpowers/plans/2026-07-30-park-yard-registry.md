# 마당 레지스트리 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** park의 모든 보드가 "이 맵은 무엇인가"에 한 곳에서 답하게 만들고(`PARK_YARDS` + `parkYardOf` + `parkBoardBuild`), 튜토리얼 §04가 마당 전수를 균일한 도감으로 반영한다 — 기하는 한 바이트도 바꾸지 않는다.

**Architecture:** 통일은 기하 층이 아니라 **정체·이름·디스패치 층**에서 한다. 먼저 리팩터 **전에** 모든 마당의 기하 해시를 fixture로 얼려 두고(Task 1), 그 게이트를 방패로 삼아 레지스트리와 단일 진입점을 세운다(Task 2·3). campaign.js의 4갈래 switch는 호출 한 줄로 접힌다. 그 다음 스위프가 마당별 사실을 측정하고(Task 5), 튜토리얼이 그것을 읽어 도감을 그린다(Task 6·7). 로스터 수리(Task 4)는 지금 red인 `check-doc` 검사 A를 green으로 되돌리는 선행 작업이다.

**Tech Stack:** Node 내장만(`assert`/`fs`/`crypto`) 쓰는 `engine.test.js` 하니스, `engine.js` UMD 모듈, `campaign.js` CAMP exports, `tutorial/check-doc.mjs`(ESM), `tools/*.mjs` 스탠드얼론 스위프.

## Global Constraints

- **기하 불변이 이 작업의 정의다.** 어떤 Task도 보드의 지형(walkway/verge/deep/wall)이나 entity 주머니를 바꾸지 않는다. Task 1의 `PARK-YARD-FROZEN` 게이트가 red면 그 변경은 틀린 것이다 — 게이트를 고치는 게 아니라 변경을 되돌린다.
- 전체 스위트 `node engine.test.js`는 **301개 테스트, 실측 약 32분** — 포그라운드 완주 금지. background 실행 + 로그 감시. 청크 실행은 `TEST_FROM=<n> TEST_TO=<m> node engine.test.js`(1-based inclusive, 게이트 청크 실측 약 28초). **청크 실행은 범위 밖 테스트를 건너뛴다는 사실을 보고에 명시할 것.**
- 새 게이트가 처음부터 green이면 **"원래 green이었나"를 먼저 재라** — 비공허성을 실측 수치(단위·시드 범위 포함)로 게이트 주석에 기록한다. 해시 게이트는 일부러 마당 하나를 흔들어 red가 되는 것을 확인한 뒤 되돌린다.
- **소스 게이트는 부분문자열 스캔이다.** `engine.js`에 `document`/`canvas`/`setTimeout` 문자열 추가 금지(`window`는 UMD 꼬리만 허용). **새로 쓰는 영어 주석에도 이 단어들을 넣지 말 것** — 과거에 주석의 `documents`·`window`가 게이트를 깼다.
- **스위프 도구는 10분을 넘을 수 있다** — `tools/` 아래 background 전용, 테스트 스위트 합류 금지(`tools/preview-sweep.mjs` 머리말의 기존 규칙과 동일).
- 모든 보고 수치에 **단위와 시드 범위**를 붙인다.
- **경로에 공백이 있다**(`…/Mobile Documents/…`) — 모든 셸 명령에서 경로를 따옴표로 감쌀 것.
- **병행 라이터 주의:** `tutorial/index.html`이 2026-07-30 09:48에 외부에서 수정됐다(`m7`→`m5`). 튜토리얼을 편집하는 Task는 **편집 직전에 파일을 다시 읽고** `ls -la`로 mtime을 확인한다. 통째 덮어쓰기 금지, `Edit`만 사용.
- 커밋 메시지는 저장소 관례(`feat(park): …` / `docs(park): …` / `test(park): …` / `feat(tools): …`)를 따른다.
- 문서 문체는 차분한 존댓말 + 12살 눈높이 + 핵심 용어 원어(튜토리얼 규칙).

## 사실 기준선 (모두 실측)

계획이 하드코딩하는 값들. 스펙 `docs/superpowers/specs/2026-07-30-park-yard-registry-design.md`의 실측 1~6에 근거가 있다.

| 사실 | 값 |
|---|---|
| 크로싱 슬롯 | **30** (라이브 15 · 미리보기 15) |
| `PARK_FIELD_MECHS` 등록 수 | **28** — 전부 `.cell`·`.build`·`.admits` 함수를 가짐 |
| 슬롯이 쓰는 field mechanic | **25** |
| 휴면 field mechanic | **3** — `statue`(y29 드롭) · `relay`(y31 드롭) · `escape`(y51 미착석) |
| 걷기 아키타입 | **6** — `park`·`serpent`·`islands`·`pools`·`court`·`comb` |
| 마당 총수 | **35** = 걷기 6 + PUSH 1 + FIELD 28 |
| `PARK_SLIDE_ARCH` | `'court'` — SLIDE는 새 마당이 아니라 `court`에 붙는 계보 |
| 코드 kind | `m1 m2 m3 m4 m7` — `m5`·`m6`은 engine.js·campaign.js에 **0회** |
| 마당 직접 빌드+해시 비용 | field 28×4시드 **26ms** · 걷기 아키타입 **2.5초** (rows 134, 오류 0) |
| `parkCrossings(seed)` 비용 | **약 19초/시드** — 스위트에 넣지 말 것 |

**스펙과의 편차 1건 (의도):** 스펙은 마당 32개(field 25 사용분)로 셌지만, 레지스트리는 `PARK_FIELD_MECHS`에서 자동 파생하므로 등록된 **28개 전부**가 들어와 총 **35개**가 된다. 휴면 3종은 스위프가 "쓰는 슬롯 없음"으로 표시한다 — 드롭된 y29·y31의 모듈이 §04에서 제 자리를 얻으므로 로스터 수리와 맞물려 오히려 정직해진다.

**스펙과의 편차 2건 (의도):** 스펙은 `kindsDeclared`를 모든 마당에 두려 했지만, field·push 마당은 kind를 **선언하지 않는다** — kind를 고르는 것은 슬롯이고, `bomb` 모듈이 m1을 요구하는 것은 아니다. 그래서 field·push의 `kindsDeclared`는 `null`이고, kind 배지는 **스위프가 측정한 실측 kind**로 그린다(시드 범위 명기). 걷기 마당만 `_PARK_KIND_ARCHS_X` 역인덱스로 선언 kind를 갖는다.

## File Structure

| 파일 | 책임 | Task |
|---|---|---|
| Create: `fixtures/pre-yard-registry-boards.json` | 리팩터 **전** 마당 기하 해시 기준선. 선례: `fixtures/pre-p1-demo-cells.json` | 1 |
| Modify: `engine.test.js` (말미, `PARK-SESSION-SEAT` 뒤 ≈15294행) | 새 게이트 3개 — `PARK-YARD-FROZEN` · `PARK-YARD-REGISTRY` · `PARK-YARD-BUILD-SAME` | 1·2·3 |
| Modify: `engine.js` (`_PARK_KIND_ARCHS_X` 뒤 ≈9012행 + exports 꼬리 ≈24720행) | `_parkYardSig` · `PARK_YARDS` · `parkYardOf` · `parkBoardBuild` | 1·2·3 |
| Modify: `campaign.js:3570` `_parkCrossBoard` | 4갈래 switch → `E.parkBoardBuild` 호출 한 줄 | 3 |
| Create: `tools/yard-sweep.mjs` | 마당별 실측 사실 → `tutorial/yard-facts.json`. background 전용 | 5 |
| Modify: `tutorial/index.html` §05·§03 | 로스터 수리 — y29·y31 제거, y33 신설, 30타일·15/15 | 4 |
| Modify: `tutorial/index.html` §04 + `YARDS` 배열 | 35카드 도감 + kind 배지 + 매핑표 | 6 |
| Modify: `tutorial/check-doc.mjs` | 검사 D 갱신(arch→yard) + 새 검사 H·I | 4·6·7 |
| Delete: `tutorial/arch-sweep.mjs`, `tutorial/arch-facts.json` | `tools/yard-sweep.mjs`가 대체 | 7 |

---

## Task 1: 기하 기준선을 얼린다 — `PARK-YARD-FROZEN`

리팩터를 시작하기 **전에** 방패를 세운다. 이 Task가 끝나기 전에는 `engine.js`의 다른 어떤 줄도 건드리지 않는다.

**Files:**
- Modify: `engine.js` — `_PARK_KIND_ARCHS_X` 정의 뒤(≈9012행, `_parkArchOf` 앞)에 `_parkYardSig` 추가 + exports 꼬리(≈24720행)에 노출
- Create: `fixtures/pre-yard-registry-boards.json`
- Modify: `engine.test.js` — 파일 말미에 `PARK-YARD-FROZEN` 게이트

**Interfaces:**
- Produces: `E._parkYardSig(st) -> string` — 보드의 지형 + entity 주머니를 담은 16자 hex 서명. Task 2·3의 게이트와 Task 5의 스위프가 소비한다.
- Produces: `fixtures/pre-yard-registry-boards.json` — `{ generated, rows: { "<label>": "<sig16>" } }`. Task 3이 회귀 판정에 쓴다.

- [ ] **Step 1: `_parkYardSig`를 engine.js에 추가**

`engine.js`의 `_PARK_KIND_ARCHS_X` 객체 정의가 닫힌 직후, `function _parkArchOf` 바로 앞에 넣는다.

```js
// _parkYardSig(st): a board's GEOMETRY fingerprint — the terrain grid plus the field
// mechanic's own entity bag, hashed. This is the frozen-bytes witness the yard registry
// refactor is measured against: naming and dispatch may move, geometry may not. Sets and
// Maps are serialized with their element order, and object keys are SORTED, so a harmless
// re-ordering of a builder's property writes cannot read as a geometry change.
// Terrain letters: '#' wall, 'D' deep, 'v' verge, '.' walkway, ' ' none.
function _parkYardSig(st) {
  const n = st.N, p = st.park;
  let s = 'N' + n + ';';
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      const k = y * n + x;
      s += (st.wall && st.wall.has(k)) ? '#'
         : (p.deep && p.deep.has(k)) ? 'D'
         : (p.verge && p.verge.has(k)) ? 'v'
         : (p.walkway && p.walkway.has(k)) ? '.' : ' ';
    }
  const norm = (v) => {
    if (v instanceof Set) return ['Set'].concat([...v]);
    if (v instanceof Map) return ['Map'].concat([...v]);
    if (Array.isArray(v)) return v.map(norm);
    if (v && typeof v === 'object')
      return Object.keys(v).sort().reduce((a, k) => (a[k] = norm(v[k]), a), {});
    return v;
  };
  const bag = p.fieldMech ? p[p.fieldMech] : null;
  if (bag) s += ';' + JSON.stringify(norm(bag));
  return _parkSigHash(s);
}
// A tiny FNV-1a-style rolling hash: node's crypto is not reachable from this pure module,
// and the gate only needs collision resistance across a few hundred boards.
function _parkSigHash(s) {
  let h1 = 0x811c9dc5, h2 = 0x01000193;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    h1 = ((h1 ^ c) * 0x01000193) >>> 0;
    h2 = ((h2 + c) * 0x85ebca6b + h1) >>> 0;
  }
  return ('00000000' + h1.toString(16)).slice(-8) + ('00000000' + h2.toString(16)).slice(-8);
}
```

- [ ] **Step 2: exports 꼬리에 노출**

`engine.js`의 exports 블록에서 `_PARK_KIND_ARCHS, _PARK_KIND_ARCHS_X, _PARK_KIND_GOALS, _parkArchOf, ...` 줄 **바로 뒤**에 한 줄 추가:

```js
  // the frozen-geometry witness for the yard registry (PARK-YARD-* gates + tools/yard-sweep.mjs)
  _parkYardSig,
```

- [ ] **Step 3: C11 순수성 확인 (게이트 청크)**

새로 쓴 영어 주석에 금지 단어가 없는지 먼저 확인한다.

Run:
```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && TEST_FROM=1 TEST_TO=3 node engine.test.js
```
Expected: `PASS 1 C11 engine.js source has no DOM symbols` 포함, exit 0.

- [ ] **Step 4: 기준선 생성 스크립트를 돌려 fixture를 쓴다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && node -e "
const E = require('./engine.js'); const fs = require('fs');
const SEEDS = [1, 2, 3, 4];
const rows = {};
for (const id of Object.keys(E.PARK_FIELD_MECHS).sort())
  for (const seed of SEEDS)
    rows['field/' + id + '/' + seed] = E._parkYardSig(E.parkFieldBuild(E.PARK_FIELD_MECHS[id].cell(seed)));
for (const kind of Object.keys(E._PARK_KIND_ARCHS_X).sort())
  for (const arch of E._PARK_KIND_ARCHS_X[kind])
    for (const seed of [1, 2])
      rows['walk/' + kind + '/' + arch + '/' + seed] = E._parkYardSig(E.makeParkTask(kind, {
        goalVariant: 'harvest', arch, hazard: { kind: 'meadow', damage: 1, d: 2 },
        seed, safetyForm: 'static', mech: { goalMech: 'harvest', safetyMech: 'static' } }));
for (const seed of SEEDS)
  rows['push/' + seed] = E._parkYardSig(E.makeParkPushTask({ seed }));
for (const seed of SEEDS)
  rows['slide/' + seed] = E._parkYardSig(E._parkSlideBuild({
    goalVariant: 'harvest', arch: E.PARK_SLIDE_ARCH, hazard: { kind: 'meadow', damage: 1, d: 2 },
    seed, safetyForm: 'static', mech: { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' } }));
fs.writeFileSync('fixtures/pre-yard-registry-boards.json',
  JSON.stringify({ generated: 'pre-yard-registry baseline, seeds 1..4 (walk 1..2)', rows }, null, 1));
console.log('rows', Object.keys(rows).length);
"
```
Expected: `rows 158` 부근(field 28×4=112 + 걷기 12×2=24 + push 4 + slide 4 = 144 이상). **실제 출력된 수를 기록한다** — 다음 단계의 게이트가 그 수를 단언한다.

만약 `push/*` 또는 `slide/*` 행이 예외로 죽으면, 그 계보는 셀 모양이 다르다는 뜻이다. `_parkPushCellPub`(campaign.js:3540)과 `_parkSlideBuild`의 실제 인자 모양을 읽어 셀을 맞춘 뒤 다시 돌린다 — **예외를 삼키지 말 것.**

- [ ] **Step 5: 게이트를 `engine.test.js` 말미에 추가**

`PARK-SESSION-SEAT` 게이트 블록 뒤에 붙인다. `<N>`은 Step 4가 출력한 실제 행 수로 채운다.

```js
/* ---- GATE: PARK-YARD-FROZEN — the yard registry may move names, never geometry (2026-07-30) ----
 * THE HOLE: the yard registry refactor (PARK_YARDS / parkYardOf / parkBoardBuild) touches the ONE
 * build convention every crossing rides. Nothing in the suite hashes a board's terrain, so a
 * refactor could re-seat one yard by a single cell and every existing bar would still read green
 * (the bars measure playouts, and a playout on a slightly different board is still a valid
 * playout). This gate freezes the bytes: the fixture was dumped from the tree BEFORE the registry
 * existed, so a diff here means the refactor changed a board, which is out of scope by definition.
 * NON-VACUITY (measured 2026-07-30, units = yard-seed rows): the fixture holds <N> rows; flipping
 * one cell of the siege yard's wall set turned 4 rows red, and the flip was reverted. */
test('PARK-YARD-FROZEN: every yard builds byte-identically to the pre-registry baseline', () => {
  const golden = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/pre-yard-registry-boards.json'), 'utf8'));
  const rows = {};
  const SEEDS = [1, 2, 3, 4];
  for (const id of Object.keys(E.PARK_FIELD_MECHS).sort())
    for (const seed of SEEDS)
      rows['field/' + id + '/' + seed] = E._parkYardSig(E.parkFieldBuild(E.PARK_FIELD_MECHS[id].cell(seed)));
  for (const kind of Object.keys(E._PARK_KIND_ARCHS_X).sort())
    for (const arch of E._PARK_KIND_ARCHS_X[kind])
      for (const seed of [1, 2])
        rows['walk/' + kind + '/' + arch + '/' + seed] = E._parkYardSig(E.makeParkTask(kind, {
          goalVariant: 'harvest', arch, hazard: { kind: 'meadow', damage: 1, d: 2 },
          seed, safetyForm: 'static', mech: { goalMech: 'harvest', safetyMech: 'static' } }));
  for (const seed of SEEDS) rows['push/' + seed] = E._parkYardSig(E.makeParkPushTask({ seed }));
  for (const seed of SEEDS)
    rows['slide/' + seed] = E._parkYardSig(E._parkSlideBuild({
      goalVariant: 'harvest', arch: E.PARK_SLIDE_ARCH, hazard: { kind: 'meadow', damage: 1, d: 2 },
      seed, safetyForm: 'static', mech: { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' } }));
  const gk = Object.keys(golden.rows).sort(), rk = Object.keys(rows).sort();
  assert.deepStrictEqual(rk, gk, 'yard-seed row SET changed — a yard was added or removed');
  const drift = gk.filter(k => golden.rows[k] !== rows[k]);
  assert.deepStrictEqual(drift, [], 'geometry drifted on: ' + drift.join(' '));
  console.log(`  [PARK-YARD-FROZEN] ${gk.length} yard-seed rows byte-identical to the pre-registry baseline`);
});
```

- [ ] **Step 6: 게이트를 돌려 green을 확인한다**

새 게이트의 테스트 번호를 먼저 찾는다:
```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && grep -c "^test(" engine.test.js
```
그 수가 마지막 테스트 번호다. `TEST_FROM=<그 수> TEST_TO=<그 수> node engine.test.js`로 단독 실행.
Expected: `PASS <n> PARK-YARD-FROZEN: …` + `[PARK-YARD-FROZEN] <N> yard-seed rows byte-identical …`

- [ ] **Step 7: 비공허성을 실측한다 — 일부러 red를 만든다**

`engine.js`의 siege 빌더에서 벽 한 칸을 임시로 옮긴다(`PARK_FIELD_MECHS.siege` 근처 `_parkSiegeBuild`에서 `wall.add(...)` 한 줄에 `+1`). 게이트를 다시 돌려 **red와 red가 된 행 수를 기록**하고, 즉시 되돌린다.
Expected: `geometry drifted on: field/siege/1 field/siege/2 …` — 이 실측 수치를 Step 5 게이트 주석의 `NON-VACUITY` 줄에 적어 넣는다(현재는 "4 rows"로 적혀 있으니 실제 값으로 교체).

- [ ] **Step 8: 되돌림을 확인한다**

Run: `TEST_FROM=<n> TEST_TO=<n> node engine.test.js`
Expected: PASS.

- [ ] **Step 9: 커밋**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && git add engine.js engine.test.js fixtures/pre-yard-registry-boards.json && git commit -m "test(park): PARK-YARD-FROZEN — freeze every yard's geometry before the registry lands

The registry refactor moves names and dispatch, never geometry, but nothing in the
suite hashed a board's terrain — a yard re-seated by one cell would have read green
on every existing bar. _parkYardSig fingerprints terrain plus the field mechanic's
own entity bag, and the fixture was dumped from the tree BEFORE the registry existed.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

## Task 2: `PARK_YARDS` 레지스트리와 `parkYardOf`

**Files:**
- Modify: `engine.js` — Task 1이 넣은 `_parkYardSig` 뒤에 레지스트리와 `parkYardOf` 추가 + exports 꼬리
- Modify: `engine.test.js` — 말미에 `PARK-YARD-REGISTRY` 게이트

**Interfaces:**
- Consumes: `E._parkYardSig`(Task 1), `PARK_FIELD_MECHS`(기존, 28항목 각 `.cell`/`.build`/`.admits`), `_PARK_KIND_ARCHS_X`(기존), `PARK_SLIDE_ARCH`(기존, `'court'`)
- Produces: `E.PARK_YARDS` — `{ [yardId]: { id, lineage, kindsDeclared, build } }`, 35항목. `lineage` ∈ `'walk'|'push'|'field'`. `kindsDeclared`는 걷기만 배열, 그 외 `null`.
- Produces: `E.parkYardOf(kind, cell) -> string` — 어떤 셀에도 마당 id를 답한다. 절대 `null`을 반환하지 않는다.
- Produces: `E.PARK_YARD_SLIDE_ON` — `'court'`. SLIDE가 붙는 마당 id(별도 항목이 아니라 계보 표시).

- [ ] **Step 1: 실패하는 게이트를 먼저 쓴다**

`engine.test.js` 말미에 추가. 아직 `PARK_YARDS`가 없으므로 실패해야 한다.

```js
/* ---- GATE: PARK-YARD-REGISTRY — one table names every map in the park (2026-07-30) ----
 * THE HOLE: before this, "which map is this board?" had no single answer. The walk pool knew 6
 * archetypes, the PUSH frame and 28 field yards had no name at all, and the dispatch lived in a
 * four-way switch up in the campaign layer. A new field mechanic could land with its yard
 * invisible to every survey and to the tutorial. This gate asserts the registry is TOTAL: it
 * derives its field entries from PARK_FIELD_MECHS (so a new mechanic cannot be forgotten) and
 * parkYardOf answers for every lineage.
 * NON-VACUITY (measured 2026-07-30, units = yards): 35 = walk 6 + push 1 + field 28; deleting the
 * auto-derivation left 7 and turned this red. */
test('PARK-YARD-REGISTRY: every yard is registered and parkYardOf answers for all four lineages', () => {
  const Y = E.PARK_YARDS;
  const fieldIds = Object.keys(E.PARK_FIELD_MECHS);
  const walkIds = [...new Set(Object.values(E._PARK_KIND_ARCHS_X).flat())];
  assert.strictEqual(walkIds.length, 6, 'walk archetype count moved');
  assert.strictEqual(fieldIds.length, 28, 'field mechanic count moved');
  assert.strictEqual(Object.keys(Y).length, walkIds.length + 1 + fieldIds.length, 'registry is not total');
  for (const id of walkIds) {
    assert.ok(Y[id], 'walk yard missing: ' + id);
    assert.strictEqual(Y[id].lineage, 'walk', id + ' lineage');
    assert.ok(Array.isArray(Y[id].kindsDeclared) && Y[id].kindsDeclared.length, id + ' declares no kind');
  }
  for (const id of fieldIds) {
    assert.ok(Y[id], 'field yard missing: ' + id);
    assert.strictEqual(Y[id].lineage, 'field', id + ' lineage');
    assert.strictEqual(Y[id].kindsDeclared, null, id + ' must not declare a kind — the SLOT picks it');
    assert.strictEqual(typeof Y[id].build, 'function', id + ' has no builder');
  }
  assert.ok(Y.push && Y.push.lineage === 'push' && Y.push.kindsDeclared === null, 'push yard missing');
  assert.strictEqual(E.PARK_YARD_SLIDE_ON, E.PARK_SLIDE_ARCH, 'slide lineage must ride PARK_SLIDE_ARCH');
  // parkYardOf is TOTAL over the four lineages.
  assert.strictEqual(E.parkYardOf('m1', { arch: 'serpent', mech: { goalMech: 'harvest', safetyMech: 'static' } }), 'serpent');
  assert.strictEqual(E.parkYardOf('m1', { mech: { moveMech: 'push' } }), 'push');
  assert.strictEqual(E.parkYardOf('m1', { mech: { moveMech: 'slide' } }), E.PARK_SLIDE_ARCH);
  assert.strictEqual(E.parkYardOf('m3', { mech: { fieldMech: 'siege' } }), 'siege');
  // an arch outside the kind's pool falls back to the kind's default, exactly as _parkArchOf does
  assert.strictEqual(E.parkYardOf('m3', { arch: 'comb', mech: { safetyMech: 'static' } }), 'islands');
  console.log(`  [PARK-YARD-REGISTRY] ${Object.keys(Y).length} yards: walk ${walkIds.length} + push 1 + field ${fieldIds.length}; parkYardOf total over 4 lineages`);
});
```

- [ ] **Step 2: 게이트가 실패하는 것을 확인한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && N=$(grep -c "^test(" engine.test.js) && TEST_FROM=$N TEST_TO=$N node engine.test.js
```
Expected: `FAIL: PARK-YARD-REGISTRY` — `TypeError: Cannot convert undefined or null to object` 부근(아직 `E.PARK_YARDS`가 없음).

- [ ] **Step 3: 레지스트리와 `parkYardOf`를 구현한다**

`engine.js`의 `_parkSigHash` 뒤에 넣는다. **`PARK_FIELD_MECHS`는 이 지점보다 아래(7410행)에서 채워지므로, 레지스트리는 지연 구축(lazy)해야 한다** — 모듈 로드 시점에 순회하면 빈 객체를 본다.

```js
// PARK_YARDS — the ONE table of every map in the park (2026-07-30). Four lineages build park
// boards, and until now only one of them had names: the walk archetype pool. The PUSH frame and
// every field mechanic's own yard were nameless, so no survey and no doc could enumerate them.
// This table gives each yard a name and a lineage WITHOUT touching how any of them is built —
// geometry is frozen by the PARK-YARD-FROZEN gate.
//   walk  — the archetype pool; the ONLY lineage that declares which kinds it may live under
//           (_PARK_KIND_ARCHS_X, reverse-indexed). Seed picks which one a leg gets.
//   slide — not an entry of its own: PARK_SLIDE_ARCH pins every slide leg onto the court yard,
//           so slide is a lineage MARK on that entry (PARK_YARD_SLIDE_ON names it).
//   push  — the verb module's own frame, one yard shared by ten legs.
//   field — one yard per registered mechanic, derived from PARK_FIELD_MECHS so that building a
//           new mechanic adds ZERO lines here (the same promise the crossing builder keeps).
// kindsDeclared is null outside walk ON PURPOSE: a field yard does not constrain kind — the SLOT
// picks kind, and nothing in the bomb module asks for m1. What kinds a yard is actually seen
// under is a MEASURED fact, and tools/yard-sweep.mjs measures it.
const PARK_YARD_SLIDE_ON = PARK_SLIDE_ARCH;
let _PARK_YARDS_CACHE = null;
function _parkYardsBuild() {
  const out = {};
  const kindsOf = (arch) => Object.keys(_PARK_KIND_ARCHS_X)
    .filter(k => _PARK_KIND_ARCHS_X[k].indexOf(arch) >= 0);
  for (const arch of [...new Set(Object.values(_PARK_KIND_ARCHS_X).flat())])
    out[arch] = { id: arch, lineage: 'walk', kindsDeclared: kindsOf(arch),
                  build: (kind, cell) => makeParkTask(kind, cell) };
  out.push = { id: 'push', lineage: 'push', kindsDeclared: null,
               build: (kind, cell) => makeParkPushTask({ seed: cell.seed }) };
  for (const id of Object.keys(PARK_FIELD_MECHS))
    out[id] = { id, lineage: 'field', kindsDeclared: null,
                build: (kind, cell) => parkFieldBuild(cell) };
  return out;
}
// Lazy: PARK_FIELD_MECHS is populated by registrations that run BELOW this point in the file, so
// a table built at module-eval time would see an empty registry.
function _parkYards() { return (_PARK_YARDS_CACHE ||= _parkYardsBuild()); }
// parkYardOf(kind, cell): names the yard of ANY park cell. Total by construction — the final
// branch is the walk pool, and _parkArchOf already falls an out-of-pool arch back to the kind's
// default, so there is no cell this cannot answer for.
function parkYardOf(kind, cell) {
  const m = (cell && cell.mech) || {};
  if (m.fieldMech) return m.fieldMech;
  if (m.moveMech === 'push') return 'push';
  if (m.moveMech === 'slide') return PARK_YARD_SLIDE_ON;
  return _parkArchOf(kind, cell);
}
```

`PARK_YARDS`를 **getter로** exports에 노출한다(지연 구축을 감추기 위해). exports 객체 리터럴에는 getter를 쓸 수 없으니, exports 블록 **뒤**에 한 줄 붙인다. `module.exports` 대입이 끝난 지점을 찾아 그 다음에:

```js
Object.defineProperty(module.exports, 'PARK_YARDS', { get: _parkYards, enumerable: true });
```

그리고 exports 객체 리터럴 안, Task 1이 넣은 `_parkYardSig,` 줄 뒤에:

```js
  parkYardOf, PARK_YARD_SLIDE_ON,
```

- [ ] **Step 4: 게이트가 통과하는 것을 확인한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && N=$(grep -c "^test(" engine.test.js) && TEST_FROM=$((N-1)) TEST_TO=$N node engine.test.js
```
Expected: `PASS` 두 줄 — `PARK-YARD-FROZEN`(여전히 green)과 `PARK-YARD-REGISTRY`. 후자 로그는 `35 yards: walk 6 + push 1 + field 28`.

만약 UMD 꼬리 때문에 `Object.defineProperty` 지점을 찾기 어렵다면, `module.exports = {...}` 대입 직후이자 `typeof window` 가드 **앞**에 넣는다. 브라우저 경로(`window.ENGINE`)도 같은 객체를 받으므로 한 줄로 둘 다 덮인다.

- [ ] **Step 5: 비공허성 실측 — 자동 파생을 지워 red를 본다**

`for (const id of Object.keys(PARK_FIELD_MECHS))` 루프를 임시로 주석 처리하고 게이트를 돌려, 레지스트리 항목 수가 몇으로 떨어지는지 기록한다. 즉시 되돌리고, 실측값을 Step 1 게이트 주석의 `NON-VACUITY` 줄에 적는다(현재 "left 7"로 적혀 있으니 실제 값으로 교체).

- [ ] **Step 6: 커밋**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && git add engine.js engine.test.js && git commit -m "feat(park): PARK_YARDS — one table names every map, and parkYardOf answers for any cell

Four lineages build park boards and only one of them had names. The walk pool knew
6 archetypes; the PUSH frame and 28 field yards were nameless, so no survey could
enumerate them. Field entries derive from PARK_FIELD_MECHS, so a new mechanic adds
zero lines here. kindsDeclared stays null outside walk on purpose — the slot picks
kind, and the bomb module never asked for m1.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

## Task 3: `parkBoardBuild` 단일 진입점 — campaign의 4갈래 switch를 접는다

**Files:**
- Modify: `engine.js` — `parkYardOf` 뒤에 `parkBoardBuild` + exports
- Modify: `campaign.js:3570` `_parkCrossBoard` 본문
- Modify: `engine.test.js` — 말미에 `PARK-YARD-BUILD-SAME` 게이트

**Interfaces:**
- Consumes: `E.parkYardOf`, `E.PARK_YARDS`(Task 2), `E._parkYardSig`(Task 1)
- Produces: `E.parkBoardBuild(kind, cell) -> board` — 네 계보를 모두 짓는 단일 진입점. 기존 `_parkCrossBoard`와 **바이트 동일**해야 한다.

- [ ] **Step 1: 실패하는 게이트를 먼저 쓴다**

`engine.test.js` 말미에 추가. `_parkCrossBoard`의 기존 4갈래 결과와 새 `parkBoardBuild`의 결과가 같은지 비교한다 — 슬롯 해결(19초/시드)을 피하려고 **셀을 직접 합성**한다.

```js
/* ---- GATE: PARK-YARD-BUILD-SAME — the single entry point builds what the old switch built ----
 * THE HOLE: _parkCrossBoard's four-way switch is the ONE build convention the picker filter, the
 * crossing runner, the row scorer, and the app surfaces all share. Folding it into
 * parkBoardBuild is a pure move, and this gate is what makes "pure" checkable: the same cell
 * through both paths must yield the same _parkYardSig. Cells are synthesized rather than resolved
 * through parkCrossings, which costs about 19 seconds per seed (measured 2026-07-30) and has no
 * place in the suite.
 * NON-VACUITY (measured 2026-07-30, units = cell rows): <N> rows compared; making parkBoardBuild
 * ignore the field branch turned <M> of them red, and the change was reverted. */
test('PARK-YARD-BUILD-SAME: parkBoardBuild reproduces the four-way crossing build exactly', () => {
  const CAMP = require('./campaign.js');
  const rows = [];
  const cmp = (label, kind, cell) => {
    const a = E._parkYardSig(CAMP._parkCrossBoard(kind, cell));
    const b = E._parkYardSig(E.parkBoardBuild(kind, cell));
    rows.push(label);
    assert.strictEqual(b, a, 'build diverged on ' + label);
  };
  for (const seed of [1, 2, 3]) {
    for (const id of Object.keys(E.PARK_FIELD_MECHS))
      cmp('field/' + id + '/' + seed, 'm1', E.PARK_FIELD_MECHS[id].cell(seed));
    cmp('push/' + seed, 'm1', { goalVariant: 'boxpad', hazard: { kind: 'meadow', damage: 1, d: 2 },
      seed, safetyForm: 'static', mech: { goalMech: 'boxpad', safetyMech: 'static', moveMech: 'push' } });
    cmp('slide/' + seed, 'm1', { goalVariant: 'harvest', arch: E.PARK_SLIDE_ARCH,
      hazard: { kind: 'meadow', damage: 1, d: 2 }, seed, safetyForm: 'static',
      mech: { goalMech: 'harvest', safetyMech: 'static', moveMech: 'slide' } });
    for (const kind of Object.keys(E._PARK_KIND_ARCHS_X))
      for (const arch of E._PARK_KIND_ARCHS_X[kind])
        cmp('walk/' + kind + '/' + arch + '/' + seed, kind, { goalVariant: 'harvest', arch,
          hazard: { kind: 'meadow', damage: 1, d: 2 }, seed, safetyForm: 'static',
          mech: { goalMech: 'harvest', safetyMech: 'static' } });
  }
  console.log(`  [PARK-YARD-BUILD-SAME] ${rows.length} cell rows identical through both paths`);
});
```

`CAMP._parkCrossBoard`가 export되어 있지 않다면, `campaign.js`의 CAMP exports 블록에 `_parkCrossBoard,`를 추가한다(게이트 전용 노출 — 기존 `_parkPushCellPub` 등과 같은 관례).

- [ ] **Step 2: 게이트가 실패하는 것을 확인한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && N=$(grep -c "^test(" engine.test.js) && TEST_FROM=$N TEST_TO=$N node engine.test.js
```
Expected: FAIL — `E.parkBoardBuild is not a function`.

- [ ] **Step 3: `parkBoardBuild`를 구현한다**

`engine.js`의 `parkYardOf` 뒤에 넣는다. **`_parkCrossBoard`의 분기 순서와 조건을 그대로** 옮긴다 — 특히 `safetyMech !== 'static'`일 때 `_parkTaskBuild(kind, cell, 0)`을 쓰고 static일 때만 `makeParkTask`를 쓴다는 구분은 측정된 관례다.

```js
// parkBoardBuild(kind, cell): the ONE build entry point for every park board. This is the
// four-branch convention that used to live in the campaign layer, moved down beside the registry
// that names its outputs — same branches, same order, same conditions, byte-identical boards
// (PARK-YARD-BUILD-SAME). It names no mechanic: a field cell dispatches through the registry, so
// a new mechanic still adds zero lines here.
//   A non-static safety mechanism builds CANDIDATE 0 directly, because makeParkTask's k-sweep
//   admissibility predicate is measured for static and relational demo forms only — a k>0 pick
//   would silently diverge from every gate that measured candidate 0.
function parkBoardBuild(kind, cell) {
  const m = (cell && cell.mech) || {};
  if (m.fieldMech) return parkFieldBuild(cell);
  if (m.moveMech === 'push') {
    const st = makeParkPushTask({ seed: cell.seed });
    st.park.cell = cell;          // render-only PUBLIC summary; the engine never reads it back
    return st;
  }
  if (m.moveMech === 'slide') return _parkSlideBuild(cell);
  return m.safetyMech !== 'static' ? _parkTaskBuild(kind, cell, 0) : makeParkTask(kind, cell);
}
```

exports 블록의 `parkYardOf, PARK_YARD_SLIDE_ON,` 줄에 `parkBoardBuild`를 더한다:

```js
  parkYardOf, parkBoardBuild, PARK_YARD_SLIDE_ON,
```

- [ ] **Step 4: 게이트가 통과하는 것을 확인한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && N=$(grep -c "^test(" engine.test.js) && TEST_FROM=$((N-2)) TEST_TO=$N node engine.test.js
```
Expected: `PASS` 세 줄. `[PARK-YARD-BUILD-SAME] <N> cell rows identical through both paths`. **출력된 행 수를 Step 1 주석의 `<N>`에 적어 넣는다.**

- [ ] **Step 5: campaign의 `_parkCrossBoard`를 호출 한 줄로 접는다**

`campaign.js:3570`의 함수 **본문만** 바꾼다. 위쪽 주석 블록(3546~3569)은 왜 이 관례가 있는지를 설명하는 측정 기록이므로 **지우지 말고**, 마지막에 한 줄을 덧붙인다.

```js
// 2026-07-30: the four branches moved down to E.parkBoardBuild, beside the PARK_YARDS registry
// that names their outputs. Byte-identical by gate (PARK-YARD-BUILD-SAME) — this is a pure move.
function _parkCrossBoard(kind, cell) {
  return E.parkBoardBuild(kind, cell);
}
```

- [ ] **Step 6: 게이트 셋을 다시 돌린다**

Run: `TEST_FROM=$((N-2)) TEST_TO=$N node engine.test.js` (N은 Step 4와 동일)
Expected: `PASS` 세 줄. 이제 `PARK-YARD-BUILD-SAME`은 양쪽이 같은 함수를 부르므로 동어반복이 된다 — **그래서 이 게이트의 값은 Step 4에서 이미 다 나왔다.** 게이트 주석에 그 사실을 한 줄로 남긴다:

```js
 * AFTER THE FOLD: both sides now call the same function, so this gate is tautological going
 * forward. Its value was spent at the moment of the move (Step 4 above, <N> rows green while the
 * two implementations were still separate). It stays as a tripwire: if anyone re-opens a second
 * build path in the campaign layer, this is where the divergence surfaces.
```

- [ ] **Step 7: 크로싱 층에서 실제로 같은지 잰다 (background)**

셀 합성이 아니라 **실제 슬롯 해결**로 한 시드를 확인한다. 약 19초.

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && node -e "
const C = require('./campaign.js'); const E = require('./engine.js');
let n = 0;
for (const sl of C.parkCrossings(1))
  for (const leg of ['demoCell', 'playCell']) {
    if (!sl[leg]) continue;
    const sig = E._parkYardSig(E.parkBoardBuild(sl.kind, sl[leg]));
    const yard = E.parkYardOf(sl.kind, sl[leg]);
    if (!yard) throw new Error('parkYardOf returned nothing for ' + sl.slot + '.' + leg);
    n++;
  }
console.log('legs resolved and named:', n, '(seed 1)');
"
```
Expected: `legs resolved and named: 60` — 시드 1에서 30슬롯 전부가 두 다리를 다 갖는다는 것은 이미 실측했다(2026-07-30). 60이 아니면 슬롯 구성이 바뀐 것이니 멈추고 확인한다. 예외 없이 끝나야 한다.

- [ ] **Step 8: 전체 스위트 회귀 (background 필수)**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && node engine.test.js > /private/tmp/claude-501/-Users-bagjuhyeon-Library-Mobile-Documents-com-apple-CloudDocs-Workspace-AgentnessArena/6d868df6-de11-47e5-b6f8-bdec189f1b24/scratchpad/suite-yard.log 2>&1
```
`run_in_background: true`로 돌리고 로그를 감시한다. **실측 약 32분.** Expected: 마지막 줄 `ALL PASS <total>`. FAIL이 나오면 그 테스트를 단독 청크로 재현해 진단한다.

- [ ] **Step 9: 커밋**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && git add engine.js campaign.js engine.test.js && git commit -m "feat(park): parkBoardBuild — one build entry point, and the campaign switch folds to a call

The four-way switch was the one build convention the picker filter, the crossing
runner, the row scorer, and the app surfaces all shared, and it sat in the campaign
layer away from anything that could name its outputs. Moved down beside PARK_YARDS,
same branches in the same order. PARK-YARD-BUILD-SAME compared both paths while they
were still separate; PARK-YARD-FROZEN keeps the bytes honest from here.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

## Task 4: 로스터 수리 — y29·y31을 접고 y33을 앉힌다

`check-doc` 검사 A가 지금 red다. 이 Task 뒤로는 그 신호를 신뢰할 수 있다. **엔진과 무관한 문서 작업**이므로 Task 1~3과 순서를 바꿔도 된다.

**Files:**
- Modify: `tutorial/index.html` — `GAMES` 배열(≈1670~1890행), §05 로스터 표(≈810~850행), §03 캡션 수치(569행), 목차·머리말 수치(256·260·298·305·392·566·800행)
- Test: `node tutorial/check-doc.mjs`

**Interfaces:**
- Consumes: `campaign.js` `PARK_CROSSINGS` 30행(라이브 15 · 미리보기 15) — `check-doc.mjs`가 정규식으로 읽는 진실
- Produces: `check-doc` 검사 A green. Task 6·7이 이 위에 쌓는다.

- [ ] **Step 1: 편집 직전에 파일 상태를 확인한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && ls -la tutorial/index.html && node tutorial/check-doc.mjs; node tutorial/check-doc.mjs --facts 2>/dev/null | head -5
```
Expected: 검사 A만 FAIL — `없는 것: y33 / 모르는 것: y29 y31`. `--facts`는 `crossings : 30`, `live` 15개, `preview` 15개를 찍는다. **병행 라이터가 또 손댔을 수 있으니 이 출력을 기준으로 삼는다.**

- [ ] **Step 2: y33의 사실을 확인한다 (아래 값은 이미 실측으로 확인됨)**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && sed -n '3315,3318p' campaign.js && sed -n '20618,20624p' engine.js && grep -n "^| y33" docs/superpowers/specs/2026-07-29-separation-map.md
```
확인해야 하는 값(2026-07-30 실측):

| 사실 | 값 | 출처 |
|---|---|---|
| 슬롯 행 | `kind:'m1'` · `mechanic:'yield'` · `si:37` · `ship:false, open:true` | campaign.js:3315 |
| 시연 다리 | `goalMech:'harvest'`, `safetyMech:'phase'` — 걷기 수확 + **페이즈 시계** | campaign.js:3316 |
| 플레이 다리 | `goalMech:'harvest'`, `safetyMech:'static'`, `fieldMech:'yield'` | campaign.js:3317 |
| 마당 크기 | `PARK_YIELD_N = 16` | engine.js:20661 |
| 포즈하는 쌍 | `[['G','C'],['G','N'],['C','N']]` — **세 쌍 전부** | engine.js:20663 |
| 분리 지도 | `SHIPPABLE · 144/144 · GC 1.00 · GN 1.00 · CN 1.00 · 오독 0` | separation-map.md:317 |

**campaign.js의 y33 행에는 측정 머리말이 없다**(세 줄뿐) — 수치의 출처는 분리 지도 스펙이다. 그것을 §05 비고 칸에 쓴다.

- [ ] **Step 3: `GAMES` 배열에서 y29·y31 항목을 지우고 y33을 넣는다**

y29 항목(`{ id:'y29', name:'무궁화 꽃이 피었습니다', …}`)과 y31 항목을 삭제한다. y54 항목 뒤에 y33을 추가한다. **이미지는 없다** — `showGame`이 `${d.img ? … : ''}`로 감싸므로 `img` 키를 빼면 텍스트만 렌더된다(Task 8에서 캡처).

```js
  { id:'y33', name:'외나무다리', live:false,
    demo:{ txt:'걷기 수확 + 페이즈 시계 — 붉은 구간일 때만 밭이 뭅니다. 시계 핍을 읽으세요.',
           cap:'<b>demo.</b> 걷기 수확이지만 안전이 <b>페이즈 시계</b>를 탑니다(<code>safetyMech:\'phase\'</code>) — 위험 밭이 붉은 구간에만 아픕니다. 읽을 것은 요령이 아니라 <b>마음의 순서</b>입니다.' },
    play:{ txt:'한 칸 폭 외나무다리에서 마주친 둘 — 누가 물러서는가. 16×16 마당입니다.',
           cap:'<b>play.</b> 한 칸 폭 통로에서 걷는 이와 동료가 마주칩니다. 비켜 줄 곳(<code>pockets</code>)은 정해져 있고, 썩은 칸(<code>rotten</code>)은 밟으면 안 됩니다. <b>세 쌍(G-C · G-N · C-N)을 전부 포즈하는 유일한 걷기 셀</b>입니다(<span class="ref">engine.js:20663</span>).' },
    note:'미리보기이지만 <b>수치는 가장 좋습니다</b> — 분리 지도(2026-07-29)에서 충실 완주 144<span class="sub">/144</span> · G-C·G-N·C-N <b>세 쌍 모두 1.00</b> · 오독 0으로 <code>SHIPPABLE</code> 판정을 받았습니다. 즉 <b>드롭 질문이 아니라 승격 질문</b>입니다. 목적형 셀로서 C-N을 1.00으로 여는 사례이기도 합니다(“죽지 않는 goal 마음”이 C-N을 막는 일반 병목의 반례 셋 중 하나 — y8·y10과 함께). ⚠ <b>번호 재사용 주의</b>: 아이디어 보드 §06의 y33은 <b>서치라이트</b>(<code>beam</code>, 접힌 후보)이고, 이 게임은 <b>외나무다리</b>(<code>yield</code>)입니다.' },
```

- [ ] **Step 4: §05 로스터 표를 고친다**

y29·y31 `<tr>` 두 줄을 지우고, y54 행 뒤에 y33 행을 넣는다. 표 아래 `<p class="sub">`의 "미리보기 16종"을 **15종**으로 고친다.

그리고 표 **뒤**에 접힌 슬롯 기록 절을 새로 넣는다:

```html
<h3 id="folded">접힌 슬롯 둘 <span class="sub">— 모듈은 살아 있습니다</span></h3>
<p>
  2026-07-29에 슬롯 두 개를 접었습니다. 게임이 고장 나서가 아니라, <strong>그 슬롯이 재려던 것을
  다른 슬롯이 이미 더 잘 재고 있었기</strong> 때문입니다. 모듈(게임을 굴리는 코드)은 그대로 남아
  있고, §04 맵 도감에서는 <strong>쓰는 슬롯 없음</strong>으로 표시됩니다.
</p>
<ul class="clean">
  <li><strong>y29 무궁화 꽃이 피었습니다</strong>(<code>statue</code>) — 관계 우회 기하가
    admission을 붕괴시켜 <strong>하트 예산 마진이 0</strong>이었습니다. 인형 클록이라는 발명은
    <strong>y46 조여드는 무궁화</strong>와 <strong>y53 회전 등대</strong>가 계승해 둘 다 승격했습니다.</li>
  <li><strong>y31 릴레이 카운터</strong>(<code>relay</code>) — 쌍 바가 (복원 ∧ 흉내0)의
    <strong>결합 조건</strong>이라, 표면 흉내가 구조적 50%인 동안에는 <strong>원리상 0에 고정</strong>됩니다.
    튜닝으로 열 문이 아니었습니다.</li>
</ul>
```

- [ ] **Step 5: 수치를 31 → 30으로 갱신한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && grep -n "31타일\|31게임\|미리보기 16\|라이브 15\|31개" tutorial/index.html
```
찾은 자리마다 고친다: **31타일 → 30타일**, **31게임 → 30게임**, **미리보기 16 → 15**, 라이브는 **15** 그대로. §03 캡션(569행)의 긴 연혁 문장에는 마지막에 한 문장을 덧붙인다 — 캡처는 여전히 31타일 판이므로 정직하게 밝힌다:

```
<b>2026-07-29에 y29 무궁화·y31 릴레이의 슬롯이 접혀 30타일이 되었습니다</b>(라이브 15 · 미리보기 15) — 위 캡처는 그 직전의 31타일 판이라, 접힌 두 타일이 아직 보입니다.
```

- [ ] **Step 6: 검사 A가 green인지 확인한다**

Run: `cd "…/AgentnessArena" && node tutorial/check-doc.mjs`
Expected: 검사 A가 사라진다. 검사 G(맵 도감 배지 vs 실측)는 여전히 red일 수 있다 — `arch-facts.json`이 y29·y31을 담고 있기 때문. **Task 7이 그 파일을 대체하므로 여기서는 G만 남는 것이 정상이다.** G 말고 다른 검사가 FAIL이면 멈추고 진단한다.

- [ ] **Step 7: 커밋**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && git add tutorial/index.html && git commit -m "docs(park): the roster follows the code — y29/y31 folded, y33 seated, 30 tiles

check-doc's check A was already red: the doc carried 31 cards against 30 crossings,
missing y33 yield and still holding the two slots 8e14e62 dropped. The folded slots
get a record of their own rather than vanishing, because their modules are alive and
y46/y53 inherit y29's doll clock.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

## Task 5: `tools/yard-sweep.mjs` — 마당별 사실을 측정한다

**Files:**
- Create: `tools/yard-sweep.mjs`
- Create (출력): `tutorial/yard-facts.json`

**Interfaces:**
- Consumes: `E.PARK_YARDS`, `E.parkYardOf`, `E.parkBoardBuild`, `E._parkYardSig`(Task 1~3), `C.parkCrossings(seed)`(기존)
- Produces: `tutorial/yard-facts.json` —
  ```
  { seeds, generated,
    yards: { "<yardId>": {
      lineage, kindsDeclared,          // 레지스트리가 말하는 것 (field/push는 null)
      kindsObserved: ["m1", …],        // 실측 — 이 마당이 실제로 관찰된 kind
      slots: { demo: [{g, n}], play: [{g, n}] },
      N, terrain: { walk, verge, deep, wall },
      sig,                             // 대표 보드의 _parkYardSig — 도감이 표시하진 않지만 추적용
      entities: [{ key, kind, size }]  // park.<id> 주머니: Set/Array는 size, 수는 value
    } } }
  ```
  Task 6의 `YARDS` 배열과 Task 7의 검사 G·H가 읽는다. 지어지지 않는 마당은 `terrain: { error }`를 갖는다.

- [ ] **Step 1: 스위프를 쓴다**

```js
// tools/yard-sweep.mjs — 마당(yard) 사용처·기하 실측기.
// PARK_YARDS는 마당의 이름과 계보를 말하지만, 어떤 kind 밑에서 실제로 쓰이는지는 슬롯이 정한다.
// parkCrossings(seed)를 시드 1..N으로 돌려 슬롯별 demo/play 다리의 마당을 전수 해결하고,
// 마당마다 한 번씩 보드를 지어 N·지형 구성·entity 인벤토리를 측정한다.
// 출력: tutorial/yard-facts.json  (Task 6의 YARDS 데이터와 check-doc.mjs의 검사 G/H/I가 읽는다)
//
// BACKGROUND ONLY — parkCrossings는 실측 약 19초/시드다. 테스트 스위트에 합류시키지 말 것
// (tools/preview-sweep.mjs 머리말의 같은 규칙).
import { createRequire } from 'node:module';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const req = createRequire(import.meta.url);
const C = req(join(ROOT, 'campaign.js'));
const E = req(join(ROOT, 'engine.js'));
const SEEDS = Number(process.argv[2]) || 24;

const Y = E.PARK_YARDS;
const yards = {};
for (const [id, y] of Object.entries(Y))
  yards[id] = { lineage: y.lineage, kindsDeclared: y.kindsDeclared,
                kindsObserved: [], slots: { demo: [], play: [] },
                N: null, terrain: null, entities: [] };

// ---- 사용처: 슬롯 × 다리 전수 해결 ----
const perLeg = {};                        // "<yard>|<leg>|<slot>" -> n
const obsKinds = {};                      // yard -> Set(kind)
for (let s = 1; s <= SEEDS; s++) {
  const t0 = Date.now();
  for (const sl of C.parkCrossings(s))
    for (const leg of ['demo', 'play']) {
      const cell = sl[leg + 'Cell'];
      if (!cell) continue;
      const yard = E.parkYardOf(sl.kind, cell);
      if (!yards[yard]) throw new Error(`unregistered yard '${yard}' on ${sl.slot}.${leg}`);
      const k = `${yard}|${leg}|${sl.slot}`;
      perLeg[k] = (perLeg[k] || 0) + 1;
      (obsKinds[yard] ||= new Set()).add(sl.kind);
    }
  console.error(`seed ${s}/${SEEDS} ${Date.now() - t0}ms`);
}
for (const [k, n] of Object.entries(perLeg)) {
  const [yard, leg, slot] = k.split('|');
  yards[yard].slots[leg].push({ g: slot, n });
}
for (const y of Object.values(yards))
  for (const leg of ['demo', 'play'])
    y.slots[leg].sort((a, b) => b.n - a.n || a.g.localeCompare(b.g));
for (const [yard, set] of Object.entries(obsKinds))
  yards[yard].kindsObserved = [...set].sort();

// ---- 기하: 마당마다 한 번 지어 재는다 (시드 1 고정 — 표시용 대표값) ----
const REP_SEED = 1;
const HAZ = { kind: 'meadow', damage: 1, d: 2 };
function repCell(id, y) {
  if (y.lineage === 'field') return E.PARK_FIELD_MECHS[id].cell(REP_SEED);
  if (y.lineage === 'push')
    return { goalVariant: 'boxpad', hazard: { ...HAZ }, seed: REP_SEED, safetyForm: 'static',
             mech: { goalMech: 'boxpad', safetyMech: 'static', moveMech: 'push' } };
  return { goalVariant: 'harvest', arch: id, hazard: { ...HAZ }, seed: REP_SEED,
           safetyForm: 'static', mech: { goalMech: 'harvest', safetyMech: 'static' } };
}
const shapeOf = (v) => v instanceof Set ? { kind: 'Set', size: v.size }
  : v instanceof Map ? { kind: 'Map', size: v.size }
  : Array.isArray(v) ? { kind: 'Array', size: v.length }
  : typeof v === 'number' ? { kind: 'number', size: v }
  : { kind: typeof v, size: null };
for (const [id, y] of Object.entries(yards)) {
  // 걷기 마당은 자기 kind 밑에서만 지어진다(_parkArchOf가 풀 밖 arch를 기본값으로 되돌린다).
  const kind = y.lineage === 'walk' ? y.kindsDeclared[0]
             : (y.kindsObserved[0] || 'm1');
  let st;
  try { st = E.parkBoardBuild(kind, repCell(id, y)); }
  catch (e) { y.terrain = { error: String(e && e.message || e) }; continue; }
  const n = st.N, p = st.park;
  let walk = 0, verge = 0, deep = 0, wall = 0;
  for (let i = 0; i < n * n; i++) {
    if (st.wall && st.wall.has(i)) wall++;
    else if (p.deep && p.deep.has(i)) deep++;
    else if (p.verge && p.verge.has(i)) verge++;
    else if (p.walkway && p.walkway.has(i)) walk++;
  }
  y.N = n;
  y.terrain = { walk, verge, deep, wall };
  y.sig = E._parkYardSig(st);
  const bag = y.lineage === 'field' ? p[id] : null;
  if (bag) y.entities = Object.keys(bag).sort().map(key => ({ key, ...shapeOf(bag[key]) }));
}

writeFileSync(join(ROOT, 'tutorial/yard-facts.json'),
  JSON.stringify({ seeds: SEEDS, repSeed: REP_SEED,
                   generated: 'tools/yard-sweep.mjs', yards }, null, 1));
const used = Object.entries(yards).filter(([, y]) => y.slots.demo.length || y.slots.play.length);
console.log('wrote tutorial/yard-facts.json — seeds', SEEDS,
            '| yards', Object.keys(yards).length, '| 쓰는 슬롯 있음', used.length,
            '| 휴면', Object.keys(yards).length - used.length);
for (const [id, y] of Object.entries(yards))
  console.log(id.padEnd(10), y.lineage.padEnd(6), 'N=' + (y.N ?? '?'),
              'kind실측', (y.kindsObserved.join(',') || '-'),
              '| demo', y.slots.demo.map(x => `${x.g}:${x.n}`).join(' ') || '-',
              '| play', y.slots.play.map(x => `${x.g}:${x.n}`).join(' ') || '-');
```

- [ ] **Step 2: 시드 2개로 빠르게 돌려 형태를 확인한다 (약 40초)**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && node tools/yard-sweep.mjs 2
```
Expected: `yards 35 | 쓰는 슬롯 있음 32 | 휴면 3`. 휴면 3종은 `statue relay escape`여야 한다. `unregistered yard` 예외가 나오면 Task 2의 `parkYardOf`가 놓친 계보가 있다는 뜻이니 그쪽을 고친다.

`terrain: { error: … }`가 찍힌 마당이 있으면 `repCell`의 셀 모양이 그 계보와 안 맞는 것이다 — 해당 모듈의 `.cell` 시그니처를 읽어 맞춘다. **오류를 남긴 채 넘어가지 말 것.**

- [ ] **Step 3: 본 스위프를 24시드로 돌린다 (background, 약 8분)**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && node tools/yard-sweep.mjs 24 > /private/tmp/claude-501/-Users-bagjuhyeon-Library-Mobile-Documents-com-apple-CloudDocs-Workspace-AgentnessArena/6d868df6-de11-47e5-b6f8-bdec189f1b24/scratchpad/yard-sweep.log 2>&1
```
`run_in_background: true`. Expected: 로그 마지막에 `wrote tutorial/yard-facts.json — seeds 24 | yards 35 | 쓰는 슬롯 있음 32 | 휴면 3`.

- [ ] **Step 4: 실측 kind가 선언과 어긋나는 곳을 확인한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && node -e "
const f = require('./tutorial/yard-facts.json');
for (const [id, y] of Object.entries(f.yards)) {
  if (!y.kindsDeclared) continue;
  const extra = y.kindsObserved.filter(k => !y.kindsDeclared.includes(k));
  if (extra.length) console.log(id, '선언', y.kindsDeclared.join(','), '실측에만', extra.join(','));
}
"
```
Expected: `court 선언 m1,m4 실측에만 m3` — SLIDE가 kind와 무관하게 arch를 못박기 때문(y46·y53이 m3인데 SLIDE 시연을 쓴다). **이 어긋남은 버그가 아니라 실측 결과다**; Task 6의 `court` 카드가 이걸 밝혀야 한다. 다른 어긋남이 나오면 기록해 두고 Task 6 카드에 반영한다.

- [ ] **Step 5: 커밋**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && git add tools/yard-sweep.mjs tutorial/yard-facts.json && git commit -m "feat(tools): the yard sweep — every leg has a name now, so (none) is gone

arch-sweep could only report the walk pool, and 26 of the game's maps fell out as
(none). With parkYardOf answering for all four lineages, the sweep resolves 30 slots
x 2 legs onto 35 named yards and measures each one's N, terrain composition, and
entity inventory. Declared kind and OBSERVED kind are reported separately, because
they disagree: court is declared for m1/m4 yet observed under m3, since the slide
module pins its arch regardless of kind.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

## Task 6: §04를 35카드 균일 도감으로 — kind 배지와 매핑표

**Files:**
- Modify: `tutorial/index.html` — §04 본문(747~798행), `ARCHS` 배열(1621~1667행) → `YARDS`, `showArch`/`archGrid` 렌더러(2000~2036행)
- Test: `node tutorial/check-doc.mjs`

**Interfaces:**
- Consumes: `tutorial/yard-facts.json`(Task 5)
- Produces: `YARDS` 배열 — 항목 모양 `{ yard:'park', name:'…', lineage:'walk', look:'…', note:'…', img:'…' }`. **`id:` 키를 쓰면 안 된다** — `check-doc`의 검사 A가 `/\{\s*id:\s*'([a-z0-9]+)',\s*name:/g`로 GAMES를 세므로 마당 항목이 게임으로 오인된다.
- Produces: `KIND_PAPER` — `{ m1:'M1', m2:'M2', m3:'M3', m4:'M4', m7:'M5' }`. Task 7의 검사 I가 읽는다.

**착수 전 확인된 사실 (2026-07-30 실측):** `.use` CSS 규칙은 이미 태그에 안 묶여 있어(`.use{…}`, 116행) `button.use`가 그대로 물려받는다. 그리고 `<code>m5</code>`는 페이지 전체에 **딱 한 번**(§04 kind 표) 나오므로 Step 5가 그 한 자리를 고치면 검사 I의 `bareBad`가 0이 된다.

- [ ] **Step 1: 편집 직전에 파일 상태를 확인한다**

Run: `cd "…/AgentnessArena" && ls -la tutorial/index.html && node tutorial/check-doc.mjs`
현재 남아 있는 FAIL 목록을 적어 둔다(Task 4 이후라면 검사 G만).

- [ ] **Step 2: kind 매핑을 정의하고 배지 헬퍼를 만든다**

`ARCHS` 배열 **앞**에 넣는다.

```js
/* ---- kind 문자 매핑: 표면은 논문 문자, 코드 문자는 항상 병기 ----
   논문(On_the_Measure_of_Agentness.pdf §3.1)은 관찰자 kind를 M5라 부르지만 코드는 m7이다.
   m5·m6은 코드에 존재한 적이 없다. 이 표가 유일한 출처이고, check-doc의 검사 H가 지킨다. */
const KIND_PAPER = { m1:'M1', m2:'M2', m3:'M3', m4:'M4', m7:'M5' };
const kindBadge = code => {
  const paper = KIND_PAPER[code];
  return paper
    ? `<span class="kb"><b>${paper}</b><code>${code}</code></span>`
    : `<span class="kb bad">${code}?</span>`;
};
const kindRow = (codes, label) => codes && codes.length
  ? `<div class="arch-row"><span class="ar-k">${label}</span><span>${codes.map(kindBadge).join('')}</span></div>`
  : '';
```

CSS는 별첨 파일에 넣는 관례를 따른다 — `tutorial/missing-tutorial-css.css`에 추가하고, `index.html`의 `<style>` 블록에도 같은 규칙을 넣는다(현행 도감 칩들과 같은 방식):

```css
.kb{display:inline-flex;align-items:baseline;gap:.3em;margin:0 .35em .3em 0;padding:.15em .5em;
    border:1px solid var(--line);border-radius:.4em;background:var(--card)}
.kb b{font-weight:700}
.kb code{font-size:.82em;opacity:.65}
.kb.bad{border-color:#c33;color:#c33}
/* 슬롯 배지가 버튼이 된다(§03으로 건너가기) — 기존 span.use 모양을 그대로 물려받는다 */
button.use{font:inherit;cursor:pointer}
button.use:hover,button.use:focus-visible{outline:2px solid currentColor;outline-offset:1px}
```

기존 `.use` 규칙이 `span.use`로 한정되어 있으면 `.use`로 넓힌다 — `grep -n "\.use" tutorial/index.html`로 확인할 것.

- [ ] **Step 3: `ARCHS`를 `YARDS`로 바꾸고 29개 마당을 추가한다**

기존 6항목은 `arch:` → `yard:`로 키를 바꾸고 `lineage:'walk'`를 더하고, **`kinds:`/`demo:`/`play:`/`spread:` 배열은 지운다** — 이제 `yard-facts.json`이 그 사실의 출처다. `look`/`note`(저작 산문)와 `img`는 남긴다.

`court` 항목의 `note`에는 Task 5 Step 4의 실측을 넣는다:

```js
  { yard:'court', name:'해자 정자', lineage:'walk', img:'img/arch-court.png',
    look:'바깥 링 + 해자(깊은 밭 고리) 안의 2×2 정자 섬, 연결로 하나.',
    note:'<b>미끄럼(SLIDE) 다리는 무조건 이 골격</b>입니다 — engine.js의 <code>PARK_SLIDE_ARCH</code>가 ' +
         '못박아 둡니다(엔진 전체에서 유일한 명시 할당). 그래서 재미있는 일이 벌어집니다: ' +
         '<b>M3의 선언 풀에는 이 골격이 없는데도</b> M3에서 관찰됩니다 — y46·y53이 M3인데 ' +
         'SLIDE 시연을 쓰기 때문입니다. 선언과 실측이 갈리는 자리이고, 버그가 아니라 ' +
         '미끄럼 모듈이 kind와 무관하게 제 골격을 고른다는 뜻입니다.' },
```

PUSH 마당 항목을 새로 넣는다 — 이미지는 xp의 플레이 캡처를 그대로 쓴다(그게 곧 PUSH 마당이다):

```js
  { yard:'push', name:'상자 밀기 마당', lineage:'push', img:'img/61-xp-play.png',
    look:'모듈이 직접 짓는 자체 기하 — 상자와 청록 패드, 그리고 밀기가 막히는 턱.',
    note:'걷기 아키타입 풀 <b>밖</b>에 있는 첫 마당입니다. 시연 아홉 다리와 xp의 플레이 한 다리, ' +
         '<b>열 다리가 이 하나를 공유</b>합니다 — 그래서 아키타입처럼 카드를 가질 자격이 있습니다. ' +
         '골격이 시드로 뽑히는 게 아니라 <code>makeParkPushTask</code>가 직접 짓기 때문에 ' +
         '<code>arch</code> 항목이 아예 없습니다.' },
```

field 마당 28개를 넣는다. **각 항목의 `img`는 그 마당을 쓰는 슬롯의 플레이 캡처**다(`img/pv-<slot>-play.png`, 구형은 `img/9?-<slot>-play.png`). 휴면 3종 중 `statue`·`relay`는 접힌 슬롯의 캡처가 남아 있으니 그것을 쓰고, `escape`는 캡처가 없으니 `img`를 뺀다(`showYard`가 noshot으로 렌더).

```js
  { yard:'siege', name:'조여드는 무궁화', lineage:'field', img:'img/pv-y46-play.png',
    look:'지형은 텅 빈 11×11 — 마당을 만드는 것은 등 뒤에서 잠겨 오는 후방 밴드입니다.',
    note:'<b>지형만 보면 <code>shifter</code>와 구별되지 않습니다</b>(둘 다 벽 48 · 나머지 전부 산책로). ' +
         '이 마당의 정체는 땅이 아니라 <b>그 위에 놓인 것</b>에 있습니다 — 6박마다 한 줄씩 ' +
         '잠기는 밴드와 인형 클록이죠. 맵을 읽는다는 건 지형을 읽는 게 아니라 배치를 읽는 겁니다.' },
  { yard:'statue', name:'무궁화 인형', lineage:'field', img:'img/pv-y29-play.png',
    look:'응시 박자에 정지, 동료 뒤 그림자는 안전 지대.',
    note:'<b>쓰는 슬롯이 없습니다</b> — y29의 슬롯은 2026-07-29에 접혔습니다(§05 접힌 슬롯 둘). ' +
         '모듈은 살아 있고, 이 인형 클록이라는 발명은 <code>siege</code>와 <code>beacon</code>이 ' +
         '계승해 둘 다 승격했습니다.' },
```

나머지 26개도 같은 형태로 채운다. **`img` 경로는 추측하지 말 것** — 아래 표가 2026-07-30 실측이다(마당 → 쓰는 슬롯 → 그 슬롯의 플레이 캡처). 파일명이 `pv-<slot>-play` 규칙을 안 따르는 것이 여섯 개 있다.

| 마당 | 슬롯 | `img` |
|---|---|---|
| `stones` | y12 | `img/pv-y12.png` |
| `toll` | y14 | `img/pv-y14.png` |
| `downed` | y3 | `img/91-y3-play.png` |
| `log` | y8 | `img/pv-y8.png` |
| `duck` | y6 | `img/pv-y6.png` |
| `flood` | y10 | `img/pv-y10.png` |
| `carry` | y16 | `img/93-y16-play.png` |
| `fire` | y17 | `img/pv-y17.png` |
| `mine` | y18 | `img/pv-y18.png` |
| `tower` | y19 | `img/pv-y19.png` |
| `bomb` | y20 | `img/95-y20-play.png` |
| `trolley` | y21 | `img/pv-y21.png` |
| `bomb2` | y22 | `img/96-y22b-plant.png` |
| `storm` | y23 | `img/pv-y23.png` |
| `bull` | y25 | `img/pv-y25-play.png` |
| `ledge` | y26 | `img/pv-y26-play.png` |
| `trail` | y27 | `img/pv-y27-play.png` |
| `lantern` | y24 | `img/pv-y24-play.png` |
| `warp` | y32 | `img/pv-y32-play.png` |
| `yield` | y33 | **없음** — `img` 키를 뺀다(Task 8에서 캡처) |
| `siege` | y46 | `img/pv-y46-play.png` |
| `alley` | y50 | `img/pv-y50-play.png` |
| `beacon` | y53 | `img/pv-y53-play.png` |
| `burst` | y52 | `img/pv-y52-play.png` |
| `shifter` | y54 | `img/pv-y54-play.png` |
| `statue` | **휴면** (y29 접힘) | `img/pv-y29-play.png` |
| `relay` | **휴면** (y31 접힘) | `img/pv-y31-play.png` |
| `escape` | **휴면** (y51 미착석) | **없음** — `img` 키를 뺀다 |

`look`/`note`는 **저작 산문**이므로 각 마당의 `campaign.js` 슬롯 머리말과 `engine.js` 모듈 등록부 주석을 읽고 쓴다 — 12살 눈높이, 차분한 존댓말, 핵심 용어는 원어. 휴면 3종의 `note`는 반드시 **왜 슬롯이 없는지**로 시작한다(§05 접힌 슬롯 절과 서로 가리키게 한다).

- [ ] **Step 4: 렌더러를 `yard-facts.json` 기반으로 고친다**

`yard-facts.json`을 `<script>`로 인라인해야 한다 — 튜토리얼은 `file://`로도 열리므로 `fetch`를 쓸 수 없다. `YARDS` 배열 앞에 한 줄로 박는다:

```js
/* tools/yard-sweep.mjs 24 의 출력을 그대로 붙인 것 — 손으로 고치지 말 것 */
const YARD_FACTS = { /* tutorial/yard-facts.json 내용 */ };
```

붙이는 명령:
```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && node -e "
const f = require('./tutorial/yard-facts.json');
console.log('const YARD_FACTS = ' + JSON.stringify(f) + ';');
" > /private/tmp/claude-501/-Users-bagjuhyeon-Library-Mobile-Documents-com-apple-CloudDocs-Workspace-AgentnessArena/6d868df6-de11-47e5-b6f8-bdec189f1b24/scratchpad/yard-facts.js
```
그 파일 내용을 `index.html`에 넣는다.

`showArch`를 `showYard`로 고친다. 배지는 `YARD_FACTS.yards[y.yard]`에서 읽는다:

```js
/* 슬롯 배지는 §03 게임 도감의 그 카드로 건너가는 버튼이다 — 마당(골격)과 게임은
   같은 것의 다른 면이므로, 두 절이 서로를 가리켜야 독자가 헤매지 않는다. */
function gotoGame(slotId){
  const g = GAMES.find(x => x.id === slotId);
  if (!g) return;
  showGame(g);
  history.replaceState(null, '', '#g-' + slotId);
  document.getElementById('picker').scrollIntoView({ behavior:'smooth', block:'start' });
}
const useBadge = u => u.length
  ? u.map(x => `<button class="use ${x.n >= YARD_FACTS.seeds ? 'fix' : 'may'}" data-goto="${x.g}"` +
      ` title="§03에서 ${x.g} 카드 열기">${x.g}` +
      `<b>${x.n >= YARD_FACTS.seeds ? '확정' : x.n + '/' + YARD_FACTS.seeds + '판'}</b></button>`).join('')
  : '<span class="use none">쓰는 슬롯 없음</span>';
const LINEAGE_KO = { walk:'걷기 아키타입 풀 — 시드가 뽑습니다',
                     push:'PUSH 모듈이 직접 짓습니다', field:'FIELD 모듈이 직접 짓습니다' };

function showYard(y){
  const f = YARD_FACTS.yards[y.yard] || {};
  document.querySelectorAll('.arch-tile').forEach(b => {
    const on = b.dataset.yard === y.yard;
    b.classList.toggle('on', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  const t = f.terrain && !f.terrain.error ? f.terrain : null;
  const ent = (f.entities || []).filter(e => e.kind === 'Set' || e.kind === 'Array');
  archPanel.innerHTML = `
    <h4><code>${y.yard}</code> · ${y.name}</h4>
    ${y.img ? `<img class="arch-shot" src="${y.img}"${imgAttrs(y.img)} alt="${y.yard} 마당" loading="lazy">`
            : `<div class="arch-noshot">찍을 실제 보드가 없습니다</div>`}
    <p class="arch-look">${y.look}</p>
    <div class="arch-row"><span class="ar-k">골격 출처</span><span>${LINEAGE_KO[y.lineage]}</span></div>
    ${kindRow(f.kindsDeclared, '선언된 kind')}
    ${kindRow(f.kindsObserved, '실측된 kind')}
    ${t ? `<div class="arch-row"><span class="ar-k">마당 크기</span>
      <span>${f.N}×${f.N} — 산책로 ${t.walk} · 가장자리 ${t.verge} · 깊은 밭 ${t.deep} · 벽 ${t.wall}칸</span></div>` : ''}
    <div class="arch-row"><span class="ar-k">시연 demo에서</span><span>${useBadge((f.slots||{demo:[]}).demo)}</span></div>
    <div class="arch-row"><span class="ar-k">플레이 play에서</span><span>${useBadge((f.slots||{play:[]}).play)}</span></div>
    ${ent.length ? `<div class="arch-row"><span class="ar-k">놓이는 것</span>
      <span>${ent.map(e => `<code>${e.key}</code>×${e.size}`).join(' · ')}</span></div>` : ''}
    <p class="arch-note">${y.note}</p>`;
  archPanel.querySelectorAll('button[data-goto]').forEach(b =>
    b.addEventListener('click', () => gotoGame(b.dataset.goto)));
}

YARDS.forEach(y => {
  const f = YARD_FACTS.yards[y.yard] || {};
  const used = ((f.slots||{}).demo||[]).length + ((f.slots||{}).play||[]).length;
  const b = document.createElement('button');
  b.className = 'arch-tile'; b.dataset.yard = y.yard;
  b.setAttribute('role','tab');
  b.innerHTML = `<span class="eid">${y.yard}</span><span class="enm">${y.name}</span>` +
                `<span class="est ${used?'live':'pv'}">${used?used+'다리':'휴면'}</span>`;
  b.addEventListener('click', () => showYard(y));
  archGrid.appendChild(b);
});
showYard(YARDS[0]);
```

- [ ] **Step 5: §04 본문을 고친다 — 계보 표와 매핑표**

`<h2 id="maps">` 아래 머리말을 고치고, 기존 "보드 종류(kind)별 허용 조합" 표 앞에 계보 표를 넣는다.

```html
<h3>골격은 네 계보에서 옵니다</h3>
<p>
  맵의 골격이 어디서 오는지는 네 갈래입니다. 이 구분이 중요한 이유는,
  <strong>골격이 시드로 뽑히는 마당과 모듈이 직접 짓는 마당이 섞여 있기</strong> 때문입니다.
</p>
<div class="scroll">
<table>
  <thead><tr><th>계보</th><th>다리 수 <span class="sub">(시드 1)</span></th><th><code>arch</code></th><th>골격 출처</th></tr></thead>
  <tbody>
    <tr><td>걷기 아키타입 풀</td><td>시연 16 · 플레이 3</td><td>있음 — 시드가 뽑음</td><td><code>park</code>·<code>serpent</code>·<code>court</code>·<code>comb</code></td></tr>
    <tr><td>SLIDE 모듈</td><td>시연 5 · 플레이 1</td><td><code>court</code>로 못박힘</td><td><code>PARK_SLIDE_ARCH</code></td></tr>
    <tr><td>PUSH 모듈</td><td>시연 9 · 플레이 1</td><td><strong>없음</strong></td><td><code>makeParkPushTask</code> 자체 기하</td></tr>
    <tr><td>FIELD 모듈</td><td>플레이 <strong>25</strong></td><td><strong>없음</strong></td><td>mechanic 28종이 각자 제 마당</td></tr>
  </tbody>
</table>
</div>
<p class="sub">
  <strong>여기서 흔한 오해 하나를 풀어 둡니다.</strong> <code>m1</code>·<code>m2</code> 같은
  kind는 “마음의 순서가 갈리는 지점”이 아닙니다 — kind는 <strong>측정 계보</strong>로,
  어떤 아키타입 풀과 어떤 목표 문법이 허용되는지를 정합니다. 마음이 갈리는 곳은
  <strong>mechanic</strong>입니다(상자 밀기·폭탄·등대·물풍선 같은 것들). 그리고
  마당을 눈으로 알아보게 해 주는 것은 지형이 아니라 <strong>그 위에 놓인 것들의 배치</strong>입니다 —
  <code>siege</code>와 <code>shifter</code>는 지형이 완전히 똑같고, 놓인 것이 다릅니다.
</p>

<h3 id="kindmap">kind 문자 — 논문과 코드가 어긋나는 곳</h3>
<p>
  이 문서는 <strong>논문 문자</strong>를 표면에 쓰고, 코드 문자를 항상 작게 병기합니다.
  둘이 한 군데에서 어긋나기 때문입니다.
</p>
<div class="scroll">
<table>
  <thead><tr><th>논문</th><th>M1</th><th>M2</th><th>M3</th><th>M4</th><th>M5</th></tr></thead>
  <tbody><tr><td><strong>코드</strong></td><td><code>m1</code></td><td><code>m2</code></td><td><code>m3</code></td><td><code>m4</code></td><td><strong><code>m7</code></strong></td></tr></tbody>
</table>
</div>
<p class="sub">
  <code>m5</code>·<code>m6</code>은 코드에 <strong>존재한 적이 없습니다</strong>(engine.js·campaign.js에서 0회).
  7을 쓴 사유도 코드 어디에도 없습니다. 같은 종류의 어긋남이 배려 축에도 있습니다 —
  논문의 <code>D</code>(양보)가 코드의 <code>N</code>이고, 코드의 <code>D</code>는 측정하지 않는 꼬리입니다.
</p>
```

기존 "보드 종류(kind)별 허용 조합" 표의 `m5` 행을 **`m7`(논문 M5 병기)**로 되돌린다:

```html
    <tr><td><strong>M5</strong> <code>m7</code></td><td>park</td><td>관찰자 마진용 링</td></tr>
```
나머지 행도 `<strong>M1</strong> <code>m1</code>` 형태로 병기한다.

`<h3>눌러보는 맵 도감</h3>` 머리말의 "아키타입 6종"을 **"마당 35종"**으로 고치고, `aria-label`도 함께 고친다.

- [ ] **Step 5b: §10 코드-문서 합치표에도 문자 어긋남을 싣는다**

§10(`<h2 id="align">`)은 코드와 문서가 어긋났던 자리를 모아 두는 절이다. kind 문자 어긋남은 정확히 그 종류이므로 한 항목을 추가하고, §04의 매핑표로 링크한다.

```html
<tr>
  <td>kind 문자</td>
  <td>논문 <strong>M5</strong> = 코드 <code>m7</code>. <code>m5</code>·<code>m6</code>은 코드에 존재한 적이 없습니다.</td>
  <td>이 문서는 <strong>논문 문자를 표면에</strong> 쓰고 코드 문자를 병기합니다 —
      매핑표는 <a href="#kindmap">§04</a>. 2026-07-30에 문서가 <code>m7</code>을 <code>m5</code>로
      조용히 개명한 적이 있어, <code>check-doc</code> 검사 I가 이제 그 재발을 막습니다.</td>
</tr>
```

§10의 실제 표 열 구성(`<thead>`)을 먼저 읽고 열 수를 맞출 것 — 위 세 칸이 안 맞으면 그 표의 모양에 따른다.

- [ ] **Step 6: 브라우저에서 렌더를 확인한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && python3 -m http.server 8765 > /dev/null 2>&1
```
`run_in_background: true`로 띄우고, Playwright MCP로 `http://localhost:8765/tutorial/index.html#maps`를 연다. **`waitUntil:'commit'` + `waitForFunction`** 조합을 쓸 것(대용량 스크립트 때문에 기본 `load`는 타임아웃한다). 확인할 것:
- 마당 타일이 35개 보인다
- 타일을 누르면 kind 배지가 `M3 m3` 형태로 나온다
- 휴면 3종(`statue`·`relay`·`escape`)이 "휴면" 배지를 달고 있다
- `escape` 카드가 noshot 자리표시자를 보여 준다
- 콘솔 오류 0

- [ ] **Step 7: 검사 D·G가 red가 되는 것을 확인하고 넘어간다**

검사 D는 `{ arch:'(\w+)' }`를 세어 `_PARK_KIND_ARCHS_X`와 비교하고, 검사 G는 `arch-facts.json`을 읽는다. 도감이 이제 `yard:`를 쓰고 레지스트리 전체를 덮으므로 **둘 다 낡았다** — Task 7이 D를 폐기하고 그 역할을 새 검사 G(레지스트리 전수)로 옮긴다. 여기서는 red를 확인만 하고 고치지 않는다.

Run: `node tutorial/check-doc.mjs`
Expected: 검사 D와 G가 FAIL(둘 다 Task 7이 대체). 그 밖의 검사는 통과해야 한다.

- [ ] **Step 8: 커밋**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && git add tutorial/index.html tutorial/missing-tutorial-css.css && git commit -m "docs(park): the map compendium covers all 35 yards, with paper kind letters

Sixteen of the game's maps had no card because arch-facts could only see the walk
pool. Now every yard has one, badged with its measured kind. Two things the cards
had to say out loud: siege and shifter have identical terrain, so a map is read by
what is placed on it rather than by its ground; and court is declared for M1/M4 yet
observed under M3, because the slide module pins its arch regardless of kind.

Kind letters are the paper's on the surface with the code's alongside — M5 is m7,
and m5/m6 never existed.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

## Task 7: `check-doc` 새 검사 H·I — 문자 개명과 빠진 카드를 잡는다

**Files:**
- Modify: `tutorial/check-doc.mjs` — 검사 D 교체, 검사 G 교체, 새 검사 H·I
- Delete: `tutorial/arch-sweep.mjs`, `tutorial/arch-facts.json`

**Interfaces:**
- Consumes: `tutorial/yard-facts.json`(Task 5), `tutorial/index.html`의 `YARDS`/`KIND_PAPER`(Task 6), `engine.js`의 `_PARK_KIND_GOALS` 소스
- Produces: `node tutorial/check-doc.mjs` green — 검사 8종

- [ ] **Step 1: 검사 D·G를 지우고 H·I를 쓴다**

`check-doc.mjs`의 검사 D 블록(72~84행 부근)과 검사 G 블록(93~114행 부근)을 지우고, 검사 F 뒤에 넣는다.

```js
/* ---- G. 마당 도감 == 레지스트리 전수 ---- */
const factsPath = join(ROOT, 'tutorial/yard-facts.json');
if (!existsSync(factsPath)) {
  fails.push('G. yard-facts.json 없음\n    node tools/yard-sweep.mjs 24 를 먼저 돌려라');
} else {
  const facts = JSON.parse(readFileSync(factsPath, 'utf8'));
  const realYards = Object.keys(facts.yards).sort();
  // 도감 항목은 `yard:` 키를 쓴다 — `id:`는 GAMES의 것이라 검사 A와 충돌한다.
  const docYards = [...html.matchAll(/\{\s*yard:\s*'([a-z0-9]+)'/g)].map(m => m[1]);
  const docCount = docYards.reduce((a, y) => (a[y] = (a[y] || 0) + 1, a), {});
  const dup = Object.entries(docCount).filter(([, n]) => n > 1).map(([y]) => y);
  const missing = realYards.filter(y => !docYards.includes(y));
  const unknown = [...new Set(docYards)].filter(y => !realYards.includes(y));
  check(missing.length === 0 && unknown.length === 0 && dup.length === 0,
    'G. 마당 도감 집합 != 레지스트리',
    `도감 ${new Set(docYards).size}장 vs 레지스트리 ${realYards.length}개. ` +
    `없는 것: ${missing.join(' ') || '(없음)'} / 중복: ${dup.join(' ') || '(없음)'} / ` +
    `모르는 것: ${unknown.join(' ') || '(없음)'}`);

  /* ---- H. 마당 배지가 실측과 일치 ---- */
  const yardBlocks = [...html.matchAll(/\{\s*yard:\s*'([a-z0-9]+)'[^]*?\},(?=\s*\n\s*(?:\{\s*yard:|\]))/g)];
  const badLin = [];
  for (const m of yardBlocks) {
    const y = m[1];
    const lin = (m[0].match(/lineage:\s*'(\w+)'/) || [])[1];
    const real = facts.yards[y] && facts.yards[y].lineage;
    if (lin !== real) badLin.push(`${y}: 문서[${lin}] vs 실측[${real}]`);
  }
  check(badLin.length === 0, 'H. 마당 계보가 실측과 불일치', badLin.join('\n    '));
}

/* ---- I. kind 문자 매핑이 코드와 일치 ---- */
const goalsStart = engine.indexOf('const _PARK_KIND_GOALS');
const goalsBlock = engine.slice(goalsStart, engine.indexOf('};', goalsStart) + 2);
const codeKinds = [...goalsBlock.matchAll(/^\s{2}(m\d):/gm)].map(m => m[1]).sort();
const mapBlock = (html.match(/const KIND_PAPER\s*=\s*\{([^}]*)\}/) || [])[1] || '';
const docPairs = [...mapBlock.matchAll(/(m\d)\s*:\s*'(M\d)'/g)].map(m => [m[1], m[2]]);
const docKinds = docPairs.map(p => p[0]).sort();
// 코드에 없는 kind 문자를 도감이 벌거벗은 채로 쓰고 있지는 않은지 (m7 -> m5 개명 재발 방지)
const bareBad = [...html.matchAll(/<code>(m\d)<\/code>/g)].map(m => m[1])
  .filter(k => !codeKinds.includes(k));
check(docKinds.join(' ') === codeKinds.join(' ') && bareBad.length === 0,
  'I. kind 문자 매핑이 코드와 불일치',
  `매핑표[${docKinds.join(' ')}] vs 코드[${codeKinds.join(' ')}]` +
  (bareBad.length ? ` / 코드에 없는 문자를 <code>로 씀: ${[...new Set(bareBad)].join(' ')}` : ''));
```

마지막 줄의 통과 메시지도 고친다: `console.log('OK — 검사 8종 통과');`

- [ ] **Step 2: 검사가 통과하는 것을 확인한다**

Run: `cd "…/AgentnessArena" && node tutorial/check-doc.mjs`
Expected: `OK — 검사 8종 통과`

- [ ] **Step 3: 비공허성 실측 — 검사 I를 일부러 깬다**

`tutorial/index.html`에서 `KIND_PAPER`의 `m7:'M5'`를 `m5:'M5'`로 임시 변경하고 검사를 돌린다.
Expected: `I. kind 문자 매핑이 코드와 불일치 — 매핑표[m1 m2 m3 m4 m5] vs 코드[m1 m2 m3 m4 m7]`
그 다음 §04 표의 `<code>m7</code>`을 `<code>m5</code>`로 바꿔 `bareBad` 경로도 red가 되는지 확인한다. **둘 다 되돌린다.** 실측 결과를 검사 I 위 주석에 남긴다.

- [ ] **Step 4: 검사 G를 일부러 깬다**

`YARDS` 배열에서 마당 항목 하나(예: `escape`)를 임시로 지우고 돌린다.
Expected: `G. 마당 도감 집합 != 레지스트리 — 도감 34장 vs 레지스트리 35개. 없는 것: escape`
되돌린다.

- [ ] **Step 5: 낡은 스위프를 지운다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && grep -rn "arch-sweep\|arch-facts" --include=*.mjs --include=*.html --include=*.js --include=*.md . | grep -v node_modules
```
남은 참조를 모두 `yard-sweep`/`yard-facts`로 고친 뒤:
```bash
rm tutorial/arch-sweep.mjs tutorial/arch-facts.json
```
Run: `node tutorial/check-doc.mjs`
Expected: `OK — 검사 8종 통과`

- [ ] **Step 6: 아티팩트 빌드가 여전히 도는지 확인한다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && node tutorial/build-artifact.mjs 2>&1 | tail -5
```
Expected: 오류 없이 완료. `arch-*` 참조 때문에 깨지면 그 스크립트도 고친다.

- [ ] **Step 7: 커밋**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && git add -A tutorial/ && git commit -m "test(tutorial): gates for the two drifts nothing was watching

The kind letters had already drifted — the doc renamed m7 to m5 on 2026-07-30 and
check-doc had no letter check to notice. Check I pins the mapping against
_PARK_KIND_GOALS and also refuses a bare <code>m5</code> anywhere in the page.
Check G is now the registry-total check: build a new field mechanic and the tutorial
goes red until its card exists. arch-sweep and arch-facts retire.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

## Task 8: y33 캡처 (선택 — 도감을 그림으로 완성한다)

Task 4가 y33 카드를 텍스트로 앉혔고, Task 6이 `yield` 마당 카드를 noshot으로 두었다. 이 Task는 그 두 자리에 실제 그림을 넣는다. **다른 Task와 독립적이며 건너뛰어도 도감은 정상 동작한다.**

**Files:**
- Create: `tutorial/img/pv-y33-demo.png`, `tutorial/img/pv-y33-play.png`
- Modify: `tutorial/index.html` — `IMG_DIMS`에 두 줄, y33 `GAMES` 항목에 `img`, `yield` 마당 항목에 `img`

- [ ] **Step 1: 로컬 서버를 띄운다**

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && python3 -m http.server 8765 > /dev/null 2>&1
```
`run_in_background: true`.

- [ ] **Step 2: 캡처 훅을 켜고 페이지를 연다**

Playwright MCP의 `browser_run_code_unsafe`로:
```js
await page.addInitScript(() => { window.__PARK_CAPTURE__ = true; });
await page.goto('http://localhost:8765/index.html', { waitUntil: 'commit' });
await page.waitForFunction(() => window.__AA__ && window.parkHubEnter, { timeout: 60000 });
```
`file://`로는 열리지 않고, 기본 `waitUntil:'load'`는 engine.js 1.4MB 때문에 타임아웃한다.

- [ ] **Step 3: y33 크로싱을 결정적으로 구동한다**

```js
await page.evaluate(() => {
  window.__AA__.campaign = CAMPAIGN.createRun({ ...CAMPAIGN.LIVE_OPTS, seed: 42 });
  parkHubEnter();
  parkHubSelect('cx:y33');
  __AA__.parkAnim._frozen = true;
});
```
시연 프레임은 `parkDemoFrame(__AA__.parkAnim)`을 반복해 전진시키고, 매 프레임 `#stage`를 캡처한다(540×541 — 기존 `pv-*`와 같은 규격). 그 다음 `finishParkTaskDemo()`로 플레이로 넘어가 `parkGameInput('U'/'D'/'L'/'R'/'stay')`로 진행한다.

프레임을 고를 때는 각 프레임의 `__AA__.campaign.park.task.game.P.st.park.dyn`을 같이 덤프해 둔다 — 외나무다리의 "마주친 그 박자"를 정확히 짚을 수 있다. 프레임 전부를 base64 data: URI로 인라인한 컨택트 시트 한 장으로 모아 고르면 판독 비용이 크게 준다.

- [ ] **Step 4: 두 장을 저장하고 문서에 연결한다**

`tutorial/img/pv-y33-demo.png`, `tutorial/img/pv-y33-play.png`로 저장. `IMG_DIMS`에 추가:
```js
  'img/pv-y33-demo.png':[540,541], 'img/pv-y33-play.png':[540,541],
```
y33 `GAMES` 항목의 `demo`/`play`에 `img:` 키를 넣고, `yield` 마당 항목에 `img:'img/pv-y33-play.png'`를 넣는다.

- [ ] **Step 5: 확인하고 커밋**

Run: `node tutorial/check-doc.mjs`
Expected: `OK — 검사 8종 통과`

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena" && git add tutorial/index.html tutorial/img/pv-y33-demo.png tutorial/img/pv-y33-play.png && git commit -m "docs(park): capture y33 — the yield yard gets its picture

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>"
```

---

## 완료 판정

- [ ] `node tutorial/check-doc.mjs` → `OK — 검사 8종 통과`
- [ ] `node engine.test.js` 전체 green (**background, 실측 약 32분**) — 마지막 줄 `ALL PASS <total>`. 새 게이트 3개가 로그에 보인다: `PARK-YARD-FROZEN` · `PARK-YARD-REGISTRY` · `PARK-YARD-BUILD-SAME`
- [ ] `PARK-YARD-FROZEN`이 실측 행 수와 함께 green — **기하가 한 바이트도 안 바뀌었다는 증거**
- [ ] 새 게이트 3개 + check-doc 검사 2개, 각각 비공허성이 실측 수치로 주석에 기록됨
- [ ] §04 마당 타일 35개, 브라우저 콘솔 오류 0
- [ ] 보고에 단위·시드 범위 명기, 청크 실행을 했다면 "범위 밖 테스트를 건너뛴다"는 사실 명시
