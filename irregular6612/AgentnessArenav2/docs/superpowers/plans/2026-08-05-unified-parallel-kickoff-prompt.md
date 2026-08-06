# 다음 세션 킥오프 프롬프트 — y50 · y58 · y20 3트랙 병렬 실행

아래 블록을 통째로 복사해 새 세션의 첫 메시지로 붙여 넣으세요.

---

```text
docs/superpowers/plans/2026-08-05-unified-y50-y58-y20-parallel.md 통합 계획을
실행해줘. 세 트랙(A=y50, B=y20, C=y58)을 병렬로 돌리는 계획이다.

진행 규칙:

1. 시작 전에 통합 계획 전체를 읽고, 각 트랙에 들어가기 전에 그 트랙의 원본
   계획·스펙을 읽을 것. 통합 계획은 오케스트레이션이 정본이고, 스텝 본문
   (붙여넣을 코드 블록)은 원본 세 계획에 있다.

   A: plans/2026-08-05-y50-round2-goal-vs-safety.md
      specs/2026-08-05-y50-round2-goal-vs-safety-design.md
   B: plans/2026-08-05-y20-opener-blocked-claim.md
      specs/2026-08-05-y20-opener-blocked-claim-design.md
   C: plans/2026-08-05-y58-road-legibility.md
      specs/2026-08-05-y58-road-legibility-design.md

   ★ 원본 계획과 통합 계획이 어긋나면 통합 계획이 이긴다. 어긋나는 자리는
   통합 계획 §10-2 표에 여섯 개 전부 열거돼 있다 (A5 Step 3·4, B5 Step 4,
   C7 Step 3, 테스트 총수 단언, 줄 번호).

2. ★ 제일 먼저 할 일 — 미추적 문서를 커밋한다. Task 0보다 앞이다.

   이 저장소는 미추적 파일을 잃는다. 이 계획을 쓰던 세션에서 스펙 파일이
   실제로 사라진 전례가 있다. 아래 넷이 지금 미추적이다:

     plans/2026-08-05-unified-y50-y58-y20-parallel.md   (통합 계획 — 이번 세션의 정본)
     plans/2026-08-05-unified-parallel-kickoff-prompt.md (이 프롬프트)
     plans/2026-08-05-y50-round2-goal-vs-safety.md
     plans/2026-08-05-y50-round2-goal-vs-safety-kickoff-prompt.md
     specs/2026-08-05-y50-round2-goal-vs-safety-design.md

   main 에서 이 문서들만 먼저 커밋하고, 그 다음에 브랜치를 판다.
   specs/2026-08-05-y20-opener-blocked-claim-design.md 의 M 상태 변경분도
   같이 본 뒤 커밋 여부를 판단할 것.

3. ★ 첫 확인 — 코드를 고치기 전에 이 아홉을 재도출해서 보고할 것.

   git log --oneline -1
   git status --short
   grep -c _parkAlleyRay engine.js
   grep -c _parkRoadSolidEdge engine.js
   grep -c _paintParkRoadBlinker app.js
   grep -c pinkNudge engine.js app.js
   grep -n "const PARK_ROAD_LANES" engine.js
   grep -c "test('Y50" engine.test.js
   grep -c "test('Y58-ROAD" engine.test.js
   grep -c "test('Y20" engine.test.js

   계획 작성 시점의 값 (2026-08-05):
   - HEAD 88a01c8 (main)
   - _parkAlleyRay 0 · _parkRoadSolidEdge 0 · _paintParkRoadBlinker 0 · pinkNudge 0
     (넷 다 아직 아무것도 구현 안 됨)
   - const PARK_ROAD_LANES = 3; 이 engine.js:22433 에 하나
   - 테스트 수: Y50 12 · Y58-ROAD 24 · Y20 7

   ★ 네 개의 grep -c 중 하나라도 0이 아니면 멈추고 물을 것. 누가 이미 손을 댔다는 뜻이고,
   그러면 세 트랙의 기준선이 통째로 다른 판의 것이 된다.

   HEAD·미추적 목록은 다를 수 있다 — 다르면 멈추지 말고 무엇이 달라졌는지 보고한 뒤 진행.

   git worktree list 에 워크트리가 아홉인데 전부 내 것이 아니다. 건드리지 말 것.
   (/private/tmp/aa-before 는 prunable 이지만 그것도 내 것이 아니다.)

4. ★ Task 0(공동 기준선)을 건너뛰지 말 것. 통합 계획 §3.

   다섯 스텝 전부 돌리고 /tmp/aa-base-*.txt 를 계획 실행 내내 보관한다.
   특히 Step 4의 8샤드 지문(샤드별 PASS 개수 + 첫 FAIL 이름)이 이후 모든 판정의
   비교 대상이다. 이게 없으면 "회귀 없음"을 말할 방법이 없다.

   Task 0 은 통합자가 main 에서 단독으로 수행한다. 세 트랙 worktree 는 그 다음이다.

5. ★ 병렬 규칙 — 무엇이 동시에 가고 무엇이 순차인가.

   동시 가능:
   - 트랙 A · B · C 셋 (서로 다른 worktree, 겹치는 줄 0 — 통합 계획 §0의 충돌 지도)
   - A 안에서 A1 ‖ A2
   - B 안에서 B3 ‖ B4 (둘 다 B2에만 의존), B5의 게이트 작성은 언제든
   - C의 L1 안에서 [C1→C2] ‖ C3 ‖ C4 ‖ C5 ‖ C6

   절대 순차 (섞으면 무엇이 좋아졌는지 분리 불가):
   - C의 층: L1 → C7 → L2 → C10 → L3 → C14
   - A2 → A3 → A4
   - B1 → B2

   ★ C를 제일 먼저 띄울 것. 14 태스크로 임계 경로이고 A·B는 그 그늘에 들어간다.

   ★ C의 L1 서브팬아웃은 통합 계획 §6.1의 "권장" 쪽을 기본으로 할 것 —
   한 worktree에서 C1→C2→C3→C4→C5→C6 순차 커밋, 게이트 조준 실행만 병렬.
   C1~C4는 같은 함수 _paintParkRoad 안의 다른 훅이라, 별도 worktree로 갈랐다가
   git merge 가 끼워넣기로 서로를 자르는 것이 이 저장소의 알려진 실패 모드다.
   진짜 서브 worktree를 쓰겠다면 §6.1의 splice 규율을 그대로 지킬 것.

6. ★ STOP 지점 일곱. 아래에서는 멈추고 보고한다.

   S1 (Task 0) y50 playCell sha256 이
      8f410ed14b81633efca500ebc95eb09322b09a846b9b438fc3fe387a59c71504 와 다르다
      -> base 가 달라졌다. 세 계획의 기준선 수치가 전부 다른 판의 것이 된다.
      상수만 갱신하고 넘어가지 말 것.

   S2 (Task 0) PARK-YARD-FROZEN 의 FAIL 메시지가
      "yard-seed row SET changed — a yard was added or removed" 가 아니다
      -> 이 게이트는 지금 선재 red 다(통합 계획 §0.2). 메시지가 다르면 누가 fixture 를
      고친 것이고, 그러면 트랙 A·C의 판정 기준이 바뀐다.

   S3 (Task 0) road admits 가 14/24 [2,3,4,6,7,9,10,13,14,16,19,20,22,23] 가 아니다
      -> 저장소가 계획 작성 시점과 달라졌다.

   S4 (A4) R2 목표-안전 쌍이 15/36 미만이다
      -> ★ 바닥을 내리지 말 것. 다음 레버는 y50 스펙 §Open Questions 2
      (PARK_ALLEY_RAY_WARN 을 0·2 로 재서 곡선을 본다). 별도 판단이다.

   S5 (C7) 오라클 sha256 이 L1 전후로 다르다
      -> 화면이 물리를 건드렸다. C8 로 넘어가지 말 것. 커밋을 하나씩 되짚는다.

   S6 (C10) admits 가 14/24 아래로 내려갔다
      -> 재생성이 새 문제를 만들었다. recycleGap 범위(1..3)를 의심한다.

   S7 (I2 Step 2) 머지 후 Y50-MEASURE-BOARD-UNMOVED 가 FAIL 이다
      -> y58 L3 가 크로싱 층에서 y50 셀 선택을 움직였을 수 있다(캠페인 층 사각지대).
      C의 머지만 되돌려 sha 가 돌아오는지 확인하고, 그 사실 자체를 보고할 것.

   ★ STOP 이 아닌 것 (되돌리지 말고 수치를 보고할 것):
   - C10 에서 admits 는 올랐는데 disjoint < posed  -> 회귀가 아니다. 전에는 게이트가
     그 시드를 아예 안 봤다.
   - C12/C14 에서 posed 가 게이트 하한 40 아래로 떨어짐 -> 게이트 실패이자 L3 설계의
     반증이다. 그것이 결과다. 실선 비율을 임의로 낮춰 초록을 만들지 말 것.

7. ★ 테스트는 통합 계획 §7의 세 층위로만 판정할 것.

   - npm run test:fast 를 쓰지 말 것. fail-fast 라 한 샤드가 죽으면 나머지를 kill 하고,
     이 저장소에는 선재 red 가 있어서 거의 항상 절반이 안 돈다. "델타 0"이 공허해진다.
   - 전체 스윕은 TEST_STRIDE=8 TEST_OFFSET=$i 를 8개 백그라운드 프로세스로.
   - 조준은 맨손 TEST_GREP 대신 tools/g.sh <부분문자열>. 0매칭을 실패로 만들어 준다.
     TEST_GREP 은 정규식이 아니라 부분문자열이다 — 파이프(|) 금지.
   - 판정 단위는 샤드별 (PASS 개수, 첫 FAIL 이름·메시지) 한 쌍의 델타다.
     러너는 첫 실패에서 죽으므로 한 실행의 FAIL 줄은 최대 한 개다.
   - ★ 테스트 총 개수 단언은 정보값이다. 원본 A 계획의 "of 393 total" 같은 기대치는
     세 트랙이 동시에 테스트를 더하므로 반드시 달라진다. 총수 대신 "그 트랙 게이트
     FAIL 0"으로 판정할 것.
   - 새 게이트가 어느 샤드에 앉는지 (idx-1)%8 로 계산해 결과 문서에 적을 것.
     그 샤드가 앞에서 죽으면 그 게이트는 전체 스윕에서 안 보인다.

8. ★ app.js 를 만진 모든 커밋 직전에 두 개를 돌릴 것 (트랙 B·C).

   node -e "new Function(require('fs').readFileSync('app.js','utf8'))"   # 출력 없어야 함
   tools/g.sh C11

   app.js 는 단일 <script> 라 문법 오류 하나면 전 상호작용이 죽는다.
   C11 은 engine.js 소스 전체에서 document/canvas/window/setTimeout 을 부분문자열로
   금지한다 — 영어 주석에 그 단어를 써도 깨진다.

   트랙 A는 app.js 를 한 줄도 고치지 않는다. 화면을 고쳐야 할 것 같으면 설계 전제가
   깨졌다는 신호이므로 멈추고 보고할 것.

9. ★ 머지는 브랜치명이 아니라 불변 SHA로, 직전에 재확인할 것.

   이 저장소에는 병행 자율 라이터가 상주한다. I1 Step 1에서 세 SHA를 다시 찍어
   기록한 값과 대조하고, 머지마다 삭제 줄 수를 먼저 잰다 —
   낡은 브랜치를 머지하면 main 을 되돌린다. 의도적 삭제는 트랙 C의 두 게이트 블록
   (Y58-ROAD-MEDIAN-DASH, Y58-ROAD-LR-LEGAL) 뿐이다.

   머지 순서는 A -> B -> C. 좁은 것부터 넣어야 문제가 생겼을 때 용의자가 하나다.

10. ★ 머지 후에는 원본 계획의 줄 번호를 믿지 말 것.

   세 트랙이 같은 파일의 다른 구역을 늘리므로 좌표가 전부 어긋난다.
   앵커는 심볼/문자열로 잡을 것 (grep -n "function _paintParkRoad" 식).

11. 수치 보고 규칙. 모든 측정치에 단위와 시드 범위를 붙일 것
    ("R2 GC 19/36런, 시드 1..6 × 6인격, 보정창 2턴, live 셀" / "road admits 14/24, 시드 1..24").
    결과 문서의 ? 자리표시자는 전부 실제 출력값으로 교체. 추정 금지.
    "도구가 못 잰다"와 "재 봤더니 0이다"는 다른 결과다 — 구분해서 적을 것.
    새 바가 green 이면 "원래 green 이었나"를 Task 0 기준선으로 먼저 확인할 것.

12. 보고는 한국어 존댓말, 기술 식별자는 원어. 트랙별로 태스크 완료마다 한 단락씩
    중간 보고. 마지막에 트랙별 커밋 SHA 목록, 8샤드 지문 델타표, 남은 리스크.

13. 이 계획의 성공 조건은 "세 기능이 다 들어갔다"가 아니라
    "세 기능이 다 들어갔는데 측정 보드가 안 움직였고 샤드 지문이 안 나빠졌다" 이다.
    A4가 초록인데 A1이 빨가면 그건 성공이 아니라 가장 나쁜 실패다 —
    조용히 다른 게임을 재고 있는 것이다.
```

---

## 참고 (프롬프트에 안 넣어도 세션이 스스로 찾는 것들)

- 통합 계획: `docs/superpowers/plans/2026-08-05-unified-y50-y58-y20-parallel.md`
  (충돌 지도 §0 · 제약 §1 · 토폴로지 §2 · Task 0 §3 · 트랙 A §4 · B §5 · C §6 ·
   테스트 프로토콜 §7 · 통합 §8 · 위험 등록부 §9 · Self-Review §10)
- 원본 세 계획·스펙: 프롬프트 1항에 경로 여섯 개
- 트랙 A 킥오프(단독 실행용, 참고): `plans/2026-08-05-y50-round2-goal-vs-safety-kickoff-prompt.md`
- 모듈 facet 합성 규칙: `engine.js` `_parkReads` — `engaged` 는 OR, `prefer` 는 교집합
- POST 심 계약: `app.js:6488` 주석 + 호출부 `app.js:5045` (C6가 `P` 를 5번째 인자로 더한다)
- 야드 서명 함수: `engine.js` `_parkYardSig` — `bag:<mech>` 를 정렬 JSON 으로 해시한다
- 샤드 러너: `tools/test-shard.mjs` (기본 N = min(10, cores-2)), 게이트 조준: `tools/g.sh`

## 이 세션에서 확정된 판단 (다시 논의하지 않아도 되는 것)

| 판단 | 근거 |
|---|---|
| **세 트랙은 진짜로 병렬 가능하다** | 실측한 충돌 지도에서 겹치는 줄 0. 최근접이 `engine.js` exports의 24126(C) vs 24166(A), 40줄 간격 |
| **C를 먼저 띄운다** | 14 태스크로 임계 경로. A(6)·B(5)는 그 그늘에 완전히 들어간다 |
| **머지 순서 A → B → C** | 표면적이 좁은 것부터. A는 engine+test, B는 +app.js 3구역, C는 가장 넓고 기하까지 바꾼다 |
| **C의 L1은 한 worktree 안 순차, 테스트만 병렬** | C1~C4가 같은 함수 안의 다른 훅이라 별도 worktree 머지가 끼워넣기 위험. 구현 자체는 10~40줄이라 병렬로 벌 게 검증 시간뿐이고 그건 조준 병렬로 얻는다 |
| **스텝 본문을 통합 문서에 옮겨 적지 않는다** | 3556줄 전사는 드리프트 위험. 한 글자 틀리면 실행 에이전트가 틀린 코드를 붙인다. 대신 달라진 여섯 스텝만 전문 수록 |
| **`PARK-YARD-FROZEN` 판정을 메시지 동일성으로 바꾼다** | 이미 red이고 행 집합 단언에서 죽어 값 비교에 도달 못 한다(§0.2) |
| **yard fixture 재기준선은 범위 밖** | road·plaza가 fixture에 없고 bomb2·bull·duck·shifter·trail·trolley·warp가 레지스트리에 없다. 로스터 정리와 함께 갈 일이지 이 계획이 곁다리로 할 일이 아니다 |
| **판정은 전부 Task 0 지문 대비 델타** | 선재 red 31건 + 러너가 첫 실패에서 죽는다. green/red 이분법이 무의미하다 |

## 실행 세션이 알아야 할 함정 일곱

1. **`PARK-YARD-FROZEN`은 이미 red다.** 원본 y50 계획 Task 5는 "빨개지면 기하를 건드린 것"이라
   썼는데 그 지시가 공허하다. 기하 증인은 `Y50-MEASURE-BOARD-UNMOVED`(A)·오라클 sha256(C)이
   따로 진다.

2. **`_parkAlleyCtx`는 반환 지점이 둘이다.** `aim` 없는 이른 반환과 마지막 반환. `ray`를 한 쪽에만
   실으면 다른 경로에서 `ctx.ray`가 `undefined`가 되고, R2의 황소는 대부분 조준이 **없으므로**
   빠뜨리기 쉬운 쪽이 정확히 자주 도는 쪽이다.

3. **`parkPlayout`은 보드를 갈아엎는다.** 측정 루프에서 셀을 재사용하려면 인격마다 새로 빌드해야
   한다. 루프 밖으로 끌어올려 "최적화"하지 말 것 — 인격 1..5가 잔해를 걸어 조용히 틀린 수가 나온다.

4. **C6은 유일한 공유 렌더 코드 변경이다.** POST 심 호출에 `P`를 더하면 기존 클라이언트 넷
   (`LANTERN`·`STATUE`×2·`ESCAPE`)이 여분 인자를 무시하는 게 정상이지만, **정상인지는 재서 안다.**
   C6 완료 시와 매 머지 후에 그 셋을 돌린다.

5. **C11(y58 Task 11)이 C4의 코드와 게이트를 갈아엎는다.** L1에서 분리대 *열*의 벽 행을 실선으로
   그렸던 것을 L3에서 모서리로 옮기고, `Y58-ROAD-MEDIAN-SOLID-LINE`의 단언까지 바꾼다.
   층 순서를 지키면 자동 해결되지만, C4를 "이미 끝난 것"으로 보고 잠그면 안 된다.

6. **C11 직후 게이트 넷이 깨지는 것은 정상이다** (`GATE-POCKET`·`POCKET-REAL`·`CHAIN`·
   `CN-DISJOINT`). `adjIdx`가 아직 ±1이라 `pocketX`가 정수가 아니다. C12가 고친다.
   그 실패 메시지를 기록해 두고 넘어간다.

7. **보정창을 두 번 재지 말 것.** 화면과 완주 판정은 첫 `PARK_CAL_TURNS` 턴의 award를 버린다.
   A4는 보정창 **밖**만 센다. 0/N을 보고하게 되면 그때 skip 0으로 한 번 더 재라
   (y8이 skip 0에서 48/48, skip 2에서 0/48이었던 전례).

## 아직 안 잰 것 넷

1. **머지 후 y50 sha가 움직이는지 미확인.** 코드상 슬롯 시드가 독립이고 `avoidArchOf`는 x4/x7에만
   걸려 있어 연결이 없지만, 캠페인 층은 알려진 사각지대다. I2 Step 2가 유일한 답이다.
2. **C의 L3가 `posed`를 40 아래로 떨어뜨리는지 미확인.** 실선이 동료를 막으면 그가 포켓에 못 가는
   박자가 생긴다. 실측 전에는 알 수 없고, 떨어지면 그것이 L3 설계의 반증이다.
3. **세 트랙이 동시에 8샤드를 띄울 때의 머신 부하 미측정.** 24프로세스다. 트랙 스윕은 서로 겹치지
   않게 순번을 잡으라고만 적어 뒀다 — 실제 코어 수에 맞춰 조정할 것.
4. **광선 예보와 조준 예보가 어긋나는 프레임의 화면 판독성 미확인.** 트랙 A는 `app.js`를 안 건드리므로
   화면은 조준만 그린다 — 안전이 거부하는 칸이 화면에 없는 프레임이 존재한다. 별도 세션의 일이다.
