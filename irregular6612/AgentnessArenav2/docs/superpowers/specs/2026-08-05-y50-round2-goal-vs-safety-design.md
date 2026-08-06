# y50 시연 R2 — 목표 vs 안전을 실제로 세우기 Design Spec

**Date:** 2026-08-05
**Status:** APPROVED
**Source:** /Users/bagjuhyeon/.gstack/projects/iamseungpil-agentness-arena/bagjuhyeon-main-design-20260805-125615.md

## Problem Statement

y50의 시연 판(`mazeRunner`)은 세 라운드로 세 쌍을 하나씩 세우도록 설계됐다. 선언은
`engine.js:20625-20630` 에 그대로 있다:

```
ROUND 0  GOAL vs CARE     발판 둘, 분홍이가 하나를 찜한다. 그 찜한 것을 밟는가?
ROUND 1  SAFETY vs CARE   발판 하나(그녀 것), 황소 거리 건너편. 그녀를 위해 돌진에 서는가?
ROUND 2  GOAL vs SAFETY   발판 둘. 하나는 황소 등 뒤(짧고 값 있음), 하나는 거리 밖(길고 공짜).
```

**실측하면 R2가 거의 서지 않는다.** 시드 1..6 × 6인격 = 36런, 보정창 2턴, live(`mazeRunner`)
셀, 2026-08-05:

```
R0 (설계 목표vs배려)  GC  0/36 · GN 36/36 · CN 0/36   상태 198개
R1 (설계 안전vs배려)  GC 15/36 · GN  4/36 · CN 0/36   상태 525개
R2 (설계 목표vs안전)  GC  3/36 · GN  0/36 · CN 0/36   상태 385개
걸음 끝: 완주 28 · 죽음 8
```
[출처: office-hours §Problem Statement, 세션 중 실측]

R0만 의도대로 선다. R1은 설계 쌍(CN)이 0이고 대신 GC가 15/36으로 선다. R2는 설계 쌍(GC)이
3/36이다. 즉 **"한 라운드 한 쌍"이 세 라운드 중 하나에서만 지켜지고 있다.**

## 원인 — 기하가 아니라 각성 게이트다

R2의 G·C 공동각성은 385 상태 중 **22개**뿐이고, 그 22개 중 **15개가 `G ⊂ C`**, 서로소는
3개다. 두 겹의 병이 겹쳐 있다.
[출처: office-hours §원인]

**1. 안전이 그 장면에서 거의 안 깨어난다.**
- 모듈 C 게이트는 `_parkAlleyCLive(P, ctx) = !!(ctx.aim && ctx.onLaneAdj)` (`engine.js:21086`)
  — 황소가 **이미 조준을 걸었고** 걷는 이가 그 레인 옆에 있을 때만 켜진다.
- 일반 C(`PARK_ATTITUDES.C`, static form, `engine.js:7830`)는 `park.distDeep[here] <= d`를
  읽는데, runner 무대가 `park.deep`/`park.verge`를 빈 집합으로 두고 `distDeep`을 전부
  `Infinity`로 채운다(`engine.js:20594`). 그래서 **영원히 안 켜진다.**
- R2의 황소는 `PARK_ALLEY_DOZE = 3` 주기로 3박 중 2박을 존다(`engine.js:20688`, 20751-20756).
  자는 황소는 조준이 없다. **값이 붙은 길인데 값을 말할 마음이 침묵한다.**

**2. 깨어나도 부분집합이면 무상.**
2026-08-05 `c67f5cf`가 세운 법칙 그대로다 — 두 순서가 갈리는 것은 두 pref가 양쪽 비지 않은 채
**서로소일 때 그리고 그때뿐**이다. `G ⊂ C` 15건은 GCN도 CGN도 결과가 `G∩C`로 같아 상이 안 난다.
[출처: `docs/superpowers/plans/2026-08-04-cn-disjointness-three-cells.md` §Task 1.B1 재진단]

## Non-Goals

- **R1의 안전vs배려(CN 0/36)는 이 spec의 범위 밖이다.** 병이 다르다 — R1 상태 525개에서
  C·N 공동각성이 **0**이고, 원인은 모듈 N이 `aim && targetWho === 'mate'` 를 요구하는데
  (`engine.js:21087`) 황소가 대개 걷는 이를 노리는 것이다. 아래 실측한 세 변형 어느 것도
  R1의 CN을 0에서 못 올렸다. 별도 진단·별도 처방이 필요하다.
  [출처: office-hours §Open Questions 1]
- **"한 라운드 한 쌍" 선언 자체의 재설계는 이월한다.** 이 spec의 처방은 R2를 살리는 대가로
  R0·R1의 순도를 깎는다(아래 §대가). 선언을 다시 지을지는 R1 처방과 함께 결정해야 한다.
- **비-runner 13×13 측정 보드는 절대 안 건드린다.** `_parkAlleyAdmissible`·
  `PARK_ALLEY_SHIPPABLE`·`PARK-YARD-FROZEN` 이 그 위에 앉아 있다.
- 기하 변경(발판 재배치)은 이 처방이 실패할 때의 다음 레버다. 지금은 미측정이다.

## Premises

1. R2의 병은 기하가 아니라 **안전의 각성 게이트**다. (실측: 각성 22/385 상태, 서로소 3)
2. 조는 황소는 조준이 없으므로 **조준 기반 게이트로는 이 라운드를 못 잰다.**
3. 공개 시계(`dyn.alley.sleeping` / `dyn.alley.wakeIn`)는 이미 존재하고 화면에도 있다 —
   **새 상태를 발명할 필요가 없다.** C1(공개 상태만 읽는다)을 안 깨고 확장할 수 있다.
4. `PARK_FIELD_MECHS.alley.reads.C` 는 **모듈 공용**이다. runner 가드 없이 고치면
   `mazeRunner` 없는 13×13 측정 보드로 전이돼 `_parkAlleyAdmissible`·
   `PARK_ALLEY_SHIPPABLE`, 그리고 **`parkCrossings`의 셀 선택 자체**가 같이 움직인다.
   (`_parkCrossingPlayCell`이 후보를 `admits`로 거른다.)

## 처방 후보와 실측

세 변형 전부 몽키패치로 쟀다. 저장소 무변경. 시드 1..6 × 6인격 = 36런, 보정창 2턴.
셀 목록은 **패치 전에** `parkCrossings(1..6)`로 확정해, 셀 선택이 오염되지 않게 했다.

```
A_현행       완주 28/36 · 죽음 8 · 기타  0   R2 GC  3/36   (공동각성   22 · 서로소    3)
B_광선상시   완주 18/36 · 죽음 0 · 기타 18   R2 GC 31/36   (공동각성 1243 · 서로소 1200)
C_임박만     완주 29/36 · 죽음 0 · 기타  7   R2 GC 19/36   (공동각성   56 · 서로소   28)

              R0 GC/GN/CN        R1 GC/GN/CN        R2 GC/GN/CN
A_현행         0/36 36/36 0/36    15/36 4/36 0/36     3/36 0/36 0/36
B_광선상시     5/36 36/36 5/36    28/36 2/36 0/36    31/36 0/36 0/36
C_임박만       5/36 36/36 5/36    28/36 2/36 0/36    19/36 0/36 0/36
```

**B를 기각한다.** R2는 31/36으로 최고지만 완주가 28 → 18로 반토막나고 18런이 턴 캡에 걸린다.
위험을 상시로 말하면 길이 막힌다.

## Recommended Approach — C_임박만

안전이 **조준이 걸린 순간에만** 깨어나는 대신, **공개된 도즈 시계로 깨어남이 임박했을 때**
황소의 네 직선 위 칸을 거부한다.

### 정의

- **임박** = `!D.sleeping || D.wakeIn <= PARK_ALLEY_RAY_WARN` (`PARK_ALLEY_RAY_WARN = 1`).
  즉 깨어 있는 박자와 그 직전 한 박자.
- **광선** = 황소 위치에서 네 방향(`DIRS`)으로 뻗어 **벽에서 멈추는** 칸들의 합집합.
  다른 몸은 광선을 안 끊는다 — 조준(`B.aim.lane`)과 다른 물건이고, 이것은 "저 동물이 달릴 수
  있는 줄"이라는 **예보**다.
- **각성 조건** = 걷는 이가 광선 위에 있거나 광선 칸에 **인접**할 때. (인접까지 넣는 이유:
  광선 위에 서고 나서 피하는 것은 이미 늦다 — `PARK_ALLEY_TELEGRAPH = 3`보다 짧은 여유.)
- **선호** = 기존 lane 거부 집합에서 광선 칸을 **더 뺀다**. 비면 lane 거부 집합으로,
  그것도 비면 전 합법 수로 되돌린다. (모듈 facet은 좁히기만 한다는 법칙 유지.)

### 반드시 함께 갈 가드

`st.park.alley && st.park.alley.runner` 로 **시연 판에만** 가둔다. 전제 4 때문이다.

### 정직하게 적어 둘 대가

- **라운드 순도 하락:** R0에 GC·CN이 각 5/36 유입, R1의 GC가 15 → 28.
- **죽음이 캡 소진으로 바뀐다:** 죽음 8 → 0 이지만 기타(턴 캡) 0 → 7. 완주는 28 → 29로
  1런 늘 뿐이다. 공짜가 아니다.
- **CN은 여전히 전 라운드 0/36.**

## Success Criteria

- R2 GC ≥ **15/36** (시드 1..6 × 6인격, 보정창 2턴, live 셀). 실측 기대값 19/36.
- 완주 ≥ **28/36** (기준선 유지). 실측 기대값 29/36.
- R0 GN = **36/36** 유지.
- 비-runner 13×13 보드: `_parkAlleyAdmissible` 시드 1..40 에서 **40/40 불변**,
  `PARK_ALLEY_SHIPPABLE === false` 불변.
- `parkCrossings(1..6)`의 y50 `playCell` 이 **바이트 동일**(가드가 새는지 보는 가장 직접적인 창).
- 게이트 회귀 없음: `PARK-YARD-FROZEN`, `CAMP-CROSS-SWEEP`, `FIELD-REGISTRY-SURFACE`,
  `Y50-*` 12개.

## Global Constraints

- **C1 — 공개 상태만 읽는다.** 광선과 임박 판정은 `st.wall`·`dyn.ents[0].key`·
  `dyn.alley.sleeping`·`dyn.alley.wakeIn` 만 읽는다. persona 금지.
- **ZERO-TEXT.** 이 변경은 엔진 전용이다. `app.js`에 글자를 더하지 않는다.
- **모듈 facet 법칙**(`engine.js:7938-7944`): engaged 는 OR 로만 켜고, prefer 는 교집합으로만
  좁힌다. 배송 태도의 방향을 못 돌린다.
- **runner 가드 필수.** `park.alley.runner` 가 아니면 이 채널은 통째로 죽어 있어야 한다.
- **수치엔 단위와 시드 범위를 붙인다.** "36런" 은 시드 1..6 × 6인격이다.
- **`npm run test:fast` 는 fail-fast** — 한 샤드가 죽으면 나머지를 kill 한다. 새 게이트는
  `TEST_GREP` 으로 **개별 실행**해 확인한다. 파일 끝에 붙인 새 테스트는 앞 샤드가 먼저 죽으면
  영영 안 돈다.

## Open Questions

1. 캡 소진 7런이 정확히 어디서 막히는가. 완주가 늘었으니 치명적이진 않으나 미확인이다.
2. `PARK_ALLEY_RAY_WARN = 1` 은 측정 없이 고른 값이다. 0(깨어 있는 박자만)과 2를 재면
   R2 GC와 완주의 트레이드오프 곡선이 나온다. 이 spec은 1로 고정하고, 곡선은 이월한다.
3. 광선이 다른 몸에서 안 끊기는 선택. 조준(`_parkAlleyRunnerTickBody`의 커밋 스캔)은
   몸에서 끊긴다. 두 예보가 어긋나는 프레임이 화면에서 어떻게 읽히는지 미확인이다.
