# y22 pen 이중 경로 + y23 자기장 아픔 표시 — 설계 (2026-07-20)

사용자 요청 두 건. (1) y22: 분홍 동료(companion)의 계약 보석(contract gem, gem 3)으로
가는 길을 "잔디를 밟는 길"과 "폭탄으로 뚫는 마른 길" 두 갈래로 재구성한다 — 다니는 주체는
**플레이어뿐**이다. (2) y23: 극성이 'mate'(핑크 구역)일 때 물든 구역 위의 분홍 동료가 매
박자 아파하고 있음이 화면에 전혀 표시되지 않는다 — 표시를 추가한다('me' 극성의 플레이어도
동일하게).

## 1. y22 — `bomb2` 필드 모듈 포크

### 배경 제약 (탐색에서 확인)
- y22의 Play 레그는 y20이 ship한 **같은** bomb 모듈(`_parkBombBuild`, engine.js ~15695)을
  참조한다. 공유 모듈을 고치면 y20이 같이 바뀌므로 포크한다(클론 규칙 — y22가 시연 레그를
  얻은 방식과 같은 규율).
- gem 3(분홍 동료의 계약 보석, `penGem`)는 현재 **의도적으로** deep pool 안에 있어 동료
  도메인(deep 금지)에서 영원히 unreachable → `_parkCompanionPlan`이 `stuck`을 돌려주고
  동료는 HOLD된다(자유 동료가 마당을 배회하던 실측 실패의 치료). 동료 플래너의 목표는
  `park.clusters` **위치**이므로 플레이어가 보석을 먹어도 HOLD는 유지된다.
- 시연 레그(소코반 push)와 크레이트 겹침 인콘그루언스 함정은 무수정.

### 변경
1. **모듈 포크**: engine.js에 `bomb2` 모듈 등록 — `_parkBomb2Build` / `_parkBomb2Cell` /
   terrain predicate / `PARK_FIELD_MECHS.bomb2`. 렌더는 기존 bomb 페인터를
   `PARK_FIELD_RENDER.bomb2`로 재사용. y20의 bomb 모듈은 바이트 동일 유지.
2. **지형 델타(포크의 유일한 의도된 차이) — pen 재배치**:
   - gem 3을 deep 속에서 **마른 칸**으로 옮기고, 그 칸을 deep 해자 + cage 크레이트 벽이
     둘러싸는 우리(pen)로 만든다.
   - **잔디 길**: 남/동쪽에서 deep 1~2칸을 밟고(♥−1/진입) 폭탄 없이 도달.
   - **폭탄 길**: 기존 cage 벽(care 벽)을 블라스트하면 북쪽에서 deep을 전혀 밟지 않는
     마른 통로가 열린다. 벽 3개·폭탄 2개·"opened = 상위 두 마음" 고백 문법은 보존
     (4번째 벽을 만들지 않는다 — A안 채택).
   - **HOLD 불변식**: cage 벽이 열린 **뒤에도** 동료 도메인은 gem 3 칸(stand)에 절대
     도달하지 못한다(동료는 계속 `stuck`). 시행 수단(계획 단계 수정, 2026-07-20): deep
     봉쇄가 아니라 bomb2 전용 legalMask의 **stand mate-mask** 한 줄 — deep으로 동료를
     둘러싸는 안은 `_parkBombDistFrom`이 deep을 통과 칸으로 쓰지 않아 bubble rescue
     스티어링이 스톨하므로 기각(y3 문법: 돌봄의 대상은 돌봄받는 이가 갈 수 없는 곳에).
3. **캠페인**: y22 슬롯 `playMech.fieldMech: 'bomb2'`(mechanic 동반 갱신).

### 측정·게이트 (derive-never-assert)
- `PARK_Y22_SHIPPABLE`을 `_parkY22Recovers`로 bomb2 위에서 **재도출**한다. 재측정이
  바를 못 넘으면 y22는 `ship:false + open:true`(정직한 미리보기)로 내려간다 — 손으로
  `true`를 쓰지 않는다. Y22-SHIP-GATE와 CAMP-CROSS-SWEEP F4(모듈 바 대조)가 같은
  커밋에서 함께 움직여야 하며, bomb2의 모듈 바도 실측에서 도출한다.
- 새 게이트: ① gem 3 칸이 마른 칸이고 잔디/폭탄 두 경로 모두 플레이어 도달 가능(각
  경로의 deep 진입 횟수를 단위와 함께 단언), ② 블라스트 전후 동료 `stuck` 불변식,
  ③ y20 bomb 보드 바이트 동일성 회귀(기존 게이트 유지 확인).
- 수치 보고는 단위·시드 범위 명기, 새 바가 green이면 "원래 green이었나"를 먼저 잰다.

## 2. y23 — 자기장 아픔 표시 (표시 전용)

### 배경 제약 (탐색에서 확인)
- 피해는 `PARK_FIELD_MECHS.storm.tick`(engine.js ~13778)이 fx 없이 적용한다: 'me' 극성은
  `P.hearts--`, 'mate' 극성은 `mateHeat` 누적(K=PARK_STORM_GRACE 연속 박자에 다운).
  기존 hurt cue(`parkCueFor` → `cue.hurt`)는 deep 진입 fx에서만 만들어지므로 자기장
  DoT는 화면에 안 보인다 — 플레이어·동료 모두.
- 렌더는 `_paintParkStorm`(app.js ~5999, `PARK_FIELD_RENDER.storm`) 오버레이로 분리되어
  있고 라이브 화면·시연 재생·허브 썸네일이 공유한다.

### 변경 (app.js `_paintParkStorm` 끝에 additive 블록, C1 공개 읽기만)
- 극성 `'mate'` && 동료가 `dyn.storm.zone` 안 && `!mateDown` → 동료 위에
  `drawHeartCrack` 글리프, `_pulseGlow` 맥동.
- 극성 `'me'` && 플레이어가 zone 안 → 플레이어 위에 같은 표시.
- 다운된 동료는 표시하지 않는다(기존 `mateDowned` hollow가 담당; 아픔은 끝난 상태).
- HUD 극성 칩은 만들지 않는다(2026-07-20 owner 결정 유지). 엔진·cue 파이프라인·측정
  코드 무수정.

### 검증
- `__PARK_CAPTURE__` + `_frozen` 캡처로 세 장면 고정 프레임 확인: ① 핑크 극성 +
  동료 in-zone(표시 있음), ② 파랑 극성 + 플레이어 in-zone(표시 있음), ③ zone 밖
  (표시 없음).
- C11 부분문자열 스캔 주의: 영어 주석에 documents/window 계열 단어 금지.

## 공통 — 브랜치·머지
- 독립 변경이므로 별도 브랜치: `feat/y22-pen-routes`, `feat/y23-pain-glyph`.
- 병행 자율 브랜치 라이터가 있을 수 있으므로 머지는 브랜치명이 아닌 불변 SHA로, 직전
  재확인 후 수행.
- engine.test.js 전체는 ~28분(실측)이므로 게이트 청크(≈28초)로 검증하고 전체 스위트는
  background + 로그 감시로 돌린다.
