# 다음 세션 킥오프 프롬프트 — 세 판의 서로소

**작업 위치:** `~/worktrees/AgentnessArena-cn-disjointness`
**브랜치:** `feat/cn-disjointness` (base `aa761a3`, main에서 분기)
**계획:** `docs/superpowers/plans/2026-08-04-cn-disjointness-three-cells.md`

새 세션을 **그 워크트리 안에서** 열고, 아래 블록을 통째로 복사해 첫 메시지로 붙여 넣으세요.

세션을 저장소 루트에서 열었다면 첫 줄에 `cd ~/worktrees/AgentnessArena-cn-disjointness` 를 먼저 시키세요.

---

```text
지금 워크트리 ~/worktrees/AgentnessArena-cn-disjointness (브랜치 feat/cn-disjointness,
base aa761a3) 에서 작업한다. 먼저 pwd 와 git branch --show-current 로 여기가 맞는지
확인하고 시작해줘.

docs/superpowers/plans/2026-08-04-cn-disjointness-three-cells.md 계획을
superpowers:subagent-driven-development 방식으로 Phase 0 부터 Phase 4 까지 실행해줘.

★ 이 계획의 형태 — 반드시 지킬 것

이 계획은 **구현을 먼저 다 끝내고 평가를 한 번에** 하도록 짜여 있다.

  Phase 0  동결과 무대 확인   (기준선 · STOP 게이트 하나)
  Phase 1  구현 세 레인        (TDD 게이트만. 승격 바 측정 금지)
  Phase 2  조립 무결성         (문법 · 배선 · 오라클 불변)
  Phase 3  측정                (여기서 처음이자 전부)
  Phase 4  측정에 의존하는 마무리

Phase 1 에서 expressed 수 · 완주율 · admission · ship 핀 · 스위트 델타를 재지 말 것.
"이거 잘 됐나 한번 재볼까" 가 이 계획이 막으려는 바로 그 습관이다. 레인마다 재면
(a) 공허성을 못 잰다 — "원래 green 이었나" 는 하나도 안 고친 트리와 다 고친 트리를
대조해야 답이 나온다, (b) 전체 스위트가 순차 35분이라 레인마다 돌리면 105분이다,
(c) 세 레인이 같은 파일의 다른 구역을 건드리므로 중간 측정은 절반만 조립된 트리의
수이고 어느 최종 상태의 값도 아니다.

계획이 허용하는 예외는 셋뿐이고 전부 문서에 명시돼 있다:
  - Task 0.3   y50 무대 확인 (전제 조건. 어떤 바에도 안 들어간다)
  - Task 1.C1 Step 5  siege admission 40/40 (무너지면 뒤 작업 전체가 헛수고)
  - Task 2.1 Step 3   오라클 불변 (값이 아니라 무결성)
그 외에 무언가를 재고 싶어지면 멈추고 물어볼 것.

★ 시작 전 확인

  pwd
  git branch --show-current       # feat/cn-disjointness
  git log --oneline -1            # aa761a3
  git worktree list

main 이 그 사이 움직였어도 이 워크트리는 aa761a3 에 고정돼 있으니 그대로 진행한다.
다만 그 사실을 기록하고, 나중에 머지할 때는 브랜치명이 아니라 불변 SHA 로 할 것.
.claude/worktrees/agent-* 에 남의 워크트리가 있다 — 건드리지 말 것.

★ 절대 규칙 — 엔진 본문 0줄

변경은 PARK_FIELD_MECHS.alley / .road / .siege 블록과 그 모듈 전용 헬퍼 안에서만이다.
_parkLegal · parkStep · parkReduce · _parkAwardsFor · _parkReads · PARK_ATTITUDES
어디도 고치지 않는다. 고쳐야 할 것 같으면 설계 전제가 깨진 신호이므로 멈추고 보고할 것.
(UMD export 목록에 이름을 더하는 것은 본문 수정이 아니다 — PARK_ALLEY_FLARE_TURNS
하나가 거기 들어간다.)

★ 새 입력 키를 만들려고 하지 말 것

_parkLegal 은 _PARK_MOVES 다섯(U/D/L/R/stay, engine.js:6983)만 순회한다. legalAdd 는
그중 한 방향의 **칸을 강제로 여는** 훅이지 키를 더하는 훅이 아니다. 조명탄은 6번째
키가 아니라 **stay 에 붙은 물리**다 — app.js:1369 가 스페이스바(' ')와 '.' 를 이미
'stay' 로 매핑한다. 이 사실이 레인 A 전체의 전제다.

★ 테스트 조준은 반드시 ./tools/g.sh 로 (Task 0.2 에서 만든다)

TEST_GREP 은 정규식이 아니라 부분문자열이다. TEST_GREP='Y50|Y58' 은 0개 매칭이고
러너는 그것을 "ALL PASS 0" 으로 보고한다. 초록색 ALL PASS 를 보고 통과했다고 믿게
되는 자리다. g.sh 가 0개 매칭을 실패로 만든다.
전체는 npm run test:fast (샤딩). fail-fast 라 한 샤드가 죽으면 나머지를 kill 하므로
"델타 0" 이 공허해진다 — 죽은 샤드는 개별 실행으로 다시 볼 것.

★ STOP 넷 — 여기서 멈추고 보고한다

1. Task 0.3   node tools/y50-flare-sites.mjs 의 live aimMate 가 0 이면 레인 A 중단.
              장치가 아니라 무대가 없다는 뜻이고, 그때는 골목 기하가 먼저다.
              0 이 아니어도 그 수를 보고할 것 — 조명탄이 값을 붙일 자리의 상한이다.
2. Task 1.A3 Step 6   SEAM-COLD-PREFER 의 alley 분 offenders 가 0 이 아니면 멈춘다.
              _parkAlleyFlareLive 가 engaged 와 다른 도메인을 보고 있다는 뜻이다.
3. Task 1.B2 Step 4   Y58-ROAD-PREFER-NONEMPTY 가 red 면 멈춘다.
              포켓 절이 빈 집합을 낳았다 — 거부가 아니라 침묵이다.
4. Task 1.C1 Step 5   siege admission 이 40/40 에서 떨어지면 **즉시 되돌리고** 멈춘다.
              _parkSiegeSignature 의 _siegeCaught >= 1 조항이 깨진 것이고,
              그건 이 셀을 죽이는 변경이다.

★ 레인 C(y46) 에서 하지 말 것 — 차단 박자 이식

PARK_FIELD_MECHS.siege.reads.G 가 **이미** ctx.turn 에서 prefer = {} 로 양보한다
(실측: CN=0 인격 셋의 노려보는 박 72/72 에서 G={}). 골 침묵은 해결돼 있다.
그리고 엔진 주석이 기록한 측정: 양보를 gaze 전체로 넓히면 C-N 은 여섯 인격 전부에서
서지만 admission 이 40/40 → 0/40 으로 무너진다(전부 signature 조항에서 reject).
legalMask 로 물리까지 막는 것은 그보다 센 같은 방향이므로 시도하지 말 것.
고칠 것은 reads.N.prefer 의 **침묵 폴백**이다 — 계획 Task 1.C1.

★ 측정 규율 (Phase 3)

- before 는 git stash 가 아니라 별도 워크트리로 뜬다(/tmp/cn-before, aa761a3).
  이 세션에서 커밋을 여러 번 하므로 stash 로는 base 로 못 돌아간다.
- 보정 스킵 0 으로도 잰다. y8 은 skip 0 에서 48/48, skip 2 에서 0/48 이었다.
- live 와 ship 을 둘 다 낸다. 카드 문장의 출처는 live 다.
- 모든 수치에 단위를 붙인다: "시드 1..8 × 6인격 = 48런, skip 2".
  시드 범위 없는 수는 보고하지 않는다.
- CN 이 올랐는데 dyn.alley.flares 가 0 이면 그건 조명탄 덕이 아니다. 반드시 같이 찍을 것.
- 승격 핀은 절대 튜닝하지 않는다. false 로 나오면 그게 정직한 답이다 —
  조건이 곧 발견이다 (derive-never-assert).

★ 커밋

각 태스크 끝에 커밋한다. 메시지는 한국어, 무엇을 왜 바꿨는지 한 줄로.
계획 문서의 예시를 그대로 써도 좋다. main 에는 머지하지 말 것 — 브랜치에 쌓아 두고
끝나면 보고해줘.

끝나면 다음을 보고해줘:
  - Task 0.3 의 live/ship aimMate
  - y50 live·ship, y58, y46 의 GC/GN/CN before → after (보정창 밖 · skip 0 둘 다)
  - y50 live 48런의 dyn.alley.flares 합계와 blocks 델타
  - siege admission 40/40 유지 여부
  - PARK_ALLEY_SHIPPABLE / PARK_ROAD_SHIPPABLE / PARK_SIEGE_SHIPPABLE 파생값
  - npm run test:fast 의 이름·메시지 두 grain 델타 (절대 개수 아님)
  - force-states 재도출 (y46·y58 의 UNFILTERED 가 풀렸는지 포함)
  - y46 ship 플래그를 유지할지에 대한 판단 근거
```

---

## 참고 — 워크트리 정리

작업이 끝나고 브랜치를 main에 반영한 뒤:

```bash
cd "/Users/bagjuhyeon/Library/Mobile Documents/com~apple~CloudDocs/Workspace/AgentnessArena"
git worktree remove ~/worktrees/AgentnessArena-cn-disjointness
git branch -d feat/cn-disjointness
```

머지는 **브랜치명이 아니라 불변 SHA로.** 이 저장소에는 병행 자율 라이터가 상주하고,
2026-08-03 하루에만 슬롯 열하나가 삭제된 적이 있다. 머지 직전에 `git log --oneline -1`로
HEAD가 아는 SHA에서 안 움직였는지 재확인할 것.
