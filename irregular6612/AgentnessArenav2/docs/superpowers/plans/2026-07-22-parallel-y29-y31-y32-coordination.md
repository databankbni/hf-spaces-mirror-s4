# 병렬 실행 조정서 — y29 statue · y31 relay · y32 warp (2차 아이디어 보드 첫 배치)

> 작성: 2026-07-22. **오케스트레이터와 세 서브에이전트의 계약서다.**
> y27·y24 조정서(`2026-07-22-parallel-y27-y24-coordination.md`)의 직계 — 거기서 실증된
> "개발은 병렬, 통합은 직렬" 프로토콜을 3-way로 확장한다. 그 문서의 함정 목록(§"비싸게 배운 것")은
> 여기서도 전부 유효하며 반복하지 않는다 — **양쪽을 함께 읽어야 한다.**
>
> 계획서 3부: `2026-07-22-y29-statue-redlight.md` · `2026-07-22-y31-relay-counter.md` · `2026-07-22-y32-warp-doors.md`

---

## 대상과 순서

| 슬롯 | 모듈 id | 브랜치 | si (착석 순) | 시연 |
|---|---|---|---|---|
| y29 무궁화 꽃이 피었습니다 | `statue` | `feat/y29-statue` | **28** | slide (`{goalMech:'harvest', safetyMech:'static', moveMech:'slide'}`) |
| y31 릴레이 카운터 | `relay` | `feat/y31-relay` | **29** | slide (동일) |
| y32 파랑 문·주황 문 | `warp` | `feat/y32-warp` | **30** | push (`{goalMech:'reach', safetyMech:'static', moveMech:'push'}`) |

착석·테스트 블록·CROSS-DEMO-SEAM 로스터 순서는 전부 **[y29, y31, y32]로 고정**한다.

## 실행 구조 (y27/y24 프로토콜 그대로, 3-way)

```
main (기준 SHA를 시작 시점에 기록 — 병행 자율 브랜치 라이터 주의: 머지는 브랜치명 아닌 불변 SHA)
   │
[오케스트레이터] 워크트리 3개 생성 + 계획 문서 복사(미추적)
   │
   ├─[A] feat/y29-statue  Task 1,2,3,5 ┐
   ├─[B] feat/y31-relay   Task 1,2,3,5 ┤ 한 메시지에서 Agent 3회 = 동시 실행
   └─[C] feat/y32-warp    Task 1,2,3,5 ┘
   │
[오케스트레이터, 직렬] splice → y29 착석(si:28) → y31 착석(si:29) → y32 착석(si:30)
   → 측정 3건 → 허브 게이트 범위 확장 → 전체 스위트 1회(background, ~28분+) → main fast-forward → 문서
```

- 머지 방향은 y25 통합에서 확정된 대로 **main을 브랜치 안으로 merge-forward** 후 검증, main은 fast-forward만.
- splice 검사기(hunk `-a,0` 순수 삽입 강제)는 y27/y24 통합 때 것을 재사용.

## 앵커 배정 (충돌 최소화 — 반드시 지킬 것, 라인 번호는 main HEAD 1ddfc61 실측)

| 파일 | **A: y29 statue** | **B: y31 relay** | **C: y32 warp** |
|---|---|---|---|
| `engine.js` 모듈 블록 | `/* ============ DUCKLING FIELD MODULE (y6` 배너 **바로 앞** (trail END 배너 13379-13381 뒤) | `FIRE FIELD MODULE` 배너 **바로 앞** (ledge END 배너 16047-16049 뒤) | `/* ==== EXPORTS ==== */` 배너(18948) **바로 앞** (trolley SHIPPABLE 18946 뒤) |
| `engine.js` exports | `PARK_BULL_SHIPPABLE, // y25` **바로 뒤** | `PARK_TRAIL_SHIPPABLE, // y27` **바로 뒤** | `PARK_LANT_SHIPPABLE, // y24`(19246) **바로 뒤** |
| `app.js` 렌더 등록 | `PARK_FIELD_RENDER.bull = `(5192) **바로 뒤** | `PARK_FIELD_RENDER.trail = `(5347) **바로 뒤** | `PARK_FIELD_RENDER_POST.lantern = `(5585) **바로 뒤** |
| `engine.test.js` | 파일 끝(현재 271번이 마지막 — 신규는 272+), `/* ==== Y29-GATES-BEGIN/END ==== */` 마커 | 파일 끝, `Y31-GATES` 마커 | 파일 끝, `Y32-GATES` 마커 |
| `campaign.js` | **절대 금지** | **절대 금지** | **절대 금지** |

- exports는 **별도 줄 + 줄 끝 `// y29`/`// y31`/`// y32`** (y25부터의 per-line 태그 스타일).
- 테스트 꼬리만 같은 offset — 통합 시 [y29, y31, y32] 순으로 이어붙인다. **게이트 안에 테스트 인덱스 하드코딩 금지.**
- 개발 중 청크: `TEST_FROM=272 node engine.test.js` (각 워크트리에서 자기 게이트만 걸린다). C11은 별도 `TEST_TO=1`.

## 코어 세션 금지·의무 목록

y27/y24 조정서의 금지 5·의무 5를 그대로 적용한다. 요약: campaign.js 금지 / Task 4·6·7 금지 /
전체 스위트 금지(꼬리 청크 + C11 단독만) / main 머지 금지 / `PARK_<MECH>_SHIPPABLE`은 **false 리터럴**로 신설.
의무: 모듈 게이트 + STOP 게이트(admissible 스윕 seed 1..40, 0/40이면 중단·보고가 정상 종료) +
공허성 3종 + 커밋 직전 C11 grep + 종료 시 SHA·admission 수치 보고.

## 착석 게이트 — 슬롯당 정확히 4곳 (y24 착석 커밋 29732a7로 실증)

각 슬롯 착석마다 `engine.test.js` 4곳, **각각 RED 목격 후 수정**:

1. `FIELD_SHIPPABLE` 맵(7854-7872)에 `statue: E.PARK_STATUE_SHIPPABLE, // y29 — honest preview (the eighteenth)` 형식 한 줄 (`lantern:` 줄 7871 뒤).
2. `CAMP-SHIP-UNMOVED`의 `PIN` 맵(8039-8046)에 `y29: E.PARK_STATUE_SHIPPABLE,` 한 항목.
3. `CROSS-DEMO-SEAM` 골든 이후 명단(8310) 배열 **끝에** id 추가 — 최종:
   `[..., 'y26', 'y27', 'y24', 'y29', 'y31', 'y32']`.
4. `CAMP-CROSS-SWEEP`의 `fieldChecked`(7954) **18 → 19 → 20 → 21** (슬롯당 +1, 착석 커밋마다).

`SHIPPABLE` 상수 자체는 코어 세션이 이미 false 리터럴로 만들어 오므로 **처음부터 green**(y27/y24에서 실증).
슬롯은 셋 다 `ship:false, open:true` — shipped 수 고정 게이트(8074 `=== 10`)와
`shippedFields` 명단(8085)은 **바뀌면 안 된다**(preview 착석의 불변 검증).

슬롯 삽입 앵커: `campaign.js` 3196(y24 슬롯 행)과 3197(`];`) 사이, [y29, y31, y32] 순.

## 이번 배치 고유의 확인 사항 (y27/y24 조정서에 없는 것)

1. **허브 9행 진입**: 23 → 26타일이면 `pickerTileRects`(app.js:8483, cols=3) 기준 **8행 → 9행 — 첫 축소**.
   HUB-BADGE-FIT 게이트(engine.test.js:11364)가 검사하는 타일 수 범위가 **19~24**라면 26까지 넓혀야 한다
   — 통합 세션이 게이트 범위를 먼저 확인하고(RED 목격), 핍·배지가 9행 타일 변에서도 수치로 맞는지 단언할 것.
   [[agentness-arena-hub-tile-pip-overflow]]의 "다음 악화는 22타일(8행)" 기록은 이미 지난 경계 — 실측 갱신 대상.
2. **CROSS-REPAIR-P1-SWEEP 비용**: 슬롯당 ~0.78초 × 24시드가 지배 비용(engine.test.js:8423-8424 주석).
   +3 슬롯이면 **약 +56초 추정** — 통합 세션은 이 게이트 소요를 단독 실측해 델타로 기록할 것(추정치 단언 금지).
3. **tutorial 도감 3장**: check-doc.mjs 검사 A가 `PARK_CROSSINGS` id 집합 == 도감 카드 집합을 요구 —
   착석하는 순간 tutorial의 GAMES 배열에 y29·y31·y32 카드가 없으면 검사가 빨개진다.
   Task 7(문서, 커밋 금지)에서 §03 도감·타일 수·2차 아이디어 보드 카드의 "진행 상태"를 함께 갱신.
4. **si 28/29/30**: 현재 최댓값 27(y24). append-only, renumber 금지.

## 세 모듈이 공유하는 신규 위험 (각 계획서 Global Constraints에도 있음 — 여기 모아 둔다)

- **y32 포탈 통과는 legalAdd로 불가**(오라클 후보 열거가 인접 5칸 순회 — engine.js:7540-7541, 8091-8092가
  방향 벡터로 목적지 재계산). 유일한 이음매는 **onEnter의 `st.pos[0]` 재배치**(계약 7315-7318;
  선례는 전부 "원위치 복귀"고 임의 칸 이동은 신규 사용 — P.path는 onEnter 이후 위치를 기록하므로 안전, 8162).
  오라클이 출구 가치를 보게 하는 것은 `oracleCost`(7379-7383, 7939-7945) 몫.
- **동료는 포탈을 계획하지 못한다**(BFS도 인접 확장뿐, 7601-7616). 동료 텔레포트는 tick이 `st.pos[1]`을
  옮기는 y3 crawl 선례(11678-11679)로만 가능 — 동료 플랜은 매 박자 재계산되므로(7976) 옮겨진 위치에서
  자연 재개된다. **루프 위험은 쿨다운 + matelost 게이트가 잡는다.**
- **y29 응시 판정은 onLeave**(beat++ 8174 이전 발화)가 결정-시점 클록과 일치. tick에서 판정하면 beat−1 보정 필요.
  동료 피착 판정은 tick의 matePrev 비교 + `gazePrev` 스냅샷(tick은 beat++ 후 발화하므로 직전 박자의 응시 여부를 써야 함).
- **y31 "딸 수 없는 보석"은 규칙이 아니라 기하**: 동료 계약 보석을 카운터(벽) 위 전달 칸에 두면
  걷는 이의 수확(8114, 무차별)도 동료의 BFS도 **닿지 못한다**. 배달 = 모듈이 토큰 좌표를 동료 쪽 착지 칸으로
  옮기는 것(st 변이는 계약 7327이 허용 — 단 토큰 좌표의 런타임 변이는 신규 사용, 게이트로 고정할 것).
  동료는 그때까지 stuck 홀드(보증 1, 7398-7402)로 벽 앞에서 기다린다 — y24의 정지 문법 그대로.

## 관련 메모리

y27/y24 조정서의 목록 전부 + [[agentness-arena-route-mask-infinity-trap]](y30·y36용이었던 경고가
y32 oracleCost 설계에도 적용 — route 도메인은 어느 모듈도 mask하지 않는다),
[[agentness-arena-gate-vacuity-and-units]](모든 수치에 단위·시드 범위, RED 먼저).
