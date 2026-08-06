# 통합 실행 계획 — y50 R2 · y58 도로 가독성 · y20 오프너 (3트랙 병렬)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (권장) 또는 superpowers:executing-plans.
> 이 문서는 **오케스트레이션이 정본**이다. 각 태스크의 스텝 본문(붙여넣을 코드 블록)은 원본 세 계획에 그대로 있고, 여기서는 **원본과 달라진 것만 전문으로 다시 적는다.** 원본을 그대로 옮겨 적지 않는 이유는 전사(轉寫) 드리프트가 실제 위험이기 때문이다 — 코드 블록을 한 글자 잘못 옮기면 실행 에이전트가 틀린 코드를 붙인다.

**소스 계획 셋 (스텝 본문의 정본):**

| 트랙 | 계획 | 스펙 |
|---|---|---|
| **A — y50** | `docs/superpowers/plans/2026-08-05-y50-round2-goal-vs-safety.md` | `specs/2026-08-05-y50-round2-goal-vs-safety-design.md` |
| **B — y20** | `docs/superpowers/plans/2026-08-05-y20-opener-blocked-claim.md` | `specs/2026-08-05-y20-opener-blocked-claim-design.md` |
| **C — y58** | `docs/superpowers/plans/2026-08-05-y58-road-legibility.md` | `specs/2026-08-05-y58-road-legibility-design.md` |

**Goal:** 세 작업을 세 개의 worktree에서 **동시에** 구현하고, 테스트도 게이트 조준·샤드 병렬로 동시에 돌린 뒤, 불변 SHA로 하나씩 합치면서 매 머지마다 세 트랙의 게이트를 다시 잰다.

**Tech Stack:** 순수 JS(의존성 0개), `engine.js`(노드 CommonJS) + `app.js`(브라우저 단일 `<script>`) + `campaign.js`, 테스트는 자체 러너 `node engine.test.js`(조준 `tools/g.sh <부분문자열>`, 샤딩 `TEST_STRIDE`/`TEST_OFFSET`).

---

## 0. 병렬이 가능한 근거 — 충돌 지도 (2026-08-05 실측)

세 계획이 건드리는 구역을 실제 파일에서 확인했다. **겹치는 줄이 하나도 없다.**

| 파일 | 트랙 A (y50) | 트랙 B (y20) | 트랙 C (y58) | 판정 |
|---|---|---|---|---|
| `engine.js` | `20688`(DOZE 아래), `21035-21064`(`_parkAlleyCtx`), `21223-21232`(`reads.C`), exports `24166` | `17569-17573`(`park.bombScene`) | `22433`~`22821`(road 모듈), exports `~24126` | **분리** — 최근접이 exports의 24126 vs 24166 (40줄) |
| `app.js` | 없음 | `980-1028`, `8250-8259`, `9700-9702` | `5045`, `6488`, `8624-8779`, `9110-9157` | **분리** |
| `engine.test.js` | **파일 끝**(17082 이후) | `10117-10137` 뒤 | `15790`~`16400` | **분리** |
| `campaign.js` | 없음 | 없음 | 없음 | — |
| `tools/*.mjs` | 없음 | 없음 | 신규 2개 | **분리** |

세 트랙은 서로 다른 worktree에서 같은 base SHA 위에 쌓고, 통합 시 평범한 `git merge`로 합쳐진다. `[[agentness-arena-parallel-module-merge]]`가 경고한 **같은 앵커 끼워넣기 상황은 여기에 해당하지 않는다** — 다만 트랙 C 내부의 L1 서브팬아웃(C1~C6)은 같은 함수 `_paintParkRoad` 안의 다른 훅이라 §7의 splice 규율을 따른다.

### 0.1 실측으로 확인한 기준선 (이 계획을 쓰는 시점의 `main`)

```
y50 playCell sha256 (시드 1..6)  8f410ed14b81633efca500ebc95eb09322b09a846b9b438fc3fe387a59c71504   ✓ 원본 계획과 일치
_parkAlleyAdmissible 시드 1..40  40/40                                                                ✓
PARK_ALLEY_SHIPPABLE             false                                                                ✓
road admits 시드 1..24           14/24  [2,3,4,6,7,9,10,13,14,16,19,20,22,23]                         ✓ 원본 계획과 일치
```

세 계획의 기준선 상수는 전부 지금도 유효하다. **다시 재지 않고 써도 되는 유일한 수치가 이 넷이다** — 나머지는 Task 0에서 각 트랙이 직접 잰다.

### 0.2 원본 계획이 몰랐던 사실 — `PARK-YARD-FROZEN`은 이미 red다

```
$ TEST_GREP=PARK-YARD-FROZEN node engine.test.js
FAIL: PARK-YARD-FROZEN: every yard builds byte-identically to the pre-registry baseline
  AssertionError: yard-seed row SET changed — a yard was added or removed
```

fixture(`fixtures/pre-yard-registry-boards.json`, 164행)와 현재 레지스트리의 **행 집합**이 다르다:

- 추가됨(레지스트리에 있으나 fixture에 없음): `field/plaza/{1..4}`, `field/road/{1..4}`
- 사라짐(fixture에 있으나 레지스트리에 없음): `field/{bomb2,bull,duck,shifter,trail,trolley,warp}/{1..4}`

**결과 세 가지가 세 트랙 전부에 영향을 준다:**

1. **트랙 A의 원본 Task 5 Step 4 지시가 공허하다.** 원본은 "`PARK-YARD-FROZEN`이 빨개지면 비-runner 기하를 건드린 것이다 — 되돌린다"라고 적었는데, 이미 빨갛다. 이 게이트는 **행 집합 단언에서 죽어 값 비교에 도달조차 못 한다.** → §6-A5에서 판정 기준을 "메시지 동일성"으로 교체한다.
2. **트랙 C의 road 기하 변경을 이 게이트가 못 잡는다.** `_parkYardSig`는 `bag:road=<정렬된 JSON>`을 해시에 넣으므로, C8(`recycleGap` 추가)·C9(`npc[0].x`)·C11(`N=7→12`, 벽 집합)·C13(`hazard`)은 전부 `field/road/*` 값을 드리프트시킨다. 지금은 그 비교가 실행되지 않을 뿐이다. → §11-R1에 기록하고, fixture 재기준선은 **이 계획의 범위 밖**으로 명시한다.
3. **트랙 B는 이 게이트와 무관하다.** `park.bombScene`은 `PARK_FIELD_MECHS`의 id가 아니라 bag 루프에 안 걸리고, `field/bomb/*` 행은 `guidedBomb` 없이 지어진다. 두 겹으로 안전하다.

---

## 1. Global Constraints (세 계획의 합집합 + 통합 전용)

세 원본의 제약을 **전부** 승계한다. 아래는 그중 트랙 경계를 넘는 것과, 통합 때문에 새로 생긴 것이다.

**승계 — 전 트랙 공통**

- **ZERO-TEXT**: 보드 표면에 `fillText`/`strokeText` 금지. 마크는 전부 도형이다. (A: 엔진 전용이라 자동 충족 / B: `Y20-OPENER-PAINT` / C: `Y58-ROAD-ZERO-TEXT` + `PARK-ROAD-BLINKER-ZERO-TEXT`)
- **C1 (페인터 규약)**: 페인터는 공개 보드만 읽는다. `G.parkAnim` 등 앱 상태 금지.
- **C11**: `engine.js` 소스 **전체**에서 `document`/`canvas`/`window`/`setTimeout`이 부분문자열로 금지된다. **영어 주석에 그 단어를 써도 깨진다.** 트랙 B·C 둘 다 `engine.js`에 영어 주석을 넣으므로 각자 `tools/g.sh C11`을 돌린다.
- **게이트 R (app.js 파싱)**: `app.js`는 단일 `<script>`라 문법 오류 하나면 전 상호작용이 죽는다. 트랙 B·C는 app.js를 만진 **모든 커밋 직전에** `node -e "new Function(require('fs').readFileSync('app.js','utf8'))"`를 돌린다. 출력이 없어야 한다.
- **수치엔 단위와 시드 범위**: "36런" = 시드 1..6 × 6인격. "40/40" = 시드 1..40 모듈 admission. "14/24" = road admits 시드 1..24.
- **러너는 첫 실패에서 죽는다**(`engine.test.js:41`의 `process.exit(1)`). 한 실행이 뱉는 `FAIL:` 줄은 최대 한 개다.
- **`TEST_GREP`은 정규식이 아니라 부분문자열이다.** 파이프(`|`) 금지. `tools/g.sh`가 0매칭을 실패로 만들어 준다 — 맨손 `TEST_GREP=... node engine.test.js` 대신 `tools/g.sh`를 쓴다.
- **선재 red가 있다**(로스터 정리 미완, `PARK-YARD-FROZEN` 포함). 판정은 "전부 green"이 아니라 **첫 `FAIL:` 줄의 이름·메시지 + 그 앞 PASS 개수의 델타**다.

**통합 전용 — 새로 생긴 규칙 넷**

- **G1 — 줄 번호는 트랙 안에서만 유효하다.** 세 트랙이 같은 파일의 다른 구역을 늘리므로, 머지 후에는 원본 계획의 모든 줄 번호가 어긋난다. **앵커는 반드시 심볼/문자열로 잡는다**(`grep -n "function _paintParkRoad"` 식). 통합 후 남은 태스크를 실행할 때 원본의 `app.js:8651` 같은 표기는 참고값으로만 읽는다.
- **G2 — 테스트 총 개수 단언은 정보값이다.** 원본 A 계획의 `ALL PASS 1 (of 393 total)`, `ALL PASS 15 (of 395 total)` 같은 기대치는 **세 트랙이 동시에 테스트를 추가하므로 통합 후 반드시 달라진다.** 판정은 "총수가 N이다"가 아니라 "그 트랙의 게이트 중 FAIL이 0이다"로 한다.
- **G3 — 병렬 스윕은 샤드를 개별 프로세스로 돌린다.** `npm run test:fast`는 fail-fast라 한 샤드가 죽으면 나머지를 kill한다 — 그러면 "델타 0"이 공허해진다(`[[agentness-arena-test-shard-failfast]]`). §8의 프로토콜을 쓴다.
- **G4 — 머지는 브랜치명이 아니라 불변 SHA로, 직전에 재확인한다.** 이 저장소에는 병행 자율 브랜치 라이터가 존재한다(`[[agentness-arena-concurrent-autonomous-branch-writer]]`). 머지 전 `git rev-parse <branch>`를 다시 찍어 기록한 SHA와 대조한다.

---

## 2. 실행 토폴로지

```
                              Task 0  공동 기준선  (한 번, 통합자가 단독 수행)
                                      │
        ┌─────────────────────────────┼─────────────────────────────┐
        │                             │                             │
   ┌────▼──── 트랙 A (y50) ────┐  ┌───▼──── 트랙 B (y20) ────┐  ┌───▼──────── 트랙 C (y58) ─────────┐
   │  A1 핀 ─┐                 │  │  B1 ── B2 ──┬── B3       │  │  L1: C1─C2   C3   C4   C5   C6   │
   │  A2 ── A3 ── A4 ── A5 ── A6│  │             └── B4       │  │       └───────┴────┴────┴───┐    │
   │  (A1은 A2와 동시 가능)     │  │  B5 (독립, 언제나 가능)  │  │            C7  L1 완료 게이트 ◄┘  │
   └────────────────────────────┘  └──────────────────────────┘  │            C8 ── C9 ── C10       │
                                                                  │            C11 ── C12 ── C13     │
                                                                  │            C14 L3 완료 게이트    │
                                                                  └──────────────────────────────────┘
        └─────────────────────────────┬─────────────────────────────┘
                                      │
                            I1 → I2 → I3  통합 · 재측정 · 결과 문서
```

**트랙 안의 의존은 제약이지 취향이 아니다:**

- **C의 층 순서(L1 → C7 → L2 → C10 → L3 → C14)는 절대 못 섞는다.** L1의 완료 정의는 오라클 sha256 불변이고, L2의 admits 수치가 L3 재측정의 기준선이다. 섞으면 무엇이 좋아지고 무엇이 나빠졌는지 분리가 안 된다.
- **A2 → A3 → A4는 순차다.** A3이 A2의 `ctx.ray`를 읽고, A4가 그 결과 수치를 잰다.
- **B2 → {B3, B4}는 팬아웃이다.** B3(동결 점프)과 B4(페인트)는 둘 다 B2의 `parkBombIntroFinish`/보드 필드에 의존하지만 서로는 독립이다 — **다른 파일 구역이라 동시에 간다.**

**긴 다리는 C다.** 14개 태스크에 전면 재측정 둘이 붙는다. **C를 먼저 띄운다.**

### 2.1 worktree 준비 (통합자가 Task 0 직후 1회)

```bash
cd "$(git rev-parse --show-toplevel)"
BASE=$(git rev-parse HEAD); echo "BASE=$BASE"          # 세 트랙의 공통 조상. 기록해 둔다.
SP=/private/tmp/claude-501/-Users-bagjuhyeon-Library-Mobile-Documents-com-apple-CloudDocs-Workspace-AgentnessArena/scratch-parallel
mkdir -p "$SP"
git worktree add "$SP/aa-y50" -b feat/y50-r2-safety   "$BASE"
git worktree add "$SP/aa-y20" -b feat/y20-opener      "$BASE"
git worktree add "$SP/aa-y58" -b feat/y58-road-legib  "$BASE"
git worktree list
```

세 트랙은 **자기 worktree 안에서만** 작업하고 `main`을 건드리지 않는다. 각 트랙은 자기 worktree에서 `node engine.test.js`를 독립으로 돌릴 수 있다 — 저장소가 의존성 0개라 설치 단계가 없다.

---

## 3. Task 0 — 공동 기준선 (통합자, 단독, 세 트랙 시작 전)

기준선을 안 박으면 "원래 green이었나"를 나중에 물을 수 없다(`[[agentness-arena-gate-vacuity-and-units]]`). §0.1의 네 수치는 이미 실측됐으므로 **다시 안 잰다.** 아래 다섯만 새로 잰다.

**Files:** 없음 (측정만). 출력은 `/tmp/aa-base-*.txt`로 남기고 계획 실행 내내 보관한다.

- [ ] **Step 1: 트랙별 게이트의 현재 상태를 박는다**

```bash
cd "$(git rev-parse --show-toplevel)"
for g in Y50 Y20- Y58-ROAD C11 CAMP-CROSS-SWEEP FIELD-REGISTRY-SURFACE PARK-YARD-FROZEN; do
  echo "=== $g"; tools/g.sh "$g" 2>&1 | tail -3
done 2>&1 | tee /tmp/aa-base-gates.txt
```

Expected: `Y50`·`Y20-`·`Y58-ROAD`·`C11`·`CAMP-CROSS-SWEEP`·`FIELD-REGISTRY-SURFACE`는 PASS. **`PARK-YARD-FROZEN`은 FAIL이고, 메시지는 `yard-seed row SET changed — a yard was added or removed`여야 한다**(§0.2). 다른 메시지로 FAIL하면 멈추고 보고한다 — 저장소가 이 계획을 쓴 시점과 달라졌다는 뜻이다.

- [ ] **Step 2: y58의 CN·NPC 기준선을 잰다**

원본 C 계획 **Task 0 Step 2·3**의 두 `node -e` 스크립트를 그대로 실행한다. 출력을 `/tmp/aa-base-y58-cn.txt`, `/tmp/aa-base-y58-npc.txt`로 남긴다.

Expected: `admits = 14/24 [2,3,4,6,7,9,10,13,14,16,19,20,22,23]`(§0.1에서 이미 확인), `posed >= 40`, `disjoint == posed`, `lastMove min/max = 5/5`, `collide = 7/24 [1,8,11,12,15,18,24]`.

- [ ] **Step 3: y50의 R2 쌍 기준선을 잰다**

원본 A 계획 **Task 4 Step 1**의 게이트 본문을 **단언 두 줄을 뺀 채** 스크립트로 한 번 돌려 처방 전 수치를 얻는다(약 65초). 원본이 선언한 기준선은 `R0 GC 0 · GN 36 · CN 0 / R1 GC 15 · GN 4 · CN 0 / R2 GC 3 · GN 0 · CN 0 · 완주 28 · 죽음 8`이다.

출력을 `/tmp/aa-base-y50-r2.txt`에 남긴다. **찍힌 수가 이것과 다르면 그 수를 적고 그대로 진행한다** — A4의 바닥(15/36)은 기대값이 아니라 기대값 아래의 여유선이라, 기준선이 조금 달라도 바닥은 유효하다.

- [ ] **Step 4: 전체 스위트의 첫 실패 지문을 8샤드로 박는다**

§8의 병렬 프로토콜을 그대로 쓴다(이것이 그 프로토콜의 첫 사용이다).

```bash
cd "$(git rev-parse --show-toplevel)"
for i in 0 1 2 3 4 5 6 7; do
  ( TEST_STRIDE=8 TEST_OFFSET=$i node engine.test.js > /tmp/aa-base-s$i.txt 2>&1; echo "s$i exit=$?" ) &
done; wait
for i in 0 1 2 3 4 5 6 7; do
  printf "s%s  PASS=%s  " "$i" "$(grep -c '^PASS ' /tmp/aa-base-s$i.txt)"
  grep -m1 -E '^(FAIL:|ALL PASS)' /tmp/aa-base-s$i.txt
done | tee /tmp/aa-base-shards.txt
```

이 표가 **모든 트랙과 모든 머지의 비교 대상**이다. 샤드별 `PASS 개수 + 첫 FAIL 이름`이 지문이다.

- [ ] **Step 5: worktree 셋을 만든다** — §2.1

- [ ] **Step 6: 커밋 없음.** `/tmp/aa-base-*.txt`를 삭제하지 않는다.

---

## 4. 트랙 A — y50 R2 목표 vs 안전

**Goal:** 시연 판 R2의 목표-안전 쌍을 3/36 → **15/36 이상**. 안전이 조는 황소의 **공개 도즈 시계**를 읽는 두 번째 각성 채널(광선)을 `reads.C`에 OR로 붙인다.
**worktree:** `$SP/aa-y50`, 브랜치 `feat/y50-r2-safety`. **`app.js`는 안 건드린다.**
**스텝 본문 정본:** 원본 A 계획.

| 태스크 | 원본 | 파일 | 산출 게이트 | 선행 |
|---|---|---|---|---|
| **A1** 측정 보드 불변 핀 | Task 1 | `engine.test.js`(끝) | `Y50-MEASURE-BOARD-UNMOVED` | — |
| **A2** 광선 채널 배선 | Task 2 | `engine.js` DOZE 아래·`_parkAlleyCtx` 두 반환·exports | `Y50-RAY-CLOCK` | — |
| **A3** 안전이 광선 거부 | Task 3 | `engine.js` `reads.C` | `Y50-RAY-REFUSES` | A2 |
| **A4** R2 쌍 바닥 | Task 4 | `engine.test.js`(끝) | `Y50-R2-GOAL-VS-SAFETY` | A3 |
| **A5** 회귀 스윕 | Task 5 | — | — | A4 |
| **A6** 결과 문서 | Task 6 | `docs/.../-results.md`, `engine.js` 헤더 주석 | — | A5 |

**A1은 A2와 동시에 갈 수 있다**(테스트 파일 끝에만 붙는다). 나머지는 순차다.

**트랙 A 고유 제약:** ① 광선·임박 판정은 `st.wall`·`dyn.ents[0].key`·`dyn.alley.sleeping`·`dyn.alley.wakeIn`만 읽는다 — persona 금지. ② `st.park.alley && st.park.alley.runner`가 아니면 채널이 통째로 죽어야 한다. 비-runner 13×13은 **측정 보드**다. ③ 모듈 facet 법칙: `engaged`는 OR로만 켜고 `prefer`는 교집합으로만 좁힌다. 전부 거부되면 되돌린다(빈 선호는 `_parkLexSet`에서 통째로 무시돼 "말한 적 없음"과 구별이 안 된다).

### A5 — 회귀 스윕 (원본 Task 5에서 **바뀐 부분 전문**)

원본 Step 1·2·5는 그대로. **Step 3·4를 아래로 교체한다.**

- [ ] **A5 Step 3 (교체): 8샤드를 병렬 프로세스로 돌리고 Task 0 지문과 대조한다**

```bash
cd "$SP/aa-y50"
for i in 0 1 2 3 4 5 6 7; do
  ( TEST_STRIDE=8 TEST_OFFSET=$i node engine.test.js > /tmp/aa-y50-s$i.txt 2>&1 ) &
done; wait
for i in 0 1 2 3 4 5 6 7; do
  printf "s%s  PASS=%s  " "$i" "$(grep -c '^PASS ' /tmp/aa-y50-s$i.txt)"
  grep -m1 -E '^(FAIL:|ALL PASS)' /tmp/aa-y50-s$i.txt
done | tee /tmp/aa-y50-shards.txt
diff /tmp/aa-base-shards.txt /tmp/aa-y50-shards.txt || true
```

판정: **첫 FAIL의 이름이 샤드마다 Task 0과 같으면 회귀 없음.** PASS 개수는 이 트랙이 테스트 셋을 더했으므로 **늘어난 샤드가 있는 것이 정상**이다(어느 샤드에 앉는지는 Step 2가 기록한다). 이름이 바뀐 샤드만 파고든다.

- [ ] **A5 Step 4 (교체): 세 지목 게이트 — `PARK-YARD-FROZEN`의 판정 기준을 바꾼다**

```bash
cd "$SP/aa-y50"
tools/g.sh CAMP-CROSS-SWEEP
tools/g.sh FIELD-REGISTRY-SURFACE
TEST_GREP=PARK-YARD-FROZEN node engine.test.js 2>&1 | head -3
```

Expected:
- `CAMP-CROSS-SWEEP`·`FIELD-REGISTRY-SURFACE`: **PASS**.
- `PARK-YARD-FROZEN`: **FAIL이고, 메시지가 Task 0과 글자 그대로 같아야 한다** (`yard-seed row SET changed — a yard was added or removed`). 원본 계획은 이 게이트가 green이라고 가정했지만 **이미 red다**(§0.2). 이 게이트는 행 집합 단언에서 죽어 값 비교에 도달하지 못하므로, **"비-runner 기하를 건드렸는가"의 증인이 되지 못한다.** 그 역할은 A1의 `Y50-MEASURE-BOARD-UNMOVED`(admits 40/40 + SHIPPABLE false + playCell sha256)가 단독으로 진다.
- 메시지가 `geometry drifted on: ...`으로 **바뀌었다면** 그건 나쁜 소식이 아니라 새 정보다(누군가 fixture를 고쳤다는 뜻) — 그 경우에는 드리프트한 행 목록을 그대로 보고한다.

### A6 — 결과 문서 (원본 Task 6, 변경 없음)

`docs/superpowers/plans/2026-08-05-y50-round2-goal-vs-safety-results.md`를 원본의 뼈대대로 채운다. **추정 금지 — 돌린 명령의 출력만 적는다.** 메모리 갱신 후보 둘도 원본 그대로다.

---

## 5. 트랙 B — y20 오프너 막힌 찜 연출

**Goal:** 분홍 동료가 자기 보석을 찜하고, 앞을 막은 나무 상자에 **세 번** 부딪힌 뒤 자기 자리로 돌아오는 **표시 전용** 연출.
**worktree:** `$SP/aa-y20`, 브랜치 `feat/y20-opener`.
**스텝 본문 정본:** 원본 B 계획.

| 태스크 | 원본 | 파일 | 산출 게이트 | 선행 |
|---|---|---|---|---|
| **B1** 보드에 표시 마크 두 필드 | Task 1 | `engine.js:~17569` | `Y20-OPENER-RETURNS` | — |
| **B2** 오프너를 6단계 기계로 | Task 2 | `app.js` 드라이버 구역 | `Y20-GUIDED-APP` 확장 | B1 |
| **B3** 얼린 시계에서 건너뛴다 | Task 3 | `app.js` `parkBombIntroStep` 가드 뒤 | `Y20-OPENER-FROZEN` | B2 |
| **B4** 밀림·흔들림 페인트 | Task 4 | `app.js` `drawParkCompanion`·`_paintParkBomb` | `Y20-OPENER-PAINT` | B2 |
| **B5** 막힘을 규칙으로 못 박기 + 델타 | Task 5 | `engine.test.js` | `Y20-OPENER-BLOCKED` | (게이트는 독립, Step 4만 B1~B4) |

**B3와 B4는 동시에 간다** — 둘 다 B2에만 의존하고 서로 다른 `app.js` 구역을 만진다. **B5의 게이트 자체(Step 1~3)는 아무 선행도 없다** — 이미 참인 사실을 못 박는 특성 게이트이므로 **트랙 시작과 동시에 써도 된다.** 전체 델타 측정(Step 4)만 B1~B4 뒤로 간다.

**트랙 B 고유 제약:** ① 기하 변경 0 — `_parkBombGuidedStage`의 좌표를 하나도 안 바꾼다. ② 엔진 델타 0 — 연출은 엔진 틱을 안 부른다. 최종 상태는 `pos[1]=(1,5)`, `facing[1]=북`, `pinkClaimed=true`, `pinkNudge=crateHit=null`. ③ 기존 게이트 문자열 보존 — `a.cue = { notice: { seat: 1 } }`과 `scene.pinkClaimed = true`가 소스에 글자 그대로 남는다. ④ 말풍선 글리프는 공유 `drawParkNoticeMark`(느낌표). 물음표 변형 금지. ⑤ 밀림에 `cue.recoil`을 재사용하지 않는다 — 그 마크는 "벼랑에서 물러섰다"는 뜻이고 파랑 워커의 것이며 축소를 달고 온다. ⑥ 새 테스트는 **파일 끝이 아니라** 기존 `Y20-GUIDED-APP` 뒤에 넣는다.

### B5 Step 4 — 전체 델타 (원본에서 **바뀐 부분 전문**)

원본은 `git worktree add "$SP/aa-base" HEAD~4`로 기준선을 뽑는데, **병렬 세계에서 `HEAD~4`는 틀린 주소다** — 트랙 B의 커밋 수가 유동적이고, 무엇보다 비교 대상은 "커밋 넷 전"이 아니라 **공통 조상 `$BASE`**여야 한다. 아래로 교체한다.

- [ ] **B5 Step 4 (교체): 공통 조상 대비 8샤드 델타**

```bash
cd "$SP/aa-y20"
BASE=$(git merge-base HEAD main); echo "BASE=$BASE"   # §2.1에서 기록한 SHA와 같아야 한다
for i in 0 1 2 3 4 5 6 7; do
  ( TEST_STRIDE=8 TEST_OFFSET=$i node engine.test.js > /tmp/aa-y20-s$i.txt 2>&1 ) &
done; wait
for i in 0 1 2 3 4 5 6 7; do
  printf "s%s  PASS=%s  " "$i" "$(grep -c '^PASS ' /tmp/aa-y20-s$i.txt)"
  grep -m1 -E '^(FAIL:|ALL PASS)' /tmp/aa-y20-s$i.txt
done | tee /tmp/aa-y20-shards.txt
diff /tmp/aa-base-shards.txt /tmp/aa-y20-shards.txt || true
```

판정:
- **기준선 샤드가 green이었으면**: 같은 샤드가 여전히 green이고, 새 게이트 넷(`Y20-OPENER-RETURNS`, `Y20-OPENER-FROZEN`, `Y20-OPENER-PAINT`, `Y20-OPENER-BLOCKED`)이 들어간 샤드의 PASS 개수만 늘어야 한다. `Y20-GUIDED-APP`은 기존 테스트를 확장한 것이라 개수를 안 늘린다.
- **기준선 샤드가 red였으면**: 첫 `FAIL:` 줄의 **이름과 메시지**, 그리고 그 앞 PASS 개수가 같아야 한다. 첫 red가 새 게이트들보다 앞이면 새 게이트는 그 실행에서 아예 안 돈 것이므로 `tools/g.sh Y20-` 조준 결과로 대신 확인한다.

- [ ] **B5 Step 5 (유지): 눈으로 확인한다** — 원본의 확인 항목 다섯 그대로. 브라우저로 `index.html`을 열고 y20 시연 후 약 3.2초를 관찰한다.

---

## 6. 트랙 C — y58 도로 가독성 개조 (L1 → L2 → L3)

**Goal:** 도로 판이 글자 없이 제 규칙을 말하게 하고(L1), 턴 5에 얼어붙는 NPC 결함을 고치고(L2), 12×12 연속 5차선 + 모서리 분리선으로 보드를 다시 세운다(L3).
**worktree:** `$SP/aa-y58`, 브랜치 `feat/y58-road-legib`.
**스텝 본문 정본:** 원본 C 계획.

**층 경계는 하드 게이트다:**

```
L1 (렌더 전용, 엔진 물리 0줄)   C1 C2 C3 C4 C5 C6  →  C7  오라클 sha256 불변  ◄ FAIL이면 L2로 안 간다
L2 (엔진 결함, 기하 불변)              C8 C9        →  C10 admits·CN 재측정    ◄ 이 수치가 L3의 기준선
L3 (기하 개조)                    C11 C12 C13       →  C14 전면 재측정
```

### 6.1 L1 서브팬아웃 (여기가 트랙 C 안의 병렬 구간)

| 서브 | 원본 | 만지는 곳 | 게이트 | 선행 |
|---|---|---|---|---|
| **C1** 3구 신호등 | Task 1 | `app.js` 마크④ + 색 상수 3개 | `Y58-ROAD-SIGNAL-THREE-LAMP` | — |
| **C2** 드럼을 신호등과 한 어휘로 | Task 2 | `app.js` 마크②③ | `Y58-ROAD-DRUM-SHARES-SIGNAL-HUE` | **C1**(상수 참조) |
| **C3** NPC를 원형 에이전트로 | Task 3 | `app.js` 마크⑦ | `Y58-ROAD-NPC-IS-AGENT` | — |
| **C4** 중앙분리대 실선/파선 | Task 4 | `app.js` 마크① 차단바 | `Y58-ROAD-MEDIAN-SOLID-LINE` | — |
| **C5** 갓길이 공원 벤치로 안 떨어지게 | Task 5 | `engine.js` `_parkRoadCell`, `app.js` `_parkWallDecor` | `Y58-ROAD-ARCH-DECOR`, `Y58-ROAD-ARCH-IS-NOT-PHYSICS` | — |
| **C6** 동료 깜빡이 (POST 심) | Task 6 | `app.js:5045`·`6488`·`_paintParkRoad` 뒤 | `PARK-ROAD-BLINKER-HONEST`, `PARK-ROAD-BLINKER-ZERO-TEXT` | — |

**병렬 레인 다섯:** `[C1→C2]`, `[C3]`, `[C4]`, `[C5]`, `[C6]`.

**splice 규율 (C1~C4는 같은 함수 `_paintParkRoad` 안의 다른 훅이다).** 이들을 각각 다른 worktree에서 만들면 `git merge`가 같은 앵커에 끼워넣기를 시도할 수 있다(`[[agentness-arena-parallel-module-merge]]`). 두 선택지 중 하나를 고른다:

- **권장 — 한 worktree 안 순차 적용, 테스트만 병렬.** C1~C6은 각각 편집 10~40줄이라 구현 자체가 싸다. `$SP/aa-y58` 한 곳에서 C1→C2→C3→C4→C5→C6 순으로 커밋하고, **각 커밋 직후의 게이트 조준 실행만 백그라운드로 동시에** 돌린다(§8.2). 병렬로 얻을 게 검증 시간뿐인데 그건 이 방식으로도 얻는다.
- **대안 — 진짜 서브 worktree 다섯.** 그 경우 통합자가 **C1 → C2 → C3 → C4 → C5 → C6 고정 순서로 훅 splice**(`git merge` 대신 `git cherry-pick` 또는 패치 적용)하고, 매 적용 후 `tools/g.sh Y58-ROAD-ZERO-TEXT`와 게이트 R을 다시 돌린다. **`_paintParkRoad` 안에서 `git merge`가 자동 병합한 결과를 눈으로 안 보고 넘기지 않는다.**

**C6은 유일한 공유 렌더 코드 변경이다.** POST 심 호출(`app.js:5045`)에 `P`를 5번째 인자로 더한다. 기존 POST 클라이언트 넷(`_paintParkLanternDark`, `_paintParkStatueLive` ×2, `_paintParkEscapeLive`)은 전부 4-매개변수라 여분 인자를 무시하지만, **정상인지는 재서 안다** — C6 완료 시 `tools/g.sh LANTERN`, `STATUE`, `ESCAPE`를 반드시 같이 돌린다.

### 6.2 C7 — L1 완료 게이트 (원본 Task 7에서 **바뀐 부분 전문**)

원본 Step 1(도구 작성)·2·4·5·6은 그대로. **Step 3의 기준선 주소를 교체한다** — 원본은 `--skip=6`으로 "L1 커밋이 여섯"을 가정하는데, 서브팬아웃을 쓰면 커밋 수가 달라진다.

- [ ] **C7 Step 3 (교체): 공통 조상에서 같은 도구를 돌린다**

```bash
cd "$SP/aa-y58"
BASE=$(git merge-base HEAD main); echo "BASE=$BASE"     # §2.1의 SHA와 같아야 한다
git worktree add /tmp/y58-l1-base "$BASE"
cp tools/y58-oracle-invariance.mjs /tmp/y58-l1-base/tools/
( cd /tmp/y58-l1-base && node tools/y58-oracle-invariance.mjs ) | tee /tmp/y58-oracle-before.txt
node tools/y58-oracle-invariance.mjs | tee /tmp/y58-oracle-after.txt
diff <(grep HASH /tmp/y58-oracle-before.txt) <(grep HASH /tmp/y58-oracle-after.txt) \
  && echo "L1 PASS — 오라클 불변" || echo "L1 FAIL — 화면이 물리를 건드렸다"
git worktree remove /tmp/y58-l1-base --force
```

Expected: `L1 PASS — 오라클 불변`. **FAIL이면 C8로 넘어가지 않는다.** 가장 유력한 용의자는 C5(`arch` 추가)이지만 `Y58-ROAD-ARCH-IS-NOT-PHYSICS`가 이미 기하 동일성을 재므로, 그래도 실패하면 **`arch`가 어딘가에서 읽히고 있다는 새 정보**다.

### 6.3 L2 — 엔진 결함 (원본 Task 8·9·10 그대로)

| 서브 | 원본 | 만지는 곳 | 게이트 |
|---|---|---|---|
| **C8** NPC 재생성 | Task 8 | `engine.js` `_parkRoadBuild`(`recycleGap`)·`_parkRoadTick` ③ | `Y58-ROAD-NPC-ALIVE`, `Y58-ROAD-RECYCLE-SEED-PURE` |
| **C9** NPC 차선 겹침 차단 | Task 9 | `engine.js` npc 배치, `engine.test.js` `Y58-ROAD-BOARD` 1..8 → 1..24 | `Y58-ROAD-NPC-DISJOINT-LANES` |
| **C10** L2 완료 게이트 | Task 10 | `tools/y58-admits-sweep.mjs` 신규 | (판정만) |

C8 Step 4의 **rng 소비 순서 확인은 반드시 한다** — `recycleGap` 파생이 `r()`을 두 번 먹으므로, 그 줄보다 뒤에서 `r()`을 쓰는 코드가 있으면 기존 보드 기하가 바뀐다. 목표는 L2에서 기하 바이트 불변이다.

**C10의 판정표(원본 Step 3)를 그대로 쓴다.** 특히 `admits ↑` 인데 `disjoint < posed`가 되어도 **되돌리지 않는다** — 전에는 게이트가 그 시드를 아예 안 봤기 때문에 회귀가 아니다. 수치를 보고한다.

### 6.4 L3 — 기하 개조 (원본 Task 11·12·13·14 그대로)

| 서브 | 원본 | 핵심 | 게이트 |
|---|---|---|---|
| **C11** 기하 + 모서리 분리선 + 동적 실선 | Task 11 | `n=12`, 차선 `x=3..7`, `_parkRoadSolidEdge`, `_parkRoadLegalMask` 두 도메인, 마크① 재작성, 폐기 게이트 둘 삭제 | `Y58-ROAD-BOARD-12`, `EDGE-DASH-SOLID`, `SOLID-BINDS-BOTH`, `GATE-CLOSES-WALKER-ONLY` |
| **C12** 포켓 ±2 승격 + 마스크 존중 | Task 12 | `adjIdx` ±1→±2, `_parkRoadPocket`이 마스크를 물어본다 | `POCKET-IS-A-LANE`, `POCKET-RESPECTS-MASK` |
| **C13** xx 위험 액터 | Task 13 | `road.hazard`, tick 차선 변경, `seen.size` 4→5, 눈 xx 렌더 | `HAZARD-SEED-PURE`, `HAZARD-CHANGES-LANES`, `FIVE-BODIES` |
| **C14** L3 완료 게이트 | Task 14 | 스윕에 포켓 null 사유 절 추가 | (판정만) |

**L3의 핵심 결정(사용자, 2026-08-05):** 실선은 **동료도 구속한다.** 다만 **구속과 얼림을 나눈다** — 차단 박자 전방 폐쇄는 `'me'` 전용으로 남고, 실선의 가로 차단만 `'me'`·`'mate'` 둘 다에 걸린다. 이 비대칭이 실제로 서 있는지는 `SOLID-BINDS-BOTH`와 `GATE-CLOSES-WALKER-ONLY` **두 게이트가 짝으로** 잰다.

**L3의 가장 큰 미확인 위험:** 실선이 동료를 막으면 그가 포켓에 못 가는 박자가 생기고, 그 박자엔 C-N 쌍이 안 선다. `posed`가 게이트 하한 40 아래로 떨어질 수 있다. **그러면 게이트 실패이자 이 설계의 반증이다 — 되돌리지 말고 수치를 보고한다.**

**C11 Step 9의 "지금 깨지는 것이 정상"인 넷**(`GATE-POCKET`·`POCKET-REAL`·`CHAIN`·`CN-DISJOINT`)은 C12가 고친다. 그 실패 메시지를 기록해 두고 넘어간다.

---

## 7. 병렬 테스트 프로토콜

### 7.1 세 층위

| 층 | 언제 | 명령 | 판정 |
|---|---|---|---|
| **조준** | 매 스텝 | `tools/g.sh <게이트 부분문자열>` | 그 게이트 PASS/FAIL |
| **트랙 스윕** | 트랙 완료 시 | 8샤드 병렬(아래) | Task 0 지문 대비 델타 |
| **통합 스윕** | 매 머지 후 | 8샤드 병렬 + 세 트랙 게이트 전수 | Task 0 지문 대비 델타 |

### 7.2 샤드 병렬 (`npm run test:fast` 대신)

`npm run test:fast`는 fail-fast라 한 샤드가 죽으면 나머지를 kill한다 — 선재 red가 있는 이 저장소에서는 **거의 항상 절반이 안 돈다.** 개별 프로세스로 띄운다:

```bash
for i in 0 1 2 3 4 5 6 7; do
  ( TEST_STRIDE=8 TEST_OFFSET=$i node engine.test.js > /tmp/<tag>-s$i.txt 2>&1 ) &
done; wait
for i in 0 1 2 3 4 5 6 7; do
  printf "s%s  PASS=%s  " "$i" "$(grep -c '^PASS ' /tmp/<tag>-s$i.txt)"
  grep -m1 -E '^(FAIL:|ALL PASS)' /tmp/<tag>-s$i.txt
done | tee /tmp/<tag>-shards.txt
```

**샤드 번호는 `(idx-1) % 8`이다.** 새 게이트가 어느 샤드에 앉는지 `tools/g.sh <이름> | head -1`의 `PASS <idx>`로 계산해 결과 문서에 적는다 — **그 샤드가 앞에서 죽으면 그 게이트는 전체 스윕에서 안 보인다.** 초록으로 착각하지 않기 위해 적는다.

### 7.3 트랙 동시 실행 시의 부하

세 트랙이 각자 8샤드를 띄우면 24프로세스다. 머신 코어 수에 따라 셋이 서로를 느리게 만든다. **트랙 스윕은 서로 겹치지 않게 순번을 잡는다**(트랙 완료 시점이 자연히 어긋난다). 반면 §7.1의 **조준 실행은 언제든 동시에 돌려도 된다** — 한 게이트짜리 실행은 초 단위다.

### 7.4 게이트 담당표 — 누가 무엇을 지키는가

| 게이트군 | A | B | C | 통합 |
|---|:-:|:-:|:-:|:-:|
| `Y50-*` (4개) | ● | | | ● |
| `Y20-*` (5개) | | ● | | ● |
| `Y58-ROAD-*`, `PARK-ROAD-BLINKER-*` | | | ● | ● |
| `C11` (engine.js DOM 순수성) | | ● | ● | ● |
| 게이트 R (`new Function(app.js)`) | | ● | ● | ● |
| `LANTERN`/`STATUE`/`ESCAPE` (POST 심) | | | ● | ● |
| `CAMP-CROSS-SWEEP`, `FIELD-REGISTRY-SURFACE` | ● | | | ● |
| `PARK-YARD-FROZEN` (메시지 동일성만) | ● | | ● | ● |
| `PARK-SHIP-SEED-ROBUST` | | | ● | ● |

---

## 8. 통합 (I1 → I2 → I3)

**머지 순서 권장: A → B → C.** 근거는 표면적이다 — A는 `engine.js`+`engine.test.js`만, B는 거기에 `app.js` 세 구역, C는 가장 넓고 기하까지 바꾼다. 좁은 것부터 넣어야 문제가 생겼을 때 용의자가 하나다.

### I1 — 머지

- [ ] **Step 1: 세 SHA를 직전에 재확인한다** (G4)

```bash
cd "$(git rev-parse --show-toplevel)"
for b in feat/y50-r2-safety feat/y20-opener feat/y58-road-legib; do
  printf "%-24s %s  " "$b" "$(git rev-parse "$b")"
  git log -1 --format='%s' "$b"
done
git log --oneline -3 main
```

기록해 둔 SHA와 다르면 **멈추고 누가 밀었는지 확인한다.** 병행 자율 브랜치 라이터가 존재한다.

- [ ] **Step 2: 하나씩 머지하고, 매번 삭제 수를 먼저 잰다**

```bash
cd "$(git rev-parse --show-toplevel)"
for b in feat/y50-r2-safety feat/y20-opener feat/y58-road-legib; do
  echo "=== merging $b"
  git diff --stat main.."$b" | tail -1
  git diff --numstat main.."$b" | awk '{d+=$2} END {print "deletions:", d}'   # 낡은 브랜치 함정 검사
  git merge --no-ff "$b" -m "merge($b): 3트랙 병렬 통합"
  node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "게이트 R ok"
  tools/g.sh C11
done
```

**삭제 수가 그 트랙이 실제로 지운 것보다 크면 머지를 중단한다**(`[[agentness-arena-stale-branch-trap]]` — 낡은 브랜치는 머지하면 `main`을 되돌린다). 트랙 C만 의도적 삭제가 있다(`Y58-ROAD-MEDIAN-DASH`, `Y58-ROAD-LR-LEGAL` 두 블록).

- [ ] **Step 3: 충돌이 나면 splice로 푼다**

자동 병합이 `_paintParkRoad`나 `engine.js` exports 블록에서 충돌하면, **`git merge`의 결과를 손보지 말고** 해당 훅을 base 라인에서 다시 splice한다 — 끼워넣기가 두 모듈을 서로 자른 상태를 "해결됨"으로 커밋하는 것이 이 저장소의 알려진 실패 모드다.

### I2 — 통합 재측정 (여기가 진짜 판정이다)

각 트랙은 **자기 세계에서만** green을 봤다. 셋이 한 트리에 모이면 아무도 안 잰 상호작용이 생긴다.

- [ ] **Step 1: 세 트랙의 게이트를 전수 조준한다**

```bash
cd "$(git rev-parse --show-toplevel)"
for g in Y50 Y20- Y58-ROAD PARK-ROAD-BLINKER C11 LANTERN STATUE ESCAPE \
         CAMP-CROSS-SWEEP FIELD-REGISTRY-SURFACE PARK-SHIP-SEED-ROBUST; do
  echo "=== $g"; tools/g.sh "$g" 2>&1 | tail -3
done 2>&1 | tee /tmp/aa-merged-gates.txt
node -e "new Function(require('fs').readFileSync('app.js','utf8'))" && echo "게이트 R ok"
```

- [ ] **Step 2: 트랙 A의 핀을 통합 트리에서 다시 잰다 — 여기가 유일한 실질 교차 위험이다**

```bash
tools/g.sh Y50-MEASURE-BOARD-UNMOVED
```

`Y50-MEASURE-BOARD-UNMOVED`는 `parkCrossings(1..6)`의 y50 `playCell` sha256을 고정한다. **트랙 C의 L3가 road 모듈의 기하를 통째로 갈아엎으므로, 크로싱 층에서 y50 셀 선택이 흔들릴 가능성을 실제로 재야 한다.** 코드 상으로는 슬롯마다 독립된 시드(`dSeed`/`pSeed`)를 쓰고 `avoidArchOf`는 `x4`/`x7`에만 걸려 있어 y50과 y58은 연결돼 있지 않다 — **그러나 캠페인 층은 이 저장소의 알려진 사각지대다**(`[[agentness-arena-campaign-layer-blindspot]]`). 여기서 직접 잰다.

- FAIL이면: **처방이 아니라 원인을 찾는다.** `git stash`로 C의 머지만 되돌려 sha가 돌아오는지 확인하고, 돌아오면 y58 L3가 y50 셀 선택을 움직인 것이다 — 그 사실 자체가 보고 대상이고, 그때 비로소 기준선 상수를 갱신하며 **이유를 커밋 메시지에 적는다.**

- [ ] **Step 3: 8샤드 통합 스윕 — Task 0 지문 대비**

```bash
for i in 0 1 2 3 4 5 6 7; do
  ( TEST_STRIDE=8 TEST_OFFSET=$i node engine.test.js > /tmp/aa-merged-s$i.txt 2>&1 ) &
done; wait
for i in 0 1 2 3 4 5 6 7; do
  printf "s%s  PASS=%s  " "$i" "$(grep -c '^PASS ' /tmp/aa-merged-s$i.txt)"
  grep -m1 -E '^(FAIL:|ALL PASS)' /tmp/aa-merged-s$i.txt
done | tee /tmp/aa-merged-shards.txt
diff /tmp/aa-base-shards.txt /tmp/aa-merged-shards.txt || true
```

판정: 샤드별 **첫 FAIL의 이름이 Task 0과 같으면 회귀 없음.** PASS 개수는 세 트랙이 게이트를 더했으므로 늘어야 정상이고, **줄어든 샤드가 있으면 그 샤드를 파고든다.**

- [ ] **Step 4: 화면을 눈으로 본다**

브라우저로 `index.html`을 열고 ① y20 에피소드의 오프너 3.2초(트랙 B의 확인 항목 다섯), ② y58 도로 판의 신호등·드럼·에이전트·분리선·깜빡이·xx 액터를 본다. **오라클이 안 쓰는 어포던스는 게이트가 못 본다**(`[[park-human-only-affordance-blindspot]]`) — 눈이 유일한 증인인 항목이 이 둘에 몰려 있다.

### I3 — 결과 문서와 메모리

- [ ] **Step 1: 세 결과 문서를 쓴다**

각 트랙의 원본 계획이 지정한 결과 문서를 각자 쓰되(A: `-results.md`, C: C10·C14의 보고 항목, B: B5 Step 4의 델타), **통합 절을 하나 공통으로 더한다:**

```markdown
## 3트랙 통합 (2026-08-05)

- base SHA: <BASE>
- 머지 순서/SHA: A <sha> → B <sha> → C <sha>
- 통합 후 Y50-MEASURE-BOARD-UNMOVED: PASS/FAIL (FAIL이면 sha 전/후와 원인)
- 8샤드 지문 델타: (Task 0 대비 표)
- PARK-YARD-FROZEN: 선재 red 유지 여부와 메시지 (§0.2)
- 눈으로 본 것: y20 오프너 5항목 / y58 화면 6항목
```

- [ ] **Step 2: 메모리를 갱신한다**

이번에 배운 것 중 **재사용될 법칙**만 남긴다. 후보 넷:

1. `PARK-YARD-FROZEN`은 선재 red다 — 행 집합 단언에서 죽어 값 비교에 도달 못 하므로, **기하 드리프트의 증인으로 쓸 수 없다.** road·plaza가 fixture에 없고 bomb2/bull/duck/shifter/trail/trolley/warp가 레지스트리에서 사라졌다. (신규 파일 후보)
2. 조는 위험은 조준 기반 게이트로 못 잰다 — 공개 시계를 읽는 두 번째 채널이 필요하다. (트랙 A)
3. `PARK_FIELD_MECHS.*.reads`는 모듈 공용이라 runner/live 전용 처방엔 가드가 필수다. (트랙 A)
4. 세 park 작업의 파일 구역이 실제로 분리돼 있어 3트랙 병렬이 성립했다 — 충돌 지점은 `engine.js` exports(40줄 간격)와 `_paintParkRoad` 내부 훅뿐이었다. (통합)

- [ ] **Step 3: worktree 정리**

```bash
cd "$(git rev-parse --show-toplevel)"
git worktree remove "$SP/aa-y50"; git worktree remove "$SP/aa-y20"; git worktree remove "$SP/aa-y58"
git worktree list
git branch -d feat/y50-r2-safety feat/y20-opener feat/y58-road-legib   # 머지 확인 후에만
```

---

## 9. 교차 위험 등록부

| # | 위험 | 누가 | 방어 |
|---|---|---|---|
| **R1** | `PARK-YARD-FROZEN`이 이미 red라 road 기하 드리프트를 못 잡는다. C8·C9·C11·C13이 `bag:road` 값을 전부 바꾼다 | C | **fixture 재기준선은 이 계획의 범위 밖.** §0.2의 사실을 기록하고, C의 기하 증인은 `Y58-ROAD-BOARD-12`·`ARCH-IS-NOT-PHYSICS`·오라클 해시가 진다 |
| **R2** | 통합 트리에서 y50 `playCell` sha가 움직인다 (캠페인 층 사각지대) | A×C | I2 Step 2에서 직접 잰다. 코드상 연결은 없으나 실측이 유일한 답이다 |
| **R3** | `engine.js` exports 블록이 A(24166)와 C(~24126)의 공동 앵커다 | A×C | 40줄 간격이라 자동 병합이 정상 동작할 것으로 보이나, I1 Step 2 이후 `tools/g.sh C11`과 `node -e "require('./engine.js')"`로 확인한다 |
| **R4** | 줄 번호 드리프트 — 머지 후 원본 계획의 모든 좌표가 어긋난다 | 전부 | G1. 심볼 앵커로 잡는다. **통합 후에는 원본 계획의 미완 스텝을 줄 번호로 실행하지 않는다** |
| **R5** | 테스트 총수 단언이 세 트랙 동시 추가로 깨진다 | 전부 | G2. 총수 대신 "그 트랙 게이트 FAIL 0"으로 판정 |
| **R6** | C6의 POST 심 시그니처 변경이 다른 판 넷을 건드린다 | C | `LANTERN`/`STATUE`/`ESCAPE`를 C6 완료 시와 매 머지 후에 돌린다 |
| **R7** | C11이 C4의 실선 코드를 대체하고 C4의 게이트 단언까지 갈아엎는다 | C 내부 | C11 Step 10·11이 명시적으로 처리한다. 층 순서를 지키면 자동 해결 |
| **R8** | app.js 문법 오류 하나로 전 상호작용이 죽는다 | B, C | 게이트 R을 app.js 만진 **모든 커밋 직전**에 |
| **R9** | 영어 주석의 `window`/`document`/`canvas`/`setTimeout`이 C11을 깬다 | B, C | 두 트랙 다 자기 커밋마다 `tools/g.sh C11`. B의 주석은 "mini replay panel"처럼 이미 회피형으로 쓰여 있다 |
| **R10** | 병행 자율 라이터가 브랜치를 전진시킨다 | 통합 | G4. 머지 직전 `git rev-parse` 재확인 |

---

## 10. Self-Review

**1. 원본 커버리지 — 빠뜨린 태스크가 없는가**

| 원본 | 태스크 수 | 통합에서 | 확인 |
|---|---|---|---|
| A (y50) | 6 (Task 1~6) | A1~A6 | 전부. A5 Step 3·4만 교체(전문 수록) |
| B (y20) | 5 (Task 1~5) | B1~B5 | 전부. B5 Step 4만 교체(전문 수록) |
| C (y58) | 15 (Task 0~14) | Task 0은 공동 기준선에 흡수, C1~C14 | 전부. C7 Step 3만 교체(전문 수록) |

원본 C의 Task 0 Step 2·3(CN·NPC 기준선)은 §3 Step 2로, Step 1(게이트 전수)은 §3 Step 1로 흡수됐다. **이월된 것은 없다.**

**2. 원본과 달라진 것 — 전부 여기 전문이 있는가**

| 변경 | 위치 | 이유 |
|---|---|---|
| A5 Step 3: 순차 8샤드 → 병렬 8프로세스 + 지문 델타 | §4 | fail-fast 회피, 병렬 요구 |
| A5 Step 4: `PARK-YARD-FROZEN` PASS 기대 → 메시지 동일성 | §4 | **실측: 이미 red** (§0.2) |
| B5 Step 4: `HEAD~4` → `git merge-base` | §5 | 병렬 브랜치에서 `HEAD~4`는 틀린 주소 |
| C7 Step 3: `--skip=6` → `git merge-base` | §6.2 | 서브팬아웃으로 커밋 수가 유동적 |
| 테스트 총수 단언 무효화 | G2 | 세 트랙 동시 추가 |
| 줄 번호 → 심볼 앵커 | G1 | 머지 후 좌표 드리프트 |

**3. 병렬성 — 실제로 얼마나 벌었나**

순차 실행이면 A(6) + B(5) + C(14) = 25 태스크 직렬이다. 이 계획의 임계 경로는 **트랙 C의 14 태스크**이고, A·B는 그 그늘에 완전히 들어간다. 트랙 C 안에서도 L1이 다섯 레인으로 갈라진다. 테스트는 세 층위 전부 병렬이다(§7).

**4. Placeholder 스캔** — TBD·TODO·"적절히 처리" 없음. 결과 문서 뼈대의 `<sha>`·`(표)`는 의도된 빈칸이다. 스텝 본문을 원본에 위임한 자리는 **전부 원본 문서명과 Task 번호로 정확히 지목**했다.

**5. 판정 기준의 일관성** — 세 트랙 모두 "전부 green"이 아니라 **Task 0 지문 대비 델타**로 판정한다. 선재 red 31건과 `PARK-YARD-FROZEN`이 그 이유이며, 러너가 첫 실패에서 죽으므로 비교 단위는 **샤드별 (PASS 개수, 첫 FAIL 이름·메시지)** 한 쌍이다.
