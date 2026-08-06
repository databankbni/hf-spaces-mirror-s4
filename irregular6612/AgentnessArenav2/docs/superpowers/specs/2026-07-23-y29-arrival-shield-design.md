# y29 무궁화(statue) 개편 설계 — 도착 골 · 시야 차단 그림자 · 클릭 소환 방패

날짜: 2026-07-23 · 대상: engine.js y29 STATUE FIELD MODULE (13427–13906), app.js `_paintParkStatue`(5217–5334) + 클릭 라우팅(9892–10001), engine.test.js Y29 게이트(11695–11883)

## 0. 배경과 목표

y29는 preview 모듈로, 현재 플레이 골은 인형 쪽으로 이어진 보석 3개 수확(harvest chain)이다. 이번 개편의 목표 세 가지:

1. **골 변경** — 보석 수확이 아니라 **특정 지점 도착**으로 런이 완료된다.
2. **시야 차단 그림자(규칙)** — 동료가 walker 앞(인형 쪽)에 서면, 동료 뒤 방향은 인형의 시선이 닿지 않는 **그림자 = 안전 영역**이 된다. gaze 중이라도 그림자 안에서의 이동은 하트를 잃지 않는다.
3. **글로우 + 클릭 소환(사람 전용 어포던스)** — walker가 동료 근처에 가면 동료가 빛나고, 클릭하면 동료가 walker 앞으로 걸어와 방패가 된다.

## 1. 갈림길과 결정 (권장안, 근거 포함)

### D1. 도착 골의 구현 문법
- **결정: 기존 harvest 문법 재사용.** `park.chain`을 결승 셀에 놓인 토큰 1개로 줄인다(`chain: [0]`). walker의 indiscriminate harvest(engine.js:8114)가 결승 셀을 밟는 순간 `P.dest`가 차서 기존 terminal 분기(engine.js:8172)가 `complete`를 선언한다. 엔진 코어(goal mind 7702–7706, terminal 8169–8192) 무수정.
- 기각한 대안: 새 골 문법 `park.arrive`(push처럼 별도 terminal 분기 + goal mind 타깃 주입). 코어 3곳 수정이 필요하고, 관찰 가능한 행동(마킹된 셀에 도착하면 종료)이 권장안과 동일하다.
- 결승 셀 위치: `A(5, 0)` — 인형(`A(6,0)`, perimeter wall 위 고정물) 바로 앞 안쪽 셀. spawn `A(-4, sp)`에서 약 9걸음 → looking span을 1–2회 건넌다.
- 기존 walker 라인 보석 3개(g0/g1/g2)는 **제거**. 동료의 contract gem은 **유지**(care 읽기의 측정 대상, y26 법칙). 토큰 배열은 `[finishToken, mateGem]`이 되고 `contracts: [{gem: 1, station}]`으로 인덱스가 바뀐다.
- 렌더: statue 렌더 레이어(`_paintParkStatue`)가 결승 셀을 보석이 아닌 **결승선/깃발 마크**로 그린다. 기본 토큰(보석) 렌더가 같은 셀에 겹쳐 그려지지 않도록 처리 방법은 구현 시 기존 렌더 순서를 보고 결정한다(덮어 그리기 or 토큰 렌더 억제 플래그 — 최소 변경 쪽).

### D2. 그림자의 기하와 판정
- **기하: 폭 1칸 광선.** 인형의 시선축 = face 축 `d`. 그림자 = 동료와 lateral 좌표가 같고, 인형으로부터의 forward 거리가 동료보다 큰 모든 non-wall 셀. "내 앞에 서주면 그 뒤가 안 보인다"를 가장 좁고 읽기 쉬운 형태로 옮긴 것. (원뿔/부채꼴 확장은 기각 — 안전 영역이 넓어질수록 gaze의 게임성이 죽고, 렌더 legibility도 떨어진다.)
- **판정: from ∧ to.** gaze 중의 이동은 출발 셀과 도착 셀이 **모두** 그림자일 때만 무과금. 한쪽이라도 노출이면 기존대로 `P.hearts--`. "그림자로 뛰어드는" 이동이 공짜가 되는 구멍을 막고, 판정이 단일 상태에서 읽힌다(single-state legible). 판정 위치는 기존 `onLeave` 훅 내부 — clock-offset 규율(헤더 노트 1·2)을 그대로 상속한다.
- 그림자의 원천은 **동료 하나**(pos[1]). walker 자신은 그림자를 만들지 않는다. 동료는 자기 그림자 안에 있을 수 없으므로 mate 판정(tick)은 무수정.
- 동료가 스턴 중이어도 몸은 그 자리에 있으므로 그림자는 유효하다(몸이 시선을 가리는 것이지 의지가 가리는 게 아니다).
- **렌더: 모든 뷰에서 그린다.** 이 그림자는 규칙이다 — lantern의 어둠(human-only 연출, app.js:5829–5854 헤더 참고)과 seam이 다르다. 트래젝토리를 판단하는 독자는 그 트래젝토리가 판정된 규칙을 봐야 한다. gaze 중 진한 그림자 + song 중 옅은 예고(다음 gaze 때 어디가 안전한지)를 `_paintParkStatue`(메인 렌더)에 추가한다. ZERO-TEXT.

### D3. 글로우 + 클릭 소환
- **사람 플레이 전용 어포던스.** 오라클/페르소나는 소환을 모른다(legal set에 새 action-move를 추가하지 않는다). lantern의 어둠이 human-only render이듯 이것은 human-only input이다. 페르소나 층에 소환을 가르치는 것은 minds 재설계라 별도 캠페인 감이다.
- **글로우 조건**: live play(`G.parkAnim.mode === 'game'`) && `_parkStatueNear(st) <= 2` && `mateStun === 0` && 소환 목적지(아래)가 유효. 동료 몸에 pulsing halo — live play 뷰 전용(어포던스 광고이지 규칙이 아니므로 이쪽은 lantern seam 쪽이 맞다).
- **클릭 라우팅**: glow 상태에서 동료가 서 있는 셀 클릭 → 소환 명령. 기존 클릭 시맨틱(인접 셀 클릭 = 방향 이동, app.js:9986–9999)과의 충돌은 "동료 셀 클릭은 항상 소환으로 우선 라우팅"으로 푼다. 소환 클릭은 walker의 턴을 소비하지 않는다(명령이지 이동이 아니다).
- **소환 목적지**: walker의 forward(+d, 인형 쪽) 이웃 셀. 벽·점유 셀이면 소환 무효(글로우 억제).
- **동료의 이동은 걷기.** 텔레포트 금지 — 그는 엔진의 동료 걸음(cadence 포함)으로 목적지까지 걸어온다. gaze 중에 걸으면 그도 기존 규칙대로 잡혀 스턴된다(tick의 mate 판정 무수정). **song 타이밍에 부르는 것이 곧 전략**이고, 잘못 부르면 동료가 대가를 치른다 — 방패가 공짜면 gaze가 죽는다.
- **도착 후 HOLD.** 동료는 소환 지점에 머문다(따라다니지 않는다 — 추적 방패는 영구 이동 엄폐가 되어 모듈의 위험 채널을 지운다). walker가 전진해 그림자를 벗어나면, 다시 근처(≤2)로 가서 재소환한다. 소환 상태는 `dyn.statue.summon`(목표 key 또는 null)으로 들고, 소환 중에는 동료의 자기 errand가 중단된다(부탁의 비용 = 그의 심부름이 늦어진다).
- 동료 이동 제어의 구현 seam(mate 계획 override 방법 — legalMask 조합 vs 별도 주입점)은 구현 첫 태스크에서 기존 mate 제어 전례(y31 legalAdd, y24 hold mask)를 조사해 결정한다.

## 2. 층별 변경 범위

| 층 | 변경 |
|---|---|
| build (`_parkStatueBuild`) | 라인 보석 3개 제거, finish 토큰 1개(`A(5,0)`), chain/contracts 인덱스 갱신, `dyn.statue.summon: null` 추가(빌드 시점 존재 — deepClone 규율) |
| hooks (`onLeave`) | from∧to 그림자 무과금 분기 추가 (그림자 판정 헬퍼 `_parkStatueShadow(st, key)` 신설, 순수 읽기) |
| hooks (`tick`) | mate 판정 무수정. 소환 상태 갱신(도착 감지 → hold 전환)만 추가 |
| mate 제어 | 소환 목표로 걷게 하는 override (seam은 구현 시 결정) |
| reads (C/N facets) | 그림자를 아는 C 읽기로 갱신할지 결정 필요 — **v1은 무수정**(C는 여전히 'stay'만 안전하다고 읽는다; 그림자는 동료 위치 의존이라 읽기가 2-state가 되어 legibility 규율 위반). 재측정 결과 시그니처가 깨지면 재검토 |
| 시그니처/admission | 재측정 필수(아래 §3) |
| app.js 렌더 | `_paintParkStatue`: 결승선 마크 + 그림자(모든 뷰) + 글로우(live play 전용) |
| app.js 입력 | board click 핸들러의 park game 분기에 동료 셀 클릭 → 소환 라우팅 |
| engine.test.js | Y29 게이트 5종 갱신 + 그림자/소환 훅 단위 게이트 신설 |
| tutorial/ (로컬 전용) | y29 소개 문단 갱신 (§06) |

## 3. 측정 계획 (게이트 공허성 규율 적용)

- **admission 재측정**: seeds 1..40, whys 델타 히스토그램 보고. 라인 보석이 사라져 C–N posed(`nocn`)와 `goalWorst < safeWorst`가 성립하는지가 최대 리스크 — 실패 시 finish 위치/`PARK_STATUE_LEAD` 재튜닝이 아니라 **왜 그 관측이 사라졌는지**를 먼저 적는다.
- **새 바는 "원래 green이었나"를 먼저 잰다**: 그림자 무과금 게이트는 그림자가 없어도 통과하는 배치가 아닌지 counter-example로 확인(비공허 증인).
- 크로싱 층(`_parkYNNRecovers` 결합 바)과 캠페인 층(CAMP-CROSS-SWEEP) 델타 재측정 — park 변경은 campaign 층도 직접 잰다.
- 전체 스위트는 background 실행(~28분 실측), 게이트 청크는 substring 함정(C11: 영어 주석의 특정 단어) 주의.
- 시각 검증: `__PARK_CAPTURE__` + `_frozen` 캡처로 그림자/글로우/결승선 프레임 고정 확인.
- 모든 수치는 단위·시드 범위 명기.

## 4. 명시적 비목표

- 페르소나/오라클에게 소환 가르치기 (minds 재설계 — 별도 캠페인).
- 동료 여러 명 배치 (엔진이 pos[1] 단일 동료 구조; "에이전트들" 요구는 단일 동료로 시작하고, 설계는 그림자 원천을 셀 key로 받는 헬퍼라 다중화에 닫혀 있지 않다).
- y29 ship 승격 (PARK_STATUE_SHIPPABLE=false 유지 — preview 규율).
- 그림자 원뿔 확장, 추적 방패, 소환 텔레포트 (각각 §1에 기각 근거).
