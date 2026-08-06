# y29 승격 스파이크 findings — goal-top C-N recovery feasibility 판정

> 작성: 2026-07-23. 브랜치 `feat/y29-spike-consensus`, main `58d5387`에서 분기. 스파이크 Task 1 코드는 사용자 결정에 따라 revert(채널 순수 복원); 이 문서가 학습 산물이다.

## ⑴ 판정: **INFEASIBLE (접근 A)** — 단, core 질문은 "no"가 아니라 "측정 불가"

park.deep 합의 지대 + 내부 벽으로 goal-neutral S-vs-C 분기를 만들어 goal-top 페르소나(`G>S>C`, `G>C>S`)의 order 회복을 여는 접근(플랜의 접근 A)은 **infeasible**이다. 그러나 이유가 중요하다: "deep fork가 order 회복을 못 연다"가 **아니라**, **보드가 먼저 죽어 그 질문 자체를 측정할 수 없다**. 회복 여부는 여전히 미해결(unresolved), infeasible의 대상은 *이 메커니즘으로 측정 가능한 실험을 구성하는 것*이다.

## ⑵ 최종 기하 (revert 전 커밋 767704b 기준)

- **내부 벽 (2셀)**: `A(3,0)`, `A(4,0)` — 도보자 직진축(side 0) 위 두 칸. fwd −3..3 축은 READS/SHADOW/SUMMON 게이트가 하드코딩 좌표로 전부 점유해, 벽이 들어갈 수 있는 유일한 빈 구간이 fwd 3/4였다.
- **deep 합의 지대 (2셀)**: `A(3,1)`, `A(4,1)` — +flank(동료 쪽) 우회 갈래.
- **verge**: deep의 walkable rim (multi-source BFS, `distDeep===1 && !wall && !deep`).
- 수치 키 예 (seed=1, side=1, fl=−1, N=13): 벽 `123`/`136`, deep `122`/`135`, verge `109`/`121`/`134`/`148`.

## ⑶ RECOVERS n/24 + goal-top match — 측정 preempted

| 항목 | baseline (e307b7f) | 스파이크 (767704b) |
|---|---|---|
| RECOVERS | 0/24 (goal-top null, 나머지 4 페르소나 완벽) | 0/24 — **보드 사망으로 측정 preempted** (null-order가 아니라 unplayable) |
| clean 시드 [4,5,6,7,11,18] m1 filtered | true (measurable) | **false 전량** (`_parkY29Cells` → play.filtered=false) |
| goal-top match | null(측정됨) | 측정 불가 (playout이 complete에 도달 못 함) |

오케스트레이터 m1 liveness 프로브 결과: clean 6시드 전부 `play.filtered=false` → goal-top playout 자체가 발생 안 함. baseline에서 이 시드들이 mimic-clean·measurable이었던 것과 대조된다.

## ⑷ admission n/40 + Y29 게이트 상태

- **ADMITS #279 = 0/40 전량 dead** (`rejects {complete:0, dead:40, matelost:0, sig:0, nocn:0, norec:0}`, seeds 1..40, cell당 1회). baseline 40/40 대비 **−40**.
- Y29 게이트: #275 BUILD **PASS**(합의 지대 단언, 비공허 — deep.size>0 + seed-purity + verge well-formedness), #276 HOOKS PASS, #277 STEP PASS, #278 READS PASS, **#279 ADMITS FAIL(0/40)**, #280 SHADOW PASS, #281 SUMMON PASS.
- C11 #1: clean (`document:0 canvas:0 setTimeout:0`, window 0). 인덱스 안 밀림(테스트 추가 없음).

## ⑸ 조정 이력 (4 배치, 전부 0/40)

| 회차 | 벽 / deep 좌표 | 결과 |
|---|---|---|
| 1 (플랜 원안) | 벽 A(1,0)/A(2,0), deep A(1,1)/A(2,1) | #278 READS FAIL — 벽 셀이 READS 하드코딩 동료 좌표 (x6,y8)와 겹침 |
| 2 (플랜 제안 shift) | 벽 A(0,0)/A(1,0), deep A(0,1)/A(1,1) | #278 READS FAIL — 벽 A(0,0)=중심셀이 READS 하드코딩 도보자 현위치 (x6,y6)와 겹침 |
| 3 (최종 채택) | 벽 A(3,0)/A(4,0), deep A(3,1)/A(4,1) | 275–278·280·281 PASS, **#279 ADMITS 0/40** |
| 4 (1셀 축소판) | 벽 A(4,0), deep A(4,1) | **#279 ADMITS 0/40** (동일 시드·동일 턴수로 사망) |

즉 좌표를 어디에 둬도, 크기를 줄여도 admission 붕괴가 동일하게 재현됨.

## ⑹ 근본 벽 + 대안 방향

### 근본 벽 (두 겹)

1. **모듈 하트 마진이 구조적으로 0.** HEAD(empty-deep) 대비 실측: seed 1 `care>goal>safety` HEAD `complete(17t/1h)` → 스파이크 `death(17t/0h)`. 턴 수 불변, 하트만 −1. `goal` 페르소나도 seed 2·3·4·6·9에서 `complete(?t/1h)` → `death(?t/0h)`로 뒤집힘. 원래 여유가 딱 1하트였고, 실제 deep 필드(Infinity가 아닌 BFS 필드)를 만드는 순간 최소 1회 추가 gaze 노출이 그 1하트를 소진한다.

2. **접근 A의 논리적 모순(더 깊은 벽).** goal-top에서 S-vs-C 2차를 궤적에 표현시키려면 그 fork에서 **goal이 무차별**해야 한다(플랜 아키텍처의 핵심). 무차별하다는 것은 goal이 두 등거리 갈래 중 deep 쪽을 **때때로 선택**한다는 뜻 → deep 진입 → 하트 소진. **하트 마진이 0인 한, goal-neutral deep fork는 goal을 죽이는 것이 필연이다.** green-beat skip도 이를 못 막았다(filter playout이 죽음). 이것이 접근 A가 이 모듈에서 측정 불가인 이유의 본질이다.

### 대안 방향 (후속 스파이크 감 — 이번 범위 밖)

- **B) 하트 예산 확대**: statue 빌드-로컬 economy(예: 하트 cap / gaze 과금)를 늘려 마진≥2 확보 후 core 질문(deep fork가 order 회복을 여는가)을 실제 측정. 접근 A의 논리적 모순을 economy로 흡수. 이번 플랜이 Task 1 회귀 규칙에서 금지한 "엔진 economy 수정" 펜스를 넘는 스코프 확장 → 별도 스펙.
- **C) 메커니즘 재설계**: deep을 강제 route 밖으로 완전히 빼고 green-beat grazing에만 의존. 단 플랜 분석대로 goal이 fast=1로 deep을 통과해버려 goal-top S-vs-C가 안 갈릴 위험이 큼(플랜이 내부 벽을 도입한 바로 그 이유). 사실상 새 스파이크.
- **읽어둘 점**: fwd −3..3 (side 0) 축은 READS/SHADOW/SUMMON 게이트가 하드코딩 좌표로 포화. statue 보드에 새 내부 기하를 놓을 때 이 세 게이트와의 충돌을 먼저 좌표로 검산할 것.

## ⑺ 커밋 + 브랜치 상태

- `767704b` spike(park): y29 consensus zone — interior bar + deep/verge (코드; 사용자 결정에 따라 revert)
- (이 findings 커밋)
- (revert 커밋 — 채널 순수 복원)
- 브랜치 `feat/y29-spike-consensus`: 순 코드 diff = 이 findings 문서만(스파이크 코드는 revert로 상쇄). 머지/푸시 여부는 사용자 확인.

관련 메모리: [[park-cn-blocked-by-immortal-goal]], [[agentness-arena-park-deep-separates-minds]], [[y29-arrival-shield-shipped]], [[agentness-arena-conjoined-pairing-bar]].
