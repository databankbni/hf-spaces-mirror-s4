# y33 "외나무다리" — 구현 계획 (2026-07-23)

> **구현 결과 (2026-07-23, 같은 세션):** Task 1–4 완료 — engine.js `PARK_FIELD_MECHS.yield`
> (build/cell/admits/onEnter + `pairs:[['G','N'],['C','N']]` 선언, reads 훅 없음 — 설계대로),
> campaign.js y33 슬롯(si:31, ship:false open:true), app.js `PARK_FIELD_RENDER.yield`,
> engine.test.js `CN-FIELD-PAIRS` + `Y33-YIELD-SHIP-GATE` append. 기하는 측정 반복으로 3회
> 수정됨(동료 보석을 널판 위로 · 목구멍 벽 · 남쪽 먼 길 · trig=5 동기화) — 상세와 측정
> 수치는 설계 스펙 §4.5. **헤드라인: admits 셀에서 보정 하 블라인드 순서 복원 6/6**
> (y12/y14의 0/144 바), 기준 시드 1..8 전부 스윕 ≤12 후보 내 admit, 사망·캡아웃·오독 0.
> end-to-end: `parkCrossings` 파생(phase demo 다리 포함, fallback 델타 0) →
> `runParkCrossing` 좌석(preview, axes=[safetyMech,fieldMech]) → demo 37수 재생 확인.

**설계:** `docs/superpowers/specs/2026-07-23-y33-yield-crossing-design.md`
**전제:** `2026-07-23-cn-field-pose-accounting.md`의 Task 1-2 선행.
**원칙:** 게임 본문/디스패치 무수정 — 등록 3점(engine 모듈, app 페인터, campaign 슬롯)과
테스트 append만. 실패 시 open-preview로 정직하게 남긴다(P9/P10).

## Task 1: engine.js — yield 모듈 (PARK_FIELD_SENTINEL(10378) 아래, park 블록 말미 append)

- [ ] `_parkYieldCell(seed)` — stones 형식(engine.js:10560-10564):
  `{ goalVariant, hazard:{kind:'meadow',damage:1,d:1}, seed, safetyForm:'static',
     mech:{goalMech:'harvest', safetyMech:'static', fieldMech:'yield'} }`.
- [ ] `_parkYieldBuild(cell)` — `_parkStonesBuild`(10436-10550)를 본으로:
  - 좌우 뭍 + 중앙 deep meadow 띠 + 폭 1 둑길(시드가 행 선택). 둑길·뭍 = walkway.
  - 계약 사슬: 보석₁(서, 스폰 근처) → 보석₂(동) [→ 보석₃(서)]. 동료 동쪽 스폰,
    동료 계약 보석은 서쪽. 뭍 안에 G-C용 deep 지름길 핑거 ≥1.
  - `park.fieldMech='yield'` 스탬프, `park.cautionD=1`, `park.dyn=_parkDynInit(st)`
    + `dyn.yields=0, dyn.meets=[]`. 페르소나 심볼 무접근(C1).
- [ ] `_parkYieldAdmissible(cell)` — 설계 §2 admits 4조건(완주·생존 / 3쌍 expressed +
  CN award 전부 턴>PARK_CAL_TURNS / calibrated `parkRecoverOrder` 6/6 / 시그니처 분리).
  reject 텔레메트리 `_PARK_YIELD_WHYS` + `parkYieldWhys()` (stones 10587-10610 형식).
- [ ] `onEnter(P, ev)` — blocked 상태에서 deep으로 내려선 수를 `dyn.yields++` +
  `st.fx.push({k:'yield',...})`. (물리는 기본 deep-entry 과금이 이미 처리 — 이 훅은
  집계/연출 전용.)
- [ ] 등록: `PARK_FIELD_MECHS.yield = { pairs:[['C','N']], build, cell, admits, onEnter }`.
- [ ] 모듈 머리말: 표준 C-N 갭 원장(x2·warden 철회 engine.js:9053-9065) 인용 +
  측정 수치 기록칸.

**검산 메모(설계 부록의 lex 논증):** head-on 상태에서 전진(동료 칸)은 불법이어야
서로소가 성립 — 구현 전 legal 후보 생성이 seat-충돌을 배제하는지 확인. 배제 안 되면
둑길 폭/동료 HOLD 규칙으로 보정하지 말고 **기하를 수정**(전진 칸을 동료 몸이 아니라
동료 뒤 협곡으로 막는 시드만 admits).

## Task 2: campaign.js — 슬롯 append

- [ ] `PARK_CROSSINGS` 말미(y32 뒤)에 설계 §1의 리터럴 그대로. si:31
  (현재 최대 si=30 실측 확인 후 append — 재배치 금지).
- [ ] 슬롯 머리말 주석: v1 축 2개(safety/field)·fuse 보류·측정 수치 기록칸.

## Task 3: app.js — 페인터

- [ ] `_paintParkYield(st, x0, y0, cell)` — stones 페인터(4797-4847) 본:
  deep 띠 질감, 둑길 널판, head-on 시 동료 링, `fx.k==='yield'` 마크.
- [ ] `PARK_FIELD_RENDER.yield = _paintParkYield;` (레지스트리 fail-open이라
  게이트와 독립 — 페인터 부재로 측정이 막히지 않음).

## Task 4: engine.test.js — `Y33-YIELD-SHIP-GATE` append

- [ ] `_Y33_SEEDS = [1..8]` + Y3 게이트(6801-6857)의 calibrated 이중 집계 패턴.
- [ ] 단언: 완주·생존 48/48 / 3쌍 expressed(특히 **posed.CN > 0**) / misPair 0 /
  calibrated rec — **측정값을 먼저 얻고, 6/6이면 48을 못 박고 아니면 실측값을
  못 박은 뒤 주석에 사유 기록**(정직한 미리보기 관례, y12/y14 머리말 형식).
- [ ] admits 8/8 + fresh-board(`dyn.yields===0`) + `parkYieldWhys()` 0.
- [ ] `CN-FIELD-PAIRS` (b)(c) 항목 활성화.
- [ ] `parkDemoFallbacks()` 델타 0 (phase demo 파생 무낙하).

## Task 5: 측정·기록

- [ ] `node engine.test.js` 전체. 청크 실행은 `TEST_FROM/TEST_TO`(1-based 인덱스).
- [ ] 시드 1..24 × 6 페르소나 스윕 수치를 슬롯·모듈 머리말에 y12/y14 형식으로 기록.
- [ ] 6/6 미달이어도 ship 승격하지 않는다 — open-preview 유지 + 진단 기록.

## 검증(전체)

- 기존 골든(CROSS-DEMO-SEAM 등) 불변, 신규 게이트 통과, 캔버스 무텍스트(페인터에
  글자 없음), C1(모듈이 페르소나 심볼 무접근 — REGISTRY-SEAM-BODY 게이트가 감시).
