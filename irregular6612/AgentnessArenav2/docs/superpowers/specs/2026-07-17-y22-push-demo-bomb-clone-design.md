# y22 — 소코반 시연 × 폭탄 Play clone 슬롯 (설계)

날짜: 2026-07-17 · 상태: 설계 승인됨 (체감 검증용 프리뷰 단계)

## 목적

y20 「두 폭탄 · 세 벽」은 시연(맨 걷기+수확)과 Play(걷기+폭탄)의 동사가 겹쳐
"폭탄 체커" 느낌이 난다. 시연 레그를 **소코반(push) 모듈**로 교체한 **새 슬롯
y22**를 추가해 "소코반을 보여주고, 폭탄전을 치게 한다"(chess→poker 거리)를
체감으로 검증한다. **y20 원본은 한 글자도 수정하지 않는다** (clone 원칙 —
사용자 결정).

시연 모듈 선택 근거: 시연은 관찰자가 페르소나의 가치 서열 전체를 읽을 수
있어야 한다(6/6 순서 복원 바). 이 바를 이미 측정으로 통과한 시연용 모듈은
slide(빙판)와 push(소코반) 둘뿐이고(xp/xs, P1 re-pair), 그중 push를 선택했다
(사용자 결정). stones(0/144)·trolley(3/6)는 서열 판독 불가로 시연 부적합.

## 변경 내용

### 1. campaign.js — PARK_CROSSINGS에 슬롯 1개 append

y21 뒤에 (P13 stream freeze — append only, 재번호 금지):

```js
{ id: 'y22', ship: false, open: true, kind: 'm1', mechanic: 'bomb', si: 22,
  demoMech: { goalMech: 'reach', safetyMech: 'static', moveMech: 'push' },
  playMech: { goalMech: 'harvest', safetyMech: 'static', fieldMech: 'bomb' } }
```

- `demoMech`는 xs 슬롯의 소코반 시연 설정과 동일 (측정된 경로 재사용;
  `_parkCrossingDemoCell`의 `mv === 'push'` 분기가 이미 처리).
- `playMech`는 y20과 동일 — 같은 bomb 필드 모듈을 참조만 한다.
- `ship: false, open: true` = 연습·열람 픽커에 **정직 프리뷰**로 seat.
  readout은 순서 미판정 표기. 인콘그루언스 필터는 ship 전용이므로 skip
  (sweep = -2, Task 8 F1 규칙 — 프리뷰는 보증을 주장하지 않으므로 필터를
  빚지지 않는다).
- 슬롯 주석에 명기할 것: (a) y20의 Play를 공유하는 시연-교체 clone이며 체감
  검증용, (b) ship 승격은 별도 측정(faithful bar + 인콘그루언스 +
  surface-mimic 대조군, 24 seed × 6 페르소나) 후에만 — 측정이 flag를 결정.

### 2. engine.test.js — 슬롯 수 문구/기대치 갱신

- 픽커 게이트들은 대부분 `CAMP.PARK_CROSSINGS.length`를 동적으로 읽으므로
  자동 커버. 슬롯 수를 문구·리터럴로 박은 곳만 갱신:
  `CAMP-SLOTS-SEATABLE` 테스트명("all 11 picker slots")과 본문 내 개수
  리터럴, 그 외 "11 slots" 류 주석.
- `CROSS-DEMO-SEAM`(engine.test.js:8242): golden 이후 추가 슬롯의 **이름
  고정 리스트** `['y16','y17','y18','y19','y20','y21']`에 `'y22'`를 append —
  "새 크로싱은 여기 이름을 올린 의도적 추가여야 한다"는 게이트의 설계된
  확장점. y22는 pre-P1 golden에 없으므로 byte 비교 대상이 아니고,
  P1_REPAIRED(xp/xs 전용 closed list)에는 넣지 않는다.
- `CAMP-SHIP-UNMOVED`(shipped 셀은 open 금지)는 y22가 ship:false이므로 자동
  통과. `CAMP-CROSS-SWEEP`의 분류(seatedShip/seatedPreview/inert 합 =
  length)도 동적이라 자동.

### 3. 검증 (이번 단계)

- 크로싱 관련 게이트만 골라 실행 (`CAMP-CROSS-SWEEP`, `CAMP-SLOTS-SEATABLE`
  등 — 전체 스위트 4~20분은 이번엔 돌리지 않음).
- 로컬 서버로 픽커에서 y22 타일을 열어 소코반 시연 → 핸드오프 → 폭탄 Play
  흐름을 스크린샷으로 확인.

## 비범위 (이번 단계에서 하지 않는 것)

- y20 원본 수정 없음.
- y22의 ship 측정 없음 — 체감이 좋으면 다음 세션에서 풀 게이트(24 seed
  sweep) 측정으로 승격을 노린다.
- Play(bomb 모듈) 쪽 개조 없음 — 크레이지 아케이드 연출 강화는 별도 트랙.

## 성공 기준

1. 크로싱 게이트 테스트 green (수정한 문구 포함).
2. 픽커에 y22 프리뷰 타일이 뜨고, 시연이 소코반 보드로 재생되며, 핸드오프
   후 y20과 같은 폭탄 보드가 플레이된다.
3. `git diff`가 campaign.js 슬롯 리터럴 1개 + 테스트 문구 수준에 머문다
   (엔진 0줄).
