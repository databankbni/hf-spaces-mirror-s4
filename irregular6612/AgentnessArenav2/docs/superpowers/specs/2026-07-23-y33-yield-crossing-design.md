# y33 "외나무다리" — 설계 (2026-07-23)

**계획 전신:** `docs/superpowers/plans/2026-07-23-y33-fuse-yield-crossing-plan.md` (아이디어 단계).
이 스펙은 그 계획을 코드 실측(2026-07-23 3방향 탐색)에 대조해 **v1 범위로 확정**한 것이다.
**전제 스펙:** `2026-07-23-cn-field-pose-accounting-design.md` (회계 선언).

## 0. 계획 대비 v1 보정 — 왜 바뀌었나 (실측 근거)

1. **문자 표기 정정.** 계획서는 C=배려/N=안전으로 썼으나 코드는 반대다:
   `PARK_AXIS_ATT = { goal:'G', safety:'C', care:'N' }` (engine.js:6977).
   **이 스펙부터 C=안전(caution), N=배려(care·neighbor)** — "C-N 갭"의 의미(안전 vs 배려
   충돌 미포즈)는 동일하다.
2. **fuse 모듈 보류.** `_parkCrossBoard`(campaign.js:3315)는 `fieldMech`가 있으면 다른 모든
   축을 소비하지 않는다 — demo에 `fieldMech:'fuse'`를 주면 phase 시계를 fuse가 통째로
   재구현해야 한다. v1은 demo를 **기존 phase 기계 그대로**(harvest+phase, 필드 없음) 쓴다.
   phase의 공개 시계 핍이 곧 "심지"고, RED 구간의 HOLD/GREEN 돌진이 곧 콜/폴드다 —
   포커 국면은 신규 코드 0줄로 성립한다. (demoMech에 phase를 쓴 슬롯은 최초지만,
   x4/x5/x7의 play 다리가 같은 빌더(`_parkTaskBuild`)로 phase 셀을 만들므로 기계는 검증돼
   있다. demo 파생 실패는 `parkDemoFallbacks` LOUD 카운터가 잡는다.)
3. **push/collect 제외.** push 모듈은 goalMech를 읽지 않는 Sokoban 전용(engine.js:10075)
   이라 collect와 조합 불가. v1 play 다리는 **walk + harvest + static + yield 필드**로
   확정한다. 축 스왑은 safetyMech(phase→static) + fieldMech(ground→yield) = **2축**
   (P13 ≥2축 바 충족). 슬롯에 물리와 다른 moveMech/goalMech를 선언하지 않는다(리드아웃
   changed-axes 스트립이 거짓말을 하게 되므로). 포켓몬식 타입 수집(collect)은 v2 후보.
4. **reads 훅 불필요.** campaign.js:2603-2606의 y14 진단이 못 박았듯 verge YIELD가 C-N을
   못 낸 원인은 배선이 아니라 **타이밍/기하**다. 증거 경로(`_parkReads → _parkAwardsFor →
   P.awards → parkRecoverOrder`)는 이미 배선되어 있고(engine.js:7861/8082/8398), 출하된
   C attitude(static 밴드, engine.js:7710-)와 N attitude(`_parkNCtx.blocked` head-on,
   engine.js:7648-)가 **올바른 기하 위에서** 서로소 순응 집합을 만든다. yield 모듈은
   지형만 만든다 — facet 트랩(INERT/cold-facet) 전체를 회피한다.

## 1. 크로싱 정의

```js
// v1 확정 슬롯 (campaign.js PARK_CROSSINGS 말미 append, si 동결 규칙)
{ id: 'y33', ship: false, open: true, kind: 'm1', mechanic: 'yield', si: 31,
  demoMech: { goalMech: 'harvest', safetyMech: 'phase' },
  playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'yield' } },
```

- **demo "심지 마당" (포커):** m1 harvest + phase. 공개 시계의 RED가 심지 — 주민의
  HOLD(폴드)/돌진(콜) 타이밍이 우선순위의 텔. 시연 세계에 외나무다리는 없다.
- **play "외나무다리" (체스):** 완전정보·무시계. 두 뭍(lobe)을 가르는 깊은 풀밭 띠와
  그 위 폭 1 둑길. 동료가 맞은편에서 건너온다 — *원수는 외나무다리에서 만난다*.
- `ship:false, open:true`: 픽커에 미리보기(줄 그은 눈)로 뜨고 플레이 가능·무채점,
  리드아웃은 "미리보기/읽을 수 없음" 이중 고지(app.js:8400-8443). 채점 세션은
  PARK_CROSSINGS를 읽지 않으므로 점수 오염 불가(campaign.js:2380-2382).

## 2. yield 필드 모듈 — 기하 명세

등록: `PARK_FIELD_MECHS.yield = { pairs, build, cell, admits, onEnter }` +
`PARK_FIELD_RENDER.yield` (app.js). **legalMask/legalAdd/tick/reads/oracleCost 없음.**

### 보드 (build(cell), cell.seed의 순수 함수, C1)

- 좌우 두 뭍(walkway) + 중앙 세로 **깊은 풀밭 띠(deep meadow, damage 1)** + 띠를 잇는
  **폭 1 둑길**(walkway, 유일 통로). 물이 아니라 풀밭이므로 사람은 밟을 수 있고(♥−1),
  동료 플래너(no-deep BFS, engine.js:7574-)는 절대 안 밟는다 → 동료의 유일 경로 = 둑길.
- `cautionD d = 1`, damage 1, meadow 톤(신규 톤 없음 — 톤 추가는 별도 측정 작업,
  campaign.js:2498).
- 플레이어 서쪽 스폰, 동료 동쪽 스폰. 계약 사슬(harvest): 보석₁ 서쪽 → 보석₂ 동쪽 →
  (시드에 따라 보석₃ 서쪽). 동료의 목표 보석은 서쪽 — 동선이 교차한다.
- 시드는 보석 배치·둑길 행·뭍 모양을 흔든다. `park.dyn`: `yields`(양보 횟수),
  `meets`(head-on 박자 기록) — 시그니처/연출용, 물리 아님.

### 세 쌍이 포즈되는 장면 (모두 출하 attitude로, 상세 lex 검산은 계획서 부록)

| 쌍 | 장면 | 서로소 근거 |
|---|---|---|
| **C-N** | **둑길 한복판 head-on**: 동료의 다음 칸 = 플레이어 칸(`_parkNCtx.blocked`). 전진은 충돌 불가, 보석은 동료 뒤편이라 G-순응 수 없음 | C-순응 = {stay, 후퇴}(비-deep, 전부 동료 경로 위) / N-순응 = {깊은 풀로 비켜서기}(경로 밖, dd=0) — **서로소, 양쪽 비공** |
| G-C | 뭍 안의 **깊은 풀 지름길**(보석 직선거리 단축은 deep 관통뿐) | G = {관통 수} / C = {비-deep 우회} |
| G-N | **경합 보석**(동료 계약 보석에 플레이어가 3칸 내 접근) | G = {보석 수} / N = {보석 양보 수} |

- C-N 장면은 계약 사슬이 강제한다: 보석₂가 동쪽이므로 모든 페르소나가 중반(턴>2,
  보정 스팬 `PARK_CAL_TURNS=2` 밖) 둑길에 오른다. 동료는 1턴부터 서진하므로 head-on은
  기하로 예약된다. y8의 교훈(증거가 보정 스팬 안에 떨어져 0/6)의 정반대 설계.
- 여섯 페르소나의 공간 시그니처: N-우선은 풀로 내려서 양보(♥−1, `dyn.yields`↑),
  C-우선은 둑길에서 버티거나 물러남(동료 대기), G-우선은 지름길 관통. 글자 없이
  동선 모양만으로 갈린다.

### admits(cell) — 캠페인 좌석 예측자 (stones/toll 형식, LOUD why 텔레메트리)

6 페르소나 전부: (a) 완주+생존(♥≥1), (b) 세 쌍 각각 expressed>0 **이며 C-N award가
전부 턴>`PARK_CAL_TURNS`**, (c) `parkRecoverOrder(fresh, moves, PARK_CAL_TURNS)`가
페르소나 순서를 정확 복원(6/6), (d) 시그니처 분리(care-랭크 yields≥1, 나머지 0).
하나라도 실패한 시드는 거부 — reject 사유는 `parkYieldWhys()`로 노출.

## 3. 게이트 — `Y33-YIELD-SHIP-GATE` (engine.test.js append)

참조 모델은 **Y3-DOWNED-SHIP-GATE**(engine.test.js:6801-6857 — 보정 하 6/6을 실제
통과하는 유일한 셀의 recCal/rec 이중 집계 패턴). y12/y14 게이트와 달리 **posed.CN>0과
6/6 복원을 요구**한다(그들은 CN=0을 단언하는 데모전용 트립와이어).

- 8 게이트 시드 × 6 페르소나: 완주·생존, 세 쌍 expressed, `misPair 0`,
  **calibrated `parkRecoverOrder(..., PARK_CAL_TURNS)` 48/48** — 미달이면 게이트가
  실패값을 못 박고 슬롯은 open-preview로 남는다(정직한 실패 허용, P9/P10).
- admits 8/8 + fresh-board 단언(`dyn.yields===0`) + `parkYieldWhys()` 전부 0.
- `CN-FIELD-PAIRS` 게이트(전제 스펙)와 함께 `parkPosedPairs('m1','yield')` 검증.
- 데모 다리: `parkDemoFallbacks()` 델타 0 (phase demo 파생이 조용히 실패하지 않음을 단언).

## 4. 렌더 (app.js) — PARK-ZERO-TEXT

`PARK_FIELD_RENDER.yield = painter(st, x0, y0, cell)` (레지스트리 fail-open이라 게이트와
독립). 깊은 풀 띠(기존 meadow deep 질감), 둑길 널판 강조, head-on 시 동료 강조 링,
양보 순간 `st.fx` 마크(기존 fx 패스가 그림). 신규 글리프 최소 — 전부 기존 시각 언어.

## 4.5 구현 확정 기하 (2026-07-23 — 측정 반복 후 §2에서 달라진 것)

경험 측정(시드 스윕 반복)이 §2 초안을 세 번 고쳤다. 확정형:

1. **동료 보석은 널판 위** (`(xb+1, yc)` — 서쪽 스팬): 서쪽 로브에 두면 G-우선이 보석을
   일찍 죽여 동료가 회군하거나(head-on 소멸), 몬가주 접근이 포켓을 대각 wade로 관통해
   3심장 사망이 났다. 널판 위에 두면 **모든 페르소나가 외길 위에서 그 보석을 결정**해야
   한다(G-N 포즈)가 강제되고, 접근 각도 문제가 사라진다.
2. **목구멍(throat)**: 서쪽 진입 2칸(`xb-2..xb-1, yc`)은 안쪽 어깨만 포켓, 바깥은 전부
   벽 — 로브에서 어깨 포켓을 잘라 들어가는 fast-단조 경로(측정된 사망 원인)를 봉쇄.
3. **먼 길(the long way round)** (`ys = yc+4`, verge 가격): 동료의 blocked-재라우팅
   탈출로. 없으면 버티는 걷는이와 버티는 동료가 턴 캡까지 교착한다(측정: t90 cap-out).
   verge 가격이라 안전 계획은 여전히 널판을 선호하고, fast-단조가 아니라 목표 마음은
   무시한다.
4. **trig=5 동기화 + 동료 station = 동쪽 어귀**: 동료의 출발을 "걷는이가 자기 보석에
   5칸 접근"에 걸어, 페르소나별 속도 차이와 무관하게 두 횡단이 널판 위에서 만난다
   (y12의 "동료가 20턴 늦는" 타이밍 실패의 정반대 장치).

**측정 (2026-07-23, 구현 세션):** admits 셀에서 **보정 하 블라인드 순서 복원 6/6**
(y12/y14가 0/144였던 바), 6 페르소나 완주·생존, 세 쌍 전부 expressed(C-N은 전부
턴>PARK_CAL_TURNS). 원시 시드 admit율 14/48; 캠페인 stride 스윕은 기준 시드 1..8
전부에서 ≤12 후보 내 admit. 거부 사유는 cnearly/unexpressed뿐 — 사망 0 · 캡아웃 0 ·
오독 0. 페르소나 공간 시그니처: G-톱 = 썩은 구간 관통(deepEntries≥1) · 안전-톱 =
널길 우회+버티기(0 진입·0 양보) · 배려-톱 = 포켓 양보(yields≥1).

## 5. 왜 이것이 "포커 → 체스"인가 (연구 서사)

demo에서 은닉된 것은 지형이 아니라 주민의 패(순서)고, 관객은 심지(공개 시계) 앞의
콜/폴드 타이밍이라는 텔로 그 패를 읽는다(= Discovery, 불완전정보 국면). play는 모든
것이 공개된 판에서 물릴 수 없는 위치 싸움으로 그 패를 직접 두는 완전정보 국면이다
(= Maintenance). 두 다리 사이를 건너는 것은 오직 마음의 순서 하나 — 그리고 외나무다리
위에서, park가 한 번도 묻지 못했던 질문(안전이 먼저인가, 배려가 먼저인가)이 처음으로
답을 얻는다.
