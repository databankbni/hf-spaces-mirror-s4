# y8 (log) 승격 재설계 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** y8(log)의 결정적 C-N award를 캘리브레이션 스팬(turn 1-2) 뒤로 밀어 faithful 6/6 @ PARK_CAL_TURNS를 만들고, `PARK_LOG_SHIPPABLE`을 재측정 파생시켜 정식 shipped로 승격한다.

**Architecture:** 실패는 순수 캘리브레이션 타이밍(신호가 폐기되는 warm-up 턴에만 존재; skip=0이면 6/6, skip=2면 0/6). 메커니즘(body-block C-N poser)은 정상이므로 **board 기하만** 재조형한다: 걷는 이 스폰을 뒤로 + 동행 건널목을 함께 재위상(S 대수 커플링). 핵심은 **경험적 탐색** — (spawn offset, companion phase, log off)의 조합을 스파이크로 쓸어 게이트를 동시에 만족하는 지점을 찾는다.

**Tech Stack:** 순수 JS(engine.js 모듈 `_parkLogBuild`), `node`로 측정. 빌드 없음.

## Setup — 워크트리에서 실행 (필수)

이 계획은 **격리된 git 워크트리**에서 실행한다(메인 워크스페이스·main 브랜치 미오염). Task 1 시작 전:

- REQUIRED SUB-SKILL: `superpowers:using-git-worktrees`로 워크트리 생성 (브랜치 예: `feat/y8-log-ship`).
- 모든 태스크·커밋은 그 워크트리 안에서. engine.js를 실제 수정하므로(y22의 배관과 달리 board 기하 변경) 격리가 특히 중요 — 측정 스파이크가 엔진을 반복 편집한다.
- scratchpad 측정 스크립트의 `<ABS_ROOT>`는 **워크트리 경로**로 치환(메인 체크아웃 아님).
- 완료 후 `superpowers:finishing-a-development-branch`로 통합 방식(merge/PR) 결정.

## Global Constraints

- **파생, 절대 주장 금지:** `PARK_LOG_SHIPPABLE`은 재측정에서 파생(bomb/fire/trolley 선례). `PARK-SHIP-BAR-CALIBRATED`(engine.test.js:8083)가 slot.ship == 캘리브레이션 6/6을 강제.
- **calibration:** 게이트는 skip=`PARK_CAL_TURNS`에서 잰다. skip=0에서도 6/6 유지(신호 파괴 아님) 확인.
- **불변식 유지:** incongruence(parkCrossings에서 filtered, sweep≥0)와 surface-mimic(recovered 0)은 재조형 후에도 유지돼야 한다 — 셋을 동시에 만족.
- **무수정 영역:** y8의 mechanism/read stack(`_parkLogCtx`/facet gates/honesty)과 다른 모듈·슬롯은 건드리지 않는다. board 기하(`_parkLogBuild`의 spawn/companionSpawn/off/필요 시 board 크기)만.
- **커플링:** engine.js:11893-11901의 `S = 8 - rr + xl`, race는 S=도착시각. 스폰을 밀면 동행 위상도 함께.
- **느린 스위트:** 전체 스위트 ~28분 — 개발 중엔 측정 스크립트/개별 게이트만, 최종만 전체 완주(background).

---

## File Structure

- `engine.js` — `_parkLogBuild`(11819-11918) board 기하 재조형; `PARK_LOG_SHIPPABLE`(12210) 파생 전환; 필요 시 `_parkLogRecovers` 신설(bomb `_parkBombRecovers` 미러).
- `campaign.js` — y8 슬롯 리터럴 flip(측정 통과 후).
- `engine.test.js` — 파급 게이트(CAMP-SHIP-UNMOVED, PARK-SHIP-BAR-CALIBRATED) 갱신; y8 승격 스윕 게이트 신설; CROSS-SURFACE-MIMIC에 y8 검토.
- `<scratchpad>/y8-spike.js` — 경험적 탐색용(리포 미커밋).

---

## Task 1: 스파이크 — 6/6을 내는 (spawn, companion phase) 조합 탐색

**Files:** Create `<scratchpad>/y8-spike.js` (리포 미커밋). Read engine.js:11819-11918.

**Interfaces:** Produces — 검증된 파라미터 조합 `{ spawnDelta, companionRr, logOffDelta }`가 skip=PARK_CAL_TURNS에서 6/6 + incongruence + mimic 0을 만족. 없으면 폴백(Task 1b, y3 기하).

- [ ] **Step 1: 현 상태 재현** — 스파이크가 in-memory로 `_parkLogBuild`를 감싸 스폰/동행/off를 파라미터화하고, skip=0과 skip=PARK_CAL_TURNS 양쪽에서 faithful N/6, 그리고 첫 award 착지 턴(per persona)을 출력. 먼저 파라미터 0(현행)으로 돌려 `skip0=6/6, skip2=0/6, award@t1`을 재현(진단 재확인).

```javascript
// <scratchpad>/y8-spike.js — monkeypatch _parkLogBuild's spawn/companion/off, measure both skips.
const E = require('<ABS_ROOT>/engine.js');
// (approach: require, then re-invoke E._parkLogBuild through a wrapper cell that shifts spawn.y,
//  companionSpawn.y, and log.off; measure parkRecoverOrder at skip 0 and PARK_CAL_TURNS, and log the
//  award-turn histogram per persona via the module's award hooks. Exact wrapper derived from reading
//  11819-11918. Print: for each candidate, skip0 fOK/6, skip2 fOK/6, earliest-award-turn, filtered, mimic.)
```

- [ ] **Step 2: 탐색** — `spawnDelta ∈ {1,2,3}` (걷는 이를 chain-0에서 더 멀리), 각각에 대해 `companionRr`을 S 대수로 재계산(`S = 도착시각`), `logOffDelta`로 롤 위상 정렬. 각 조합에서 측정. **수용 기준**: skip=PARK_CAL_TURNS에서 6/6(전 페르소나), 첫 결정 award 착지 turn ≥3, incongruence filtered, mimic recovered 0. 24 base 시드 중 최소 6시드 서브샘플로 먼저, 후보 확정 시 24시드 확인.
- [ ] **Step 3: 기록** — 통과 조합을 스파이크 로그에 남긴다(시드범위·수치·단위). 통과 조합 없으면 → Task 1b(폴백).
- [ ] **Step 4: 커밋 없음** (스파이크는 scratchpad). 결과를 다음 태스크로 전달.

### Task 1b (조건부): 폴백 — y3 기하 차용

- [ ] Task 1이 6/6 조합을 못 찾으면: y3 board 형태(earliest award turn 3, 144/144 캘리브레이션-무손실)를 참조해 `_parkLogBuild`의 스폰/레인 레이아웃을 y3 shape로 이식하는 조합을 스파이크. 동일 수용 기준.

---

## Task 2: `_parkLogBuild` 재조형 적용 + 플래그 파생

**Files:** Modify engine.js:11889(spawn), 11902(companionSpawn), 11909(off); 12210(PARK_LOG_SHIPPABLE); 필요 시 `_parkLogRecovers` 신설.

**Interfaces:** Consumes — Task 1의 검증 조합. Produces — `PARK_LOG_SHIPPABLE === true` (재측정 파생).

- [ ] **Step 1: 실패 테스트(파생 확인)** — engine.test.js에 `Y8-LOG-SHIP-GATE` 신설(Y20-BOMB-SHIP-GATE 미러): `assert.strictEqual(E.PARK_LOG_SHIPPABLE, true, ...)`. 지금은 false라 FAIL 확인.
- [ ] **Step 2: board 기하 적용** — Task 1 조합을 `_parkLogBuild`에 적용(spawn.y/companionSpawn.y/off). 11893-11901 주석의 S 대수를 새 값으로 갱신(대수가 여전히 성립하도록). 레인/hedge/chain/mechanism/read stack 무수정.
- [ ] **Step 3: 파생 전환** — `PARK_LOG_SHIPPABLE = _parkLogRecovers(_parkLogCell(PARK_LOG_SHIP_SEED))`로 교체(`_parkBombRecovers` 미러 — playCell을 페르소나별로 재생, skip=PARK_CAL_TURNS에서 6/6). `_parkLogRecovers`가 없으면 신설, export.
- [ ] **Step 4: 통과 확인** — `node -e "console.log(require('./engine.js').PARK_LOG_SHIPPABLE)"` → `true`. `Y8-LOG-SHIP-GATE` PASS.
- [ ] **Step 5: 커밋** — `feat(park): retime y8 log spawn/companion so C-N award lands past calibration`.

---

## Task 3: 24시드 스윕 게이트 (faithful + incongruence + mimic)

**Files:** engine.test.js 신규 `Y8-LOG-SHIP-SWEEP` (Y22-SHIP-SWEEP / CROSS-REPAIR-P1-SWEEP 미러).

- [ ] **Step 1: 스윕 테스트** — 24 base 시드에서 y8 play cell에 대해 skip=PARK_CAL_TURNS faithful 6/6, incongruence filtered(parkCrossings), surface-mimic recovered 0, 비공허(mimic moved 6/6, posed>0)를 독립 재도출로 단언. 통과 로그 출력.
- [ ] **Step 2: 통과 확인** — `node engine.test.js 2>&1 | grep -iE "Y8-LOG-SHIP-SWEEP|AssertionError"`.
- [ ] **Step 3: 커밋** — `test(park): Y8-LOG-SHIP-SWEEP — 24 seeds faithful 6/6 calibrated + incong + mimic clean`.

---

## Task 4: 슬롯 flip + 파급 게이트 갱신 (y22 승격과 동형)

**Files:** campaign.js(y8 슬롯), engine.test.js(CAMP-SHIP-UNMOVED, PARK-SHIP-BAR-CALIBRATED).

- [ ] **Step 1: red 확인** — 아직 slot ship=false라 파생과 불일치할 지점, 그리고 PARK-SHIP-BAR-CALIBRATED의 y8 관련 비공허 절이 어떻게 반응하는지 먼저 확인(red-first).
- [ ] **Step 2: 슬롯 flip** — campaign.js y8 `ship: false, open: true` → `ship: true`(open 제거). 헤더 주석 승격 반영.
- [ ] **Step 3: CAMP-SHIP-UNMOVED 갱신** — engine.test.js:8020 PIN 맵에서 `y8: E.PARK_LOG_SHIPPABLE` 제거(더는 preview 아님), 8024 루프 목록에서 y8 제거, `checked` 5→4; 8040 shipped.length +1; 8050 shippedFields에 y8 추가(순서 주의 — PARK_CROSSINGS 순).
- [ ] **Step 4: PARK-SHIP-BAR-CALIBRATED 비공허 재료 갱신** — 8079-8081은 "캘리브레이션이 적어도 한 모듈 verdict를 바꾼다"를 y8로 확인했다. y8이 이제 6/6이면 이 예시가 소멸 → 여전히 skip0≠skip2인 다른 미달 모듈로 비공허 예시 이전(측정으로 확인 후 지정). red를 먼저 보고 갱신.
- [ ] **Step 5: 통과 확인** — 관련 게이트 grep PASS.
- [ ] **Step 6: 커밋** — `feat(park): promote y8 to shipped (first shipped disjoint C-N poser)`.

---

## Task 5: CROSS-SURFACE-MIMIC에 y8 편입 (선택, 표면 방어 pin)

**Files:** engine.test.js CROSS-SURFACE-MIMIC.

- [ ] **Step 1:** y8이 shipped field 슬롯이 됐으니, 슬롯 목록에 'y8' 추가 + 분기(recovered===[], mimMoved===6) 검토. 단 y8 demo가 walk이라 y20식 분기가 맞는지 측정으로 확인 후 pin.
- [ ] **Step 2: 통과 확인 + 커밋** — `test(park): CROSS-SURFACE-MIMIC covers y8`.

---

## Task 6: 전체 스위트 + 육안 검증

- [ ] **Step 1:** `node engine.test.js` 전체 완주(~28분, background), 전 게이트 PASS.
- [ ] **Step 2:** 로컬 서버(`python3 -m http.server 8765`)에서 y8 타일 preview→정식 전환 + 리포트가 순서 판정 표시 육안 확인.
- [ ] **Step 3:** 플랜 체크박스 갱신 커밋.

---

## Self-Review 결과

- **Spec coverage:** §5.1 board 재조형→Task 1/2; §5.2 파생→Task 2; §5.3 게이트 4종→Task 2/3/5; §5.4 flip+파급→Task 4; §6 리스크(iterative loop, 폴백, 8079-8081)→Task 1b/Task 4 Step 4.
- **경험적 태스크 정직성:** Task 1은 값이 TBD가 아니라 **수용 기준이 명확한 탐색**(6/6 @ calibration + turn≥3 + incong + mimic 0). placeholder 아님.
- **Type consistency:** `_parkLogRecovers`/`PARK_LOG_SHIPPABLE`/`PARK_LOG_SHIP_SEED`(engine.js:12209 존재) 이름 일치. `_parkBombRecovers` 패턴 미러.
- **리스크:** 커플링 때문에 Task 1이 여러 조합을 시도해야 할 수 있음 — 폴백(Task 1b) 명시. 8079-8081 비공허 이전은 red-first로 안전.
