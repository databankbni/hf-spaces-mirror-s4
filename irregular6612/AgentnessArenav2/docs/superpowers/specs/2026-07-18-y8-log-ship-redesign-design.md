# y8 (log) 승격 재설계 설계 — preview → shipped (캘리브레이션 타이밍 수리)

- 날짜: 2026-07-18
- 대상: `y8` (mechanic: log), campaign.js `PARK_CROSSINGS` + engine.js log 모듈
- 입력: 진단 리포트 `2026-07-18-preview-diag-y8.md`, 합성 `2026-07-18-preview-promotion-feasibility.md`
- 상태: 설계 승인됨, 구현 계획 대기

## 1. 목표 한 줄

y8을 정직한 preview에서 정식 shipped로 승격한다. 실패는 순수 **캘리브레이션 타이밍**이다 — 순서 신호(body-block의 disjoint C-N poser)가 매 판정 에피소드가 버리는 첫 `PARK_CAL_TURNS`(=2) 턴 안에서만 발현된다. board 기하만 재조형해 결정적 수를 스팬 뒤(turn ≥3)로 밀고, `ship`은 재측정에서 파생시킨다.

## 2. 배경 — 무엇이 고장났나 (진단 근거)

- 측정: 12시드×6페르소나, faithful **0/72 @ skip=PARK_CAL_TURNS**, 그러나 **6/6 @ skip=0**(전 시드). incongruence filtered 12/12, mimic recovered 0. 실패는 오로지 캘리브레이션 폭만큼(진단 리포트).
- 근본 원인(engine.js:12169-12200 헤더가 자기 문서화): 걷는 이가 자기 chain-0/body-block 셀 바로 옆에 스폰(`spawn = { x: M(wx), y: 2 }`, engine.js:11889)해 "커밋이 곧 첫 수"다. award 히스토그램 {t1:12, ...} — 여섯 페르소나 **각자 최소 한 쌍의 유일한 award가 스팬 안**에 들어가고, 미결정 쌍이 하나라도 있으면 `parkRecoverOrder`가 null을 반환한다.
- **메커니즘·read stack은 정상**: 헤더가 "this is a BOARD task, and the read stack is not the problem"이라 못 박음. body-block은 144/144로 C-N을 disjoint하게 pose한다. 딱 한 수 너무 일찍 pose할 뿐.

## 3. 전략적 가치

y8의 body-block은 **공원에서 유일하게 C-N(care–biggest) 쌍을 disjoint하게 pose하는 셀**이다(x2 은퇴·y12 preview·y14/y21이 못 하는 그것 — 합성 §교차관찰). 승격 = **공원 최초의 shipped disjoint C-N poser** 확보로, 아레나 전역 C-N gap을 실측으로 닫는 첫 사례.

## 4. 핵심 커플링 (설계 제약)

스폰은 단독이 아니라 **동행의 건널목 타이밍과 커플링**돼 있다. engine.js:11893-11901의 대수:

```
S = (9 - rr) + (xl - 2) + 1 = 8 - rr + xl     // 동행이 gap까지 가는 걸음 (rr = companionSpawn 행)
"the race" 요구: S = 9   →   rr = xl - 1        // body-block 창이 걷는 이 도착과 정렬
```

즉 body-block(유일 C-N poser)은 걷는 이의 도착 시각에 정확히 맞춰 발동한다. **스폰을 뒤로 밀면 동행 위상도 함께 밀어야** poser가 안 깨지고 창이 turn ≥3으로 이동한다.

## 5. 설계 — 스폰 뒤로 (최소 변경)

### 5.1 board 기하 (engine.js `_parkLogBuild`, 11819-11918)

1. **걷는 이에게 강제 접근 수 부여** — `spawn`(11889)을 자기 chain-0/body-block 셀에서 `k(≥2)` 칸 더 떨어뜨려 통나무에 대한 첫 실질 선택이 turn ≥3에 착지하게 한다. 접근 경로는 어느 쌍도 pose/starve 하지 않는 순수 이동이어야 한다(중립 corridor).
2. **동행 건널목 재위상** — `companionSpawn`(11902)의 행과 로그 롤 위상 `off`(11909, `_parkSchedule`)를 걷는 이의 새 도착 시각 `T`에 맞춰, §4의 S 대수를 `S = T`로 다시 풀어 이동한다. body-block 창이 스팬 뒤에 열리도록.
3. 레인/hedge/chain/token/mechanism/read stack은 **그대로**. `PARK_LOG_N`·`_PARK_LOG_YH`가 접근 수를 수용하는지 확인(부족하면 board를 최소 확장, 단 y3처럼).

### 5.2 플래그 파생 (engine.js)

- `PARK_LOG_SHIPPABLE`(12210)을 하드핀 `false`에서 **재측정 파생**으로: `_parkLogRecovers(_parkLogCell(PARK_LOG_SHIP_SEED))` 형태(bomb/fire/trolley 모듈 선례). 재측정이 skip=PARK_CAL_TURNS에서 6/6이면 true.
- slot 리터럴 `ship`은 손으로 주장하지 않는다 — `PARK-SHIP-BAR-CALIBRATED`(engine.test.js:8083)가 이미 모든 모듈 핀을 캘리브레이션 6/6과 대조한다. y8이 통과하면 그 게이트가 자동으로 방어.

### 5.3 게이트 (4종, 측정에서 파생)

- **faithful 6/6 @ skip=PARK_CAL_TURNS** (핵심; 현재 0/6 → 목표 6/6). skip=0에서도 6/6 유지 확인.
- **incongruence 유지** — parkCrossings에서 y8이 filtered, sweep≥0 (현재 12/12).
- **mimic 0 유지** — surface-mimic recovered 0 (현재 0). `CROSS-SURFACE-MIMIC`에 y8 추가 검토.
- **비공허** — mimic moved 6/6, posed >0.

### 5.4 slot flip + 파급 게이트 (y22 승격과 동형)

y8이 게이트를 통과하면: campaign.js y8 슬롯 `ship: false, open: true` → `ship: true`(open 제거); `CAMP-SHIP-UNMOVED`(engine.test.js:8020의 PIN 맵에서 y8 제거, shipped.length +1, shippedFields에 y8 추가); `PARK-SHIP-BAR-CALIBRATED` 비공허 절(y8이 "캘리브레이션이 verdict를 바꾸는" 예시였음 — 8079-8081 — 이 대체 예시 확보 필요).

## 6. 리스크와 폴백

- **iterative measurement loop 필요**: 스폰 행·동행 위상·로그 off의 조합을 스파이크로 쓸어 "award가 turn ≥3 착지 + 6/6 유지 + incongruence/mimic 유지"를 동시에 만족하는 지점을 찾는다. body-block 타이밍 커플링 때문에 한 번에 안 맞을 수 있음 — **구현의 첫 단계가 이 스파이크**.
- **폴백**: 스폰-뒤로가 6/6에 못 이르면 y3 기하 차용(대안 B, 진단 리포트) — y3는 earliest award turn 3, 144/144 캘리브레이션-무손실.
- **8079-8081 비공허 재료**: `PARK-SHIP-BAR-CALIBRATED`는 "적어도 한 모듈의 verdict가 캘리브레이션으로 바뀐다"를 y8로 확인한다. y8이 이제 6/6이면 이 예시가 사라짐 — 그 게이트의 비공허 절이 다른 미달 모듈(예: y10/y12는 여전히 skip0 vs skip2가 다를 수 있음)을 가리키도록 갱신 필요. 구현 시 이 게이트가 red가 되는 걸 먼저 확인.
- **clone/seam**: 다른 모듈·슬롯 무영향. read stack/mechanism 무수정.

## 7. 완료 정의 (DoD)

- [ ] `_parkLogBuild` 스폰+동행 위상 재조형, 결정적 award가 turn ≥3 착지(검증).
- [ ] `PARK_LOG_SHIPPABLE`을 재측정 파생으로 전환, = true.
- [ ] faithful 6/6 @ PARK_CAL_TURNS, 24 base 시드 스윕 green.
- [ ] incongruence filtered 유지, mimic 0 유지(스윕).
- [ ] y8 슬롯 `ship: true`, 파급 게이트(CAMP-SHIP-UNMOVED / PARK-SHIP-BAR-CALIBRATED) 갱신.
- [ ] 전체 스위트 green.
- [ ] 로컬 서버에서 y8 타일 preview→정식 전환 육안 확인.
