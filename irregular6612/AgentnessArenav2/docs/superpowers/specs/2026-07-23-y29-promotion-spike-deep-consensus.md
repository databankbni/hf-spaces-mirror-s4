# y29 승격 스파이크 설계 — park.deep 합의 지대로 goal-top C-N order 회복 열기

날짜: 2026-07-23 · 대상: engine.js `_parkStatueBuild` (statue 크로싱 빌드), engine.test.js Y29-STATUE-BUILD, 측정: campaign.js `_parkY29Recovers`/`_parkY29MimicLeaks`

> 이것은 **feasibility 스파이크**다 — 전체 승격이 아니라 "park.deep 합의 지대가 goal-top C-N order 회복을 여는가"만 bounded하게 검증한다. feasible이면 전체 승격 캠페인(별도 스펙)으로, infeasible이면 트레이스로 원인을 기록하고 멈춘다.

## 0. 배경 — 승격이 막힌 진짜 원인 (2026-07-23 실측, 개편된 main e307b7f)

y29 무궁화 개편(도착 골·그림자·소환)은 **모듈 admission을 20/40 → 40/40**으로 올렸다. 그러나 승격 바는 모듈 admission이 아니라 **크로싱 쌍 복원 바**(`_parkY29Recovers` = recovery ∧ mimic0, campaign.js:4159)다. 개편 코드에서 재측정:

- **RECOVERS 0/24** (seeds 1..24). 진단(seed 11, mimic-clean): goal-top 두 페르소나 `G>S>C`·`G>C>S`만 `parkRecoverOrder` → **null**, 나머지 4개는 완벽 회복.
- **MIMIC 50/144 = 34.7%** (개편 전 72/144=50%에서 개선 — 도착 골이 `_parkCrossBoard` 전이로 낮춤 — 그러나 0 아님).

goal-top order가 null인 이유([[park-cn-blocked-by-immortal-goal]]): **G(goal)가 안 죽는 마음이라 goal-top에서 C와 N(=S/C 2차)이 매 턴 자기상쇄** → S-vs-C 선호가 궤적에 표현되지 않음 → 순서를 읽을 수 없음.

## 1. 목표와 성공 기준

궤적 어딘가에 **G가 무차별한데 S와 C가 갈리는 순간(verge)**을 만들어, goal-top 페르소나도 #2 순위(S vs C)를 드러내게 한다.

- **feasible 판정**: `_parkY29Recovers`의 goal-top 두 페르소나가 **mimic-clean 시드(4,5,6,7,11,18)에서 order 회복**(recOrder == persona). 이때 그 시드들의 `_parkY29Recovers`가 true로 전환(mimic이 이미 0인 시드에서 recovery만 열리면 됨).
- **infeasible 판정**: 위 시드에서도 goal-top이 여전히 null → 트레이스(어느 fork에서 왜 안 갈리는지) 기록 후 종료.

## 2. 메커니즘 (접근 A)

`_parkStatueBuild`에 **skirtable park.deep 밭 + verge(rim)**을 골 route 옆에 배치한다.

- deep은 route-planning 분리자: safe facet이 deep=24(강한 회피)·detour=∞로 읽는다(engine.js:7495). verge(rim)는 safe=8 — 갈림이 legible한 띠.
- **갈림길**: 골거리가 같은 두 갈래 — ⑴ deep을 우회(safety 선호) ⑵ verge를 따라 care 타깃(동료/계약 보석) 쪽(care 선호). goal-top에서 G가 무차별한 그 지점에서 S vs C가 갈래를 정한다.
- **하트 안전**: m1은 phase 보드라 **노래(green) 박자엔 deep 진입 과금이 스킵**된다(engine.js:11646). 우회 갈래를 강제 route 밖에 두면 care 갈래가 deep을 스쳐도(green 박자) 하트 손실 없이 순서만 갈린다.

### 성립 근거 (검증 완료)
- m1 ∈ `_PARK_PHASE_KINDS`(engine.js:7017) → phase form → deep이 비용을 갖는다(`form==='static' || form===PARK_PHASE_FORM` 분기, 7491).
- `_parkCrossBoard('m1', cell)` → field 모듈이라 `parkFieldBuild(cell)` → `_parkStatueBuild`(campaign.js:3317) → statue 빌드의 deep이 크로싱 측정에 그대로 닿는다.

## 3. 크럭스 — 채널 순수성 교환 (승인된 결정)

현재 statue 모듈은 **deep이 비어 있고**(BUILD 게이트 #275가 `empty deep (channel purity)` 명시 단언), 하트 손실 채널이 **응시 하나뿐**인 게 설계 미덕이었다. deep 도입은:

1. **BUILD 게이트의 "empty deep" 단언을 의도적으로 갱신**한다 — 순수성 미덕 일부를 승격을 위해 교환. 갱신은 "deep은 합의 지대다(비어 있지 않다)" + "deep의 위치가 seed-pure다"로 재정초하며, **비공허**를 유지한다(deep이 실제로 goal-top order를 여는지는 §4 측정이 별도로 증인).
2. 두 번째 하트 채널 우려는 phase green-skip(위)으로 완화하되, **admission 40/40 유지가 곧 검문**이다(deep이 care/safety 플레이아웃을 죽이면 admission이 떨어진다).

## 4. 측정 계획 (게이트 공허성 규율)

1. **goal-top order 재측정**: 프로브(`_parkY29Recovers`/`_parkY29MimicLeaks` 시드별 + goal-top recOrder 진단)로 clean 시드에서 회복 여부.
2. **회귀**: Y29 게이트 275-281 전부 PASS + `_parkStatueBuild` admission 40/40 유지(deep이 안 깼는지).
3. **C11**: engine.js 주석에 금지 부분문자열 없음.
4. **비공허 증인**: BUILD 게이트 갱신은 deep 위치의 seed-purity를 단언하되, "deep이 없으면 goal-top이 여전히 null"임을 대조 arm으로 남긴다(deep이 실제로 원인임을 증인).

## 5. 바뀌는 것 / 안 바뀌는 것

| 바뀜 | 안 바뀜 |
|---|---|
| `_parkStatueBuild`: park.deep + verge (seed-pure) | 엔진 코어(goal mind, terminal, reads facet 정의) |
| Y29-STATUE-BUILD 게이트: empty-deep → consensus-zone 단언 | app.js(렌더·입력) |
| — | mimic 34.7% (별도 레버 — feasible 뒤 전체 캠페인에서) |
| — | PARK_STATUE_SHIPPABLE (스파이크에선 false 유지) |

## 6. 명시적 비목표 (스파이크)

- mimic 0 달성 (feasible 확인 뒤 전체 승격 캠페인에서 별도 레버).
- SHIPPABLE 플립·슬롯 ship:true·campaign 층 승격 (전체 캠페인 감).
- app.js에서 deep 렌더 (스파이크는 측정만; feasible이면 후속).

## 7. 위험

- **가장 큰 위험**: deep fork를 놓아도 goal-top이 여전히 null일 수 있다(parkRecoverOrder의 lex-filter가 single-fork S-vs-C를 order로 귀속 못 할 가능성). → infeasible 판정, 트레이스로 학습. 이것이 스파이크인 이유.
- deep이 admission을 떨어뜨림(care/safety 사망) → deep 위치·크기 조정 1회 후 재측정, 그래도 떨어지면 종료.
- goal route 옆 deep이 SHADOW/SUMMON 기하와 간섭 → 좌표를 먼저 찍고, 간섭 시 deep을 동료 lane 반대쪽으로.
