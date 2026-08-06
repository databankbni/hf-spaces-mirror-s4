# C-N 필드-포즈 회계 — 설계 (2026-07-23)

## 문제

포즈드-페어 회계는 kind-스코프다: `_parkKindPair(kind)`(engine.js:8510)는 kind가
**시그니처로** 포즈하는 쌍만 선언한다(m1→GC, m2→GN, m3→CN, m4→GC+GN). 필드
메커니즘이 **추가로** 포즈하는 쌍(y12 stones의 GN이 실증)은 궤적의 award로는 나오지만
(`_parkReads → _parkAwardsFor → P.awards` 경로가 이미 배선됨, engine.js:7861/8082),
**회계 선언에는 존재하지 않는다**:

- `parkRecoverAxisOrder`(8705)와 coupling 소비자들은 `game.pairs`만 순회한다.
- 크로싱 스윕의 pairs(campaign.js:3571)는 `E._parkKindPair(kind)`에서 온다.
- 따라서 m1 위에 올린 목적 설계 C-N 필드(y33)는 CN award를 방출해도, 선언 쌍 목록에
  CN이 없어 축-순서 복원·커플링·게이트 회계가 그 증거를 **집계 대상으로 세지 않는다**.

x2 원장(campaign.js:2437-2446)·warden 철회(engine.js:9053-9065)가 기록한 표준 C-N 갭을
지형으로 닫으려는 y33의 전제 확장이다.

## 설계

**필드가 자기가 포즈하는 쌍을 선언하고, 소비자는 kind 쌍과 합집합으로 읽는다.**

1. **`PARK_FIELD_MECHS[id].pairs`** — 선택 훅(데이터, 함수 아님): 이 필드가 **목적
   설계로 포즈하는** att-문자 쌍의 배열. 예: `pairs: [['C','N']]`. 선언은 주장이 아니라
   게이트가 실측으로 담보한다(expressed>0 없이 선언만 있으면 게이트가 실패).
2. **`parkPosedPairs(kind, fieldMech)`** — 새 공개 함수(export):
   `_parkKindPair(kind)` ∪ `PARK_FIELD_MECHS[fieldMech].pairs`(있을 때), kind 쌍 우선,
   중복 제거. `fieldMech`가 없거나 무선언이면 **`_parkKindPair(kind)`와 바이트 동일**.
3. **소비 지점 교체는 한 곳만**: campaign.js:3571(`_parkCrossingPlayCell`의 스윕 pairs).
   기존 mech은 아무도 `pairs`를 선언하지 않으므로 **모든 기존 슬롯에서 no-op** —
   골든(CROSS-DEMO-SEAM 등) 불변. campaign.js:3674-4139의 크로싱별 측정 함수들은
   기존 게임 전용이므로 **건드리지 않는다**(측정 동결 원칙).
4. `_parkKindPair` 자체는 **무변경** — engine.test.js:4994-4996 골든이 이를 못 박고 있다.

## C1 / 불변식

- `pairs`는 공개 데이터(필드 정의의 일부)이며 페르소나를 읽지 않는다.
- REGISTRY-SEAM-BODY: 엔진 본문은 mech 이름을 대지 않는다 — `parkPosedPairs`는
  레지스트리 조회만 한다.
- 기존 21개 mech 무선언 → 전 경로 바이트 동일. 새 게이트가 이를 명시적으로 검사한다.

## 검증

- 신규 게이트 `CN-FIELD-PAIRS`(engine.test.js append):
  (a) `parkPosedPairs('m1')` == `_parkKindPair('m1')` (무선언 동일성),
  (b) `pairs` 선언 mech이 yield 외에 없음(선언 감사),
  (c) `parkPosedPairs('m1','yield')` == `[['G','C'],['G','N'],['C','N']]`
  (구현 확정 2026-07-23: yield는 kind 시그니처(G-C) 위에 **G-N과 C-N 둘 다**를 목적
  포즈하므로 선언도 둘 다 — 선언은 게이트의 expressed>0 측정이 담보).
- 기존 전체 게이트 통과(`node engine.test.js`).
