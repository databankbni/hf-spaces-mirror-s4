# 다음 세션 킥오프 프롬프트 — 플레이 화면 시연 미니 창 · 남은 턴 바 철거

아래 블록을 통째로 복사해 새 세션의 첫 메시지로 붙여 넣으세요.

---

```text
docs/superpowers/plans/2026-08-04-play-demo-mini-window.md 계획을
superpowers:subagent-driven-development 방식으로 실행해줘.

진행 규칙:

1. 시작 전에 계획 문서 전체와 스펙
   (docs/superpowers/specs/2026-08-04-play-demo-mini-window-design.md)을 읽고
   Global Constraints를 그대로 따를 것.

   작업 브랜치는 feat/play-demo-mini-window 이고 계획·스펙이 이미 그 위에
   커밋돼 있다(13cf177, 59574c5). main이 아니다 — 체크아웃부터 확인할 것.

2. ★ 첫 확인 — 코드를 고치기 전에 이 다섯을 재도출해서 보고할 것.

   git branch --show-current
   git log --oneline -1
   git status --short
   grep -n "THE TURN BUDGET" app.js
   grep -c "_parkReplay" app.js

   계획 작성 시점의 값:
   - 브랜치 feat/play-demo-mini-window · HEAD a27cb48
   - 워킹트리 미추적 1건 (루트 유실물 y20-play.png)
   - "THE TURN BUDGET"이 app.js:9787에 하나 있다 (Task 1이 지울 블록)
   - "_parkReplay" 는 0건 (아직 아무것도 구현 안 됨)

   뒤의 둘 중 하나라도 다르면 멈추고 물을 것. 특히 _parkReplay 가 0이 아니면
   누가 이미 손을 댄 것이다.

   앞의 둘(HEAD·미추적 목록)은 다를 수 있다 — 다르면 멈추지 말고 "무엇이
   달라졌는지"를 보고한 뒤 진행할 것. 이 계획을 쓰는 동안에도 병행 세션이
   미추적 문서 2건(cn-disjointness)을 워킹트리에서 걷어 자기 워크트리
   (~/worktrees/AgentnessArena-cn-disjointness, feat/cn-disjointness)로
   옮겨 갔다. 이 저장소에서는 그게 정상 상태다.

   grep 을 "_parkMini" 로 하지 말 것 — app.js:4730 에 무관한 _parkMiniMark
   (목표 범위 금색 눈금)가 이미 있어서 3건이 잡힌다. 심볼 계열을 _parkReplay*
   로 정한 이유가 그것이다.

   병행 라이터가 이 저장소에 상주한다. 자율 캠페인이 체크아웃된 브랜치에
   커밋을 올리고 ref를 전진시킨 전례가 반복 관측됐다. 커밋 직전마다
   git log --oneline -1 로 HEAD가 내가 아는 SHA에서 안 움직였는지 재확인하고,
   분기·병합은 브랜치명이 아니라 불변 SHA로 할 것.
   git worktree list 에 에이전트 워크트리가 여럿인데 전부 내 것이 아니다 —
   건드리지 말 것.

3. ★ 절대 규칙 — engine.js 와 agent_harness.js 를 한 줄도 고치지 말 것.

   이 계획은 렌더 층 전용이다. 엔진을 고쳐야 할 것 같으면 그건 설계 전제가
   깨졌다는 신호이므로 멈추고 보고할 것.

   agent_harness.js 무변경은 실수 방지가 아니라 이 작업의 입장이다(스펙 §3):
   LLM은 대화 이력으로 시연을 몇 번이든 되읽는데 사람만 기억에 의존했다.
   미니 창은 정보를 더하는 게 아니라 그 비대칭을 없앤다. 그러니 하네스에
   무언가 넣고 싶어지면 그건 설계를 오해한 것이다.

4. ★ Phase 순서를 지킬 것 — 이게 이 계획의 형식 그 자체다.

   Phase 1(Task 1~6)에서는 스위트를 아예 돌리지 않는다. node --check app.js
   만 돌린다. 측정은 전부 Phase 3이다. "확인 삼아 한 번만" 돌리지 말 것 —
   전체 스위트는 순차 35분이고, 이 계획은 구현을 먼저 착지시키기 위해
   의도적으로 평가를 뒤로 미뤘다.

   태스크는 1 -> 13 순차다. 병렬 금지: Task 1~5가 전부 app.js 한 파일의
   서로 다른 구역을 건드리므로, 별도 워크트리로 나눠 병합하면 같은 앵커에
   붙는 편집을 git이 끼워넣기로 망가뜨린다(이 저장소의 기존 사고).

5. ★ 첫 STOP — Task 7 Step 3, 게이트 공허성 확인.

   구현 전 app.js로 되감아 PARK-REPLAY-BOARD-MATCHES-DEMO 를 돌렸을 때
   EXIT=1 이어야 한다. green이 나오면 멈추고 보고할 것 — 그 게이트가
   아무것도 안 재고 있다는 뜻이고, 그러면 Phase 3의 근거가 통째로 무너진다.

   이 계획은 사용자 지시로 TDD를 뒤집었다. 그 대가를 갚는 유일한 절차가
   이 스텝이므로 건너뛰지 말 것. Task 8 Step 3(fillText 한 줄 임시 삽입)도
   같은 성격이다 — 확인 뒤 그 줄을 반드시 지우고 git diff로 깨끗함을 볼 것.

6. ★ 두 번째 STOP — Task 12 Step 3, 프레임 예산.

   replay=ON 의 p95가 80ms를 넘으면 거기서 멈추고 보고할 것. 스펙 §5의
   플립북 전환(핸드오프 때 216x216 비트맵 N장 사전 렌더)은 별도 계획이
   필요한 규모다. 임의로 최적화를 시작하지 말 것.

   같은 스텝에서 replayLive 가 false로 나오면 그건 "빠르다"가 아니라
   "아무것도 안 재고 있다"이다. 먼저 배선을 볼 것.

7. app.js 는 단일 <script> 다. 문법 오류 하나면 전 상호작용이 죽는다.
   모든 편집 뒤 node --check app.js 를 돌릴 것. 예외 없음.

8. 스위트 판정은 델타로 할 것. 베이스라인에 선재 red가 있고(2026-08-04 기준
   31건으로 기록됨) 스위트는 첫 FAIL에서 죽으므로 green/red 이분법이 무의미
   하다. 실패 테스트의 이름·메시지 집합을 베이스라인과 diff할 것.

   npm run test:fast 는 fail-fast 다 — 한 샤드가 죽으면 나머지를 kill 하므로
   "델타 0"이 공허해질 수 있다. 죽은 샤드는 반드시 개별 실행해서, 죽은 이유가
   베이스라인에도 있던 것인지 확인할 것.
   단일 조준은 TEST_GREP='PARK-REPLAY' node engine.test.js.

9. 수치 보고 규칙. 모든 측정치에 단위와 시드 범위를 붙일 것
   ("p95 62.4ms, y20 seed 42, draw() 120회 + 워밍업 20회").
   계획 본문의 <측정치> 자리표시자는 전부 실제 출력값으로 교체할 것. 추정 금지.
   "도구가 못 잰다"와 "재 봤더니 0이다"는 다른 결과다 — 구분해서 적을 것.

10. 보고는 한국어 존댓말, 기술 식별자는 원어. 각 태스크 완료마다 한 단락씩
    중간 보고, 마지막에 커밋 SHA 목록과 남은 리스크 요약.

11. 이 계획의 성공 조건은 "미니 창이 예쁘다"가 아니다. Task 12의 눈 검증에서
    216px이 안 읽히면 스펙 §2.6의 승급(224px)을 적용하고 다시 찍는 것이
    정상 경로이고, 프레임 예산이 미달이면 멈추고 보고하는 것도 정상 종료다.
    바를 느슨하게 만들지 말 것.
```

---

## 참고 (프롬프트에 안 넣어도 세션이 스스로 찾는 것들)

- 계획 본문: `docs/superpowers/plans/2026-08-04-play-demo-mini-window.md` (13 Task · 4 Phase)
- 설계 스펙: `docs/superpowers/specs/2026-08-04-play-demo-mini-window-design.md` (§0~§7)
- 철회 대상 원설계: `docs/superpowers/specs/2026-07-30-park-legibility-design.md` §D1
- 캡처 헬퍼 계약: `tools/lib/aa-page.mjs` (`bootArena` · `driveToPlay` · `captureDecisionFrame`)
- 형제 게이트 형식: `engine.test.js` 의 `Y58-ROAD-ZERO-TEXT`(원문 스캔) ·
  `Y20-GUIDED-APP`(app.js 슬라이스 단언) · `CAMP-READOUT-HONESTY`(크로싱 전수 순회)
- 렌더러 본체: `app.js` 의 `drawParkScene` · `drawParkHUD` · `drawParkFrame` · `pulseLoop`

## 이 세션에서 확정된 판단 (다시 논의하지 않아도 되는 것들)

설계 세션에서 이미 재고 정한 것들입니다. 실행 세션이 되짚을 필요 없습니다.

| 판단 | 근거 |
|---|---|
| **남은 턴 바는 조건부 축소가 아니라 그냥 삭제** | 사용자 결정. 조건부는 코드를 남기고 노이즈만 줄인다. D1의 계약(`reason:'cap'`은 실제 종료 사유)은 리포트 화면이 계속 진다 |
| **하네스는 안 건드린다** | LLM은 대화 이력으로 시연을 되읽는다. 미니 창은 정보 추가가 아니라 비대칭 제거다 |
| **상시 반복 루프** (요청 시 재생 아님) | 손 안 대고 곁눈으로 참조. 입력 문법이 안 늘고, 사람마다 본 횟수가 안 달라진다 |
| **3배속** (`PARK_FF_DIV`=6 재사용 아님) | 걸음 240ms → 80ms = `pulseLoop` 리드로 주기. 6배속은 40ms 걸음이라 매 프레임 두 걸음씩 건너뛰어 툭툭 끊긴다 |
| **`drawParkScene`을 리팩터하지 않는다** | 4404~5050줄 단일 함수 + 전역 `bx` 수십 곳. 한 프레임에 board를 두 번 쓰는 쪽이 리팩터 0줄 |
| **시연→축소복사→플레이 순서** | `CELL`이 `let` 전역이고 `drawParkScene`이 호출마다 `board.width/n`으로 다시 쓴다. 플레이를 나중에 그려야 프레임 끝에 `CELL`이 플레이 값으로 남는다 |
| **갈림길 박자는 살린다** | 갈림길에서의 선택이 숨은 순서를 흘린다 — 균일 속도로 밀면 루프가 흐릿한 산책이 된다. 새 정보 아님(라이브 시연이 이미 같은 자리에서 멈춘다) |
| **미니는 편집하지 않는다** | 갈림길만 골라 보이면 라이브 시연에 없던 힌트를 새로 얹는 셈이다 |
| **M7 관측자 에피소드는 끈다** | 시연이 '같은 판'의 앞부분이라 같은 그림이 둘 뜬다 |
| **캡처 도구는 기본 끔** (`AA_REPLAY=1`로 켬) | 도감 카드는 정지 화면이라 애니메이션 창이 무의미하고, 켜면 `tutorial/`의 플레이 카드가 전부 바뀐다 |
| **`tid` 대조로 낡은 미니를 버린다** | 허브를 돌아 다른 셀에 들어갔을 때 이전 판의 시연이 옆에서 도는 것 — 조용히 다른 공원을 보여주는 것이 이 게임의 가장 나쁜 실패다 |
| **심볼 계열은 `_parkReplay*` / `PARK_REPLAY_*` / `G.parkReplay`** | `_parkMini*` 는 `app.js:4730` 의 `_parkMiniMark`(목표 범위 금색 눈금, 무관)와 접두사가 겹친다. 이 저장소는 게이트가 **함수 이름으로 원문을 잘라** 검사하므로 겹치는 접두사는 나중에 조용히 잘못된 슬라이스를 만든다 |

## 실행 세션이 알아야 할 함정 여섯

1. **`app.js`는 단일 `<script>`다.** 문법 오류 하나면 전 상호작용이 죽는다. Phase 1이
   스위트를 안 돌리므로 이 파일의 방어선은 `node --check app.js` 하나뿐이다.

2. **렌더 순서가 곧 정확성이다.** `CELL`은 `let` 전역(`app.js:2191`)이고 `drawParkScene`이
   호출마다 `board.width / n`으로 다시 쓴다(`app.js:4406`). 시연 보드와 플레이 보드의 `n`이
   다르면, 미니를 `drawParkFrame` **뒤에** 그리는 순간 프레임 끝의 `CELL`이 시연 판 값으로
   남아 그 뒤 `CELL`을 읽는 모든 것이 어긋난다.

3. **`freezeNow`는 로드 시점부터 얼려야 한다.** 렌더 직전에 얼리면 핸드오프 세리머니의
   `age`가 음수가 되어 `assemble veil`이 `alpha`를 1 너머로 올려 보드를 통째로 덮는다 —
   두 프레임이 똑같이 캄캄해져 "차이 없음"이라는 거짓 판독이 남는다. 2026-07-31에 실제로
   이 함정에 빠져 bomb을 "시계 무표시"로 오독했다. `tools/lib/aa-page.mjs`의 `bootArena`가
   이미 풀어 뒀으니 **다시 짜지 말 것.**

4. **얼린 시계에서 미니는 1수에 멈춘다.** `_parkReplayAdvance`는 첫 호출에 한 걸음 가고
   그 뒤로는 `now < nextAt`에 걸린다. 캡처 그림으로 판정하는 것은 **정지 화면의 가독성**
   이지 움직임이 아니다. 중반 프레임이 필요하면 Task 5 Step 3이 노출한
   `window._parkReplayAdvance`를 `nextAt = 0`으로 열어 가며 손으로 민다(Task 12 Step 2).

5. **`npm run test:fast`는 fail-fast다.** 한 샤드가 죽으면 나머지를 kill 하므로 "델타 0"이
   공허해질 수 있다. 죽은 샤드는 개별 실행이 필수다.

6. **C11 원문 스캔은 `engine.js`만 본다.** 이번 작업은 `app.js`·`tools`·`docs`만 건드리므로
   사정권 밖이다 — 영어 주석에 `window`·`documents`를 써도 안 걸린다. 다만 이건 "engine.js를
   안 건드린다"는 전제 위에서만 참이다. 그 전제를 깨는 순간 부활한다.

## 두 도구의 실측 (계획 작성 중 확인 — 실행 세션이 다시 안 봐도 된다)

**`tools/frame-legibility.mjs`는 `bootArena`를 쓴다** (`:20` import, `:117`
`bootArena({ freezeNow: FROZEN_NOW })`). 따라서 Task 6이 `bootArena`에 `replay = false`
기본값을 심으면 이 도구는 **자동으로 미니가 꺼진 채** 돈다 — Task 11은 그 사실의 확인이지
수정이 아니다. Δ가 커지면 그건 `bootArena` 기본값이 잘못 들어갔다는 뜻이다.

**`tools/oracle-invariance.mjs`는 기본이 APP 층이다.** 브라우저에서 `window.parkGameInput`
으로 오라클 수를 두는 리플레이라, **표시 코드가 게임에 새는 경로를 잡는 바로 그 증인이다**
(도구 머리말: *"큐 계산이 상태를 만지거나, 잔광 판정이 하트를 읽다가 쓰거나 하는 경로는
여기서만 잡힌다"*). 이 작업에 정확히 맞는 도구다. 슬롯 인자는 안 받고 시드 수만
`AA_SEEDS`로 조절한다.

`--engine` 플래그는 **켜지 말 것.** 도구 자신이 적어 뒀듯 그 층은 느리고(시드당 십수 초)
약한 증인이며, 규칙 파일이 안 바뀌었다는 증명은 `git diff --stat`이 더 빠르고 더 강하다 —
Task 9 Step 1이 이미 그걸 한다.

## 아직 안 잰 것 하나

**`t.demo.path`의 정확한 형태를 코드로 확인하지 않았다.** Task 7의 게이트는 이 위험을
피해 `E.parkPlayout(...).path`끼리 `deepStrictEqual`로 비교하므로(캠페인이 `t.demo.path`를
채운 것과 같은 함수의 같은 필드) 형태를 몰라도 성립한다. 다만 그 단언이 실패하면 "미니가
틀렸다"가 아니라 "비교 대상을 잘못 골랐다"일 수 있으니, 실패 시 `parkPlayout`의 반환
형태부터 볼 것.
