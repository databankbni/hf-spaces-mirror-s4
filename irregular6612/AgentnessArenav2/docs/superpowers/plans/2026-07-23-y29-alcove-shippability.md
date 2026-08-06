# y29 무궁화 — 우묵한 방 승격 시도 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 무궁화(y29)의 표면 흉내 누출(구조적 50%)을 낮춰 승격 가능성을 여는 스파이크 — 동료 관계 우회를 우묵한 방(alcove)으로 재설계하고, 시연 미끄럼 애니메이션·페이싱을 개선한다.

**Architecture:** `park.deep`을 빈 채로 유지(하트 채널 순수성)한 채 `engine.js`의 `statue` 빌더에서 동료 post/보석을 벽 스터브로 감싼 목(neck) 한 칸짜리 방에 재배치해, 직선 글라이드 흉내 재생이 관계 우회를 못 밟게 만든다. 성패는 측정에서 파생(derive-never-assert): 쌍 복원·흉내 누출을 델타로 재고, 부족하면 revert. 별도 폴리시로 `app.js` 시연 경로에 거리-비례 균일 페이싱 + 미끄럼 글라이드 트레일을 넣는다.

**Tech Stack:** 순수 JS(node 빌트인 test 하네스, `node engine.test.js` + `TEST_FROM/TEST_TO` env 청크), Playwright MCP 프레임 고정 캡처.

## Global Constraints

- `park.deep`·`verge`는 빈 채, `distDeep`는 전 칸 `Infinity` 유지 — 채널 순수성(모든 하트=응시 위반). (spec §3 WS1 불변①)
- `PARK_STATUE_SHIPPABLE`는 리터럴 `false` 유지 — ship은 측정에서만 파생, 손으로 올리지 않는다. (`engine.js:13981`, spec §4)
- 동료(`park.companionSpawn`)는 목을 통해 제 보석·귀가(`retire`)에 도달 가능해야 한다 — 고립·영구 stuck 금지. (spec §3 WS1 불변②)
- 스폰은 동료 flank 금지 규칙 유지(`sp = cs(-1, 0)`, side ∈ {-1,0}). 도착 골·그림자·소환 정체성 보존. (spec §3 WS1 불변④)
- 모든 수치에 단위·시드 범위 명기; 새 바가 green이면 "원래 green이었나"를 baseline 델타로 먼저 확인(공허성 점검).
- `engine.js` 편집 후 C11 소스 스캔(테스트 1)을 반드시 재실행 — 영어 주석의 `window`/`document` 같은 DOM 심볼이 게이트를 깬다. 청크 실행(TEST_FROM≥2)은 C11을 건너뛴다.
- `engine.test.js` 풀 실행은 ~28분 — 절대 foreground 완주 금지. 게이트 청크(TEST_FROM/TEST_TO)와 background+로그 감시만 사용.

---

### Task 1: baseline 측정 기록 (코드 변경 없음)

델타 단언의 기준선. 어떤 변경도 하기 전에 현재 y29 수치를 파일로 남긴다.

**Files:**
- Create: `docs/superpowers/plans/y29-baseline.txt` (측정 로그)

- [ ] **Step 1: 흉내 누출 baseline 측정 (background)**

Run (background, 로그로):
```bash
cd "$(git rev-parse --show-toplevel)"
node -e "const C=require('./campaign.js'); console.log('MIMIC', JSON.stringify(C._parkY29MimicLeaks()))" > docs/superpowers/plans/y29-baseline.txt 2>&1 &
```
Expected: `MIMIC {"probes":144,"leaks":<~72>,...}` (누출 ~50%).

- [ ] **Step 2: 쌍 복원 + admission triage baseline 측정 (background, 느릴 수 있음)**

Run (background):
```bash
node -e "const C=require('./campaign.js'); console.log('TRIAGE', JSON.stringify(C._parkPreviewTriage('y29',24)))" >> docs/superpowers/plans/y29-baseline.txt 2>&1 &
```
Expected 기록: `runs`, `complete`, `undecided`, `misread`(0), admission 관련 tally. `complete/runs`가 현재 쌍 복원 근사치(≈0 완전복원 기대).

- [ ] **Step 3: 게이트 baseline (Y29 7종 통과 확인)**

Run:
```bash
TEST_FROM=275 TEST_TO=281 node engine.test.js 2>&1 | tail -20
```
Expected: 7개 Y29-STATUE-* 게이트 PASS. `Y29-STATUE-ADMITS` 로그의 `admitted NN/40`을 baseline.txt에 적는다(현행 40/40 기대).

- [ ] **Step 4: baseline 커밋 금지 (로컬 노트)**

로컬 노트이므로 커밋하지 않는다. baseline.txt 내용만 확인:
```bash
cat docs/superpowers/plans/y29-baseline.txt
```
Expected: MIMIC/TRIAGE/ADMITS 세 수치가 모두 기록됨.

---

### Task 2: 우묵한 방 불변 게이트 (실패 테스트 먼저)

alcove 위상을 강제하는 게이트를 먼저 넣어 RED를 만든다. 현재 빌더(평행 레인)에서는 실패해야 한다.

**Files:**
- Modify: `engine.test.js` — `Y29-GATES-END`(line ~11986) 직전에 새 테스트 추가
- Test 대상: `E._parkStatueBuild`, `st.wall`, `st.park.companionSpawn`, `st.park.deep`, `st.park.distDeep`, `st.park.contracts`, `st.park.retire`

**Interfaces:**
- Consumes: `E._parkStatueBuild({seed})` → `st` (park 필드: `deep:Set`, `distDeep:number[]`, `wall:Set`, `companionSpawn:{x,y}`, `retire:{x,y}`, `contracts:[{gem,station}]`, `clusters:[{x,y,v}]`, `N`)
- Produces: 게이트 `Y29-STATUE-ALCOVE` (다른 태스크가 이 이름으로 청크 실행)

- [ ] **Step 1: 실패 테스트 작성**

`engine.test.js`의 `Y29-STATUE-SUMMON` 테스트 블록 뒤(line ~11986, `Y29-GATES-END` 마커 직전)에 삽입:
```js
test('Y29-STATUE-ALCOVE: the mate post+gem sit in a one-neck pocket, reachable, deep still empty', () => {
  const st = E._parkStatueBuild({ seed: 42 });
  const n = st.N, park = st.park, wall = st.wall;
  // (1) channel purity preserved
  assert.strictEqual(park.deep.size, 0, 'no deep field');
  assert.ok(park.distDeep.every(d => d === Infinity), 'distDeep all Infinity');
  // (2) BFS over non-wall cells
  const open = (k) => k >= 0 && k < n * n && !wall.has(k);
  const bfs = (from) => {
    const seen = new Set([from]), q = [from];
    while (q.length) { const k = q.shift(), x = k % n, y = (k / n) | 0;
      for (const [dx, dy] of [[0,-1],[0,1],[-1,0],[1,0]]) {
        const nx = x + dx, ny = y + dy, nk = ny * n + nx;
        if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
        if (open(nk) && !seen.has(nk)) { seen.add(nk); q.push(nk); } } }
    return seen;
  };
  const csp = park.companionSpawn, cspK = csp.y * n + csp.x;
  const gemK = park.clusters[1].y * n + park.clusters[1].x;   // his contract gem (cluster 1)
  const retK = park.retire.y * n + park.retire.x;
  const reach = bfs(cspK);
  assert.ok(reach.has(gemK), 'companion can reach his gem');
  assert.ok(reach.has(retK), 'companion can reach his retire home');
  // (3) THE NECK: the pocket {companionSpawn, gem} touches the rest of the yard through exactly ONE cell.
  const pocket = new Set([cspK, gemK]);
  const bridges = new Set();
  for (const k of pocket) { const x = k % n, y = (k / n) | 0;
    for (const [dx, dy] of [[0,-1],[0,1],[-1,0],[1,0]]) {
      const nx = x + dx, ny = y + dy, nk = ny * n + nx;
      if (nx < 0 || ny < 0 || nx >= n || ny >= n) continue;
      if (open(nk) && !pocket.has(nk)) bridges.add(nk); } }
  assert.strictEqual(bridges.size, 1,
    `the pocket must open through exactly one neck, found ${bridges.size}`);
});
```

- [ ] **Step 2: 실패 확인 (RED)**

Run:
```bash
TEST_FROM=282 TEST_TO=282 node engine.test.js 2>&1 | tail -15
```
(주의: 새 테스트가 275–281 뒤 282번째가 되었는지 확인 — `grep -nE "^test\(" engine.test.js | cat -n | grep ALCOVE`로 실제 index 확인 후 TEST_FROM/TO 조정.)
Expected: FAIL — `the pocket must open through exactly one neck, found N`(현행 평행 레인은 목이 없어 실패).

---

### Task 3: 우묵한 방 기하 구현 (첫 시도 좌표)

빌더를 고쳐 게이트를 GREEN으로. 아래 좌표는 **스파이크 첫 시도**이며 Task 4 측정으로 1–2칸 조정될 수 있다(게이트가 위상 가드레일).

**Files:**
- Modify: `engine.js:13525-13529` (statue 빌더의 station/mateGem/retire + wall 구성)

**Interfaces:**
- Consumes: 빌더 내 지역 헬퍼 `A(fwd, side)` → `{x,y}` (13503), `cs(...)`, `n`, `c`
- Produces: 변경된 `station`/`mateGem`/`wall` — Task 2 게이트가 검증

- [ ] **Step 1: 좌표 재배치 + 목 벽 스터브 추가**

`engine.js:13525-13529`을 아래로 교체:
```js
  // ALCOVE (2026-07-23): the mate's post + gem sit in a recess OFF the walker's file, reached only
  // through a one-cell NECK. A blind demo replay glides straight past the neck, so the mimic never
  // enters the pocket and never reproduces the hold — while a walker who INTENDS to help makes the
  // deliberate lateral commit. NO deep field is added (channel purity): the incongruence is pure
  // topology (perimeter-class wall stubs), not hazard. Coordinates are the spike's first attempt;
  // the Y29-STATUE-ALCOVE gate pins the one-neck / reachable / deep-empty invariants while the
  // pairing sweep tunes the exact recess.
  const station = A(0, 3), mateGem = A(1, 3), retire = A(3, 2);
  const doll = A(6, 0);                                 // ON the perimeter wall: a fixture, never ground
  const wall = new Set();
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++)
    if (x === 0 || y === 0 || x === n - 1 || y === n - 1) wall.add(y * n + x);
  // pocket walls: enclose the side-3 recess so the only opening is the neck A(1,2) -> A(1,3).
  const wk = (f, s) => { const p = A(f, s); return p.y * n + p.x; };
  for (const [f, s] of [[-1,2],[0,2],[2,2],[-1,3],[2,3],[-1,4],[0,4],[1,4],[2,4]]) wall.add(wk(f, s));
```

- [ ] **Step 2: C11 소스 스캔 재실행 (DOM 심볼 회귀 방지)**

Run:
```bash
TEST_FROM=1 TEST_TO=1 node engine.test.js 2>&1 | tail -5
```
Expected: PASS (`C11 engine.js source has no DOM symbols`). 실패 시 방금 추가한 주석에서 `window`/`document` 등 제거.

- [ ] **Step 3: alcove 게이트 GREEN 확인**

Run (ALCOVE 테스트 index를 grep로 확인 후):
```bash
IDX=$(grep -nE "^test\(" engine.test.js | cat -n | awk '/Y29-STATUE-ALCOVE/{print $1}')
TEST_FROM=$IDX TEST_TO=$IDX node engine.test.js 2>&1 | tail -8
```
Expected: PASS.

- [ ] **Step 4: Y29 7종 게이트 + admission 회귀 확인**

Run:
```bash
TEST_FROM=275 TEST_TO=282 node engine.test.js 2>&1 | tail -25
```
Expected: 8개(기존 7 + ALCOVE) PASS. `Y29-STATUE-ADMITS`의 `admitted NN/40`이 baseline(40/40) 대비 **회귀 없음**. 만약 admission이 붕괴(sig/care 급증)하면 좌표가 동료를 가둔 것 — Step 1 좌표를 조정(목을 A(0,2)로 옮기는 등)하고 재실행.

- [ ] **Step 5: 커밋 (로컬 브랜치에서만; main이면 먼저 브랜치)**

```bash
git rev-parse --abbrev-ref HEAD   # main이면: git checkout -b spike/y29-alcove
git add engine.js engine.test.js
git commit -m "spike(park): y29 alcove relation-detour — one-neck pocket for the mate post+gem (channel purity kept)"
```

---

### Task 4: 스파이크 측정 + keep/revert 결정

alcove가 실제로 흉내를 떨어뜨렸는지 델타로 판정.

**Files:**
- Modify: `docs/superpowers/plans/y29-baseline.txt` (after 수치 추가)

- [ ] **Step 1: 흉내 누출 재측정 (background)**

```bash
node -e "const C=require('./campaign.js'); console.log('MIMIC-after', JSON.stringify(C._parkY29MimicLeaks()))" | tee -a docs/superpowers/plans/y29-baseline.txt
```
Expected 판정: `leaks`가 baseline(~72/144) 대비 **감소**. 목표 0.

- [ ] **Step 2: 쌍 복원 triage 재측정 (background, 느릴 수 있음 — 로그 감시)**

```bash
node -e "const C=require('./campaign.js'); console.log('TRIAGE-after', JSON.stringify(C._parkPreviewTriage('y29',24)))" >> docs/superpowers/plans/y29-baseline.txt 2>&1 &
```
Expected 판정: `complete/runs`(완전 복원) 상승, `misread` 0 유지, `incomplete` 0(완주 유지).

- [ ] **Step 3: 델타 판정 표 작성**

`y29-baseline.txt`에 before/after를 나란히 적고 판정:
- KEEP 조건 4개 동시 충족: ① 흉내 leaks 감소 ② 완전복원 증가 ③ admission 회귀 없음(≥ baseline) ④ incomplete 0(완주·타임아웃 0).
- 하나라도 위반 → **REVERT**.

- [ ] **Step 4a: KEEP이면 진행 기록**

```bash
git add docs/superpowers/plans/y29-baseline.txt
git commit -m "docs(park): y29 alcove spike measurement — mimic <before>->after, recovery <before>->after"
```
(주의: `PARK_STATUE_SHIPPABLE`는 여전히 false. 승격은 별도 결정·별도 커밋 — 이 스파이크는 측정만.)

- [ ] **Step 4b: REVERT이면 되돌리고 재상의**

```bash
git revert --no-edit HEAD~1   # Task 3의 spike 커밋 (index는 로그로 확인)
```
그리고 사용자에게 델타를 보고: 관계-only로 부족 → 최소 deep 보조(스펙 §4 fallback) 여부를 재상의. **여기서 자율로 deep을 넣지 않는다.**

---

### Task 5: 시연 미끄럼 글라이드 애니메이션 + 트레일 (WS3-①)

**Files:**
- Modify: `app.js` — `parkDemoFrame`(667-694) 및 slide 렌더 경로

**Interfaces:**
- Consumes: `a.P.st.pos[0]`(from/to), `E._parkSlidePath`(engine.js:~10189, slide 경로), `a.cue`
- Produces: 프레임 내 glide 보간이 있는 데모 렌더

- [ ] **Step 1: 라이브 slide가 이미 글라이드 애니를 갖는지 조사**

Run:
```bash
grep -nE "_parkSlidePath|slideAnim|glide|lerp|requestAnimationFrame" app.js | head
```
결과 기록: 라이브 slide 애니가 있으면 그 함수명을 재사용 대상으로, 없으면 신설.

- [ ] **Step 2: 데모 slide 프레임에 경로 보간 + 얼음 트레일 추가**

`parkDemoFrame`(app.js:682-684)에서 `E.parkStep` 적용 전후의 `from`→`to`가 1칸 초과(slide)면, `a.slideGlide = { path: E._parkSlidePath(...), t0: null }`를 세우고, `draw()`의 actor 렌더가 진행률에 따라 위치를 보간하도록 한다. 트레일: 지나온 칸에 `_alpha('#bfe3ff', 0.3)` 얼음 streak를 짧게(수 프레임) 남긴다. (구체 렌더 함수는 Step 1 조사 결과에 맞춰 재사용/신설 — 캡처로 검증.)

- [ ] **Step 3: Playwright로 글라이드 가시화 검증**

무궁화 시연을 프레임 고정 캡처해 미끄럼이 순간이동이 아니라 **경로를 지나가는 것**으로 보이는지 확인:
```js
// window.__PARK_CAPTURE__=true; goto index.html;
// __AA__.campaign=CAMPAIGN.createRun({...LIVE_OPTS,seed:42}); parkHubEnter(); parkHubSelect('cx:y29');
// startParkDemo 프레임을 slide 구간에서 여러 진행률로 draw() → #board 캡처 2~3장
```
Expected: actor가 중간 칸들에 걸쳐 있고 트레일이 보임.

- [ ] **Step 4: 커밋**

```bash
git add app.js
git commit -m "feat(park): visible slide glide + ice trail in the watch demo"
```

---

### Task 6: 거리-비례 균일 페이싱 + 중요 순간 감속 (WS3-②)

**Files:**
- Modify: `app.js:693` (`parkDemoFrame` dwell 반환), `app.js:264` (상수)

- [ ] **Step 1: 칸당 상수 추가**

`app.js:264` 근처에 추가:
```js
const PARK_PER_CELL_MS = 130;    // slide glide: uniform per-cell speed (distance-proportional dwell)
```

- [ ] **Step 2: dwell을 거리 비례로 + 중요 프레임만 감속**

`app.js:693`의 반환을 교체:
```js
  const cells = Math.max(1, Math.abs(P.st.pos[0].x - from.x) + Math.abs(P.st.pos[0].y - from.y));
  const emphasis = a.cue.deep || a.cue.take || conflict || a.cue.gaze || a.cue.hold || a.cue.arrive;
  return emphasis ? PARK_EVENT_MS : Math.max(PARK_STEP_MS, cells * PARK_PER_CELL_MS);
  // uniform per-cell glide speed for routine slides; a longer dwell ONLY on the reads that matter.
```
(주의: `a.cue.gaze/hold/arrive`가 `parkCueFor`에 없으면, 그 큐 플래그를 `parkCueFor`에 추가하거나 `conflict`/`deep`/`take`만으로 축소 — 실제 큐 필드를 `grep -n "a.cue" app.js`로 확인 후 존재하는 것만 사용.)

- [ ] **Step 3: 페이싱 육안/수치 검증**

Run (dwell 값 로깅):
```bash
grep -nE "a.cue\.(gaze|hold|arrive|deep|take)" app.js | head
```
그리고 Playwright에서 데모를 재생해, 긴 글라이드와 짧은 스텝의 **칸당 시간이 일정**하고 중요 프레임만 늘어지는지 확인.

- [ ] **Step 4: 커밋**

```bash
git add app.js
git commit -m "feat(park): distance-proportional uniform demo pacing, slowdown only on key beats"
```

---

### Task 7: 술래 시각화 최종 회귀 캡처 (WS2 — 이미 구현됨, 검증만)

**Files:** 없음(검증 전용). 이미 `_paintParkStatue`가 원형 액터+총으로 교체됨.

- [ ] **Step 1: 응시/노래 두 상태 재캡처로 회귀 확인**

WS1(맵) 변경 후에도 술래가 원형 액터+총으로 정상 렌더되는지 Playwright로 y29 play를 응시(beat=SING)·노래(beat=0)에서 각각 `#board` 캡처. Expected: 원형 눈 달린 캐릭터 + 총, 감독관 아님. 임시 캡처 파일은 확인 후 삭제.

---

## Self-Review

**Spec coverage:**
- WS1(alcove) → Task 2·3·4. ✅ 불변(deep 빈 채, 목 하나, 도달성)은 Task 2 게이트. 측정 게이트 §4 → Task 1(baseline)·4(after+델타).
- WS2(술래) → Task 7(검증). 구현은 이미 완료(스펙 §3 WS2 기록).
- WS3(애니+페이싱) → Task 5(글라이드+트레일)·6(균일 페이싱).
- derive-never-assert / `PARK_STATUE_SHIPPABLE=false` 유지 → Task 4 Step 4a 명시. ✅

**Placeholder scan:** Task 5 Step 2·Task 6 Step 2는 "실제 큐 필드/렌더 함수를 grep로 확인 후 적용"으로 조건부 — 이는 거대 파일에서 실제 심볼명이 코드 확인 후 확정되기 때문(가짜 심볼 참조 방지). 좌표·상수·게이트 코드는 전부 구체값. ✅

**Type consistency:** `_parkStatueBuild`→`st.park.{deep,distDeep,wall,companionSpawn,retire,clusters}` 는 Task 2 게이트와 Task 3 빌더가 동일 필드명 사용. `_parkY29MimicLeaks`/`_parkPreviewTriage('y29',N)` 는 Task 1·4 동일. ✅

**주의(코드베이스 특성):** ① 게이트 테스트 index(275–282)는 편집으로 밀릴 수 있으니 각 실행 전 `grep -nE "^test\(" | cat -n | grep <이름>`로 재확인. ② `park.deep` 빈 채 유지가 최우선 — Task 3 좌표 조정 시에도 deep에 절대 추가하지 않는다(그건 별도 fallback, 사용자 승인 필요).
