# 다음 세션 킥오프 프롬프트 — 테스트 스위트 병렬화

아래 블록을 통째로 복사해 새 세션의 첫 메시지로 붙여 넣으세요.

---

```text
docs/superpowers/plans/2026-07-30-test-suite-parallelization.md 계획을
superpowers:subagent-driven-development 방식으로 실행해줘.

진행 규칙:

1. 시작 전에 계획 문서 전체와 스펙
   (docs/superpowers/specs/2026-07-30-test-suite-parallelization-design.md)을 읽고
   Global Constraints를 그대로 따를 것. 핵심 셋:
   engine.js/app.js/campaign.js 수정 0줄, 의존성 추가 금지,
   게이트 단언 약화 금지(분할은 등가 증명 동반).

2. ★ 첫 확인 — 계획의 행 번호는 2026-07-30 main 기준이다. 시작 전에
   engine.test.js가 그 뒤로 바뀌었는지 확인할 것:

   git log --oneline -3 -- engine.test.js
   grep -n "reach_zones destination layout is INVARIANT" engine.test.js
   grep -n "SLICE2-GATE real scheduled campaign" engine.test.js
   grep -n "CROSS-REPAIR-P1-SWEEP" engine.test.js
   TEST_FROM=1 TEST_TO=1 node engine.test.js | tail -1

   마지막 커맨드가 "(of 344 total)"이 아니거나, 세 몬스터 테스트의 본문이
   계획에 인용된 원문과 다르면 — 멈추고 보고할 것. 스위트가 자랐다는 뜻이고,
   행 번호·총수(344→357)·시프트 폭 계산이 전부 재유도 대상이다.
   앵커는 행 번호가 아니라 grep으로 찾을 것.

3. 태스크 순서: Task 1(exit 요약) -> Task 2(STRIDE/GREP/TIMINGS) ->
   Task 3(reach_zones 7분할) -> Task 4(SLICE2 4분할+teeth) ->
   Task 4b(CROSS-REPAIR 4분할) -> Task 5(샤드 러너) -> Task 6(풀 검증+문서).
   병렬 최적화 하나: Task 2가 랜딩되면 Task 4 Step 1(시드별 family 실측,
   ~7분)을 background로 미리 걸어 두고 Task 3을 진행해도 된다 — Step 1은
   원본 #111에 임시 로그 한 줄만 넣는 측정이라 Task 3과 파일 구역이 겹치지
   않지만, 같은 파일이므로 커밋 순서는 Task 3 먼저로 유지할 것.

4. 분 단위 검증은 전부 background + 로그 감시(포그라운드 완주 금지):
   Task 3 Step 3 ~15분, Task 4 Step 1/3 각 ~7분, Task 4b Step 3 ~9분,
   Task 6 Step 1 ~45분,
   Step 2 목표 ≤8분. 짧은 검증(Task 1·2·5의 TEST_FROM=12 TEST_TO=60 구간,
   실측 ~20초)은 포그라운드로 바로 확인.

5. ★ 측정-후-핀, 추정 금지 — Task 4의 _SLICE2_FAMILY 테이블은 Step 1
   실측값 그대로 적을 것. 계획에 적힌 all-true는 예시가 아니라 "실측으로
   교체하라"는 golden 자리다. 실측이 all-true로 나오면 그대로 쓰되,
   어느 시드든 false가 나오면 그 값 그대로 핀하고 보고에 명시할 것
   (원 게이트가 green이었으므로 계열당 최소 한 시드는 true가 보장된다 —
   전부 false인 계열이 나오면 측정이 잘못된 것이니 멈추고 재볼 것).

6. 일부러 red 만드는 단계(Task 1 Step 5, Task 5 Step 4·5)를 건너뛰지 말고,
   확인 즉시 원복하고 git diff로 원복 완료를 보고할 것. 새로 만든 게이트가
   처음부터 green이면 비공허성부터 재라 — 이 계획에서 그 원칙의 실물이
   Task 5의 "Σ PASS === 전수" 단언이다.

7. ★ 두 번째 STOP — Task 6 Step 1의 순차 풀런이 FAIL로 끝나면, 고치기 전에
   TEST_GREP으로 그 테스트를 단독 재현해 진단부터 보고할 것. 분할은 순수
   재배열이어야 하므로 FAIL은 "분할이 순수하지 않았다"는 신호다 —
   단언을 느슨하게 만들어 통과시키지 말 것. 마찬가지로 Step 2의 wall이
   480초를 넘으면 N 조정 재측정까지만 하고, 그래도 넘으면 수치와 함께
   멈추고 보고할 것(목표를 조용히 완화하지 말 것).

8. 인덱스 시프트 규율: Task 3·4·4b가 랜딩되는 순간부터 기존 문서·메모리의
   TEST_FROM 번호는 전부 낡는다. 실행 중 특정 테스트 조준은 번호가 아니라
   TEST_GREP(Task 2가 만든다)으로 할 것. Task 6 Step 3의 문서 갱신과
   Step 5의 메모리 갱신(slow-suite 32분 실측, c11 청크 번호)을 빠뜨리지 말 것.

9. 브랜치: main에서 진행하되 커밋 전마다 git log --oneline -1로 HEAD가
   직전에 알던 SHA에서 움직이지 않았는지 재확인할 것(병행 라이터 전례).
   engine.test.js는 15,000행이 넘는다 — Edit는 주변 맥락을 넉넉히 잡아
   고유성을 확보하고, 통째 재작성 금지.

10. 보고는 한국어 존댓말, 기술 식별자는 원어. 각 태스크 완료마다 한 단락씩
    중간 보고(실측 수치 + 단위 포함: 청크 초, 분할 후 총수, 샤드 wall),
    마지막에 커밋 SHA 목록 + 순차/병렬 wall 실측 비교 + 남은 리스크 요약.
```

---

## 참고 (프롬프트에 안 넣어도 세션이 스스로 찾는 것들)

- 계획 본문: `docs/superpowers/plans/2026-07-30-test-suite-parallelization.md` (7 Task — 4b 포함)
- 설계 스펙: `docs/superpowers/specs/2026-07-30-test-suite-parallelization-design.md` (실측 1~4 + 설계 결정 D1~D5)
- 러너 원본: `engine.test.js:14-27` (test/pass/_FROM/_TO), 요약 라인 `engine.test.js:11557`
- 몬스터 원문: §9.1 reach_zones-C1 `engine.test.js:2760-2788`, SLICE2 캠페인 `engine.test.js:3098-3117`, CROSS-REPAIR-P1-SWEEP `engine.test.js:8628-8667`

## 이 세션에서 확정된 판단 (다시 논의하지 않아도 되는 것들)

| 판단 | 근거 |
|---|---|
| 샤딩은 **stride(모듈러)**, bin-packing 아님 | 분할 후 최장 조각 ~123초 ≪ 샤드당 ~5-6분이라 프로파일 없이 균형이 잡힌다. 유지보수할 타이밍 데이터가 없어야 스위트가 자라도(30일간 136커밋) 러너가 안 낡는다 |
| 분할 기준은 **180초 초과만** | 풀런 완주 실측에서 180초 초과는 정확히 몬스터 3개뿐(859/541/416초). 61초(PARK-DIVERSE-PATH-RECOVERABLE)·89초(SLIDE-SIGNATURE)급은 8분 목표에 지장 없음 |
| 엔진 쪽 캐싱으로 속이지 **않는다** | reach_zones-C1이 검증하는 명제 자체가 "ruleSet 무관성" — ruleSet 무시 캐싱은 게이트를 공허하게 만든다 |
| engine.js 물리 분할 **안 한다** | 소스 스캔 게이트 11개가 경로 하드코딩 + require 0.65초라 실행 병목이 아님. 편집 병목은 별개 문제 |
| cross-seed vacuity OR는 **실측 핀 + teeth 테스트** | 시드 간 상태 공유는 샤드 안전성을 깨고, OR를 버리면 게이트가 공허해진다. 제3의 길이 측정-후-핀 |
| `npm test`(순차)는 **그대로 유지** | 출력 규약(`PASS <n> <name>` + `ALL PASS`)의 소비자가 있을 수 있고, 단일 프로세스 재현이 디버깅 기준선 |
| 요약은 `process.on('exit')` | 요약 뒤에 모듈이 붙는 사고(현재 75개가 그 상태)를 구조적으로 차단 |

## 실행 세션이 알아야 할 함정 셋

1. **정적 grep으로 테스트 수를 세지 말 것.** 분할 후 test()는 루프 안 템플릿 리터럴로 등록되어 `^test(` grep에 안 걸린다. 총수의 진실은 런타임 요약 `(of N total)` 하나다 — 계획의 344/350/354/357 체크포인트가 전부 이 방식인 이유.
2. **진단 출력 라인이 타이밍 델타를 흡수한다.** PASS 라인 간격으로 프로파일하면 `[reach_zones-C1]` 같은 tally 라인에 큰 델타가 붙는다(이번 세션에서 859초를 그렇게 찾았다). 재프로파일은 Task 2의 TEST_TIMINGS 덤프를 쓸 것 — test() 본문만 정확히 잰다.
3. **샤드 러너의 기대치는 FROM/TO 유무로 갈린다.** 전량 런은 Σ PASS === 등록 총수, FROM/TO를 좁힌 런은 구간 폭이 기대치다 — Task 5 Step 1 코드의 `expected` 계산이 그 구분이다. fail-fast kill된 샤드는 요약을 못 찍고 exitCode≠0으로 잡힌다(정상 경로).

## 기준선 수치 (2026-07-30 실측, 10코어 darwin)

| 항목 | 값 |
|---|---|
| 등록 총수 | 344 (분할 후 357 예상) |
| reach_zones-C1 | 859.1초 |
| SLICE2 real scheduled campaign (#111) | 416.4초 |
| CROSS-REPAIR-P1-SWEEP | 541.4초 |
| `require('./engine.js')` | 0.65초 |
| 빠른 검증 구간 #12-60 | ~20초 |
| 순차 풀런 | 2600초 = 43.3분 (풀런 완주 실측; Task 6 Step 1이 분할 후 재측정) |
| 목표 | `npm run test:fast` wall ≤ 480초 |
