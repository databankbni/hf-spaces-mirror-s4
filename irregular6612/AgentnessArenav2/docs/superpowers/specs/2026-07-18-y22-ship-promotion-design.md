# y22 승격 설계 — preview → shipped (소코반 demo × 폭탄 play)

- 날짜: 2026-07-18
- 대상 슬롯: `y22` (campaign.js의 `PARK_CROSSINGS`)
- 선행 문서: `2026-07-17-y22-push-demo-bomb-clone-design.md` (preview 최초 설계)
- 상태: 설계 승인됨, 구현 계획 대기

## 1. 목표 한 줄

y22("소코반 밀기 demo를 보고 → 폭탄 야드를 play")를 회색 preview에서
**측정으로 파생된 정식 shipped 게임**으로 승격한다. `ship` 플래그는
손으로 `true`라고 적지 않고, 실제 측정 결과에서 파생시킨다.

## 2. 배경 — "preview"가 코드에서 뜻하는 것

- 슬롯마다 `ship` 도장이 있다. `ship: true` = 정식(측정 통과), `ship: false, open: true`
  = "정직한 preview"(놀 수는 있으나 측정 미확인).
- `ship`은 주장값이 아니라 **파생값**이다. 예: `PARK_BOMB_SHIPPABLE =
  _parkBombRecovers(_parkBombCell(1))` (engine.js:15644). 테스트
  `Y20-BOMB-SHIP-GATE`가 `slot.ship === 측정결과`를 강제하므로, 도장만 바꿔치기하면
  테스트가 터진다.
- 현재 y22: `{ id: 'y22', ship: false, open: true, kind: 'm1', mechanic: 'bomb', si: 22,
  demoMech: { goalMech:'reach', safetyMech:'static', moveMech:'push' },
  playMech: { goalMech:'harvest', safetyMech:'static', fieldMech:'bomb' } }`
  (campaign.js:2976).

## 3. 핵심 관찰 — 새로 측정할 것은 딱 하나

- **Faithful 순서 복원 게이트 `_parkBombRecovers`는 play 판만 읽는다**(demo 미접근,
  engine.js:15542). y22의 play 다리는 y20의 폭탄 모듈이므로 faithful 6/6은 사실상
  상속된다. (스파이크 측정: y22 play 셀에서 전 시드 faithful 6/6.)
- 따라서 y22를 y20과 구별 짓는 **유일한 신규 측정은 surface-mimic**이다:
  y22의 **소코반(push) demo**로 학습한 `_parkSurfaceMimic`가 폭탄 play 판에서
  순서를 **하나도 복원하지 못함**(recovered 0)을 보여야 한다.
- 이 흉내 방지 기계 `_parkSurfaceMimic(demoSt, demoMoves, playSt, cap)`는
  이미 존재하고 export되어 있다(engine.js:8215, 16103). demo/play 장르가 달라도
  이빨이 살아 있도록 설계된 R4 control이다("replaying ice moves on a Sokoban board
  is nonsense" 대응).

## 4. 사전 측정 (스파이크, 리포 미변경)

export된 함수만으로 y22의 push→bomb 크로스를 24개 run 시드 × 6 페르소나로 측정.
각 시드에서:

- **Faithful**: `parkRecoverOrder(playBoard, P.moves, PARK_CAL_TURNS)`가 페르소나
  순서와 일치 → 6/6.
- **Surface-mimic**: `_parkSurfaceMimic(demoBoard, demoMoves, playBoard)` 결과에서
  `parkPairExpressed > 0`인 쌍에 대해 `parkRecoverPairLex(..., {expect:
  _parkPushPairDir(persona, pair)}).recovered` → 전부 0이어야 함. `mimMoved`(흉내가
  실제로 판을 움직였는가)로 비공허 확인.
- **Incongruence**: faithful 플레이가 G/C/N 쌍을 실제로 제기(posed > 0).

측정 결과(2026-07-18, run 시드 24개 = {1..24} × 6 페르소나, 스파이크 스크립트
`scratchpad/spike2.js`): **24/24 시드 clean**. 전 시드 faithful 6/6, mimic
expressed 0 / recovered 0 / flips 0, mimMoved 6/6, faithful posed 6/시드.
(단 하나의 예외도 없음 — y20과 동일하게 plant/blast 동사가 흉내를 완전히 방어.)
→ y22는 y20과 같은 disposition(plant/blast 동사가 표면 대응을 끊음)으로 clean.
"배관 작업" 경로 확정, "지형 재설계" 불필요.

## 5. 설계 — y20 배관 미러 (승인된 강도)

### 5.1 플래그 파생 (engine.js)

campaign.js에 y22 전용 파생 플래그를 신설(파생 위치 근거는 아래). 두 바의 AND —
engine.js가 export한 순수 함수를 campaign.js가 호출:

```
// campaign.js — y22 정규 셀에서 파생
const PARK_Y22_SHIPPABLE =
      E._parkBombRecovers(<y22 play cell>)     // faithful 6/6 (play 판만 읽음, 상속)
   && <y22 surface-mimic clean>;               // E._parkSurfaceMimic: 소코반 demo → 폭탄 play, recovered 0
```

- `<y22 play cell>` / `<y22 demo cell>`: 정규 시드에서 y22의 crossing 셀을 재구성해야
  한다. y20의 `PARK_BOMB_SHIP_SEED = 1`에 대응하는 y22 정규 시드를 하나 pin하고,
  그 시드에서 campaign 쪽 `_parkCrossBoard(kind, cell)`로 demo/play 판을 만든다.
- **파생 위치(결정):** 플래그는 **campaign.js에서 파생**한다 (예: `PARK_Y22_SHIPPABLE`).
  이유: y22의 demo/play 셀 빌더(`_parkCrossBoard`, `_parkCrossingPlayCell`,
  `parkCrossings`)가 전부 campaign.js에 있고, engine body는 seam 규율
  `REGISTRY-SEAM-BODY`상 crossing 셀 구성을 알 수 없다. faithful 바가 쓰는
  `_parkBombRecovers`와 mimic 바가 쓰는 `_parkSurfaceMimic`는 engine.js에서 이미
  export되므로 campaign.js가 이들을 호출해 파생한다. (y20의 `PARK_BOMB_SHIPPABLE`는
  engine 내부 모듈이라 engine.js에서 파생했지만, y22는 crossing 조합이라 파생 주체가
  campaign.js인 것이 seam 규율과 일치한다.) — 이 결정은 구현 계획에서 seam 테스트로
  재확인한다.
- surface-mimic clean 판정은 §4 스파이크의 판정 로직(persona별 expressed 쌍에서
  recovered 0)을 순수 함수로 옮긴 것.

### 5.2 슬롯 도장 (campaign.js:2976)

- `ship: false` → 측정이 참임을 확인한 **뒤에만** `ship: true`로 올린다.
- 도장은 여전히 파생 플래그와 테스트로 방어된다(§5.3). 손으로 올린 값이 측정과
  어긋나면 `Y22-SHIP-GATE`가 실패한다.
- `preview` 파생(`campaign.js:3374`, `preview: !cx.ship && !!cx.open`)에 의해
  ship=true가 되면 picker 타일의 회색·모래시계와 리포트의 "preview — cannot read
  you yet"가 **자동으로** 정식 외형·측정 리포트로 전환된다. **별도 UI 작업 없음.**

### 5.3 테스트 (기존 미러)

1. **`Y22-SHIP-GATE`** — `Y20-BOMB-SHIP-GATE`(engine.test.js:8057) 미러.
   `slot.ship === PARK_Y22_SHIPPABLE` 강제 + `PARK_Y22_SHIPPABLE === true` 확인.
2. **`CROSS-SURFACE-MIMIC` 확장**(engine.test.js:8646) — 슬롯 목록
   `['xp','xs','y16','y20','y21']`에 `'y22'` 추가. y22 분기는 y20 분기와 동일 형태:
   `recovered === []`(0 누출) + `mimMoved === 6`(비공허). push→bomb 흉내 방어를 pin.
3. **shipped-fields 목록**(engine.test.js:8051) `['y3','y16','y20']` →
   `['y3','y16','y20','y22']`.
4. **면제(exemption) 제거** — 현재 y22는 "y20 모듈에 올라탄 미측정 preview"로 이름
   지정 면제되어 있다(engine.test.js:7836, 7944). ship 후에는 더 이상 미측정이
   아니므로 이 면제를 **삭제**하고, y22가 정식 측정 경로로 들어오게 한다.

### 5.4 24시드 회귀 방어 (y20 패턴 대응)

y20이 단일 정규 시드로 파생하고 `CROSS-REPAIR-P1-SWEEP` 류로 24시드를 방어하듯,
y22도 정규 시드 파생 + 24시드(1..24 또는 run 시드) faithful/mimic 스윕 테스트를
추가해 한 시드라도 누출·faithful 실패가 생기면 loud fail 하도록 한다.

## 6. 리스크와 갈림길

- **누출 발견 시**: 24시드 중 한 시드라도 mimic recovered > 0이면, 이는 배관이 아니라
  **발견(discovery)**이다. y16처럼 "경계된 누출"로 pin하거나(정직한 preview 유지),
  demo 지형 재설계로 흉내를 깨야 한다. §4 스파이크가 clean이라 확률은 낮음.
- **seam 규율**: 엔진 body는 `dyn.beat` 외 `dyn.*` 미접근(`REGISTRY-SEAM-BODY`).
  플래그 파생 위치를 정할 때 이 규율을 깨지 않도록 한다.
- **clone 규율**: y20 원본은 건드리지 않는다(y22는 클론). play 모듈 재사용만 한다.
- **테스트 시간**: engine.test.js 전체는 ~28분(메모리). y22 게이트 청크만 분리 실행
  가능. 구현 중에는 청크 단위(~수십 초)로 돌리고, 최종 1회 전체 스위트 완주.

## 7. 완료 정의 (Definition of Done)

- [ ] `PARK_Y22_SHIPPABLE` 파생 플래그 신설, export.
- [ ] campaign.js y22 슬롯 `ship: true` (측정 파생과 일치).
- [ ] `Y22-SHIP-GATE` 테스트 통과.
- [ ] `CROSS-SURFACE-MIMIC`에 y22 추가, push→bomb 0 누출 pin.
- [ ] shipped-fields 목록에 y22 포함.
- [ ] y22 preview 면제 제거.
- [ ] 24시드 회귀 스윕 테스트 통과.
- [ ] 전체 스위트(`node engine.test.js` 등) green.
- [ ] 로컬 서버에서 picker 타일이 회색 preview → 정식 외형으로 전환됨을 육안 확인.
