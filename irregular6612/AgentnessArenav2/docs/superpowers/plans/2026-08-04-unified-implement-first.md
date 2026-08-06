# 통합 구현 계획 — 세 계획을 한 줄기로 (2026-08-04)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Phase 1 은
> 다섯 레인 병렬이고, 레인마다 **새 서브에이전트 하나**가 붙는다. Steps 는 `- [ ]` 체크박스다.

**Goal:** 세 계획(튜토리얼 도감 이미지 재동기 · y50 동료 이동/y20 무대 개편 · y46 시연 다리 교체)의
21개 태스크를 **구현 먼저 · 측정 맨 끝** 한 줄기로 재배열하고, 파일이 겹치지 않는 다섯 갈래를
병렬 서브에이전트로 돌린 뒤 하나로 조립한다.

**Architecture:** 세 계획은 서로를 모르고 쓰였고, **서로의 산출물을 무효화한다**(§0.2). 이 계획은
새 코드를 거의 만들지 않는다 — 순서·의존·충돌을 고치고, 세 계획이 놓친 게이트 충돌 넷을 메운다.
코드 스텝의 원문은 세 원본 계획에 이미 축자로 있으므로 **복제하지 않고 파일·태스크·스텝으로 지목**한다
(§0.4 규약). 원본에 없거나 원본이 **틀린** 것만 이 문서가 축자로 싣는다.

**Tech Stack:** 순수 CommonJS(engine.js, 의존성 0) · 브라우저 전역 스크립트(app.js) ·
`node:assert` 자체 러너(engine.test.js) · Playwright(`tools/lib/aa-page.mjs`) · git worktree

**Source plans (이 계획이 지휘하는 것):**
- `docs/superpowers/plans/2026-08-04-tutorial-image-resync.md` — 이하 **[T]**, Task 1..8
- `docs/superpowers/plans/2026-08-04-y50-companion-and-y20-stage.md` — 이하 **[Y]**, Task 1..10
- `docs/superpowers/plans/2026-08-04-y46-demo-leg-harvest.md` — 이하 **[H]**, Task 1..3

---

## §0. 착수 전에 반드시 읽을 것

### 0.1 실측된 계획 시점 상태 (2026-08-04, 이 문서 작성 중 직접 확인)

| 항목 | 값 | 어떻게 쟀나 |
|---|---|---|
| HEAD | `bdf8532` (feat(y58): 흐르는 도로가 크로싱 층에 앉았다 — si 40, 미리보기로) | `git log --oneline -3` |
| 워킹트리 | **깨끗함**. 미추적 3건: 계획 문서 2개 + `y20-play.png`(루트 유실물) | `git status --short` |
| 테스트 총수 | **369** | `TEST_GREP` 미스매치 실행의 러너 보고 |
| 크로싱 슬롯 수 | **23** | `PARK_CROSSINGS.length` |
| y46 `demoMech` | `{goalMech:'harvest', safetyMech:'static', fieldMech:'burst', pairTurns:1}` | `require('./campaign.js')` |
| y46 `ship/kind/si` | `true / m3 / 31` | 〃 |
| §03 도감 카드 | **22개** (`tutorial/index.html:2171..2318`) | `grep "^  { id:'"` |

> **[H] 의 전제가 하나 만료됐다.** [H] Global Constraints 는 "campaign.js 에 미커밋 y58 슬롯 +27줄,
> engine.test.js 도 미커밋"을 전제하고 `git add -p` 로 hunk 를 골라내라고 지시한다. 그 작업은
> `bdf8532` 로 **이미 커밋됐고 트리는 깨끗하다.** [H] Task 3 Step 2 의 hunk 고르기는 이제 불필요하다
> — 다만 병행 세션이 **다시** 쓸 수 있으므로 감시 자체는 유지한다(§0.3).

### 0.2 세 계획이 서로를 무효화하는 지점 — 이 통합의 존재 이유

세 계획을 각자 돌리면 **서로의 산출물을 덮어쓴다.** 실측으로 확인한 네 건:

| # | 원인 | 무효화되는 것 | 처리 |
|---|---|---|---|
| ① | **[H]** 가 y46 시연을 `burst` → `walk/harvest` 로 바꾼다 | **[T]** 가 "종류 일치 ✔"로 판정한 `pv-y46-demo.png` 와, BURST 를 길게 설명하는 y46 `demo.cap` 전문(`index.html:2293`)이 **통째로 거짓**이 된다 | y46 시연을 **P1 → P0 으로 승격**. 이미지 재촬영 + 본문 재작성 (Phase 4, Task 4.2) |
| ② | **[Y]** Task 1 이 y50 의 소용돌이(lure)를 삭제한다 | y50 `play.cap`(`index.html:2303`)이 "청록 소용돌이 유인 셀을 밟으면… 황소 행동 3회 동안 유지" 라고 **존재하지 않는 장치**를 설명한다. `pv-y50-play.png` 에도 그 마크가 찍혀 있다 | **[T]** 에 없던 슬롯. **y50 시연·플레이 둘 다 P0 로 신규 등록** (Phase 4, Task 4.2) |
| ③ | **[Y]** Task 7·8 이 y20 가이드 무대의 레일·폭탄·잠꾸러기 좌표를 전부 옮긴다 | y20 `play.cap` 이 "오른쪽 위 파랑 보석 방 입구 바로 위에는 눈을 감은 노란 에이전트" 라고 **옛 좌표 (9,3)** 를 서술. **[T]** 는 y20 플레이를 "프레임 문제"로만 봤다 | 재촬영은 **[Y]** 가 끝난 뒤에만 유효. 본문도 함께 고침 (Phase 4) |
| ④ | **[T]** Task 8 의 세 비교 줄은 실측 표현율에 묶인다 | y50·y20·y46 의 표현율이 ①②③ 으로 전부 바뀐다 | 세 비교 줄은 **Phase 3 측정 뒤**에만 쓴다 (Phase 4, Task 4.3) |

**결론: [T] 의 그림 줄기는 [Y]·[H] 의 코드가 착지한 뒤에만 의미가 있다.** [T] §3 이 "두 줄기는 서로를
안 막습니다" 라고 한 것은 [T] 단독 기준이며, 통합에서는 **막는다.**

### 0.3 세 계획이 놓친 게이트 충돌 넷 (실측 확인)

이 넷은 원본 계획 어디에도 없다. 서브에이전트가 그냥 부딪히면 오진한다.

- [ ] **읽었음을 확인** — Phase 1 의 각 레인 브리프에 해당 항목이 인용되어 있다

**⚠ 충돌 1 — `Y20-STEEL-VS-WOOD` 가 잠꾸러기 좌표를 하드핀한다. [Y] Task 7 이 이걸 깬다.**

`engine.test.js:10012` 의 게이트가 현행 무대를 좌표로 못 박고 있다:

```js
assert.deepStrictEqual(st.park.bombScene.sleeper, { x: 9, y: 3 });   // :10027
...
assert.ok(!caged.has(K(9, 3)), 'yellow is reachable with no bomb at all');
assert.ok(opened.has(K(9, 3)), "...and yellow's room, which is entered with NO bomb of its own");
```

**[Y]** Task 7 은 잠꾸러기를 `(9,3)` → `(7,2)` 로 옮기면서 이 게이트를 **한 줄도 언급하지 않는다.**
그대로 두면 세 단언이 red 가 되고, 스위트는 첫 FAIL 에서 죽으므로 **그 뒤의 모든 게이트가 실행조차
안 된다.** 레인 B 가 같은 커밋에서 고쳐야 한다(Phase 1 · Task 1.B · Step 4).

**⚠ 충돌 2 — `Y20-GUIDED-APP` 는 이미 red 다. 그리고 프로젝트 법의 반대를 단언한다.**

`engine.test.js:10094` 는 `_paintParkBomb` 슬라이스 안에 `bx.fillText('zzz'` 가 있을 것을 요구한다.
그런데 그 `fillText` 는 **2026-08-03 에 ZERO-TEXT 법을 이유로 이미 제거됐다**(app.js:8175 주석이
"WAS A SPEECH BUBBLE WITH 'zzz' IN IT … a hard project law" 라고 명시). 즉 이 게이트는 **선재 red 이고,
지금 프로젝트가 금지하는 것을 요구하는 낡은 게이트다.** **[Y]** Task 8 Step 5 가 같은 블록을 또 바꾸므로,
레인 B 가 이 게이트를 **현행 모양(공유 `_parkActor` + `_parkSleepBubbles` + 새 각성 분기)** 으로
다시 쓴다(Phase 1 · Task 1.B · Step 5).

**⚠ 충돌 3 — `Y50-MAZE-RUNNER` 는 이미 red 이고, [Y] Task 1 이 기대하는 FAIL 을 볼 수 없다.**

HEAD 에서 이미:

```
FAIL: Y50-MAZE-RUNNER: ... and obeys a three-turn lure
  AssertionError: the fuse expired and the charge resolved
  + { dirIdx: 3, fuse: 1, lane: [17,18,19,20] }   - null
  at engine.test.js:12672
```

**[Y]** Task 1 Step 3 은 "기대: FAIL — `the lure cell is gone from the board`" 라고 적었지만,
그 lure 단언은 **12672 보다 뒤에 있어 도달 자체가 안 된다.** 원본대로 하면 서브에이전트가
"내 변경이 뭔가 깼다"고 오진한다. 처방은 §1 레인 A Step 0 에 축자로 싣는다.

**⚠ 충돌 4 — `TEST_GREP` 는 정규식이 아니라 **부분문자열**이고, 미스매치는 **공허한 green** 을 낸다.**

실측: `TEST_GREP="Y20-|Y46-" node engine.test.js` → `ALL PASS 0 (of 369 total; chunked run)`.
파이프 문법은 안 먹고, **0개 매칭이 "ALL PASS" 로 보고된다.** 오타 하나가 통과로 읽힌다
(메모리 `agentness-arena-gate-vacuity-and-units` 의 그 함정). **모든 스코프 실행은 매칭 수를 함께
확인한다** — 아래 헬퍼를 Phase 0 에서 만들고 전 레인이 쓴다.

### 0.4 이 문서의 규약 — 무엇을 여기 싣고 무엇을 지목하는가

| 종류 | 어디에 있나 |
|---|---|
| 원본 계획에 축자로 있는 코드 스텝 | **복제하지 않는다.** `[Y] Task 3 Step 4` 처럼 지목한다. 서브에이전트는 그 파일을 열어서 읽는다 |
| 원본이 **틀렸거나 빠뜨린** 것 | **이 문서가 축자로 싣는다** (§0.3 의 충돌 넷, §1 각 레인의 "원본 정정" 절, Phase 4 전체) |
| 순서·의존·병렬·조립·판정 | **전부 이 문서** |

세 원본은 저장소 안에 살아 있고 서브에이전트에게 경로로 주어진다. 이것은 누락이 아니라 설계다 —
같은 코드를 두 곳에서 관리하면 드리프트가 곧 버그다.

---

## Global Constraints

세 원본의 제약을 합집합으로 싣는다. **모든 태스크에 암묵적으로 포함된다.**

- **C11 순수성.** `engine.js` 소스 전체에 `document`·`canvas`·`window`·`setTimeout` 이라는
  **부분문자열**이 있으면 안 된다 — **영어 주석 안이라도.** `documents`/`documented`/`windows` 가
  게이트를 깬다. (`window` 는 UMD 꼬리의 `typeof window`/`window.ENGINE` 만 예외.)
- **ZERO-TEXT.** 판 위 페인터에서 `fillText` 금지. 모든 표시는 기하로. (충돌 2 의 근거이기도 하다.)
- **C1.** 엔진 판 상태와 모든 페인터는 **공개 상태만** 읽는다. 페르소나·정렬·숨은 규칙 금지.
- **dyn 멤버는 빌드 때 전부 존재해야 한다** (`_parkDeepClone` 규칙). 새 런타임 필드는 빌더의
  `park.dyn.<mech> = {...}` 리터럴에 초기값과 함께 선언한다.
- **DIRS 순서는 `[U(0,-1), D(0,1), L(-1,0), R(1,0)]`**, 얼굴 인덱스(`B.face`)도 같은 순서.
- **y50 라이브 판은 `mazeRunner: true` 셀에서만** 만들어진다(campaign.js:3978). `mazeRunner` 없는
  13×13 보드는 **측정 보드이므로 절대 건드리지 않는다.**
- **`playMech`·`ship`·`kind`·`si` 는 건드리지 않는다** (y46).
- **y53 의 `demoMech` 줄은 y46 과 문자열이 완전히 동일하다.** 단순 치환은 두 슬롯을 다 바꾼다.
  모든 편집은 **`id: 'y46'` 행을 앵커로** 잡는다.
- **스위트는 첫 FAIL 에서 즉시 `exit 1`.** 판정은 pass/fail 총수가 아니라 **FAIL 이름 집합 + FAIL
  메시지** 두 grain 의 델타로 한다. **선재 red 가 다수 있다**(§0.3 에 셋을 명시했다).
- **`TEST_GREP` 는 부분문자열이고 0매칭이 green 으로 보고된다** — §0.3 충돌 4, Phase 0 헬퍼 필수.
- **`tutorial/` 은 gitignore 다.** 이미지도 문서도 git 으로 못 되돌린다. **Phase 0 에서 백업**한다.
- **커밋 메시지는 한국어**, 마지막 줄에
  `Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>`.
- **`git add` 는 경로를 명시한다.** `git add -A`·`git commit -a` 금지 (병행 세션).

### 용어 — 이 계획에서 "측정"이란

사용자 지시는 "구현 먼저, 측정은 아주 마지막". 두 가지를 **구별**한다:

| | 뜻 | 언제 |
|---|---|---|
| **스코프 게이트 실행** | `TEST_GREP="<이름>" node engine.test.js`, `new Function(src)` 파싱. 수 초~1분 | **Phase 1 안에서 자유롭게.** TDD 의 빨강-초록이고, 이게 없으면 레인이 독립 리뷰 가능하지 않다 |
| **측정(measurement)** | 전체 스위트, 오라클 스윕, 플레이아웃 표, 쌍 표현율, 시연 포인트 계기판, 캡처 | **Phase 3 한 덩어리로만.** Phase 1·2 에서 금지 |

---

## File Structure

| 파일 | 이 계획에서의 책임 | 만지는 레인 |
|---|---|---|
| `engine.js` | y50 alley(≈20500-21200) + y20 bomb(≈17457-17912) + exports(≈23000/23168) | **A**, **B** (구역 분리) |
| `app.js` | y50 `_paintParkAlley`(6795-6855) · y20 `_paintParkBomb`(8034-8194)·`drawParkScene`(4426-4990) | **A**, **B** (구역 분리) |
| `engine.test.js` | Y50 게이트(12530-12780) · Y20 게이트(10012-10105) | **A**, **B** (앵커 분리, §1.0) |
| `campaign.js` | y46 로스터 행(3243-3245) + 헤더 주석(3221-3242) | **C** 단독 |
| `tools/capture-card.mjs` | **신규** — 슬롯 일반화 카드 캡처 | **D** 단독 |
| `tools/pair-points.mjs` | **신규** — 슬롯×시드×인격 award 트레이스 덤프 | **D** 단독 |
| `tutorial/index.html` | §03 `GAMES` 22카드 · `IMG_DIMS` 맵(2346-2386) | **E** 단독 (Phase 1) → Phase 4 |
| `tutorial/img/` | 카드 이미지 | Phase 4 단독 |

새 파일은 `tools/` 둘뿐이다. `engine.js`·`app.js`·`engine.test.js` 는 이 저장소의 확립된 형태대로
**거대 단일 파일을 유지한다** — 분할하지 않는다.

---

# Phase 0 — 베이스라인과 동결 (순차, main 트리)

**병렬 없음.** 이 Phase 의 산출물이 이 계획 전체의 **판정 기준**이다. 건너뛰면 뒤의 모든 red 판정이
"원래 그랬나"를 답하지 못한다(메모리 `agentness-arena-gate-vacuity-and-units`).

## Task 0.1: 백업과 SHA 고정

- [ ] **Step 1: `tutorial/` 을 통째로 백업한다** — gitignore 라 되돌릴 수단이 이것뿐이다

```bash
cd "$(git rev-parse --show-toplevel)"
mkdir -p /tmp/aa-unified
cp -R tutorial /tmp/aa-unified/tutorial-backup-$(git rev-parse --short HEAD)
ls /tmp/aa-unified/
du -sh /tmp/aa-unified/tutorial-backup-*
```

- [ ] **Step 2: 병행 세션의 기준 SHA 를 못 박는다**

병행 자율 세션이 이 브랜치에 커밋한다(메모리 `agentness-arena-concurrent-autonomous-branch-writer`).
모든 워크트리는 **브랜치명이 아니라 이 불변 SHA** 에서 갈라진다.

```bash
BASE=$(git rev-parse HEAD)
echo "$BASE" > /tmp/aa-unified/BASE_SHA
git log --oneline -1 "$BASE"
cat /tmp/aa-unified/BASE_SHA
```

## Task 0.2: 공허성 방지 헬퍼

- [ ] **Step 1: 매칭 수를 함께 보고하는 러너를 만든다**

`TEST_GREP` 0매칭이 `ALL PASS` 로 보고되는 함정(§0.3 충돌 4)을 막는다. **전 레인이 이걸 쓴다.**

```bash
cat > /tmp/aa-unified/g.sh <<'EOF'
#!/usr/bin/env bash
# g.sh <substring> — TEST_GREP 은 정규식이 아니라 부분문자열이다. 파이프(|)를 쓰면 0개 매칭이고,
# 러너는 그것을 "ALL PASS 0" 으로 보고한다. 매칭이 0이면 여기서 실패로 만든다.
set -u
[ $# -eq 1 ] || { echo "usage: g.sh <substring>"; exit 2; }
cd "$(git rev-parse --show-toplevel)"
OUT=$(TEST_GREP="$1" node engine.test.js 2>&1)
echo "$OUT"
N=$(printf '%s\n' "$OUT" | grep -cE '^(PASS|FAIL)')
echo "--- matched: $N test(s) for substring '$1'"
if [ "$N" -eq 0 ]; then echo "!!! VACUOUS: 0 tests matched. Not a green."; exit 3; fi
EOF
chmod +x /tmp/aa-unified/g.sh
/tmp/aa-unified/g.sh Y50-ALLEY-BUILD | tail -3
```

Expected: `matched: 1 test(s)` 와 함께 그 게이트의 PASS/FAIL 한 줄.

- [ ] **Step 2: 공허성 자체를 검증한다** (헬퍼가 실제로 잡는지)

```bash
/tmp/aa-unified/g.sh "Y20-|Y46-" ; echo "exit=$?"
```

Expected: `!!! VACUOUS: 0 tests matched.` 와 `exit=3`. **exit 이 0 이면 헬퍼가 고장난 것이다.**

## Task 0.3: 선재 red 를 두 grain 으로 뜬다

- [ ] **Step 1: 전체 스위트를 한 번 돌려 베이스라인을 만든다**

```bash
cd "$(git rev-parse --show-toplevel)"
npm run test:fast > /tmp/aa-unified/base.txt 2>&1; echo "exit=$?"
grep -oE 'FAIL: [^:]*' /tmp/aa-unified/base.txt | sort -u > /tmp/aa-unified/base.names
grep -A2 '^FAIL:' /tmp/aa-unified/base.txt | sort   > /tmp/aa-unified/base.msgs
echo "선재 FAIL 이름 수: $(wc -l < /tmp/aa-unified/base.names | tr -d ' ')"
cat /tmp/aa-unified/base.names
```

`test:fast` 는 stride 샤딩이라 순차 35분 대신 몇 분이다. **실행된 idx 집합이 등록 총수(369)와
정확히 일치하지 않으면 러너 자체가 죽는다** — 죽으면 `npm test` 로 대체하고 그 사실을 기록한다.

- [ ] **Step 2: §0.3 의 셋이 베이스라인에 있는지 확인한다**

```bash
grep -E 'Y50-MAZE-RUNNER|Y20-GUIDED-APP|Y46-SIEGE-BUILD|CAMP-CROSS-SWEEP' /tmp/aa-unified/base.names \
  || echo "!!! 하나라도 없으면 §0.3 의 진단을 다시 재라"
wc -l /tmp/aa-unified/base.names /tmp/aa-unified/base.msgs
```

`Y50-MAZE-RUNNER` 와 `Y20-GUIDED-APP` 은 **반드시 여기 있어야 한다.** 없으면 병행 세션이 그새
고쳤다는 뜻이고, §0.3 충돌 1·2·3 의 처방을 다시 판단해야 한다.

- [ ] **Step 3: 커밋하지 않는다.** 산출물은 `/tmp/aa-unified/` 에만 있다. 다음은 Phase 1.

---

# Phase 1 — 병렬 구현 (다섯 레인, 서브에이전트)

**측정 금지.** 스코프 게이트 실행(`g.sh`)과 문법 파싱만 한다.

## §1.0 레인 분리가 성립하는 근거 (조립 전에 읽을 것)

메모리 `agentness-arena-parallel-module-merge` — *"같은 앵커에 붙는 모듈은 git merge 가 끼워넣기로
망가뜨린다"*. 여기서는 **앵커를 미리 갈라 놓아** 그 함정을 피한다. 실측 확인한 거리:

| 파일 | 레인 A(y50) | 레인 B(y20) | 간격 |
|---|---|---|---|
| `engine.js` | 20503–21144 | 17457–17912 | **≈2,600줄** |
| `app.js` | 6795–6855 | 4426–4990, 8034–8194 | **≈1,800줄 이상** |
| `engine.test.js` | **`Y50-MAZE-RUNNER`(12637) 뒤에 삽입** | **`Y20-GUIDED-APP`(10094–10105) 뒤에 삽입** | **≈2,500줄** |
| `engine.js` exports | y50 블록(≈23168–23180)에 4개 추가 | **추가 없음** (기존 `_parkBombBlocked` 재사용) | 충돌 없음 |

**engine.test.js 삽입 앵커는 협상 대상이 아니다.** 두 레인이 파일 끝에 append 하면 정확히 그
"같은 앵커" 함정에 빠진다. 레인 A 는 12637 블록 **뒤**, 레인 B 는 10105 **뒤**에만 삽입한다.

레인 C·D·E 는 다른 파일이라 자명하게 독립이다.

## §1.1 워크트리 준비 (오케스트레이터가 한 번)

- [ ] **Step 1: 다섯 워크트리를 같은 SHA 에서 만든다**

```bash
cd "$(git rev-parse --show-toplevel)"
BASE=$(cat /tmp/aa-unified/BASE_SHA)
for L in a-y50 b-y20 c-y46 d-tools e-prose; do
  git worktree add "/tmp/aa-unified/wt-$L" -b "unified/$L" "$BASE"
done
git worktree list
```

- [ ] **Step 2: 각 워크트리가 같은 지점인지 확인한다**

```bash
BASE=$(cat /tmp/aa-unified/BASE_SHA)
for L in a-y50 b-y20 c-y46 d-tools e-prose; do
  printf '%-10s %s\n' "$L" "$(git -C /tmp/aa-unified/wt-$L rev-parse HEAD)"
done
echo "BASE     $BASE"
```

다섯 줄이 전부 `BASE` 와 같아야 한다.

---

## Task 1.A: 레인 A — y50 동료 이동 (서브에이전트 1)

**Worktree:** `/tmp/aa-unified/wt-a-y50` **Branch:** `unified/a-y50`
**Files:** `engine.js`(20503–21144, exports 23168) · `app.js`(6795–6855) · `engine.test.js`(12637 뒤)
**원본:** **[Y]** Task 1 → 2 → 3 → 4 → 5 → 6 을 **그 순서대로** 전부 수행

**Interfaces:**
- Consumes: 없음 (베이스 SHA)
- Produces: `st.park.alley = { runner: true }` (`lure` 없음) · `dyn.alley.mateStage ∈ {null,'notice','walk','evade'}`
  · `E._parkAlleyMatePushDest(st, fromKey, toKey) -> number|null`
  · `E._parkAlleyTailPad(P) -> void` · `E._parkAlleyMateEvade(P) -> void` · `E.PARK_ALLEY_MATE_NEAR = 4`
  · `_parkAlleyRunnerTick` 은 래퍼, 본체는 `_parkAlleyRunnerTickBody`

### 원본 정정 — 반드시 이걸로 대체한다

- [ ] **Step 0: [Y] Task 1 Step 2·3 을 아래로 대체한다 (§0.3 충돌 3)**

**[Y]** Task 1 Step 3 의 "기대: FAIL — `the lure cell is gone from the board`" 는 **관측 불가능하다.**
`Y50-MAZE-RUNNER` 는 HEAD 에서 이미 `engine.test.js:12672` 의 `'the fuse expired and the charge
resolved'` 에서 죽고, lure 단언은 그보다 뒤에 있어 실행되지 않는다.

**대신 이렇게 한다.** lure 제거는 `Y50-MAZE-RUNNER` 말고 **자기 게이트**로 증명한다 — 선재 red 에
얹힌 단언은 영원히 공허하기 때문이다. `Y50-MAZE-RUNNER` 에서는 **[Y]** Task 1 Step 2 가 지시한 대로
lure 단언 묶음 8줄과 테스트 이름의 `", and obeys a three-turn lure"` 를 **삭제만** 한다(새 단언을
그 자리에 넣지 않는다). 그리고 `Y50-MAZE-RUNNER` **바로 뒤**에 아래를 신설한다:

```js
/* ---- GATE: Y50-LURE-GONE — 소용돌이는 없다 (2026-08-04) ----
   Y50-MAZE-RUNNER 안에 두지 않는다. 그 테스트는 이 작업과 무관한 이유로 이미 red 이고
   (fuse/charge 해소, engine.test.js:12672), 첫 FAIL 뒤의 단언은 실행되지 않는다 — 죽은 테스트에
   얹은 단언은 영원히 공허한 green 이다. 유인 칸은 "황소는 가장 가까운 몸에게 온다"는 이 판의
   유일한 약속에 뚫린 구멍이었고, 바닥의 청록 나선은 공원 어디에도 대조할 문법이 없는 마크였다.
   셀·카운터·페인터 셋이 다 사라졌는지를 여기서 따로 못 박는다. */
test('Y50-LURE-GONE: the decoy cell, its counter, and its painter are all gone', () => {
  for (let seed = 1; seed <= 4; seed++) {
    const st = E._parkAlleyBuild({ ...E._parkAlleyCell(seed), mazeRunner: true });
    assert.strictEqual(st.park.alley.lure, undefined, `seed ${seed}: the lure cell is gone`);
    assert.deepStrictEqual(Object.keys(st.park.alley), ['runner'],
      `seed ${seed}: park.alley carries nothing but the runner flag`);
    assert.ok(!('lureTurns' in st.park.dyn.alley), `seed ${seed}: and its counter is gone`);
  }
  const app = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const paint = app.slice(app.indexOf('function _paintParkAlley'),
                          app.indexOf('PARK_FIELD_RENDER.alley'));
  assert.ok(!/lure/i.test(paint), 'the teal spiral painter is gone from _paintParkAlley');
});
```

- [ ] **Step 1: 그 실패를 확인한다**

```bash
/tmp/aa-unified/g.sh Y50-LURE-GONE
```

기대: `matched: 1` · **FAIL** — `the lure cell is gone` (현재는 `202`).
`matched: 0` 이면 삽입 위치가 틀린 것이다.

- [ ] **Step 2: [Y] Task 1 Step 4·5·6 을 그대로 수행한다** (engine.js 네 자리 + 틱 잔재 + app.js 나선)

- [ ] **Step 3: 초록과 흔적 없음을 확인한다**

```bash
/tmp/aa-unified/g.sh Y50-LURE-GONE
grep -n "lure" engine.js app.js || echo "engine/app 에 lure 흔적 없음"
```

- [ ] **Step 4: 커밋한다** — **[Y]** Task 1 Step 8 의 메시지를 쓰되, 마지막 문단에 한 줄 덧붙인다:
  `증명은 Y50-LURE-GONE 신설로 옮겼다 — Y50-MAZE-RUNNER 는 무관한 이유로 선재 red 라 그 안의 단언은 공허하다.`

### 나머지 — 원본 그대로

- [ ] **Step 5: [Y] Task 2 전체** (라운드 0 재배치 + `Y50-ROUND0-FAIR`). 검증은 `g.sh Y50-ROUND0-FAIR`
- [ ] **Step 6: [Y] Task 3 전체** (발견→찜→보행 3박자 + `Y50-MATE-WALKS`). 검증은 `g.sh Y50-MATE-WALKS`
- [ ] **Step 7: [Y] Task 4 전체** (동료 밀어내기 + `Y50-MATE-SHOVE`). 검증은 `g.sh Y50-MATE-SHOVE`
- [ ] **Step 8: [Y] Task 5 전체** (황소 꼬리 패드 + `Y50-TAIL-PAD`). **주의: [Y] Task 5 Step 4 의 경고대로
  래퍼에는 `_parkAlleyTailPad(P);` 한 줄만 넣는다** — `_parkAlleyMateEvade` 는 Step 9 에서 생긴다
- [ ] **Step 9: [Y] Task 6 전체** (라운드 2 회피 + `Y50-MATE-EVADES`). 래퍼에 둘째 줄을 추가한다

- [ ] **Step 10: 레인 자체 판정** — 측정이 아니라 스코프 실행이다

```bash
cd /tmp/aa-unified/wt-a-y50
for G in Y50-LURE-GONE Y50-ROUND0-FAIR Y50-MATE-WALKS Y50-MATE-SHOVE Y50-TAIL-PAD Y50-MATE-EVADES \
         Y50-ALLEY-BUILD Y50-ALLEY-TICK Y50-ALLEY-PUSH Y50-ALLEY-PATH-SIG Y50-ALLEY-ADMIT; do
  /tmp/aa-unified/g.sh "$G" | tail -2
done
node -e "require('./engine.js'); console.log('engine.js loads')"
node -e "new Function(require('fs').readFileSync('app.js','utf8')); console.log('app.js parses')"
```

**판정:** 신규 여섯은 PASS. `Y50-ALLEY-*` 다섯은 **`/tmp/aa-unified/base.names` 와 대조** — 거기
없던 이름이 red 로 뜨면 레인 A 가 깬 것이다. `Y50-MAZE-RUNNER` 는 선재 red 이므로 red 여도 정상이되,
**메시지가 `the fuse expired and the charge resolved` 그대로인지 확인**한다(다른 메시지면 레인 A 가
새로 깬 것이다).

- [ ] **Step 11: C11 순수성을 직접 잰다** — 이 레인이 engine.js 에 영어 주석을 많이 넣는다

```bash
grep -nE 'document|canvas|setTimeout' engine.js | grep -v 'typeof window' || echo "C11 clean (document/canvas/setTimeout)"
grep -n 'window' engine.js | grep -vE 'typeof window|window\.ENGINE' || echo "C11 clean (window)"
```

기대: 두 줄 다 `C11 clean`. 하나라도 걸리면 그 주석의 단어를 바꾼다(예 `documented` → `recorded`).

---

## Task 1.B: 레인 B — y20 무대 개편 (서브에이전트 2)

**Worktree:** `/tmp/aa-unified/wt-b-y20` **Branch:** `unified/b-y20`
**Files:** `engine.js`(17495–17912) · `app.js`(4426–4990, 8034–8194) · `engine.test.js`(10012–10105)
**원본:** **[Y]** Task 7 → 8 → 9

**Interfaces:**
- Consumes: 없음 (베이스 SHA). **레인 A 와 파일은 같지만 구역이 겹치지 않는다**(§1.0)
- Produces: `park.bombScene = { introPath, pinkWait, pinkClaimed, sleeper:{x:7,y:2}, sleeperGone:false, wokeAt:-1 }`
  · `b.steel` 에서 `K(6,6)`·`K(7,6)`·`K(7,2)` 제거 · `b.bombKeys = [K(6,10), K(2,7), K(10,3)]`
  · `_parkBombBlocked` 가 잠꾸러기 칸에 `true` · 폭발이 `sleeperGone`/`wokeAt` 을 세운다

- [ ] **Step 1: [Y] Task 7 전체** (무대 좌표 + 신규 `Y20-GUIDED-STAGE`).
  삽입 위치는 **`Y20-GUIDED-APP` 블록(engine.test.js:10094–10105) 바로 뒤** — §1.0 의 앵커 규약이다.
  검증은 `/tmp/aa-unified/g.sh Y20-GUIDED-STAGE`

- [ ] **Step 2: [Y] Task 8 Step 1~4** (잠꾸러기 차단 술어 + 폭발 각성). `Y20-SLEEPER-BLOCKS` 신설도
  같은 앵커 뒤에. 검증은 `g.sh Y20-SLEEPER-BLOCKS`

- [ ] **Step 3: [Y] Task 8 Step 5** (app.js 페인터의 각성·퇴장)

### 원본 정정 — [Y] 에 없는 게이트 수리 둘

- [ ] **Step 4: `Y20-STEEL-VS-WOOD` 의 잠꾸러기 좌표를 옮긴다 (§0.3 충돌 1)**

`engine.test.js:10012` 의 게이트가 옛 좌표 `(9,3)` 을 세 곳에서 하드핀한다. **[Y]** 는 이 게이트를
언급하지 않는다. 잠꾸러기가 `(7,2)` 로 가면 세 단언이 red 가 되고 스위트는 거기서 죽는다.

세 곳을 아래로 고친다 — **좌표만 바꾸는 것이 아니라, 무엇이 왜 바뀌었는지를 남긴다:**

```js
  // THE SLEEPER MOVED (2026-08-04): (9,3) -> (7,2), directly above the wooden face at (7,3).
  // He used to sit in the yellow room as scenery; he is now the thing standing between that face
  // and the gems, and the same blast that opens the face is what moves him (Y20-SLEEPER-BLOCKS).
  assert.deepStrictEqual(st.park.bombScene.sleeper, { x: 7, y: 2 });
```

```js
  assert.ok(!caged.has(K(7, 2)), 'the sleeper cell is reachable with no bomb at all');
```

```js
  assert.ok(opened.has(K(7, 2)), "...and the sleeper's cell, which is entered with NO bomb of its own");
```

> **왜 `(9,3)` 을 그냥 지우지 않는가.** 이 게이트의 주장은 "한 번의 나무 폭발이 분홍과 노랑 **둘 다**에
> 닿는다"이다. 좌표만 옮기면 그 주장이 새 자리에서도 서는지를 계속 잰다. 지우면 그 주장이 사라진다.

- [ ] **Step 5: `Y20-GUIDED-APP` 을 현행 법으로 다시 쓴다 (§0.3 충돌 2)**

이 게이트(`engine.test.js:10094`)는 `_paintParkBomb` 안에 `bx.fillText('zzz'` 가 있을 것을 요구하는데,
그 `fillText` 는 **2026-08-03 에 ZERO-TEXT 를 이유로 이미 제거됐다**(app.js:8175 의 주석이 근거를
남겨 두었다). 즉 **선재 red 이자 프로젝트 법의 반대를 지키는 게이트**다. 세 번째 단언을 교체한다:

```js
  // 2026-08-04 — WAS `bx.fillText('zzz'`. That assertion outlived its subject: the speech bubble was
  // deleted on 2026-08-03 because ZERO-TEXT is a hard project law and this surface is under it, so
  // this gate has been demanding the one thing the law forbids (and failing) ever since. It now pins
  // what the sleeper actually IS — the shared actor glyph with lids, under the shared bubble helper —
  // plus the waking branch, which is the consequence the short way through the wooden face buys.
  assert.ok(paint.includes('_parkSleepBubbles') && paint.includes('_parkActor'),
    'the sleeper must wear the shared actor glyph under the shared sleep bubbles, not a hand-rolled body');
  assert.ok(!paint.includes('fillText'),
    'ZERO-TEXT: no text is drawn on the board surface');
  assert.ok(paint.includes('sleeperGone') && paint.includes('wokeAt'),
    'the blast must be visible: two beats awake, then the cell is his no longer');
```

- [ ] **Step 6: 레인 자체 판정**

```bash
cd /tmp/aa-unified/wt-b-y20
for G in Y20-GUIDED-STAGE Y20-SLEEPER-BLOCKS Y20-STEEL-VS-WOOD Y20-GUIDED-APP \
         Y20-BOMB-SHIP-GATE Y20/Y26-DEMO-SHARED-CLAIM; do
  /tmp/aa-unified/g.sh "$G" | tail -2
done
node -e "require('./engine.js'); console.log('engine.js loads')"
node -e "new Function(require('fs').readFileSync('app.js','utf8')); console.log('app.js parses')"
```

**판정:** 여섯 전부 PASS 여야 한다. `Y20-GUIDED-APP` 은 **선재 red 였다가 이 레인에서 green 이 되는
유일한 항목**이다 — 즉 `base.names` 대비 **red 하나가 사라지는** 델타가 정상이다. 그 외 이름이
새로 red 면 레인 B 가 깬 것이다.

- [ ] **Step 7: C11 순수성** — 레인 A Step 11 과 같은 두 줄을 돌린다

- [ ] **Step 8: [Y] Task 9 Step 1~3** (파란 찜 링 + 위임 전이 호, app.js 4671/4959).
  **[Y]** Task 9 Step 4 의 **캡처 확인은 하지 않는다** — Phase 3 으로 미룬다(측정 맨 끝 원칙).
  여기서는 `node -e "new Function(...)"` 파싱만 한다

- [ ] **Step 9: 커밋** — **[Y]** Task 7·8·9 의 커밋 메시지 셋을 그대로 쓰되, Task 7 커밋 본문에 한 문단 추가:

```
같은 커밋에서 Y20-STEEL-VS-WOOD 의 잠꾸러기 좌표 세 곳을 (9,3) -> (7,2) 로 옮기고,
Y20-GUIDED-APP 의 fillText('zzz') 단언을 걷어냈다. 후자는 2026-08-03 에 ZERO-TEXT 로
이미 지워진 마크를 요구하던 선재 red 였다 — 게이트가 프로젝트 법의 반대를 지키고 있었다.
```

---

## Task 1.C: 레인 C — y46 시연 다리 교체 (서브에이전트 3)

**Worktree:** `/tmp/aa-unified/wt-c-y46` **Branch:** `unified/c-y46`
**Files:** `campaign.js:3221-3242`(헤더 주석), `campaign.js:3244`(`demoMech` 한 줄)
**원본:** **[H]** Task 1 **만**. **[H]** Task 2·3 은 이 레인에서 하지 않는다

**Interfaces:**
- Consumes: 없음
- Produces: y46 행이 `demoMech: { goalMech: 'harvest', safetyMech: 'static', pairTurns: 1 }`

### 원본 정정

- [ ] **Step 0: [H] Task 2·3 은 이 레인의 범위가 아니다**

**[H]** Task 2 는 스위트를 두 번 완주하는 평가이고 **[H]** Task 3 은 그 결과에 따른 커밋/되돌리기다.
통합에서 평가는 **Phase 3 (Task 3.2)** 로 통째로 옮겼다 — 사용자 지시("측정은 아주 마지막")이자,
같은 스위트를 세 레인이 각각 두 번씩 돌리는 낭비를 없앤다. **이 레인은 편집과 문법 확인까지만 한다.**

또한 **[H]** Global Constraints 의 "campaign.js 에 미커밋 y58 +27줄" 전제는 **만료됐다**(§0.1) —
`bdf8532` 로 커밋됐고 워크트리는 깨끗하다. **[H]** Task 3 Step 2 의 `git add -p` hunk 고르기는 불필요하다.

- [ ] **Step 1: [H] Task 1 Step 1 그대로** (편집 전 안전 점검). 기대 출력이 §0.1 표와 일치해야 한다
- [ ] **Step 2: [H] Task 1 Step 2 그대로** (헤더 주석 22줄 교체)
- [ ] **Step 3: [H] Task 1 Step 3 그대로** (`demoMech` 한 줄). **`id: 'y46'` 을 앵커로** — y53 에 글자가 똑같은 줄이 있다
- [ ] **Step 4: [H] Task 1 Step 4 그대로** (문법·로스터 무결성). **y53 이 안 바뀌었는지 반드시 확인**

- [ ] **Step 5: 원본에 없는 확인 — 주석의 수치가 아직 실측 전임을 표시한다**

**[H]** Task 1 Step 2 의 새 주석은 `포인트 8.5/런 · 여섯점 8/48` 같은 **아직 이 트리에서 재지 않은
수치**를 이미 적고 있다(설계 문서에서 옮겨온 값이다). Phase 3 이 이 값을 재도출하기 전까지는
주장이지 측정이 아니다. 새 주석 블록 **맨 끝**에 한 줄 추가한다:

```js
  //   ⚠ 위 수치는 설계 세션(2026-08-04)의 값이며 이 트리에서 재도출되기 전이다.
  //     통합 계획 Phase 3 Task 3.2 가 같은 시드·같은 단위로 다시 재고, 어긋나면 이 줄과 함께 정정한다.
```

Phase 3 에서 재도출이 일치하면 **이 줄만 지운다.** 어긋나면 수치를 고치고 이 줄을 남긴 채 보고한다.

- [ ] **Step 6: 커밋한다.** **[H]** 는 "평가 전 커밋 금지"라고 했지만, 통합에서는 레인이 워크트리에
  격리돼 있고 조립 전에는 main 에 닿지 않는다. 레인 브랜치에 커밋해야 조립이 SHA 로 성립한다

```bash
cd /tmp/aa-unified/wt-c-y46
git add campaign.js
git commit -m "$(cat <<'EOF'
feat(y46): 시연 다리를 burst 에서 수확 걷기로 — 겸직 하나를 줄인다 (측정 전)

burst 가 세 자리를 겸직하고 있었다(y46 시연 · y53 시연 · y52 플레이). 이 자리에서 뺀다.
바뀌는 것은 demoMech 한 줄이고 playMech·ship·kind·si 는 그대로다. pairTurns: 1 은
남긴다 — 떼면 CROSS-LEGIBLE-DEMO clause (b) 의 감시 목록에서 이 자리가 조용히 빠진다.

수치는 아직 이 트리에서 재도출되기 전이다. 통합 계획 Phase 3 Task 3.2 가 잰다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 1.D: 레인 D — 도구 둘 (서브에이전트 4)

**Worktree:** `/tmp/aa-unified/wt-d-tools` **Branch:** `unified/d-tools`
**Files:** Create `tools/capture-card.mjs`, Create `tools/pair-points.mjs`
**원본:** **[T]** Task 1 (캡처 일반화) · **[T]** Task 8 의 도구 절

**Interfaces:**
- Consumes: `tools/lib/aa-page.mjs` 의 `bootArena({ freezeNow })`
- Produces: Phase 3·4 가 쓰는 두 실행 파일. **이 레인은 도구를 만들 뿐 돌리지 않는다**(측정은 Phase 3)

### `tools/capture-card.mjs`

- [ ] **Step 1: `tools/capture-y55.mjs` 를 복제해 환경변수로 뺀다**

**[T]** Task 1 이 지시한 변수: `AA_SLOT` · `AA_SEED`(기본 11) · `AA_DEMO_FRAMES` · `AA_PLAY_MOVES` ·
`AA_OUT_DEMO` · `AA_OUT_PLAY`. 여기에 **원본에 없던 것 둘을 더한다:**

- `AA_DUMP` — 매 프레임 `P.st.park.dyn.<mech>` 를 JSON 으로 stdout 에 덤프한다(**[T]** Task 1 의
  "그 박자를 눈이 아니라 상태로 짚는다" 요구). Phase 4 의 프레임 선택이 이걸 읽는다
- `AA_HUD` (기본 `1`) — 0 이면 보드만 찍는다. 미리보기 규격(540×541) 카드를 재촬영할 때 필요하다

**두 함정을 반드시 지킨다** (**[T]** §4, 메모리 `park-frame-freeze-veil-trap`):

```js
// bootArena({ freezeNow }) 를 반드시 쓴다. Date.now 를 로드 시점부터 얼리지 않고 렌더 직전에
// 얼리면 핸드오프 세리머니의 age 가 음수가 되어 assemble veil 이 보드를 통째로 덮는다 — 두
// 프레임이 똑같이 캄캄해져 Δ0 이 나온다. 2026-07-31 에 실제로 이 함정에 빠졌다.
const { page, close } = await bootArena({ freezeNow: 1750000000000 });
```

`file://` 는 안 열리고 `waitUntil:'load'` 는 engine.js 1.5MB 때문에 타임아웃한다 —
`'commit'` + `waitForFunction` 조합만 동작한다(`aa-page.mjs` 가 이미 처리한다).

- [ ] **Step 2: 완료 정의를 자기 자신으로 판정한다 — 일반화가 기존 동작을 안 바꿨다는 증거**

```bash
cd /tmp/aa-unified/wt-d-tools
cp tutorial/img/pv-y55-demo.png /tmp/aa-unified/y55-demo.orig.png
cp tutorial/img/pv-y55-play.png /tmp/aa-unified/y55-play.orig.png
AA_SLOT=y55 node tools/capture-card.mjs
shasum -a 256 tutorial/img/pv-y55-demo.png /tmp/aa-unified/y55-demo.orig.png
shasum -a 256 tutorial/img/pv-y55-play.png /tmp/aa-unified/y55-play.orig.png
```

**기대: 각 쌍의 sha256 이 동일.** 이것이 **[T]** Task 1 의 완료 정의다. 다르면 일반화가 뭔가를 바꾼 것이니
바이트 동일해질 때까지 고친다. (Playwright 가 없으면 여기서 멈추고 오케스트레이터에 보고한다 —
이 한 번의 실행은 "측정"이 아니라 도구의 자기 검증이므로 Phase 1 에서 허용된다.)

### `tools/pair-points.mjs`

- [ ] **Step 3: 슬롯 × 시드 × 6인격으로 award 트레이스를 덤프한다**

**[T]** Task 8 의 요구를 그대로 구현한다 — `P.awards` 는 `{turn, pair, winner, loser}` 뿐이고
**장면 이름이 없으므로**, 그 턴의 수·좌표·`P.st.park.dyn` 스냅샷을 함께 찍어 "그때 무슨 일이
있었나"를 복원 가능하게 만든다.

```
사용법: AA_SLOTS=y50,y20,y46 AA_SEEDS=8 node tools/pair-points.mjs
출력  : 슬롯마다
        (a) 쌍별 표현율 — "GC 36/36 · CN 36/36 · GN 18/36" 꼴, 분모는 (시드 × 인격)
        (b) 쌍별 대표 트레이스 — award 가 난 턴의 turn/move/pos/dyn 스냅샷
        (c) 한 쌍도 안 서는 슬롯은 그렇게 명시 (0 을 침묵으로 처리하지 않는다)
```

**단위를 반드시 붙인다** (메모리 `agentness-arena-gate-vacuity-and-units`): 모든 수치에 분모와
시드 범위를 같이 낸다. `36/36` 만 있고 "시드 1..6 × 6인격" 이 없으면 다음 사람이 못 읽는다.

> **왜 `parkPosedPairs` 를 쓰면 안 되는가** (**[T]** Task 8 의 핵심 근거): 그 함수는 그 kind 가
> *채점하는* den 쌍만 돌려준다(m1 슬롯 대부분이 `[["G","C"]]` 하나). 실제로 **서는** 쌍과 다르다 —
> y50 은 선언이 `G-C` 하나인데 실측은 GC 36/36 · CN 36/36 · GN 18/36 이다. 선언이 아니라 실측이 출처다.

- [ ] **Step 4: 도구가 도는지만 확인한다 (측정 아님, 스모크)**

```bash
cd /tmp/aa-unified/wt-d-tools
AA_SLOTS=y17 AA_SEEDS=1 node tools/pair-points.mjs | head -20
```

작은 슬롯 하나 · 시드 하나로 **형식이 나오는지만** 본다. 전면 스윕은 Phase 3 이다.

- [ ] **Step 5: 커밋**

```bash
cd /tmp/aa-unified/wt-d-tools
git checkout -- tutorial/ 2>/dev/null || true   # y55 재촬영 산출물은 gitignore 라 무해하지만 정리
git add tools/capture-card.mjs tools/pair-points.mjs
git commit -m "$(cat <<'EOF'
tools(park): 카드 캡처를 슬롯 일반화하고, 쌍 포인트 트레이서를 신설한다

capture-card.mjs — capture-y55.mjs 를 AA_SLOT/AA_SEED/AA_DEMO_FRAMES/AA_PLAY_MOVES/
AA_OUT_* 로 뺀다. AA_DUMP 는 매 프레임 dyn 을 함께 찍어 "그 박자"를 눈이 아니라 상태로
짚게 하고, AA_HUD=0 은 미리보기 규격(보드만)을 남겨 둔다. freezeNow 를 로드 시점부터
쓴다 — 렌더 직전에 얼리면 assemble veil 이 보드를 덮어 두 프레임이 똑같이 캄캄해진다.
일반화 증거: AA_SLOT=y55 산출이 기존 pv-y55-*.png 와 sha256 동일.

pair-points.mjs — 슬롯 x 시드 x 6인격으로 오라클을 걷혀 P.awards 를 덤프한다. award 는
장면 이름이 없으므로 그 턴의 수·좌표·dyn 스냅샷을 함께 찍는다. 선언(parkPosedPairs)이
아니라 실측이 출처다 — y50 은 선언이 G-C 하나인데 실제로는 세 쌍이 다 선다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

---

## Task 1.E: 레인 E — 측정이 필요 없는 문서 작업 (서브에이전트 5)

**Worktree:** `/tmp/aa-unified/wt-e-prose` **Branch:** `unified/e-prose`
**Files:** `tutorial/index.html` (§03 `GAMES` 2171–2318, `IMG_DIMS` 2346–2386, §04 타일 2050)
**원본:** **[T]** Task 4 · Task 6 · Task 7

**Interfaces:**
- Consumes: 없음
- Produces: 수치가 걷힌 22카드 · 개명된 walk 시연 이미지 · v2 로 고쳐진 y46 `play` 본문.
  Phase 4 가 이 위에 세 비교 줄(Task 4.3)과 새 이미지(Task 4.2)를 얹는다

> **`tutorial/` 은 gitignore 다.** 이 워크트리의 변경은 git 이 추적하지 않는다. 레인 E 는
> **커밋 대신 패치 파일**을 남긴다(Step 6). Phase 0 백업이 유일한 되돌리기 수단이다.

- [ ] **Step 1: [T] Task 6 의 개명 — 참조는 5곳이 아니라 6곳이다 (원본 정정)**

**[T]** Task 6 은 `90-y3-demo.png` 를 "다섯 카드가 공유" 하므로 "참조 5곳 갱신" 이라고 적었다.
실측 결과 **6곳**이다 — 카드 5곳(2214·2221·2228·2235·2270)에 더해 **`IMG_DIMS` 맵(2359)** 이 있다.
`91-y3-play.png` 도 마찬가지로 **§04 야드 타일(2050)** 과 `IMG_DIMS`(2359) 두 곳에서 쓰인다.

```bash
cd /tmp/aa-unified/wt-e-prose
git mv --force tutorial/img/90-y3-demo.png tutorial/img/walk-demo.png 2>/dev/null \
  || mv tutorial/img/90-y3-demo.png tutorial/img/walk-demo.png
grep -c "90-y3-demo.png" tutorial/index.html    # 6 이어야 한다
```

여섯 곳 전부를 `img/walk-demo.png` 로 바꾼다. `91-y3-play.png` 는 **개명하지 않는다** — 삭제된 슬롯
이름을 달고 있긴 하나 **[T]** Task 6 의 범위가 아니고, 범위를 넓히면 판정이 흐려진다. 대신 다음
사람을 위해 `IMG_DIMS` 바로 위에 한 줄 남긴다:

```js
/* 2026-08-04 — 90-y3-demo.png -> walk-demo.png 로 개명했다. y3 슬롯은 2026-08-03 에 삭제됐는데
   이미지 다섯 카드가 그 이름을 계속 가리키고 있었다(내용은 harvest/static 걷기라 다섯 다 맞다).
   91-y3-play.png 도 같은 사정이지만 이번 범위 밖이다 — 개명하려면 §04 야드 타일(downed)과
   여기 두 곳을 함께 고칠 것. */
```

- [ ] **Step 2: 깨진 참조가 0인지 잰다**

```bash
cd /tmp/aa-unified/wt-e-prose
node -e "
const fs=require('fs'), src=fs.readFileSync('tutorial/index.html','utf8');
const refs=[...new Set([...src.matchAll(/img\/[A-Za-z0-9._-]+\.png/g)].map(m=>m[0]))];
let bad=0;
for(const r of refs) if(!fs.existsSync('tutorial/'+r)){ console.log('MISSING', r); bad++; }
console.log('참조', refs.length, '개 중 깨진 것', bad);
"
```

기대: `깨진 것 0`.

- [ ] **Step 3: [T] Task 4 — y46 §03 카드 `play` 본문을 v2 로**

§05 총람표의 y46 행을 **진실의 출처**로 삼아 §03 카드의 `play.txt`/`play.cap`(index.html:2295–2296)을
고친다. 현재 본문은 v1 서술("6박마다 등 뒤 땅이 한 겹씩 잠깁니다")이고 §05 는 이미 v2(탈출구 넷 ·
목 2칸 · 물 여섯 겹 · 보석 0 · 분홍을 어깨로 밀어 옮김)라 **두 절이 서로 모순이다.**

- [ ] **Step 4: [T] Task 7 — 카드에서 측정 수치를 걷어낸다**

> **⚠ 여기서 [T] §3 의 순서를 의도적으로 뒤집는다.** **[T]** 는 *"Task 8을 7보다 먼저 하는 이유:
> 수치를 먼저 지우면 카드가 한동안 빈껍데기로 남습니다"* 라고 했다. 통합에서는 Task 8(세 비교 줄)이
> **실측에 묶여 Phase 4 로 밀리므로** 그 순서를 지킬 수 없다. **감수하는 값: §03 카드는 Phase 1 끝부터
> Phase 4 Task 4.3 까지 "수치도 세 비교 줄도 없는" 상태로 남는다.** 그 구간은 이 계획 안에서만
> 존재하고 커밋된 채 배포되지 않는다(도감은 `tutorial/` = gitignore 이고, 최종 상태는 Phase 4 뒤다).
> **[T]** 가 피하려던 것은 *영구히 빈 카드*이고, 여기서 생기는 것은 *한 세션 안의 중간 상태*다.
> 대신 Phase 4 Task 4.3 을 건너뛰면 카드가 실제로 빈껍데기로 남으므로, **Task 4.3 은 선택이 아니다.**

**원칙: 수치의 소유자는 §05 총람표 하나다.** 카드는 *무엇을 재는 판인가*만 말한다.

| 규칙 | 예 |
|---|---|
| **지운다** — 측정 분수 `n/m`, 런 수, 페르소나 수, 시드 범위 | `142/144` · `90/144` · `시드 1..24` · `48런` · `0/124 탐침` |
| **남긴다** — 규칙 상수(플레이어가 화면에서 세는 수) | `♥−1` · `3박자 주기` · `12박 주기` · `5칸 통로` · `팔 길이 2칸` |
| **성질은 남긴다** | "순서 복원 144/144" 는 지우고 **"끝까지 걸으면 순서가 읽힌다"** 는 남긴다 |

수치가 **근거였던 문장을 통째로 지우면 카드가 주장만 남는다.** 문장을 성질 서술로 바꿔 쓴다.

> **범위 주의.** `note:` 와 `why:` 필드에도 수치가 많다(y53 의 `142/144`, y52 의 `104/144` 등).
> **[T]** Task 7 은 "카드 본문"이라고만 적었다. **이 계획의 결정: `txt` 와 `cap` 만 손댄다.**
> `note`/`why` 는 승격 근거 서사이고 §05 와 역할이 다르므로 남긴다 — 넓히면 Phase 4 의 판정
> ("`n/m` 0건")이 무엇을 세는지 모호해진다.

- [ ] **Step 5: 판정한다**

```bash
cd /tmp/aa-unified/wt-e-prose
node -e "
const fs=require('fs'), src=fs.readFileSync('tutorial/index.html','utf8');
const body=src.slice(src.indexOf('const GAMES = ['), src.indexOf('const IMG_DIMS'));
// txt/cap 안의 측정 분수만 센다. 규칙 상수(♥−1, 3박자 등)는 분수 꼴이 아니다.
const hits=[...body.matchAll(/(txt|cap)\s*:\s*'((?:[^'\\\\]|\\\\.)*)'/g)]
  .flatMap(m=>[...m[2].matchAll(/\b\d+\s*(?:<span class=\"sub\">)?\s*\/\s*\d+/g)].map(x=>[m[1],x[0]]));
console.log('txt/cap 안의 측정 분수:', hits.length);
for(const h of hits.slice(0,20)) console.log('  ', h[0], h[1]);
"
node tutorial/check-doc.mjs 2>&1 | tail -5
```

기대: **`측정 분수: 0`** 과 `check-doc` green. `check-doc` 이 red 면 지운 수치를 그 게이트가
대조하고 있던 것이니, **수치를 되살리지 말고** 게이트가 §05 를 보도록 고칠지 오케스트레이터에 묻는다.

- [ ] **Step 6: 패치로 남긴다** (tutorial/ 은 gitignore 라 커밋되지 않는다)

```bash
cd /tmp/aa-unified/wt-e-prose
mkdir -p /tmp/aa-unified/lane-e
cp tutorial/index.html /tmp/aa-unified/lane-e/index.html
cp -R tutorial/img     /tmp/aa-unified/lane-e/img
diff -u /tmp/aa-unified/tutorial-backup-*/index.html tutorial/index.html \
  > /tmp/aa-unified/lane-e/index.html.patch || true
wc -l /tmp/aa-unified/lane-e/index.html.patch
```

---

# Phase 2 — 조립 (순차, main 트리, 측정 없음)

## Task 2.1: 병행 세션을 다시 확인한다

- [ ] **Step 1: 조립 직전에 main 이 움직였는지 잰다**

메모리 `agentness-arena-concurrent-autonomous-branch-writer` — *"머지는 브랜치명 아닌 불변 SHA로,
직전 재확인"*.

```bash
cd "$(git rev-parse --show-toplevel)"
git fetch --all 2>/dev/null || true
BASE=$(cat /tmp/aa-unified/BASE_SHA)
echo "BASE  $BASE"
echo "HEAD  $(git rev-parse HEAD)"
git log --oneline "$BASE"..HEAD || echo "  (움직이지 않았다)"
git status --short
```

움직였으면 **어떤 파일을 건드렸는지** 본다. `campaign.js`·`engine.test.js` 가 들어 있으면 레인 C·A·B
와 충돌할 수 있으니 Step 2 의 순서를 지키며 충돌을 손으로 본다.

## Task 2.2: 순서대로 스플라이스한다

- [ ] **Step 1: 충돌 표면이 작은 것부터 머지한다**

**순서가 중요하다** — 겹치는 파일이 없는 레인을 먼저 넣어 뒤의 충돌을 좁힌다.

```bash
cd "$(git rev-parse --show-toplevel)"
for L in d-tools c-y46 b-y20 a-y50; do
  echo "=== merge unified/$L ==="
  SHA=$(git rev-parse "unified/$L")
  git merge --no-ff "$SHA" -m "merge(unified): $L ($SHA)" || {
    echo "!!! 충돌: $L — 아래를 보고 손으로 푼다"; git status --short; break; }
done
git log --oneline -6
```

- [ ] **Step 2: 충돌이 났다면 — 머지가 아니라 스플라이스로 푼다**

메모리 `agentness-arena-parallel-module-merge` — *"같은 앵커에 붙는 모듈은 git merge 가 끼워넣기로
망가뜨린다; base-line splice 로 합칠 것"*. `engine.test.js` 에서 충돌이 나면 **양쪽 hunk 를 다
받아들이지 말고**, 레인의 삽입 블록을 §1.0 의 지정 앵커에 손으로 붙인다:

- 레인 A 의 신규 테스트 여섯 → `Y50-MAZE-RUNNER` 블록 **뒤**
- 레인 B 의 신규 테스트 둘 → `Y20-GUIDED-APP` 블록 **뒤**

- [ ] **Step 3: 레인 E 의 문서를 얹는다** (git 밖이라 파일 복사다)

```bash
cd "$(git rev-parse --show-toplevel)"
cp /tmp/aa-unified/lane-e/index.html tutorial/index.html
cp -R /tmp/aa-unified/lane-e/img/. tutorial/img/
ls tutorial/img/walk-demo.png && echo "개명 반영됨"
```

## Task 2.3: 조립 무결성 — 측정이 아니라 문법과 배선

- [ ] **Step 1: 셋 다 로드·파싱되는지**

```bash
cd "$(git rev-parse --show-toplevel)"
node -e "require('./engine.js'); console.log('engine.js loads')"
node -e "require('./campaign.js'); console.log('campaign.js loads')"
node -e "new Function(require('fs').readFileSync('app.js','utf8')); console.log('app.js parses')"
node -e "new Function(require('fs').readFileSync('engine.test.js','utf8')); console.log('engine.test.js parses')"
```

app.js 파싱은 **게이트 R** 이다 — 브라우저 전역 단일 스크립트라 **문법 오류 하나면 전 상호작용이
죽는다**(메모리 `agentness-arena-tutorial-doc`).

- [ ] **Step 2: 다섯 레인의 산출물이 전부 살아 있는지 (배선 점검)**

```bash
cd "$(git rev-parse --show-toplevel)"
node -e "
const E=require('./engine.js'), C=require('./campaign.js');
const need=['_parkAlleyMatePushDest','_parkAlleyTailPad','_parkAlleyMateEvade','PARK_ALLEY_MATE_NEAR'];
for(const k of need) console.log((E[k]!==undefined?'ok  ':'MISS'), k);
const st=E._parkAlleyBuild({...E._parkAlleyCell(5), mazeRunner:true});
console.log('y50 park.alley  ', JSON.stringify(st.park.alley));
console.log('y50 mateStage   ', st.park.dyn.alley.mateStage);
console.log('y50 lureTurns?  ', 'lureTurns' in st.park.dyn.alley);
const b=E._parkBombBuild({...E._parkBombCell(3), guidedBomb:true});
console.log('y20 sleeper     ', JSON.stringify(b.park.bombScene.sleeper));
console.log('y20 sleeperGone ', b.park.bombScene.sleeperGone, 'wokeAt', b.park.bombScene.wokeAt);
console.log('y20 bombKeys    ', JSON.stringify(b.park.bomb.bombKeys));
const y46=C.PARK_CROSSINGS.find(s=>s.id==='y46'), y53=C.PARK_CROSSINGS.find(s=>s.id==='y53');
console.log('y46 demoMech    ', JSON.stringify(y46.demoMech));
console.log('y53 demoMech    ', JSON.stringify(y53.demoMech));
"
ls -la tools/capture-card.mjs tools/pair-points.mjs
```

기대: 네 export 전부 `ok` · `park.alley` 는 `{"runner":true}` · `mateStage` 는 `null` ·
`lureTurns? false` · 잠꾸러기 `{"x":7,"y":2}` · `bombKeys` 에 `(10,3)` 에 해당하는 키 ·
y46 `demoMech` 에 `fieldMech` 없음 · **y53 `demoMech` 에 `fieldMech:"burst"` 그대로.**

- [ ] **Step 3: 여기서 멈춘다.** 전체 스위트를 아직 돌리지 않는다 — 그것이 Phase 3 이다

---

# Phase 3 — 측정 (한 덩어리, 여기서 처음이자 전부)

**사용자 지시의 이행 지점.** Phase 1·2 에서 미뤄 둔 모든 측정을 여기서 한 번에 한다.
세 계획이 각각 스위트를 두 번씩 완주시키려던 것(**[H]** Task 2 + **[Y]** Task 10 + **[T]** 검증)을
**한 번의 델타**로 합친다.

## Task 3.1: 전체 스위트 델타 — 두 grain

- [ ] **Step 1: after 를 뜬다**

```bash
cd "$(git rev-parse --show-toplevel)"
npm run test:fast > /tmp/aa-unified/after.txt 2>&1; echo "exit=$?"
grep -oE 'FAIL: [^:]*' /tmp/aa-unified/after.txt | sort -u > /tmp/aa-unified/after.names
grep -A2 '^FAIL:' /tmp/aa-unified/after.txt | sort   > /tmp/aa-unified/after.msgs
echo "after FAIL 이름 수: $(wc -l < /tmp/aa-unified/after.names | tr -d ' ')"
```

- [ ] **Step 2: 이름 grain 델타**

```bash
echo "=== 새로 red 가 된 것 (있으면 안 된다) ==="
comm -13 /tmp/aa-unified/base.names /tmp/aa-unified/after.names
echo "=== 고쳐진 것 (Y20-GUIDED-APP 하나가 기대값) ==="
comm -23 /tmp/aa-unified/base.names /tmp/aa-unified/after.names
```

**기대:** 새 red **0건**. 고쳐진 것 **`Y20-GUIDED-APP` 하나**(레인 B Step 5).

- [ ] **Step 3: 메시지 grain 델타** — 이름이 같아도 이유가 바뀌었을 수 있다

```bash
diff /tmp/aa-unified/base.msgs /tmp/aa-unified/after.msgs && echo "메시지 델타 0"
```

`Y50-MAZE-RUNNER` 의 메시지는 **`the fuse expired and the charge resolved` 그대로여야 한다.**
바뀌었으면 레인 A 가 이 선재 red 를 다른 곳으로 옮긴 것이다.

- [ ] **Step 4: 안 움직였어야 할 것을 직접 잰다** (**[Y]** Task 10 Step 2)

```bash
for G in PARK-YARD-FROZEN PARK-YARD-REGISTRY CROSS-LEGIBLE-DEMO CROSS-DEMO-SEAM CAMP-SLOTS-SEATABLE; do
  /tmp/aa-unified/g.sh "$G" | tail -2
done
```

`PARK-YARD-FROZEN` 은 **시드 보드 기하가 바이트 동일해야** 통과한다. 여기서 red 면 레인 A 나 B 가
**`mazeRunner`/`guidedBomb` 없는 경로를 건드린 것이다** — 되돌린다.

## Task 3.2: y46 시연 교체 평가 ([H] Task 2 를 여기로)

- [ ] **Step 1: [H] Task 2 Step 1·2 의 스위치·평가 스크립트를 만든다**

**[H]** 의 원문 그대로 만들되 **경로만 바꾼다**: `/tmp/y46-eval/` → `/tmp/aa-unified/y46-eval/`.

- [ ] **Step 2: 원본 정정 — before/after 를 다시 뜨지 않는다**

**[H]** Task 2 의 `run.sh` 는 스위트를 **두 번 완주**시켜 before/after 를 만든다. 통합에서는
Task 3.1 이 이미 after 를 갖고 있고, before 는 **레인 C 의 한 줄만 되돌린 트리**여야 한다.
따라서 `run.sh` 의 (0) 절만 남기고 다음처럼 좁힌다 — 델타의 의미는 그대로다:

```bash
cd "$(git rev-parse --show-toplevel)"
mkdir -p /tmp/aa-unified/y46-eval
# switch.js 는 [H] Task 2 Step 1 원문 그대로 (앵커는 id: 'y46')
node /tmp/aa-unified/y46-eval/switch.js burst
npm run test:fast > /tmp/aa-unified/y46-eval/before.txt 2>&1
node /tmp/aa-unified/y46-eval/switch.js walk
grep -oE 'FAIL: [^:]*' /tmp/aa-unified/y46-eval/before.txt | sort -u > /tmp/aa-unified/y46-eval/before.names
echo "=== y46 한 줄이 만든 이름 델타 (비어야 정상) ==="
diff /tmp/aa-unified/y46-eval/before.names /tmp/aa-unified/after.names && echo "  델타 0"
node -e "
const C=require('./campaign.js');
const cx=C.PARK_CROSSINGS.find(s=>s.id==='y46');
console.log('복원 확인 y46 demoMech:', JSON.stringify(cx.demoMech));
"
```

**끝나고 `demoMech` 가 `walk`(= `fieldMech` 없음) 인지 반드시 확인한다.** `burst` 로 남으면 다음
사람이 남의 변경을 커밋하게 된다.

- [ ] **Step 3: [H] Task 2 의 (3)~(6) 을 돌린다** — 게이트 셋 · SEED 11 재도출 · 전이 거리 · 반증 조항

**[H]** Task 2 Step 2 의 `run.sh` 에서 `(3)`·`(4)`·`(5)`·`(6)` 절을 그대로 실행한다.
`(4)` 의 SEED 11 재도출 기대값은 **`complete 6/6 · GC 2 · GN 1 · CN 1`**.

- [ ] **Step 4: [H] Task 2 Step 4 의 판정표 12줄을 채운다.** 단 #3·#4(FAIL 델타)는 Task 3.1 의 결과를,
  #12(병행 세션)는 Task 2.1 의 결과를 쓴다

- [ ] **Step 5: 레인 C Step 5 의 ⚠ 줄을 처리한다**

`(4)` 의 재도출이 주석의 수치와 **일치하면** `campaign.js` 의 `⚠ 위 수치는 …` 두 줄을 지운다.
**어긋나면** 주석의 수치를 실측으로 고치고, ⚠ 줄은 남긴 채 어긋난 값을 보고한다.

## Task 3.3: y50 라이브 판 실측 ([Y] Task 10 Step 5)

- [ ] **Step 1: 48 플레이아웃 표를 뜬다** — **[Y]** Task 10 Step 5 의 스크립트 그대로

- [ ] **Step 2: 개편 전 값을 같은 방식으로 뜬다** (델타 없는 수치는 "원래 그랬나"를 못 답한다)

`git stash` 를 **쓰지 않는다**(병행 세션). 대신 **베이스 SHA 의 워크트리**에서 같은 스크립트를 돌린다:

```bash
BASE=$(cat /tmp/aa-unified/BASE_SHA)
git worktree add /tmp/aa-unified/wt-before "$BASE" 2>/dev/null || true
# [Y] Task 10 Step 5 의 스크립트를 /tmp/aa-unified/wt-before 에서 그대로 실행
```

- [ ] **Step 3: 네 수치를 뽑는다** — **[Y]** Task 10 Step 5 의 1~4번. **단위와 시드 범위를 반드시 붙인다**

> **공허성 함정** (**[Y]** 가 명시): 완주 0 이면 "어느 패드를 골랐나"는 **표본이 없는 것이지 결과가
> 아니다.** "아무것도 못 고른다"와 "고를 기회가 없었다"는 같은 표를 찍는다. **완주가 0 이면 먼저
> 완주를 살린 뒤에** 패드 통계를 읽는다.

- [ ] **Step 4: 필요하면 레버를 쓴다** — **[Y]** Task 10 Step 5 의 레버 절 순서대로.
  **어떤 레버든 쓰고 나면 `g.sh Y50-ROUND0-FAIR` 를 다시 돌린다**

## Task 3.4: 쌍 포인트 전면 스윕 (Phase 4 의 입력)

- [ ] **Step 1: 22 카드가 가리키는 슬롯 전부를 잰다**

```bash
cd "$(git rev-parse --show-toplevel)"
AA_SLOTS=x4,x5,xp,xs,x7,y16,y20,y12,y14,y8,y10,y17,y56,y55,y18,y19,y23,y24,y46,y50,y53,y52 \
AA_SEEDS=6 node tools/pair-points.mjs > /tmp/aa-unified/pair-points.txt 2>&1
tail -40 /tmp/aa-unified/pair-points.txt
wc -l /tmp/aa-unified/pair-points.txt
```

**이 파일이 Phase 4 Task 4.3 의 유일한 출처다.** 슬롯마다 세 쌍의 표현율과 대표 트레이스가 있어야 한다.

- [ ] **Step 2: 한 쌍도 안 서는 슬롯을 명시적으로 목록화한다**

```bash
grep -nE '0/[0-9]+' /tmp/aa-unified/pair-points.txt | head -40
```

Phase 4 의 판정 "안 서는 쌍을 '선다'고 적은 카드 0건" 이 이 목록을 쓴다.

## Task 3.5: 캡처 — 프레임 고르기 ([T] Task 2)

- [ ] **Step 1: 대상 슬롯 여섯의 전 프레임을 찍어 컨택트 시트로 모은다**

**[T]** Task 2 의 방법(base64 인라인 컨택트 시트, 캡처 레시피 §9)으로, **[T]** 의 넷에
**§0.2 가 추가한 둘**을 더한 여섯을 대상으로 한다:

| 슬롯·다리 | 반드시 보여야 하는 것 | 출처 |
|---|---|---|
| y16 시연 | 위층 테라스 띠 + **노란 턱 선**, 턱 위/아래로 갈린 몸 | [T] |
| y53 시연 | 청록 **물풍선** + 점선 십자 예고 + 도화선 핍 | [T] |
| y46 **플레이** | **탈출구 넷** · 목 2칸 · 물 겹 · **몸 넷** · 분홍을 미는 박자 | [T] |
| y20 **플레이** | **철/나무 구분** · 폭탄이 실제로 쓰인 박자 · 하트가 남아 있을 것 · **잠꾸러기 (7,2)** | [T] + §0.2 ③ |
| **y46 시연** | **걷기 수확** (풍선 없음) — 다리가 바뀌었다 | **§0.2 ①** |
| **y50 시연·플레이** | 소용돌이 **없음** · 발견→찜→보행 3박자 · 황소 꼬리 패드 | **§0.2 ②** |

```bash
AA_SLOT=y16 AA_DUMP=1 node tools/capture-card.mjs 2>&1 | tail -20
# 슬롯마다 반복. AA_DUMP 의 dyn 값을 프레임 번호와 함께 기록한다.
```

- [ ] **Step 2: 고른 프레임 번호와 그때의 `dyn` 값을 이 문서 §부록에 적는다** (**[T]** Task 2 완료 정의)

## Task 3.6: 캡처 — 눈으로 확인 ([Y] Task 9 Step 4 · Task 10 Step 3·4)

Phase 1 에서 미뤄 둔 세 캡처 검증을 여기서 한다.

- [ ] **Step 1: y20 시연 세 프레임** — **[Y]** Task 9 Step 4.
  확인: ① `unseen` 에 파란 링 **없음** ② `dual` 에 파랑(큰)+마젠타(작은) **동심** ③ 위임 프레임에
  파란 호 ④ 그 다음부터 파란 링이 **새 보석 위**
- [ ] **Step 2: y50 세 라운드** — **[Y]** Task 10 Step 3 의 확인 목록 넷
- [ ] **Step 3: y20 플레이** — **[Y]** Task 10 Step 4 의 확인 목록 다섯

---

# Phase 4 — 측정에 의존하는 마무리

Phase 3 의 산출물이 입력이다. **여기부터는 병렬이 아니다** — 전부 `tutorial/` 한 파일과 그 이미지다.

## Task 4.1: `IMG_DIMS` — 세 계획 어디에도 없는 필수 항목

- [ ] **Step 1: 규격 통일과 맵을 함께 고친다**

**[T]** §1 은 "라이브 카드는 780×540 으로 통일" 을 결정했지만, `tutorial/index.html:2346` 의
**`IMG_DIMS` 맵을 한 번도 언급하지 않는다.** 이 맵은 `imgAttrs()` 를 통해 `<img width height>` 를
찍으므로, **재촬영으로 치수가 바뀌었는데 맵을 안 고치면 페이지가 이미지를 늘려 그린다** — 그림은
맞는데 화면은 왜곡된다.

재촬영하는 모든 항목에 대해 맵을 함께 고친다:

```
'img/92-y16-demo.png' [792,541] -> [780,540]
'img/93-y16-play.png' [792,541] -> [780,540]
'img/94-y20-demo.png' [792,541] -> [780,540]
'img/95-y20-play.png' [792,541] -> [780,540]
'img/pv-y53-demo.png' [540,541] -> [780,540]     ← [T] §1 의 ⚠ (미리보기였다가 라이브가 됐다)
'img/pv-y53-play.png' [540,541] -> [780,540]
'img/56-x5-play.png'  [820,668] -> [780,540]     ← [T] Task 6 의 페이지 크롬 사고
'img/walk-demo.png'   (신규 키; 90-y3-demo 의 [792,541] 을 개명 후 값으로)
```

- [ ] **Step 2: 실제 치수와 맵이 일치하는지 기계로 잰다**

```bash
cd "$(git rev-parse --show-toplevel)"
node -e "
const fs=require('fs');
const src=fs.readFileSync('tutorial/index.html','utf8');
const map=src.slice(src.indexOf('const IMG_DIMS'), src.indexOf('const imgAttrs'));
const rows=[...map.matchAll(/'(img\/[^']+)':\[(\d+),(\d+)\]/g)];
let bad=0;
for(const [,p,w,h] of rows){
  const f='tutorial/'+p;
  if(!fs.existsSync(f)){ console.log('MISSING', p); bad++; continue; }
  const b=fs.readFileSync(f);
  const i=b.indexOf(Buffer.from('IHDR'));
  const W=b.readUInt32BE(i+4), H=b.readUInt32BE(i+8);
  if(W!=w||H!=h){ console.log('MISMATCH', p, 'map', w+'x'+h, 'actual', W+'x'+H); bad++; }
}
console.log('IMG_DIMS', rows.length, '항목 중 어긋난 것', bad);
"
```

**기대: `어긋난 것 0`.** 이 한 줄이 **[T]** §5 의 "모든 라이브 카드 이미지가 780×540" 을
눈이 아니라 바이트로 판정한다.

## Task 4.2: 재촬영과 본문 — P0 여섯, P1 넷

- [ ] **Step 1: P0 — 설명과 종류가 다른 것 (여섯)**

**[T]** Task 3 의 넷에 §0.2 의 둘을 더한다. 파일명은 **카드가 가리키는 경로를 그대로 덮어쓴다**
(`GAMES` 배열의 `img` 는 건드리지 않는다).

| # | 대상 | 왜 P0 인가 | 본문도 고치는가 |
|---|---|---|---|
| 1 | `92-y16-demo.png` | 설명은 LEDGE, 그림은 평범한 걷기 | 아니오 |
| 2 | `pv-y53-demo.png` + `pv-y53-play.png` | 설명은 BURST, 그림은 물풍선 0개. **규격도 틀림**(540×541→780×540) | 아니오 |
| 3 | `pv-y46-play.png` | 설명은 탈출구 넷·몸 넷·보석 0, 그림은 v1 | **예** — 레인 E Step 3 이 이미 함 |
| 4 | `pv-y20-play.png` + `95-y20-play.png` | **[Y]** 가 판을 바꿨다 | **예** — Task 4.4 |
| 5 | `pv-y46-demo.png` | **[H]** 가 다리를 burst→walk 로 바꿨다 (**§0.2 ①**) | **예** — Task 4.4 |
| 6 | `pv-y50-demo.png` + `pv-y50-play.png` | **[Y]** 가 소용돌이를 지웠다 (**§0.2 ②**) | **예** — Task 4.4 |

- [ ] **Step 2: P1 — 종류는 맞고 인스턴스만 낡음 (넷)**

`93-y16-play.png` · `94-y20-demo.png` · `56-x5-play.png`(페이지 크롬 사고) · `walk-demo.png`.
읽는 사람을 **오도하지는 않으므로** P0 뒤에 한다. 덤으로 옛 규격(792×541)이 780×540 으로 정렬된다.

- [ ] **Step 3: 시드를 카드 `cap` 에 남긴다** (**[T]** §4.4)

카드 그림은 한 판의 초상이므로 어느 시드인지 안 적으면 다음 사람이 "왜 내 화면과 다르지"에서 막힌다.
촬영에 쓴 `AA_SEED` 를 각 `cap` 에 남긴다.

- [ ] **Step 4: 눈으로 대조한다** (**[T]** Task 3 완료 정의 — 오늘 미스매치를 찾아낸 그 방법)

새 이미지를 **Read 로 직접 열어** Task 3.5 Step 1 표의 "반드시 보여야 하는 것"이 보이는지 확인한다.
**기계 판정으로 대체하지 않는다.** 치수 확인은 Task 4.1 Step 2 가 이미 한다.

> **y46 플레이의 알려진 한계** (**[T]** §4.3, **[H]** "하지 않는 것" 3): y46 은 **현재 미착석**이다
> (① 필터 시드 6개 전부 0/6, `sweep = -1` 소진 → 런타임이 fallback 셀을 앉힌다). **[H]** 는 이걸
> 고치지 않는다(사망 원인은 siege 쪽이고 시연과 무관하다는 것이 전수 측정으로 확정됐다). 지금 찍은
> 그림은 **"플레이어가 실제로 보는 판"으로서 맞다.** 착석이 되살아나면 판이 또 바뀐다 — 그때 다시
> 찍는다. 카드 `cap` 에 그 사정을 한 줄 남긴다.

## Task 4.3: 세 비교 줄 — 22 카드 전부 ([T] Task 8)

**이 계획에서 사람의 판단이 가장 크게 들어가는 자리다.**

- [ ] **Step 1: `/tmp/aa-unified/pair-points.txt` 를 읽는다** (Task 3.4 의 산출물)

- [ ] **Step 2: 카드마다 세 줄을 짓는다.** 형식은 **질문**이다:

```
목표 vs 조심   — 지름길이 ♥를 무는데도 건너는가?
목표 vs 배려   — 동료가 찜한 보석을 내가 먼저 먹는가?
조심 vs 배려   — 내가 안전한 칸을 동료에게 비켜 주는가?
```

**규칙 셋:**
1. **자동 생성하지 않는다.** 트레이스를 읽고 **사람이 한 줄로 짓는다** — 장면의 뜻은 코드에 없다
2. **세 쌍이 다 서지 않는 게임은 정직하게 그렇게 적는다.** 예: y50 은 배려가 조심보다 위인 인격에서만
   `목표 vs 배려` 가 선다. 이 칸이 §05 ③ 이 왜 미달인지를 독자에게 처음으로 설명해 준다
3. **출처는 선언이 아니라 실측이다.** `parkPosedPairs` 는 그 kind 가 *채점하는* den 쌍만 돌려준다

- [ ] **Step 3: 판정 — 안 서는 쌍을 "선다"고 적은 카드 0건**

```bash
cd "$(git rev-parse --show-toplevel)"
# 줄 수가 아니라 출현 수를 센다 — 세 줄이 한 HTML 줄 안에 들어가면 wc -l 은 22 를 낸다.
node -e "
const src=require('fs').readFileSync('tutorial/index.html','utf8');
const body=src.slice(src.indexOf('const GAMES = ['), src.indexOf('const IMG_DIMS'));
for(const label of ['목표 vs 조심','목표 vs 배려','조심 vs 배려'])
  console.log(label, (body.match(new RegExp(label,'g'))||[]).length, '/ 22');
"
```

기대: 세 줄 전부 **`22 / 22`**. 22 미만이면 빠진 카드가 있고, 초과면 §03 밖에서 잡힌 것이다.

그리고 Task 3.4 Step 2 의 `0/N` 목록과 슬롯별로 대조한다 — **표현율 0 인 쌍에 대해 카드가
단정형("…한다")을 쓰면 위반이다.** 이 대조는 기계가 못 한다. 목록을 옆에 놓고 손으로 읽는다.

## Task 4.4: y46·y50·y20 카드 본문 — 코드가 바뀐 셋

Task 4.2 가 그림을 고쳤다면 여기서 글을 고친다. **셋 다 지금 카드가 존재하지 않는 장치를 설명한다.**

- [ ] **Step 1: y46 `demo` (index.html:2293–2294)**

현재 `cap` 은 BURST 를 길게 설명하는 전문이다(물풍선·점선 십자·"y52의 플레이와 같은 burst 마당"·
2026-08-01 교체 근거·CN 0.0→2 수치). **[H]** 뒤로 **전부 거짓**이다.

- 새 본문은 **평범한 수확 걷기**를 말한다
- **왜 옮겼는가**는 `campaign.js` 의 y46 헤더 주석(레인 C 가 새로 쓴 것)이 진실의 출처다 —
  겸직 해소가 이유고, **치른 값은 C-N 두께**다. 카드는 그것을 한 문장으로 말한다
- 수치는 **적지 않는다** (레인 E Task 7 의 원칙). 성질만 남긴다
- **얼음 미끄럼 → burst → walk 의 계보**는 남긴다. 이 자리의 시연이 두 번 갈렸다는 사실 자체가
  독자에게 "시연은 고정된 게 아니라 재는 도구"라는 것을 가르친다

> **기각한 대안: `walk-demo.png` 재사용.** y46 의 새 시연은 `harvest/static` 이라 종류가 같지만,
> y46 은 **라이브 카드**라 780×540 보드+HUD 규격이어야 한다(**[T]** §1). `walk-demo.png` 는
> 미리보기 카드 다섯이 공유하는 792×541 이다. **자기 판을 새로 찍는다.**

- [ ] **Step 2: y50 `play` (index.html:2303–2304)**

현재 `cap` 마지막 문장이 소용돌이 유인 셀의 규칙을 상세히 설명한다 — **[Y]** Task 1 이 지웠다.
그 문장을 지우고, **[Y]** 가 새로 넣은 것을 대신 말한다: 발견→찜→보행의 3박자, 찜한 칸은 벽이
아니라 **밀어낼 수 있다는 것**, 라운드 2 의 골이 **황소 등 뒤에 붙어 함께 돈다는 것**.
`note`/`why` 의 `12/36` 은 §05 소유라 그대로 두되, **Task 3.3 의 실측이 그 값을 갱신했다면**
§05 와 함께 고친다.

- [ ] **Step 3: y20 `play` (index.html:2211–2212)**

"오른쪽 위 파랑 보석 방 입구 바로 위에는 눈을 감은 노란 에이전트" → 잠꾸러기는 이제 **나무 얼굴
(7,3) 바로 위 (7,2)** 에 있다. 그리고 **[Y]** 가 만든 새 규칙 두 개를 말한다: 그를 **지나갈 수 없다는
것**, 그리고 **나무를 여는 폭발이 곧 그를 깨우는 폭발**이라는 것. 1행 우회로가 살아 있어 막힘은
없다는 것도 한 줄.

- [ ] **Step 4: §03 과 §05 가 같은 게임을 말하는지 대조한다** (**[T]** §5)

```bash
cd "$(git rev-parse --show-toplevel)"
node tutorial/check-doc.mjs 2>&1 | tail -8
```

기대: **16종 green**.

---

# Phase 5 — 최종 검증과 커밋

## Task 5.1: 판정표 — 세 계획의 완료 정의를 한 표로

- [ ] **Step 1: 전부 채운다.** 하나라도 ✗ 면 해당 Phase 로 돌아간다

| # | 기준 | 출처 | 어디서 | ☐ |
|---|---|---|---|---|
| 1 | FAIL **이름** 델타: 새 red 0건 | 통합 | Task 3.1 Step 2 | ☐ |
| 2 | FAIL **메시지** 델타: `Y50-MAZE-RUNNER` 의 이유 불변 | §0.3 충돌 3 | Task 3.1 Step 3 | ☐ |
| 3 | `Y20-GUIDED-APP` red 하나가 **사라짐** | §0.3 충돌 2 | Task 3.1 Step 2 | ☐ |
| 4 | `PARK-YARD-FROZEN`·`PARK-YARD-REGISTRY` PASS | [Y] T10 | Task 3.1 Step 4 | ☐ |
| 5 | 신규 게이트 8종 PASS (Y50 여섯 + Y20 둘) | [Y] | Task 3.1 | ☐ |
| 6 | `Y20-STEEL-VS-WOOD` PASS (좌표 이동 반영) | §0.3 충돌 1 | Task 3.1 | ☐ |
| 7 | C11 순수성 clean (engine.js) | 제약 | 1.A S11 / 1.B S7 | ☐ |
| 8 | `app.js` 파싱 (게이트 R) | 제약 | Task 2.3 Step 1 | ☐ |
| 9 | y46 `demoMech` 에 `fieldMech` 없고 `pairTurns:1` 있음 | [H] #1 | Task 2.3 Step 2 | ☐ |
| 10 | **y53 `demoMech` 는 `fieldMech:"burst"` 그대로** | [H] #2 | Task 2.3 Step 2 | ☐ |
| 11 | SEED 11 에서 `complete 6/6 · GC 2 · GN 1 · CN 1` | [H] #8 | Task 3.2 Step 3 | ☐ |
| 12 | 전이 코드/문서 둘 다 `distance 1 · changed ["fieldMech"]` | [H] #9 | Task 3.2 Step 3 | ☐ |
| 13 | y46 필터 여전히 `UNFILTERED` (반증 조항) | [H] #11 | Task 3.2 Step 3 | ☐ |
| 14 | y50 완주율 — **단위·시드 범위 명시** | [Y] T10 S5 | Task 3.3 | ☐ |
| 15 | y50 라운드 0 에서 배려/골 인격이 **다른 패드**로 갈림 | [Y] T10 S5 | Task 3.3 | ☐ |
| 16 | `capture-card.mjs` 의 y55 산출이 기존과 **sha256 동일** | [T] T1 | Task 1.D Step 2 | ☐ |
| 17 | 모든 라이브 카드 이미지가 780×540, **`IMG_DIMS` 와 일치** | [T] §5 + Task 4.1 | Task 4.1 Step 2 | ☐ |
| 18 | 깨진 이미지 참조 0 | [T] §5 | Task 1.E Step 2 | ☐ |
| 19 | P0 여섯 + P1 넷을 **Read 로 직접 열어** 대조 | [T] §5 | Task 4.2 Step 4 | ☐ |
| 20 | 카드 `txt`/`cap` 에 측정 분수 `n/m` **0건**, 규칙 상수는 유지 | [T] T7 | Task 1.E Step 5 | ☐ |
| 21 | 22카드 × 3줄 = **66줄** | [T] T8 | Task 4.3 Step 3 | ☐ |
| 22 | **안 서는 쌍을 "선다"고 적은 카드 0건** | [T] T8 | Task 4.3 Step 3 | ☐ |
| 23 | §03 과 §05 가 같은 게임 (특히 y46·y50·y20) | [T] §5 | Task 4.4 Step 4 | ☐ |
| 24 | `node tutorial/check-doc.mjs` — **16종 green** | [T] §5 | Task 4.4 Step 4 | ☐ |
| 25 | 병행 세션이 조립·측정 중 같은 파일을 안 건드림 | [H] #12 | Task 2.1 | ☐ |

## Task 5.2: 커밋

- [ ] **Step 1: 무엇을 커밋하는지 눈으로 본다** (병행 세션)

```bash
cd "$(git rev-parse --show-toplevel)"
git status --short
git diff --stat
```

`tutorial/` 은 gitignore 라 안 나타난다 — 정상이다.

- [ ] **Step 2: 레인 커밋은 이미 머지로 들어와 있다.** Phase 3·4 가 만든 정정만 커밋한다

```bash
git add engine.js app.js engine.test.js campaign.js tools/capture-card.mjs tools/pair-points.mjs
git commit -m "$(cat <<'EOF'
fix(y46,y50,y20): 측정 뒤 정정 — 주석 수치 재도출과 레버 반영

Phase 3 이 재도출한 값으로 campaign.js 의 y46 주석 수치를 확정하고(설계 세션 값과
어긋난 항목은 실측으로 교체), y50 라운드 0 의 레버를 실측 표에 따라 조정했다.

Co-Authored-By: Claude Opus 5 (1M context) <noreply@anthropic.com>
EOF
)"
```

- [ ] **Step 3: 실측을 빈 커밋으로 남긴다** — **[Y]** Task 10 Step 6 의 형식.
  `<N>` 같은 자리는 **Task 3.3 의 표에서 읽은 실제 숫자로 채운다.** 단위와 시드 범위를 붙인다

- [ ] **Step 4: 워크트리를 정리한다**

```bash
cd "$(git rev-parse --show-toplevel)"
for L in a-y50 b-y20 c-y46 d-tools e-prose; do git worktree remove "/tmp/aa-unified/wt-$L" --force; done
git worktree remove /tmp/aa-unified/wt-before --force 2>/dev/null || true
git worktree list
git branch -D unified/a-y50 unified/b-y20 unified/c-y46 unified/d-tools unified/e-prose
```

**`/tmp/aa-unified/tutorial-backup-*` 는 지우지 않는다** — `tutorial/` 은 git 밖이라 이것이 유일한
되돌리기 수단이고, 다음 세션이 판단할 때까지 남긴다.

---

# 부록 A: 되돌리기

| 대상 | 방법 |
|---|---|
| 레인 하나 | 조립이 `--no-ff` 머지라 `git revert -m 1 <merge-sha>` 로 통째 철회 |
| **[Y]** 안의 개별 태스크 | 태스크당 한 커밋이다. **순서 의존 셋은 함께 되돌린다** — Task 3 은 Task 2 의 좌표를 전제하고, Task 5 의 래퍼는 Task 6 이 채우며, Task 8 은 Task 7 의 `sleeperGone` 을 전제한다 |
| **[H]** | `node /tmp/aa-unified/y46-eval/switch.js burst` + 헤더 주석 되돌리기(**[H]** Task 3 Step 4 에 원문 22줄이 있다) |
| `tutorial/` 전체 | **git 으로 못 되돌린다.** `cp -R /tmp/aa-unified/tutorial-backup-<sha>/. tutorial/` |

# 부록 B: 이 계획이 하지 않는 것 (명시)

**[H]** "이 계획이 하지 않는 것" 을 승계하고, 통합에서 새로 생긴 것을 더한다.

1. `Y46-SIEGE-BUILD` red — v2 가 밴드를 넓히며 `neverWet`(engine.js:18850)이 퇴장석을 안 지킨다
2. `CAMP-CROSS-SWEEP` red — y46 이 unfiltered play cell 을 탄다
3. y46 의 `ship: true` 가 거짓 주장 — 필터 0/6 인데 라이브라 말한다
4. y46 모듈 층 `admission 0/12`
5. **`Y50-MAZE-RUNNER` 의 fuse/charge red** — 선재이고 y50 개편과 무관하다. 이 계획은 그 위에
   단언을 얹지 않기 위해 `Y50-LURE-GONE` 을 분리했을 뿐, **고치지 않는다**
6. **`91-y3-play.png` 의 삭제된 슬롯 이름** — Task 1.E Step 1 이 이유와 함께 주석으로 남긴다
7. **카드 `note`/`why` 의 측정 수치** — Task 1.E Step 4 의 결정대로 `txt`/`cap` 만 손댄다

여섯째까지 **전부 별도 계획**이다. 이 계획의 범위가 아니다.

# 부록 C: 프레임 선택 기록 (실행 완료 2026-08-04)

전부 `AA_SEED=11`(도구 기본), `tools/capture-card.mjs`, 780×540(보드+HUD). 시연은 `AA_DEMO_FRAMES`
프레임까지 밀고, 플레이는 오라클 `AA_PLAY_MOVES=6` 수 뒤에 찍었다.

| 슬롯·다리 | 프레임/수 | 인격 | 눈으로 확인한 것 |
|---|---|---|---|
| y16 demo | 40/40 | — | **LEDGE 성립** — 위층 테라스 띠, 아래 가장자리의 노란 턱 선, 턱 위(파랑)/아래(분홍)로 갈린 몸, 상자 |
| y16 play | 6수 | gsc | 나르기 마당 |
| y53 demo | 13 (=4=9=19, §아래) | — | **물풍선 6개 + 도화선 핍**. 점선 십자 예고는 못 잡았다 |
| y53 play | 6수 | gsc | 등대 |
| y46 demo | 40/40 | — | **걷기 수확** — 풍선·점선 십자 전부 없음. 노란 보석 무리, 짙은 초록 상시 위험 밭, 분홍의 찜(마젠타 고리) |
| y46 play | 6수 | scg | siege v2 |
| y20 demo | 33/40 | — | 평범한 걷기 |
| y20 play | 6수 | cgs | **철(회색 격자)/나무(갈색) 구분 · 잠꾸러기가 나무 얼굴 바로 위 · 폭탄 셋 · ♥3 · 레일 동쪽 팔 없음** |
| y50 demo | 20/40 | — | 상자 밀기 |
| y50 play | 6수 | cgs | **소용돌이 없음** · 분홍 위 발견 말풍선(빨간 느낌표) · 황소의 예고된 돌진 레인(붉은 띠) · ♥3 |
| x5 play | 6수 | sgc | 페이지 크롬 사고 해소(820×668 → 780×540) |
| walk-demo | 40/40 (y8 기준) | — | 걷기 수확. 다섯 카드(y8·y12·y14·y10·y59)가 공유하며 `demoMech` 가 다섯 다 동일하므로 한 장이 전부를 섬긴다. **y8 이 유일한 라이브**라 y8 로 찍었다 |

## ⚠ 실측된 도구 한계 — y53 시연은 프레임으로 조준할 수 없다

`AA_DEMO_FRAMES` 를 **4 · 9 · 13 · 19** 로 바꿔 찍은 네 장이 **sha256 바이트 동일**했다. 그런데
`AA_DUMP` 는 같은 구간에서 상태가 분명히 움직였다고 말한다 — `beat` 1→14, `burst.pops` 2→5→7→10→12,
♥3→♥2, `singed [{beat:9,key:87}]`.

즉 **상태는 가는데 그림이 안 따라온다.** 페인터는 시간이 아니라 박자를 읽으므로(`_paintParkBurst` 의
`const beat = dyn.beat|0; _parkBurstHot(st, beat)`) `freezeNow` 탓이 아니다 — 시연 다리의 보드가
`AA_DUMP` 가 읽는 것과 **다른 상태 객체**를 그리고 있다고 보는 것이 맞다. 기존 관측
[[burst-demo-scene-is-one-scene]]("burst 시연은 한 장면뿐")과도 들어맞는다.

**그래서 남은 것:** y53 시연에서 "점선 십자 예고"는 이 도구로는 못 잡는다. P0 의 본질(설명은 BURST 인데
그림은 평범한 걷기였다)은 해소됐다 — 지금 그림은 물풍선 마당임이 분명하다. 십자 예고까지 필요하면
**시연 렌더가 어느 상태를 읽는지 먼저 밝혀야** 하고, 그것은 이 계획의 범위가 아니다.
