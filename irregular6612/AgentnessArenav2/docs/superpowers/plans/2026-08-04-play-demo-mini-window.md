# 플레이 화면 시연 미니 창 · 남은 턴 바 철거 — 실행 계획 (2026-08-04)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (권장) 또는
> superpowers:executing-plans. Steps 는 `- [ ]` 체크박스다.

**Goal:** HUD 옆판 y≈236 의 남은 턴 바를 걷어내고, 그 자리에 방금 본 시연이 3배속으로 되도는
216×216 미니 창을 세운다.

**Architecture:** 렌더 층 전용이다. `engine.js` 는 한 바이트도 안 바뀐다. 미니 창은 시연 보드를
공개 시드로 다시 지어 `E.parkStep` 으로 밟고, 한 프레임 안에서 **시연 → 축소복사 → 플레이** 순으로
두 번 그려 4404~5050줄짜리 `drawParkScene` 을 리팩터 0줄로 재사용한다. 전진은 `pulseLoop` 의
기존 80ms 리드로에 얹는다 — 새 타이머 체인은 만들지 않는다.

**Tech Stack:** 브라우저 전역 스크립트(`app.js`, 단일 `<script>`) · 순수 CommonJS(`engine.js`,
의존성 0) · `node:assert` 자체 러너(`engine.test.js`) · Playwright(`tools/lib/aa-page.mjs`)

**Spec:** `docs/superpowers/specs/2026-08-04-play-demo-mini-window-design.md`

---

## ✅ 완료 (2026-08-04) — main 브랜치

**13 Task 전부 완료.** 사용자 지시로 `feat/play-demo-mini-window` 대신 **main 위에서** 실행했다.
그래서 계획 본문이 베이스라인 ref 로 쓰는 `main` 은 전부 불변 SHA **`61bf67e`** 로 치환했다 —
main 위에서 작업하면 `main` 이 자기 자신을 가리켜 "엔진 무변경" 증명이 공허해진다.

- 기준 `61bf67e` → 최종 **`122cc87`** (커밋 11개)
- 실측 기록: `docs/superpowers/plans/2026-08-04-play-demo-mini-window-results.md`
- 두 STOP 모두 통과 — 게이트 공허성 확인 `EXIT=1`, 프레임 예산 p95 1.7~1.8ms (예산 80ms 의 약 2%)
- 최종 전체-브랜치 리뷰 지적 6건은 `122cc87` 로 반영, 범위 한정 재리뷰에서 6/6 ADDRESSED

**계획 본문에서 실측으로 드러난 오류 넷** (results 문서에 근거와 함께 기록):

1. `grep -E '^(FAIL|SHARDED)'` — 실제 형식은 `[s3] FAIL: …` 이라 **한 줄도 안 잡힌다**
2. 샤딩이 `PARK-REPLAY-BOARD-MATCHES-DEMO` 에 **도달하지 못한다** (shard5 가 선재 red 로 먼저 죽는다)
3. `replayLive` 는 배선 증인이 **못 된다** — 켬·끔 양쪽 다 `true`. 진짜 증인은 인덱스 전진
4. 손으로 미는 루프의 `m.paused = false` 초기화가 갈림길에서 **영원히 재멈춤**을 만든다

**병합 대기.** 병행 워크트리(`feat/cn-disjointness`)의 작업이 끝나면 함께 main 으로 합친다.

---

## Global Constraints

- **`engine.js` 를 수정하지 않는다.** 이 계획의 어떤 태스크도 그 파일을 건드리지 않는다.
  (따라서 C11 원문 스캔 게이트는 이 작업의 사정권 밖이다.)
- **PARK-ZERO-TEXT.** 보드·HUD 캔버스에 글자를 그리지 않는다. 새 페인터에 `fillText` ·
  `strokeText` 를 쓰지 않는다. 리포트 화면만 예외이고 이 계획은 리포트를 안 건드린다.
- **C1.** 미니 창은 **공개 상태만** 읽는다. 숨은 인격 순서(`t.persona`)를 화면에 어떤 형태로도
  내보내지 않는다.
- **표시 전용.** 미니 창은 엔진/캠페인 상태를 **읽기만** 한다. 채점·판독·`P.st` 어디에도 쓰지 않는다.
- **`app.js` 는 단일 `<script>` 다.** 문법 오류 하나면 전 상호작용이 죽는다. **모든 편집 뒤
  `node --check app.js` 를 돌린다.**
- **커밋 메시지는 한국어**, 제목은 `타입(범위): 무엇을 왜` 형식. 본문에 근거를 남긴다.
- **수치에는 단위와 시드 범위를 붙인다.** "표현율 40/40" 이 아니라 "seed 1..40 에서 40/40".

### 이 계획이 TDD 를 뒤집는 이유 (의도적)

superpowers 기본형은 테스트 먼저다. 이 계획은 **사용자 지시로** 구현을 Phase 1 에 몰고 평가를
Phase 3 으로 미룬다. TDD 가 사는 성질 하나 — *"이 테스트가 정말 무언가를 잡는가"* — 는
**Phase 2 의 red 확인 절차**로 대신 산다: 새 게이트를 쓴 뒤 반드시 **구현 전 SHA 로 되감아
red 임을 확인**하고, 그 확인이 끝난 게이트만 근거로 쓴다. 이 저장소는 "새 바가 green 이면 원래
green 이었는지를 먼저 재라"를 이미 값비싸게 배웠다.

---

## File Structure

| 파일 | 책임 | 이 계획에서 |
|---|---|---|
| `app.js` | 렌더 + 입력 | **수정** — 턴 바 철거, 미니 창 상태·전진·페인터 2개·배선 |
| `engine.test.js` | 게이트 | **수정** — 게이트 2개 추가 |
| `tools/lib/aa-page.mjs` | Playwright 부팅 헬퍼 | **수정** — 미니 옵트아웃 플래그, 낡은 주석 정정 |
| `tools/capture-card.mjs` | 도감 카드 캡처 | **수정** — `AA_REPLAY` 환경변수, 낡은 머리말 정정 |
| `tools/capture-y55.mjs` | y55 전용 캡처 | **수정** — 낡은 머리말 정정 |
| `docs/.../2026-07-30-park-legibility-design.md` | D1 원설계 | **수정** — 철회 메모 |
| `README.md` | 공개 설명 | **수정** (Task 13) — 공정성 근거 |
| `engine.js` | 게임 로직 | **불변** |
| `agent_harness.js` | 에이전트 인터페이스 | **불변** (spec §3) |

`app.js` 안의 새 코드는 **두 자리**에만 들어간다. 흩뿌리지 않는다.

1. **상수 + 상태 + 구동** — `startParkDemo`(app.js:584) 위, 데모 드라이버 구역.
2. **페인터 두 개** — `_parkGaugeMarks` 끝(app.js:9898)과 `/* ==== PARK TUTORIAL RENDER` 배너
   사이. 이 경계는 Phase 2 의 ZERO-TEXT 게이트가 원문 슬라이스 앵커로 쓴다.

---

# Phase 1 — 구현 (여기서는 평가하지 않는다)

이 구간에서 **스위트를 돌리지 않는다.** `node --check app.js` 만 돌린다. 측정은 전부 Phase 3 이다.

---

### Task 1: 남은 턴 바를 철거하고, 그것을 인용하던 문서 셋을 정정한다

**Files:**
- Modify: `app.js:9787-9817` (삭제) + 그 자리에 철회 메모
- Modify: `tools/capture-card.mjs:8`
- Modify: `tools/capture-y55.mjs:3`
- Modify: `tools/lib/aa-page.mjs` (`captureDecisionFrame` 머리 주석)
- Modify: `docs/superpowers/specs/2026-07-30-park-legibility-design.md` (D1 절 + HUD 배치표)

**Interfaces:**
- Produces: `drawParkHUD` 의 y≥180 이 **완전히 빈 자리**가 된다. Task 5 의 미니 창이 (12,200)에
  들어갈 수 있는 근거다.

- [ ] **Step 1: 지우기 전 상태를 못 박는다**

```bash
cd "$(git rev-parse --show-toplevel)"
git rev-parse HEAD          # 이 SHA 를 적어 둔다 — Phase 2 의 red 확인에 쓴다
node --check app.js && echo "BASELINE SYNTAX OK"
sed -n '9787,9817p' app.js  # 지울 블록이 맞는지 눈으로 확인
```

기대: 마지막 명령이 `// THE TURN BUDGET (design 2026-07-30 D1)` 로 시작해 `  }` 로 끝난다.
아니면 **멈춰라** — 병행 세션이 줄 번호를 밀었다. `grep -n "THE TURN BUDGET" app.js` 로 다시 찾는다.

- [ ] **Step 2: 블록을 지우고 그 자리에 철회 메모를 남긴다**

`app.js` 의 9787~9817 (`// THE TURN BUDGET` 주석부터 그 블록의 닫는 `  }` 까지)을 **통째로 삭제**하고,
같은 자리에 아래를 넣는다. 형식은 바로 아래 `_paintParkHudClock` 철회 메모(app.js:9819~)를 따른다 —
무엇을·언제·왜·무엇이 대신 지고 있나.

```js
  // 남은 턴 바(설계 2026-07-30 D1, y=236)는 2026-08-04 에 제거되었다. 셋이 겹쳤다:
  // ① 캡이 60~260턴인데 실제 걸음은 10~40수라 한 판 내내 90% 넘게 채워진 채 앉아 있었다.
  // ② 짝이던 y=200 판 주기 박자 줄이 2026-08-03 에 먼저 철거되어 텅 빈 아래쪽 한복판에
  //    아이콘 머리도 없이 혼자 떠 있었다(하트엔 ♥, 목표 게이지엔 주민+보석 머리가 붙는다).
  // ③ 이름으로도 좌표로도 붙잡는 게이트가 하나도 없었다 — 측정되지 않는 표면이었다.
  // D1 의 계약(`reason:'cap'` 은 완주·죽음·소음과 구분되는 실제 종료 사유다)은 리포트
  // 화면이 계속 진다 — 거기서는 글자가 허용되므로 종료 사유가 그대로 읽힌다.
  // 이 자리는 이제 미니 시연 창이 쓴다(_parkReplayBlit, PARK_REPLAY_Y = 200).
```

- [ ] **Step 3: 문법 확인**

```bash
node --check app.js && echo "SYNTAX OK"
```

기대: `SYNTAX OK`.

- [ ] **Step 4: 이 바를 근거로 인용하던 문서 셋을 고친다**

**없는 것을 근거로 삼는 문서는 다음 사람의 시간을 버린다.** 세 곳 전부에서 "남은 턴"을 뺀다.

`tools/capture-card.mjs:8` — 현재:
```
// HUD 가 들어가야 관측자가 자기 하트·목표 게이지·남은 턴을 원리상 볼 수 있다 — 사람이 화면에서
```
로 고친다:
```
// HUD 가 들어가야 관측자가 자기 하트·목표 게이지를 원리상 볼 수 있다 — 사람이 화면에서
```

`tools/capture-y55.mjs:3` — 같은 문장이 있다. **똑같이** 고친다.

`tools/lib/aa-page.mjs` 의 `captureDecisionFrame` 머리 주석 — 현재:
```
// #board(540x540) + #hud(240x540)를 나란히 붙인 780x540. 하트·목표 게이지·판 주기 박자·
// 남은 턴이 전부 hud에 있으므로 board만 찍으면 관측자가 자기 하트를 원리상 못 본다
```
로 고친다:
```
// #board(540x540) + #hud(240x540)를 나란히 붙인 780x540. 하트·목표 게이지가 hud에 있으므로
// board만 찍으면 관측자가 자기 하트를 원리상 못 본다
```

- [ ] **Step 5: 원설계에 철회 메모를 단다**

`docs/superpowers/specs/2026-07-30-park-legibility-design.md` 의 `### D1 — HUD에 남은 턴 게이지 (F2)`
절 바로 아래에 넣는다:

```markdown
> **철회 (2026-08-04).** 이 게이지는 제거됐다. 근거는
> `docs/superpowers/specs/2026-08-04-play-demo-mini-window-design.md` §1.2 —
> 캡이 60~260턴인데 걸음은 10~40수라 거의 안 움직였고, 짝이던 D3 의 판 주기 박자 줄이
> 2026-08-03 에 먼저 철거되어 혼자 남았으며, 붙잡는 게이트가 하나도 없었다. D1 이 인용한
> y29 계약은 리포트 화면이 계속 진다. 그 자리(y=200~416)는 이제 미니 시연 창이 쓴다.
```

같은 파일의 HUD 배치표에서 `| **236** | **남은 턴 바** | D1 신규 |` 행을 아래로 바꾼다:

```markdown
| ~~236~~ | ~~남은 턴 바~~ → **미니 시연 창** (200~416) | D1 철회 · 2026-08-04 |
```

- [ ] **Step 6: 커밋**

```bash
git add app.js tools/capture-card.mjs tools/capture-y55.mjs tools/lib/aa-page.mjs \
        docs/superpowers/specs/2026-07-30-park-legibility-design.md
git commit -m "$(cat <<'EOF'
refactor(hud): 남은 턴 바를 걷어낸다 — 측정되지 않는 표면이었다

캡이 60~260턴인데 걸음은 10~40수라 한 판 내내 90% 넘게 채워진 채 앉아 있었고,
짝이던 y=200 판 주기 박자 줄은 2026-08-03에 먼저 철거되어 아이콘 머리도 없이
혼자 떠 있었으며, 이름으로도 좌표로도 붙잡는 게이트가 하나도 없었다.

D1의 계약(reason:'cap'은 실제 종료 사유다)은 리포트 화면이 계속 진다.

캡처 도구 셋이 공정성 근거로 "남은 턴"을 인용하고 있어 함께 고쳤다 — 없는 것을
근거로 삼는 문서는 다음 사람의 시간을 버린다.
EOF
)"
```

---

### Task 2: 미니 창의 상태와 보드 재건

**Files:**
- Modify: `app.js:56` (G 리터럴에 `parkMini` 키)
- Modify: `app.js:583` 근처 (`startParkDemo` 바로 위에 새 구역)

**Interfaces:**
- Produces:
  - `PARK_REPLAY_DIV: number` = 3, `PARK_REPLAY_HOLD_MS: number` = 900,
    `PARK_REPLAY_PX: number` = 216, `PARK_REPLAY_X: number` = 12, `PARK_REPLAY_Y: number` = 200
  - `_parkReplayBoard(t) -> board` — 태스크의 시연 보드 (Phase 2 게이트가 원문으로 잰다)
  - `_parkReplayStart() -> void` — 핸드오프에서 호출. `G.parkReplay` 를 세우거나 `null` 로 둔다
  - `_parkReplayRewind() -> void` — 한 바퀴 되감기
  - `G.parkReplay` 모양: `{ tid, makeBoard, moves, conflicts, P, i, paused, cue, nextAt, holdUntil }`
- Consumes: `E.parkStart`, `E.makeParkTask`, `E.makeParkBoard`, `C._parkCrossBoard`

- [ ] **Step 1: `G` 리터럴에 슬롯을 판다**

`app.js:56` 의 `parkAnim:` 줄 **바로 아래**에 넣는다:

```js
  parkReplay: null,      // 플레이 옆판의 미니 시연 리플레이 (표시 전용) — _parkReplayStart 참조.
```

- [ ] **Step 2: 상수와 구동 코드를 넣는다**

`app.js` 의 `function startParkDemo() {` (현행 584행) **바로 위**에 아래 블록 전체를 넣는다.

```js
/* ==== MINI WATCH REPLAY (설계 2026-08-04) ==================================
   플레이 내내 옆판에서 되도는 시연. 사람만 기억에 의존하던 비대칭을 없앤다 — LLM 에이전트는
   대화 이력으로 시연 관측을 몇 번이든 되읽는데, 사람은 한 번 보고 외워야 했다. 미니 창은 새
   정보를 주는 것이 아니라 그 비대칭을 없앤다(하네스는 그래서 안 건드린다).
   표시 전용: 엔진/캠페인 상태를 읽기만 하고 채점·판독에 아무 입력도 주지 않는다. C1 무관 —
   공개 시드로 지은 보드와 공개 수열만 쓴다. */
const PARK_REPLAY_DIV = 3;          // 배속. 걸음 240ms -> 80ms = pulseLoop 리드로 주기와 같다.
                                  // PARK_FF_DIV(6)를 안 쓰는 이유: 40ms 걸음은 80ms 리드로가
                                  // 매 프레임 두 걸음씩 건너뛰어 툭툭 끊긴다.
const PARK_REPLAY_HOLD_MS = 900;    // 한 바퀴 끝에서 쉬는 시간 (루프 경계를 눈이 알아채는 데 필요)
const PARK_REPLAY_PX = 216;         // 창 한 변 (HUD 폭 240 - 좌우 여백 12씩)
const PARK_REPLAY_X = 12, PARK_REPLAY_Y = 200;   // hx 안 좌상단 — 철거한 턴 바 자리

// _parkReplayBoard(t): 시연이 밟은 것과 **같은 관례**로 보드를 다시 짓는다.
// startParkTaskDemo(app.js)의 그 줄과 반드시 같아야 한다. 원문 주석이 사고 이력을 적어 뒀다:
// makeParkTask 는 P1 모듈 시연 다리를 못 만들어서 xs 의 boxpad 셀에서 상자 없는 판을 조용히
// 지었고, 시연이 보이지 않는 소코반 수순을 재생했다. PARK-REPLAY-BOARD-MATCHES-DEMO 가 이
// 표현식을 원문으로 잰다 — 여기를 고치면 그 게이트도 같이 고쳐야 한다.
function _parkReplayBoard(t) {
  return t.crossing ? C._parkCrossBoard(t.tile.kind, t.demoCell)
                    : E.makeParkTask(t.tile.kind, t.demoCell);
}

// _parkReplayRewind(): 보드를 새로 지어 루프를 처음으로 되감는다.
function _parkReplayRewind() {
  const m = G.parkReplay;
  if (!m) return;
  m.P = E.parkStart(m.makeBoard());
  m.i = 0; m.paused = false; m.cue = null; m.holdUntil = 0; m.nextAt = 0;
}

// _parkReplayStart(): 핸드오프(finishParkDemo / finishParkTaskDemo)에서 부른다.
// 태울 수 없는 자리면 G.parkReplay 를 null 로 둔다 — 그리는 쪽은 null 을 그냥 건너뛴다.
function _parkReplayStart() {
  G.parkReplay = null;
  const run = G.campaign;
  if (!run || !run.park) return;
  const t = run.park.task;
  let tid, makeBoard, demo;
  if (t) {
    // M7 관측자 에피소드는 시연이 '같은 판'의 앞부분이다. 미니가 플레이어 자신의 판을
    // 재생하게 되어 같은 그림이 둘 뜬다 — 그건 참조가 아니라 혼선이다.
    if (t.observer) return;
    demo = t.demo;
    tid = 't:' + t.tile.id;
    makeBoard = () => _parkReplayBoard(t);
  } else {
    const pk = run.park;
    demo = pk.demo;
    tid = 'capstone:' + pk.demoSeed;
    makeBoard = () => E.makeParkBoard(pk.demoSeed);
  }
  if (!demo || !demo.moves || !demo.moves.length) return;
  G.parkReplay = { tid, makeBoard, moves: demo.moves,
                 // 갈림길 = 기록된 블라인드 쌍 시상 턴 (1-based). 라이브 시연과 같은 출처다.
                 conflicts: new Set((demo.awards || []).map(w => w.turn)),
                 P: null, i: 0, paused: false, cue: null, nextAt: 0, holdUntil: 0 };
  _parkReplayRewind();
}

// _parkReplayTid(): 지금 화면이 어느 에피소드인가. G.parkReplay.tid 와 다르면 그 미니는 낡은
// 것이므로 버린다. 이게 없으면 허브를 돌아 다른 셀에 들어갔을 때 **이전 판의 시연**이 옆에서
// 돌 수 있고, 이 게임에서 "조용히 다른 공원을 보여주는 것"은 가장 나쁜 실패다.
function _parkReplayTid() {
  const run = G.campaign;
  if (!run || !run.park) return null;
  const t = run.park.task;
  return t ? 't:' + t.tile.id : 'capstone:' + run.park.demoSeed;
}
```

- [ ] **Step 3: 핸드오프 두 곳에서 부른다**

`finishParkDemo`(현행 761행)의 `G.parkAnim = { mode: 'game', cue: null, ceremony: Date.now(), awaitInput: true };`
**바로 아래**에 넣는다:

```js
  _parkReplayStart();           // 옆판의 미니 시연 리플레이 (표시 전용)
```

`finishParkTaskDemo`(현행 854행)에도 같은 줄을 넣는다 — `G.parkAnim = { mode: 'game', task: true, ... };`
할당 **바로 아래**, `if (scene) {` **위**다.

- [ ] **Step 4: 문법 확인**

```bash
node --check app.js && echo "SYNTAX OK"
```

기대: `SYNTAX OK`.

- [ ] **Step 5: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(hud): 미니 시연 창의 상태와 보드 재건

시연 보드를 공개 시드로 다시 짓는다. 재건 표현식은 startParkTaskDemo의 그 줄과
같아야 한다 — makeParkTask가 xs의 boxpad 셀에서 상자 없는 판을 지어 보이지 않는
소코반 수순을 재생한 사고가 있었다.

tid를 함께 실었다. 허브를 돌아 다른 셀에 들어갔을 때 이전 판의 시연이 옆에서
도는 것을 막는다 — 조용히 다른 공원을 보여주는 것이 이 게임의 가장 나쁜 실패다.

M7 관측자 에피소드는 끈다: 시연이 같은 판의 앞부분이라 같은 그림이 둘 뜬다.
EOF
)"
```

---

### Task 3: 전진 — 새 타이머 체인 없이

**Files:**
- Modify: `app.js` (Task 2 가 만든 구역 끝, `_parkReplayTid` 아래)

**Interfaces:**
- Consumes: `PARK_REPLAY_DIV`, `PARK_REPLAY_HOLD_MS`, `G.parkReplay`, `_parkReplayRewind`,
  `_parkReplayTid`, `PARK_STEP_MS`(app.js:264), `PARK_PAUSE_MS`(app.js:264), `parkCueFor`(app.js:1417)
- Produces: `_parkReplayAdvance() -> void` — 한 번 부를 때 최대 한 걸음 전진

- [ ] **Step 1: `_parkReplayAdvance` 를 넣는다**

Task 2 블록의 마지막(`_parkReplayTid` 함수) **바로 아래**에 넣는다.

```js
// _parkReplayAdvance(): 미니 루프를 한 걸음 전진시킨다. **새 타이머 체인을 만들지 않는다** —
// app.js:618 이 적어 뒀듯 "두 번째 체인이 바로 허브를 떠날 때 유령 프레임을 남긴 그 버그"다.
// pulseLoop 이 플레이 중 이미 80ms 마다 draw() 를 부르므로 거기 얹고, 다음 걸음 시각(nextAt)만
// 벽시계로 든다.
//
// 한 프레임에 **한 걸음만** 간다. 밀린 시간을 몰아서 따라잡지 않는다 — 시연은 수순 자체가
// 정보라 프레임 스킵이 곧 정보 손실이다. 효과 상한은 리드로 주기(80ms)이고, 걸음 목표도
// 80ms 라 사실상 3배속이며, 프레임이 밀리면 그만큼 느려질 뿐 걸음을 건너뛰지는 않는다.
function _parkReplayAdvance() {
  const m = G.parkReplay;
  if (!m) return;
  if (m.tid !== _parkReplayTid()) { G.parkReplay = null; return; }   // 낡은 에피소드의 미니는 버린다
  if (!m.P) return;
  const now = Date.now();
  if (now < m.nextAt) return;
  // 한 바퀴 끝: 수열을 다 썼거나 시연이 먼저 끝났다. 라이브 시연도 같은 두 조건으로
  // 멈춘다(app.js:681) — 같은 판정을 쓴다.
  if (m.i >= m.moves.length || m.P.over) {
    if (!m.holdUntil) { m.holdUntil = now + PARK_REPLAY_HOLD_MS; return; }
    if (now >= m.holdUntil) _parkReplayRewind();
    return;
  }
  // 갈림길 박자: 라이브 시연과 같은 자리에서 멈춘다(시상 턴은 1-based = i+1). 이 게임은
  // 갈림길에서의 선택이 숨은 순서를 흘리는 것에 관한 것이라, 균일 속도로 밀면 루프가
  // 흐릿한 산책으로 뭉개진다. 새 정보는 아니다 — 라이브 시연이 이미 여기서 멈춘다.
  if (m.conflicts.has(m.i + 1) && !m.paused) {
    m.paused = true;
    m.cue = { pause: true, conflict: true };
    m.nextAt = now + PARK_PAUSE_MS / PARK_REPLAY_DIV;
    return;
  }
  m.paused = false;
  const from = { ...m.P.st.pos[0] }, n0 = m.P.st.fx.length;
  E.parkStep(m.P, m.moves[m.i]);
  m.cue = parkCueFor(m.P, from, m.P.st.fx.slice(n0), null, false);
  m.cue.conflict = m.conflicts.has(m.i + 1);
  m.i++;
  m.nextAt = now + PARK_STEP_MS / PARK_REPLAY_DIV;
}
```

- [ ] **Step 2: 문법 확인**

```bash
node --check app.js && echo "SYNTAX OK"
```

기대: `SYNTAX OK`.

- [ ] **Step 3: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(hud): 미니 시연 루프의 전진 — pulseLoop에 얹고 새 체인은 안 만든다

두 번째 타이머 체인이 허브 이탈 시 유령 프레임을 남긴 전례가 있다(app.js:618).
pulseLoop이 플레이 중 이미 80ms마다 draw()를 부르므로 거기 얹고 다음 걸음
시각만 벽시계로 든다.

한 프레임에 한 걸음만 간다. 밀린 시간을 몰아서 따라잡지 않는다 — 시연은 수순
자체가 정보라 프레임 스킵이 곧 정보 손실이다.

갈림길 박자는 살렸다. 라이브 시연과 같은 출처(demo.awards)를 쓴다.
EOF
)"
```

---

### Task 4: 페인터 둘 — 축소 복사와 옆판 붙이기

**Files:**
- Modify: `app.js` — `_parkGaugeMarks` 함수의 닫는 `}` 와 `/* ==== PARK TUTORIAL RENDER`
  배너 **사이**. 줄 번호로 찾지 말 것(Task 1 이 ~31줄을 지워 전부 밀렸다):
  `grep -n "==== PARK TUTORIAL RENDER" app.js` 로 앵커를 잡는다.

> **이 위치는 임의가 아니다.** Phase 2 의 `PARK-REPLAY-ZERO-TEXT` 가 이 두 앵커 사이를
> 원문 슬라이스로 잘라 검사한다. 다른 데 두면 그 게이트가 공허해진다.

**Interfaces:**
- Consumes: `G.parkReplay`, `PARK_REPLAY_PX/X/Y`, `drawParkScene`(app.js:4404),
  `drawParkDemoRing`(app.js:4122), `board`/`bx`/`hx`(app.js:2025~2029)
- Produces:
  - `_parkReplayPaint() -> boolean` — 시연 장면을 `board` 에 그리고 오프스크린으로 축소 복사.
    그린 게 있으면 `true`. **`drawParkFrame()` 보다 먼저** 불러야 한다
  - `_parkReplayBlit() -> void` — 오프스크린을 `hx` 에 붙인다. **`drawParkHUD()` 뒤에** 불러야 한다

- [ ] **Step 1: 페인터 둘을 넣는다**

```js
// ---- MINI WATCH REPLAY 페인터 (설계 2026-08-04) -----------------------------
// 렌더러를 새로 짜지 않는다. drawParkScene 은 4404~5050 줄짜리 단일 함수이고 전역 bx 가 안쪽
// 수십 곳에 박혀 있어 ctx 인자로 여는 리팩터가 위험하다. 대신 한 프레임 안에서 board 캔버스를
// 두 번 쓴다 — ①시연을 그려 축소 복사하고 ②drawParkFrame 이 진짜 플레이 판으로 덮는다.
//
// 순서가 규칙이다. CELL 은 let 전역이고 drawParkScene 이 호출마다 board.width/n 으로 다시
// 쓰므로(app.js:4406), 시연 보드와 플레이 보드의 n 이 다를 때 **플레이를 나중에** 그려야
// 프레임이 끝날 때 CELL 이 플레이 판 값으로 남는다.
//
// 사람이 draw() 중간 상태를 볼 일은 없다 — draw() 는 동기 함수다.
let _parkReplayCv = null, _parkReplayCx = null;
function _parkReplayPaint() {
  const m = G.parkReplay;
  if (!m || !m.P) return false;
  if (!_parkReplayCv) {
    _parkReplayCv = document.createElement('canvas');
    _parkReplayCv.width = _parkReplayCv.height = PARK_REPLAY_PX;
    _parkReplayCx = _parkReplayCv.getContext('2d');
  }
  drawParkScene(m.P, m.cue || {});
  // 갈림길 프레임에는 라이브 시연과 같은 무언의 스포트라이트 링을 얹는다(의미 없는 주의 앵커).
  if (m.cue && (m.cue.pause || m.cue.conflict)) drawParkDemoRing(m.P.st.pos[0]);
  _parkReplayCx.clearRect(0, 0, PARK_REPLAY_PX, PARK_REPLAY_PX);
  _parkReplayCx.drawImage(board, 0, 0, board.width, board.height, 0, 0, PARK_REPLAY_PX, PARK_REPLAY_PX);
  return true;
}

// _parkReplayBlit(): drawParkHUD 가 hx 를 지운 **뒤에** 부른다. 테두리와 ▶ 칩으로 "저쪽 공원"을
// 표시한다 — ▶=지켜보기 / d-pad=플레이 는 drawParkPhaseChips(app.js:4302)가 이미 쓰는 어휘라
// 새 문법을 만들지 않는다. 글자 없음(PARK-ZERO-TEXT).
function _parkReplayBlit() {
  const m = G.parkReplay;
  if (!m || !m.P || !_parkReplayCv) return;
  const X = PARK_REPLAY_X, Y = PARK_REPLAY_Y, S = PARK_REPLAY_PX;
  hx.save();
  hx.globalAlpha = 0.92;                     // 본판보다 한 겹 물러서 있게 — 참조지 주인공이 아니다
  hx.drawImage(_parkReplayCv, X, Y, S, S);
  hx.globalAlpha = 1;
  hx.strokeStyle = 'rgba(230,236,245,0.45)'; hx.lineWidth = 1.4;
  hx.strokeRect(X + 0.5, Y + 0.5, S - 1, S - 1);
  const cw = 26, ch = 18, cx0 = X + 6, cy0 = Y + 6;      // ▶ 칩 (지켜보기)
  hx.fillStyle = 'rgba(9,11,15,0.85)'; hx.fillRect(cx0, cy0, cw, ch);
  hx.strokeStyle = 'rgba(230,236,245,0.55)'; hx.lineWidth = 1;
  hx.strokeRect(cx0 + 0.5, cy0 + 0.5, cw - 1, ch - 1);
  const ccx = cx0 + cw / 2, ccy = cy0 + ch / 2;
  hx.fillStyle = '#9aa0ac';
  hx.beginPath();
  hx.moveTo(ccx - 3.5, ccy - 5); hx.lineTo(ccx + 5.5, ccy); hx.lineTo(ccx - 3.5, ccy + 5);
  hx.closePath(); hx.fill();
  hx.restore();
}
```

- [ ] **Step 2: 앵커가 게이트가 기대하는 모양인지 확인한다**

```bash
node --check app.js && echo "SYNTAX OK"
grep -n "function _parkReplayPaint\|function _parkReplayBlit\|==== PARK TUTORIAL RENDER" app.js
```

기대: 세 줄이 **이 순서로** 나온다 — `_parkReplayPaint` → `_parkReplayBlit` → `PARK TUTORIAL RENDER`.
순서가 다르면 Phase 2 의 ZERO-TEXT 게이트가 미니 페인터를 못 자른다.

- [ ] **Step 3: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(hud): 미니 시연 창 페인터 둘 — 축소 복사와 옆판 붙이기

drawParkScene을 ctx 인자로 여는 리팩터를 피했다. 4404~5050줄 단일 함수에 전역
bx가 수십 곳 박혀 있어 위험 대비 소득이 없다. 대신 한 프레임 안에서 board를 두
번 쓴다 — 시연을 그려 축소 복사하고, drawParkFrame이 플레이 판으로 덮는다.

순서가 규칙이다. CELL은 let 전역이고 drawParkScene이 호출마다 다시 쓰므로
플레이를 나중에 그려야 프레임 끝에 CELL이 플레이 값으로 남는다.

표시는 테두리 + ▶ 칩. drawParkPhaseChips가 이미 쓰는 어휘라 새 문법이 없다.
EOF
)"
```

---

### Task 5: `draw()` 배선과 끄는 자리

**Files:**
- Modify: `app.js` — `draw()` 안 park 분기의 마지막 `else` 가지 (원래 11700~11703이었으나
  Task 1~4 가 줄을 밀었다. `grep -n "the live zero-text park stage" app.js` 로 앵커를 잡는다)
- Modify: `app.js` — Task 3 구역 (`_parkReplayTick` 추가) 및 `__PARK_CAPTURE__` 노출 블록
  (`grep -n "if (window.__PARK_CAPTURE__)" app.js`)

**Interfaces:**
- Consumes: `_parkReplayAdvance`, `_parkReplayPaint`, `_parkReplayBlit`, `stageKey()`
- Produces: `_parkReplayTick() -> boolean` — 전진 + 축소 복사. 붙일 게 있으면 `true`
- Produces: 전역 옵트아웃 — `window.__PARK_REPLAY__ === false` 면 통째로 꺼진다

- [ ] **Step 1: `_parkReplayTick` 을 넣는다**

Task 3 의 `_parkReplayAdvance` **바로 아래**에 넣는다.

```js
// _parkReplayTick(): 한 프레임 몫 — 전진 + 축소 복사. draw() 가 drawParkFrame **앞에서** 부른다.
// __PARK_REPLAY__ 는 캡처 도구의 옵트아웃이다(도감 카드는 정지 화면이라 애니메이션 창이 무의미
// 하고, 켜고 찍으면 tutorial/ 의 플레이 카드가 전부 바뀐다). 프로덕션 기본값은 켬이다 —
// 브라우저에서 이 플래그는 설정되지 않으므로 undefined !== false 로 통과한다.
function _parkReplayTick() {
  if (window.__PARK_REPLAY__ === false) return false;
  _parkReplayAdvance();
  return _parkReplayPaint();
}
```

- [ ] **Step 2: `draw()` 의 park 분기를 배선한다**

`app.js:11700` 의 아래 세 줄을

```js
    } else {
      drawParkFrame();         // bx: the live zero-text park stage
      drawParkHUD();           // hx: ♥ glyphs + gem gauge only — zero text
    }
```

로 바꾼다:

```js
    } else {
      // 미니 시연 창은 drawParkFrame **앞**이다: drawParkScene 이 CELL(let 전역)을 호출마다
      // 다시 쓰므로, 플레이 판을 나중에 그려야 프레임 끝에 CELL 이 플레이 값으로 남는다.
      // 플레이 단계 전용 — 허브·리포트·튜토리얼은 자기 HUD 문법이 따로 있다.
      const replay = sk === 'play' && _parkReplayTick();
      drawParkFrame();         // bx: the live zero-text park stage
      drawParkHUD();           // hx: ♥ glyphs + gem gauge only — zero text
      if (replay) _parkReplayBlit();   // hx: 옆판의 미니 시연 (drawParkHUD 가 hx 를 지운 뒤)
    }
```

- [ ] **Step 3: 캡처 훅에 미니 전진기를 노출한다**

`app.js` 의 `if (window.__PARK_CAPTURE__) {` 블록 안, `window.parkHubSelect = parkHubSelect;`
줄 아래에 넣는다. Task 12 의 "시연 중반 프레임" 촬영이 이걸 쓴다 — 얼린 시계에서는 미니가
1수에 멈추므로 손으로 밀어야 한다.

```js
    // 미니 시연 창을 손으로 미는 훅 (얼린 시계에서 중반 프레임을 찍을 때). 캡처 게이트 안이라
    // 프로덕션 콘솔에는 안 뜬다. 표시 상태만 만지고 채점 경로는 안 탄다.
    window._parkReplayAdvance = _parkReplayAdvance;
```

- [ ] **Step 4: 문법 확인**

```bash
node --check app.js && echo "SYNTAX OK"
grep -n "window._parkReplayAdvance" app.js
```

기대: `SYNTAX OK` 와 노출 한 줄.

- [ ] **Step 5: 커밋**

```bash
git add app.js
git commit -m "$(cat <<'EOF'
feat(hud): 미니 시연 창을 draw()에 배선한다

drawParkFrame 앞에서 전진·축소복사하고, drawParkHUD가 hx를 지운 뒤에 붙인다.
CELL이 let 전역이라 순서가 곧 정확성이다.

끄는 자리 둘을 여기서 닫는다: 플레이 단계가 아니면 안 그리고,
window.__PARK_REPLAY__ === false면 통째로 꺼진다(캡처 도구용).
EOF
)"
```

---

### Task 6: 캡처 도구 옵트아웃

**Files:**
- Modify: `tools/lib/aa-page.mjs` (`bootArena` 시그니처 + addInitScript)
- Modify: `tools/capture-card.mjs` (`AA_REPLAY` 환경변수 + 머리말)

**Interfaces:**
- Consumes: `window.__PARK_REPLAY__` (Task 5)
- Produces: `bootArena({ port, freezeNow, replay })` — `replay` 기본 `false`
- Produces: `AA_REPLAY=1` 로 미니를 켜고 찍을 수 있다

- [ ] **Step 1: `bootArena` 에 `replay` 를 단다**

`tools/lib/aa-page.mjs` 의 시그니처를 바꾼다:

```js
export async function bootArena({ port = 0, freezeNow = null, replay = false } = {}) {
```

그리고 `__PARK_CAPTURE__` addInitScript **바로 아래**에 넣는다:

```js
  // 미니 시연 창(2026-08-04)은 캡처에서 기본 끔이다. 도감 카드는 정지 화면이라 애니메이션 창이
  // 의미가 없고, 켜고 찍으면 tutorial/ 의 플레이 카드가 전부 바뀐다. AA_REPLAY=1 로 켠다.
  if (!replay) await page.addInitScript(() => { window.__PARK_REPLAY__ = false; });
```

- [ ] **Step 2: `capture-card.mjs` 에 환경변수를 잇는다**

`const HUD = num(process.env.AA_HUD, 1) !== 0;` **바로 아래**에 넣는다:

```js
const REPLAY      = num(process.env.AA_REPLAY, 0) !== 0;   // 미니 시연 창을 켜고 찍는다 (기본 끔)
```

그리고 `bootArena` 호출을 바꾼다:

```js
const { page, close } = await bootArena({ freezeNow: 1750000000000, replay: REPLAY });
```

같은 파일의 조준 예시 주석(머리말)에 한 줄 더한다:

```
//   AA_SLOT=y20 AA_REPLAY=1 node tools/capture-card.mjs                # 미니 시연 창을 켜고 찍는다
```

- [ ] **Step 3: 캡처가 여전히 도는지만 확인한다 (판정은 Phase 3)**

```bash
mkdir -p /tmp/aa-mini
AA_SLOT=y20 AA_DEMO_FRAMES=52 AA_PLAY_MOVES=9 \
  AA_OUT_DEMO=/tmp/aa-mini/smoke-demo.png AA_OUT_PLAY=/tmp/aa-mini/smoke-play.png \
  node tools/capture-card.mjs
```

기대: 두 줄이 `780x540` 으로 찍힌다. 예외로 죽으면 배선이 틀렸다.

- [ ] **Step 4: 커밋**

```bash
git add tools/lib/aa-page.mjs tools/capture-card.mjs
git commit -m "$(cat <<'EOF'
tools(capture): 미니 시연 창을 캡처에서 기본 끔으로 두고 AA_REPLAY로 연다

도감 카드는 정지 화면이라 애니메이션 창이 무의미하고, 켜고 찍으면 tutorial/의
플레이 카드가 전부 바뀐다. 눈 검증 때만 AA_REPLAY=1로 켠다.
EOF
)"
```

---

# Phase 2 — 게이트 신설

여기서도 전수 스위트는 안 돌린다. **새 게이트 둘만** 돌리고, 각각 **구현 전 SHA 에서 red 임을
확인**한다. 그 확인이 끝난 게이트만 Phase 3 의 근거가 된다.

---

### Task 7: `PARK-REPLAY-BOARD-MATCHES-DEMO`

**Files:**
- Modify: `engine.test.js` (파일 끝에 추가)

**Interfaces:**
- Consumes: `CAMP.PARK_CROSSINGS`, `CAMP.createRun`, `CAMP.runParkCrossing`,
  `CAMP.runParkTransfer`, `CAMP._parkCrossBoard`, `E.parkStart`, `E.parkStep`, `E.parkPlayout`,
  `E.makeParkTask` · `app.js` 원문의 `_parkReplayBoard`

- [ ] **Step 1: 게이트를 쓴다**

`engine.test.js` 끝에 추가한다. `CAMP` 는 이미 그 파일에서 `require` 되어 있다(engine.test.js:2910).

```js
/* ---- GATE: PARK-REPLAY-BOARD-MATCHES-DEMO (2026-08-04) ----------------------
   플레이 옆판의 미니 시연 창은 시연 보드를 app.js 에서 **다시 짓는다**. 그 재건이 틀리면
   미니는 에러 없이 '다른 공원'을 보여준다 — 그리고 이 게임은 "시연의 공원과 플레이의 공원은
   의도적으로 다르다"가 설계의 핵심이라, 플레이어는 그 차이를 의도된 것으로 읽고 잘못 귀납한다.
   전례가 있다: makeParkTask 가 xs 의 boxpad 셀에서 상자 없는 판을 조용히 지어, 시연이 보이지
   않는 소코반 수순을 재생했다.
   그래서 둘을 함께 잰다. ①재건 표현식이 t.demo 를 정확히 재현하는가(행동) ②app.js 가 정말
   그 표현식을 쓰는가(원문). 하나만으로는 두 곳이 조용히 갈라진다. */
test('PARK-REPLAY-BOARD-MATCHES-DEMO: 미니가 다시 지은 보드는 시연이 밟은 그 보드다', () => {
  let seated = 0;
  for (const cx of CAMP.PARK_CROSSINGS) {
    const run = CAMP.createRun({ seed: 1, parkMode: true });
    const t = CAMP.runParkCrossing(run, 'cx:' + cx.id);
    assert.ok(t, `slot ${cx.id} did not seat — see CAMP-CROSS-SWEEP`);
    seated++;
    // app.js 의 _parkReplayBoard 와 **같은 표현식**. 캠페인이 시연을 계산한 것과 같아야 한다
    // (campaign.js runParkCrossing: parkPlayout(_parkCrossBoard(cx.kind, cx.demoCell), persona)).
    const rebuilt = () => CAMP._parkCrossBoard(t.tile.kind, t.demoCell);
    const D2 = E.parkPlayout(rebuilt(), t.persona);
    assert.deepStrictEqual(D2.moves, t.demo.moves,
      `${cx.id}: 재건 보드의 오라클 수열이 t.demo.moves 와 다르다 — 다른 공원을 지었다`);
    assert.deepStrictEqual(D2.path, t.demo.path,
      `${cx.id}: 재건 보드의 오라클 경로가 t.demo.path 와 다르다`);
    // 미니가 실제로 쓰는 기계(parkStart + parkStep 반복)로도 같은 끝에 닿는가.
    const P = E.parkStart(rebuilt());
    for (const mv of t.demo.moves) E.parkStep(P, mv);
    assert.strictEqual(P.turns, t.demo.turns, `${cx.id}: 재생 turns 불일치`);
    assert.strictEqual(P.hearts, t.demo.hearts, `${cx.id}: 재생 hearts 불일치`);
  }
  assert.ok(seated > 0, 'VACUOUS: 앉은 크로싱이 하나도 없다 — 이 게이트는 아무것도 안 쟀다');

  // 전이(비크로싱) 경로도 같은 관례를 탄다.
  const trRun = CAMP.createRun({ seed: 1, parkMode: true });
  const tr = CAMP.runParkTransfer(trRun, 0);
  assert.ok(tr, '전이 에피소드가 앉지 않았다');
  const trD = E.parkPlayout(E.makeParkTask(tr.tile.kind, tr.demoCell), tr.persona);
  assert.deepStrictEqual(trD.moves, tr.demo.moves,
    '전이: 재건 보드의 오라클 수열이 tr.demo.moves 와 다르다');

  // ② 원문: app.js 가 정말 그 두 표현식을 쓰는가.
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const a = src.indexOf('function _parkReplayBoard');
  const b = src.indexOf('function _parkReplayRewind');
  assert.ok(a > 0 && b > a, 'app.js 에서 _parkReplayBoard 구간을 못 찾았다 — 함수 이름이 바뀌었나');
  const seg = src.slice(a, b);
  assert.ok(seg.includes('C._parkCrossBoard(t.tile.kind, t.demoCell)'),
    'app.js 의 미니 재건이 크로싱 관례(_parkCrossBoard)를 안 쓴다');
  assert.ok(seg.includes('E.makeParkTask(t.tile.kind, t.demoCell)'),
    'app.js 의 미니 재건이 전이 관례(makeParkTask)를 안 쓴다');
});
```

- [ ] **Step 2: 새 게이트만 돌린다**

```bash
TEST_GREP='PARK-REPLAY-BOARD-MATCHES-DEMO' node engine.test.js
```

기대: `PASS ... PARK-REPLAY-BOARD-MATCHES-DEMO ...` 와 `ALL PASS 1`.

행동 단언(①)이 실패하면 **미니가 아니라 재건 표현식이 틀린 것**이다 — Task 2 의
`_parkReplayBoard` 를 고친다. 원문 단언(②)이 실패하면 Task 2 의 함수 이름이나 표현식 철자가
게이트와 어긋난 것이다.

- [ ] **Step 3: 이 게이트가 공허하지 않음을 증명한다 (red 확인)**

작업트리를 건드리지 않는다 — 구현 전 `app.js` 를 잠시 갈아 끼웠다가 되돌린다.

```bash
mkdir -p /tmp/aa-mini
git status --short   # 기대: 출력 없음. 더러우면 여기서 멈춘다 (되돌리기가 안전하지 않다)
BASE=$(git log --format=%H --grep='남은 턴 바를 걷어낸다' -1)^   # Task 1 직전 = 구현 전
git show "$BASE:app.js" > /tmp/aa-mini/app-base.js
cp app.js /tmp/aa-mini/app-new.js
cp /tmp/aa-mini/app-base.js app.js
TEST_GREP='PARK-REPLAY-BOARD-MATCHES-DEMO' node engine.test.js; echo "EXIT=$?"
cp /tmp/aa-mini/app-new.js app.js
git status --short   # 기대: 출력 없음 — app.js 가 원래대로 돌아왔다
```

기대: **실패한다** (`EXIT=1`), 메시지는 `app.js 에서 _parkReplayBoard 구간을 못 찾았다`.
**green 이 나오면 멈춰라** — 게이트가 아무것도 안 재고 있다는 뜻이다.

기대대로면 `EXIT=1` 과 그 메시지를 커밋 본문에 적는다.

- [ ] **Step 4: 커밋**

```bash
git add engine.test.js
git commit -m "$(cat <<'EOF'
test(park): PARK-REPLAY-BOARD-MATCHES-DEMO — 미니가 다른 공원을 보여주는 것을 막는다

재건이 틀리면 미니는 에러 없이 다른 공원을 보여주고, "시연의 공원과 플레이의
공원은 의도적으로 다르다"가 설계의 핵심이라 플레이어는 그 차이를 의도된 것으로
읽고 잘못 귀납한다.

행동(재건 보드가 t.demo를 재현하는가)과 원문(app.js가 정말 그 표현식을 쓰는가)을
함께 잰다 — 하나만으로는 두 곳이 조용히 갈라진다.

공허성 확인: 구현 전 app.js로 되감아 돌리면 EXIT=1,
"app.js 에서 _parkReplayBoard 구간을 못 찾았다".
EOF
)"
```

---

### Task 8: `PARK-REPLAY-ZERO-TEXT`

**Files:**
- Modify: `engine.test.js` (Task 7 게이트 바로 아래)

**Interfaces:**
- Consumes: `app.js` 원문의 `_parkReplayPaint` ~ `==== PARK TUTORIAL RENDER` 구간

- [ ] **Step 1: 게이트를 쓴다**

```js
/* ---- GATE: PARK-REPLAY-ZERO-TEXT (2026-08-04) -------------------------------
   PARK-ZERO-TEXT 는 프로젝트 법이고 미니 창은 그 아래 표면이다(리포트만 예외). 형식은
   Y58-ROAD-ZERO-TEXT 의 원문 스캔을 따른다 — 페인터 구간을 잘라 문자 원시 명령을 금한다. */
test('PARK-REPLAY-ZERO-TEXT: 미니 시연 창 페인터는 글자를 안 그린다', () => {
  const src = fs.readFileSync(path.join(__dirname, 'app.js'), 'utf8');
  const a = src.indexOf('function _parkReplayPaint');
  const b = src.indexOf('==== PARK TUTORIAL RENDER');
  assert.ok(a > 0 && b > a,
    '미니 페인터 구간을 못 찾았다 — _parkReplayPaint 가 PARK TUTORIAL RENDER 배너 앞에 있어야 한다');
  const seg = src.slice(a, b);
  assert.ok(seg.includes('function _parkReplayBlit'),
    'VACUOUS: 잘린 구간에 _parkReplayBlit 이 없다 — 두 페인터가 같은 구간에 있어야 한다');
  assert.ok(!seg.includes('fillText') && !seg.includes('strokeText'),
    'ZERO-TEXT: 미니 창은 모양만 그려야 한다 — 글자·숫자 원시 명령 금지');
});
```

- [ ] **Step 2: 새 게이트만 돌린다**

```bash
TEST_GREP='PARK-REPLAY-ZERO-TEXT' node engine.test.js
```

기대: `ALL PASS 1`.

- [ ] **Step 3: 공허하지 않음을 증명한다**

`app.js` 의 `_parkReplayBlit` 안 `hx.restore();` 바로 위에 **일시적으로** 넣는다:

```js
  hx.fillText('x', 0, 0);
```

```bash
TEST_GREP='PARK-REPLAY-ZERO-TEXT' node engine.test.js; echo "EXIT=$?"
```

기대: `EXIT=1`, 메시지 `ZERO-TEXT: 미니 창은 모양만 그려야 한다`.
**확인 뒤 그 줄을 반드시 지운다.**

```bash
git diff --stat app.js    # 기대: 출력 없음 (되돌렸다)
node --check app.js && echo "SYNTAX OK"
```

- [ ] **Step 4: 커밋**

```bash
git add engine.test.js
git commit -m "$(cat <<'EOF'
test(park): PARK-REPLAY-ZERO-TEXT — 미니 창 페인터에 글자 금지

Y58-ROAD-ZERO-TEXT의 원문 스캔 형식을 따른다. 잘린 구간에 _parkReplayBlit이
들어 있는지도 함께 단언한다 — 앵커가 밀리면 게이트가 조용히 빈 문자열을
검사하게 된다.

공허성 확인: fillText 한 줄을 임시로 넣으면 EXIT=1.
EOF
)"
```

---

# Phase 3 — 평가 (여기서 처음 측정한다)

**모든 수치에 단위와 시드 범위를 붙인다.** 결과는 `/tmp/aa-mini/measure.md` 에 모은다.

---

### Task 9: 오라클 불변 — 엔진이 안 바뀌었음을 증명한다

**Files:** 없음 (측정만)

- [ ] **Step 1: `engine.js` 와 `agent_harness.js` 가 한 줄도 안 바뀌었는지 확인한다**

```bash
git diff --stat main -- engine.js agent_harness.js
```

기대: **출력 없음**. `engine.js` 가 나오면 Global Constraints 위반이고,
`agent_harness.js` 가 나오면 spec §3 의 입장(하네스 무변경)이 깨진 것이다 — 어느 쪽이든
멈추고 보고한다.

- [ ] **Step 2: 오라클 측정 불변**

```bash
node tools/oracle-invariance.mjs 2>&1 | tail -20
```

기대: 도구가 보고하는 sha256/판정이 `main` 에서와 동일. 먼저 `main` 에서 한 번 돌려
기준값을 받아 두고 비교한다.

```bash
git stash list   # 깨끗한지 확인
git worktree add /tmp/aa-mini/base main
( cd /tmp/aa-mini/base && node tools/oracle-invariance.mjs 2>&1 | tail -20 ) > /tmp/aa-mini/oracle-base.txt
node tools/oracle-invariance.mjs 2>&1 | tail -20 > /tmp/aa-mini/oracle-new.txt
diff /tmp/aa-mini/oracle-base.txt /tmp/aa-mini/oracle-new.txt && echo "ORACLE IDENTICAL"
```

기대: `ORACLE IDENTICAL`.

- [ ] **Step 3: 결과를 적는다**

`/tmp/aa-mini/measure.md` 에 `## 9. 오라클 불변` 절로 명령·출력·판정을 그대로 붙인다.

---

### Task 10: 전수 스위트 — 델타로 판정한다

**Files:** 없음 (측정만)

> **판정은 green/red 이분법이 아니다.** 베이스라인에 선재 red 가 있고(2026-08-04 기준 31건으로
> 기록됨) 스위트는 첫 FAIL 에서 죽는다. **실패 테스트의 이름·메시지 집합 델타**로 판정한다.
> 또 `test:fast` 는 fail-fast 라 한 샤드가 죽으면 나머지를 kill 한다 — "델타 0" 이 공허해질 수
> 있으므로 죽은 샤드는 반드시 개별 실행한다.

- [ ] **Step 1: 베이스라인을 잰다**

```bash
( cd /tmp/aa-mini/base && npm run test:fast ) > /tmp/aa-mini/suite-base.txt 2>&1; echo "BASE EXIT=$?"
grep -E '^(FAIL|SHARDED)' /tmp/aa-mini/suite-base.txt | sort > /tmp/aa-mini/fail-base.txt
wc -l < /tmp/aa-mini/fail-base.txt
```

- [ ] **Step 2: 이 브랜치를 잰다**

```bash
npm run test:fast > /tmp/aa-mini/suite-new.txt 2>&1; echo "NEW EXIT=$?"
grep -E '^(FAIL|SHARDED)' /tmp/aa-mini/suite-new.txt | sort > /tmp/aa-mini/fail-new.txt
diff /tmp/aa-mini/fail-base.txt /tmp/aa-mini/fail-new.txt && echo "DELTA 0"
```

기대: `DELTA 0` — 새로 깨진 것이 없고, Phase 2 의 새 게이트 2개가 PASS 수에 더해진다.

- [ ] **Step 3: 새 게이트가 실제로 돌았는지 확인한다 (조용한 스킵 방지)**

```bash
grep -c "PARK-REPLAY-BOARD-MATCHES-DEMO\|PARK-REPLAY-ZERO-TEXT" /tmp/aa-mini/suite-new.txt
```

기대: `2` 이상. `0` 이면 샤딩이 새 테스트를 건너뛴 것이다 — 개별 실행으로 확인한다.

- [ ] **Step 4: 죽은 샤드가 있으면 개별 실행한다**

`suite-new.txt` 가 재현 커맨드를 찍는다. 죽은 샤드마다 그 커맨드를 돌려, 죽은 이유가
**베이스라인에도 있던 것**인지 확인한다.

- [ ] **Step 5: 결과를 적는다**

`/tmp/aa-mini/measure.md` 에 `## 10. 전수 스위트` 절로 — 베이스 실패 수, 새 실패 수, 델타,
새 게이트 2개의 PASS 여부.

---

### Task 11: `frame-legibility` 거짓양성 확인

**Files:** 없음 (측정만)

> 이 도구는 **시계값만 바꾼 두 프레임의 픽셀**을 비교한다. 미니 창이 프레임마다 다르게 그려지면
> 두 프레임이 **엉뚱한 이유로** 달라지고, 가독성 판정 전체가 오염된다. 미니는 얼린 `Date.now`
> 에서 인덱스를 유도하므로 이론상 안전하지만, **이론이 아니라 실측으로 확인한다.**

- [ ] **Step 1: 베이스라인과 이 브랜치에서 각각 돌린다**

```bash
( cd /tmp/aa-mini/base && node tools/frame-legibility.mjs ) > /tmp/aa-mini/legib-base.txt 2>&1
node tools/frame-legibility.mjs > /tmp/aa-mini/legib-new.txt 2>&1
diff /tmp/aa-mini/legib-base.txt /tmp/aa-mini/legib-new.txt && echo "LEGIBILITY IDENTICAL"
```

기대: `LEGIBILITY IDENTICAL`.

- [ ] **Step 2: 다르면 원인을 가른다**

Δ가 **커진** 메커니즘이 있으면 미니 창이 잡음을 넣은 것이다. `bootArena` 의 `mini` 기본값이
`false` 인지 먼저 확인한다(Task 6 Step 1) — 이 도구가 `bootArena` 를 쓴다면 미니는 애초에
꺼져 있어야 한다.

```bash
grep -n "bootArena" tools/frame-legibility.mjs
```

- [ ] **Step 3: 결과를 적는다**

`/tmp/aa-mini/measure.md` 에 `## 11. 프레임 가독성 도구` 절로.

---

### Task 12: 눈 검증과 프레임 예산 실측

**Files:** 없음 (측정만)

- [ ] **Step 1: 미니를 켜고 두 마당의 플레이 프레임을 찍는다**

```bash
for S in y20 y46; do
  AA_SLOT=$S AA_REPLAY=1 AA_DEMO_FRAMES=40 AA_PLAY_MOVES=9 \
    AA_OUT_DEMO=/tmp/aa-mini/$S-demo.png AA_OUT_PLAY=/tmp/aa-mini/$S-play.png \
    node tools/capture-card.mjs
done
```

기대: 네 장이 `780x540` 으로 찍힌다.

> **주의 — 미니는 시연 1수에서 멈춰 찍힌다.** 캡처는 `freezeNow` 로 `Date.now` 를 로드
> 시점부터 얼린다(이걸 끄면 assemble veil 이 보드를 덮는다 — 2026-07-31 실제 사고). 얼린
> 시계에서 `_parkReplayAdvance` 는 첫 호출에 한 걸음 가고 그 뒤로는 `now < nextAt` 에 걸려
> 멈춘다. 그러니 이 그림으로 판정하는 것은 **정지 화면의 가독성**이지 움직임이 아니다.
> 시연 중반 프레임이 필요하면 아래 명령으로 미니를 N수 밀고 다시 찍는다.

```bash
node -e "
const { bootArena, driveToPlay } = await import('./tools/lib/aa-page.mjs');
const { page, close } = await bootArena({ freezeNow: 1750000000000, replay: true });
await driveToPlay(page, 'cx:y20', 42);
await page.evaluate(() => {                    // 미니만 12수 민다 (nextAt 을 매번 열어 주며)
  const E = window.ENGINE, m = window.__AA__.parkReplay;
  for (let k = 0; k < 12; k++) { m.nextAt = 0; m.paused = false; window._parkReplayAdvance(); }
  window.draw();
});
await page.locator('#hud').screenshot({ path: '/tmp/aa-mini/y20-mini-mid.png' });
await close();
" --input-type=module
```

> `window._parkReplayAdvance` 는 Task 5 Step 3 이 캡처 훅에 노출해 둔 것이다. `undefined` 면
> 그 스텝을 빠뜨린 것이다.

- [ ] **Step 2: 세 가지를 눈으로 판정한다**

`/tmp/aa-mini/y20-play.png` · `/tmp/aa-mini/y46-play.png` 를 열어 판정한다.

1. **읽히나** — 216px 안 셀 14.4px(N=15)에서 주민·보석·지형이 구분되나?
2. **본판을 안 뺏나** — 눈이 먼저 가는 것이 여전히 540 보드인가?
3. **저쪽 공원으로 읽히나** — 테두리 + ▶ 칩이 "이건 시연"으로 읽히나?

①이 실패하면 spec §2.6 의 승급을 적용한다 — `PARK_REPLAY_PX = 224`,
`PARK_REPLAY_X = 8`, `PARK_REPLAY_Y = 196`. 고친 뒤 Step 1 부터 다시.

- [ ] **Step 3: 프레임 예산을 잰다**

`draw()` 한 번의 소요를 **재생 켬·끔 두 조건**에서 잰다. 하나만 재면 "80ms 안에 든다"는
말할 수 있어도 "미니가 얼마를 먹는다"는 못 말한다.

`window.draw` 는 `app.js:12519` 에서 무조건 노출된다(`__PARK_CAPTURE__` 게이트 밖이다).
아래를 `/tmp/aa-mini/budget.mjs` 로 저장하고 돌린다.

```js
// /tmp/aa-mini/budget.mjs — draw() 한 번의 소요를 미니 켬/끔에서 잰다.
import { bootArena, driveToPlay } from '../../tools/lib/aa-page.mjs';

async function measure(replay) {
  // freezeNow 를 쓰지 않는다: 시간을 얼리면 미니가 한 프레임에 멈춰 전진 비용이 안 잡힌다.
  const { page, close } = await bootArena({ replay });
  try {
    await driveToPlay(page, 'cx:y20', 42);
    return await page.evaluate(() => {
      const t = [];
      for (let k = 0; k < 20; k++) window.draw();          // 워밍업 (첫 렌더의 셰이더/폰트 비용 제외)
      for (let k = 0; k < 120; k++) {
        const a = performance.now(); window.draw(); t.push(performance.now() - a);
      }
      t.sort((x, y) => x - y);
      return { n: t.length, p50: +t[60].toFixed(2), p95: +t[114].toFixed(2),
               max: +t[119].toFixed(2), replayLive: !!window.__AA__.parkReplay };
    });
  } finally { await close(); }
}

console.log('replay=OFF', JSON.stringify(await measure(false)));
console.log('replay=ON ', JSON.stringify(await measure(true)));
```

```bash
mkdir -p /tmp/aa-mini
# (위 내용을 /tmp/aa-mini/budget.mjs 로 저장한 뒤)
node /tmp/aa-mini/budget.mjs
```

기대:
- `replay=ON` 의 `replayLive` 가 `true` — **false 면 아무것도 안 재고 있다.** 멈추고 배선을 본다.
- `replay=ON` 의 `p95 < 80` (ms). 넘으면 spec §5 의 플립북 전환 대상 → Task 13 Step 1 에서 판정.
- 두 조건의 `p50` 차이가 미니 창의 실제 값이다. 이 숫자를 기록에 남긴다.

- [ ] **Step 4: 결과를 적는다**

`/tmp/aa-mini/measure.md` 에 `## 12. 눈 검증 · 프레임 예산` 절로 — 세 판정과, 미니 켬/끔
두 조건의 `p50/p95/max` (ms, y20 seed 42, `draw()` 120회 + 워밍업 20회), 그리고 둘의
`p50` 차이(= 미니 창의 값).

---

# Phase 4 — 판정과 마감

---

### Task 13: 판정 · 공정성 근거 기록 · 마감

**Files:**
- Modify: `README.md` (핵심 설계 절)
- Create: `docs/superpowers/plans/2026-08-04-play-demo-mini-window-results.md`

- [ ] **Step 1: 프레임 예산을 판정한다**

Task 12 Step 3 의 `p95` 가 80ms 를 넘으면 **여기서 멈추고 사용자에게 보고한다.** spec §5 의
플립북 전환(핸드오프 때 216×216 비트맵 N장 사전 렌더)은 별도 계획이 필요한 규모다.
넘지 않으면 다음 단계로 간다.

- [ ] **Step 2: 공정성 근거를 `README.md` 에 남긴다**

`## 핵심 설계` 목록의 **`- **화면이 곧 규칙서다.**`** 항목 **바로 아래**에 넣는다:

```markdown
- **시연은 플레이 중에도 곁에 있다.** 플레이 옆판에서 방금 본 시연이 3배속으로 되돈다
  (216×216, 표시 전용). 새 정보가 아니라 **비대칭 제거**다 — LLM 에이전트는 대화 이력으로
  시연 관측을 몇 번이든 되읽는데 사람만 한 번 보고 외워야 했다. 그래서 `agent_harness.js` 는
  건드리지 않았다. 미니 창은 공개 시드로 지은 시연 보드와 공개 수열만 쓰고(C1), 채점·판독에
  아무 입력도 주지 않는다.
```

- [ ] **Step 3: 실행 기록을 남긴다**

`docs/superpowers/plans/2026-08-04-play-demo-mini-window-results.md` 를 만들고
`/tmp/aa-mini/measure.md` 의 네 절(9·10·11·12)을 옮긴다. 각 수치에 **단위와 시드 범위**가
붙어 있는지 확인한다. 판정 한 줄로 끝맺는다.

- [ ] **Step 4: 워크트리를 치운다**

```bash
git worktree remove /tmp/aa-mini/base
git worktree list
```

- [ ] **Step 5: 커밋**

```bash
git add README.md docs/superpowers/plans/2026-08-04-play-demo-mini-window-results.md
git commit -m "$(cat <<'EOF'
docs(park): 미니 시연 창의 공정성 근거와 실측을 남긴다

LLM은 대화 이력으로 시연을 되읽는데 사람만 기억에 의존했다. 미니 창은 정보를
더하는 게 아니라 그 비대칭을 없앤다 — 그래서 하네스는 안 건드렸다.

실측 네 절(오라클 불변 · 스위트 델타 · 가독성 도구 · 눈 검증/프레임 예산)을
단위와 시드 범위를 붙여 기록했다.
EOF
)"
```

- [ ] **Step 6: 사용자에게 보고한다**

한국어로. 무엇이 바뀌었나 · 네 측정의 수치 · 남은 위험. 프레임 예산이 아슬아슬했으면
플립북 전환을 후속 후보로 제시한다.
