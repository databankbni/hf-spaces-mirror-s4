# y50 R2 목표 vs 안전 — 실행 결과 (2026-08-05)

Plan: `docs/superpowers/plans/2026-08-05-y50-round2-goal-vs-safety.md`
Unified plan: `docs/superpowers/plans/2026-08-05-unified-y50-y58-y20-parallel.md` §4 (트랙 A)
Spec: `docs/superpowers/specs/2026-08-05-y50-round2-goal-vs-safety-design.md`

- base SHA: `bf9cd4ea2d9c862cf1b132b5ffd99d99be820190` (3트랙 공통 조상)
- 브랜치: `feat/y50-r2-safety` (worktree `scratch-parallel/aa-y50`)
- `app.js` 변경 0줄. 만진 파일은 `engine.js`, `engine.test.js`, 이 문서뿐이다.

## 수치 (시드 1..6 × 6인격 = 36런, 보정창 2턴, live `mazeRunner` 셀)

| | 처방 전 | 처방 후 |
|---|---|---|
| R2 목표-안전 쌍 (GC) | 3/36런 | **19/36런** |
| R2 G·C 공동각성 | 22 상태 | **56 상태** |
| 그중 서로소 | 3 | **28** |
| 완주 | 28/36런 | **29/36런** |
| 죽음 | 8런 | **0런** |
| 턴 캡 소진 | 0런 | **7런** |

바닥(15/36런 · 완주 28/36런)을 둘 다 넘겼다. 게이트가 찍은 줄 그대로:

```
  [Y50-R2-GOAL-VS-SAFETY] GC 19/36런 · R2 공동각성 56 상태 · 서로소 28 · 완주 29/36
```

### 전 라운드 표 (처방 후, 같은 36런)

게이트는 R2 만 찍는다. R0·R1 은 같은 걸음을 다시 돌며 따로 쟀다(보정창 2턴, 게이트와
동일한 `awardsPair` 정의, live 셀).

```
총 런 = 36 (시드 1..6 × 인격 6), 보정창 = 2턴
R0  GC 5/36 · GN 36/36 · CN 5/36   상태 1068 · G·C 공동각성 39 · 그중 서로소 28
R1  GC 28/36 · GN 2/36 · CN 0/36   상태 473 · G·C 공동각성 246 · 그중 서로소 119
R2  GC 19/36 · GN 0/36 · CN 0/36   상태 489 · G·C 공동각성 56 · 그중 서로소 28
걸음 끝: {"complete":29,"cap":7}
```

처방 전(오케스트레이터가 base 에서 잰 값)과 나란히:

| 라운드 | 처방 전 GC/GN/CN | 처방 후 GC/GN/CN |
|---|---|---|
| R0 | 0/36 · 36/36 · 0/36 | 5/36 · 36/36 · 5/36 |
| R1 | 15/36 · 4/36 · 0/36 | 28/36 · 2/36 · 0/36 |
| R2 | 3/36 · 0/36 · 0/36 | **19/36** · 0/36 · 0/36 |

**spec §처방 후보의 `C_임박만` 예측(R2 GC 19 · 공동각성 56 · 서로소 28 · 완주 29 · 캡 7,
R0 GC 5·CN 5, R1 GC 28·GN 2)과 열 개 수치 전부가 정확히 일치했다.** 몽키패치 측정이
저장소 변경 후에도 그대로 재현됐다는 뜻이다.

**R0 GN = 36/36 유지**(spec Success Criteria)를 위 표가 직접 확인한다. 이 값을 재는 전용
단언은 여전히 없다 — 게이트가 아니라 이 문서가 증인이다.

## 측정 보드 불변 (`Y50-MEASURE-BOARD-UNMOVED`)

| 항목 | 기준선 | 처방 후 |
|---|---|---|
| `_parkAlleyAdmissible` 시드 1..40 | 40/40 | 40/40 |
| `PARK_ALLEY_SHIPPABLE` | false | false |
| `parkCrossings(1..6)` y50 `playCell` sha256 | `8f410ed1…c71504` | 동일 |

```
PASS 393 Y50-MEASURE-BOARD-UNMOVED: 비-runner 측정 보드의 admits·SHIPPABLE·선택된 playCell 이 전부 기준선과 동일하다
```

세 값이 A1 → A2 → A3 → A4 내내 한 번도 안 움직였다. `st.park.alley.runner` 가드가 안 샜다.

## 새 게이트의 idx 와 샤드

| 게이트 | idx | 샤드 `(idx-1)%8` | 그 샤드에 실제 출현 |
|---|---|---|---|
| `Y50-MEASURE-BOARD-UNMOVED` | 393 | s0 | **미출현** |
| `Y50-RAY-CLOCK` | 394 | s1 | **미출현** |
| `Y50-RAY-REFUSES` | 395 | s2 | **미출현** |
| `Y50-R2-GOAL-VS-SAFETY` | 396 | s3 | **미출현** |

**넷 다 8샤드 스윕에서 한 번도 안 돌았다.** 새 테스트는 파일 끝(전역 393..396)에 앉는데,
s0~s3 은 전부 자기 샤드의 27~29번째 테스트(전역 ~230)에서 먼저 죽는다. 러너는 첫 실패에서
`process.exit(1)` 한다. **그러므로 이 트랙의 8샤드 스윕은 새 게이트에 대한 커버리지가 0이다** —
스윕이 초록이라고 이 넷이 초록인 것이 아니다. 넷의 판정 근거는 전부 §조준 실행(`tools/g.sh`)이다.

## 8샤드 첫 실패 (델타)

`TEST_STRIDE=8 TEST_OFFSET=$i node engine.test.js`, 8개 개별 프로세스 병렬
(`npm run test:fast` 는 fail-fast 라 안 쓴다).

| 샤드 | base (bf9cd4e) | 이 브랜치 | 델타 |
|---|---|---|---|
| s0 | PASS=28 · `Y20/Y26-DEMO-SHARED-CLAIM` | PASS=28 · `Y20/Y26-DEMO-SHARED-CLAIM` | 없음 |
| s1 | PASS=27 · `CAMP-CROSS-SWEEP` | PASS=27 · `CAMP-CROSS-SWEEP` | 없음 |
| s2 | PASS=29 · `CROSS-REPAIR-P1-SWEEP` | PASS=29 · `CROSS-REPAIR-P1-SWEEP` | 없음 |
| s3 | PASS=27 · `CAMP-SHIP-UNMOVED` | PASS=27 · `CAMP-SHIP-UNMOVED` | 없음 |
| s4 | PASS=27 · `PARK-SHIP-BAR-CALIBRATED` | PASS=27 · `PARK-SHIP-BAR-CALIBRATED` | 없음 |
| s5 | PASS=28 · `PARK-FIVE-FORCED` | PASS=28 · `PARK-FIVE-FORCED` | 없음 |
| s6 | PASS=49 · ALL PASS (392 총) | PASS=49 · ALL PASS (396 총) | 총수만 +4 |
| s7 | PASS=27 · `CROSS-DEMO-SEAM` | PASS=27 · `CROSS-DEMO-SEAM` | 없음 |

여덟 샤드 전부 **PASS 개수와 첫 FAIL 이름이 동일**하다. 회귀 없음.
(선재 red 는 로스터 정리 미완이 남긴 것이고 이 트랙과 무관하다.)

## 세 지목 게이트 — 메시지 동일성으로 판정

원본 계획 Task 5 Step 4 는 셋 다 PASS 를 기대했으나 **`CAMP-CROSS-SWEEP` 과
`FIELD-REGISTRY-SURFACE` 도 `PARK-YARD-FROZEN` 과 함께 base 에서 이미 red 다.**
그래서 판정을 메시지 동일성으로 바꿨다(통합 계획 §4 A5 Step 4 의 확장 적용).

| 게이트 | base 메시지 | 이 브랜치 | 판정 |
|---|---|---|---|
| `CAMP-CROSS-SWEEP` | `SHIPPED crossing y46 (seed 1) rides an UNFILTERED play cell (sweep -1) — …` | 글자 그대로 동일 | 선재 red 유지 |
| `FIELD-REGISTRY-SURFACE` | `only 18 field mechanics are named by slots — the roster shrank` | 글자 그대로 동일 | 선재 red 유지 |
| `PARK-YARD-FROZEN` | `yard-seed row SET changed — a yard was added or removed` | 글자 그대로 동일 | 선재 red 유지 |

`PARK-YARD-FROZEN` 은 **행 집합 단언에서 죽어 값 비교에 도달하지 못한다**(통합 계획 §0.2).
따라서 "비-runner 기하를 건드렸는가"의 증인이 못 된다. 그 역할은
`Y50-MEASURE-BOARD-UNMOVED` 가 단독으로 진다.

## Y50 가족 회귀

`TEST_GREP=Y50 node engine.test.js` 의 첫 실패는 base 와 **같은 이름·같은 메시지**다:

```
FAIL: Y50-MAZE-RUNNER: live play is a connected 15x15 maze; the nearest-agent bull charges then rests two turns, walks corners without rest
  AssertionError [ERR_ASSERTION]: the fuse expired and the charge resolved
```

**`Y50-MAZE-RUNNER` 는 base 에서 이미 red 였다.** 그래서 원본 Task 3 Step 5 의
`ALL PASS 15 (of 395 total)` 기대치는 도달 불가능하고, 네 게이트는 이름으로 개별 조준해
확인했다(`tools/g.sh <정확한 이름>`, 넷 다 `ALL PASS 1`).

## 안 고쳐진 것

- **R1 의 안전-배려(CN)는 여전히 0/36런.** R1 상태 473 개에서 C·N 공동각성 0. spec §Non-Goals
  가 선언한 대로 별개 병(모듈 N 이 `aim && targetWho === 'mate'` 를 요구)이고 별개 처방이다.
- **CN 은 R1·R2 에서 전 라운드 0/36런.** R0 에서만 5/36런으로 새로 생겼다.
- **라운드 순도 하락은 실측대로 왔다.** R0 에 GC·CN 이 각 5/36런 유입, R1 의 GC 가 15→28/36런.
  "한 라운드 한 쌍" 선언은 이제 세 라운드 중 어느 것도 깨끗하지 않다 — R2 를 살린 대가다.
- **죽음이 캡 소진으로 옮겨갔다.** 죽음 8→0런, 턴 캡 0→7런. 완주는 28→29런으로 1런 늘 뿐이다.
  spec §Open Questions 1(캡 소진 7런이 정확히 어디서 막히는가)은 여전히 미측정이다.
- **`PARK_ALLEY_RAY_WARN = 1` 은 여전히 곡선 없이 고른 값이다.** 0·2 재측정은 spec
  §Open Questions 2 이고 이번 범위 밖이다. 15/36런 바닥을 넘었으므로 그 레버는 안 당겼다.
- **광선이 다른 몸에서 안 끊기는 선택**(spec §Open Questions 3)이 화면에서 어떻게 읽히는지는
  미확인이다. 이 트랙은 `app.js` 를 안 만졌으므로 눈으로 잰 것이 없다.
- **8샤드 스윕은 이 트랙의 네 게이트를 한 번도 안 돌렸다**(위 표). 통합 후에도 마찬가지일
  가능성이 높다 — 통합 스윕을 이 넷의 증거로 쓰면 안 된다.

## 커밋 (oldest first)

| SHA | 태스크 | 제목 |
|---|---|---|
| `a05c88b` | A1 | test(y50): 측정 보드 불변 핀을 세운다 — 시연 판 작업 전에 창부터 낸다 |
| `0c79db7` | A2 | feat(y50): 안전이 황소의 도즈 시계를 읽는다 — 조준 없이도 직선을 본다 |
| `5f8c431` | A3 | feat(y50): 안전이 임박한 직선을 거부한다 — R2 에 값을 말할 마음이 생긴다 |
| `799addc` | A4 | test(y50): R2 목표-안전 바닥 15/36 을 게이트로 세운다 — 서로소 수도 같이 찍는다 |
| (이 문서) | A6 | docs(y50): R2 처방의 실측 결과를 남긴다 — 안 고쳐진 것도 함께 |

A5(회귀 스윕)는 고칠 것이 안 나와 커밋이 없다.

## 3트랙 통합 (2026-08-05)

- base SHA: `bf9cd4ea2d9c862cf1b132b5ffd99d99be820190`
- 머지 순서/SHA: A `dd51762` → B `5c67b8e` → C `1fe8d28`
  (머지 커밋 `2e17549` → `3148b98` → `2294073`, 셋 다 충돌 0)
- 통합 후 `Y50-MEASURE-BOARD-UNMOVED`: **PASS**. admits 40/40(시드 1..40) · `PARK_ALLEY_SHIPPABLE` false ·
  playCell sha256 `8f410ed14b81633efca500ebc95eb09322b09a846b9b438fc3fe387a59c71504` 셋 다 불변.
  이 측정이 통합 계획 §9 R2(캠페인 층 사각지대)의 유일한 답이었고, **y58 L3 가 도로 기하를 통째로
  갈아엎었는데도 크로싱 층의 y50 셀 선택은 안 움직였다.**
- 8샤드 지문 델타: 첫 FAIL 이름·메시지가 여덟 샤드 전부 Task 0 과 동일. 유일한 차이는 s6 의
  `ALL PASS 49 (of 392 total)` → `ALL PASS 52 (of 418 total)`.
  **주의:** 파일 중간에 테스트를 넣으면 모든 샤드의 구성원이 재분할되므로, 샤드별 PASS 증감을
  특정 게이트에 귀속시킬 수 없다. 유효한 판정은 첫 FAIL 의 동일성이다.
- `PARK-YARD-FROZEN`: 선재 red 유지, 메시지 글자 그대로
  `yard-seed row SET changed — a yard was added or removed`.
  같은 부류의 선재 red 넷이 더 있고 전부 메시지 동일이다 — `Y50-MAZE-RUNNER`
  (`the fuse expired and the charge resolved`), `CAMP-CROSS-SWEEP`, `FIELD-REGISTRY-SURFACE`,
  `PARK-SHIP-SEED-ROBUST`. 원본 계획 Task 5 Step 4 는 이 중 셋이 PASS 라고 가정했는데 실측은
  전부 base 에서 이미 red 였다.
- 통합 후 이 트랙 네 게이트의 idx·샤드 (재도출):

| 게이트 | idx | 샤드 `(idx-1)%8` | 통합 스윕에 출현 |
|---|---|---|---|
| `Y50-MEASURE-BOARD-UNMOVED` | 415 | s6 | **예** |
| `Y50-RAY-CLOCK` | 416 | s7 | 아니오 |
| `Y50-RAY-REFUSES` | 417 | s0 | 아니오 |
| `Y50-R2-GOAL-VS-SAFETY` | 418 | s1 | 아니오 |

s6 만 완주하므로 넷 중 하나만 스윕에 보인다. 나머지 셋의 green 근거는 `tools/g.sh` 조준 실행이다.

- 눈으로 본 것: **없다.** y20 오프너 5항목과 y58 화면 6항목은 브라우저가 필요하고 이 세션에서
  열지 않았다. "재 봤더니 통과"가 아니라 **아직 안 쟀다** — 사람이 `index.html` 로 확인해야 한다.

