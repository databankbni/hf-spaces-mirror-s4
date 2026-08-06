# 테스트 스위트 병렬화 — 몬스터 분할과 stride 샤딩

**날짜:** 2026-07-30
**상태:** 설계 (구현 계획: `plans/2026-07-30-test-suite-parallelization.md`)

## 목표

`engine.test.js` 전체 검증의 벽시계 시간을 **43.3분(2600초, 풀런 실측 완주) → 8분 이하**로 줄인다.
게이트 강도는 한 곳도 약화하지 않는다 — 스윕 축소 없음, 엔진 캐싱 없음, 시드 범위 그대로.

## 측정 근거

모든 수치는 2026-07-30 실측이다 (10코어 darwin, timing-hook로 PASS 라인별 델타 측정).

### 실측 1. 시간 분포는 극단적으로 치우쳐 있다

| 테스트 | 실측 |
|---|---|
| §9.1 `reach_zones-C1` (engine.test.js:2760) — 7 seeds × 3 rounds × 13 seats × 17 rules = 4,641 `makeBoard`, 개당 ~185ms | **859.1초** |
| #111 `SLICE2-GATE real scheduled campaign` (engine.test.js:3098) — 4 seeds × `_driveSlice2` | **416.4초** |
| `CROSS-REPAIR-P1-SWEEP` (engine.test.js:8629) — 24 seeds × 전 출하 슬롯 `parkCrossings` (주석의 "~165s"는 출하 10→13종으로 낡음) | **541.4초** |
| #108 SLICE2 per-phase escapability | 42.0초 |
| §9 spawn-pass-safety 스윕 (8,160 checks) | 41.3초 |
| #6 C3 POLICY-level | 38.5초 |
| 나머지 #1–110 구간 105개 **합계** | ~50초 |
| 꼬리 park 게이트 75개 (#270–344) | ~14분 |

상위 3개가 **30분**이다. 나머지는 60초를 넘는 개별 테스트가 (꼬리 일부 스윕형 제외) 거의 없다.

### 실측 2. 테스트는 프로세스 경계에서 독립이다

- 중간 청크(`TEST_FROM=150 TEST_TO=155`) 단독 실행: 통과, 56초.
- 꼬리 청크(`TEST_FROM=260 TEST_TO=269`) 단독 실행: 통과, 50초.
- `TEST_FROM=270 TEST_TO=400` 단독 실행: 통과 (#344까지).
- 공유 fixture 없음 — 모듈 레벨은 시드 목록·canon 헬퍼뿐, `buildMemoryBundle` 등 무거운 것은 전부 test 본문 안.

→ **프로세스 샤딩은 안전하다.** 이미 있는 `TEST_FROM/TEST_TO` 인프라가 그 증거다.

### 실측 3. `ALL PASS` 요약이 파일 중간에 있다 (실버그)

요약 출력은 engine.test.js:11557 (`_idx`=269 시점)인데 런타임 등록 총수는 **344개**다.
병렬 모듈 머지가 요약 라인 *뒤에* 게이트를 붙여 온 결과로, 풀 런은 중간에 "ALL PASS 269"를
찍고 꼬리 75개는 최종 요약 없이 끝난다. 꼬리 실패는 exit 1로만 드러난다.

### 실측 4. 파일 크기는 실행 병목이 아니다

`require('./engine.js')` 0.65초. 전 테스트 스킵 시 스위트 상주 비용은 초 단위.
따라서 샤드 프로세스 N개의 기동 오버헤드는 무시 가능하다.

## 설계 결정

### D1. 몬스터 3개를 시드축으로 분할한다 (게이트 강도 불변)

병렬화의 벽시계 하한은 코어 수가 아니라 **최장 단일 테스트**다(859초). 분할 없이는 샤딩 효과가 14분에서 막힌다.

- **`reach_zones-C1`**: 바깥 루프 `[1,2,3,7,9,17,21]`이 시드별로 완전 독립 (누적 변수 cmp/leaked가 시드 간 상호작용 없음). 시드당 test() 1개 × 7. 각 ~123초, cmp는 시드당 39, **합 273 유지를 분할 검증에서 단언**한다 (게이트 공허성 원칙: 분할 전후 델타 0 증명).
- **#111 SLICE2 real scheduled campaign**: 시드 `[1,2,4,7]`별 test() 1개 × 4, 각 ~104초. 단 cross-seed vacuity 단언(`anyRel`/`anyPhase` — 시드들 중 어딘가는 relational/phase 계열에 도달)은 시드 간 OR라 그대로 쪼갤 수 없다. 처리: 분할 검증 런에서 시드별 `phaseSeen/relSeen`을 실측해 **true로 측정된 시드의 test()에 per-seed 단언으로 내린다**. 원 게이트가 green이므로 각 계열에 대해 최소 1개 시드는 true — teeth는 보존되고, cross-test 상태 없이 자기완결된다.
- **`CROSS-REPAIR-P1-SWEEP`**: 시드 `1..24`를 6개씩 4그룹 test()로, 각 ~135초. fallback 카운터 델타 단언은 그룹별 델타 0으로 내린다 — 카운터가 단조증가이므로 "전체 델타 0 ⇔ 그룹별 델타 0 ×4"는 정확히 동치다.

**하지 않는 것:** `makeBoard`의 intersection-over-all-rules 배치를 엔진 쪽에서 ruleSet 무시하고 캐싱하는 것.
이 게이트가 검증하는 명제 자체가 "좌석 룰이 배치에 영향 없음"이므로 그런 캐싱은 게이트를 공허하게 만든다.

### D2. 샤딩은 stride(모듈러) 방식 — bin-packing이 아니라

`TEST_FROM/TO`는 연속 구간만 표현한다. 대신 `test()`에 두 줄을 더한다:

- `TEST_STRIDE=N TEST_OFFSET=k` → `_idx % N === k`인 테스트만 실행 (`FROM/TO`와 합성 가능).

stride를 고르는 이유:
- 분할된 몬스터 조각들(연속 인덱스 7+4개)이 **자동으로 서로 다른 샤드에 흩어진다**. 타이밍 프로파일 기반 bin-packing 없이도 균형이 잡힌다 (조각 최대 ~123초 ≪ 샤드당 ~5-6분).
- 재현이 한 줄이다: 실패 샤드 = `TEST_STRIDE=10 TEST_OFFSET=3 node engine.test.js`.
- 스위트가 자라도(매주 자란다 — 30일간 136커밋) 유지보수할 프로파일 데이터가 없다. YAGNI.

### D3. 샤드 러너 `tools/test-shard.mjs` — 전수 카운트가 곧 teeth

N개 자식 프로세스(`TEST_STRIDE=N, TEST_OFFSET=0..N-1`)를 띄우고:

- PASS 라인을 샤드 접두어로 스트리밍 병합.
- **anti-vacuity 단언: Σ(샤드별 PASS 수) === 등록 총수 `_idx`** (각 샤드의 요약 라인에서 파싱).
  stride 버그·조용한 스킵은 여기서 잡힌다 (레지스트리 표면 사각지대 메모리와 같은 원리 — 배선을 세어라).
- 자식 하나라도 exit≠0이면 즉시 전체 exit 1 + 실패 샤드 재현 커맨드 출력.
- `npm test`(순차)는 그대로 두고 `npm run test:fast`로 노출.

### D4. `ALL PASS` 요약은 `process.on('exit')`로 옮긴다

- 등록이 요약 *뒤에* 붙는 구조적 사고를 원천 차단 (실측 3의 재발 방지).
- 실패 시(`process.exit(1)` 경로) 요약을 찍지 않도록 failed 플래그 가드.
- `TEST_TIMINGS=<path>` 지정 시 테스트별 ms를 JSON으로 덤프 — 느려진 테스트를 커밋 단위로 추적하고, 60초 초과 테스트가 새로 생기면 D1 패턴으로 분할할 근거 데이터.

### D5. 하지 않는 것들

- **engine.js/app.js 물리 분할 없음.** 소스 스캔 게이트 11개가 경로를 하드코딩하고 C11 스캔·UMD 꼬리·index.html 로딩에 파급된다. 실측 4가 보여주듯 파일 크기는 실행 병목이 아니다. 편집 병목은 별도 문제로, 이 스펙 범위 밖.
- **worker_threads 없음.** 프로세스 샤딩으로 충분하고, 자식 프로세스는 격리가 공짜다.
- **테스트 프레임워크 도입 없음.** self-contained 러너는 이 리포의 의도된 제약(C11: node built-ins only)이다.

## 완료 정의

1. `npm run test:fast`가 10코어에서 **wall ≤ 8분**, Σ PASS === 등록 총수(분할 후 357개 예상: 344 − 3 + 7(rz 시드) + 4(slice2 시드) + 1(family teeth) + 4(p1-sweep 그룹)).
2. `npm test`(순차)는 동작·출력 형식 불변, 요약은 항상 마지막 줄.
3. 분할 전후 등가 증명: reach_zones-C1 cmp 합 273, #111 시드별 단언이 원 단언의 상위집합.
4. `TEST_FROM/TO` 청크 번호를 참조하는 문서·메모리 갱신 (인덱스 시프트 — C11 청크 함정 메모리).
