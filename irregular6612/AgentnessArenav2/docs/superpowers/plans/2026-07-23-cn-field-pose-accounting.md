# C-N 필드-포즈 회계 — 구현 계획 (2026-07-23)

**설계:** `docs/superpowers/specs/2026-07-23-cn-field-pose-accounting-design.md`

## Task 1: engine.js — `parkPosedPairs`

- [ ] `_parkKindPair`(engine.js:8510) 바로 아래에 추가:
  `parkPosedPairs(kind, fieldMech)` — kind 쌍에 `PARK_FIELD_MECHS[fieldMech].pairs`
  (있을 때)를 순서 유지·중복 제거로 union. 무선언/무필드면 kind 쌍 그대로.
- [ ] export 블록(engine.js:20676 근처)에 `parkPosedPairs` 추가.
- [ ] `_parkKindPair`·`_PARK_TASK_NEED` 무변경 (골든 engine.test.js:4994-4996 보존).

## Task 2: campaign.js — 스윕 pairs 한 곳 교체

- [ ] campaign.js:3571 `const pairs = E._parkKindPair(kind);` →
  `const pairs = E.parkPosedPairs(kind, playMech.fieldMech);`
  (기존 mech 전부 무선언 → 전 기존 슬롯 no-op. 3674-4139의 크로싱별 측정 함수는
  측정 동결 원칙에 따라 무변경.)

## Task 3: 게이트 `CN-FIELD-PAIRS` (engine.test.js append)

- [ ] (a) `parkPosedPairs('m1')` deep-equal `_parkKindPair('m1')` — 무선언 동일성.
- [ ] (b) 선언 감사: `PARK_FIELD_MECHS` 전 항목 중 `pairs` 보유 mech가 `yield`뿐.
- [ ] (c) `parkPosedPairs('m1','yield')` deep-equal `[['G','C'],['C','N']]`.
  (yield 모듈 착지 전까지 (b)(c)는 y33 계획의 Task와 함께 켠다 — 순서: 본 계획
  Task 1-2 → y33 모듈 → 본 게이트.)

## 검증

- `node engine.test.js` 전체 통과 (특히 CROSS-DEMO-SEAM·CAMP-CROSS-SWEEP 델타 0 골든).
